"""Subito (subito.it), Italy: homes to rent and for sale, from its website's own search pages, by point and radius.

`GET https://www.subito.it/annunci-locali/<affitto|vendita>/<category>/?rad=<metres>&lat=<lat>&lon=<lon>` is the
search a visitor gets with "Cerca vicino a un punto" (`radiusSearch` in the page's state): every advert in
Italy whose place is within `rad` metres of the point, newest first, 30 to a page. Categories: flats
`appartamenti` (7), houses `ville-singole-e-a-schiera` (29). (Checked 2026-12-10 round the Duomo, 2 km: 432
flats to rent where the comune's own search has 2,482, and every advert with a point on the page within
2 km.) Subito has no box or polygon search, so a lookup asks for the circle round the cell's middle that
reaches its farthest corner, and keeps the adverts inside the cell's ring.

The page is a Next.js page: `<script id="__NEXT_DATA__">` → `props.pageProps.initialState` holds `search`
(the radius it read: `radiusSearch.center`, `radiusMeters`) and `items`: `total` (in the circle) and
`originalList[]`, each an `AdItem` with `urn` ("id:ad:<uuid>:list:<number>"), `subject`, `date` (Italian
time, when it was last put up), `images[].cdnBaseUrl` (on `images.sbito.it`; the list shows them with
`?rule=large-fixed-card-1x-auto`), `features` by uri (`/price` euros, a month for a rental; `/room` "locali",
the living room counts; `/size` m²; `/bathrooms`; `/parking`; `/air_conditioning`; `/building_condition`,
10 a new build; `/is_rental` 1 a short let…), `advertiser.company`, `geo` (region, province, comune and,
when the advertiser shows it, `map`: `latitude`, `longitude`, the map's `zoom` and sometimes `address`) and
`urls.default` (the advert's page).

**Where a home is.** Only adverts with `geo.map` have a point: about 63% of the first page round the Duomo
(19 of 30), 86 of the 100 newest; the others (mostly private landlords) show only the comune and are left
out: we can't place them. A point shown at street zoom (15 or more) or with an address is taken as
`exact`; a wider zoom (8 to 13: the advertiser placed the pin roughly, often an agency's) as `approximate`.

**Terms.** Subito's `robots.txt` (read 2026-12-10) opens: "It is expressively forbidden to use search robots
or other automatic methods to access Subito.it. Only if Subito.it has given such permission can be
accepted." For all agents it allows `/` but disallows `/hades/`, `/li?`, `/lim?`, `/vi/`, `/utente/` and
**pagination** (`*/?o=*`, `*&o=*`); the search paths used here are allowed. So only the first page of each
search is fetched (no `o=`), and no filter parameters are sent (the service applies them to what comes
back). The JSON API behind the pages (`hades.subito.it/v1/search/items`, keyless, the same `lat`, `lon`,
`rad`, up to 100 a request) answered too, but its `robots.txt` disallows everything, so it is not used.
Andrew's rule (2026-12-08): getting round a block is a yes if it can't harm the service and our limits stay
low and strict: `budget_subito` lookups a day, at most two requests each, `pace_subito_s` apart.
Transports: `transports_subito` (direct, then an Italian residential IP). A 403 or 429, or a page without
its search state (DataDome's check page; `dd.subito.it` serves its script), is `Blocked`, and the
service's breaker pauses the source.
"""

from __future__ import annotations

import json
import math
import re
import time
from datetime import datetime
from typing import Any, Callable
from urllib.parse import urlencode
from zoneinfo import ZoneInfo

import httpx
from shapely.geometry import Point, Polygon
from shapely.prepared import prep

from ..config import RegionConfig, Settings
from ..models import Filters, Listing
from .base import BBox, Blocked, Ring, SourceError
from .chained import Chained, Fetch

