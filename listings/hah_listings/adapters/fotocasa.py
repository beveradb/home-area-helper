"""Fotocasa (fotocasa.es), Spain: homes to rent and for sale, from its website's own search pages.

`GET https://www.fotocasa.es/es/<alquiler|comprar>/<viviendas|pisos|todas-las-casas>/espana/todas-las-zonas/l[/<page>]?searchArea=<code>`
is the page a visitor gets after drawing an area on Fotocasa's map. `<code>` is the drawn ring in the
site's own point compression (Bing Maps' algorithm, longitude first: `search_area`; the same code the
engine's links carry, engine/src/portals.ts). The page carries its results as JSON in
`<script id="__initial_props__">`: `initialSearch.result.count` (homes in the area), and 30 homes a
page in `resultsV2.items`, each with its own point (`address.coordinates`), its price (`rawPrice`, euros,
a month for a rental), rooms (bedrooms), bathrooms, floor area (m²), kind (`subtypeId`), photos and page.
Every home on the pages probed was inside the drawn ring (2026-12-08: a cell of central Madrid, 2,788
rentals and 4,519 for sale; a cell of Pozuelo; an empty cell near Soria). `viviendas` is every kind of
home; `pisos` (flats, apartments, penthouses, studios…) and `todas-las-casas` (detached, semi-detached
and country houses) narrow it, and were both seen to (2026-12-08).

**Where a home is.** An advertiser may hide the address (`address.visibilityMode`): 1 shows the street
and number, 2 the street only, 3 neither. The point is the advertiser's own in every case (each is
distinct, to the metre; none sits on a district's middle), and Fotocasa's own polygon search uses it, so
every home is kept and says how its address is shown (`extra.placement`).

The page also takes price and room filters, but `robots.txt` disallows URLs carrying them (`minPrice=`,
`maxPrice=`, `minRooms=`, …, `sortType=`), so none is sent: the service applies those to what comes back.
`robots.txt` allows these paths (`/es/alquiler/…/l`, `/es/comprar/…/l`, `/l/2`).

Pages are big (about 1.4 MB, 270 kB compressed), so a lookup asks for at most `fotocasa_max_pages`
pages (30 homes each), `pace_fotocasa_s` apart, and the day's lookups are capped (`budget_fotocasa`).
Plain requests with a browser's User-Agent were answered (curl, Safari; 2026-12-08). Andrew's rule for
getting round a block (2026-12-08): yes, if it can't harm the service and our own limits stay low and
strict. Transports: `transports_fotocasa` (direct, then a Spanish residential IP). A 403 or 429, or a page
without its search results (a check page), is `Blocked`, and the service's breaker pauses the source.
"""

from __future__ import annotations

import json
import math
import re
import time
from datetime import datetime, timezone
from typing import Any, Callable

import httpx
from shapely.geometry import Point, Polygon
from shapely.prepared import prep

from ..config import RegionConfig, Settings
from ..models import Filters, Listing
from .base import BBox, Blocked, Ring, SourceError
from .chained import Chained, Fetch

ORIGIN = "https://www.fotocasa.es"
SEARCH = ORIGIN + "/es/{channel}/{kind}/espana/todas-las-zonas/l"
CHANNELS = {"rent": "alquiler", "buy": "comprar"}
# Fotocasa's transactionTypeId for each channel
TRANSACTIONS = {"rent": 3, "buy": 1}
# Filters.type as the path's kind of home
KINDS_ASKED = {"flats": "pisos", "houses": "todas-las-casas"}
PHOTOS = "https://static.fotocasa.es/images/ads/"
PHOTO_RULE = "web_412x257"  # one of the sizes Fotocasa's own pages ask for; "original" is the full photo
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) "
        "Version/18.1 Safari/605.1.15"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "es-ES,es;q=0.9",
}
MARK = 'id="__initial_props__"'
_PROPS = re.compile(r'<script[^>]*id="__initial_props__"[^>]*>(.*?)</script>', re.S)
# subtypeId (Fotocasa's subtypeMap): ours, filters.json's objectType tag, and the kind in Fotocasa's words
SUBTYPES = {
    1: ("flat", "apartment", "Piso"),
    2: ("flat", "apartment", "Apartamento"),
    3: ("house", "house", "Casa o chalet"),
    5: ("townhouse", "house", "Adosado"),
    6: ("flat", "apartment", "Ático"),
    7: ("flat", "apartment", "Dúplex"),
    8: ("flat", "apartment", "Loft"),
    9: ("house", "house", "Casa rústica"),
    52: ("flat", "apartment", "Planta baja"),
    53: ("flat", "apartment", "Ático dúplex"),
    54: ("flat", "apartment", "Estudio"),
    55: ("townhouse", "house", "Pareado"),
}
# visibilityMode: how much of its address the advertiser shows
PLACEMENT = {1: "exact", 2: "street", 3: "area"}
SQFT_PER_M2 = 10.7639
MONTHLY = 3  # periodicityId of a rent a month
# a home's page: ".../<id>/d", or a new build's ".../obra-nueva/<town>/<development>/<id>"
_PATH = re.compile(r"^/es/[\w\-/]+$")
_PHOTO = re.compile(r"^[0-9a-f\-]{36}$")
_DAY = re.compile(r"^\d{4}-\d{2}-\d{2}")


