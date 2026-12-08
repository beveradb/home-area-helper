"""Bien'ici (bienici.com), France: estate agents' homes to rent and for sale, by its website's own JSON search.

`GET https://www.bienici.com/realEstateAds.json?filters=<JSON>` answers `{"total": n, "from": 0,
"perPage": 300, "realEstateAds": [...]}`. The filter JSON carries the area as `limit`, a Google
encoded polyline (precision 5) with **latitude first**: a polygon, and its shape is honoured, not
just its box. `filterType` is `rent` or `buy`, `propertyType` a list (`house`, `flat`), `from` and
`size` the paging (300 took), `sortBy`/`sortOrder` the order (newest first here), and `minPrice`,
`maxPrice`, `minBedrooms`, `maxBedrooms` narrow it. See listings/README.md, "Bien'ici", for what
was probed (2026-12-08).

**Most ads blur their position** (`blurInfo`): `exact` is the home's own point (about 1 in 9);
`disk` is a point within `radius` metres of it (50 to 250 m for most, a few 500 or 1000);
`cityOrArrondissement` is only the middle of the commune. A home is kept when its point is exact
or within `bienici_max_blur_m` (250 m) of the truth, and says how far off it may be
(`extra.placedWithinM`); the rest are left out, since a pin in the middle of an arrondissement
says nothing about the area drawn.

Rents are per month, charges included, in euros. A new development ("programme") may give a range
of prices and rooms: it is shown as "from", like a rental building in the United States.

No key, no cookie. Getting round a refusal is not approved for this source: HTTP 403 or 429, or
an answer that isn't JSON, is `Blocked` and the service's breaker pauses the source.
"""

from __future__ import annotations

import asyncio
import json
import math
import random
import re
import time
from datetime import datetime
from typing import Any, Awaitable, Callable

import httpx
from shapely.geometry import Point, Polygon
from shapely.prepared import prep

from ..config import RegionConfig, Settings
from ..models import Filters, Listing, Units
from .base import BBox, Blocked, Ring, SourceError
from .funda import encode_polyline

ORIGIN = "https://www.bienici.com"
SEARCH = ORIGIN + "/realEstateAds.json"
# a home's page: the site routes on the ad's id, whatever words come before it
PAGE = ORIGIN + "/annonce/{id}"
# the only photo host the app's Content-Security-Policy allows for this source (app/public/_headers)
PHOTOS = "https://file.bienici.com/photo/"
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json",
}
# Bien'ici's property types we ask for, as ours; a "programme" (new development) comes with them unasked
KINDS = {"flat": "flat", "house": "house"}
# a home's type in filters.json's words (objectType)
TYPE_TAGS = {"flat": "apartment", "house": "house"}
# Filters.type, as the `propertyType` list it narrows the search to
ASKED = {"flats": ["flat"], "houses": ["house"]}
SQFT_PER_M2 = 10.7639
_ID = re.compile(r"^[\w\-.]+$")
_PHOTO = re.compile(r"^[\w\-.]+$")
_DAY = re.compile(r"^\d{4}-\d{2}-\d{2}")


def polyline(ring: Ring) -> str:
    """The ring as the search reads it: an encoded polyline, latitude first."""
    return encode_polyline([(lat, lon) for lon, lat in ring])


# One answer


def ads(body: str) -> tuple[list[dict[str, Any]], int]:
    """The ads in one answer, and how many the search found in all.

    `Blocked` for an answer that isn't JSON (a challenge page); `SourceError` for JSON of a shape
    we don't know.
    """
    try:
        data = json.loads(body)
    except ValueError as exc:
        raise Blocked("Bien'ici answered with something that is not JSON") from exc
    if not isinstance(data, dict) or not isinstance(data.get("realEstateAds"), list):
        raise SourceError("Bien'ici answer has no realEstateAds list")
    found = [a for a in data["realEstateAds"] if isinstance(a, dict)]
    total = data.get("total")
    return found, total if isinstance(total, int) and not isinstance(total, bool) and total >= 0 else len(found)


# One home


