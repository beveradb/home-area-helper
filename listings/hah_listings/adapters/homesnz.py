"""homes.co.nz (New Zealand, owned by Trade Me): its website's own JSON gateway, plain HTTP.

`POST https://gateway.homes.co.nz/map/cards` takes the area as `polylines`, a list of Google
encoded polylines (precision 5) with **latitude first**, and answers `{"cards": [...], "hits": n,
"error": ""}`: every home for sale (`state` 0) or to rent (`state` 3) inside it, newest first, each
with its own coordinates. `limit` is the page size (350 took: 172 came in one answer) and `page`
(from 1) the next. See listings/README.md, "homes.co.nz", for what was probed (2026-12-08).

Prices are words, not numbers (`price` is always null): "$720 per week", "Asking price $590,000",
"Enquiries over $999,000", "Auction on 9 Dec, 12:30 pm", "Price by negotiation". **Rents are per
week**, as New Zealand quotes them, and stay per week here (`pricePeriod: "week"`); the price
filters are sent in the same units. The gateway lets a sale with no stated price through a price
filter, and so do we (an unknown price is never hidden).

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
from ..models import Filters, Listing
from .base import BBox, Blocked, Ring, SourceError
from .funda import encode_polyline

ORIGIN = "https://homes.co.nz"
CARDS = "https://gateway.homes.co.nz/map/cards"
# a home's page is /address + the card's `url` ("/auckland/ponsonby/123-john-street/EyMNK")
PAGE = ORIGIN + "/address{path}"
# the only photo host the app's Content-Security-Policy allows for this source (app/public/_headers)
PHOTOS = "https://s3-ap-southeast-2.amazonaws.com/homes-listing-images/"
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; listings-lookup)", "Accept": "application/json"}
# a card's `state`, by channel: anything else (sold, not listed) isn't shown
STATES = {"buy": 0, "rent": 3}
# the gateway's names for the price and bedroom filters, by channel (read from the site's own script)
PARAMS = {
    "buy": {"minPrice": "sale_min", "maxPrice": "sale_max", "minBeds": "num_bedrooms", "maxBeds": "num_bedrooms_max"},
    "rent": {"minPrice": "rent_min", "maxPrice": "rent_max", "minBeds": "rent_bedrooms", "maxBeds": "rent_bedrooms_max"},
}
SQFT_PER_M2 = 10.7639
_MONEY = re.compile(r"\$\s*(\d[\d,]*(?:\.\d+)?)\s*([kKmM]\b)?")
_WEEKLY = re.compile(r"per\s*week|(?<![a-z])p/?w\b|/\s*w(?:ee)?k|weekly", re.IGNORECASE)
_PATH = re.compile(r"^/[\w\-./]+$")
_PHOTO = re.compile(r"^[\w\-./]+$")
_DAY = re.compile(r"^\d{4}-\d{2}-\d{2}")


def polyline(ring: Ring) -> str:
    """The ring as the gateway reads it: an encoded polyline, latitude first."""
    return encode_polyline([(lat, lon) for lon, lat in ring])


# One answer


def cards(body: str) -> tuple[list[dict[str, Any]], int]:
    """The homes in one answer, and how many the search found in all.

    `Blocked` for an answer that isn't JSON (a challenge page); `SourceError` for JSON of a shape
    we don't know, or the gateway's own error.
    """
    try:
        data = json.loads(body)
    except ValueError as exc:
        raise Blocked("homes.co.nz answered with something that is not JSON") from exc
    if not isinstance(data, dict):
        raise SourceError("homes.co.nz answered with an unexpected shape")
    if data.get("error"):
        raise SourceError(f"homes.co.nz error: {str(data['error'])[:100]}")
    found = data.get("cards")
    if found is None:
        found = []  # no homes: the gateway sends null
    if not isinstance(found, list):
        raise SourceError("homes.co.nz answer has no cards list")
    found = [c for c in found if isinstance(c, dict)]
    hits = data.get("hits")
    return found, hits if isinstance(hits, int) and not isinstance(hits, bool) and hits >= 0 else len(found)


# One home


def _positive(v: Any) -> float | None:
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) and v > 0 else None


def _text(v: Any) -> str | None:
    return " ".join(v.split()) if isinstance(v, str) and v.strip() else None


def _compact(d: dict[str, Any]) -> dict[str, Any] | None:
    out = {k: v for k, v in d.items() if v not in (None, "", [], {})}
    return out or None


def price(words: Any, channel: str) -> float | None:
    """The amount in "$720 per week" or "Asking price $590,000"; None for an auction, a tender or
    "Price by negotiation", and for a rent that isn't by the week."""
    text = _text(words)
    m = _MONEY.search(text) if text else None
    if not m:
        return None
    amount = float(m[1].replace(",", "")) * {"k": 1e3, "m": 1e6}.get((m[2] or "").lower(), 1)
    if channel == "rent":
        return amount if _WEEKLY.search(text) and amount > 0 else None
    return amount if amount >= 1000 else None  # "$1 reserve" is not a price


