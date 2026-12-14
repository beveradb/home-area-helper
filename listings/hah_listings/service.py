"""Lookup: cover the polygon with cells, fill the missing ones from the first healthy source."""

from __future__ import annotations

import asyncio
import logging
import time
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Awaitable, Callable

from .adapters.base import Adapter, Blocked, SourceError
from .bait import AddressBook, assess
from .catalogue import CATALOGUE, base_ids, check, ours, upstream
from .config import REGIONS, RegionConfig, Settings
from .geo import Cell, cell_bbox, cell_ring, cells_for, filters_key, trim, validate_polygon
from .limits import Limits, QuotaExceeded
from .models import OPTIONAL_FIELDS, Attribution, Filters, Listing, SearchRequest, SearchResponse
from .store import CachedCell, Store

log = logging.getLogger("hah_listings")

Notifier = Callable[[str, str], Awaitable[object]]


class UnknownRegion(Exception):
    """No such region, or it has no listings sources."""


class Unavailable(Exception):
    def __init__(self, retry_after: int):
        super().__init__("unavailable")
        self.retry_after = retry_after


async def _silent(title: str, message: str) -> None:
    return None


@dataclass
class Deps:
    settings: Settings
    store: Store
    limits: Limits
    adapters: dict[str, Adapter]
    clock: Callable[[], float] = time.time
    notify: Notifier = _silent
    regions: dict[str, RegionConfig] = field(default_factory=lambda: REGIONS)
    # Cells being fetched right now, by (region, filters key, cell). A second request for one
    # waits for the first's result instead of asking the source again.
    inflight: dict[tuple[str, str, Cell], asyncio.Future] = field(default_factory=dict)
    # our own address data, for the bait check; without it no listing is called bait
    addresses: AddressBook | None = None

    def region_adapters(self, region_id: str, channel: str | None = None) -> tuple[RegionConfig, list[Adapter]]:
        """The region and its sources that this service has, in order (those serving the channel, when one is given)."""
        region = self.regions.get(region_id)
        found = [self.adapters[n] for n in region.adapters_for(channel) if n in self.adapters] if region else []
        if region is None or not found:
            raise UnknownRegion(region_id)
        return region, found


def _overlaps(low: float | None, high: float | None, want_min: float | None, want_max: float | None) -> bool:
    """Whether the known range [low, high] meets the wanted one. Unknown ends do not exclude."""
    if want_min is not None and high is not None and high < want_min:
        return False
    if want_max is not None and low is not None and low > want_max:
        return False
    return True


def active(f: Filters) -> dict:
    """The filters from filters.json that ask anything ("either" asks nothing)."""
    return {k: v for k, v in (f.more or {}).items() if v != "either"}


def fails(home: Listing, f: Filters) -> list[str]:
    """The filters.json filters a home fails."""
    return [k for k, v in active(f).items() if not check(k, home, v)]


def matches(home: Listing, f: Filters) -> bool:
    """Filters applied in the service. A home with an unknown price or size is kept, not hidden."""
    return _matches_basic(home, f) and not fails(home, f)


def _matches_basic(home: Listing, f: Filters) -> bool:
    units = home.units
    low_price = units.minPrice if units and units.minPrice is not None else home.price
    high_price = units.maxPrice if units and units.maxPrice is not None else home.price
    if not _overlaps(low_price, high_price, f.minPrice, f.maxPrice):
        return False
    low_beds = units.minBeds if units and units.minBeds is not None else home.beds
    high_beds = units.maxBeds if units and units.maxBeds is not None else home.beds
    if not _overlaps(low_beds, high_beds, f.minBeds, f.maxBeds):
        return False
    if f.type == "flats" and home.type not in (None, "flat"):
        return False
    if f.type == "houses" and home.type not in (None, "house", "townhouse"):
        return False
    return True


