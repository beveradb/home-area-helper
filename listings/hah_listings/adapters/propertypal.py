"""PropertyPal (propertypal.com), Northern Ireland and Ireland: homes to rent and for sale, by its map's API.

The website's map asks its own API, `GET https://web.p.propertypal.app/v4/search-map/properties`
(the site reaches it as `www.propertypal.com/_wapi/...`), with the map's box and zoom:

    ?category=residential&saleType=sale|rent&currency=GBP|EUR&q=&format=geoJson
     &north=…&south=…&east=…&west=…&zoom=18[&minPrice=&maxPrice=&minBeds=&maxBeds=]

and a header `X-API-Signature`: the HMAC-SHA256 (hex) of the whole URL keyed with the web client's
`integrityKey`, a constant in the site's JavaScript (`INTEGRITY_KEY` below; read from
`/_next/static/chunks/pages/_app-*.js`, 2026-12-08: if PropertyPal changes it, answers turn 401 and
the service's breaker pauses the source until it is updated, or set `HAH_LISTINGS_PROPERTYPAL_KEY`).
The answer is `{"markers": [...], "totalProperties", ...}`: each marker a point with its homes
(`properties`), or, where the zoom is too low to part them, a cluster ("14 properties", `properties`
null). At zoom 18 a cell's homes come almost all on their own markers; a cluster left is counted
as homes the answer doesn't hold (`truncated`).

The website's pages are behind Cloudflare's check (403 to plain requests, 2026-12-08); this API
answered plain requests (curl_cffi as Chrome). PropertyPal's `llms.txt` asks agents not to use
its map endpoints; Andrew's rule (2026-12-08) is that getting round a block is a yes when it
can't harm the service and our limits stay strict and low: one request a lookup, `budget_propertypal`
a day, `pace_propertypal_s` apart. Transports: `transports_propertypal` (direct, then a UK
residential IP through ProxyEmpire).

A home with no point of its own is put at its town's middle, with others: a marker holding homes from
different postcode districts is such a point, and its homes are left out.

A home's bedrooms are in its short text ("2 Bed Ground Floor Apartment"); its style key gives the
type. Prices carry their own currency (pounds in the north, euro in the Republic) and, for a rent,
how often it is paid.
"""

from __future__ import annotations

import hashlib
import hmac
import math
import re
import time
from datetime import datetime
from typing import Any, Callable
from urllib.parse import quote

import httpx
from shapely.geometry import Point, Polygon
from shapely.prepared import prep

from ..config import RegionConfig, Settings
from ..models import Filters, Listing, Units
from .base import BBox, Ring, SourceError
from .chained import Chained, Fetch

ORIGIN = "https://www.propertypal.com"
API = "https://web.p.propertypal.app/v4"
SEARCH = API + "/search-map/properties"
PHOTOS = "https://media.propertypal.com/"
INTEGRITY_KEY = "jG2jS9iU8cD1wX6iR1cM2bH9c"
ZOOM = 18
HEADERS = {"Accept": "application/json", "Origin": ORIGIN, "Referer": ORIGIN + "/"}
SALE_TYPES = {"rent": "rent", "buy": "sale"}
# status.key of a home still on offer: a sale agreed or a let agreed is left out (the search leaves them out too)
OPEN = {"buy": ("forSale",), "rent": ("toLet", "forRent")}
# propertStyle.key words: ours, and filters.json's objectType tag
FLATS = ("apartment", "flat", "penthouse", "studio", "maisonette")
TOWNHOUSES = ("terrace", "townhouse")
HOUSES = ("house", "detached", "bungalow", "cottage", "villa", "farmhouse", "chalet")
SITES = ("site", "land")
# rentFrequency: how often a rent is paid, as our pricePeriod
PERIODS = {"MONTHLY": "month", "PER_MONTH": "month", "WEEKLY": "week", "PER_WEEK": "week"}
_BEDS = re.compile(r"(\d+)\s*Bed", re.I)
_PATH = re.compile(r"^/[\w\-./]+$")
_PHOTO = re.compile(r"^[\w\-./]+$")
# a postcode's first part, at the end of an address: "BT9 6PS" (UK), "D02 FP82" (an Eircode's routing key)
_DISTRICT = re.compile(r"\b([A-Z]{1,2}\d[A-Z\d]?|[AC-FHKNPRTV-Y]\d{2}|D6W)\s?[0-9A-Z]{3,4}\s*$")


def box(ring: Ring) -> BBox:
    lons, lats = [p[0] for p in ring], [p[1] for p in ring]
    return min(lons), min(lats), max(lons), max(lats)


def sign(url: str, key: str) -> str:
    """The signature PropertyPal's web client sends: HMAC-SHA256 of the URL, hex."""
    return hmac.new(key.encode(), url.encode(), hashlib.sha256).hexdigest()


# One answer


def district(address: Any) -> str | None:
    m = _DISTRICT.search(address) if isinstance(address, str) else None
    return m.group(1) if m else None


