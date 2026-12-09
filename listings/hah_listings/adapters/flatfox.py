"""Flatfox (flatfox.ch), Switzerland: homes to rent, and the few it has for sale, by its public API.

Two GETs, as Flatfox's own search page makes them (checked in a headless browser, 2026-12-09):

1. `https://flatfox.ch/api/v1/pin/?west=…&south=…&east=…&north=…&offer_type=RENT|SALE&max_count=…`
   answers every listing in the box as a pin: `[{pk, latitude, longitude, price_display, price_unit,
   selling_price}, …]`, newest first. `object_category` (repeated) narrows it to homes (APARTMENT,
   HOUSE, SHARED: rooms in a shared flat; not parking, commercial or storage space); `max_count`
   above 1000 is refused. It takes a box only (no polygon): the pins are cut to the drawn ring here.
2. `https://flatfox.ch/api/v1/public-listing/?pk=…&pk=…&expand=cover_image&limit=0` answers those
   listings' details as a list: rent a month in francs (gross, with the charges), rooms (Swiss
   rooms: the living room counts, a kitchen doesn't; "3.5"), living space, floor, the date it is
   free, the address, published date, features (`attributes`), the cover photo.

So a lookup is the pins and then the details of the homes inside the ring, at most
`flatfox_batch` at a time and `flatfox_max_batches` batches; a cell with more homes is `truncated`.

The API is public and documented (`flatfox.ch/en/docs/api/`: PublicListing; the pins endpoint is
the one its map uses) and answered plain requests without a key (2026-12-08/09). Flatfox's terms
were not found on a page a plain fetch reads. The same strict limits as every portal since
2026-12-08 (Andrew): `budget_flatfox` lookups a day, three requests at most each,
`pace_flatfox_s` apart. Transports: `transports_flatfox` (direct, then a Swiss IP).
"""

from __future__ import annotations

import math
import re
import time
from datetime import datetime
from typing import Any, Callable
from urllib.parse import urlencode

import httpx
from shapely.geometry import Point, Polygon
from shapely.prepared import prep

from ..config import RegionConfig, Settings
from ..models import Filters, Listing
from .base import BBox, Ring, SourceError
from .chained import Chained, Fetch

ORIGIN = "https://flatfox.ch"
PINS = ORIGIN + "/api/v1/pin/"
DETAILS = ORIGIN + "/api/v1/public-listing/"
PHOTOS = ORIGIN + "/thumb/"
HEADERS = {"Accept": "application/json", "Referer": ORIGIN + "/en/search/"}
SQFT_PER_M2 = 10.7639
CHANNELS = {"rent": "RENT", "buy": "SALE"}
#: what a lookup asks for: homes, and rooms in a shared flat to rent
ASKED = {
    "rent": {"flats": ["APARTMENT"], "houses": ["HOUSE"], "": ["APARTMENT", "HOUSE", "SHARED"]},
    "buy": {"flats": ["APARTMENT"], "houses": ["HOUSE"], "": ["APARTMENT", "HOUSE"]},
}
# object_type: ours, filters.json's objectType tag
HOUSES = {"SINGLE_HOUSE", "VILLA", "CHALET", "FARMHOUSE", "BIFAMILIAR_HOUSE", "MULTI_FAMILY_HOUSE", "CASTLE",
          "RUSTICO", "HOUSE", "BUNGALOW"}
TOWNHOUSES = {"ROW_HOUSE", "TERRACE_HOUSE", "SEMI_DETACHED_HOUSE"}
NEW_TYPES = {"NEW_BUILDING"}
_PATH = re.compile(r"^/[\w\-./%]+/$")
_PHOTO = re.compile(r"^/thumb/[\w\-./]+\?[\w=&\-.%]+$")
_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def box(ring: Ring) -> BBox:
    lons, lats = [p[0] for p in ring], [p[1] for p in ring]
    return min(lons), min(lats), max(lons), max(lats)


# The answers


