"""Centaline Property (hk.centanet.com), Hong Kong: homes to rent and for sale, by its map's own search.

`POST https://hk.centanet.com/mapproject/api/Post/Search` with the JSON body
`{"postType": "Rent"|"Sale", "size": 100, "offset": 0, "pageSource": "search",
"geoFilter": {"points": ["lat, lng", ...], "zoom": 15}}` answers `{"count", "data": [...], "geoJson"}`.
No key and no cookie (found in the map's script and called, 2026-12-08 and 2026-12-09). The
points are the corners of the map's view; **the search keeps to their bounding box, not the
polygon** (three points, a triangle, gave 60 of 100 homes outside it, 2026-12-08), so the cell's
box is sent and the homes are clipped to the ring here. `size` 100 is honoured; `offset` pages on.
The header `lang: en` turns the answer's names and texts into English ("TAIKOO SHING", "2 Tai Wing
Avenue", detail pages under `/findproperty/en/`); without it they are in Chinese.

Each home has `gMap {lat, lng}` (its building), `priceInfo.rent` or `.price` (HK$, a month for a
rent), `areaInfo.size` and `.nSize` (gross and saleable area, square feet: the saleable area is the
one Hong Kong's law has listings give since 2013, and the one shown), `bedroomCount` (0 a studio),
`isHouse`, `displayText.addr.line1` (estate, phase and building), `address` (number and street),
`buildingAge`, `publishDate`, `refNo`, `detailUrl` and `picture.thumbnailPath` (on hkvrdata or
hkcdn.centanet.com). A home both to let and for sale carries both prices: the channel's is used.

One agency's own stock: Centaline is one of Hong Kong's two largest agents, not the whole market.

Terms: hk.centanet.com's robots.txt disallows `/centanetapi/api/` (not this path) and asks a
`crawl-delay` of 1. Its terms of use were not found. Andrew's rule (2026-12-08): getting round a
block is a yes if it can't harm the service and our limits stay strict and low (`budget_centaline`,
`pace_centaline_s`). Transports: `transports_centaline` (direct, then a Hong Kong residential IP).
"""

from __future__ import annotations

import math
import re
from typing import Any
from urllib.parse import urlsplit

import httpx
from shapely.geometry import Point, Polygon
from shapely.prepared import prep

from ..config import RegionConfig, Settings
from ..models import Filters, Listing
from .base import BBox, Ring, SourceError
from .chained import Chained

ORIGIN = "https://hk.centanet.com"
SEARCH = ORIGIN + "/mapproject/api/Post/Search"
HEADERS = {
    "Accept": "application/json",
    "Accept-Language": "en-US,en;q=0.9",
    "lang": "en",
    "Origin": ORIGIN,
    "Referer": ORIGIN + "/mapproject/en/list/rent",
}
CHANNEL = {"rent": "Rent", "buy": "Sale"}
PRICE = {"rent": "rent", "buy": "price"}
PHOTO_HOSTS = ("hkvrdata.centanet.com", "hkcdn.centanet.com")
_REF = re.compile(r"^[A-Z0-9]{3,12}$")
_DOT = re.compile(r"\s*・\s*")


def body(channel: str, bbox: BBox, size: int, offset: int = 0) -> dict[str, Any]:
    """The search for a box: its four corners, "lat, lng", as the map sends its view."""
    w, s, e, n = bbox
    corners = [(n, e), (s, w), (n, w), (s, e)]
    return {"postType": CHANNEL[channel], "size": size, "offset": offset, "pageSource": "search",
            "geoFilter": {"points": [f"{lat:.6f}, {lon:.6f}" for lat, lon in corners], "zoom": 15}}


def results(data: Any) -> tuple[list[dict[str, Any]], int]:
    """(the page's homes, how many the search found)."""
    if not isinstance(data, dict) or not isinstance(data.get("data"), list):
        raise SourceError("Centaline answer has no data")
    homes = [h for h in data["data"] if isinstance(h, dict)]
    total = data.get("count")
    return homes, total if isinstance(total, int) and not isinstance(total, bool) and total >= 0 else len(homes)