def search_area(ring: Ring) -> str:
    """The ring as Fotocasa's `searchArea` takes it: [lon, lat] x 1e5, deltas, zig-zag, paired, base 32 low digits first."""
    points = list(ring)
    if points and points[0] != points[-1]:
        points.append(points[0])
    alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_-"
    out, last_x, last_y = [], 0, 0
    for lon, lat in points:
        x, y = round(lon * 1e5), round(lat * 1e5)
        dx, dy = x - last_x, y - last_y
        last_x, last_y = x, y
        dx, dy = (dx << 1) ^ (dx >> 31), (dy << 1) ^ (dy >> 31)
        n = (dx + dy) * (dx + dy + 1) // 2 + dx
        while n > 0:
            digit, n = n & 31, n >> 5
            out.append(alphabet[digit + 32 if n > 0 else digit])
    return "".join(out)


# One page


def props(body: str) -> dict[str, Any]:
    """The page's embedded state. `Blocked` when the page has none (a check page), SourceError when it isn't JSON."""
    m = _PROPS.search(body)
    if not m:
        raise Blocked("Fotocasa answered with a page without its search results")
    try:
        data = json.loads(m.group(1))
    except ValueError as exc:
        raise SourceError("Fotocasa's search state is not JSON") from exc
    if not isinstance(data, dict):
        raise SourceError("Fotocasa's search state is not an object")
    return data


def results(body: str) -> tuple[list[dict[str, Any]], int]:
    """The homes on one page, and how many the search found in all."""
    search = props(body).get("initialSearch")
    result = search.get("result") if isinstance(search, dict) else None
    if not isinstance(result, dict):
        raise SourceError("Fotocasa page has no search result")
    v2 = result.get("resultsV2") if isinstance(result.get("resultsV2"), dict) else {}
    items = v2.get("items") if isinstance(v2.get("items"), list) else result.get("realEstates")
    if not isinstance(items, list):
        raise SourceError("Fotocasa page has no homes list")
    found = [x for x in items if isinstance(x, dict)]
    total = result.get("count")
    if not _whole(total):
        total = v2.get("totalItems")
    return found, total if _whole(total) and total >= 0 else len(found)


# One home


