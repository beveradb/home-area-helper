"""99.co, Singapore: homes to rent and for sale, by the search API its own website calls.

`GET https://www.99.co/api/v11/web/search/listings?listing_type=rent|sale&main_category=all&
property_segments=residential&query_type=user_location&query_limit=radius&query_coords=<lat>,<lng>&
radius_max=<metres>&sort_field=distance&sort_order=asc&page_num=1&page_size=<n>` answers the homes
within the radius of the point, nearest first (``data.main_results``: a headline with the count,
and ``listing_cards``). Found in the website's scripts on 2026-12-10: a search "near my location"
(``query_type`` ``user_location``) is the one the radius applies to; a ``map_bounds`` box alone,
or a point with another type, is ignored (all of Singapore comes back). It has no box or polygon
search, so the cell's middle and the radius to its farthest corner are sent (at most
``ninetynine_max_radius_m``) and the homes are cut to the ring here.

Each card has ``attributes``: ``lat``/``lng`` (the building), ``price.value`` (S$, a month for a
rent), ``beds.value`` ("-1" a room in a shared flat, "0" a studio), ``bathrooms.value``,
``floorarea_sqft``/``landarea_sqft``, ``main_category`` (``hdb``, ``condo``, ``landed``),
``formatted_sub_category`` ("HDB 4 Rooms", "Condo", "Terraced House"), ``top`` ("Built: 1999"),
``posted_at`` (microseconds), ``formatted_address`` ("596C Ang Mo Kio Street 52 563596");
``listing_title_formatted`` (the project's name, then the address), ``listing_url`` and
``photo_urls`` (on pic2.99.co). Rooms to rent in a shared flat come back with whole flats (their
pages are under ``/rooms/``): tagged ``roomShare``.

**Its pages sit behind Cloudflare's challenge, its API does not** (2026-12-10: a plain request
with a browser's fingerprint, from the US and through a Singapore residential IP, got the JSON;
the search page got "Just a moment"). 99.co's terms were not read (the site's pages refuse a
plain fetch). Andrew's standing yes on blocks (2026-12-08), with strict limits
(``budget_ninetynine``, ``pace_ninetynine_s``). Transports: direct, then a Singapore IP, then Firecrawl.
"""

from __future__ import annotations

import math
import re
import time
from typing import Any, Callable
from urllib.parse import urlencode, urlsplit

import httpx
from shapely.geometry import Point, Polygon
from shapely.prepared import prep

from ..config import RegionConfig, Settings
from ..models import Filters, Listing
from .base import BBox, Ring, SourceError
from .chained import Chained, Fetch

SITE = "https://www.99.co"
API = SITE + "/api/v11/web/search/listings"
HEADERS = {"Accept": "application/json", "Referer": SITE + "/singapore/rent"}
CHANNELS = {"rent": "rent", "buy": "sale"}
PHOTO_HOSTS = ("pic2.99.co",)
SQFT_PER_M2 = 10.7639
_ID = re.compile(r"^[A-Za-z0-9]{8,32}$")
_PATH = re.compile(r"^/singapore/(?:rent|sale|rooms)/property/[\w-]+$")
_BUILT = re.compile(r"(\d{4})")


def middle_and_radius(ring: Ring, cap: int) -> tuple[float, float, int]:
    """(lat, lon, metres): the middle of the ring's box and the distance to its farthest vertex,
    rounded up to 100 m, at most ``cap``."""
    lons, lats = [p[0] for p in ring], [p[1] for p in ring]
    lon, lat = (min(lons) + max(lons)) / 2, (min(lats) + max(lats)) / 2
    far = max(math.hypot((x - lon) * 111_320 * math.cos(math.radians(lat)), (y - lat) * 110_540) for x, y in ring)
    return lat, lon, int(min(cap, max(100, math.ceil(far / 100) * 100)))


def url(channel: str, lat: float, lon: float, radius: int, page: int, size: int) -> str:
    q = [("listing_type", CHANNELS[channel]), ("main_category", "all"), ("page_num", page), ("page_size", size),
         ("property_segments", "residential"), ("query_coords", f"{lat:.5f},{lon:.5f}"), ("query_limit", "radius"),
         ("query_type", "user_location"), ("query_name", "Map area"), ("radius_max", radius),
         ("sort_field", "distance"), ("sort_order", "asc")]
    return API + "?" + urlencode(q)


def cards(data: Any) -> tuple[list[dict[str, Any]], int]:
    """(the answer's listing cards, how many the search found)."""
    main = ((data or {}).get("data") or {}).get("main_results") if isinstance(data, dict) else None
    if not isinstance(main, dict) or not isinstance(main.get("listing_cards"), list):
        raise SourceError("99.co answer has no listing cards")
    total = 0
    for h in main.get("headlines") or []:
        n = ((h or {}).get("listing_count") or {}).get("value")
        if isinstance(n, int):
            total = max(total, n)
    found = [c for c in main["listing_cards"] if isinstance(c, dict)]
    return found, max(total, len(found))


def _number(v: Any) -> float | None:
    if isinstance(v, str):
        try:
            v = float(v.replace(",", ""))
        except ValueError:
            return None
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) else None


def _value(v: Any) -> float | None:
    return _number(v.get("value")) if isinstance(v, dict) else None


def _text(v: Any) -> str | None:
    return " ".join(v.split()) if isinstance(v, str) and v.strip() else None


