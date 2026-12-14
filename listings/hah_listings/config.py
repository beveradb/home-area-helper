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
    "github_feedback_token": "GITHUB_FEEDBACK_TOKEN",
    "postmark_token": "POSTMARK_TOKEN",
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
    # Bien'ici (France) counts lookups (cells): one answer holds up to bienici_page_size homes (300 took),
    # and a busier cell is asked for a second page, paced like a separate call (pace_s). Most ads blur
    # their position: one is kept when its point is exact or within bienici_max_blur_m metres of the home
    budget_bienici: int = 300
    bienici_page_size: int = 300
    bienici_max_pages: int = 2
    bienici_max_blur_m: int = 250
    # Sreality (Czechia) counts lookups (cells): one answer holds up to sreality_page_size homes (300 took),
    # and a busier cell is asked for a second page, paced like a separate call (pace_s)
    budget_sreality: int = 300
    sreality_page_size: int = 300
    sreality_max_pages: int = 2
    # The sources added on 2026-12-08 (listings 0.12.0): Daft (Ireland), PropertyPal (Northern Ireland, and
    # Ireland after Daft), Boligsiden (Denmark, for sale) and BoligPortal (Denmark, to rent). Andrew's rule
    # for getting round a block: yes, if it can't harm the service and our own limits stay low and strict,
    # so that even a visitor spamming us hands on no more than a trickle (2026-12-08). So each has a hard
    # day budget of lookups (cells), at most two upstream requests a lookup (BoligPortal three: its map,
    # then the homes' details in up to two batches) and its own pace, 4 s (jittered) between lookups and
    # between a lookup's requests: about 15 requests a minute at the very most, a few hundred a day.
    # Answers are cached like every source's (cache_fresh_s, cache_stale_s). A spent budget or an open
    # breaker is the service's usual "can't fetch homes right now" (the app then shows its links).
    # Daft: the gateway behind its apps, a point and radius around the cell (POST), up to daft_page_size
    # homes a page; a busier cell is asked for a second page
    budget_daft: int = 150
    daft_page_size: int = 50
    daft_max_pages: int = 2
    pace_daft_s: float = 4.0
    transports_daft: tuple[str, ...] = ("direct", "proxyempire")
    # PropertyPal: the signed API behind its website's map, the cell's box, one request a lookup
    budget_propertypal: int = 150
    pace_propertypal_s: float = 4.0
    # the web client's signing key, when PropertyPal changes the one in adapters/propertypal.py (public: it
    # is in the site's JavaScript)
    propertypal_key: str = ""
    transports_propertypal: tuple[str, ...] = ("direct", "proxyempire")
    # Boligsiden: its website's search API, the cell as a polygon, up to boligsiden_page_size homes a page
    budget_boligsiden: int = 150
    boligsiden_page_size: int = 100
    boligsiden_max_pages: int = 2
    pace_boligsiden_s: float = 4.0
    transports_boligsiden: tuple[str, ...] = ("direct", "proxyempire")
    # BoligPortal: its website's map search (every home in the box, one request), then the homes'
    # details in batches of boligportal_batch (POST), at most boligportal_max_batches
    budget_boligportal: int = 100
    boligportal_batch: int = 100
    boligportal_max_batches: int = 2
    pace_boligportal_s: float = 4.0
    transports_boligportal: tuple[str, ...] = ("direct", "proxyempire")
    # Fotocasa (Spain, listings 0.13.0): its website's search pages for the cell drawn as a polygon, 30 homes a
    # page as JSON in the page; a busier cell is asked for a second page. Pages are big (~1.4 MB, ~270 kB
    # compressed), so the same low limits as the sources above: a day budget of lookups, two pages at most, 4 s
    # (jittered) between requests. robots.txt disallows its price and room filters: the service applies them
    fotocasa_page_size: int = 30
    budget_fotocasa: int = 150
    fotocasa_max_pages: int = 2
    pace_fotocasa_s: float = 4.0
    transports_fotocasa: tuple[str, ...] = ("direct", "proxyempire")
    # ImmoScout24 (Germany, listings 0.15.0): the API behind its apps, the cell as a polygon (POST), up to
    # immoscout_page_size homes a page, newest first; a busier cell is asked for a second page. The same
    # strict limits as the sources above
    budget_immoscout: int = 150
    immoscout_page_size: int = 100
    immoscout_max_pages: int = 2
    pace_immoscout_s: float = 4.0
    transports_immoscout: tuple[str, ...] = ("direct", "proxyempire")
    # Casa Sapo (Portugal): its website's drawn-area map, the cell as a polygon (one POST: every advert's
    # point), then the newest homes' details in batches of casasapo_batch (POST), at most
    # casasapo_max_batches. Casa Sapo answered 429 to a ninth request in about 90 s (2026-12-09), so the
    # same strict limits as the sources above
    budget_casasapo: int = 150
    casasapo_batch: int = 100
    casasapo_max_batches: int = 2
    pace_casasapo_s: float = 4.0
    transports_casasapo: tuple[str, ...] = ("direct", "proxyempire")
    # Centaline (Hong Kong, 2026-12-09): its map's search, the cell's box (clipped to the ring here), up to
    # centaline_page_size homes a page; a busier cell is asked for a second page. The same strict limits
    budget_centaline: int = 150
    centaline_page_size: int = 100
    centaline_max_pages: int = 2
    pace_centaline_s: float = 4.0
    transports_centaline: tuple[str, ...] = ("direct", "proxyempire")
    # Flatfox (Switzerland): its public API, the pins in the cell's box (one GET, at most flatfox_max_pins,
    # newest first), then the details of the homes inside in batches of flatfox_batch (GET), at most
    # flatfox_max_batches. Open and keyless, but the same strict limits as the sources above
    budget_flatfox: int = 150
    flatfox_max_pins: int = 400
    flatfox_batch: int = 50
    flatfox_max_batches: int = 2
    pace_flatfox_s: float = 4.0
    transports_flatfox: tuple[str, ...] = ("direct", "proxyempire")
    # City24 (Estonia): its own search API, the cell's box (one GET of city24_page_size homes, newest first).
    # Behind Cloudflare's managed challenge: direct is refused (and rested), Firecrawl gets through, one credit
    # a lookup. Firecrawl's daily credits are shared (budget_firecrawl), so a low budget of lookups
    budget_city24: int = 60
    city24_page_size: int = 100
    pace_city24_s: float = 4.0
    transports_city24: tuple[str, ...] = ("direct", "firecrawl")
    # Inmuebles24 (Mexico, 2026-12-09): its website's search, the cell drawn as a polygon (POST), 30 homes a
    # page, newest first; a busier cell is asked for a second page. Cloudflare refuses every route but a Mexican
    # residential IP, and a page is ~280 kB through it, so a low day budget: 100 lookups, two pages at most
    budget_inmuebles24: int = 100
    inmuebles24_max_pages: int = 2
    pace_inmuebles24_s: float = 4.0
    transports_inmuebles24: tuple[str, ...] = ("proxyempire",)
    # Casas y Terrenos (Mexico, 2026-12-09): its website's map search (POST /api/search), the cell's box, up to
    # casasyterrenos_page_size homes a page, the nearest the box's middle first; a busier cell is asked for a
    # second page. It answers plain requests; the same strict limits as the sources above
    budget_casasyterrenos: int = 150
    casasyterrenos_page_size: int = 240
    casasyterrenos_max_pages: int = 2
    pace_casasyterrenos_s: float = 4.0
    transports_casasyterrenos: tuple[str, ...] = ("direct", "proxyempire")
    # willhaben (Austria): its search pages, nearest first from the cell's middle (sort=2&lat&lon), up to
    # willhaben_max_pages pages of willhaben_rows flats, then one page of houses (GET). robots.txt forbids
    # automated access in its preamble, so the same strict limits as every scraped portal
    budget_willhaben: int = 150
    willhaben_rows: int = 100
    willhaben_max_pages: int = 2
    pace_willhaben_s: float = 4.0
    transports_willhaben: tuple[str, ...] = ("direct", "proxyempire")
    # QuintoAndar (Brazil, 2026-12-10): its website's map search (POST, the cell's box), up to
    # quintoandar_page_size homes a page, newest first; a busier cell is asked for a second page. Keyless and it
    # answers plain requests; the same strict limits as every scraped portal
    budget_quintoandar: int = 150
    quintoandar_page_size: int = 100
    quintoandar_max_pages: int = 2
    pace_quintoandar_s: float = 4.0
    transports_quintoandar: tuple[str, ...] = ("direct", "proxyempire")
    # ZAP Imóveis (Brazil, 2026-12-10; Grupo OLX's glue API, shared with VivaReal): the cell's box (GET, viewport),
    # flats and houses, 24 homes a page (its limit), up to zapimoveis_max_pages pages. Cloudflare refuses the Mac
    # (403); a Brazilian residential IP gets through. Photos are not asked for: they are 90% of an answer
    budget_zapimoveis: int = 100
    zapimoveis_max_pages: int = 2
    pace_zapimoveis_s: float = 4.0
    transports_zapimoveis: tuple[str, ...] = ("proxyempire",)
    # Goplaceit (Chile, 2026-12-10): its website's map search (GET), the cell's box, up to goplaceit_page_size
    # homes a request, houses and flats together; a fuller cell is asked for a second page. It answers plain
    # requests (100 kB for 461 homes); the same strict limits as the sources above
    budget_goplaceit: int = 150
    goplaceit_page_size: int = 500
    goplaceit_max_pages: int = 2
    pace_goplaceit_s: float = 4.0
    transports_goplaceit: tuple[str, ...] = ("direct", "proxyempire")
    # Portal Inmobiliario (Chile, 2026-12-10): its map view of the cell's box, a 1.4 MB page of 100 homes, one
    # page of flats and one of houses a lookup. Mercado Libre's wall turned away two of three tries (a Chilean
    # residential IP once got through), so it is the fallback, on a Chilean IP only, with a low day budget
    budget_portalinmobiliario: int = 40
    portalinmobiliario_max_pages: int = 1
    pace_portalinmobiliario_s: float = 4.0
    transports_portalinmobiliario: tuple[str, ...] = ("proxyempire",)
    # Otodom (Poland): its website's own GraphQL search (POST www.otodom.pl/api/query, unifiedSearchAds) with the
    # cell as a GeoJSON polygon, newest first; each advert carries its point. Up to otodom_max_pages pages of
    # otodom_page_size flats (72 is the most it returns), then one page of houses. robots.txt disallows /api/query,
    # so the same strict limits as every scraped portal
    budget_otodom: int = 150
    otodom_page_size: int = 72
    otodom_max_pages: int = 2
    pace_otodom_s: float = 4.0
    transports_otodom: tuple[str, ...] = ("direct", "proxyempire")
    # Subito (Italy): its search pages by point and radius (the circle round the cell's middle reaching its
    # corners), flats then houses, the first page of 30 each (robots.txt disallows paging; GET). robots.txt
    # forbids automated access in its preamble, so the same strict limits as every scraped portal
    budget_subito: int = 150
    pace_subito_s: float = 4.0
    transports_subito: tuple[str, ...] = ("direct", "proxyempire")
    # 99.co (Singapore): the search API its website calls, the homes within a radius of the cell's middle,
    # nearest first (GET), up to ninetynine_max_pages pages; its pages sit behind Cloudflare, its API not.
    # The same strict limits as every scraped portal
    budget_ninetynine: int = 150
    ninetynine_page_size: int = 50
    ninetynine_max_pages: int = 2
    ninetynine_max_radius_m: int = 4000
    pace_ninetynine_s: float = 4.0
    transports_ninetynine: tuple[str, ...] = ("direct", "proxyempire", "firecrawl")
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
    # "Report a problem" (feedback.py): issues in this repo; limits per client address and for everyone
    feedback_repo: str = "beveradb/home-area-helper"
    feedback_ip_per_hour: int = 3
    feedback_ip_per_day: int = 10
    feedback_per_day: int = 50
    feedback_max_bytes: int = 16 * 1024
    # the daily check that each source still returns homes (health.py); off in development and tests
    health_checks: bool = True
    # Email alerts for new homes (alerts.py, 2026-12-14). Off until turned on where it is deployed: off,
    # no region offers alerts and creating one answers unsupported_region. A pool's alerts may take at most
    # alert_share of each of its sources' day budgets (cells), and none is asked once its day budget is
    # past alert_reserve used: visitors keep the rest
    alerts_enabled: bool = False
    alert_share: float = 0.25
    alert_reserve: float = 0.5
    alert_pending_s: int = 48 * 3600
    alert_life_s: int = 30 * 86400
    alert_remind_s: int = 3 * 86400
    alert_run_hour: int = 7  # local time in the pool's zone
    alert_max_homes: int = 10  # homes listed in one email
    alert_ip_per_hour: int = 3
    alert_ip_per_day: int = 5
    alert_per_day: int = 30  # alerts created a day, for everyone
    alert_unfilled_days: int = 3  # a push to Andrew when an alert's area couldn't be filled this many days running
    alerts_from: str = "homearea.info alerts <alerts@homearea.info>"
    alerts_site: str = "https://homearea.info"
    alerts_service: str = "https://listings.homearea.info"
    postmark_stream: str = "outbound"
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
    github_feedback_token: str | None = field(default=None, repr=False)  # fine-grained, issues-write on feedback_repo only
    postmark_token: str | None = field(default=None, repr=False)  # the "homearea alerts" server's API token

    def pace(self, source: str) -> float:
        """Seconds between calls to a source: its own `pace_<source>_s` where it has one, else pace_s."""
        own = getattr(self, f"pace_{source}_s", None)
        return own if isinstance(own, (int, float)) and not isinstance(own, bool) else self.pace_s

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
    # Redfin's site for the region's country (Canada: redfin.ca; the same search, for sale only)
    redfin_origin: str = "https://www.redfin.com"
    # Sources that serve one channel only, by name: ("buy",) or ("rent",). A source not named serves both.
    channels: dict[str, tuple[str, ...]] = field(default_factory=dict)

    def adapters_for(self, channel: str | None) -> list[str]:
        """The region's sources, in order, that serve this channel (all of them when it is None)."""
        return [n for n in self.adapters if channel is None or channel in self.channels.get(n, ("buy", "rent"))]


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
    # France: the mainland and Corsica. Bien'ici takes the area as a polygon; most of its ads blur their
    # position, and one is shown only where its point is within 250 m of the home (adapters/bienici.py).
    "fr": RegionConfig(
        id="fr",
        bbox=(-5.6, 41.2, 9.8, 51.3),
        adapters=["bienici"],
        redfin_market=None,
        currency="EUR",
    ),
    # Czechia. Sreality takes a box, not a polygon, and gives each home its own coordinates; a flat's
    # bedrooms are its rooms less one ("2+kk"), and prices are in koruna (adapters/sreality.py).
    "cz": RegionConfig(
        id="cz",
        bbox=(12.0, 48.5, 18.9, 51.1),
        adapters=["sreality"],
        redfin_market=None,
        currency="CZK",
    ),
    # Ontario and about 30 km (pipeline/hah/regions/ca_on.py). For sale only: Redfin.ca has no rentals.
    "ca-on": RegionConfig(
        id="ca-on",
        bbox=(-95.55, 41.4, -73.95, 57.15),
        adapters=["redfin"],
        redfin_market="ontario",
        currency="CAD",
        redfin_origin="https://www.redfin.ca",
    ),
    # Canada, the whole country (pipeline/hah/regions/ca.py). Redfin.ca searches by the drawn shape whatever
    # the market (checked 2026-12-08: a Vancouver polygon gave the same 50 homes with "ontario" and
    # "british-columbia"), so one market serves every province (not "ontario", which ca-on uses while it is
    # live: markets stay one a region). For sale only: Redfin.ca has no rentals.
    "ca": RegionConfig(
        id="ca",
        bbox=(-141.01, 41.68, -52.62, 83.11),
        adapters=["redfin"],
        redfin_market="british-columbia",
        currency="CAD",
        redfin_origin="https://www.redfin.ca",
    ),
    # Ireland: the whole island, as the region's data is (pipeline/hah/regions/ie.py). Daft first (a point
    # and radius around the cell; homes kept by their own coordinates), PropertyPal when Daft is paused
    # or spent (adapters/daft.py, adapters/propertypal.py). Prices in euro.
    "ie": RegionConfig(
        id="ie",
        bbox=(-10.7, 51.3, -5.3, 55.5),
        adapters=["daft", "propertypal"],
        redfin_market=None,
        currency="EUR",
    ),
    # Northern Ireland and the country just over the border (pipeline/hah/regions/nir.py). PropertyPal,
    # the one portal with real stock there: its map's box, its homes' own points. Prices in pounds
    # (a home over the border says euro, and keeps it).
    "nir": RegionConfig(
        id="nir",
        bbox=(-8.3, 53.9, -5.3, 55.4),
        adapters=["propertypal"],
        redfin_market=None,
        currency="GBP",
    ),
    # Denmark with Bornholm and Christiansø (the bounds of the ring its data is clipped to: pipeline/hah/regions/dk.py).
    # Boligsiden for sale (the cell as a polygon), BoligPortal to rent (the cell's box); prices in kroner.
    # Each source serves one channel (`channels`), so a lookup asks only the one for its channel
    # (adapters/boligsiden.py, adapters/boligportal.py).
    "dk": RegionConfig(
        id="dk",
        bbox=(7.66, 54.3, 15.59, 58.02),
        adapters=["boligsiden", "boligportal"],
        redfin_market=None,
        currency="DKK",
        channels={"boligsiden": ("buy",), "boligportal": ("rent",)},
    ),
    # Spain: the peninsula and the Balearics (the bounds of the ring its data is clipped to:
    # pipeline/hah/regions/es.py). Fotocasa, to rent and for sale: the cell as a drawn polygon, each home
    # at its own point (adapters/fotocasa.py). Prices in euro.
    "es": RegionConfig(
        id="es",
        bbox=(-9.77, 35.91, 4.77, 44.17),
        adapters=["fotocasa"],
        redfin_market=None,
        currency="EUR",
    ),
    # Germany (the bounds of the ring its data is clipped to: pipeline/hah/regions/de.py). ImmoScout24, to
    # rent and to buy: the cell as a polygon, each home at its own point (homes that show only their
    # postcode are left out); rents are cold rents a month, in euro (adapters/immoscout.py).
    "de": RegionConfig(
        id="de",
        bbox=(5.47, 46.99, 15.43, 55.34),
        adapters=["immoscout"],
        redfin_market=None,
        currency="EUR",
    ),
    # Portugal, the mainland (pipeline/hah/regions/pt.py). Casa Sapo, to rent and to buy: the cell as a
    # drawn polygon, each home at its advertiser's point (adapters/casasapo.py). Prices in euro.
    "pt": RegionConfig(
        id="pt",
        bbox=(-9.6, 36.9, -6.1, 42.2),
        adapters=["casasapo"],
        redfin_market=None,
        currency="EUR",
    ),
    # Hong Kong (the bounds of the ring its data is clipped to: pipeline/hah/regions/hk.py). Centaline, to
    # rent and for sale: the cell's box, clipped to the ring; each home at its building; prices in Hong Kong
    # dollars, rents a month; sizes saleable square feet (adapters/centaline.py).
    "hk": RegionConfig(
        id="hk",
        bbox=(113.78, 22.12, 114.47, 22.61),
        adapters=["centaline"],
        redfin_market=None,
        currency="HKD",
    ),
    # Switzerland (the bounds of the ring its data is clipped to: pipeline/hah/regions/ch.py). Flatfox, to
    # rent and the few homes it has for sale: the cell's box, cut to the ring by each home's own point;
    # rents are gross (with the charges) a month, in francs (adapters/flatfox.py).
    "ch": RegionConfig(
        id="ch",
        bbox=(5.71, 45.64, 10.71, 47.99),
        adapters=["flatfox"],
        redfin_market=None,
        currency="CHF",
    ),
    # Estonia (the bounds of the ring its data is clipped to: pipeline/hah/regions/ee.py). City24, to rent and
    # for sale: the cell's box, cut to the ring by each home's own point; rents a month, in euro
    # (adapters/city24.py).
    "ee": RegionConfig(
        id="ee",
        bbox=(21.55, 57.36, 28.48, 59.83),
        adapters=["city24"],
        redfin_market=None,
        currency="EUR",
    ),
    # Mexico (the bounds of pipeline/hah/regions/mx.py). Inmuebles24, to rent and for sale: the cell drawn as a
    # polygon, each home at its advertiser's point, through a Mexican residential IP (adapters/inmuebles24.py);
    # then Casas y Terrenos, the cell's box clipped to the ring (adapters/casasyterrenos.py). Prices in pesos,
    # rents a month.
    "mx": RegionConfig(
        id="mx",
        bbox=(-118.55, 14.38, -86.54, 32.88),
        adapters=["inmuebles24", "casasyterrenos"],
        redfin_market=None,
        currency="MXN",
    ),
    # Austria (the bounds of the ring its data is clipped to: pipeline/hah/regions/at.py). willhaben, to rent and
    # for sale: the homes nearest the cell's middle, cut to the ring by each home's own point (adapters/willhaben.py).
    "at": RegionConfig(
        id="at",
        bbox=(9.29, 46.18, 17.42, 49.21),
        adapters=["willhaben"],
        redfin_market=None,
        currency="EUR",
    ),
    # Chile (the bounds of the ring its data is clipped to: pipeline/hah/regions/cl.py). Goplaceit, to rent and
    # for sale: the cell's box, cut to the ring by each home's own point (adapters/goplaceit.py); then Portal
    # Inmobiliario's map of the box through a Chilean residential IP (adapters/portalinmobiliario.py). Prices in
    # pesos (a price in UF or dollars turned into pesos), rents a month.
    "cl": RegionConfig(
        id="cl",
        bbox=(-76.12, -56.28, -65.82, -17.15),
        adapters=["goplaceit", "portalinmobiliario"],
        redfin_market=None,
        currency="CLP",
    ),
    # Poland (about the country's bounds plus a margin: pipeline/hah/regions/pl.py has the ring). Otodom, to rent and
    # for sale: the newest homes in the cell, each at its own point (adapters/otodom.py).
    "pl": RegionConfig(
        id="pl",
        bbox=(14.0, 48.9, 24.25, 55.0),
        adapters=["otodom"],
        redfin_market=None,
        currency="PLN",
    ),
    # Italy (the bounds of the ring its data is clipped to: pipeline/hah/regions/it.py). Subito, to rent and for
    # sale: the newest homes within a circle round the cell's middle, cut to the ring by each home's own point
    # (adapters/subito.py).
    "it": RegionConfig(
        id="it",
        bbox=(6.39, 35.33, 18.71, 47.25),
        adapters=["subito"],
        redfin_market=None,
        currency="EUR",
    ),
    # Singapore (the bounds of the ring its data is clipped to: pipeline/hah/regions/sg.py). 99.co, to rent and
    # for sale: the homes within a radius of the cell's middle, cut to the ring by each home's building; prices
    # in Singapore dollars, rents a month; rooms in shared flats tagged (adapters/ninetynine.py).
    "sg": RegionConfig(
        id="sg",
        bbox=(103.598, 1.203, 104.095, 1.478),
        adapters=["ninetynine"],
        redfin_market=None,
        currency="SGD",
    ),
    # Brazil (the bounds of the ring its data is clipped to: pipeline/hah/regions/br.py). QuintoAndar, to rent and
    # for sale: the cell's box, cut to the ring by each home's own point (adapters/quintoandar.py); then ZAP Imóveis,
    # the same box through a Brazilian residential IP (adapters/zapimoveis.py). Prices in reais, rents a month.
    "br": RegionConfig(
        id="br",
        bbox=(-74.72, -34.48, -34.05, 6.01),
        adapters=["quintoandar", "zapimoveis"],
        redfin_market=None,
        currency="BRL",
    ),
}

