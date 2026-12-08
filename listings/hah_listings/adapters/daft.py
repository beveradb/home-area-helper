"""Daft (daft.ie), Ireland: homes to rent and for sale, by the search API behind its apps.

`POST https://gateway.daft.ie/old/v1/listings` with a JSON question:

    {"section": "residential-to-rent" | "residential-for-sale",
     "filters": [{"name": "adState", "values": ["published"]}, {"name": "propertyType", "values": [...]}],
     "ranges": [{"name": "rentalPrice" | "salePrice" | "numBeds", "from": "", "to": ""}],
     "paging": {"from": "0", "pageSize": "50"}, "sort": "distance",
     "geoFilter": {"geoSearchType": "POINT_AND_RADIUS", "lat": …, "lon": …, "rad": <metres>}}

answers `{"listings": [{"listing": {...}}], "paging": {"totalResults", …}}`, each home with its own
`point` (GeoJSON, longitude first). The headers are the Android app's (`brand: daft`, `platform:
android`). The box form (`MAP_SEARCH`, top/left/right/bottom) is ignored by this endpoint (it
answered all 3,293 rentals in Ireland, 2026-12-08), so the cell is asked for as the circle round it,
nearest first (`sort: distance`, so the homes in the cell come before those in the circle's corners),
and homes outside the ring are dropped here. A page holds at most 50 (a larger `pageSize` is
answered with 50). The website's own endpoint (`/api/v2/ads/listings`) and
pages are behind Cloudflare's check; this one answered plain requests (curl_cffi as Chrome).

A home is a block of flats to let ("Private Rental Sector": "From €2,395 per month", "1, 2 & 3 bed")
or one home; for sale, a new development is category "New Homes" (tagged `newHome`). A block's
units give its range of rents and bedrooms (`units`). Prices are text:
"€349,000", "€2,000 per month", "€305 per week", "Price on Application". `floorArea` is in m² (or
acres, for land). Answers are big (about 40 kB a home: every photo in nine sizes), so a lookup asks
for one page of 50 and a second for a busier cell (`daft_max_pages`).

Andrew's rule for getting round a block (2026-12-08): yes, if it can't harm the service and our
limits stay strict and low. Through the transports in `transports_daft` (direct, then an Irish
residential IP through ProxyEmpire). See docs/DATA-SOURCES.md, Ireland, for what was probed.
"""

from __future__ import annotations

import math
import re
import time
from typing import Any, Callable

import httpx
from shapely.geometry import Point, Polygon
from shapely.prepared import prep

from ..config import RegionConfig, Settings
from ..models import Filters, Listing, Units
from .base import BBox, Ring, SourceError
from .chained import Chained, Fetch

ORIGIN = "https://www.daft.ie"
SEARCH = "https://gateway.daft.ie/old/v1/listings"
PHOTOS = "https://media.daft.ie/"
APP_VERSION = "9.8.1"
HEADERS = {
    "accept": "application/json",
    "brand": "daft",
    "platform": "android",
    "version": APP_VERSION,
    "app_version": APP_VERSION,
    "User-Agent": f"daft/{APP_VERSION}/AndroidVersion/15",
}
SECTIONS = {"rent": "residential-to-rent", "buy": "residential-for-sale"}
PRICE_RANGE = {"rent": "rentalPrice", "buy": "salePrice"}
# Filters.type as Daft's propertyType values
ASKED = {"flats": ["apartments", "studio-apartments", "duplexes"], "houses": ["houses"]}
SQFT_PER_M2 = 10.7639
M2_PER_ACRE = 4046.86
EARTH_M = 6_371_000
# Daft's propertyType words: ours, and filters.json's objectType tag
FLATS = ("apartment", "studio", "duplex", "penthouse", "flat")
TOWNHOUSES = ("townhouse", "terrace", "end of terrace")
HOUSES = ("house", "detached", "semi-d", "bungalow", "cottage", "country", "dormer", "period")
_MONEY = re.compile(r"€\s?(\d{1,3}(?:,\d{3})+|\d+)")
_COUNT = re.compile(r"\d+")
_PATH = re.compile(r"^/[\w\-./]+$")
_PHOTO = re.compile(r"^[\w\-./=?&%]+$")