ORIGIN = "https://www.subito.it"
SEARCH = ORIGIN + "/annunci-locali/"
CHANNELS = {"rent": "affitto", "buy": "vendita"}
CATEGORIES = {"flats": "appartamenti", "houses": "ville-singole-e-a-schiera"}
PHOTO_RULE = "?rule=large-fixed-card-1x-auto"
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "it-IT,it;q=0.9",
}
MARK = 'id="__NEXT_DATA__"'
_STATE = re.compile(r'<script[^>]*id="__NEXT_DATA__"[^>]*>(.*?)</script>', re.S)
_URN = re.compile(r":list:(\d{6,12})$")
_PAGE = re.compile(r"^https://www\.subito\.it/[a-z0-9\-]+/[\w\-%.]+\.htm$")
_PHOTO = re.compile(r"^https://images\.sbito\.it/api/v1/sbt-ads-images-pro/images/[0-9a-f]{2}/[0-9a-f\-]{36}$")
ROME = ZoneInfo("Europe/Rome")
SQFT_PER_M2 = 10.7639
NEW_BUILD = "10"  # /building_condition: "Nuova costruzione"
PARKING = {"1", "2", "3"}  # /parking: Box privato, Posto auto riservato, Posto auto libero (4 and 5: bicycles, motorbikes)
GARAGE = "1"  # Box privato
EXACT_ZOOM = 15


def centre(ring: Ring) -> tuple[float, float]:
    """(lat, lon) of the ring's middle."""
    c = Polygon(ring).centroid
    return c.y, c.x


def km(a: tuple[float, float], b: tuple[float, float]) -> float:
    """Distance in km between two (lat, lon) points (equirectangular: fine at a cell's size)."""
    dy = (a[0] - b[0]) * 111.195
    dx = (a[1] - b[1]) * 111.195 * math.cos(math.radians((a[0] + b[0]) / 2))
    return math.hypot(dx, dy)


def radius_m(ring: Ring) -> int:
    """Metres from the ring's middle to its farthest corner, rounded up to 100 m: no home inside is farther."""
    c = centre(ring)
    far = max(km(c, (lat, lon)) for lon, lat in ring)
    return max(100, math.ceil(far * 10) * 100)


# One page


def state(body: str) -> dict[str, Any]:
    """The page's search state. `Blocked` when the page has none (a check page), SourceError when it isn't usable."""
    m = _STATE.search(body)
    if not m:
        raise Blocked("Subito answered with a page without its search results")
    try:
        data = json.loads(m.group(1))
    except ValueError as exc:
        raise SourceError("Subito's search state is not JSON") from exc
    props = data.get("props") if isinstance(data, dict) else None
    page = props.get("pageProps") if isinstance(props, dict) else None
    initial = page.get("initialState") if isinstance(page, dict) else None
    if not isinstance(initial, dict) or not isinstance(initial.get("items"), dict):
        raise SourceError("Subito page has no search result")
    return initial


def adverts(body: str) -> tuple[list[dict[str, Any]], int]:
    """The adverts on one page, and how many the search found."""
    items = state(body)["items"]
    listed = items.get("originalList")
    if not isinstance(listed, list):
        raise SourceError("Subito page has no adverts list")
    out = [a for a in listed if isinstance(a, dict) and a.get("kind", "AdItem") == "AdItem"]
    total = items.get("total")
    return out, total if isinstance(total, int) and not isinstance(total, bool) and total >= 0 else len(out)


def feature(ad: dict[str, Any], uri: str) -> list[str]:
    """The keys of one feature's values ("/price" → ["900"]), or []."""
    f = ad.get("features")
    f = f.get(uri) if isinstance(f, dict) else None
    values = f.get("values") if isinstance(f, dict) else None
    return [str(v["key"]) for v in values or [] if isinstance(v, dict) and v.get("key") is not None]


def _positive(v: Any) -> float | None:
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return f if math.isfinite(f) and f > 0 else None


def _first(ad: dict[str, Any], uri: str) -> float | None:
    keys = feature(ad, uri)
    return _positive(keys[0]) if keys else None


def _yes(ad: dict[str, Any], uri: str) -> bool | None:
    keys = feature(ad, uri)
    return None if not keys else keys[0] == "1"


def _text(v: Any) -> str | None:
    return " ".join(v.split()) if isinstance(v, str) and v.strip() else None


def _compact(d: dict[str, Any]) -> dict[str, Any] | None:
    out = {k: v for k, v in d.items() if v not in (None, "", [], {})}
    return out or None


