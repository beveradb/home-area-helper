"""view.com.au (Australia, formerly realestateview): its own search page for a box, plain HTTP.

`https://view.com.au/for-rent/?topLeft=<lat>,<lon>&bottomRight=<lat>,<lon>` (and `/for-sale/`) is
the website's map search: the north-west corner, then the south-east. The answer is the page; its
homes are in `<script id="__NEXT_DATA__">`, under `props.pageProps.data`: `pins` (the search's
first 200 homes, each with its own coordinates) and `listings` (the 25 of the page shown, the same
homes with a few more fields), with `filterTotal`, how many the search found. See
listings/README.md, "view.com.au", for what was probed (2026-12-08).

**One request a lookup.** `page=N` moves the 25 `listings` on; the pins stay the first 200, and
`size` is read but changes nothing. So a box with more than 200 homes is capped, and says so.

A box, not a polygon: the ring's box is asked for and homes outside the ring are dropped here.
The price filters go as `priceFrom` and `priceTo`, the fewest bedrooms as a folder in the path
(`/for-rent/2-bedrooms/`), and `exactBeds=1` when the most is the same number.

**Rents are per week**, as Australia quotes them, and stay per week here (`pricePeriod: "week"`).
A price is read from the listing's own words ("$700 per week", "Price guide $1,050,000"), the
figure the site shows; `priceFrom`, the figure it searches by, stands in when the words have none.

No key, no cookie. Getting round a refusal is not approved for this source: HTTP 403 or 429, or a
page without the data, is `Blocked` and the service's breaker pauses the source.
"""

from __future__ import annotations

import json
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
from .base import BBox, Blocked, Ring, SourceError

ORIGIN = "https://view.com.au"
SEARCH = {"rent": ORIGIN + "/for-rent/", "buy": ORIGIN + "/for-sale/"}
# the only photo path the app's Content-Security-Policy allows for this source (app/public/_headers):
# <PHOTOS><the listing's image slug>/500-w/<file name>, as the page's own <img> tags are written
PHOTOS = ORIGIN + "/viewstatic/images/listing/"
PHOTO_WIDTH = "500-w"
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html",
    "Accept-Language": "en-AU,en;q=0.9",
}
# a home's `saleMethod`, by channel: anything else (sold, a project) isn't shown
METHODS = {"rent": ("Lease",), "buy": ("Sale", "Auction")}
# view.com.au's property types as ours, and as the type filter's words (filters.json, objectType)
TYPES = {"House": "house", "Apartment & Unit": "flat", "Studio": "flat", "Townhouse": "townhouse", "Villa": "townhouse", "Land": "land", "Rural": "other"}
TYPE_TAGS = {"house": "house", "townhouse": "house", "flat": "apartment"}
SQFT_PER_M2 = 10.7639
_DATA = re.compile(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', re.DOTALL)
_MONEY = re.compile(r"\$\s*(\d[\d,]*(?:\.\d+)?)\s*(million\b|mil\b|[kKmM]\b)?", re.IGNORECASE)
_NOT_WEEKLY = re.compile(r"per\s*month|monthly|\bp\.?c\.?m\b|\bp/?m\b|per\s*(?:night|day|year|annum)|\bp\.?a\b", re.IGNORECASE)
_TAKEN = re.compile(r"deposit\s+(?:taken|received|recieved)|holding\s+deposit|\bleased\b", re.IGNORECASE)
_PATH = re.compile(r"^/property/[\w\-./]+$")
_SLUG = re.compile(r"^[a-z0-9\-]+$")
_FILE = re.compile(r"^[\w\-]+\.[A-Za-z0-9]+$")
_STAMP = re.compile(r"^\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}:\d{2}")
MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


def box(ring: Ring) -> BBox:
    """The ring's box: west, south, east, north."""
    lons, lats = [p[0] for p in ring], [p[1] for p in ring]
    return min(lons), min(lats), max(lons), max(lats)


def _deg(v: float) -> str:
    return f"{v:.6f}".rstrip("0").rstrip(".")


def _num(v: float) -> str:
    return str(int(v)) if float(v) == int(v) else str(v)


# One answer


def results(body: str) -> tuple[list[dict[str, Any]], int]:
    """The homes in one page, and how many the search found in all.

    `Blocked` for a page without the data (a challenge page); `SourceError` for data of a shape
    we don't know.
    """
    m = _DATA.search(body)
    if not m:
        raise Blocked("view.com.au answered with a page that has no listings data")
    try:
        data = json.loads(m[1])["props"]["pageProps"]["data"]
    except (ValueError, KeyError, TypeError) as exc:
        raise SourceError("view.com.au page data has an unexpected shape") from exc
    if not isinstance(data, dict) or not isinstance(data.get("pins", []), list) or not isinstance(data.get("listings", []), list):
        raise SourceError("view.com.au page data has no homes list")
    found: dict[Any, dict[str, Any]] = {}
    for item in data.get("pins") or []:
        if isinstance(item, dict) and item.get("id") is not None:
            found.setdefault(item["id"], item)
    # the page's own 25 are among the pins, with a few more fields (the date a rental is free from)
    for item in data.get("listings") or []:
        if isinstance(item, dict) and item.get("id") is not None:
            found[item["id"]] = {**found.get(item["id"], {}), **item}
    total = data.get("filterTotal")
    return list(found.values()), total if isinstance(total, int) and not isinstance(total, bool) and total >= 0 else len(found)


# One home


def _positive(v: Any) -> float | None:
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) and v > 0 else None


