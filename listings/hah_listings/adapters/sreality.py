"""Sreality (sreality.cz, Seznam), Czechia: flats and houses to rent and for sale, by its website's own JSON search.

`GET https://www.sreality.cz/api/v1/estates/search?category_main_cb=1,2&category_type_cb=2&limit=300
&offset=0&lat_min=&lat_max=&lon_min=&lon_max=` answers `{"pagination": {"limit", "offset", "total"},
"results": [...]}`, each home with its own `locality {gps_lat, gps_lon}`. `category_main_cb` is 1
flats, 2 houses (both, with a comma); `category_type_cb` 1 sale, 2 rent; `limit` the page size (300
took) and `offset` the next page; `price_from`, `price_to` and `category_sub_cb` (the flat's layout:
4,5 is "2+kk, 2+1") narrow it. See listings/README.md, "Sreality", for what was probed (2026-12-08).

A box, not a polygon: the ring's box is asked for and homes outside the ring are dropped here.

Czech flats are named by their rooms: "2+kk" is two rooms, one with a kitchenette; "2+1" two rooms
and a kitchen. A flat's `beds` is its rooms less one (1+kk and 1+1 are studios), and the bedroom
filters go upstream as layouts. Houses say no rooms. Prices are in koruna; rents per month.

`locality.inaccuracy_type` says how the point was made: `address` and `gps` are the home's own,
`street` a point on its street (kept, and said in `extra.placedBy`); `quarter`, `ward` and anything
wider are only the middle of a district, and those homes are left out (about 1 in 70).

No key, no cookie. Getting round a refusal is not approved for this source: HTTP 403 or 429, or
an answer that isn't JSON, is `Blocked` and the service's breaker pauses the source.
"""

from __future__ import annotations

import asyncio
import json
import math
import random
import re
import unicodedata
from typing import Any, Awaitable, Callable

import httpx
from shapely.geometry import Point, Polygon
from shapely.prepared import prep

from ..config import RegionConfig, Settings
from ..models import Filters, Listing
from .base import BBox, Blocked, Ring, SourceError

ORIGIN = "https://www.sreality.cz"
SEARCH = ORIGIN + "/api/v1/estates/search"
# a home's page, as the site's own search pages link it: /detail/pronajem/byt/2+kk/brno-zabrdovice-prikop/<hash_id>
PAGE = ORIGIN + "/detail/{deal}/{kind}/{layout}/{place}/{id}"
# the only photo host the app's Content-Security-Policy allows for this source (app/public/_headers)
PHOTOS = "https://d18-a.sdn.cz/"
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json",
}
# category_type_cb, by channel, and its word in a home's address on the site
DEALS = {"buy": (1, "prodej"), "rent": (2, "pronajem")}
# category_main_cb: ours, the site's word, and filters.json's (objectType)
KINDS = {1: ("flat", "byt", "apartment"), 2: ("house", "dum", "house")}
# Filters.type, as category_main_cb
ASKED = {"flats": "1", "houses": "2"}
# a flat's category_sub_cb, as its rooms: 1+kk, 1+1, 2+kk, 2+1 … 5+1, 6 and more
ROOMS = {2: 1, 3: 1, 4: 2, 5: 2, 6: 3, 7: 3, 8: 4, 9: 4, 10: 5, 11: 5, 12: 6}
MOST_ROOMS = 6  # "6 a více": six rooms or more
ATYPICAL, ROOM = 16, 47  # a flat of no usual layout (its rooms unknown); one room of a shared flat
# how a point was made, where it stands for the home (anything else is the middle of a district)
PLACED = ("address", "gps", "street")
PER_MONTH, WHOLE = 2, 1  # price_unit_cb: "za měsíc", "za nemovitost"
SQFT_PER_M2 = 10.7639
# "112 m²", "1 200 m²" (the spaces are no-break spaces); never the "1" of the "2+1" before it
_AREA = re.compile(r"(?<![+\d])(\d{1,3}(?:[ \xa0]\d{3})+|\d+)[ \xa0]?m²")
_PHOTO = re.compile(r"^[\w\-./]+$")
_SEO = re.compile(r"^[a-z0-9\-]*$")


def box(ring: Ring) -> BBox:
    """The ring's box: west, south, east, north."""
    lons, lats = [p[0] for p in ring], [p[1] for p in ring]
    return min(lons), min(lats), max(lons), max(lats)


def slug(words: str) -> str:
    """A layout or house kind as the site writes it in an address: "2+kk", "6-a-vice", "vicegeneracni-dum"."""
    plain = "".join(c for c in unicodedata.normalize("NFKD", words.lower()) if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9+]+", "-", plain).strip("-")


