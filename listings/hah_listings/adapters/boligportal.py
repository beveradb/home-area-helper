"""BoligPortal (boligportal.dk), Denmark: homes to rent, by the search API behind its website's map. Rentals only.

Two requests, both POSTs of JSON, as the website's map makes them:

1. `https://www.boligportal.dk/api/search/map` with `{"filter": {...}, "bbox": {"min_lat", "max_lat",
   "min_lng", "max_lng"}}` answers every home to let in the box as GeoJSON points:
   `{"results": {"features": [{"properties": {"ad_id", "price_formatted"}, "geometry": {...}}]}}`.
   The filter takes `categories` (rental_apartment, rental_house, rental_townhouse, rental_room, …),
   `min_monthly_rent`/`max_monthly_rent` and the box again (`min_lat` … `max_lng`); both were seen to
   narrow the answer (2026-12-08).
2. `https://www.boligportal.dk/api/listings` with the ads' ids (a list) answers their details: rent a
   month in kroner, rooms (the living room among them), floor area, kind, the date it is free from,
   features (pets, furnished, students only, parking), the street when the landlord shows it, photos.

So a lookup is the map and then the details of the homes inside the ring, at most
`boligportal_batch` at a time and `boligportal_max_batches` batches; a cell with more homes than
that is `truncated`. Each home is placed at its map point (the details round theirs to 3 decimals).

The website's pages are behind Cloudflare's check (403 to plain requests, 2026-12-08); these two
endpoints answered plain requests (curl_cffi as Chrome). BoligPortal's terms forbid automated use
without its consent (robots.txt says so). Andrew's rule (2026-12-08): getting round a block is a yes
if it can't harm the service and our limits stay strict and low: `budget_boligportal` lookups a day,
three requests at most each, `pace_boligportal_s` apart. Transports: `transports_boligportal`
(direct, then a Danish residential IP through ProxyEmpire).
"""

from __future__ import annotations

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
from .base import BBox, Ring, SourceError
from .chained import Chained, Fetch

ORIGIN = "https://www.boligportal.dk"
MAP = ORIGIN + "/api/search/map"
DETAILS = ORIGIN + "/api/listings"
PHOTOS = "https://image-lambda.boligportal.dk/"
HEADERS = {"Accept": "application/json", "Origin": ORIGIN, "Referer": ORIGIN + "/lejeboliger/"}
SQFT_PER_M2 = 10.7639
# category: ours, filters.json's objectType tag, and the Danish word shown
KINDS = {
    "rental_apartment": ("flat", "apartment", "Lejlighed"),
    "rental_condominium": ("flat", "apartment", "Ejerlejlighed"),
    "rental_housing_cooperative": ("flat", "apartment", "Andelsbolig"),
    "rental_youth_housing": ("flat", "apartment", "Ungdomsbolig"),
    "rental_house": ("house", "house", "Hus"),
    "rental_villa": ("house", "house", "Villa"),
    "rental_parcel_house": ("house", "house", "Parcelhus"),
    "rental_detached_single_family_house": ("house", "house", "Fritliggende enfamiliehus"),
    "rental_small_house": ("house", "house", "Småhus"),
    "rental_city_house": ("townhouse", "house", "Byhus"),
    "rental_double_house": ("house", "house", "Dobbelthus"),
    "rental_half_double_house": ("house", "house", "Halvt dobbelthus"),
    "rental_multi_family_house": ("house", "house", "Flerfamiliehus"),
    "rental_townhouse": ("townhouse", "house", "Rækkehus"),
    "rental_summer_house": ("house", "house", "Sommerhus"),
    "rental_room": (None, None, "Værelse"),
    "rental_club_room": (None, None, "Klubværelse"),
}
ASKED = {
    "flats": ["rental_apartment", "rental_condominium", "rental_housing_cooperative"],
    "houses": ["rental_house", "rental_villa", "rental_parcel_house", "rental_detached_single_family_house", "rental_small_house",
               "rental_city_house", "rental_double_house", "rental_half_double_house", "rental_townhouse"],
}
ROOMS = ("rental_room", "rental_club_room")
_PATH = re.compile(r"^/[\w\-./%]+$")
_PHOTO = re.compile(r"^[\w\-./]+$")
_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def box(ring: Ring) -> BBox:
    lons, lats = [p[0] for p in ring], [p[1] for p in ring]
    return min(lons), min(lats), max(lons), max(lats)