def geo_map(ad: dict[str, Any]) -> dict[str, Any] | None:
    geo = ad.get("geo")
    m = geo.get("map") if isinstance(geo, dict) else None
    return m if isinstance(m, dict) else None


def point(ad: dict[str, Any]) -> tuple[float, float] | None:
    """(lat, lon) of the advert's pin, or None when the advertiser shows only the comune."""
    m = geo_map(ad)
    if m is None:
        return None
    try:
        lat, lon = float(m.get("latitude")), float(m.get("longitude"))
    except (TypeError, ValueError):
        return None
    if not (math.isfinite(lat) and math.isfinite(lon)) or (lat == 0 and lon == 0) or abs(lat) > 90 or abs(lon) > 180:
        return None
    return lat, lon


def placement(ad: dict[str, Any]) -> str:
    """"exact" for a pin at street zoom or with an address; "approximate" for one the advertiser placed roughly."""
    m = geo_map(ad) or {}
    try:
        zoom = int(m.get("zoom"))
    except (TypeError, ValueError):
        zoom = 0
    return "exact" if zoom >= EXACT_ZOOM or _text(m.get("address")) else "approximate"


def address(ad: dict[str, Any]) -> str | None:
    """The pin's address ("Viale Monza, 139, 20125 Milano MI"), else the comune and its province ("Milano (MI)")."""
    shown = _text((geo_map(ad) or {}).get("address"))
    if shown:
        return re.sub(r",\s*Italia$", "", shown)
    geo = ad.get("geo") if isinstance(ad.get("geo"), dict) else {}
    town = geo.get("town") if isinstance(geo.get("town"), dict) else {}
    city = geo.get("city") if isinstance(geo.get("city"), dict) else {}
    name, short = _text(town.get("value")), _text(city.get("shortName"))
    if not name:
        return None
    return f"{name} ({short})" if short else name