def _whole(v: Any) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _number(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _positive(v: Any) -> float | None:
    return float(v) if _number(v) and v > 0 else None


def _text(v: Any) -> str | None:
    return " ".join(v.split()) if isinstance(v, str) and v.strip() else None


def _compact(d: dict[str, Any]) -> dict[str, Any] | None:
    out = {k: v for k, v in d.items() if v not in (None, "", [], {})}
    return out or None


def features(item: dict[str, Any]) -> dict[str, Any]:
    """`features` as {key: value}: rooms, bathrooms, surface, floor…"""
    out = {}
    for f in item.get("features") or []:
        if isinstance(f, dict) and isinstance(f.get("key"), str):
            out[f["key"]] = f.get("value")
    return out


def point(item: dict[str, Any]) -> tuple[float, float] | None:
    """(lat, lon): `address.coordinates {lat, lng}` on the current pages, `coordinates {latitude, longitude}` on the older list."""
    a = item.get("address") if isinstance(item.get("address"), dict) else {}
    c = a.get("coordinates") if isinstance(a.get("coordinates"), dict) else {}
    lat, lon = c.get("lat"), c.get("lng")
    if not (_number(lat) and _number(lon)):
        c = item.get("coordinates") if isinstance(item.get("coordinates"), dict) else {}
        lat, lon = c.get("latitude"), c.get("longitude")
    if not (_number(lat) and _number(lon)) or (lat == 0 and lon == 0):
        return None
    return lat, lon


def address(item: dict[str, Any]) -> str | None:
    """Street (and number, where shown), quarter, postcode and town: "Calle de Ayala, 20, Goya, 28001 Madrid"."""
    a = item.get("address") if isinstance(item.get("address"), dict) else {}
    street = a.get("street") if isinstance(a.get("street"), dict) else {}
    name = _text(street.get("name"))
    number = street.get("number")
    first = None
    if name:
        first = f"{name}, {number}" if _whole(number) and number > 0 else name
    town = _text(a.get("locality")) or _text(a.get("municipality")) or _text(a.get("city"))
    place = " ".join(p for p in (_text(a.get("zipCode")), town) if p) or None
    parts = [p for p in (first, _text(a.get("neighborhood")), place) if p]
    return ", ".join(parts) if parts else _text(item.get("location"))


def _photo(item: dict[str, Any]) -> str | None:
    for m in item.get("multimedia") or []:
        if not isinstance(m, dict) or m.get("type") not in (None, "image"):
            continue
        url = m.get("url") if isinstance(m.get("url"), str) else m.get("src")
        if isinstance(url, str) and url.startswith(PHOTOS):
            uid = url[len(PHOTOS):].split("?", 1)[0]
            if _PHOTO.match(uid):
                return f"{PHOTOS}{uid}?rule={PHOTO_RULE}"
    return None


def _listed(item: dict[str, Any], now: float) -> tuple[int | None, str | None]:
    """Days since the ad was first published, and that day."""
    when: float | None = None
    published = item.get("publicationDate")
    if isinstance(published, str) and _DAY.match(published):
        try:
            when = datetime.fromisoformat(published[:10]).replace(tzinfo=timezone.utc).timestamp()
        except ValueError:
            when = None
    if when is None:
        for key in ("dateOriginal", "date"):
            d = item.get(key) if isinstance(item.get(key), dict) else {}
            if _number(d.get("timestamp")) and d["timestamp"] > 0:
                when = d["timestamp"] / 1000
                break
    if when is None:
        return None, None
    day = datetime.fromtimestamp(when, timezone.utc).strftime("%Y-%m-%d")
    return max(0, int((now - when) // 86400)), day


def _status(item: dict[str, Any], channel: str) -> str | None:
    if item.get("isBareOwnership") is True:
        return "Bare ownership (nuda propiedad)"  # the buyer doesn't get to live there
    if item.get("isAuctioned") is True:
        return "Auction"
    if item.get("isOccupied") is True:
        return "Occupied (ocupada)"
    if item.get("isRentedWithTenants") is True and channel == "buy":
        return "Sold with tenants"
    if item.get("isTemporaryRental") is True and channel == "rent":
        return "Temporary rental"
    if item.get("isNewConstruction") is True or item.get("isPromotion") is True:
        return "New build"
    return None


def to_listing(item: dict[str, Any], channel: str, region: RegionConfig, now: float) -> Listing | None:
    """One home, or None for one of the other channel, with no point or with no page."""
    if item.get("transactionTypeId") not in (None, TRANSACTIONS[channel]):
        return None
    where = point(item)
    hid = item.get("id")
    detail = item.get("detail") if isinstance(item.get("detail"), dict) else {}
    path = detail.get("es-ES") or item.get("detailUrl")
    if where is None or not _whole(hid) or hid <= 0 or not isinstance(path, str) or not _PATH.match(path) or f"/{hid}" not in path:
        return None
    lat, lon = where
    rent = channel == "rent"
    subtype = item.get("subtypeId")
    ours, tag, word = SUBTYPES.get(subtype if _whole(subtype) else -1, (None, None, None))
    f = features(item)
    amount = _positive(item.get("rawPrice"))
    period = item.get("periodicityId")
    if rent and amount is not None and period not in (None, MONTHLY):
        amount = None  # a rent by the day or the week: not comparable, shown on Fotocasa's page
    rooms, baths, m2 = f.get("rooms"), f.get("bathrooms"), _positive(f.get("surface"))
    beds = rooms if _whole(rooms) and rooms >= 0 else 0 if subtype == 54 else None  # a studio has no bedroom
    days, listed_on = _listed(item, now)
    new = item.get("isNewConstruction") is True or item.get("isPromotion") is True
    a = item.get("address") if isinstance(item.get("address"), dict) else {}
    mode = a.get("visibilityMode")
    if not _whole(mode):
        accuracy = item.get("coordinates", {}).get("accuracy") if isinstance(item.get("coordinates"), dict) else None
        mode = 1 if accuracy == 1 else None
    tags = sorted({*([tag] if tag else []), *(["newHome"] if new and not rent else [])})
    return Listing(
        id=f"fotocasa:{hid}",
        lat=lat,
        lon=lon,
        url=ORIGIN + path,
        source="fotocasa",
        price=amount,
        currency=region.currency if amount is not None else None,
        pricePeriod="month" if rent and amount is not None else None,
        beds=beds,
        baths=float(baths) if _whole(baths) and baths > 0 else None,
        type=ours or ("other" if subtype is not None else None),
        address=address(item),
        sqft=round(m2 * SQFT_PER_M2) if m2 else None,
        m2=m2,
        daysOnMarket=days,
        status=_status(item, channel) or ("Price on request" if amount is None and not rent else None),
        photo=_photo(item),
        tags=tags or None,
        extra=_compact(
            {
                "kind": word,  # Piso, Ático, Adosado, Casa o chalet…
                "placement": PLACEMENT.get(mode) if _whole(mode) else None,  # how much of the address the ad shows
                "neighbourhood": _text(a.get("neighborhood")),
                "postcode": _text(a.get("zipCode")),
                "reducedPrice": True if _positive(item.get("reducedPrice")) else None,
                "listedOn": listed_on,
            }
        ),
    )


# The adapter


class FotocasaAdapter(Chained):
    name = "fotocasa"
    label = "Fotocasa"
    country = "es"
    impersonate = "safari"
    headers = HEADERS
    attribution = {"text": "Listings via Fotocasa", "url": ORIGIN}

    def __init__(self, client: httpx.AsyncClient, s: Settings, fetch: Fetch | None = None, clock: Callable[[], float] = time.time, **kw: Any):
        super().__init__(client, s, fetch, **kw)
        self.clock = clock

    @staticmethod
    def refused(status: int, text: str) -> bool:
        """Fotocasa turning us away: HTTP 403 or 429, or a page without its search results (a check page)."""
        return status in (403, 429) or (status == 200 and MARK not in text)

    def build_url(self, channel: str, ring: Ring, filters: Filters, page: int = 1) -> str:
        """The search page for the ring: one channel, one kind of home, one page. No price or room filters (robots.txt)."""
        url = SEARCH.format(channel=CHANNELS[channel], kind=KINDS_ASKED.get(filters.type or "", "viviendas"))
        return url + (f"/{page}" if page > 1 else "") + "?searchArea=" + search_area(ring)

    async def fetch(self, url: str, body: Any = None, headers: dict[str, str] | None = None) -> str:
        """The page. Raises Blocked on 403, 429 or a page without results, SourceError on other failures."""
        try:
            status, text = await self._fetch(url, None, None)
        except httpx.HTTPError as exc:
            raise SourceError(f"Fotocasa request failed: {type(exc).__name__}") from exc
        if status in (403, 429):
            raise Blocked(f"Fotocasa answered HTTP {status}")
        if status != 200:
            raise SourceError(f"Fotocasa answered HTTP {status}")
        if MARK not in text:
            raise Blocked("Fotocasa answered with a page without its search results")
        if self.on_answer:
            self.on_answer(url, text)
        return text

    async def raw(self, channel: str, ring: Ring, bbox: BBox, filters: Filters, region: RegionConfig) -> str:
        """One request, the first page: the body as the source sent it (the probe, cli.py)."""
        return await self.fetch(self.build_url(channel, ring, filters))

    def parse(self, channel: str, body: str, region: RegionConfig) -> tuple[list[Listing], bool]:
        """One page's homes (not trimmed to any area), and whether the search found more than it holds."""
        found, total = results(body)
        now = self.clock()
        return [h for x in found if (h := to_listing(x, channel, region, now)) is not None], total > len(found)

    async def pages(self, channel: str, ring: Ring, filters: Filters) -> tuple[list[dict[str, Any]], int, int]:
        """The search's homes, page after page: (homes, how many the search found, pages fetched)."""
        found: dict[Any, dict[str, Any]] = {}
        total, page = 0, 0
        cap = max(1, self.s.fotocasa_max_pages)
        while page < cap:
            if page:
                await self.pause()
            page += 1
            items, total = results(await self.fetch(self.build_url(channel, ring, filters, page)))
            if self.chain is not None and self.last_via:
                cap = self.chain.page_cap(self.last_via, cap)
            before = len(found)
            for item in items:
                found.setdefault(item.get("id"), item)
            if len(found) >= total or len(found) == before or len(items) < self.s.fotocasa_page_size:
                break
        return list(found.values()), total, page

    async def search(self, channel: str, ring: Ring, bbox: BBox, filters: Filters, region: RegionConfig) -> tuple[list[Listing], bool]:
        found, total, _ = await self.pages(channel, ring, filters)
        inside = prep(Polygon(ring))
        now = self.clock()
        homes = [h for x in found if (h := to_listing(x, channel, region, now)) is not None and inside.covers(Point(h.lon, h.lat))]
        return homes, total > len(found)


def create(client: httpx.AsyncClient, s: Settings) -> FotocasaAdapter:
    return FotocasaAdapter(client, s)
