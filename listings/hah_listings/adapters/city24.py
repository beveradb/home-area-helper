"""City24 (city24.ee), Estonia: homes to rent and for sale, by City24's own search API.

One GET, as City24's own map search makes it (read from its website's code, 2026-12-09):

`https://api.city24.ee/et_EE/search/realties?address[cc]=1&tsType=rent|sale&unitType[]=Apartment&
unitType[]=House&adReach=1&itemsPerPage=…&page=1&order[datePublished]=desc&boundingBox[nw]=lat,lon&
boundingBox[se]=lat,lon`

answers the listings in the box, newest first, each with its own point, price, rooms, floor area,
year built, date published, address and photos (`[{id, friendly_id, latitude, longitude, price,
room_count, property_size, …}]`). `address[cc]=1` is Estonia (the same API serves Latvia). It takes a
box only (no polygon): the homes are cut to the drawn ring here. A listing's page is
`www.city24.ee/real-estate/<friendly_id>`.

**The API sits behind Cloudflare's managed challenge**: a plain request, and one through an
Estonian residential IP, are refused (2026-12-09). Firecrawl's enhanced proxy gets the JSON. So
the transports are direct (refused, then rested) and Firecrawl, and a lookup is one page
(`city24_page_size` homes, the newest), costing one Firecrawl credit. Getting round a portal's
block is Andrew's standing yes (2026-12-08), with strict limits: `budget_city24` lookups a day.

City24 also runs a public MCP endpoint (`mcp.city24.ee/_mcp`, keyless) that searches by place name;
its answers have no coordinates or house numbers, so it isn't used. Terms of use: not found on a
page a plain fetch reads (the site is behind the same challenge).
"""

from __future__ import annotations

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
from .base import BBox, Ring, SourceError
from .chained import Chained, Fetch

API = "https://api.city24.ee/et_EE/search/realties"
SITE = "https://www.city24.ee"
PHOTOS = "https://static.img-city24.ee/object/"
#: the size of photo asked for in City24's image addresses ("{fmt:em}" in the API's answer)
PHOTO_FORMAT = "13"
HEADERS = {"Accept": "application/json", "Referer": SITE + "/"}
SQFT_PER_M2 = 10.7639
CHANNELS = {"rent": "rent", "buy": "sale"}
#: what a lookup asks for, by the type filter
ASKED = {"flats": ["Apartment"], "houses": ["House"], "": ["Apartment", "House"]}
#: the answer's transaction types: 1 sale, 2 rent
TRANSACTIONS = {"/transaction_types/1": "buy", "/transaction_types/2": "rent"}
_ID = re.compile(r"^[A-Za-z0-9]{1,16}$")  # "9253619"; an owner's own advert: "pc92yb"
_PHOTO = re.compile(r"^https://static\.img-city24\.ee/object/\{fmt:em\}/[\w/]+\.(?:jpe?g|png|webp)$", re.I)


def box(ring: Ring) -> BBox:
    lons, lats = [p[0] for p in ring], [p[1] for p in ring]
    return min(lons), min(lats), max(lons), max(lats)