def middle_and_reach(ring: Ring) -> tuple[float, float, int]:
    """The ring's box's middle and the metres to its farthest corner (rounded up to 100 m): the circle Daft is asked for."""
    lons, lats = [p[0] for p in ring], [p[1] for p in ring]
    lat, lon = (min(lats) + max(lats)) / 2, (min(lons) + max(lons)) / 2
    reach = max(distance_m(lat, lon, la, lo) for la in (min(lats), max(lats)) for lo in (min(lons), max(lons)))
    return lat, lon, int(math.ceil(reach / 100) * 100)


def distance_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * EARTH_M * math.asin(min(1.0, math.sqrt(a)))


# One answer


def results(data: Any) -> tuple[list[dict[str, Any]], int]:
    """The homes in one answer, and how many the search found in all."""
    if not isinstance(data, dict) or not isinstance(data.get("listings"), list):
        raise SourceError("Daft answer has no listings")
    found = [x["listing"] for x in data["listings"] if isinstance(x, dict) and isinstance(x.get("listing"), dict)]
    paging = data.get("paging") if isinstance(data.get("paging"), dict) else {}
    total = paging.get("totalResults")
    return found, total if isinstance(total, int) and not isinstance(total, bool) and total >= 0 else len(found)


# One home


def _text(v: Any) -> str | None:
    return " ".join(v.split()) if isinstance(v, str) and v.strip() else None


def _compact(d: dict[str, Any]) -> dict[str, Any] | None:
    out = {k: v for k, v in d.items() if v not in (None, "", [], {})}
    return out or None


def price(text: Any) -> tuple[float | None, str | None]:
    """An amount in euro and its period ("month", "week" or None for a sale) from Daft's price text."""
    if not isinstance(text, str):
        return None, None
    m = _MONEY.search(text)
    if not m:
        return None, None
    amount = float(m.group(1).replace(",", ""))
    low = text.lower()
    period = "week" if "week" in low else "month" if "month" in low else None
    return (amount if amount > 0 else None), period


def counts(text: Any) -> list[int]:
    """The numbers in "2 Bed", "1, 2 & 3 bed", "Studio" (0)."""
    if not isinstance(text, str):
        return []
    found = [int(n) for n in _COUNT.findall(text)]
    if "studio" in text.lower():
        found.append(0)
    return sorted(set(found))


def kind(property_type: Any) -> tuple[str | None, str | None]:
    """Our type and filters.json's objectType tag, from Daft's propertyType ("Semi-D", "Apartments")."""
    t = (property_type or "").lower() if isinstance(property_type, str) else ""
    if not t:
        return None, None
    if any(w in t for w in FLATS):
        return "flat", "apartment"
    if any(w in t for w in TOWNHOUSES):
        return "townhouse", "house"
    if any(w in t for w in HOUSES):
        return "house", "house"
    if "site" in t or "land" in t:
        return "land", None
    return "other", None


def floor_m2(area: Any) -> float | None:
    if not isinstance(area, dict):
        return None
    try:
        value = float(str(area.get("value", "")).replace(",", ""))
    except ValueError:
        return None
    if not math.isfinite(value) or value <= 0:
        return None
    unit = area.get("unit")
    if unit == "METRES_SQUARED":
        return value
    if unit in ("SQUARE_FEET", "FEET_SQUARED"):
        return round(value / SQFT_PER_M2, 1)
    return None


def _photo(item: dict[str, Any]) -> str | None:
    media = item.get("media") if isinstance(item.get("media"), dict) else {}
    images = media.get("images") if isinstance(media.get("images"), list) else []
    first = images[0] if images and isinstance(images[0], dict) else {}
    url = first.get("size400x300") or first.get("size360x240")
    return url if isinstance(url, str) and url.startswith(PHOTOS) and _PHOTO.match(url[len(PHOTOS):]) else None


