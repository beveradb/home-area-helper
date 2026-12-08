"""HomeQ (homeq.se), Sweden: first-hand rental flats from landlords, by its website's own search. Rentals only.

`POST https://api.homeq.se/api/v3/search` takes JSON `{"sorting": "publish_date.desc",
"geo_bounds": {"min_lat", "min_lng", "max_lat", "max_lng"}, "zoom": 11, "page": 1, "amount": 200}`
and answers `{"results": [...], "total_hits": n, "total_listings": m}`, newest first, each flat
with its own `location {lat, lon}`. `amount` is the page size (200 took) and `page` (from 1) the
next; `min_rent`, `max_rent`, `min_room` and `max_room` narrow it. See listings/README.md,
"HomeQ", for what was probed (2026-12-08).

A box, not a polygon: the ring's box is asked for and homes outside the ring are dropped here.
**There is nothing for sale on HomeQ**: a `buy` lookup asks nothing and finds nothing.

Swedish listings count rooms ("2 rum och kök"), not bedrooms: a flat's `beds` is its whole rooms
less one (one room is a studio), and the bedroom filters are sent as rooms. Rents are per month.
A result of `type` "project" is a new building with flats to come: it is shown, without a rent,
only while it has flats on offer (`active_ads`).

No key, no cookie. Getting round a refusal is not approved for this source: HTTP 403 or 429, or
an answer that isn't JSON, is `Blocked` and the service's breaker pauses the source.
"""

from __future__ import annotations

import asyncio
import json
import math
import random
import re
from typing import Any, Awaitable, Callable
from urllib.parse import quote

import httpx
from shapely.geometry import Point, Polygon
from shapely.prepared import prep

from ..config import RegionConfig, Settings
from ..models import Filters, Listing
from .base import BBox, Blocked, Ring, SourceError

ORIGIN = "https://www.homeq.se"
SEARCH = "https://api.homeq.se/api/v3/search"
AMOUNT = 200  # the largest page asked for and answered
# the only photo host the app's Content-Security-Policy allows for this source (app/public/_headers)
PHOTOS = "https://media.homeq.se/"
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json",
}
# who a flat is let to, in filters.json's words; "youth" (under an age the landlord sets) has no filter and is said in `status`
AUDIENCE_TAGS = {"student": "student", "senior": "senior"}
SQFT_PER_M2 = 10.7639
_PATH = re.compile(r"^/(?:lagenhet|projekt)/[\w\-.]+$")
_PHOTO = re.compile(r"^[\w\-./]+$")
_DAY = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def box(ring: Ring) -> BBox:
    """The ring's box: west, south, east, north."""
    lons, lats = [p[0] for p in ring], [p[1] for p in ring]
    return min(lons), min(lats), max(lons), max(lats)


# One answer


def results(body: str) -> tuple[list[dict[str, Any]], int]:
    """The homes in one answer, and how many the search found in all.

    `Blocked` for an answer that isn't JSON (a challenge page); `SourceError` for JSON of a shape
    we don't know.
    """
    try:
        data = json.loads(body)
    except ValueError as exc:
        raise Blocked("HomeQ answered with something that is not JSON") from exc
    if not isinstance(data, dict) or not isinstance(data.get("results"), list):
        raise SourceError("HomeQ answer has no results list")
    found = [r for r in data["results"] if isinstance(r, dict)]
    hits = data.get("total_hits")
    return found, hits if isinstance(hits, int) and not isinstance(hits, bool) and hits >= 0 else len(found)


# One home


def _positive(v: Any) -> float | None:
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) and v > 0 else None


def _text(v: Any) -> str | None:
    return " ".join(v.split()) if isinstance(v, str) and v.strip() else None


def _compact(d: dict[str, Any]) -> dict[str, Any] | None:
    out = {k: v for k, v in d.items() if v not in (None, "", [], {})}
    return out or None


def _photo(item: dict[str, Any]) -> str | None:
    images = item.get("images") if isinstance(item.get("images"), list) else []
    url = images[0].get("image") if images and isinstance(images[0], dict) else None
    return url if isinstance(url, str) and url.startswith(PHOTOS) and _PHOTO.match(url[len(PHOTOS):]) else None


def _audience(v: Any) -> list[str]:
    """Who the flat is for: "everyone", "student", "senior", "youth" (a project gives a list)."""
    return [a for a in (v if isinstance(v, list) else [v]) if isinstance(a, str) and a]