# The states added on 2026-12-08: Redfin's market (the state's name, with hyphens) and the bounds of
# the ring the state's data is clipped to (pipeline/hah/regions/us_<st>.py; for a state not yet
# built, of the ring scripts/make_area.py draws). A state here before its data is published does
# nothing: the app only asks for regions it shows.
STATES: dict[str, tuple[str, tuple[float, float, float, float]]] = {
    "us-ak": ("alaska", (-179.9, 50.9, -129.5, 72.0)),
    "us-hi": ("hawaii", (-160.8, 18.4, -154.3, 22.7)),
    "us-al": ("alabama", (-89.01, 29.77, -84.36, 35.46)),
    "us-ar": ("arkansas", (-95.18, 32.54, -89.07, 36.96)),
    "us-az": ("arizona", (-115.35, 31.3, -108.47, 37.45)),
    "us-co": ("colorado", (-109.63, 36.56, -101.47, 41.44)),
    "us-ct": ("connecticut", (-74.32, 40.53, -71.18, 42.5)),
    "us-dc": ("district-of-columbia", (-77.69, 38.35, -76.33, 39.44)),
    "us-de": ("delaware", (-76.37, 38.0, -74.48, 40.28)),
    "us-fl": ("florida", (-88.24, 23.98, -79.46, 31.54)),
    "us-ga": ("georgia", (-86.18, 29.88, -80.3, 35.48)),
    "us-ia": ("iowa", (-97.26, 39.92, -89.52, 43.96)),
    "us-id": ("idaho", (-117.89, 41.53, -110.4, 49.03)),
    "us-il": ("illinois", (-92.12, 36.49, -86.88, 42.99)),
    "us-in": ("indiana", (-88.68, 37.31, -84.19, 42.22)),
    "us-ks": ("kansas", (-102.64, 36.55, -94.01, 40.45)),
    "us-ky": ("kentucky", (-90.17, 36.0, -81.36, 39.64)),
    "us-la": ("louisiana", (-94.63, 28.42, -88.25, 33.52)),
    "us-ma": ("massachusetts", (-74.13, 40.78, -69.31, 43.35)),
    "us-md": ("maryland", (-80.07, 37.46, -74.47, 40.18)),
    "us-me": ("maine", (-71.75, 42.49, -66.28, 47.54)),
    "us-mi": ("michigan", (-91.16, 41.17, -82.03, 48.44)),
    "us-mn": ("minnesota", (-97.99, 42.97, -88.75, 49.48)),
    "us-mo": ("missouri", (-96.4, 35.52, -88.52, 41.1)),
    "us-ms": ("mississippi", (-92.19, 29.71, -87.54, 35.46)),
    "us-mt": ("montana", (-116.74, 43.9, -103.36, 49.03)),
    "us-nd": ("north-dakota", (-104.72, 45.49, -95.91, 49.03)),
    "us-ne": ("nebraska", (-104.67, 39.54, -94.71, 43.46)),
    "us-nh": ("new-hampshire", (-73.17, 42.24, -69.99, 45.64)),
    "us-nj": ("new-jersey", (-76.15, 38.47, -73.29, 41.81)),
    "us-nm": ("new-mexico", (-109.61, 31.31, -102.44, 37.45)),
    "us-nv": ("nevada", (-120.6, 34.56, -113.44, 42.45)),
    "us-oh": ("ohio", (-85.42, 37.95, -79.9, 42.4)),
    "us-ok": ("oklahoma", (-103.58, 33.15, -93.86, 37.46)),
    "us-or": ("oregon", (-125.21, 41.51, -115.81, 46.75)),
    "us-pa": ("pennsylvania", (-81.12, 39.27, -74.08, 42.67)),
    "us-ri": ("rhode-island", (-72.46, 40.7, -70.53, 42.47)),
    "us-sd": ("south-dakota", (-104.69, 42.03, -95.82, 46.4)),
    "us-tn": ("tennessee", (-90.87, 34.53, -81.07, 37.15)),
    "us-ut": ("utah", (-114.64, 36.55, -108.45, 42.45)),
    "us-va": ("virginia", (-84.25, 36.06, -74.64, 39.94)),
    "us-vt": ("vermont", (-74.07, 42.27, -70.83, 45.36)),
    "us-wa": ("washington", (-125.47, 45.04, -116.23, 49.08)),
    "us-wi": ("wisconsin", (-93.57, 41.99, -86.12, 47.58)),
    "us-wv": ("west-virginia", (-83.25, 36.74, -77.11, 41.1)),
    "us-wy": ("wyoming", (-111.68, 40.55, -103.43, 45.46)),
}
REGIONS.update({
    id_: RegionConfig(id=id_, bbox=bbox, adapters=["redfin", "realtor", "rentcast"], redfin_market=market, currency="USD")
    for id_, (market, bbox) in STATES.items()
})