def _number(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _positive(v: Any) -> float | None:
    if isinstance(v, str):
        try:
            v = float(v)
        except ValueError:
            return None
    return float(v) if _number(v) and v > 0 else None


def _text(v: Any) -> str | None:
    return " ".join(v.split()) if isinstance(v, str) and v.strip() else None


def _compact(d: dict[str, Any]) -> dict[str, Any] | None:
    out = {k: v for k, v in d.items() if v not in (None, "", [], {})}
    return out or None


def pins(data: Any) -> list[dict[str, Any]]:
    """The pins of the answer that have an id and a point, as the API gave them (newest first)."""
    if not isinstance(data, list):
        raise SourceError("Flatfox pins answer is not a list")
    return [p for p in data if isinstance(p, dict) and isinstance(p.get("pk"), int) and not isinstance(p.get("pk"), bool)
            and _number(p.get("latitude")) and _number(p.get("longitude"))]


def pin_price(p: dict[str, Any]) -> float | None:
    """A pin's whole price: a month's rent, or the asking price; None for a price per m² or a year."""
    if p.get("price_unit") == "monthly" and p.get("price_display_type") in (None, "TOTAL"):
        return _positive(p.get("price_display"))
    if p.get("price_unit") == "sell":
        return _positive(p.get("selling_price")) or _positive(p.get("price_display"))
    return None


def details(data: Any) -> list[dict[str, Any]]:
    """The details answer: a list (with `limit=0`), or a page of results."""
    if isinstance(data, dict) and isinstance(data.get("results"), list):
        data = data["results"]
    if not isinstance(data, list):
        raise SourceError("Flatfox details answer is not a list")
    return [a for a in data if isinstance(a, dict)]


# One home


def kind(ad: dict[str, Any]) -> tuple[str | None, str | None]:
    """(our type, filters.json's objectType tag)."""
    category, otype = ad.get("object_category"), ad.get("object_type")
    if category == "SHARED":
        return None, None
    if category == "HOUSE":
        if otype in TOWNHOUSES:
            return "townhouse", "house"
        return "house", "house"
    if category == "APARTMENT":
        return "flat", "apartment"
    return "other", None


def address(ad: dict[str, Any]) -> str | None:
    """"Bäckerstr. 62, 8004 Zürich" (the public address; a street only when the advertiser shows it)."""
    if _text(ad.get("public_address")):
        return _text(ad.get("public_address"))
    place = " ".join(p for p in (str(ad["zipcode"]) if _number(ad.get("zipcode")) else _text(ad.get("zipcode")), _text(ad.get("city"))) if p)
    return ", ".join(p for p in (_text(ad.get("street")), place or None) if p) or None


def _photo(ad: dict[str, Any]) -> str | None:
    cover = ad.get("cover_image")
    path = cover.get("url_thumb_m") if isinstance(cover, dict) else None
    return ORIGIN + path if isinstance(path, str) and _PHOTO.match(path) else None


def _days(ad: dict[str, Any], now: float) -> int | None:
    stamp = ad.get("published")
    if not isinstance(stamp, str):
        return None
    try:
        t = datetime.fromisoformat(stamp).timestamp()
    except ValueError:
        return None
    return int((now - t) // 86400) if t <= now else None


def _available(ad: dict[str, Any], now: float) -> str | None:
    if ad.get("moving_date_type") == "imm":
        return time.strftime("%Y-%m-%d", time.gmtime(now))  # "immediately"
    d = ad.get("moving_date")
    return d if ad.get("moving_date_type") == "dat" and isinstance(d, str) and _DATE.match(d) else None


def to_listing(ad: dict[str, Any], point: tuple[float, float] | None, region: RegionConfig, now: float) -> Listing | None:
    """One listing as a home, or None when it has no page or point, or isn't open."""
    pk, path = ad.get("pk"), ad.get("url")
    if not isinstance(pk, int) or isinstance(pk, bool) or not isinstance(path, str) or not _PATH.match(path):
        return None
    if ad.get("status") not in (None, "act") or ad.get("reserved"):
        return None
    if ad.get("object_category") not in ("APARTMENT", "HOUSE", "SHARED"):
        return None  # parking, commercial, storage space
    if point is None:
        if not (_number(ad.get("latitude")) and _number(ad.get("longitude"))):
            return None
        point = (float(ad["longitude"]), float(ad["latitude"]))
    lon, lat = point
    rent = ad.get("offer_type") == "RENT"
    ours, tag = kind(ad)
    room = ad.get("object_category") == "SHARED"
    price = _positive(ad.get("rent_gross")) or _positive(ad.get("price_display")) if rent else _positive(ad.get("price_display"))
    if rent and ad.get("price_unit") not in (None, "monthly"):
        price = None  # a price a year or per m² (rare for homes)
    rooms = _positive(ad.get("number_of_rooms"))
    m2 = _positive(ad.get("livingspace"))
    attributes = {a.get("name") for a in ad.get("attributes") or [] if isinstance(a, dict)}
    year = ad.get("year_built")
    floor = ad.get("floor")
    tags = [
        *([tag] if tag else []),
        *(["roomShare"] if room else []),
        *(["parking"] if attributes & {"garage", "parkingspace"} else []),
        *(["newHome"] if ad.get("object_type") in NEW_TYPES else []),
    ]
    return Listing(
        id=f"flatfox:{pk}",
        lat=lat,
        lon=lon,
        url=ORIGIN + path,
        source="flatfox",
        price=price,
        currency=region.currency if price is not None else None,
        pricePeriod="month" if price is not None and rent else None,
        beds=float(max(0, math.floor(rooms) - 1)) if rooms and not room else None,  # "3.5 rooms": two bedrooms
        type=ours,
        address=address(ad),
        sqft=round(m2 * SQFT_PER_M2) if m2 else None,
        m2=m2,
        yearBuilt=year if isinstance(year, int) and not isinstance(year, bool) and 1000 < year < 2100 else None,
        daysOnMarket=_days(ad, now),
        availableFrom=_available(ad, now) if rent else None,
        status="Room in a shared flat" if room else None,
        photo=_photo(ad),
        tags=sorted(set(tags)) or None,
        remarks=_text(ad.get("short_title")),
        extra=_compact(
            {
                "rooms": rooms,  # Swiss rooms: the living room counts ("3.5")
                "rentNet": _positive(ad.get("rent_net")) if rent else None,  # a month, without the charges
                "charges": _positive(ad.get("rent_charges")) if rent else None,  # a month: heating, water, upkeep
                "floor": floor if isinstance(floor, int) and not isinstance(floor, bool) else None,
                "furnished": True if ad.get("is_furnished") else None,
                "temporary": True if ad.get("is_temporary") else None,
                "pets": True if "petsallowed" in attributes else None,
                "plotM2": _positive(ad.get("surface_property")),
            }
        ),
    )


# The adapter


class FlatfoxAdapter(Chained):
    name = "flatfox"
    label = "Flatfox"
    country = "ch"
    impersonate = "chrome"
    headers = HEADERS
    attribution = {"text": "Listings via Flatfox", "url": ORIGIN}

    def __init__(self, client: httpx.AsyncClient, s: Settings, fetch: Fetch | None = None, clock: Callable[[], float] = time.time, **kw: Any):
        super().__init__(client, s, fetch, **kw)
        self.clock = clock

    def pins_url(self, channel: str, ring: Ring, filters: Filters) -> str:
        west, south, east, north = box(ring)
        q: list[tuple[str, Any]] = [("west", round(west, 6)), ("south", round(south, 6)), ("east", round(east, 6)),
                                    ("north", round(north, 6)), ("offer_type", CHANNELS[channel]),
                                    ("max_count", self.s.flatfox_max_pins)]
        q += [("object_category", c) for c in ASKED[channel][filters.type if filters.type in ("flats", "houses") else ""]]
        return PINS + "?" + urlencode(q)

    def details_url(self, pks: list[int]) -> str:
        return DETAILS + "?" + urlencode([("expand", "cover_image"), ("limit", 0), *(("pk", p) for p in pks)])

    async def search(self, channel: str, ring: Ring, bbox: BBox, filters: Filters, region: RegionConfig) -> tuple[list[Listing], bool]:
        if channel not in CHANNELS:
            return [], False
        found = pins(self.json(await self.fetch(self.pins_url(channel, ring, filters))))
        inside = prep(Polygon(ring))
        lo, hi = filters.minPrice, filters.maxPrice

        def wanted_price(p: dict[str, Any]) -> bool:
            price = pin_price(p)
            return price is None or ((lo is None or price >= lo) and (hi is None or price <= hi))

        # newest first (ids rise with time): what a busy cell keeps when it has more than the batches hold
        points = {p["pk"]: (float(p["longitude"]), float(p["latitude"])) for p in found}
        ids = sorted((pk for p in found if inside.covers(Point(points[pk := p["pk"]])) and wanted_price(p)), reverse=True)
        size, batches = max(1, self.s.flatfox_batch), max(1, self.s.flatfox_max_batches)
        wanted = ids[: size * batches]
        ads: list[dict[str, Any]] = []
        for i in range(0, len(wanted), size):
            await self.pause()
            ads += details(self.json(await self.fetch(self.details_url(wanted[i : i + size]))))
        now = self.clock()
        homes = [h for ad in ads if (h := to_listing(ad, points.get(ad.get("pk")), region, now)) is not None]
        capped = len(ids) > len(wanted) or len(found) >= self.s.flatfox_max_pins
        return [h for h in homes if inside.covers(Point(h.lon, h.lat))], capped


def create(client: httpx.AsyncClient, s: Settings) -> FlatfoxAdapter:
    return FlatfoxAdapter(client, s)