def layouts(min_beds: int | None, max_beds: int | None) -> str | None:
    """The bedroom filters as `category_sub_cb`: the layouts with that many rooms, one more than the bedrooms.

    A flat of no usual layout always comes too (its rooms are unknown, and unknown is never hidden);
    a room in a shared flat only when studios are wanted.
    """
    if min_beds is None and max_beds is None:
        return None
    low = (min_beds or 0) + 1
    high = MOST_ROOMS if max_beds is None else max_beds + 1
    # "6 and more" has no upper end: it comes whenever six rooms or more are allowed
    codes = [c for c, rooms in ROOMS.items() if low <= rooms <= high or (rooms == MOST_ROOMS and high >= MOST_ROOMS)]
    return ",".join(str(c) for c in sorted([*codes, ATYPICAL, *([ROOM] if low <= 1 else [])]))


# One answer


def results(body: str) -> tuple[list[dict[str, Any]], int]:
    """The homes in one answer, and how many the search found in all.

    `Blocked` for an answer that isn't JSON (a challenge page); `SourceError` for JSON of a shape
    we don't know.
    """
    try:
        data = json.loads(body)
    except ValueError as exc:
        raise Blocked("Sreality answered with something that is not JSON") from exc
    if not isinstance(data, dict) or not isinstance(data.get("results"), list):
        raise SourceError("Sreality answer has no results list")
    found = [r for r in data["results"] if isinstance(r, dict)]
    pagination = data.get("pagination") if isinstance(data.get("pagination"), dict) else {}
    total = pagination.get("total")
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


def _code(v: Any) -> tuple[int | None, str | None]:
    """A `…_cb` field's value and name: {"name": "2+kk", "value": 4}."""
    if not isinstance(v, dict):
        return None, None
    value = v.get("value")
    return (value if isinstance(value, int) and not isinstance(value, bool) else None), _text(v.get("name"))


def areas(name: Any) -> tuple[float | None, float | None]:
    """Floor and land area from the advert's name: "Prodej rodinného domu 197 m², pozemek 329 m²"."""
    found = [float(re.sub(r"[ \xa0]", "", m)) for m in _AREA.findall(name)] if isinstance(name, str) else []
    return (found[0] if found else None), (found[1] if len(found) > 1 and "pozemek" in name else None)


def address(place: dict[str, Any]) -> str | None:
    """Street and number, quarter and town: "Gorkého 53/3, Veveří, Brno"."""
    street, town, part = _text(place.get("street")), _text(place.get("city")), _text(place.get("citypart"))
    number = "/".join(n for n in (_text(place.get("housenumber")), _text(place.get("streetnumber"))) if n)
    first = " ".join(p for p in (street, number) if p) if street else None
    return ", ".join(p for p in (first, part if part != town else None, town) if p) or None


def _photo(item: dict[str, Any]) -> str | None:
    images = item.get("advert_images") if isinstance(item.get("advert_images"), list) else []
    url = "https:" + images[0] if images and isinstance(images[0], str) and images[0].startswith("//") else None
    return url if url and url.startswith(PHOTOS) and _PHOTO.match(url[len(PHOTOS):]) else None


def page(item: dict[str, Any], channel: str, main: int, layout: str, place: dict[str, Any]) -> str | None:
    """The home's page on the site, or None when a part of its address isn't what the site writes."""
    hid = item.get("hash_id")
    parts = [place.get(k) or "" for k in ("city_seo_name", "citypart_seo_name", "street_seo_name")]
    if not isinstance(hid, int) or isinstance(hid, bool) or hid <= 0 or not slug(layout):
        return None
    if not all(isinstance(p, str) and _SEO.match(p) for p in parts) or not parts[0]:
        return None
    return PAGE.format(deal=DEALS[channel][1], kind=KINDS[main][1], layout=slug(layout), place="-".join(parts), id=hid)


def to_listing(item: dict[str, Any], channel: str, region: RegionConfig) -> Listing | None:
    """One result as a home, or None for one of the other channel, of another kind, or with no usable point or page."""
    deal, _ = _code(item.get("category_type_cb"))
    main, _ = _code(item.get("category_main_cb"))
    sub, layout = _code(item.get("category_sub_cb"))
    if deal != DEALS[channel][0] or main not in KINDS:
        return None
    place = item.get("locality") if isinstance(item.get("locality"), dict) else {}
    lat, lon, how = place.get("gps_lat"), place.get("gps_lon"), place.get("inaccuracy_type")
    if not (_number(lat) and _number(lon)) or how not in PLACED:
        return None
    url = page(item, channel, main, layout or "", place)
    if url is None:
        return None
    rent = channel == "rent"
    kind, _, tag = KINDS[main]
    unit, _ = _code(item.get("price_unit_cb"))
    # koruna a month for a rent, for the whole home for a sale: a price by the night or the square metre is not that
    amount = _positive(item.get("price_czk")) if unit == (PER_MONTH if rent else WHOLE) else None
    rooms = ROOMS.get(sub or 0) if main == 1 else None
    shared = main == 1 and sub == ROOM
    m2, land = areas(item.get("advert_name"))
    return Listing(
        id=f"sreality:{item['hash_id']}",
        lat=lat,
        lon=lon,
        url=url,
        source="sreality",
        price=amount,
        currency=region.currency if amount is not None else None,
        pricePeriod="month" if rent and amount is not None else None,
        beds=rooms - 1 if rooms else None,
        type=kind,
        address=address(place),
        sqft=round(m2 * SQFT_PER_M2) if m2 else None,
        m2=m2,
        lotSqft=round(land * SQFT_PER_M2) if land else None,
        status="Room in a shared flat" if shared else "Price on request" if amount is None else None,
        photo=_photo(item),
        tags=sorted([tag, *(["roomShare"] if shared and rent else [])]),
        extra=_compact(
            {
                "layout": layout,  # "2+kk": two rooms, one with a kitchenette; "Rodinný": a family house
                "rooms": rooms,
                "landM2": land,
                "placedBy": "street" if how == "street" else None,  # the pin is on the home's street, not at its door
                "quarter": _text(place.get("citypart")),
                "city": _text(place.get("city")),
                "district": _text(place.get("district")),
            }
        ),
    )