def days_listed(ad: dict[str, Any], now: float) -> int | None:
    """Whole days since the advert was put up (or last renewed), its date read as Italian time."""
    raw = ad.get("date")
    if not isinstance(raw, str):
        return None
    try:
        when = datetime.strptime(raw[:19], "%Y-%m-%d %H:%M:%S").replace(tzinfo=ROME).timestamp()
    except ValueError:
        return None
    return max(0, int((now - when) // 86400))


def photo(ad: dict[str, Any]) -> str | None:
    images = ad.get("images")
    first = images[0] if isinstance(images, list) and images and isinstance(images[0], dict) else {}
    base = first.get("cdnBaseUrl")
    return base + PHOTO_RULE if isinstance(base, str) and _PHOTO.match(base) else None


def to_listing(ad: dict[str, Any], channel: str, house_search: bool, region: RegionConfig, now: float) -> Listing | None:
    """One home, or None for an advert without a pin or without a page."""
    where = point(ad)
    urn = ad.get("urn")
    m = _URN.search(urn) if isinstance(urn, str) else None
    urls = ad.get("urls")
    url = urls.get("default") if isinstance(urls, dict) else None
    if where is None or m is None or not isinstance(url, str) or not _PAGE.match(url):
        return None
    rent = channel == "rent"
    amount = _first(ad, "/price")
    rooms = _first(ad, "/room")
    m2 = _first(ad, "/size")
    baths = _first(ad, "/bathrooms")
    parking = set(feature(ad, "/parking"))
    subject = _text(ad.get("subject"))
    if house_search:
        ours = "townhouse" if subject and "schiera" in subject.lower() else "house"
        tag = "house"
    else:
        ours, tag = "flat", "apartment"
    advertiser = ad.get("advertiser") if isinstance(ad.get("advertiser"), dict) else {}
    floor = feature(ad, "/floor")
    tags = sorted({
        tag,
        *(["parking"] if parking & PARKING else []),
        *(["garage"] if GARAGE in parking else []),
        *(["ac"] if _yes(ad, "/air_conditioning") else []),
        *(["newHome"] if NEW_BUILD in feature(ad, "/building_condition") else []),
    })
    lat, lon = where
    return Listing(
        id=f"subito:{m.group(1)}",
        lat=lat,
        lon=lon,
        url=url,
        source="subito",
        price=amount,
        currency=region.currency if amount is not None else None,
        pricePeriod="month" if rent and amount is not None else None,
        beds=float(max(0, math.floor(rooms) - 1)) if rooms else None,  # Italian "locali": the living room counts
        baths=baths,
        type=ours,
        address=address(ad),
        sqft=round(m2 * SQFT_PER_M2) if m2 else None,
        m2=m2,
        daysOnMarket=days_listed(ad, now),
        status="Price on request" if amount is None and not rent else None,
        photo=photo(ad),
        tags=tags,
        remarks=subject,
        extra=_compact(
            {
                "rooms": rooms,
                "floor": floor[0] if floor else None,
                "furnished": _yes(ad, "/furnished"),
                "garden": _yes(ad, "/garden"),
                "balcony": _yes(ad, "/balcony"),
                "lift": _yes(ad, "/elevator"),
                "shortLet": True if _yes(ad, "/is_rental") else None,
                "placement": placement(ad),
                "privateSeller": True if advertiser.get("company") is False else None,
            }
        ),
    )


# The adapter


class SubitoAdapter(Chained):
    name = "subito"
    label = "Subito"
    country = "it"
    impersonate = "chrome"
    headers = HEADERS
    attribution = {"text": "Listings via Subito", "url": ORIGIN}

    def __init__(self, client: httpx.AsyncClient, s: Settings, fetch: Fetch | None = None, clock: Callable[[], float] = time.time, **kw: Any):
        super().__init__(client, s, fetch, **kw)
        self.clock = clock

    @staticmethod
    def refused(status: int, text: str) -> bool:
        """Subito turning us away: HTTP 403 or 429, or a page without its search state (DataDome's check page)."""
        return status in (403, 429) or (status == 200 and MARK not in text)

    def build_url(self, channel: str, kind: str, ring: Ring) -> str:
        """The circle round the ring's middle that reaches its corners; one channel, one kind, the first page only
        (robots.txt disallows `o=`). No filter parameters."""
        lat, lon = centre(ring)
        q = [("rad", radius_m(ring)), ("lat", round(lat, 5)), ("lon", round(lon, 5))]
        return f"{SEARCH}{CHANNELS[channel]}/{CATEGORIES[kind]}/?" + urlencode(q)

    async def fetch(self, url: str, body: Any = None, headers: dict[str, str] | None = None) -> str:
        """The page. Raises Blocked on 403, 429 or a page without results, SourceError on other failures."""
        try:
            status, text = await self._fetch(url, None, None)
        except httpx.HTTPError as exc:
            raise SourceError(f"Subito request failed: {type(exc).__name__}") from exc
        if status in (403, 429):
            raise Blocked(f"Subito answered HTTP {status}")
        if status != 200:
            raise SourceError(f"Subito answered HTTP {status}")
        if MARK not in text:
            raise Blocked("Subito answered with a page without its search results")
        if self.on_answer:
            self.on_answer(url, text)
        return text

    async def search(self, channel: str, ring: Ring, bbox: BBox, filters: Filters, region: RegionConfig) -> tuple[list[Listing], bool]:
        if channel not in CHANNELS:
            return [], False
        kinds = ["houses"] if filters.type == "houses" else ["flats"] if filters.type == "flats" else ["flats", "houses"]
        inside = prep(Polygon(ring))
        now = self.clock()
        homes: dict[str, Listing] = {}
        capped = False
        for i, k in enumerate(kinds):
            if i:
                await self.pause()
            ads, total = adverts(await self.fetch(self.build_url(channel, k, ring)))
            capped = capped or total > len(ads)
            for ad in ads:
                h = to_listing(ad, channel, k == "houses", region, now)
                if h is not None and inside.covers(Point(h.lon, h.lat)):
                    homes.setdefault(h.id, h)
        return list(homes.values()), capped


def create(client: httpx.AsyncClient, s: Settings) -> SubitoAdapter:
    return SubitoAdapter(client, s)
