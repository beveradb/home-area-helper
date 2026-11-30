"""Lookup: cover the polygon with cells, fill the missing ones from the first healthy source."""

from __future__ import annotations

import logging
import time
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Awaitable, Callable

from .adapters.base import Adapter, Blocked, SourceError
from .config import REGIONS, RegionConfig, Settings
from .geo import cell_bbox, cell_ring, cells_for, filters_key, trim, validate_polygon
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

    def region_adapters(self, region_id: str) -> tuple[RegionConfig, list[Adapter]]:
        region = self.regions.get(region_id)
        found = [self.adapters[n] for n in region.adapters if n in self.adapters] if region else []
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


def matches(home: Listing, f: Filters) -> bool:
    """Filters applied in the service. A home with an unknown value is kept, not hidden."""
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


async def lookup(req: SearchRequest, session_id: str, ip: str, deps: Deps) -> SearchResponse:
    s, store, limits = deps.settings, deps.store, deps.limits
    region, adapters = deps.region_adapters(req.region)
    poly = validate_polygon(req.polygon, region, s)
    cells = cells_for(poly, s)
    key = filters_key(req.channel, req.filters)
    started = deps.clock()

    used: dict[tuple[int, int], CachedCell] = {}
    stale: dict[tuple[int, int], CachedCell] = {}
    pending = []
    for cell in cells:
        cached = store.get_cell(region.id, key, cell)
        age = started - cached.fetched_at if cached else None
        if cached and age < s.cache_fresh_s:
            used[cell] = cached
            continue
        if cached and age < s.cache_stale_s:
            stale[cell] = cached
        pending.append(cell)

    calls = 0
    retryable = False  # a missing cell that repeating the request could fetch
    out_of_quota: QuotaExceeded | None = None
    for cell in pending:
        fetched = None
        for adapter in adapters:
            if limits.breaker_open(adapter.name) or not limits.budget_ok(adapter.name):
                continue
            if out_of_quota or calls >= s.max_upstream_calls or deps.clock() - started >= s.deadline_s:
                retryable = True
                break
            try:
                limits.charge(session_id, ip, 1)
            except QuotaExceeded as exc:
                out_of_quota = exc
                retryable = True
                break
            await limits.pace(adapter.name)
            calls += 1
            if limits.spend(adapter.name):
                await deps.notify("Budget at 80%", f"FYI: {adapter.name} has used 80% of its request budget.")
            try:
                listings, capped = await adapter.search(
                    req.channel, cell_ring(cell, s), cell_bbox(cell, s), req.filters, region
                )
            except Blocked as exc:
                hours = limits.record_block(adapter.name) / 3600
                log.warning("blocked by %s: %s", adapter.name, exc)
                await deps.notify(
                    "Source blocked", f"FYI: {adapter.name} refused a request. Paused for {hours:g} h; no action needed."
                )
                continue
            except SourceError as exc:
                log.warning("error from %s: %s", adapter.name, exc)
                retryable = True
                continue
            now = deps.clock()
            store.put_cell(region.id, key, cell, listings, adapter.name, now, capped)
            limits.record_success(adapter.name)
            fetched = CachedCell(listings, adapter.name, now, capped)
            break
        if fetched is not None:
            used[cell] = fetched
        elif cell in stale:
            used[cell] = stale[cell]

    missing = [c for c in cells if c not in used]
    if not used:
        if out_of_quota:
            raise out_of_quota
        if retryable:
            raise Unavailable(60)
        waits = [limits.breaker_remaining(a.name) for a in adapters if limits.breaker_open(a.name)]
        if store.incr("alert:all-down", _iso(started)[:13]) == 1:
            await deps.notify("Every source down", f"ACTION: no listings source is available for {region.id}.")
        raise Unavailable(int(min(waits)) + 1 if waits else 3600)

    homes = [h for h in trim((h for c in cells if c in used for h in used[c].listings), poly) if matches(h, req.filters)]
    source = Counter(c.source for c in used.values()).most_common(1)[0][0]
    adapter = deps.adapters.get(source)
    attribution = adapter.attribution if adapter else {"text": f"Listings via {source}", "url": ""}
    response = SearchResponse(
        source=source,
        fetchedAt=_iso(min(c.fetched_at for c in used.values())),
        cached=calls == 0,
        partial=bool(missing) and retryable,
        truncated=any(c.capped for c in used.values()),
        fields=[name for name in OPTIONAL_FIELDS if any(getattr(h, name) is not None for h in homes)],
        attribution=Attribution(**attribution),
        listings=homes,
    )
    line = (
        f"{_iso(started)} ip={ip} session={session_id} region={region.id} {key} "
        f"cells={len(used)}/{len(cells)} fetched={calls} source={source} count={len(homes)}"
    )
    store.log(line)
    log.info(line)
    return response