# Email alerts (alerts.py): which regions share slots and an allowance of cells a day.
# Sources alerts never ask: RentCast counts a month (50), Portal Inmobiliario is the Chilean fallback (40 a day).
ALERT_EXCLUDED: tuple[str, ...] = ("rentcast", "portalinmobiliario")
# Fewer slots where a source's budget is spent in scarcer units (City24: Firecrawl credits)
ALERT_SLOTS: dict[str, int] = {"ee": 2}
ALERT_US_SLOTS = 10
# The zone a region's morning is reckoned in (a pool takes its first region's)
ALERT_TZ: dict[str, str] = {
    "nl": "Europe/Amsterdam", "nz": "Pacific/Auckland", "au": "Australia/Sydney", "fi": "Europe/Helsinki",
    "se": "Europe/Stockholm", "fr": "Europe/Paris", "cz": "Europe/Prague", "ie": "Europe/Dublin",
    "nir": "Europe/London", "dk": "Europe/Copenhagen", "es": "Europe/Madrid", "de": "Europe/Berlin",
    "pt": "Europe/Lisbon", "hk": "Asia/Hong_Kong", "ch": "Europe/Zurich", "ee": "Europe/Tallinn",
    "mx": "America/Mexico_City", "at": "Europe/Vienna", "cl": "America/Santiago", "pl": "Europe/Warsaw",
    "it": "Europe/Rome", "sg": "Asia/Singapore", "br": "America/Sao_Paulo", "ca": "America/Toronto",
    "ca-on": "America/Toronto",
}


