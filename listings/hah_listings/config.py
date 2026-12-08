"""Settings (every tunable default in one place) and per-region configuration."""

from __future__ import annotations

import os
from dataclasses import dataclass, field, fields, replace

ENV_PREFIX = "HAH_LISTINGS_"

# Secrets are read from these bare environment variables and nowhere else.
SECRET_ENV = {
    "turnstile_secret": "TURNSTILE_SECRET",
    "session_key": "SESSION_KEY",
    "rentcast_key": "RENTCAST_KEY",
    "ntfy_token": "NTFY_TOKEN",
    "proxyempire_proxy": "PROXYEMPIRE_PROXY",
    "firecrawl_key": "FIRECRAWL_API_KEY",
    "traveltime_app_id": "TRAVELTIME_APP_ID",
    "traveltime_key": "TRAVELTIME_API_KEY",
    "admin_token": "ADMIN_TOKEN",
}


@dataclass(frozen=True)
class Settings:
    # Cells and request shape
    cell_deg: float = 0.05
    max_cells: int = 16
    # Refused from the polygon's bounding box alone, before any per-cell geometry is done.
    max_bbox_cells: int = 256
    max_upstream_calls: int = 4
    deadline_s: float = 20
    max_vertices: int = 2000
    max_body_bytes: int = 64 * 1024
    # Cache
    cache_fresh_s: int = 12 * 3600
    cache_stale_s: int = 7 * 86400
    # Sessions and quotas (counted in upstream calls)
    session_ttl_s: int = 30 * 60
    session_quota: int = 30
    ip_daily_quota: int = 120
    # Request rates (in memory, per process) and load
    listings_rate_per_min: int = 30  # /v1/listings, per session
    listings_ip_rate_per_min: int = 60  # /v1/listings, per client address
    session_rate_per_10min: int = 10  # /v1/session, per client address
    check_rate_per_min: int = 60  # /v1/check, per client address
    max_concurrent_lookups: int = 4
    lookup_queue_s: float = 5  # how long an excess lookup waits for a slot before 503 busy
    # Politeness to sources
    pace_s: float = 2.0
    pace_jitter_s: float = 0.5
    budget_redfin: int = 400
    budget_realtor: int = 200
    budget_rentcast_month: int = 50
    # Funda counts lookups (cells), like the others; each may fetch up to funda_max_pages result pages
    # of 15 homes, paced like separate calls (pace_s), so at most 3 page requests a lookup
    budget_funda: int = 300
    funda_max_pages: int = 3
    # homes.co.nz counts lookups (cells) too; one answer holds up to source_cap homes, and a busier cell
    # is asked for a second page, paced like a separate call (pace_s)
    budget_homesnz: int = 300
    homesnz_max_pages: int = 2
    # view.com.au counts lookups (cells): one page request each, holding the search's first 200 homes
    budget_viewau: int = 300
    # Oikotie counts lookups (cells). It takes no box: a lookup searches the postcodes near the cell
    # (those whose point is within oikotie_reach_km of it, nearest first, at most oikotie_max_postcodes),
    # up to oikotie_max_pages pages of 200 homes, paced pace_s apart. A postcode's id is one small request
    # the first time it is met, and the page's tokens one more when the ones held are older than
    # oikotie_token_ttl_s; those are oikotie_pause_s apart
    budget_oikotie: int = 200
    oikotie_max_postcodes: int = 8
    oikotie_reach_km: float = 1.0
    oikotie_max_pages: int = 2
    oikotie_token_ttl_s: int = 600
    oikotie_pause_s: float = 0.5
    # HomeQ (rentals only) counts lookups (cells): one answer holds up to 200 homes, and a busier cell is
    # asked for a second page, paced like a separate call (pace_s)
    budget_homeq: int = 300
    homeq_max_pages: int = 2
    # How a scraped source's pages are fetched, in order (transport.py): direct, proxyempire, firecrawl.
    # A transport without its secret is left out. A refusal rests that transport (breaker steps) and the next is tried.
    transports_funda: tuple[str, ...] = ("direct", "proxyempire", "firecrawl")
    # Paid transports' daily budgets: ProxyEmpire in kB received (a Funda page is ~190 kB; ~$2.85-3.50/GB),
    # Firecrawl in credits (1 a page). Both alert at 80%.
    budget_proxyempire: int = 150_000
    budget_firecrawl: int = 200
    # Firecrawl takes ~12 s a page: one results page a lookup keeps inside deadline_s
    firecrawl_max_pages: int = 1
    firecrawl_timeout_s: float = 30
    breaker_steps_s: tuple[int, ...] = (3600, 6 * 3600, 24 * 3600)
    source_cap: int = 350
    upstream_timeout_s: float = 10
    # Possible bait listings (bait.py): our own address data, and how long a lookup may spend checking addresses
    data_url: str = "https://data.homearea.info"
    bait_check_s: float = 6
    # Metered third-party APIs (guarded.py), in the provider's units. TravelTime: a hit per search;
    # its free tier allows 100 a month (and 120 a minute). Our caps leave room to spare (Andrew, 2026-12-07).
    guard_traveltime_day: int = 10
    guard_traveltime_month: int = 90
    guard_pace_s: float = 2.0
    guard_timeout_s: float = 120
    # Housekeeping
    log_retention_days: int = 14
    cors_origins: tuple[str, ...] = (
        "https://homearea.info",
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:4173",
    )
    db: str = "/data/listings.sqlite"
    # Development mode: any non-empty Turnstile token is accepted when no secret is set.
    dev: bool = False
    # When set, siteverify's `hostname` must be one of these.
    turnstile_hostnames: tuple[str, ...] = ()
    ntfy_url: str = "https://notify.beveradb.com/homelab-andrew"
    # Secrets: environment only, never shown in repr or logs.
    turnstile_secret: str | None = field(default=None, repr=False)
    session_key: str | None = field(default=None, repr=False)
    rentcast_key: str | None = field(default=None, repr=False)
    ntfy_token: str | None = field(default=None, repr=False)
    proxyempire_proxy: str | None = field(default=None, repr=False)  # host:port:user:password
    firecrawl_key: str | None = field(default=None, repr=False)
    traveltime_app_id: str | None = field(default=None, repr=False)
    traveltime_key: str | None = field(default=None, repr=False)
    # Bearer token for the operator's endpoints (/v1/traveltime/*): scripts, not visitors
    admin_token: str | None = field(default=None, repr=False)

    def budget(self, source: str) -> tuple[int | None, str]:
        """The request budget for a source and its window ("day" or "month")."""
        if source == "rentcast":
            return self.budget_rentcast_month, "month"
        return getattr(self, f"budget_{source}", None), "day"