def _iso(ts: float) -> str:
    return datetime.fromtimestamp(ts, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


@dataclass(frozen=True)
class Caller:
    """Who a lookup is for. Visitors (no Caller) are charged quota and held to one request's caps; the
    service's own alerts (system) are not, but may ask only the sources `allow` lets them, when it lets them."""

    system: bool
    allow: Callable[[str], bool]


ALERT_DEADLINE_S = 600.0  # an alert's run is in the background: time to fill every cell, one paced call at a time


@dataclass
class _Run:
    """One lookup's state while it fills its missing cells."""

    req: SearchRequest
    session_id: str
    ip: str
    region: RegionConfig
    adapters: list[Adapter]
    key: str
    started: float
    calls: int = 0
    retryable: bool = False  # a missing cell that repeating the request could fetch
    out_of_quota: QuotaExceeded | None = None
    out_of_time: bool = False
    caller: Caller | None = None
    deadline_s: float | None = None  # None: settings.deadline_s
    max_calls: int | None = None  # None: settings.max_upstream_calls

    @property
    def system(self) -> bool:
        return self.caller is not None and self.caller.system

    def allows(self, source: str) -> bool:
        return self.caller is None or self.caller.allow(source)

    def stopped(self) -> bool:
        return self.out_of_quota is not None or self.out_of_time


def _time_left(run: _Run, deps: Deps) -> float:
    deadline = deps.settings.deadline_s if run.deadline_s is None else run.deadline_s
    return deadline - (deps.clock() - run.started)


def _give_up(run: _Run) -> None:
    run.out_of_time = run.retryable = True


async def _ask(adapter: Adapter, cell: Cell, run: _Run, deps: Deps, alerts: list[tuple[str, str]]) -> CachedCell | None:
    """One upstream call, or none if it is no longer allowed once this request gets its turn.

    The source's lock is held from the checks to the answer. So a budget cannot be overshot,
    and when the source blocks one call, the calls queued behind it see the open breaker and
    are not made.
    """
    s, limits, name = deps.settings, deps.limits, adapter.name
    lock = limits.lock(name)
    try:
        # A request waits for its turn no longer than it has left.
        await asyncio.wait_for(lock.acquire(), max(0.0, _time_left(run, deps)))
    except asyncio.TimeoutError:
        _give_up(run)
        return None
    try:
        if limits.breaker_open(name) or not limits.budget_ok(name) or not run.allows(name):
            return None
        wait = limits.pace_wait(name)
        if wait >= _time_left(run, deps):
            _give_up(run)
            return None
        if wait > 0:
            await limits.sleep(wait)
            # The wait let other things happen: look again before calling.
            if limits.breaker_open(name) or not limits.budget_ok(name) or not run.allows(name):
                return None
            if _time_left(run, deps) <= 0:
                _give_up(run)
                return None
        if run.system:
            limits.alert_spend(name)
        else:
            try:
                limits.charge(run.session_id, run.ip, 1)
            except QuotaExceeded as exc:
                run.out_of_quota = exc
                run.retryable = True
                return None
        limits.mark_called(name)
        run.calls += 1
        if limits.spend(name):
            alerts.append(("Budget at 80%", f"FYI: {name} has used 80% of its request budget."))
        try:
            listings, capped = await adapter.search(
                run.req.channel, cell_ring(cell, s), cell_bbox(cell, s), run.req.filters, run.region
            )
        except Blocked as exc:
            hours = limits.record_block(name) / 3600
            log.warning("blocked by %s: %s", name, exc)
            alerts.append(("Source blocked", f"FYI: {name} refused a request. Paused for {hours:g} h; no action needed."))
            return None
        except SourceError as exc:
            log.warning("error from %s: %s", name, exc)
            run.retryable = True
            return None
        finally:
            # a lookup can make several requests (pages, details, a second transport): the next
            # lookup waits a full pace from the last of them, not from the first
            limits.mark_done(name)
        _, applied = upstream(name, run.req.channel, run.req.filters.more)
        if applied:
            # the source chose these homes for these filters: they pass them, whatever their listings say
            stamps = [f"ok:{i}" for i in applied]
            listings = [h.model_copy(update={"tags": sorted(set(h.tags or ()) | set(stamps))}) for h in listings]
        now = deps.clock()
        await asyncio.to_thread(deps.store.put_cell, run.region.id, run.key, cell, listings, name, now, capped)
        limits.record_success(name)
        return CachedCell(listings, name, now, capped)
    finally:
        lock.release()


async def _fetch(cell: Cell, run: _Run, deps: Deps) -> CachedCell | None:
    """The cell from the first source that is healthy and answers."""
    s, limits = deps.settings, deps.limits
    max_calls = s.max_upstream_calls if run.max_calls is None else run.max_calls
    for adapter in run.adapters:
        if limits.breaker_open(adapter.name) or not limits.budget_ok(adapter.name) or not run.allows(adapter.name):
            continue
        if run.stopped() or run.calls >= max_calls or _time_left(run, deps) <= 0:
            run.retryable = True
            return None
        if not run.system:
            try:
                limits.check_quota(run.session_id, run.ip)
            except QuotaExceeded as exc:
                run.out_of_quota = exc
                run.retryable = True
                return None
        alerts: list[tuple[str, str]] = []
        try:
            fetched = await _ask(adapter, cell, run, deps, alerts)
        finally:
            for title, message in alerts:  # sent after the source's lock is released
                await deps.notify(title, message)
        if fetched is not None or run.stopped():
            return fetched
    return None


async def _fill(cell: Cell, run: _Run, deps: Deps) -> CachedCell | None:
    """A missing cell: from another request already fetching it, else fetched here."""
    s, store = deps.settings, deps.store
    slot = (run.region.id, run.key, cell)
    while (other := deps.inflight.get(slot)) is not None:
        try:
            shared = await asyncio.wait_for(asyncio.shield(other), max(0.0, _time_left(run, deps)))
        except asyncio.TimeoutError:
            _give_up(run)
            return None
        if shared is not None:
            return shared  # nothing is charged for it: the other request paid
        # The other request could not get it (its quota, a block, an error): try for ourselves.
    mine: asyncio.Future = asyncio.get_running_loop().create_future()
    deps.inflight[slot] = mine
    result: CachedCell | None = None
    try:
        # It may have been stored since this lookup read the cache.
        cached = await asyncio.to_thread(store.get_cell, run.region.id, run.key, cell)
        if cached and deps.clock() - cached.fetched_at < s.cache_fresh_s:
            result = cached
        else:
            result = await _fetch(cell, run, deps)
        return result
    finally:
        del deps.inflight[slot]
        mine.set_result(result)


def _assemble(
    run: _Run, cells: list[Cell], used: dict[Cell, CachedCell], poly, deps: Deps
) -> tuple[SearchResponse, str]:
    """The response and its log line. Synchronous and possibly slow: runs in a worker thread."""
    req = run.req
    missing = [c for c in cells if c not in used]
    homes = []
    without: Counter = Counter()
    for h in trim((h for c in cells if c in used for h in used[c].listings), poly):
        if not _matches_basic(h, req.filters):
            continue
        failed = fails(h, req.filters)
        if not failed:
            homes.append(h)
        elif len(failed) == 1:
            without[failed[0]] += 1
    # filters a source that served part of the area couldn't apply, and we can't check ourselves
    asked = active(req.filters)
    unchecked = sorted(
        {
            k
            for c in used.values()
            for k, v in asked.items()
            if v != "hide" and not ours(CATALOGUE[k]) and k not in upstream(c.source, req.channel, {k: v})[1]
        }
    )
    source = Counter(c.source for c in used.values()).most_common(1)[0][0]
    adapter = deps.adapters.get(source)
    attribution = adapter.attribution if adapter else {"text": f"Listings via {source}", "url": ""}
    response = SearchResponse(
        source=source,
        fetchedAt=_iso(min(c.fetched_at for c in used.values())),
        cached=run.calls == 0,
        partial=bool(missing) and run.retryable,
        incomplete=bool(missing),
        truncated=any(c.capped for c in used.values()),
        fields=[name for name in OPTIONAL_FIELDS if any(getattr(h, name) is not None for h in homes)],
        attribution=Attribution(**attribution),
        listings=homes,
        without=dict(without) or None,
        unchecked=unchecked or None,
        lookupsLeft=deps.limits.session_left(run.session_id),
    )
    line = (
        f"{_iso(run.started)} ip={run.ip} session={run.session_id} region={run.region.id} {run.key} "
        f"cells={len(used)}/{len(cells)} fetched={run.calls} source={source} count={len(homes)}"
    )
    return response, line


async def _mark_bait(used: dict[Cell, CachedCell], run: _Run, deps: Deps) -> dict[Cell, CachedCell]:
    """The cells with each possible bait listing tagged `bait`, its evidence in `extra.bait`. Never fails a lookup."""
    homes = [h for c in used.values() for h in c.listings]
    budget = min(deps.settings.bait_check_s, _time_left(run, deps) - 1)
    try:
        found = await assess(homes, run.region.id, deps.store, deps.addresses, budget)
    except Exception as exc:  # the check is a help, not a gate: listings still show without it
        log.warning("bait check failed: %s: %s", type(exc).__name__, exc)
        return used
    if not found:
        return used

    def mark(h: Listing) -> Listing:
        if h.id not in found:
            return h
        return h.model_copy(update={"tags": sorted(set(h.tags or ()) | {"bait"}), "extra": {**(h.extra or {}), "bait": found[h.id]}})

    return {c: CachedCell([mark(h) for h in cc.listings], cc.source, cc.fetched_at, cc.capped) for c, cc in used.items()}


async def lookup(req: SearchRequest, session_id: str, ip: str, deps: Deps) -> SearchResponse:
    s, store, limits = deps.settings, deps.store, deps.limits
    region, adapters = deps.region_adapters(req.region, req.channel)
    started = deps.clock()
    first = adapters[0].name
    key = filters_key(req.channel, req.filters, upstream(first, req.channel, req.filters.more)[1])
    # the same question without what we can apply ourselves: an uncapped answer to it holds every home we need
    base = filters_key(req.channel, req.filters, base_ids(first, req.channel, req.filters.more))

    def plan():
        """Geometry and cache reads: synchronous, so off the event loop."""
        shape = validate_polygon(req.polygon, region, s)
        covering = cells_for(shape, s)
        found = {}
        for cell in covering:
            cached = store.get_cell(region.id, key, cell)
            if base != key and not (cached and started - cached.fetched_at < s.cache_fresh_s):
                wider = store.get_cell(region.id, base, cell)
                if wider and not wider.capped and started - wider.fetched_at < s.cache_fresh_s:
                    cached = wider
            found[cell] = cached
        return shape, covering, found

    poly, cells, cache = await asyncio.to_thread(plan)

    used: dict[Cell, CachedCell] = {}
    stale: dict[Cell, CachedCell] = {}
    pending = []
    for cell in cells:
        cached = cache[cell]
        age = started - cached.fetched_at if cached else None
        if cached and age < s.cache_fresh_s:
            used[cell] = cached
            continue
        if cached and age < s.cache_stale_s:
            stale[cell] = cached
        pending.append(cell)

    run = _Run(req, session_id, ip, region, adapters, key, started)
    for cell in pending:
        fetched = await _fill(cell, run, deps)
        if fetched is not None:
            used[cell] = fetched
        elif cell in stale:
            used[cell] = stale[cell]

    if not used:
        if run.out_of_quota:
            raise run.out_of_quota
        if run.retryable:
            raise Unavailable(60)
        waits = [limits.breaker_remaining(a.name) for a in adapters if limits.breaker_open(a.name)]
        if store.incr("alert:all-down", _iso(started)[:13]) == 1:
            await deps.notify("Every source down", f"ACTION: no listings source is available for {region.id}.")
        raise Unavailable(int(min(waits)) + 1 if waits else 3600)

    if req.channel == "rent" and deps.addresses is not None:
        used = await _mark_bait(used, run, deps)
    response, line = await asyncio.to_thread(_assemble, run, cells, used, poly, deps)
    if run.calls:
        store.log(line)
        log.info(line)
    else:
        # Nothing was asked of a source: no row in the log table for a cache hit.
        log.debug(line)
    return response


async def fill_cells(req: SearchRequest, cells: list[Cell], caller: Caller, deps: Deps) -> dict[Cell, CachedCell]:
    """The cells an alert needs, fresh from the cache or fetched now, for the service's own caller: no visitor
    quota, no per-request cap on calls, a long deadline; each source only when `caller.allow` says so.

    A cell that couldn't be had today (a source paused, out of its share, in reserve) is left out: it is not
    served from an old copy, so an alert never compares against homes it hasn't seen fresh.
    """
    s, store = deps.settings, deps.store
    region, adapters = deps.region_adapters(req.region, req.channel)
    first = adapters[0].name
    key = filters_key(req.channel, req.filters, upstream(first, req.channel, req.filters.more)[1])
    base = filters_key(req.channel, req.filters, base_ids(first, req.channel, req.filters.more))
    started = deps.clock()
    run = _Run(req, "alerts", "alerts", region, adapters, key, started, caller=caller,
               deadline_s=ALERT_DEADLINE_S, max_calls=10**9)
    got: dict[Cell, CachedCell] = {}
    for cell in cells:
        cached = await asyncio.to_thread(store.get_cell, region.id, key, cell)
        if base != key and not (cached and started - cached.fetched_at < s.cache_fresh_s):
            wider = await asyncio.to_thread(store.get_cell, region.id, base, cell)
            if wider and not wider.capped and started - wider.fetched_at < s.cache_fresh_s:
                cached = wider
        if cached and deps.clock() - cached.fetched_at < s.cache_fresh_s:
            got[cell] = cached
            continue
        fetched = await _fill(cell, run, deps)
        if fetched is not None:
            got[cell] = fetched
    return got


def cells_key(req: SearchRequest, deps: Deps) -> str:
    """The cache key a request's cells are fetched under (two alerts share a fetch when theirs match)."""
    _, adapters = deps.region_adapters(req.region, req.channel)
    return filters_key(req.channel, req.filters, upstream(adapters[0].name, req.channel, req.filters.more)[1])