def _number(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _text(v: Any) -> str | None:
    return " ".join(v.split()) if isinstance(v, str) and v.strip() else None


def _url(v: Any, hosts: tuple[str, ...]) -> str | None:
    if not isinstance(v, str):
        return None
    parts = urlsplit(v)
    return v if parts.scheme == "https" and parts.hostname in hosts else None


def address(home: dict[str, Any]) -> str | None:
    """"Nam Hoi Mansion, Kwun Hoi Terrace, Taikoo Shing, 2 Tai Wing Avenue": the building, its
    estate, the street. (Centaline writes some estates in capitals and splits the parts with "・".)"""
    text = home.get("displayText") if isinstance(home.get("displayText"), dict) else {}
    addr = text.get("addr") if isinstance(text.get("addr"), dict) else {}
    parts = [p for p in _DOT.split(_text(addr.get("line1")) or "") if p]
    parts = [re.sub(r"^\(T-\d+\)\s*", "", p).strip() for p in parts]
    parts = [p.title() if p.isupper() else p for p in parts if p]
    street = _text(home.get("address"))
    out = list(reversed(parts)) + ([street] if street else [])
    return ", ".join(dict.fromkeys(out)) or None


def to_listing(home: dict[str, Any], channel: str, region: RegionConfig) -> Listing | None:
    """One home, or None when it has no point or no page of its own."""
    g = home.get("gMap") if isinstance(home.get("gMap"), dict) else {}
    lat, lon = g.get("lat"), g.get("lng")
    if not (_number(lat) and _number(lon)):
        return None
    ref = home.get("refNo")
    url = _url(home.get("detailUrl"), ("hk.centanet.com",))
    if not isinstance(ref, str) or not _REF.match(ref) or not url:
        return None
    prices = home.get("priceInfo") if isinstance(home.get("priceInfo"), dict) else {}
    price = prices.get(PRICE[channel])
    price = float(price) if _number(price) and price > 0 else None
    area = home.get("areaInfo") if isinstance(home.get("areaInfo"), dict) else {}
    saleable, gross = area.get("nSize"), area.get("size")
    sqft = float(saleable) if _number(saleable) and saleable > 0 else None
    beds = home.get("bedroomCount")
    age = home.get("buildingAge")
    photo = home.get("picture") if isinstance(home.get("picture"), dict) else {}
    house = home.get("isHouse") is True
    return Listing(
        id=f"centaline:{CHANNEL[channel][0]}{ref}",
        lat=round(lat, 6),
        lon=round(lon, 6),
        url=url,
        source="centaline",
        price=price,
        currency=region.currency if price is not None else None,
        pricePeriod="month" if channel == "rent" and price is not None else None,
        beds=float(beds) if _number(beds) and 0 <= beds <= 20 else None,
        type="house" if house else "flat",
        address=address(home),
        # square feet, as every Hong Kong listing gives it (no m2: the card would show metres first)
        sqft=sqft,
        status="Price on request" if price is None else None,
        photo=_url(photo.get("thumbnailPath"), PHOTO_HOSTS),
        tags=["house" if house else "apartment"],
        extra={
            k: v
            for k, v in {
                "area": "saleable" if sqft else None,  # the saleable area, not the gross ("size")
                "grossSqft": float(gross) if _number(gross) and gross > 0 else None,
                "buildingAge": int(age) if _number(age) and 0 <= age < 200 else None,
                "listed": _text(home.get("publishDate")),
            }.items()
            if v is not None
        }
        or None,
    )


class CentalineAdapter(Chained):
    name = "centaline"
    label = "Centaline"
    country = "hk"
    impersonate = "chrome"
    headers = HEADERS
    attribution = {"text": "Listings via Centaline Property", "url": ORIGIN}

    def size(self) -> int:
        return max(1, min(100, self.s.centaline_page_size))

    async def raw(self, channel: str, ring: Ring, bbox: BBox, filters: Filters, region: RegionConfig) -> str:
        """One request, the first page: the body as the source sent it (the probe, cli.py)."""
        return await self.fetch(SEARCH, body(channel, bbox, self.size()))

    def parse(self, channel: str, text: str, region: RegionConfig) -> tuple[list[Listing], bool]:
        found, total = results(self.json(text))
        return [h for item in found if (h := to_listing(item, channel, region)) is not None], total > len(found)

    async def pages(self, channel: str, bbox: BBox) -> tuple[list[dict[str, Any]], int]:
        """The box's homes, page after page: (homes, how many the search found)."""
        found: dict[Any, dict[str, Any]] = {}
        total, page = 0, 0
        size = self.size()
        while page < max(1, self.s.centaline_max_pages):
            if page:
                await self.pause()
            items, total = results(self.json(await self.fetch(SEARCH, body(channel, bbox, size, page * size))))
            page += 1
            before = len(found)
            for item in items:
                found.setdefault(item.get("id") or item.get("refNo"), item)
            if len(found) >= total or len(found) == before or len(items) < size:
                break
        return list(found.values()), total

    async def search(self, channel: str, ring: Ring, bbox: BBox, filters: Filters, region: RegionConfig) -> tuple[list[Listing], bool]:
        if channel not in CHANNEL:
            return [], False
        found, total = await self.pages(channel, bbox)
        inside = prep(Polygon(ring))
        homes = [h for item in found if (h := to_listing(item, channel, region)) is not None and inside.covers(Point(h.lon, h.lat))]
        if filters.type == "houses":
            homes = [h for h in homes if h.type == "house"]
        elif filters.type == "flats":
            homes = [h for h in homes if h.type == "flat"]
        return homes, total > len(found)


def create(client: httpx.AsyncClient, s: Settings) -> CentalineAdapter:
    return CentalineAdapter(client, s)