def placeholder(props: list[dict[str, Any]]) -> bool:
    """A marker whose homes are in different postcode districts: not where any of them is, but a town's
    middle that homes without a point of their own are put at (central Belfast held homes from BT3, BT8
    and BT5, 2026-12-08). A block's flats share their district."""
    found = {d for p in props if (d := district(p.get("displayAddress")))}
    return len(found) > 1


def markers(data: Any) -> tuple[list[tuple[float, float, dict[str, Any]]], int, int]:
    """Each home with its marker's point, how many the search found, and how many sit in clusters with no homes given.

    The homes on a placeholder marker (a town's middle) are left out."""
    if not isinstance(data, dict) or not isinstance(data.get("markers"), list):
        raise SourceError("PropertyPal answer has no markers")
    homes, clustered = [], 0
    for m in data["markers"]:
        if not isinstance(m, dict):
            continue
        lat, lng = m.get("lat"), m.get("lng")
        if not all(isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) for v in (lat, lng)):
            continue
        props = m.get("properties")
        if not isinstance(props, list):
            units = m.get("units")
            clustered += units if isinstance(units, int) and not isinstance(units, bool) and units > 0 else 1
            continue
        props = [p for p in props if isinstance(p, dict)]
        if len(props) > 1 and placeholder(props):
            continue
        homes += [(lat, lng, p) for p in props]
    total = data.get("totalProperties")
    return homes, total if isinstance(total, int) and not isinstance(total, bool) and total >= 0 else len(homes), clustered


# One home


def _text(v: Any) -> str | None:
    return " ".join(v.split()) if isinstance(v, str) and v.strip() else None


def _positive(v: Any) -> float | None:
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) and v > 0 else None


def _compact(d: dict[str, Any]) -> dict[str, Any] | None:
    out = {k: v for k, v in d.items() if v not in (None, "", [], {})}
    return out or None


def kind(style: Any) -> tuple[str | None, str | None]:
    """Our type and filters.json's objectType tag from the style key ("midTerrace", "groundFloorApartment")."""
    key = style.get("key") if isinstance(style, dict) else None
    k = key.lower() if isinstance(key, str) else ""
    if not k:
        return None, None
    if any(w in k for w in FLATS):
        return "flat", "apartment"
    if any(w in k for w in TOWNHOUSES):
        return "townhouse", "house"
    if any(w in k for w in HOUSES):
        return "house", "house"
    if any(w in k for w in SITES):
        return "land", None
    return "other", None


def beds(brief: Any) -> float | None:
    if not isinstance(brief, str):
        return None
    m = _BEDS.search(brief)
    if m:
        return float(m.group(1))
    return 0.0 if "studio" in brief.lower() else None


def _photo(p: dict[str, Any]) -> str | None:
    image = p.get("image") if isinstance(p.get("image"), dict) else {}
    urls = image.get("urls") if isinstance(image.get("urls"), dict) else {}
    url = next((u for k, u in urls.items() if isinstance(u, str) and k.startswith("400x")), None) or image.get("url")
    return url if isinstance(url, str) and url.startswith(PHOTOS) and _PHOTO.match(url[len(PHOTOS):]) else None