def _number(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _positive(v: Any) -> float | None:
    if isinstance(v, str):
        try:
            v = float(v)
        except ValueError:
            return None
    return float(v) if _number(v) and v > 0 else None


def _text(v: Any) -> str | None:
    return " ".join(v.split()) if isinstance(v, str) and v.strip() else None


def _compact(d: dict[str, Any]) -> dict[str, Any] | None:
    out = {k: v for k, v in d.items() if v not in (None, "", [], {})}
    return out or None


def homes(data: Any) -> list[dict[str, Any]]:
    """The answer's listings (a list; an empty search is an empty list)."""
    if isinstance(data, dict) and isinstance(data.get("hydra:member"), list):
        data = data["hydra:member"]
    if not isinstance(data, list):
        raise SourceError("City24 answer is not a list")
    return [a for a in data if isinstance(a, dict)]


def kind(ad: dict[str, Any]) -> tuple[str | None, str | None]:
    """(our type, filters.json's objectType tag)."""
    unit = ad.get("unit_type")
    if unit == "Apartment":
        return "flat", "apartment"
    if unit == "House":
        return "house", "house"
    return None, None


def address(ad: dict[str, Any]) -> str | None:
    """"Valli tn 4, Vanalinn, Tallinn" (the number only when the advertiser shows it)."""
    a = ad.get("address")
    if not isinstance(a, dict):
        return None
    street = _text(a.get("street_name"))
    number = _text(a.get("house_number")) if a.get("export_house_number") else None
    line = " ".join(p for p in (street, number) if p) or None
    place = [_text(a.get(k)) for k in ("district_name", "city_name", "village_name", "parish_name")]
    parts = [line] + [p for p in place if p]
    seen: list[str] = []
    for p in parts:
        if p and p not in seen:
            seen.append(p)
    return ", ".join(seen) or None


def _photo(ad: dict[str, Any]) -> str | None:
    main = ad.get("main_image")
    url = main.get("url") if isinstance(main, dict) else None
    return url.replace("{fmt:em}", PHOTO_FORMAT) if isinstance(url, str) and _PHOTO.match(url) else None


def _days(ad: dict[str, Any], now: float) -> int | None:
    stamp = ad.get("date_published")
    if not isinstance(stamp, str):
        return None
    try:
        t = datetime.fromisoformat(stamp).timestamp()
    except ValueError:
        return None
    return int((now - t) // 86400) if t <= now else None


def to_listing(ad: dict[str, Any], region: RegionConfig, now: float) -> Listing | None:
    """One listing as a home, or None when it has no page or point, or isn't a flat or house."""
    fid = str(ad.get("friendly_id") or "")
    if not _ID.match(fid) or not (_number(ad.get("latitude")) and _number(ad.get("longitude"))):
        return None
    ours, tag = kind(ad)
    if ours is None:
        return None
    lat, lon = float(ad["latitude"]), float(ad["longitude"])
    channel = TRANSACTIONS.get(ad.get("transaction_type") or "")
    rent = channel == "rent"
    price = _positive(ad.get("price"))
    rooms = ad.get("room_count")
    rooms = float(rooms) if _number(rooms) and rooms > 0 else None
    attrs = ad.get("attributes") if isinstance(ad.get("attributes"), dict) else {}
    bedrooms = attrs.get("NUMBER_OF_BEDROOMS")
    if _number(bedrooms) and bedrooms >= 0:
        beds = float(bedrooms)
    elif rooms:
        beds = float(max(0, math.floor(rooms) - 1))  # Estonian rooms count the living room: "2 toad" is one bedroom
    else:
        beds = None
    m2 = _positive(ad.get("property_size")) if ad.get("size_unit_id") in (None, 1) else None
    lot = _positive(ad.get("lot_size")) if ad.get("lot_size_unit_id") in (None, 1) else None
    year = ad.get("year_built")
    floor = attrs.get("FLOOR")
    tags = [*([tag] if tag else []), *(["newHome"] if ad.get("project") or ad.get("new") else [])]
    slogans = ad.get("slogans") if isinstance(ad.get("slogans"), dict) else {}
    slogan = next((_text(v.get("slogan")) for v in slogans.values() if isinstance(v, dict) and _text(v.get("slogan"))), None)
    return Listing(
        id=f"city24:{fid}",
        lat=lat,
        lon=lon,
        url=f"{SITE}/real-estate/{fid}",
        source="city24",
        price=price,
        currency=region.currency if price is not None else None,
        pricePeriod="month" if price is not None and rent else None,
        beds=beds,
        type=ours,
        address=address(ad),
        sqft=round(m2 * SQFT_PER_M2) if m2 else None,
        m2=m2,
        lotSqft=round(lot * SQFT_PER_M2) if lot else None,
        yearBuilt=year if isinstance(year, int) and not isinstance(year, bool) and 1000 < year < 2100 else None,
        daysOnMarket=_days(ad, now),
        status="Booked" if ad.get("booked") else None,
        photo=_photo(ad),
        tags=sorted(set(tags)) or None,
        remarks=slogan,
        extra=_compact(
            {
                "rooms": rooms,
                "floor": floor if isinstance(floor, int) and not isinstance(floor, bool) else None,
                "floors": attrs.get("TOTAL_FLOORS") if isinstance(attrs.get("TOTAL_FLOORS"), int) else None,
                "furnished": True if attrs.get("FURNITURE") is True else None,
                "fromOwner": True if ad.get("from_owner") else None,
            }
        ),
    )


class City24Adapter(Chained):
    name = "city24"
    label = "City24"
    country = "ee"
    impersonate = "chrome"
    headers = HEADERS
    attribution = {"text": "Listings via City24", "url": SITE}

    def __init__(self, client: httpx.AsyncClient, s: Settings, fetch: Fetch | None = None, clock: Callable[[], float] = time.time, **kw: Any):
        super().__init__(client, s, fetch, **kw)
        self.clock = clock

    def url(self, channel: str, ring: Ring, filters: Filters) -> str:
        west, south, east, north = box(ring)
        q: list[tuple[str, Any]] = [("address[cc]", 1), ("tsType", CHANNELS[channel])]
        q += [("unitType[]", u) for u in ASKED[filters.type if filters.type in ("flats", "houses") else ""]]
        q += [("adReach", 1), ("itemsPerPage", self.s.city24_page_size), ("page", 1), ("order[datePublished]", "desc"),
              ("boundingBox[nw]", f"{north:.6f},{west:.6f}"), ("boundingBox[se]", f"{south:.6f},{east:.6f}")]
        return API + "?" + urlencode(q)

    async def search(self, channel: str, ring: Ring, bbox: BBox, filters: Filters, region: RegionConfig) -> tuple[list[Listing], bool]:
        if channel not in CHANNELS:
            return [], False
        found = homes(self.json(await self.fetch(self.url(channel, ring, filters))))
        inside = prep(Polygon(ring))
        now = self.clock()
        out = []
        for ad in found:
            h = to_listing(ad, region, now)
            if h is None or not inside.covers(Point(h.lon, h.lat)):
                continue
            if TRANSACTIONS.get(ad.get("transaction_type") or "", channel) != channel:
                continue
            out.append(h)
        return out, len(found) >= self.s.city24_page_size


def create(client: httpx.AsyncClient, s: Settings) -> City24Adapter:
    return City24Adapter(client, s)