# The adapter


def _num(v: float) -> str:
    return str(int(v)) if float(v) == int(v) else str(v)


class SrealityAdapter:
    name = "sreality"
    attribution = {"text": "Listings via Sreality.cz", "url": ORIGIN}

    def __init__(
        self,
        client: httpx.AsyncClient,
        s: Settings,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
        rng: Callable[[float, float], float] = random.uniform,
    ):
        self.client, self.s = client, s
        self.sleep, self.rng = sleep, rng

    def build_url(self, channel: str, ring: Ring, filters: Filters, page: int = 1) -> str:
        """The search's address: the ring's box, one channel, the page, and the price and bedroom filters in its names.

        Written out by hand: the commas in `category_main_cb=1,2` go as commas, as they were probed.
        """
        west, south, east, north = box(ring)
        size = max(1, self.s.sreality_page_size)
        params = [
            ("category_main_cb", ASKED.get(filters.type or "", "1,2")),
            ("category_type_cb", str(DEALS[channel][0])),
            ("limit", str(size)),
            ("offset", str((page - 1) * size)),
            ("lat_min", f"{south:.6f}"),
            ("lat_max", f"{north:.6f}"),
            ("lon_min", f"{west:.6f}"),
            ("lon_max", f"{east:.6f}"),
        ]
        if filters.minPrice is not None:
            params.append(("price_from", _num(filters.minPrice)))
        if filters.maxPrice is not None:
            params.append(("price_to", _num(filters.maxPrice)))
        wanted = layouts(filters.minBeds, filters.maxBeds)
        if wanted:
            params.append(("category_sub_cb", wanted))
        return SEARCH + "?" + "&".join(f"{k}={v}" for k, v in params)

    async def fetch(self, url: str) -> str:
        """The answer's text. Raises Blocked on 403 or 429, SourceError on other failures."""
        try:
            response = await self.client.get(url, headers=HEADERS, timeout=self.s.upstream_timeout_s)
        except httpx.HTTPError as exc:
            raise SourceError(f"Sreality request failed: {type(exc).__name__}") from exc
        if response.status_code in (403, 429):
            raise Blocked(f"Sreality answered HTTP {response.status_code}")
        if response.status_code != 200:
            raise SourceError(f"Sreality answered HTTP {response.status_code}")
        return response.text

    async def raw(self, channel: str, ring: Ring, bbox: BBox, filters: Filters, region: RegionConfig) -> str:
        """One request, the first page: the body as the source sent it (the probe, cli.py)."""
        return await self.fetch(self.build_url(channel, ring, filters))

    def parse(self, channel: str, body: str, region: RegionConfig) -> tuple[list[Listing], bool]:
        """One answer's homes (not trimmed to any area), and whether the search found more than it holds."""
        found, total = results(body)
        homes = [h for r in found if (h := to_listing(r, channel, region)) is not None]
        return homes, total > len(found)

    async def pages(self, channel: str, ring: Ring, filters: Filters) -> tuple[list[dict[str, Any]], int, int]:
        """The search's results, page after page: (results, how many the search found, pages fetched)."""
        found: dict[Any, dict[str, Any]] = {}
        total, page = 0, 0
        while page < max(1, self.s.sreality_max_pages):
            if page:
                await self.sleep(max(0.0, self.s.pace_s + self.rng(-self.s.pace_jitter_s, self.s.pace_jitter_s)))
            page += 1
            items, total = results(await self.fetch(self.build_url(channel, ring, filters, page)))
            before = len(found)
            for item in items:
                found.setdefault(item.get("hash_id"), item)
            if len(found) >= total or len(found) == before:
                break
        return list(found.values()), total, page

    async def search(self, channel: str, ring: Ring, bbox: BBox, filters: Filters, region: RegionConfig) -> tuple[list[Listing], bool]:
        found, total, _ = await self.pages(channel, ring, filters)
        inside = prep(Polygon(ring))
        homes = [h for r in found if (h := to_listing(r, channel, region)) is not None and inside.covers(Point(h.lon, h.lat))]
        return homes, total > len(found)


def create(client: httpx.AsyncClient, s: Settings) -> SrealityAdapter:
    return SrealityAdapter(client, s)
