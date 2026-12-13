"""Does each source still return homes? A daily check, so a source that changes its site reaches
Andrew within a day even when no visitor reports it (2026-12-13).

For each source, at most once a day (RentCast, a metered API with 50 calls a month: once a week):
- if visitors got homes from it in that time (the cell cache says so), that is the answer: nothing is asked;
- if its breaker is open or its budget spent, it is left alone (the block or budget alert already went);
- otherwise one lookup of one cell at a busy spot (`PROBES`), under the visitor's rules (the source's
  lock, pace, budget and breaker) but charging no visitor's quota and writing nothing to the cache.
Not between 06:00 and 07:30 UTC, while the live checks' contract run uses the sources.

Two failed checks in a row (no homes, an error or a block), three hours apart, send one alert; the
next success sends one "working again". Nothing repeats nightly. `/healthz` shows each source's state.
"""

from __future__ import annotations

import asyncio
import logging
import math
from dataclasses import dataclass
from datetime import datetime, timezone

from .adapters.base import Blocked, SourceError
from .config import REGIONS
from .geo import Cell, cell_bbox, cell_ring
from .models import Filters

log = logging.getLogger("hah_listings")

DAY_S = 86400
RETRY_S = 3 * 3600  # after a failed check, the next one comes this soon
FAILS_TO_ALERT = 2
TICK_S = 600  # how often the loop looks for a source that is due
START_DELAY_S = 300  # a deploy's restart doesn't start with a burst
EVERY_S = {"rentcast": 7 * DAY_S}
LOCK_WAIT_S = 60  # a visitor's lookup holding the source this long: try again at the next tick
PROBE_TIMEOUT_S = 60
NOT_ASKED = "not asked"
# Not while the live checks' contract run (06:30 UTC, .github/workflows/live-checks.yml) uses the sources.
QUIET_UTC = (6.0, 7.5)


@dataclass(frozen=True)
class Probe:
    region: str
    lon: float
    lat: float
    place: str
    channel: str | None = None  # a source that lists one kind only, where its region doesn't say so


# One busy spot per source, in a region that uses it: a city centre where a 0.05° cell always has homes.
PROBES: dict[str, Probe] = {
    "bienici": Probe("fr", 2.3522, 48.8566, "Paris"),
    "boligportal": Probe("dk", 12.5683, 55.6761, "Copenhagen"),
    "boligsiden": Probe("dk", 12.5683, 55.6761, "Copenhagen"),
    "casasapo": Probe("pt", -9.1393, 38.7223, "Lisbon"),
    "casasyterrenos": Probe("mx", -103.3496, 20.6597, "Guadalajara"),
    "centaline": Probe("hk", 114.1694, 22.3193, "Mong Kok"),
    "city24": Probe("ee", 24.7536, 59.4370, "Tallinn"),
    "daft": Probe("ie", -6.2603, 53.3498, "Dublin"),
    "flatfox": Probe("ch", 8.5417, 47.3769, "Zürich"),
    "fotocasa": Probe("es", -3.7038, 40.4168, "Madrid"),
    "funda": Probe("nl", 4.9041, 52.3676, "Amsterdam"),
    "goplaceit": Probe("cl", -70.6100, -33.4300, "Providencia, Santiago"),
    "homeq": Probe("se", 18.0686, 59.3293, "Stockholm", channel="rent"),  # rentals only (homeq.py)
    "homesnz": Probe("nz", 174.7633, -36.8485, "Auckland"),
    "immoscout": Probe("de", 13.4050, 52.5200, "Berlin"),
    "inmuebles24": Probe("mx", -99.1650, 19.4150, "Roma, Mexico City"),
    "ninetynine": Probe("sg", 103.8333, 1.3048, "Orchard, Singapore"),
    "oikotie": Probe("fi", 24.9384, 60.1699, "Helsinki"),
    "otodom": Probe("pl", 21.0122, 52.2297, "Warsaw"),
    "portalinmobiliario": Probe("cl", -70.6100, -33.4300, "Providencia, Santiago"),
    "propertypal": Probe("nir", -5.9301, 54.5973, "Belfast"),
    "quintoandar": Probe("br", -46.6800, -23.5600, "Pinheiros, São Paulo"),
    "realtor": Probe("us-tx", -97.7431, 30.2672, "Austin"),
    "redfin": Probe("us-tx", -97.7431, 30.2672, "Austin"),
    "rentcast": Probe("us-tx", -97.7431, 30.2672, "Austin"),
    "sreality": Probe("cz", 14.4378, 50.0755, "Prague"),
    "subito": Probe("it", 9.1900, 45.4642, "Milan"),
    "viewau": Probe("au", 151.2093, -33.8688, "Sydney"),
    "willhaben": Probe("at", 16.3738, 48.2082, "Vienna"),
    "zapimoveis": Probe("br", -46.6800, -23.5600, "Pinheiros, São Paulo"),
}


