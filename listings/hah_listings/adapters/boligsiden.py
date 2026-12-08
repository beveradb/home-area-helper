"""Boligsiden (boligsiden.dk), Denmark: homes for sale, by the search API behind its website. Sales only.

`GET https://api.boligsiden.dk/search/cases?polygon=<lon,lat|lon,lat|…>&per_page=100&page=1` answers
`{"cases": [...], "totalHits": N}`, each home with its own `coordinates {lat, lon}`. The polygon is
longitude first, its points joined with `|` (`%7C`) and closed. It takes `addressTypes` (comma-joined:
villa, condo, terraced house, cooperative, …), `priceMin`/`priceMax` (kroner), `numberOfRoomsMin`/
`numberOfRoomsMax` and `areaMin`/`areaMax` (m²); each was seen to narrow the answer (2026-12-08).
An unknown parameter is ignored without a word, so the polygon is checked by the homes' own points.

Danish homes are counted in rooms (værelser), the living room among them: a home's `beds` is its
rooms less one, and the bedroom filters go upstream as rooms. A co-operative flat (andelsbolig) is a
share in the building, not the flat itself: it is a flat here, its kind in `extra.kind`. Answers are
big (about 35 kB a home: its building's records and its sale history), so a lookup asks for one page
of 100 and a second for a busier cell (`boligsiden_max_pages`).

The API's robots.txt disallows everything, and the website is behind Cloudflare's check; the API
answered plain requests (curl_cffi as Chrome). Andrew's rule (2026-12-08): getting round a block is a
yes if it can't harm the service and our limits stay strict and low (`budget_boligsiden`,
`pace_boligsiden_s`). Transports: `transports_boligsiden` (direct, then a Danish residential IP).
"""

from __future__ import annotations

import math
import re
from typing import Any
from urllib.parse import quote

import httpx
from shapely.geometry import Point, Polygon
from shapely.prepared import prep

from ..catalogue import upstream
from ..config import RegionConfig, Settings
from ..models import Filters, Listing
from .base import BBox, Ring, SourceError
from .chained import Chained

ORIGIN = "https://www.boligsiden.dk"
SEARCH = "https://api.boligsiden.dk/search/cases"
PAGE = ORIGIN + "/adresse/{slug}"
PHOTOS = "https://images.boligsiden.dk/"
HEADERS = {"Accept": "application/json", "Origin": ORIGIN, "Referer": ORIGIN + "/"}
SQFT_PER_M2 = 10.7639
# addressType: ours, filters.json's objectType tag, and the Danish word shown
KINDS = {
    "villa": ("house", "house", "Villa"),
    "terraced house": ("townhouse", "house", "Rækkehus"),
    "condo": ("flat", "apartment", "Ejerlejlighed"),
    "cooperative": ("flat", "apartment", "Andelsbolig"),
    "villa apartment": ("flat", "apartment", "Villalejlighed"),
    "holiday house": ("house", "house", "Fritidshus"),
    "farm": ("house", "house", "Landejendom"),
    "hobby farm": ("house", "house", "Fritidslandbrug"),
    "houseboat": ("other", None, "Husbåd"),
}
# what a lookup asks for: homes, not plots
HOME_TYPES = ("villa", "condo", "terraced house", "cooperative", "villa apartment", "holiday house", "farm", "hobby farm", "houseboat")
ASKED = {"flats": ("condo", "cooperative", "villa apartment"), "houses": ("villa", "terraced house", "holiday house", "farm", "hobby farm")}
_SLUG = re.compile(r"^[a-z0-9\-]+$")
_PHOTO = re.compile(r"^[\w\-./=?&%]+$")


def polygon(ring: Ring) -> str:
    """The ring as the API takes it: lon,lat pairs joined with "|", closed."""
    points = list(ring)
    if points and points[0] != points[-1]:
        points.append(points[0])
    return "|".join(f"{lon:.6f},{lat:.6f}" for lon, lat in points)


# One answer