def address(details: dict[str, Any]) -> str | None:
    """Street and suburb, "2D/38-40 Douglas Street, Ponsonby": the gateway adds the district and region."""
    text = _text(details.get("display_address")) or _text(details.get("address"))
    if not text:
        return None
    return ", ".join(p.strip() for p in text.split(",")[:2] if p.strip()) or None


def kind(details: dict[str, Any]) -> str | None:
    """A flat or a house, where the title says: the gateway names no type.

    A unit title with a unit number is a flat; freehold with neither a unit number nor "2/11" in
    its address is a house. Anything else (cross leases, units without a title on record) is unknown.
    """
    ownership, unit = _text(details.get("ownership_type")), _text(details.get("unit_identifier"))
    if ownership == "Unit Title" and unit:
        return "flat"
    street = (_text(details.get("display_address")) or "").split(",")[0]
    if ownership == "Freehold" and not unit and "/" not in street:
        return "house"
    return None


def _photo(details: dict[str, Any]) -> str | None:
    url = details.get("cover_image_url")
    # "map" is a picture homes.co.nz drew of the section, not a photo of the home
    if not isinstance(url, str) or details.get("cover_image_url_source") != "listing":
        return None
    return url if url.startswith(PHOTOS) and _PHOTO.match(url[len(PHOTOS):]) else None