@dataclass(frozen=True)
class AlertPool:
    """Regions whose alerts share slots and a day's allowance of cells, because they share a source."""

    id: str
    regions: tuple[str, ...]
    sources: tuple[str, ...]
    slots: int
    cells_per_day: int
    tz: str


def alert_sources(region: RegionConfig) -> list[str]:
    """The region's sources an alert may ask: day-budgeted ones, not excluded."""
    return [n for n in region.adapters if n not in ALERT_EXCLUDED]


def alert_pools(s: Settings, regions: dict[str, RegionConfig] | None = None) -> dict[str, AlertPool]:
    """Regions joined wherever they share a source (Redfin: every US state and Canada; PropertyPal: Ireland
    and Northern Ireland). A pool's allowance is alert_share of the smallest day budget among the sources
    its regions ask first."""
    regions = regions if regions is not None else REGIONS
    primary: set[str] = set()  # a source that is first for some channel of some region
    groups: list[tuple[set[str], set[str]]] = []  # (regions, sources)
    for rid, region in regions.items():
        srcs = set(alert_sources(region))
        if not srcs or any(s.budget(n)[1] != "day" or s.budget(n)[0] is None for n in srcs):
            continue
        for channel in ("buy", "rent"):
            firsts = [n for n in region.adapters_for(channel) if n in srcs]
            if firsts:
                primary.add(firsts[0])
        joined = [g for g in groups if g[1] & srcs]
        merged = ({rid}, set(srcs))
        for g in joined:
            merged[0].update(g[0])
            merged[1].update(g[1])
            groups.remove(g)
        groups.append(merged)
    pools: dict[str, AlertPool] = {}
    for rids, srcs in groups:
        ordered = tuple(r for r in regions if r in rids)
        us = any(r.startswith("us-") for r in ordered)
        pid = "us" if us else ordered[0]
        slots = ALERT_US_SLOTS if us else sum(ALERT_SLOTS.get(r, 3) for r in ordered)
        # sized by the sources asked first; a fallback is protected by the per-source cap (Limits.alert_ok)
        cells = int(min(s.budget(n)[0] for n in srcs & primary) * s.alert_share)  # type: ignore[type-var]
        tz = "America/New_York" if us else ALERT_TZ.get(ordered[0], "UTC")
        pools[pid] = AlertPool(pid, ordered, tuple(sorted(srcs)), slots, cells, tz)
    return pools


def pool_for(region_id: str, pools: dict[str, AlertPool]) -> AlertPool | None:
    return next((p for p in pools.values() if region_id in p.regions), None)
