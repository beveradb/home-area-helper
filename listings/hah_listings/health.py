"""Does each source still return homes? A daily check, so a source that changes its site reaches
Andrew within a day even when no visitor reports it (2026-12-13).

For each source, at most once a day (RentCast, a metered API with 50 calls a month: once a week):
- if visitors got homes from it in that time (the cell cache says so), that is the answer: nothing is asked;
- if its breaker is open or its budget spent, it is left alone (the block or budget alert already went);
- otherwise one lookup of one cell at a busy spot (`PROBES`), through the same path as a visitor's
  (`service._ask`: the source's lock, pace, budget, breaker; the answer is cached for visitors).

Two failed checks in a row (no homes, an error or a block), three hours apart, send one alert; the
next success sends one "working again". Nothing repeats nightly. `/healthz` shows each source's state.
"""

from __future__ import annotations

import asyncio
import logging
import math
from dataclasses import dataclass
from datetime import datetime, timezone

from .catalogue import upstream
from .config import REGIONS
from .geo import Cell, filters_key
from .models import Filters, SearchRequest

log = logging.getLogger("hah_listings")

DAY_S = 86400
RETRY_S = 3 * 3600  # after a failed check, the next one comes this soon
FAILS_TO_ALERT = 2
TICK_S = 600  # how often the loop looks for a source that is due
START_DELAY_S = 300  # a deploy's restart doesn't start with a burst
EVERY_S = {"rentcast": 7 * DAY_S}


@dataclass(frozen=True)
class Probe:
    region: str
    lon: float
    lat: float
    place: str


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
    "homeq": Probe("se", 18.0686, 59.3293, "Stockholm"),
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
        return await self._record(source, now, homes=homes, ok=bool(homes), via="probe")

    async def _probe(self, source: str, probe: Probe) -> int | None:
        """One cell's homes from the source, or None when it errored, refused or wasn't asked."""
        from .service import _Run, _ask  # the visitor's path, unchanged

        deps = self.deps
        region = deps.regions[probe.region]
        channel = probe_channel(source, probe.region)
        cell = probe_cell(probe, deps.settings.cell_deg)
        key = filters_key(channel, Filters(), upstream(source, channel, None)[1])
        req = SearchRequest(region=region.id, channel=channel, polygon={"type": "Polygon", "coordinates": []})
        day = int(deps.clock() // DAY_S)
        run = _Run(req, f"health-{day}", f"health:{source}", region, [deps.adapters[source]], key, deps.clock())
        alerts: list[tuple[str, str]] = []
        try:
            got = await _ask(deps.adapters[source], cell, run, deps, alerts)
        except Exception as exc:  # a check must never take the service down
            log.warning("health check of %s failed: %s", source, type(exc).__name__)
            return None
        finally:
            for title, message in alerts:
                await deps.notify(title, message)
        return None if got is None else len(got.listings)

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
        """Check every source that is due, one after another."""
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
