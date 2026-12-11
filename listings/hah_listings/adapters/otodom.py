"""Otodom (otodom.pl), Poland: homes to rent and for sale, from its website's own GraphQL search.

`POST https://www.otodom.pl/api/query` with the query `unifiedSearchAds` (the website's map and list call it
so: `UnifiedSearchMapQuery` in its search page's script, read 2026-12-10), the drawn area as a GeoJSON
Feature in `filterLocations.byGeometry[].byGeoJson` (a string, longitude first, as the page's own
`filterLocations` echoes a `?geometry=` link), `filterAttributes` {estate FLAT or HOUSE, transaction RENT
or SELL, market ALL, priceMin, priceMax}, `page` {offset, limit} and `sort` NEWEST. The website sends a
persisted query (a hash); the server also takes the query written out, which lets us ask for each advert's
own point, `location.coordinates` {latitude, longitude}, that the website's list leaves out. A page holds
at most 72 adverts whatever `limit` asks (2026-12-10). The map's pins (`unifiedSearchMapPins`) cluster
everything into grid cells, so they are not used.

Each advert: `id`, `title`, `attributes` (a JSON object of strings: `m` floor area m², `rooms_num` rooms
with the living room counted, "more" past ten; `floor_no`, `build_year`, `building_type` (houses: detached,
semi_detached, ribbon = terraced), `extras_types` (garage, basement, air_conditioning…), `equipment_types`
(dishwasher…), `free_from`, `market` primary = a new build), `price` (RentalPrice with the rent a month and
`totalMaintenanceFee`, the building's charges paid on top; SalePrice; `onRequest`), `lifecycle.createdAt`,
`images[].url` (on `ireland.apollo.olxcdn.com`), `metadata.seo.slug` (its page, `/pl/oferta/<slug>`),
`advertiserType` (PRIVATE or BUSINESS) and `location`: `streetName`, `reverseGeocoding.locations` (from the
voivodeship down to the neighbourhood) and `mapDetails.radius` (0 where the point is the advertiser's own,
else the metres it may be off: 100 or 500).

Checked 2026-12-10 on a box of central Warsaw (20.99 to 21.03, 52.225 to 52.245): 966 flats to rent, 717 for
sale; 70 of the newest 72 rentals inside the box, the other two within 50 m of its edge (homes outside the
ring are dropped here). Houses for sale in a 0.15 by 0.10 degree box round southern Warsaw: 220. Price
filters (`priceMax`, and `roomsNumber`) were honoured.

So a lookup is up to `otodom_max_pages` pages of flats (`otodom_page_size` each, `pace_otodom_s` apart),
then, unless flats alone were asked for, one page of houses. Busy cells are `truncated`: the newest homes.

**Terms.** Otodom's robots.txt (read 2026-12-10) disallows `/api/query` for all agents (it allows
`/api/query?crawl=true`) and `/*?*map=1`; its content signals are `search=yes, ai-input=yes, ai-train=no`.
The terms of service were not read. Andrew's rule (2026-12-08): getting round a block is a yes if it can't
harm the service and our limits stay low and strict: `budget_otodom` lookups a day, at most three requests
each, `pace_otodom_s` apart, 12 h cache. Transports: `transports_otodom` (direct, then a Polish residential
IP). A 403 or 429, a page where JSON was expected, or Otodom's own `ErrorRateLimited` is `Blocked`, and the
service's breaker pauses the source.
"""

from __future__ import annotations

import json
import math
import re
import time
from datetime import datetime
from typing import Any, Callable

import httpx
from shapely.geometry import Point, Polygon
from shapely.prepared import prep

from ..config import RegionConfig, Settings
from ..models import Filters, Listing
from .base import BBox, Blocked, Ring, SourceError
from .chained import Chained, Fetch, looks_like_a_page