def _units(prs: Any, period: str | None) -> tuple[Units | None, int]:
    """A block's range of rents and bedrooms, from its units, and how many unit types it has."""
    subs = prs.get("subUnits") if isinstance(prs, dict) and isinstance(prs.get("subUnits"), list) else []
    prices, beds = [], []
    for u in subs:
        if not isinstance(u, dict):
            continue
        amount, per = price(u.get("price"))
        if amount is not None and per == period:
            prices.append(amount)
        beds += counts(u.get("numBedrooms"))
    if not prices and not beds:
        return None, len(subs)
    return Units(
        minPrice=min(prices) if prices else None, maxPrice=max(prices) if prices else None,
        minBeds=min(beds) if beds else None, maxBeds=max(beds) if beds else None,
    ), len(subs)


def to_listing(item: dict[str, Any], channel: str, region: RegionConfig, now: float) -> Listing | None:
    """One result as a home, or None for one of the other channel or with no usable point or page."""
    category = item.get("category")
    if category not in (("Rent",) if channel == "rent" else ("Buy", "New Homes")):
        return None
    point = item.get("point") if isinstance(item.get("point"), dict) else {}
    coords = point.get("coordinates")
    if not (isinstance(coords, list) and len(coords) == 2 and all(isinstance(c, (int, float)) and not isinstance(c, bool) and math.isfinite(c) for c in coords)):
        return None
    lon, lat = coords
    path = item.get("seoFriendlyPath")
    hid = item.get("id")
    if not isinstance(hid, int) or isinstance(hid, bool) or not isinstance(path, str) or not _PATH.match(path):
        return None
    amount, period = price(item.get("price"))
    rent = channel == "rent"
    if rent and period is None:
        amount = None  # a rent with no period said isn't one we can compare
    units, unit_types = _units(item.get("prs"), period) if item.get("prs") else (None, 0)
    beds = counts(item.get("numBedrooms"))
    if units is None and len(beds) > 1:  # "1 & 2 bed" with no units listed
        units = Units(minBeds=beds[0], maxBeds=beds[-1])
    baths = counts(item.get("numBathrooms"))
    ours, tag = kind(item.get("propertyType"))
    m2 = floor_m2(item.get("floorArea"))
    published = item.get("publishDate")
    days = int((now - published / 1000) // 86400) if isinstance(published, (int, float)) and not isinstance(published, bool) and 0 < published / 1000 <= now else None
    sections = item.get("sections") if isinstance(item.get("sections"), list) else []
    ber = item.get("ber") if isinstance(item.get("ber"), dict) else {}
    return Listing(
        id=f"daft:{hid}",
        lat=lat,
        lon=lon,
        url=ORIGIN + path,
        source="daft",
        price=amount,
        currency="EUR" if amount is not None else None,
        pricePeriod=(period if rent and amount is not None else None),
        beds=beds[0] if len(beds) == 1 else None,
        baths=baths[0] if len(baths) == 1 and baths[0] > 0 else None,
        type=ours,
        address=_text(item.get("title")),
        sqft=round(m2 * SQFT_PER_M2) if m2 else None,
        m2=m2,
        daysOnMarket=days,
        status="Price on application" if amount is None and (units is None or units.minPrice is None) else None,
        photo=_photo(item),
        units=units,
        tags=sorted([*([tag] if tag else []), *(["newHome"] if category == "New Homes" else [])]) or None,
        extra=_compact(
            {
                "ber": _text(ber.get("rating")) if ber.get("rating") not in ("NA", "SI_666") else None,  # energy rating, A1 to G
                "sellingType": _text(item.get("sellingType")),  # "By Private Treaty", "Auction"
                "unitTypes": unit_types or None,  # a block to let: how many kinds of flat it has
                "rentalSector": "Private Rental Sector" in sections or None,
                "priceText": _text(item.get("price")),
            }
        ),
    )


# The adapter


def _num(v: float) -> str:
    return str(int(v)) if float(v) == int(v) else str(v)


class DaftAdapter(Chained):
    name = "daft"
    label = "Daft"
    country = "ie"
    impersonate = "chrome"
    headers = HEADERS
    attribution = {"text": "Listings via Daft.ie", "url": ORIGIN}

    def __init__(self, client: httpx.AsyncClient, s: Settings, fetch: Fetch | None = None, clock: Callable[[], float] = time.time, **kw: Any):
        super().__init__(client, s, fetch, **kw)
        self.clock = clock

    def question(self, channel: str, ring: Ring, filters: Filters, page: int = 1) -> dict[str, Any]:
        """The search's JSON: the circle round the ring, one channel, the page, and the price, bedroom and type filters."""
        lat, lon, reach = middle_and_reach(ring)
        size = max(1, self.s.daft_page_size)
        wanted: list[dict[str, Any]] = [{"name": "adState", "values": ["published"]}]
        if filters.type in ASKED:
            wanted.append({"name": "propertyType", "values": ASKED[filters.type]})
        ranges = []
        if filters.minPrice is not None or filters.maxPrice is not None:
            ranges.append({"name": PRICE_RANGE[channel], "from": _num(filters.minPrice) if filters.minPrice is not None else "",
                           "to": _num(filters.maxPrice) if filters.maxPrice is not None else ""})
        if filters.minBeds is not None or filters.maxBeds is not None:
            ranges.append({"name": "numBeds", "from": str(filters.minBeds) if filters.minBeds is not None else "",
                           "to": str(filters.maxBeds) if filters.maxBeds is not None else ""})
        body: dict[str, Any] = {
            "section": SECTIONS[channel],
            "filters": wanted,
            "paging": {"from": str((page - 1) * size), "pageSize": str(size)},
            "sort": "distance",
            "geoFilter": {"geoSearchType": "POINT_AND_RADIUS", "lat": round(lat, 6), "lon": round(lon, 6), "rad": reach},
        }
        if ranges:
            body["ranges"] = ranges
        return body

    async def raw(self, channel: str, ring: Ring, bbox: BBox, filters: Filters, region: RegionConfig) -> str:
        """One request, the first page: the body as the source sent it (the probe, cli.py)."""
        return await self.fetch(SEARCH, self.question(channel, ring, filters))

    def parse(self, channel: str, body: str, region: RegionConfig) -> tuple[list[Listing], bool]:
        """One answer's homes (not trimmed to any area), and whether the search found more than it holds."""
        found, total = results(self.json(body))
        now = self.clock()
        return [h for r in found if (h := to_listing(r, channel, region, now)) is not None], total > len(found)

    async def pages(self, channel: str, ring: Ring, filters: Filters) -> tuple[list[dict[str, Any]], int, int]:
        """The search's results, page after page: (results, how many the search found, pages fetched)."""
        found: dict[Any, dict[str, Any]] = {}
        total, page = 0, 0
        cap = max(1, self.s.daft_max_pages)
        while page < cap:
            if page:
                await self.pause()
            page += 1
            items, total = results(self.json(await self.fetch(SEARCH, self.question(channel, ring, filters, page))))
            if self.chain is not None and self.last_via:
                cap = self.chain.page_cap(self.last_via, cap)
            before = len(found)
            for item in items:
                found.setdefault(item.get("id"), item)
            if len(found) >= total or len(found) == before or len(items) < max(1, self.s.daft_page_size):
                break
        return list(found.values()), total, page

    async def search(self, channel: str, ring: Ring, bbox: BBox, filters: Filters, region: RegionConfig) -> tuple[list[Listing], bool]:
        found, total, _ = await self.pages(channel, ring, filters)
        inside = prep(Polygon(ring))
        now = self.clock()
        homes = [h for r in found if (h := to_listing(r, channel, region, now)) is not None and inside.covers(Point(h.lon, h.lat))]
        return homes, total > len(found)


def create(client: httpx.AsyncClient, s: Settings) -> DaftAdapter:
    return DaftAdapter(client, s)