def _parse(raw: str, default: object) -> object:
    if isinstance(default, bool):
        return raw.strip().lower() in ("1", "true", "yes", "on")
    if isinstance(default, int):
        return int(raw)
    if isinstance(default, float):
        return float(raw)
    if isinstance(default, tuple):
        parts = [p.strip() for p in raw.split(",") if p.strip()]
        if default and isinstance(default[0], int):
            return tuple(int(p) for p in parts)
        return tuple(parts)
    return raw


def load_settings(env: dict[str, str] | None = None) -> Settings:
    """Defaults overridden by HAH_LISTINGS_<FIELD> variables; secrets from their own names."""
    env = os.environ if env is None else env
    base = Settings()
    changes: dict[str, object] = {}
    for f in fields(Settings):
        if f.name in SECRET_ENV:
            value = (env.get(SECRET_ENV[f.name]) or "").strip()
            if value:
                changes[f.name] = value
            continue
        raw = env.get(ENV_PREFIX + f.name.upper())
        if raw is not None and raw != "":
            changes[f.name] = _parse(raw, getattr(base, f.name))
    return replace(base, **changes)


@dataclass(frozen=True)
class RegionConfig:
    id: str
    bbox: tuple[float, float, float, float]  # west, south, east, north
    adapters: list[str]
    redfin_market: str | None
    currency: str