# The answers


def points(data: Any) -> tuple[dict[int, tuple[float, float]], int]:
    """Each ad's point (lon, lat) from the map's answer, by id, and how many ads it named."""
    results = data.get("results") if isinstance(data, dict) else None
    features = results.get("features") if isinstance(results, dict) else None
    if not isinstance(features, list):
        raise SourceError("BoligPortal map answer has no features")
    out: dict[int, tuple[float, float]] = {}
    for f in features:
        props = f.get("properties") if isinstance(f, dict) and isinstance(f.get("properties"), dict) else {}
        geometry = f.get("geometry") if isinstance(f, dict) and isinstance(f.get("geometry"), dict) else {}
        coords = geometry.get("coordinates")
        ad = props.get("ad_id")
        if props.get("type", "AD") != "AD" or not isinstance(ad, int) or isinstance(ad, bool):
            continue
        if isinstance(coords, list) and len(coords) == 2 and all(_number(c) for c in coords):
            out[ad] = (float(coords[0]), float(coords[1]))
    return out, len(features)


def details(data: Any) -> list[dict[str, Any]]:
    if not isinstance(data, list):
        raise SourceError("BoligPortal details answer is not a list")
    return [a for a in data if isinstance(a, dict)]


# One home


def _number(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _positive(v: Any) -> float | None:
    return float(v) if _number(v) and v > 0 else None


def _text(v: Any) -> str | None:
    return " ".join(v.split()) if isinstance(v, str) and v.strip() else None


def _compact(d: dict[str, Any]) -> dict[str, Any] | None:
    out = {k: v for k, v in d.items() if v not in (None, "", [], {})}
    return out or None


def address(ad: dict[str, Any]) -> str | None:
    """Street and number when the landlord shows them, then postcode and area: "Gothersgade 95, 1123 København K"."""
    street = " ".join(p for p in (_text(ad.get("street_name")), _text(ad.get("street_number"))) if p) if _text(ad.get("street_name")) else None
    place = " ".join(p for p in (_text(ad.get("postal_code")), _text(ad.get("city_area")) or _text(ad.get("city"))) if p) or None
    return ", ".join(p for p in (street, place) if p) or None


def _photo(ad: dict[str, Any]) -> str | None:
    images = [i for i in ad.get("images") or [] if isinstance(i, dict) and not i.get("is_floor_plan")]
    url = images[0].get("url") if images else None
    return url if isinstance(url, str) and url.startswith(PHOTOS) and _PHOTO.match(url[len(PHOTOS):]) else None


def _days(ad: dict[str, Any], now: float) -> int | None:
    stamp = ad.get("advertised_date")
    if not isinstance(stamp, str):
        return None
    try:
        t = datetime.fromisoformat(stamp).timestamp()
    except ValueError:
        return None
    return int((now - t) // 86400) if t <= now else None


def to_listing(ad: dict[str, Any], point: tuple[float, float] | None, region: RegionConfig, now: float) -> Listing | None:
    """One ad as a home, or None when it has no point or page, or isn't open."""
    aid, path = ad.get("id"), ad.get("url")
    if not isinstance(aid, int) or isinstance(aid, bool) or not isinstance(path, str) or not _PATH.match(path):
        return None
    if ad.get("state") not in (None, "ACTIVE_APPROVED") or ad.get("deleted"):
        return None
    if point is None:
        loc = ad.get("location") if isinstance(ad.get("location"), dict) else {}
        if not (_number(loc.get("lat")) and _number(loc.get("lng"))):
            return None
        point = (float(loc["lng"]), float(loc["lat"]))
    lon, lat = point
    category = ad.get("category") if isinstance(ad.get("category"), str) else ""
    ours, tag, word = KINDS.get(category, ("other", None, None))
    room = category in ROOMS
    features = ad.get("features") if isinstance(ad.get("features"), dict) else {}
    rent = _positive(ad.get("monthly_rent"))
    rooms = _positive(ad.get("rooms"))
    m2 = _positive(ad.get("size_m2"))
    available = ad.get("available_from")
    period = ad.get("rental_period")
    tags = [
        *([tag] if tag else []),
        *(["roomShare"] if room else []),
        *(["student"] if features.get("student_only") or category == "rental_youth_housing" else []),
        *(["parking"] if features.get("parking") else []),
        *(["newHome"] if ad.get("is_newbuild") else []),
    ]
    return Listing(
        id=f"boligportal:{aid}",
        lat=lat,
        lon=lon,
        url=ORIGIN + path,
        source="boligportal",
        price=rent,
        currency=region.currency if rent is not None else None,
        pricePeriod="month" if rent is not None else None,
        beds=float(max(0, math.floor(rooms) - 1)) if rooms and not room else None,  # "2.5 værelser": one bedroom
        type=ours,
        address=address(ad),
        sqft=round(m2 * SQFT_PER_M2) if m2 else None,
        m2=m2,
        daysOnMarket=_days(ad, now),
        availableFrom=available if isinstance(available, str) and _DATE.match(available) else None,
        status="Room in a shared home" if room else None,
        photo=_photo(ad),
        tags=sorted(set(tags)) or None,
        remarks=_text(ad.get("title")),
        extra=_compact(
            {
                "kind": word,  # Lejlighed, Rækkehus, Værelse…
                "rooms": rooms,  # værelser, the living room among them
                "monthsAtMost": period if isinstance(period, int) and not isinstance(period, bool) and period > 0 else None,
                "extraCosts": _positive(ad.get("monthly_rent_extra_costs")),  # a month, on top of the rent (heating, water)
                "deposit": _positive(ad.get("deposit")),
                "furnished": True if features.get("furnished") else None,
                "pets": True if features.get("pet_friendly") else None,
                "socialHousing": True if ad.get("social_housing") else None,
                "energyLabel": _text(ad.get("energy_rating")),
            }
        ),
    )


# The adapter


class BoligPortalAdapter(Chained):
    name = "boligportal"
    label = "BoligPortal"
    country = "dk"
    impersonate = "chrome"
    headers = HEADERS
    attribution = {"text": "Listings via BoligPortal.dk", "url": ORIGIN}

    def __init__(self, client: httpx.AsyncClient, s: Settings, fetch: Fetch | None = None, clock: Callable[[], float] = time.time, **kw: Any):
        super().__init__(client, s, fetch, **kw)
        self.clock = clock

    def question(self, ring: Ring, filters: Filters) -> dict[str, Any]:
        """The map's JSON: the ring's box, the kinds of home, and the rent filters."""
        west, south, east, north = box(ring)
        bbox = {"min_lat": round(south, 6), "max_lat": round(north, 6), "min_lng": round(west, 6), "max_lng": round(east, 6)}
        wanted: dict[str, Any] = {"categories": {"values": ASKED.get(filters.type or "")}, **bbox}
        if filters.minPrice is not None:
            wanted["min_monthly_rent"] = filters.minPrice
        if filters.maxPrice is not None:
            wanted["max_monthly_rent"] = filters.maxPrice
        return {"filter": wanted, "bbox": bbox}

    async def search(self, channel: str, ring: Ring, bbox: BBox, filters: Filters, region: RegionConfig) -> tuple[list[Listing], bool]:
        if channel != "rent":  # the region asks Boligsiden for homes for sale (config.py, `channels`)
            return [], False
        found, _ = points(self.json(await self.fetch(MAP, self.question(ring, filters))))
        inside = prep(Polygon(ring))
        # newest first (ids rise with time): what a busy cell keeps when it has more than the batches hold
        ids = sorted((a for a, p in found.items() if inside.covers(Point(p))), reverse=True)
        size, batches = max(1, self.s.boligportal_batch), max(1, self.s.boligportal_max_batches)
        wanted = ids[: size * batches]
        ads: list[dict[str, Any]] = []
        for i in range(0, len(wanted), size):
            await self.pause()
            ads += details(self.json(await self.fetch(DETAILS, wanted[i : i + size])))
        now = self.clock()
        homes = [h for ad in ads if (h := to_listing(ad, found.get(ad.get("id")), region, now)) is not None]
        return [h for h in homes if inside.covers(Point(h.lon, h.lat))], len(ids) > len(wanted)


def create(client: httpx.AsyncClient, s: Settings) -> BoligPortalAdapter:
    return BoligPortalAdapter(client, s)