def _iso(ts: float | None) -> str | None:
    return datetime.fromtimestamp(ts, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ") if ts else None


def probe_cell(p: Probe, cell_deg: float) -> Cell:
    return (math.floor(p.lon / cell_deg), math.floor(p.lat / cell_deg))


def probe_channel(source: str, region_id: str) -> str:
    """The channel to ask: buying, unless the source only lists rentals there."""
    if (p := PROBES.get(source)) and p.channel:
        return p.channel
    served = REGIONS[region_id].channels.get(source, ("buy", "rent"))
    return "buy" if "buy" in served else served[0]


class Health:
    """The checks' state, kept in the store (table `health`) so a restart neither repeats nor forgets them."""

    def __init__(self, deps):
        self.deps = deps

    def due(self, source: str, now: float) -> bool:
        row = self.deps.store.get_health(source)
        if row is None:
            return True
        every = RETRY_S if row["failures"] else EVERY_S.get(source, DAY_S)
        return now - row["checked_at"] >= every

    async def check(self, source: str) -> str:
        """Check one source now. Returns its state: ok, failing, paused or unchecked."""
        deps = self.deps
        now = deps.clock()
        adapter = deps.adapters.get(source)
        probe = PROBES.get(source)
        if adapter is None or probe is None:
            return "unchecked"
        window = EVERY_S.get(source, DAY_S)
        seen = await asyncio.to_thread(deps.store.last_homes, source)
        if seen is not None and now - seen < window:
            return await self._record(source, now, homes=None, ok=True, via="visitors")
        if deps.limits.breaker_open(source) or not deps.limits.budget_ok(source):
            return await self._record(source, now, homes=None, ok=None, via="paused")
        homes = await self._probe(source, probe)
        if homes == NOT_ASKED:
            return await self._record(source, now, homes=None, ok=None, via="paused")
        return await self._record(source, now, homes=homes, ok=bool(homes), via="probe")

    async def _probe(self, source: str, probe: Probe) -> int | None | str:
        """How many homes the source returns for one cell; None when it errored or refused; NOT_ASKED
        when its turn didn't come (another lookup held it too long, or it became paused).

        The visitor's rules, without a visitor's side effects: the source's lock, pace, budget and
        breaker apply (a block opens the breaker and alerts, as for a visitor), but no visitor's
        quota is charged and nothing is written to the cache (a probe's answer must never replace
        the cell a region's first source filled).
        """
        deps = self.deps
        limits, s = deps.limits, deps.settings
        adapter = deps.adapters[source]
        region = deps.regions[probe.region]
        channel = probe_channel(source, probe.region)
        cell = probe_cell(probe, s.cell_deg)
        lock = limits.lock(source)
        try:
            await asyncio.wait_for(lock.acquire(), LOCK_WAIT_S)
        except asyncio.TimeoutError:
            return NOT_ASKED
        alerts: list[tuple[str, str]] = []
        try:
            if limits.breaker_open(source) or not limits.budget_ok(source):
                return NOT_ASKED
            wait = limits.pace_wait(source)
            if wait > 0:
                await limits.sleep(wait)
            limits.mark_called(source)
            if limits.spend(source):
                alerts.append(("Budget at 80%", f"FYI: {source} has used 80% of its request budget."))
            try:
                listings, _ = await asyncio.wait_for(
                    adapter.search(channel, cell_ring(cell, s), cell_bbox(cell, s), Filters(), region), PROBE_TIMEOUT_S
                )
            except Blocked as exc:
                hours = limits.record_block(source) / 3600
                log.warning("health: blocked by %s: %s", source, exc)
                alerts.append(("Source blocked", f"FYI: {source} refused a request. Paused for {hours:g} h; no action needed."))
                return None
            except (SourceError, asyncio.TimeoutError) as exc:
                log.warning("health: error from %s: %s", source, type(exc).__name__)
                return None
            except Exception as exc:  # a check must never take the service down
                log.warning("health: %s failed: %s", source, type(exc).__name__)
                return None
            finally:
                limits.mark_done(source)
            limits.record_success(source)
            return len(listings)
        finally:
            lock.release()
            for title, message in alerts:
                await deps.notify(title, message)

    async def _record(self, source: str, now: float, homes: int | None, ok: bool | None, via: str) -> str:
        deps = self.deps
        row = deps.store.get_health(source) or {"failures": 0, "alerted": 0}
        failures, alerted = row["failures"], row["alerted"]
        if ok is None:  # paused: not a failure, not a success
            state = "paused"
        elif ok:
            state, failures = "ok", 0
            if alerted:
                alerted = 0
                await deps.notify(f"{source} returns homes again", f"FYI: {source} returned homes again ({via}). No action needed.")
        else:
            state, failures = "failing", failures + 1
            if failures >= FAILS_TO_ALERT and not alerted:
                alerted = 1
                place = PROBES[source].place
                await deps.notify(
                    f"No homes from {source}",
                    f"{source} gave no homes for {place} in {failures} checks, {RETRY_S // 3600} h apart "
                    f"({'no homes' if homes == 0 else 'an error or a refusal'}). It may have changed its site. "
                    "See /healthz and the service log.",
                )
        await asyncio.to_thread(deps.store.put_health, source, now, homes, failures, alerted, state, via)
        log.info("health %s: %s (%s, homes=%s)", source, state, via, homes)
        return state

    def summary(self) -> dict[str, dict]:
        out = {}
        for source in self.deps.adapters:
            row = self.deps.store.get_health(source)
            out[source] = (
                {"state": row["state"], "via": row["via"], "homes": row["homes"], "checked": _iso(row["checked_at"])}
                if row
                else {"state": "unchecked"}
            )
        return out

    async def run_due(self) -> None:
        """Check every source that is due, one after another (none in the live checks' window)."""
        hour = (self.deps.clock() % DAY_S) / 3600
        if QUIET_UTC[0] <= hour < QUIET_UTC[1]:
            return
        for source in list(self.deps.adapters):
            if self.due(source, self.deps.clock()):
                await self.check(source)

    async def loop(self) -> None:
        await asyncio.sleep(START_DELAY_S)
        while True:
            try:
                await self.run_due()
            except Exception as exc:
                log.warning("health loop: %s", type(exc).__name__)
            await asyncio.sleep(TICK_S)