def _text(v: Any) -> str | None:
    return " ".join(v.split()) if isinstance(v, str) and v.strip() else None


def _compact(d: dict[str, Any]) -> dict[str, Any] | None:
    out = {k: v for k, v in d.items() if v not in (None, "", [], {})}
    return out or None


def price(words: Any, channel: str) -> float | None:
    """The amount in "$700 per week" or "Price guide $1,050,000 - $1,150,000" (the lower end of a
    guide); None for "Contact Agent", an auction with no guide, or a rent that isn't by the week."""
    text = _text(words)
    m = _MONEY.search(text) if text else None
    if not m:
        return None
    unit = (m[2] or "").lower()[:1]
    amount = float(m[1].replace(",", "")) * {"k": 1e3, "m": 1e6}.get(unit, 1)
    if channel == "rent":
        return amount if 50 <= amount <= 50_000 and not _NOT_WEEKLY.search(text) else None
    return amount if amount >= 10_000 else None  # "$1 reserve" is not a price


def address(pin: dict[str, Any]) -> str | None:
    """"204D/30 Barr Street, Camperdown NSW 2050"; the suburb alone where the listing hides its street."""
    suburb = _text(pin.get("suburbName"))
    place = " ".join(p for p in (suburb.title() if suburb else None, _text(pin.get("state")), _text(pin.get("postcode"))) if p)
    street = None
    if not pin.get("isStreetHidden"):
        number, name = _text(pin.get("streetNumber")), _text(pin.get("streetName"))
        unit = _text(pin.get("unitNumber"))
        if name:
            door = f"{unit}/{number}" if unit and number else number
            street = f"{door} {name}" if door else name
    return ", ".join(p for p in (street, place) if p) or None


def _photo(pin: dict[str, Any]) -> str | None:
    hero, slug = pin.get("heroImageUrl"), pin.get("imageUrlSlug")
    if not isinstance(hero, str) or not isinstance(slug, str) or not _SLUG.match(slug):
        return None
    name = hero.rsplit("/", 1)[-1]
    return f"{PHOTOS}{slug}/{PHOTO_WIDTH}/{name}" if hero.startswith("pics/") and _FILE.match(name) else None


def _when(v: Any) -> datetime | None:
    if not isinstance(v, str) or not _STAMP.match(v):
        return None
    try:
        return datetime.fromisoformat(v[:10] + "T" + v[11:19] + "+00:00")
    except ValueError:
        return None


def _status(pin: dict[str, Any], rent: bool, words: str | None) -> str | None:
    """How it stands, from the listing's own fields: an auction and its day, under contract, a deposit taken."""
    if rent:
        return "Deposit taken" if words and _TAKEN.search(words) else None
    if pin.get("status") == "Under Contract":
        return "Under contract"
    if pin.get("saleMethod") == "Auction":
        day = _when(pin.get("auctionAt"))  # the auction's own local time
        return f"Auction on {day.day} {MONTHS[day.month - 1]}" if day else "Auction"
    return None