ORIGIN = "https://www.otodom.pl"
API = ORIGIN + "/api/query"
ADVERT = ORIGIN + "/pl/oferta/"
TRANSACTION = {"rent": "RENT", "buy": "SELL"}
ESTATE = {"flats": "FLAT", "houses": "HOUSE"}
# the path of the website's own search, for the Referer
LIST_PATH = {"rent": "/pl/wyniki/wynajem/mieszkanie/cala-polska", "buy": "/pl/wyniki/sprzedaz/mieszkanie/cala-polska"}
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept": "application/graphql-response+json, application/json",
    "Accept-Language": "pl-PL,pl;q=0.9",
}
PHOTO_SIZE = ";s=655x491;q=80"  # the size the website's list shows
QUERY = """query UnifiedSearchAds($input: UnifiedSearchAdsInput!) {
  unifiedSearchAds(input: $input) {
    __typename
    ... on UnifiedSearchAdsOutput {
      total
      pageInfo { limit }
      ads { ad {
        id title attributes advertiserType
        metadata { seo { slug } }
        images { url }
        lifecycle { createdAt }
        price { __typename
          ... on SalePrice { onRequest salePrice: price { value currency } totalMaintenanceFee { value currency } }
          ... on RentalPrice { onRequest rentalPrice: price { value currency } totalMaintenanceFee { value currency } }
          ... on InvestmentPrice { onRequest priceFrom { value currency } } }
        location { streetName mapDetails { radius } coordinates { latitude longitude }
          reverseGeocoding { locations { locationLevel name } } }
      } }
    }
  }
}"""
SQFT_PER_M2 = 10.7639
TOWNHOUSES = {"semi_detached", "ribbon"}  # bliźniak, szeregowiec
_SLUG = re.compile(r"^[a-z0-9][a-z0-9\-]*-ID[0-9A-Za-z]+$")
_PHOTO = re.compile(r"^https://ireland\.apollo\.olxcdn\.com/v1/files/[\w.\-]+/image$")
_ID = re.compile(r"^\d{4,12}$")
_DAY = re.compile(r"^\d{4}-\d{2}-\d{2}$")


# The search


def geojson(ring: Ring) -> str:
    """The ring as the website sends a drawn area: a GeoJSON Feature, longitude first, closed, as a string."""
    points = [[round(lon, 6), round(lat, 6)] for lon, lat in ring]
    if points and points[0] != points[-1]:
        points.append(points[0])
    feature = {"type": "Feature", "geometry": {"type": "Polygon", "coordinates": [points]}, "properties": None}
    return json.dumps(feature, separators=(",", ":"))


def variables(channel: str, kind: str, ring: Ring, filters: Filters, offset: int, limit: int) -> dict[str, Any]:
    """One page of one kind of home in the area, the newest first, with the price filters."""
    attrs: dict[str, Any] = {"estate": ESTATE[kind], "transaction": TRANSACTION[channel], "market": "ALL"}
    if filters.minPrice is not None:
        attrs["priceMin"] = int(filters.minPrice)
    if filters.maxPrice is not None:
        attrs["priceMax"] = int(math.ceil(filters.maxPrice))
    return {
        "input": {
            "filterAttributes": attrs,
            "filterLocations": {"byGeometry": [{"byGeoJson": geojson(ring)}]},
            "page": {"offset": offset, "limit": limit},
            "sort": "NEWEST",
        }
    }


def body(channel: str, kind: str, ring: Ring, filters: Filters, offset: int, limit: int) -> dict[str, Any]:
    return {"operationName": "UnifiedSearchAds", "query": QUERY, "variables": variables(channel, kind, ring, filters, offset, limit)}


# One answer


def adverts(data: Any) -> tuple[list[dict[str, Any]], int]:
    """The adverts of one answer and how many the search found. Blocked on Otodom's own rate limit."""
    result = data.get("data") if isinstance(data, dict) else None
    result = result.get("unifiedSearchAds") if isinstance(result, dict) else None
    if not isinstance(result, dict):
        errors = data.get("errors") if isinstance(data, dict) else None
        raise SourceError(f"Otodom answered without results{' (GraphQL errors)' if errors else ''}")
    kind = result.get("__typename")
    if kind == "ErrorRateLimited":
        raise Blocked("Otodom answered ErrorRateLimited")
    if kind != "UnifiedSearchAdsOutput":
        raise SourceError(f"Otodom answered {kind}")
    items = result.get("ads")
    if not isinstance(items, list):
        raise SourceError("Otodom's answer has no adverts list")
    ads = [i["ad"] for i in items if isinstance(i, dict) and isinstance(i.get("ad"), dict)]
    total = result.get("total")
    return ads, total if isinstance(total, int) and not isinstance(total, bool) and total >= 0 else len(ads)


def _number(v: Any) -> float | None:
    if isinstance(v, bool):
        return None
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return f if math.isfinite(f) else None


def _positive(v: Any) -> float | None:
    f = _number(v)
    return f if f is not None and f > 0 else None


def _text(v: Any) -> str | None:
    return " ".join(v.split()) if isinstance(v, str) and v.strip() else None


def _words(v: Any) -> set[str]:
    return {w for w in v if isinstance(w, str)} if isinstance(v, list) else set()