def results(data: Any) -> tuple[list[dict[str, Any]], int]:
    if not isinstance(data, dict) or not isinstance(data.get("cases"), list):
        raise SourceError("Boligsiden answer has no cases")
    found = [c for c in data["cases"] if isinstance(c, dict)]
    total = data.get("totalHits")
    return found, total if isinstance(total, int) and not isinstance(total, bool) and total >= 0 else len(found)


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


def address(a: dict[str, Any]) -> str | None:
    """Street, number, floor and door, then postcode and town: "Åboulevard 35, 2. th., 1960 Frederiksberg C"."""
    road, number = _text(a.get("roadName")), _text(a.get("houseNumber"))
    floor, door = _text(a.get("floor")), _text(a.get("door"))
    zip_, town = a.get("zipCode"), _text(a.get("cityName"))
    first = " ".join(p for p in (road, number) if p) if road else None
    flat = " ".join(p for p in ((floor + ".") if floor and floor.isdigit() else floor, (door + ".") if door else None) if p) or None
    place = " ".join(p for p in (str(zip_) if isinstance(zip_, int) else None, town) if p) or None
    return ", ".join(p for p in (first, flat, place) if p) or None


def _photo(case: dict[str, Any]) -> str | None:
    image = case.get("defaultImage") if isinstance(case.get("defaultImage"), dict) else {}
    sources = [s for s in image.get("imageSources") or [] if isinstance(s, dict) and isinstance(s.get("url"), str)]
    if not sources:
        return None

    def width(s: dict[str, Any]) -> int:
        size = s.get("size") if isinstance(s.get("size"), dict) else {}
        w = size.get("width")
        return w if isinstance(w, int) and not isinstance(w, bool) else 0

    # the smallest at least 300 wide, else the largest
    wide = sorted((s for s in sources if width(s) >= 300), key=width) or sorted(sources, key=width, reverse=True)
    url = wide[0]["url"]
    return url if url.startswith(PHOTOS) and _PHOTO.match(url[len(PHOTOS):]) else None


def to_listing(case: dict[str, Any], region: RegionConfig) -> Listing | None:
    """One case as a home, or None when it has no point or page, or isn't on the market."""
    point = case.get("coordinates") if isinstance(case.get("coordinates"), dict) else {}
    lat, lon = point.get("lat"), point.get("lon")
    if not (_number(lat) and _number(lon)):
        return None
    a = case.get("address") if isinstance(case.get("address"), dict) else {}
    slug = case.get("slugAddress") or a.get("slugAddress")
    cid = case.get("caseID")
    if not isinstance(slug, str) or not _SLUG.match(slug) or not isinstance(cid, str) or not cid:
        return None
    if case.get("status") not in (None, "open"):
        return None
    ours, tag, word = KINDS.get(case.get("addressType") or "", ("other", None, None))
    amount = _positive(case.get("priceCash"))
    rooms = case.get("numberOfRooms")
    rooms = rooms if isinstance(rooms, int) and not isinstance(rooms, bool) and rooms > 0 else None
    m2 = _positive(case.get("housingArea"))
    lot = _positive(case.get("lotArea"))
    year = case.get("yearBuilt")
    days = case.get("daysOnMarket")
    baths = case.get("numberOfBathrooms")
    return Listing(
        id=f"boligsiden:{cid}",
        lat=lat,
        lon=lon,
        url=PAGE.format(slug=slug),
        source="boligsiden",
        price=amount,
        currency=region.currency if amount is not None else None,
        beds=rooms - 1 if rooms else None,
        baths=float(baths) if isinstance(baths, int) and not isinstance(baths, bool) and baths > 0 else None,
        type=ours,
        address=address({**a, **{k: case.get(k) for k in ("roadName", "houseNumber", "zipCode", "cityName") if case.get(k) is not None}}),
        sqft=round(m2 * SQFT_PER_M2) if m2 else None,
        m2=m2,
        lotSqft=round(lot * SQFT_PER_M2) if lot and ours in ("house", "townhouse") else None,
        yearBuilt=year if isinstance(year, int) and not isinstance(year, bool) and 1000 < year < 2100 else None,
        daysOnMarket=days if isinstance(days, int) and not isinstance(days, bool) and days >= 0 else None,
        status="Price on request" if amount is None else None,
        photo=_photo(case),
        tags=[tag] if tag else None,
        extra=_compact(
            {
                "kind": word,  # Ejerlejlighed, Andelsbolig (a share in a co-operative), Villa…
                "rooms": rooms,  # værelser, the living room among them
                "energyLabel": _text(case.get("energyLabel")).upper() if _text(case.get("energyLabel")) else None,
                "monthlyExpense": _positive(case.get("monthlyExpense")),  # the owner's monthly costs (ejerudgift), kroner
                "landM2": lot,
            }
        ),
    )