def to_listing(item: dict[str, Any], region: RegionConfig) -> Listing | None:
    """One result as a home, or None for one with no place or page, or a project with no flats on offer."""
    project = item.get("type") == "project"
    if project and not _positive(item.get("active_ads")):
        return None
    point = item.get("location") if isinstance(item.get("location"), dict) else {}
    lat, lon = point.get("lat"), point.get("lon")
    if not all(isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) for v in (lat, lon)):
        return None
    path, rid = item.get("uri"), item.get("id")
    if not isinstance(path, str) or not _PATH.match(path) or not isinstance(rid, int) or isinstance(rid, bool):
        return None
    rent = _positive(item.get("rent")) if not project else None
    rooms, m2 = _positive(item.get("rooms")), _positive(item.get("area"))
    free = item.get("date_access")
    audience = _audience(item.get("audience"))
    street, town = _text(item.get("title")), _text(item.get("city")) or _text(item.get("municipality"))
    short = item.get("is_short_lease") is True
    return Listing(
        id=f"homeq:{'p' if project else ''}{rid}",
        lat=lat,
        lon=lon,
        url=ORIGIN + quote(path, safe="/-."),
        source="homeq",
        price=rent,
        currency=region.currency if rent is not None else None,
        pricePeriod="month" if rent is not None else None,
        beds=int(rooms) - 1 if rooms and rooms >= 1 else None,
        type="flat",
        address=", ".join(p for p in ((None if project else street), town) if p) or None,
        sqft=round(m2 * SQFT_PER_M2) if m2 else None,
        m2=m2,
        # who may rent it, where that isn't everyone and has no filter of its own; else that the lease is short
        status="Youth housing" if "youth" in audience else "Short lease" if short else None,
        photo=_photo(item),
        availableFrom=free if isinstance(free, str) and _DAY.match(free) else None,
        tags=sorted(AUDIENCE_TAGS[a] for a in audience if a in AUDIENCE_TAGS) or None,
        extra=_compact(
            {
                "rooms": rooms,
                "municipality": _text(item.get("municipality")),
                "county": _text(item.get("county")),
                "audience": [a for a in audience if a != "everyone"],
                "shortLease": short or None,
                "project": street if project else None,
                "homesOnOffer": _positive(item.get("active_ads")) if project else None,
            }
        ),
    )


# The adapter


def _num(v: float) -> int | float:
    return int(v) if float(v) == int(v) else v


class HomeQAdapter:
    name = "homeq"
    attribution = {"text": "Listings via HomeQ", "url": ORIGIN}

    def __init__(
        self,
        client: httpx.AsyncClient,
        s: Settings,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
        rng: Callable[[float, float], float] = random.uniform,
    ):
        self.client, self.s = client, s
        self.sleep, self.rng = sleep, rng

    def build_body(self, ring: Ring, filters: Filters, page: int = 1) -> dict[str, Any]:
        """What the search is sent: the ring's box, the rent and room filters in its names."""
        west, south, east, north = box(ring)
        body: dict[str, Any] = {
            "sorting": "publish_date.desc",
            "geo_bounds": {"min_lat": round(south, 6), "min_lng": round(west, 6), "max_lat": round(north, 6), "max_lng": round(east, 6)},
            "zoom": 11,
            "page": page,
            "amount": AMOUNT,
        }
        if filters.minPrice is not None:
            body["min_rent"] = _num(filters.minPrice)
        if filters.maxPrice is not None:
            body["max_rent"] = _num(filters.maxPrice)
        # a bedroom fewer than its rooms: "2 rum" is a living room and a bedroom
        if filters.minBeds:
            body["min_room"] = filters.minBeds + 1
        if filters.maxBeds is not None:
            body["max_room"] = filters.maxBeds + 1
        return body

    async def fetch(self, body: dict[str, Any]) -> str:
        """The answer's text. Raises Blocked on 403 or 429, SourceError on other failures."""
        try:
            response = await self.client.post(SEARCH, json=body, headers=HEADERS, timeout=self.s.upstream_timeout_s)
        except httpx.HTTPError as exc:
            raise SourceError(f"HomeQ request failed: {type(exc).__name__}") from exc
        if response.status_code in (403, 429):
            raise Blocked(f"HomeQ answered HTTP {response.status_code}")
        if response.status_code != 200:
            raise SourceError(f"HomeQ answered HTTP {response.status_code}")
        return response.text

    async def raw(self, channel: str, ring: Ring, bbox: BBox, filters: Filters, region: RegionConfig) -> str:
        """One request, the first page: the body as the source sent it (the probe, cli.py). Nothing is asked for `buy`."""
        if channel != "rent":
            return json.dumps({"results": [], "total_hits": 0})
        return await self.fetch(self.build_body(ring, filters))

    def parse(self, channel: str, body: str, region: RegionConfig) -> tuple[list[Listing], bool]:
        """One answer's homes (not trimmed to any area), and whether the search found more than it holds."""
        found, hits = results(body)
        homes = [h for r in found if (h := to_listing(r, region)) is not None] if channel == "rent" else []
        return homes, hits > len(found)

    async def pages(self, ring: Ring, filters: Filters) -> tuple[list[dict[str, Any]], int, int]:
        """The search's results, page after page: (results, how many the search found, pages fetched)."""
        found: dict[Any, dict[str, Any]] = {}
        hits, page = 0, 0
        while page < max(1, self.s.homeq_max_pages):
            if page:
                await self.sleep(max(0.0, self.s.pace_s + self.rng(-self.s.pace_jitter_s, self.s.pace_jitter_s)))
            page += 1
            items, hits = results(await self.fetch(self.build_body(ring, filters, page)))
            before = len(found)
            for item in items:
                found.setdefault((item.get("type"), item.get("id")), item)
            if len(found) >= hits or len(found) == before:
                break
        return list(found.values()), hits, page

    async def search(self, channel: str, ring: Ring, bbox: BBox, filters: Filters, region: RegionConfig) -> tuple[list[Listing], bool]:
        if channel != "rent":
            return [], False  # HomeQ has rentals only: nothing found, not an error
        found, hits, _ = await self.pages(ring, filters)
        inside = prep(Polygon(ring))
        homes = [h for r in found if (h := to_listing(r, region)) is not None and inside.covers(Point(h.lon, h.lat))]
        return homes, hits > len(found)


def create(client: httpx.AsyncClient, s: Settings) -> HomeQAdapter:
    return HomeQAdapter(client, s)