def _photo(card: dict[str, Any]) -> str | None:
    for u in card.get("photo_urls") or []:
        if isinstance(u, str) and u.startswith("https://") and urlsplit(u).hostname in PHOTO_HOSTS:
            return u
    return None


def kind(attrs: dict[str, Any]) -> tuple[str | None, str | None]:
    """(our type, filters.json's objectType tag) from 99.co's category."""
    cat = attrs.get("main_category")
    if cat in ("hdb", "condo"):
        return "flat", "apartment"
    if cat == "landed":
        sub = str(attrs.get("sub_category") or "")
        return ("townhouse", "house") if "terrace" in sub or "semi" in sub or "cluster" in sub else ("house", "house")
    return None, None


def address(card: dict[str, Any], attrs: dict[str, Any]) -> str | None:
    """"Centro Residences, 21 Ang Mo Kio Avenue 3, 569853": the project's name and its address."""
    parts = [_text(p.get("text")) for p in card.get("listing_title_formatted") or [] if isinstance(p, dict)]
    parts = [p for p in parts if p]
    return ", ".join(parts) or _text(attrs.get("formatted_address"))


def to_listing(card: dict[str, Any], channel: str, region: RegionConfig, now: float) -> Listing | None:
    """One card as a home, or None without an id, a page, a point or a kind of home."""
    attrs = card.get("attributes") if isinstance(card.get("attributes"), dict) else {}
    lid, path = str(attrs.get("listing_id") or ""), card.get("listing_url")
    lat, lon = _number(attrs.get("lat")), _number(attrs.get("lng"))
    if not _ID.match(lid) or not isinstance(path, str) or not _PATH.match(path) or lat is None or lon is None:
        return None
    ours, tag = kind(attrs)
    if ours is None:
        return None
    room = path.startswith("/singapore/rooms/")
    price = _value(attrs.get("price"))
    price = price if price and price > 0 else None
    beds = _value(attrs.get("beds"))
    baths = _value(attrs.get("bathrooms"))
    sqft = _value(attrs.get("floorarea_sqft")) or _value(attrs.get("buildup_sqft"))
    lot = _value(attrs.get("landarea_sqft"))
    built = _BUILT.search(str(attrs.get("top") or ""))
    year = int(built.group(1)) if built and 1900 < int(built.group(1)) < 2100 else None
    posted = _number(attrs.get("posted_at"))
    days = int((now - posted / 1e6) // 86400) if posted and posted / 1e6 <= now else None
    tags = [tag] if tag else []
    if room:
        tags.append("roomShare")
    return Listing(
        id=f"ninetynine:{lid}",
        lat=round(lat, 6),
        lon=round(lon, 6),
        url=SITE + path,
        source="ninetynine",
        price=price,
        currency=region.currency if price is not None else None,
        pricePeriod="month" if price is not None and channel == "rent" else None,
        beds=None if room or beds is None or beds < 0 or beds > 20 else beds,
        baths=baths if baths and 0 < baths <= 20 else None,
        type=ours,
        address=address(card, attrs),
        sqft=sqft if sqft and sqft > 0 else None,
        lotSqft=lot if lot and lot > 0 else None,
        yearBuilt=year,
        daysOnMarket=days,
        photo=_photo(card),
        tags=sorted(set(tags)) or None,
        extra={k: v for k, v in {"kind": _text(attrs.get("formatted_sub_category")), "furnishing": _text(attrs.get("furnishing")),
                                 "tenure": _text(attrs.get("lease_type"))}.items() if v} or None,
    )


class NinetyNineAdapter(Chained):
    name = "ninetynine"
    label = "99.co"
    country = "sg"
    impersonate = "chrome"
    headers = HEADERS
    attribution = {"text": "Listings via 99.co", "url": SITE}

    def __init__(self, client: httpx.AsyncClient, s: Settings, fetch: Fetch | None = None, clock: Callable[[], float] = time.time, **kw: Any):
        super().__init__(client, s, fetch, **kw)
        self.clock = clock

    def size(self) -> int:
        return max(1, min(50, self.s.ninetynine_page_size))

    async def search(self, channel: str, ring: Ring, bbox: BBox, filters: Filters, region: RegionConfig) -> tuple[list[Listing], bool]:
        if channel not in CHANNELS:
            return [], False
        lat, lon, radius = middle_and_radius(ring, self.s.ninetynine_max_radius_m)
        found: dict[str, dict[str, Any]] = {}
        total, size = 0, self.size()
        for page in range(1, max(1, self.s.ninetynine_max_pages) + 1):
            if page > 1:
                await self.pause()
            got, total = cards(self.json(await self.fetch(url(channel, lat, lon, radius, page, size))))
            before = len(found)
            for c in got:
                key = str((c.get("attributes") or {}).get("listing_id") or c.get("listing_url"))
                found.setdefault(key, c)
            if len(found) >= total or len(found) == before or len(got) < size:
                break
        inside = prep(Polygon(ring))
        now = self.clock()
        homes = [h for c in found.values() if (h := to_listing(c, channel, region, now)) is not None and inside.covers(Point(h.lon, h.lat))]
        if filters.type == "houses":
            homes = [h for h in homes if h.type in ("house", "townhouse")]
        elif filters.type == "flats":
            homes = [h for h in homes if h.type == "flat"]
        return homes, total > len(found)


def create(client: httpx.AsyncClient, s: Settings) -> NinetyNineAdapter:
    return NinetyNineAdapter(client, s)