def to_listing(card: dict[str, Any], channel: str, region: RegionConfig, now: float) -> Listing | None:
    """One card as a home, or None for one that isn't listed on this channel or has no place or page."""
    if card.get("state") != STATES[channel]:
        return None
    point = card.get("point") if isinstance(card.get("point"), dict) else {}
    lat, lon = point.get("lat"), point.get("long")
    path, cid = card.get("url"), _text(card.get("id"))
    if not all(isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) for v in (lat, lon)):
        return None
    if not isinstance(path, str) or not _PATH.match(path) or not cid:
        return None
    d = card.get("property_details") if isinstance(card.get("property_details"), dict) else {}
    rent = channel == "rent"
    words = _text(card.get("display_price"))
    amount = price(words, channel)
    beds, m2, land = d.get("num_bedrooms"), _positive(d.get("floor_area")), _positive(d.get("land_area"))
    listed = card.get("date")
    days = None
    if isinstance(listed, str) and _DAY.match(listed):
        try:
            days = max(0, int((now - datetime.fromisoformat(listed[:19] + "+00:00").timestamp()) // 86400))
        except ValueError:
            pass
    branches = [b for b in card.get("branches") or [] if isinstance(b, dict)]
    office = " ".join(p for p in (_text(branches[0].get("brand_name")), _text(branches[0].get("branch_name"))) if p) if branches else None
    ids = [t for t in card.get("tm_ids") or [] if isinstance(t, str)]
    return Listing(
        id=f"homesnz:{cid}",
        lat=lat,
        lon=lon,
        url=PAGE.format(path=path),
        source="homesnz",
        price=amount,
        currency=region.currency if amount is not None else None,
        pricePeriod="week" if rent and amount is not None else None,
        # no bedrooms is a studio to rent; for sale it is bare land or a record without them
        beds=beds if _positive(beds) or (rent and beds == 0 and not isinstance(beds, bool)) else None,
        baths=_positive(d.get("num_bathrooms")),
        type=kind(d),
        address=address(d),
        sqft=round(m2 * SQFT_PER_M2) if m2 else None,
        m2=m2,
        daysOnMarket=days,
        # how it is being sold, when that isn't a plain asking price: "Auction on 9 Dec, 12:30 pm", "Enquiries over $999,000"
        status=words if not rent and words and not words.lower().startswith("asking price") else None,
        photo=_photo(d),
        garage=_positive(d.get("garage_parking")),
        parking=_positive(d.get("num_car_spaces")),
        extra=_compact(
            {
                "headline": _text(d.get("headline")),
                "suburb": _text(d.get("suburb")),
                "city": _text(d.get("city")),
                "ownership": _text(d.get("ownership_type")),
                "landM2": land,
                "decadeBuilt": _text(d.get("decade_built")),
                "office": office,
                "listedOn": listed[:10] if isinstance(listed, str) and _DAY.match(listed) else None,
                "tradeMeId": ids[0] if ids else None,
            }
        ),
    )


# The adapter


def _num(v: float) -> int | float:
    return int(v) if float(v) == int(v) else v


class HomesNzAdapter:
    name = "homesnz"
    attribution = {"text": "Listings via homes.co.nz", "url": ORIGIN}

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

    def build_body(self, channel: str, ring: Ring, filters: Filters, page: int = 1) -> dict[str, Any]:
        """What the gateway is sent: the area, one channel, the price and bedroom filters in its names."""
        rent = channel == "rent"
        body: dict[str, Any] = {
            "polylines": [polyline(ring)],
            "limit": self.s.source_cap,
            "page": page,
            "for_sale": not rent,
            "for_rent": rent,
            "display_rentals": rent,
            "just_sold": False,
            "off_market": False,
        }
        for ours, theirs in PARAMS[channel].items():
            value = getattr(filters, ours)
            if value is not None:
                body[theirs] = _num(value)
        return body

    async def fetch(self, body: dict[str, Any]) -> str:
        """The answer's text. Raises Blocked on 403 or 429, SourceError on other failures."""
        try:
            response = await self.client.post(CARDS, json=body, headers=HEADERS, timeout=self.s.upstream_timeout_s)
        except httpx.HTTPError as exc:
            raise SourceError(f"homes.co.nz request failed: {type(exc).__name__}") from exc
        if response.status_code in (403, 429):
            raise Blocked(f"homes.co.nz answered HTTP {response.status_code}")
        if response.status_code != 200:
            raise SourceError(f"homes.co.nz answered HTTP {response.status_code}")
        return response.text

    async def raw(self, channel: str, ring: Ring, bbox: BBox, filters: Filters, region: RegionConfig) -> str:
        """One request, the first page: the body as the source sent it (the probe, cli.py)."""
        return await self.fetch(self.build_body(channel, ring, filters))

    def parse(self, channel: str, body: str, region: RegionConfig) -> tuple[list[Listing], bool]:
        """One answer's homes (not trimmed to any area), and whether the search found more than it holds."""
        found, hits = cards(body)
        now = self.clock()
        homes = [h for c in found if (h := to_listing(c, channel, region, now)) is not None]
        return homes, hits > len(found)

    async def pages(self, channel: str, ring: Ring, filters: Filters) -> tuple[list[dict[str, Any]], int, int]:
        """The search's cards, page after page: (cards, how many the search found, pages fetched)."""
        found: dict[Any, dict[str, Any]] = {}
        hits, page = 0, 0
        while page < max(1, self.s.homesnz_max_pages):
            if page:
                await self.sleep(max(0.0, self.s.pace_s + self.rng(-self.s.pace_jitter_s, self.s.pace_jitter_s)))
            page += 1
            items, hits = cards(await self.fetch(self.build_body(channel, ring, filters, page)))
            before = len(found)
            for item in items:
                found.setdefault(item.get("id"), item)
            if len(found) >= hits or len(found) == before:
                break
        return list(found.values()), hits, page

    async def search(self, channel: str, ring: Ring, bbox: BBox, filters: Filters, region: RegionConfig) -> tuple[list[Listing], bool]:
        found, hits, _ = await self.pages(channel, ring, filters)
        inside = prep(Polygon(ring))
        now = self.clock()
        homes = [h for c in found if (h := to_listing(c, channel, region, now)) is not None and inside.covers(Point(h.lon, h.lat))]
        return homes, hits > len(found)


def create(client: httpx.AsyncClient, s: Settings) -> HomesNzAdapter:
    return HomesNzAdapter(client, s)