def _number(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _positive(v: Any) -> float | None:
    return v if _number(v) and v > 0 else None


def _text(v: Any) -> str | None:
    return " ".join(v.split()) if isinstance(v, str) and v.strip() else None


def _compact(d: dict[str, Any]) -> dict[str, Any] | None:
    out = {k: v for k, v in d.items() if v not in (None, "", [], {})}
    return out or None


def _span(v: Any) -> tuple[float, float] | None:
    """A development's `[least, most]`, where a single home has one number."""
    if isinstance(v, list) and v and all(_positive(n) for n in v):
        return min(v), max(v)
    return None


def point(ad: dict[str, Any], max_blur_m: float) -> tuple[float, float, float | None] | None:
    """Where the ad is, (lat, lon, metres it may be off by: None when exact); None when it only names its commune."""
    blur = ad.get("blurInfo") if isinstance(ad.get("blurInfo"), dict) else {}
    position = blur.get("position") if isinstance(blur.get("position"), dict) else {}
    lat, lon = position.get("lat"), position.get("lon")
    if not (_number(lat) and _number(lon)):
        return None
    if blur.get("type") == "exact":
        return lat, lon, None
    radius = _positive(blur.get("radius"))
    if blur.get("type") == "disk" and radius and radius <= max_blur_m:
        return lat, lon, radius
    return None


def address(ad: dict[str, Any]) -> str | None:
    """Quarter and town, "Tête d'Or - Vitton, 69006 Lyon 6e": the search gives no street."""
    district = ad.get("district") if isinstance(ad.get("district"), dict) else {}
    town = " ".join(p for p in (_text(ad.get("postalCode")), _text(ad.get("city"))) if p)
    return ", ".join(p for p in (_text(district.get("libelle")), town) if p) or None


def _photo(ad: dict[str, Any]) -> str | None:
    photos = ad.get("photos") if isinstance(ad.get("photos"), list) else []
    url = photos[0].get("url") if photos and isinstance(photos[0], dict) else None
    return url if isinstance(url, str) and url.startswith(PHOTOS) and _PHOTO.match(url[len(PHOTOS):]) else None


def _status(ad: dict[str, Any], programme: bool) -> str | None:
    if ad.get("adType") == "lifeAnnuitySale":
        return "Life annuity sale (viager)"  # the price is not what the home costs
    if programme:
        return "New development"
    if ad.get("isInSeniorResidence") is True:
        return "Senior residence"
    if ad.get("isInStudentResidence") is True:
        return "Student residence"
    return None


def to_listing(ad: dict[str, Any], channel: str, region: RegionConfig, now: float, max_blur_m: float = 250) -> Listing | None:
    """One ad as a home, or None for one of the other channel, with no usable point or with no page."""
    if ad.get("transactionType") != channel:
        return None
    where = point(ad, max_blur_m)
    aid = ad.get("id")
    if where is None or not isinstance(aid, str) or not _ID.match(aid):
        return None
    lat, lon, off = where
    rent = channel == "rent"
    programme = ad.get("propertyType") == "programme"
    kind = KINDS.get(ad.get("propertyType") or "")
    amount, prices = _positive(ad.get("price")), _span(ad.get("price"))
    rooms, room_span = _positive(ad.get("roomsQuantity")), _span(ad.get("roomsQuantity"))
    bedrooms = ad.get("bedroomsQuantity")
    # the bedrooms where the ad counts them; else its rooms ("pièces") less one, a studio having none
    beds = bedrooms if _number(bedrooms) and bedrooms >= 0 else int(rooms) - 1 if rooms and rooms >= 1 else None
    units = None
    if prices or room_span:
        units = Units(
            minPrice=prices[0] if prices else None, maxPrice=prices[1] if prices else None,
            minBeds=max(0, int(room_span[0]) - 1) if room_span else None, maxBeds=max(0, int(room_span[1]) - 1) if room_span else None,
        )
    baths = sum(v for k in ("bathroomsQuantity", "showerRoomsQuantity") if (v := _positive(ad.get(k)))) or None
    m2, land, year = _positive(ad.get("surfaceArea")), _positive(ad.get("landSurfaceArea")), ad.get("yearOfConstruction")
    listed, free = ad.get("publicationDate"), ad.get("availableDate")
    days = None
    if isinstance(listed, str) and _DAY.match(listed):
        try:
            days = max(0, int((now - datetime.fromisoformat(listed[:19] + "+00:00").timestamp()) // 86400))
        except ValueError:
            pass
    new = ad.get("newProperty") is True or programme
    tags = sorted({
        *([TYPE_TAGS[kind]] if kind else []),
        *(["newHome"] if new and not rent else []),
        *(["student"] if rent and ad.get("isInStudentResidence") is True else []),
    })
    priced = amount is not None or prices is not None
    return Listing(
        id=f"bienici:{aid}",
        lat=lat,
        lon=lon,
        url=PAGE.format(id=aid),
        source="bienici",
        price=amount,
        currency=region.currency if priced else None,
        pricePeriod="month" if rent and priced else None,
        beds=beds,
        baths=baths,
        type=kind,
        address=address(ad),
        sqft=round(m2 * SQFT_PER_M2) if m2 else None,
        m2=m2,
        lotSqft=round(land * SQFT_PER_M2) if land else None,
        yearBuilt=int(year) if _number(year) and 1000 <= year <= 2100 else None,
        daysOnMarket=days,
        status=_status(ad, programme),
        photo=_photo(ad),
        units=units,
        parking=_positive(ad.get("parkingPlacesQuantity")),
        availableFrom=free[:10] if rent and isinstance(free, str) and _DAY.match(free) else None,
        tags=tags or None,
        extra=_compact(
            {
                "rooms": rooms,
                "placedWithinM": off,  # the pin is within this many metres of the home: the ad blurs its position
                "charges": _positive(ad.get("charges")) if rent else None,  # a month, already in the rent
                "furnished": True if ad.get("isFurnished") is True else None,
                "floor": ad.get("floor") if _number(ad.get("floor")) else None,
                "elevator": True if ad.get("hasElevator") is True else None,
                "energyClass": _text(ad.get("energyClassification")),
                "landM2": land,
                "postcode": _text(ad.get("postalCode")),
                "city": _text(ad.get("city")),
                "flatShare": True if ad.get("flatSharing") is True else None,
                "listedOn": listed[:10] if isinstance(listed, str) and _DAY.match(listed) else None,
            }
        ),
    )


# The adapter


def _num(v: float) -> int | float:
    return int(v) if float(v) == int(v) else v


class BienIciAdapter:
    name = "bienici"
    attribution = {"text": "Listings via Bien'ici", "url": ORIGIN}

    def __init__(
        self,
        client: httpx.AsyncClient,
        s: Settings,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
        rng: Callable[[float, float], float] = random.uniform,
        clock: Callable[[], float] = time.time,
    ):
        self.client, self.s = client, s
        self.sleep, self.rng, self.clock = sleep, rng, clock

    def build_filters(self, channel: str, ring: Ring, filters: Filters, page: int = 1) -> dict[str, Any]:
        """The search's `filters`: the area, one channel, the page, and the price and bedroom filters in its names."""
        size = max(1, self.s.bienici_page_size)
        out: dict[str, Any] = {
            "size": size,
            "from": (page - 1) * size,
            "page": page,
            "filterType": "rent" if channel == "rent" else "buy",
            "propertyType": ASKED.get(filters.type or "", ["house", "flat"]),
            "sortBy": "publicationDate",
            "sortOrder": "desc",
            "onTheMarket": [True],
            "limit": polyline(ring),
        }
        for ours, theirs in (("minPrice", "minPrice"), ("maxPrice", "maxPrice"), ("minBeds", "minBedrooms"), ("maxBeds", "maxBedrooms")):
            value = getattr(filters, ours)
            if value is not None:
                out[theirs] = _num(value)
        return out

    async def fetch(self, filters: dict[str, Any]) -> str:
        """The answer's text. Raises Blocked on 403 or 429, SourceError on other failures."""
        params = {"filters": json.dumps(filters, separators=(",", ":"))}
        try:
            response = await self.client.get(SEARCH, params=params, headers=HEADERS, timeout=self.s.upstream_timeout_s)
        except httpx.HTTPError as exc:
            raise SourceError(f"Bien'ici request failed: {type(exc).__name__}") from exc
        if response.status_code in (403, 429):
            raise Blocked(f"Bien'ici answered HTTP {response.status_code}")
        if response.status_code != 200:
            raise SourceError(f"Bien'ici answered HTTP {response.status_code}")
        return response.text

    async def raw(self, channel: str, ring: Ring, bbox: BBox, filters: Filters, region: RegionConfig) -> str:
        """One request, the first page: the body as the source sent it (the probe, cli.py)."""
        return await self.fetch(self.build_filters(channel, ring, filters))

    def parse(self, channel: str, body: str, region: RegionConfig) -> tuple[list[Listing], bool]:
        """One answer's homes (not trimmed to any area), and whether the search found more than it holds."""
        found, total = ads(body)
        now = self.clock()
        homes = [h for a in found if (h := to_listing(a, channel, region, now, self.s.bienici_max_blur_m)) is not None]
        return homes, total > len(found)

    async def pages(self, channel: str, ring: Ring, filters: Filters) -> tuple[list[dict[str, Any]], int, int]:
        """The search's ads, page after page: (ads, how many the search found, pages fetched)."""
        found: dict[Any, dict[str, Any]] = {}
        total, page = 0, 0
        while page < max(1, self.s.bienici_max_pages):
            if page:
                await self.sleep(max(0.0, self.s.pace_s + self.rng(-self.s.pace_jitter_s, self.s.pace_jitter_s)))
            page += 1
            items, total = ads(await self.fetch(self.build_filters(channel, ring, filters, page)))
            before = len(found)
            for item in items:
                found.setdefault(item.get("id"), item)
            if len(found) >= total or len(found) == before:
                break
        return list(found.values()), total, page

    async def search(self, channel: str, ring: Ring, bbox: BBox, filters: Filters, region: RegionConfig) -> tuple[list[Listing], bool]:
        found, total, _ = await self.pages(channel, ring, filters)
        inside = prep(Polygon(ring))
        now = self.clock()
        homes = [
            h for a in found
            if (h := to_listing(a, channel, region, now, self.s.bienici_max_blur_m)) is not None and inside.covers(Point(h.lon, h.lat))
        ]
        return homes, total > len(found)


def create(client: httpx.AsyncClient, s: Settings) -> BienIciAdapter:
    return BienIciAdapter(client, s)