def _days(p: dict[str, Any], now: float) -> int | None:
    stamp = p.get("activationTime")
    if not isinstance(stamp, str):
        return None
    try:
        t = datetime.strptime(stamp, "%Y-%m-%dT%H:%M:%S%z").timestamp()
    except ValueError:
        return None
    return int((now - t) // 86400) if t <= now else None


def to_listing(lat: float, lon: float, p: dict[str, Any], channel: str, now: float) -> Listing | None:
    """One home as a listing, or None for one of the other channel, no longer on offer, or with no usable page."""
    status = p.get("status") if isinstance(p.get("status"), dict) else {}
    if status.get("key") not in OPEN[channel]:
        return None
    hid, path = p.get("id"), p.get("path")
    if not isinstance(hid, int) or isinstance(hid, bool) or not isinstance(path, str) or not _PATH.match(path):
        return None
    pr = p.get("price") if isinstance(p.get("price"), dict) else {}
    hidden = bool(pr.get("priceOnApplication") or pr.get("priceHidden"))
    amount = None if hidden else _positive(pr.get("price")) or _positive(pr.get("minPrice"))
    high = None if hidden else _positive(pr.get("maxPrice"))
    currency = pr.get("currencyCode") if pr.get("currencyCode") in ("GBP", "EUR") else None
    rent = channel == "rent"
    period = PERIODS.get(str(pr.get("rentFrequency") or "").upper()) if rent else None
    if rent and period is None:
        amount = high = None  # a rent paid some other way (a year, a night) can't be compared
    if currency is None:
        amount = high = None
    development = p.get("type") == "development"
    ours, tag = kind(p.get("propertStyle"))
    style = str((p.get("propertStyle") or {}).get("key") or "").lower() if isinstance(p.get("propertStyle"), dict) else ""
    room = "room" in style  # "doubleRoom", "singleRoom": a room in a shared home
    if room:
        ours, tag = None, None
    bedrooms = beds(p.get("briefText"))
    baths = p.get("bathrooms")
    units = Units(minPrice=amount, maxPrice=high) if development and amount is not None and high is not None and high > amount else None
    return Listing(
        id=f"propertypal:{hid}",
        lat=lat,
        lon=lon,
        url=ORIGIN + path,
        source="propertypal",
        price=amount,
        currency=currency if amount is not None else None,
        pricePeriod=period if amount is not None else None,
        beds=bedrooms,
        baths=float(baths) if isinstance(baths, int) and not isinstance(baths, bool) and baths > 0 else None,
        type=ours,
        address=_text(p.get("displayAddress")),
        daysOnMarket=_days(p, now),
        status="Price on application" if amount is None else _text(pr.get("pricePrefix")),
        photo=_photo(p),
        units=units,
        tags=sorted([*([tag] if tag else []), *(["newHome"] if development else []), *(["roomShare"] if room and rent else []),
                     *(["student"] if "student" in style and rent else [])]) or None,
        extra=_compact(
            {
                "brief": _text(p.get("briefText")),  # "2 Bed Ground Floor Apartment"
                "style": _text((p.get("propertStyle") or {}).get("text")) if isinstance(p.get("propertStyle"), dict) else None,
                "priceType": _text(pr.get("priceType")),  # ASKING_PRICE, OFFERS_OVER, PUBLIC_AUCTION…
                "comingSoon": True if p.get("comingSoon") else None,
            }
        ),
    )


# The adapter


def _num(v: float) -> str:
    return str(int(v)) if float(v) == int(v) else str(v)


class PropertyPalAdapter(Chained):
    name = "propertypal"
    label = "PropertyPal"
    country = "gb"
    impersonate = "chrome"
    headers = HEADERS
    attribution = {"text": "Listings via PropertyPal", "url": ORIGIN}

    @staticmethod
    def refused(status: int, text: str) -> bool:
        """Also 401: the signing key has changed, so every request would fail until it is updated;
        a refusal pauses the source (the breaker) instead of spending the day's budget."""
        return status == 401 or Chained.refused(status, text)

    def __init__(self, client: httpx.AsyncClient, s: Settings, fetch: Fetch | None = None, clock: Callable[[], float] = time.time, **kw: Any):
        super().__init__(client, s, fetch, **kw)
        self.clock = clock
        self.key = s.propertypal_key or INTEGRITY_KEY

    def build_url(self, channel: str, ring: Ring, filters: Filters, region: RegionConfig) -> str:
        """The search's address: one channel, the region's currency, the ring's box, and the price and bedroom filters."""
        west, south, east, north = box(ring)
        params = [
            ("category", "residential"),
            ("saleType", SALE_TYPES[channel]),
            ("currency", "EUR" if region.currency == "EUR" else "GBP"),
            ("q", ""),
            ("format", "geoJson"),
            ("north", f"{north:.6f}"),
            ("south", f"{south:.6f}"),
            ("east", f"{east:.6f}"),
            ("west", f"{west:.6f}"),
            ("zoom", str(ZOOM)),
        ]
        if filters.minPrice is not None:
            params.append(("minPrice", _num(filters.minPrice)))
        if filters.maxPrice is not None:
            params.append(("maxPrice", _num(filters.maxPrice)))
        if filters.minBeds is not None:
            params.append(("minBeds", str(filters.minBeds)))
        if filters.maxBeds is not None:
            params.append(("maxBeds", str(filters.maxBeds)))
        return SEARCH + "?" + "&".join(f"{k}={quote(v, safe='.-')}" for k, v in params)

    async def get(self, url: str) -> str:
        """The answer's text, the request signed as the website signs it."""
        return await self.fetch(url, headers={"X-API-Signature": sign(url, self.key)})

    async def raw(self, channel: str, ring: Ring, bbox: BBox, filters: Filters, region: RegionConfig) -> str:
        """One request: the body as the source sent it (the probe, cli.py)."""
        return await self.get(self.build_url(channel, ring, filters, region))

    def parse(self, channel: str, body: str, region: RegionConfig) -> tuple[list[Listing], bool]:
        """One answer's homes (not trimmed to any area), and whether there were homes it didn't give."""
        found, total, clustered = markers(self.json(body))
        now = self.clock()
        homes = [h for lat, lon, p in found if (h := to_listing(lat, lon, p, channel, now)) is not None]
        return homes, clustered > 0

    async def search(self, channel: str, ring: Ring, bbox: BBox, filters: Filters, region: RegionConfig) -> tuple[list[Listing], bool]:
        homes, capped = self.parse(channel, await self.get(self.build_url(channel, ring, filters, region)), region)
        inside = prep(Polygon(ring))
        return [h for h in homes if inside.covers(Point(h.lon, h.lat))], capped


def create(client: httpx.AsyncClient, s: Settings) -> PropertyPalAdapter:
    return PropertyPalAdapter(client, s)