def point(ad: dict[str, Any]) -> tuple[float, float] | None:
    """(lat, lon) of the advert, or None."""
    loc = ad.get("location") if isinstance(ad.get("location"), dict) else {}
    c = loc.get("coordinates") if isinstance(loc.get("coordinates"), dict) else {}
    lat, lon = _number(c.get("latitude")), _number(c.get("longitude"))
    if lat is None or lon is None or (lat == 0 and lon == 0) or not (-90 <= lat <= 90 and -180 <= lon <= 180):
        return None
    return lat, lon


def amount(ad: dict[str, Any]) -> tuple[float | None, float | None]:
    """(the price, the building's charges a month) in złoty; None for a price on request or in another currency."""
    p = ad.get("price") if isinstance(ad.get("price"), dict) else {}
    money = p.get("rentalPrice") or p.get("salePrice")
    value = money.get("value") if isinstance(money, dict) and money.get("currency") in ("PLN", None) else None
    fee = p.get("totalMaintenanceFee")
    charges = fee.get("value") if isinstance(fee, dict) and fee.get("currency") in ("PLN", None) else None
    return (None if p.get("onRequest") else _positive(value)), _positive(charges)


def address(ad: dict[str, Any]) -> str | None:
    """"ul. Pańska, Mirów, Wola, Warszawa": the street where shown, then the places from the smallest up to the town."""
    loc = ad.get("location") if isinstance(ad.get("location"), dict) else {}
    geo = loc.get("reverseGeocoding") if isinstance(loc.get("reverseGeocoding"), dict) else {}
    places = [
        _text(p.get("name")) for p in (geo.get("locations") or []) if isinstance(p, dict) and p.get("locationLevel") != "voivodeship"
    ]
    parts = [_text(loc.get("streetName")), *reversed([p for p in places if p])]
    out: list[str] = []
    for p in parts:
        if p and p not in out:
            out.append(p)
    return ", ".join(out[:4]) or None