REGIONS: dict[str, RegionConfig] = {
    # South Carolina plus a 30-mile buffer.
    "us-sc": RegionConfig(
        id="us-sc",
        bbox=(-83.9, 31.6, -78.0, 35.7),
        adapters=["redfin", "realtor", "rentcast"],
        redfin_market="south-carolina",
        currency="USD",
    ),
    # North Carolina plus a 30-mile buffer (the bounds of the ring its data is clipped to:
    # pipeline/hah/regions/us_nc.py).
    "us-nc": RegionConfig(
        id="us-nc",
        bbox=(-84.9, 33.4, -75.2, 37.05),
        adapters=["redfin", "realtor", "rentcast"],
        redfin_market="north-carolina",
        currency="USD",
    ),
    # Texas plus a 30-mile buffer (the bounds of the ring its data is clipped to:
    # pipeline/hah/regions/us_tx.py).
    "us-tx": RegionConfig(
        id="us-tx",
        bbox=(-107.23, 25.24, -92.87, 37.06),
        adapters=["redfin", "realtor", "rentcast"],
        redfin_market="texas",
        currency="USD",
    ),
    # New York plus a 30-mile buffer (the bounds of the ring its data is clipped to:
    # pipeline/hah/regions/us_ny.py).
    "us-ny": RegionConfig(
        id="us-ny",
        bbox=(-80.41, 40.0, -71.2, 45.15),
        adapters=["redfin", "realtor", "rentcast"],
        redfin_market="new-york",
        currency="USD",
    ),
    # California plus a 30-mile buffer (the bounds of the ring its data is clipped to:
    # pipeline/hah/regions/us_ca.py).
    "us-ca": RegionConfig(
        id="us-ca",
        bbox=(-125.1, 32.23, -113.5, 42.54),
        adapters=["redfin", "realtor", "rentcast"],
        redfin_market="california",
        currency="USD",
    ),
    # The Netherlands (the bounds of the ring its data is clipped to: pipeline/hah/regions/nl.py).
    # Funda places no coordinates in its search results: homes are placed at their postcode's
    # middle from our own published data (adapters/funda.py).
    "nl": RegionConfig(
        id="nl",
        bbox=(3.2, 50.7, 7.3, 53.7),
        adapters=["funda"],
        redfin_market=None,
        currency="EUR",
    ),
    # New Zealand: both main islands and Stewart Island (the Chathams, east of 180°, are left out).
    # homes.co.nz gives each home its own coordinates; rents are per week (adapters/homesnz.py).
    "nz": RegionConfig(
        id="nz",
        bbox=(166.3, -47.4, 178.7, -34.3),
        adapters=["homesnz"],
        redfin_market=None,
        currency="NZD",
    ),
    # Australia: the mainland, Tasmania and the near islands. view.com.au gives each home its own
    # coordinates; rents are per week (adapters/viewau.py).
    "au": RegionConfig(
        id="au",
        bbox=(112.9, -43.8, 153.7, -9.1),
        adapters=["viewau"],
        redfin_market=None,
        currency="AUD",
    ),
    # Finland, with Åland. Oikotie takes no box or polygon: the postcodes near a cell are searched
    # (from our own published postcode points) and homes kept by their own coordinates (adapters/oikotie.py).
    "fi": RegionConfig(
        id="fi",
        bbox=(18.93, 59.42, 32.23, 70.46),
        adapters=["oikotie"],
        redfin_market=None,
        currency="EUR",
    ),
    # Sweden. HomeQ has rentals only (first-hand flats from landlords), each with its own coordinates:
    # a buy lookup finds nothing, and the region's manifest offers rent alone (adapters/homeq.py).
    "se": RegionConfig(
        id="se",
        bbox=(10.5, 55.0, 24.3, 69.2),
        adapters=["homeq"],
        redfin_market=None,
        currency="SEK",
    ),
}