def to_listing(pin: dict[str, Any], channel: str, region: RegionConfig, now: float) -> Listing | None:
    """One pin as a home, or None for one that isn't listed on this channel or has no place or page."""
    if pin.get("saleMethod") not in METHODS[channel] or pin.get("entityType", "listing") != "listing":
        return None
    point = pin.get("location") if isinstance(pin.get("location"), dict) else {}
    lat, lon = point.get("lat"), point.get("lon")
    if not all(isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) for v in (lat, lon)):
        return None
    path, pid = pin.get("listingDetailLink"), pin.get("id")
    if not isinstance(path, str) or not _PATH.match(path) or not isinstance(pid, (int, str)) or isinstance(pid, bool) or pid == "":
        return None
    rent = channel == "rent"
    words = _text(pin.get("priceText"))
    amount = price(words, channel)
    if amount is None and not pin.get("isPriceHidden"):
        amount = _positive(pin.get("priceFrom"))
    kind = TYPES.get(pin.get("primaryPropertyType") or "")
    beds, land = pin.get("bedrooms"), _positive(pin.get("landSizeInSqm"))
    listed, free = _when(pin.get("createdAt")), _when(pin.get("availableAt"))
    agency = pin.get("agency") if isinstance(pin.get("agency"), dict) else {}
    return Listing(
        id=f"viewau:{pid}",
        lat=lat,
        lon=lon,
        url=ORIGIN + path,
        source="viewau",
        price=amount,
        currency=region.currency if amount is not None else None,
        pricePeriod="week" if rent and amount is not None else None,
        # no bedrooms is a studio to rent; for sale it is land or a record without them
        beds=beds if _positive(beds) or (rent and beds == 0 and not isinstance(beds, bool)) else None,
        baths=_positive(pin.get("bathrooms")),
        type=kind or ("other" if _text(pin.get("primaryPropertyType")) else None),
        address=address(pin),
        lotSqft=round(land * SQFT_PER_M2) if land else None,
        daysOnMarket=max(0, int((now - listed.timestamp()) // 86400)) if listed else None,
        status=_status(pin, rent, words),
        photo=_photo(pin),
        parking=_positive(pin.get("carparks")),
        availableFrom=free.date().isoformat() if rent and free else None,
        tags=[TYPE_TAGS.get(kind or "", "otherType")] if _text(pin.get("primaryPropertyType")) else None,
        extra=_compact(
            {
                "headline": _text(pin.get("heading")),
                "suburb": _text(pin.get("suburbName")),
                "state": _text(pin.get("state")),
                "postcode": _text(pin.get("postcode")),
                "propertyType": _text(pin.get("primaryPropertyType")),
                "landM2": land,
                "office": _text(agency.get("name")),
                "listedOn": listed.date().isoformat() if listed else None,
                "gnafId": _text(pin.get("gnafId")),
            }
        ),
    )


# The adapter


class ViewAuAdapter:
    name = "viewau"
    attribution = {"text": "Listings via view.com.au", "url": ORIGIN}

    def __init__(self, client: httpx.AsyncClient, s: Settings, clock: Callable[[], float] = time.time):
        self.client, self.s, self.clock = client, s, clock

    def build_url(self, channel: str, ring: Ring, filters: Filters) -> str:
        """The search page for the ring's box, with the price and bedroom filters in its names."""
        west, south, east, north = box(ring)
        url = SEARCH[channel]
        if filters.minBeds:
            url += f"{filters.minBeds}-bedrooms/"
        params = [("topLeft", f"{_deg(north)},{_deg(west)}"), ("bottomRight", f"{_deg(south)},{_deg(east)}")]
        if filters.minPrice is not None:
            params.append(("priceFrom", _num(filters.minPrice)))
        if filters.maxPrice is not None:
            params.append(("priceTo", _num(filters.maxPrice)))
        if filters.minBeds and filters.maxBeds == filters.minBeds:
            params.append(("exactBeds", "1"))
        return f"{url}?{urlencode(params, safe=',')}"

    async def fetch(self, url: str) -> str:
        """The page's text. Raises Blocked on 403 or 429, SourceError on other failures."""
        try:
            response = await self.client.get(url, headers=HEADERS, timeout=self.s.upstream_timeout_s)
        except httpx.HTTPError as exc:
            raise SourceError(f"view.com.au request failed: {type(exc).__name__}") from exc
        if response.status_code in (403, 429):
            raise Blocked(f"view.com.au answered HTTP {response.status_code}")
        if response.status_code != 200:
            raise SourceError(f"view.com.au answered HTTP {response.status_code}")
        return response.text

    async def raw(self, channel: str, ring: Ring, bbox: BBox, filters: Filters, region: RegionConfig) -> str:
        """One request: the page as the source sent it (the probe, cli.py)."""
        return await self.fetch(self.build_url(channel, ring, filters))

    def parse(self, channel: str, body: str, region: RegionConfig) -> tuple[list[Listing], bool]:
        """One page's homes (not trimmed to any area), and whether the search found more than it holds."""
        found, total = results(body)
        now = self.clock()
        homes = [h for p in found if (h := to_listing(p, channel, region, now)) is not None]
        return homes, total > len(found)

    async def search(self, channel: str, ring: Ring, bbox: BBox, filters: Filters, region: RegionConfig) -> tuple[list[Listing], bool]:
        homes, capped = self.parse(channel, await self.raw(channel, ring, bbox, filters, region), region)
        inside = prep(Polygon(ring))
        return [h for h in homes if inside.covers(Point(h.lon, h.lat))], capped


def create(client: httpx.AsyncClient, s: Settings) -> ViewAuAdapter:
    return ViewAuAdapter(client, s)