# The adapter


def _num(v: float) -> str:
    return str(int(v)) if float(v) == int(v) else str(v)


class BoligsidenAdapter(Chained):
    name = "boligsiden"
    label = "Boligsiden"
    country = "dk"
    impersonate = "chrome"
    headers = HEADERS
    attribution = {"text": "Listings via Boligsiden.dk", "url": ORIGIN}

    def build_url(self, channel: str, ring: Ring, filters: Filters, page: int = 1) -> str:
        """The search's address: the ring, the page, the kinds of home, and the price, bedroom and size filters."""
        params = [
            ("polygon", polygon(ring)),
            ("addressTypes", ",".join(ASKED.get(filters.type or "", HOME_TYPES))),
            ("per_page", str(max(1, self.s.boligsiden_page_size))),
            ("page", str(page)),
        ]
        if filters.minPrice is not None:
            params.append(("priceMin", _num(filters.minPrice)))
        if filters.maxPrice is not None:
            params.append(("priceMax", _num(filters.maxPrice)))
        if filters.minBeds is not None:
            params.append(("numberOfRoomsMin", str(filters.minBeds + 1)))
        if filters.maxBeds is not None:
            params.append(("numberOfRoomsMax", str(filters.maxBeds + 1)))
        params += upstream(self.name, channel, filters.more)[0]  # floor area (filters.json's `up`)
        return SEARCH + "?" + "&".join(f"{k}={quote(v, safe=',.-')}" for k, v in params)

    async def raw(self, channel: str, ring: Ring, bbox: BBox, filters: Filters, region: RegionConfig) -> str:
        """One request, the first page: the body as the source sent it (the probe, cli.py)."""
        return await self.fetch(self.build_url(channel, ring, filters))

    def parse(self, channel: str, body: str, region: RegionConfig) -> tuple[list[Listing], bool]:
        if channel != "buy":
            return [], False
        found, total = results(self.json(body))
        return [h for c in found if (h := to_listing(c, region)) is not None], total > len(found)

    async def pages(self, channel: str, ring: Ring, filters: Filters) -> tuple[list[dict[str, Any]], int, int]:
        """The search's results, page after page: (cases, how many the search found, pages fetched)."""
        found: dict[Any, dict[str, Any]] = {}
        total, page = 0, 0
        cap = max(1, self.s.boligsiden_max_pages)
        while page < cap:
            if page:
                await self.pause()
            page += 1
            items, total = results(self.json(await self.fetch(self.build_url(channel, ring, filters, page))))
            before = len(found)
            for item in items:
                found.setdefault(item.get("caseID"), item)
            if len(found) >= total or len(found) == before or len(items) < max(1, self.s.boligsiden_page_size):
                break
        return list(found.values()), total, page

    async def search(self, channel: str, ring: Ring, bbox: BBox, filters: Filters, region: RegionConfig) -> tuple[list[Listing], bool]:
        if channel != "buy":  # the region asks BoligPortal for rentals (config.py, `channels`)
            return [], False
        found, total, _ = await self.pages(channel, ring, filters)
        inside = prep(Polygon(ring))
        homes = [h for c in found if (h := to_listing(c, region)) is not None and inside.covers(Point(h.lon, h.lat))]
        return homes, total > len(found)


def create(client: httpx.AsyncClient, s: Settings) -> BoligsidenAdapter:
    return BoligsidenAdapter(client, s)