def days_listed(ad: dict[str, Any], now: float) -> int | None:
    life = ad.get("lifecycle") if isinstance(ad.get("lifecycle"), dict) else {}
    raw = life.get("createdAt")
    if not isinstance(raw, str):
        return None
    try:
        t = datetime.fromisoformat(raw.replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None
    return max(0, int((now - t) // 86400))


def to_listing(ad: dict[str, Any], channel: str, house_search: bool, region: RegionConfig, now: float) -> Listing | None:
    """One home, or None without a point, a page of its own or an id."""
    where = point(ad)
    meta = ad.get("metadata") if isinstance(ad.get("metadata"), dict) else {}
    slug = (meta.get("seo") or {}).get("slug") if isinstance(meta.get("seo"), dict) else None
    hid = ad.get("id")
    if where is None or not isinstance(slug, str) or not _SLUG.match(slug) or not isinstance(hid, (str, int)) or not _ID.match(str(hid)):
        return None
    attrs = ad.get("attributes") if isinstance(ad.get("attributes"), dict) else {}
    rent = channel == "rent"
    price, charges = amount(ad)
    raw_rooms = attrs.get("rooms_num")
    rooms = _positive(raw_rooms)
    m2 = _positive(attrs.get("m"))
    built = _number(attrs.get("build_year"))
    building = _text(attrs.get("building_type"))
    if house_search:
        ours = "townhouse" if building in TOWNHOUSES else "house"
        tags = {"house"}
    else:
        ours, tags = "flat", {"apartment"}
    extras, kit = _words(attrs.get("extras_types")), _words(attrs.get("equipment_types"))
    if "garage" in extras:
        tags.add("parking")
    if "air_conditioning" in extras:
        tags.add("ac")
    if rent and "dishwasher" in kit:
        tags.add("dishwasher")
    if not rent and "basement" in extras:
        tags.add("basement")
    if not rent and attrs.get("market") == "primary":
        tags.add("newHome")
    free = attrs.get("free_from")
    images = ad.get("images") if isinstance(ad.get("images"), list) else []
    first = images[0].get("url") if images and isinstance(images[0], dict) else None
    loc = ad.get("location") if isinstance(ad.get("location"), dict) else {}
    radius = _number((loc.get("mapDetails") or {}).get("radius")) if isinstance(loc.get("mapDetails"), dict) else None
    lat, lon = where
    return Listing(
        id=f"otodom:{hid}",
        lat=lat,
        lon=lon,
        url=ADVERT + slug,
        source="otodom",
        price=price,
        currency=region.currency if price is not None else None,
        pricePeriod="month" if rent and price is not None else None,
        beds=float(max(0, math.floor(rooms) - 1)) if rooms else None,  # Polish rooms: the living room counts
        type=ours,
        address=address(ad),
        sqft=round(m2 * SQFT_PER_M2) if m2 else None,
        m2=m2,
        yearBuilt=int(built) if built and 1500 < built < 2100 else None,
        daysOnMarket=days_listed(ad, now),
        hoa=None if rent else charges,
        availableFrom=free if rent and isinstance(free, str) and _DAY.match(free) else None,
        status="Price on request" if price is None else None,
        photo=first + PHOTO_SIZE if isinstance(first, str) and _PHOTO.match(first) else None,
        tags=sorted(tags),
        remarks=_text(ad.get("title")),
        extra={
            k: v
            for k, v in {
                "rooms": rooms if rooms else ("10+" if raw_rooms == "more" else None),
                "charges": charges if rent else None,  # czynsz: the building's charges a month, on top of the rent
                "floor": _text(attrs.get("floor_no")),  # floor_2, ground_floor, floor_higher_10…
                "building": building,  # block, tenement, apartment, detached, semi_detached, ribbon…
                "placement": "exact" if radius == 0 else ("approximate" if radius else None),
                "radiusM": radius if radius else None,
                "privateSeller": True if ad.get("advertiserType") == "PRIVATE" else None,
                "furnished": True if "furniture" in kit else None,
            }.items()
            if v is not None
        }
        or None,
    )


# The adapter


class OtodomAdapter(Chained):
    name = "otodom"
    label = "Otodom"
    country = "pl"
    impersonate = "chrome"
    headers = HEADERS
    attribution = {"text": "Listings via Otodom", "url": ORIGIN}

    def __init__(self, client: httpx.AsyncClient, s: Settings, fetch: Fetch | None = None, clock: Callable[[], float] = time.time, **kw: Any):
        super().__init__(client, s, fetch, **kw)
        self.clock = clock

    @staticmethod
    def refused(status: int, text: str) -> bool:
        """Otodom turning us away: HTTP 403 or 429, a page where JSON was expected, or its own rate limit."""
        return status in (403, 429) or (status == 200 and (looks_like_a_page(text) or '"ErrorRateLimited"' in text))

    async def ask(self, channel: str, kind: str, ring: Ring, filters: Filters, offset: int) -> tuple[list[dict[str, Any]], int]:
        posted = {"Origin": ORIGIN, "Referer": ORIGIN + LIST_PATH[channel]}
        text = await self.fetch(API, body(channel, kind, ring, filters, offset, self.s.otodom_page_size), posted)
        return adverts(self.json(text))

    async def newest(self, channel: str, kind: str, ring: Ring, filters: Filters, pages: int, asked: list[int]) -> tuple[list[dict[str, Any]], bool]:
        """Adverts of one kind in the area, newest first, page after page: (adverts, whether pages ran out first)."""
        found: dict[str, dict[str, Any]] = {}
        page = 0
        while page < pages:
            if asked[0]:
                await self.pause()
            asked[0] += 1
            ads, total = await self.ask(channel, kind, ring, filters, page * self.s.otodom_page_size)
            page += 1
            if self.chain is not None and self.last_via:
                pages = self.chain.page_cap(self.last_via, pages)
            before = len(found)
            for ad in ads:
                found.setdefault(str(ad.get("id")), ad)
            if len(found) >= total or len(found) == before or len(ads) < self.s.otodom_page_size:
                return list(found.values()), False
        return list(found.values()), True

    async def search(self, channel: str, ring: Ring, bbox: BBox, filters: Filters, region: RegionConfig) -> tuple[list[Listing], bool]:
        if channel not in TRANSACTION:
            return [], False
        kinds = ["houses"] if filters.type == "houses" else ["flats"] if filters.type == "flats" else ["flats", "houses"]
        inside = prep(Polygon(ring))
        now = self.clock()
        asked = [0]
        homes: dict[str, Listing] = {}
        capped = False
        for k in kinds:
            pages = max(1, self.s.otodom_max_pages) if k == kinds[0] else 1
            ads, more = await self.newest(channel, k, ring, filters, pages, asked)
            capped = capped or more
            for ad in ads:
                h = to_listing(ad, channel, k == "houses", region, now)
                if h is not None and inside.covers(Point(h.lon, h.lat)):
                    homes.setdefault(h.id, h)
        return list(homes.values()), capped


def create(client: httpx.AsyncClient, s: Settings) -> OtodomAdapter:
    return OtodomAdapter(client, s)
