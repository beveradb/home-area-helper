"""QuintoAndar (quintoandar.com.br), Brazil: homes to rent and for sale, by its website's map search.

`POST https://apigw.prod.quintoandar.com.br/house-listing-search/v2/search/list` with the search as JSON, as the
website's map sends it (read 2026-12-10): `filters.businessContext` RENT or SALE, `filters.location.viewport`
{north, south, east, west} (the cell's box), its middle (`coordinate`) and `countryCode` "BR",
`filters.houseSpecs.houseTypes` (empty: every kind), `sorting` newest first, `pagination` {pageSize, offset}
and the `fields` wanted. Keyless; a browser's headers, Origin and Referer of www.quintoandar.com.br.

The answer is `{"hits": {"total": {"value"}, "hits": [{"_source": {...}}]}, ...}`; each home has its `id`,
`type` (Apartamento, StudioOuKitchenette, Casa, CasaCondominio), `area` (m²), `bedrooms`, `bathrooms`,
`parkingSpaces`, `rent` (the rent a month, "aluguel"), `totalCost` (the month's total: rent, condominium fee,
IPTU and fire insurance), `iptuPlusCondominium`, `salePrice`, `address` (the street), `neighbourhood`,
`regionName`, `city`, its point (`location` {lat, lon}), `coverImage` (served at www.quintoandar.com.br/img/med/),
`forRent`, `forSale`, `isPrimaryMarket` (a new building) and `isFurnished`. Its page is
www.quintoandar.com.br/imovel/<id>/alugar (or /comprar), which the site sends on to the home's long address.

Coverage (2026-12-10, newest first): central São Paulo (-46.67 to -46.63, -23.57 to -23.54) 3,578 homes to rent
found for the box. QuintoAndar is strongest for rentals in the big cities (São Paulo, Rio, Belo Horizonte,
Porto Alegre, Curitiba, Brasília, Campinas...) and thin elsewhere: ZAP Imóveis (zapimoveis.py) follows it.

Terms: robots.txt (www.quintoandar.com.br, read 2026-12-10) allows `/` and `/imovel/<id>` and disallows only
account, visit, proposal and some filtered search URLs; the API host serves no robots.txt of its own. The
terms of use were not read in full. It answered plain requests from the Mac (no bot check, 2026-12-10).
Andrew's rule (2026-12-08): scraping is a yes if it can't harm the service and our limits stay low and strict
(`budget_quintoandar`, `pace_quintoandar_s`). Transports: `transports_quintoandar` (direct, then a Brazilian
residential IP).

Price and bedroom filters are not sent (the service applies them to the homes it gets): the request's own
`priceRange` shape was not confirmed.
"""

from __future__ import annotations

import math
import re
from typing import Any

import httpx
from shapely.geometry import Point, Polygon
from shapely.prepared import prep

from ..config import RegionConfig, Settings
from ..models import Filters, Listing
from .base import BBox, Ring, SourceError
from .chained import Chained

ORIGIN = "https://www.quintoandar.com.br"
SEARCH = "https://apigw.prod.quintoandar.com.br/house-listing-search/v2/search/list"
PHOTOS = ORIGIN + "/img/med/"
CONTEXT = {"rent": "RENT", "buy": "SALE"}
PAGE = {"rent": "alugar", "buy": "comprar"}
KINDS_ASKED = {"flats": ["Apartamento", "StudioOuKitchenette"], "houses": ["Casa", "CasaCondominio"]}
# type: ours, and filters.json's objectType tag
KINDS = {
    "Apartamento": ("flat", "apartment"),
    "StudioOuKitchenette": ("flat", "apartment"),
    "Casa": ("house", "house"),
    "CasaCondominio": ("house", "house"),
}
FIELDS = [
    "id", "type", "area", "bedrooms", "bathrooms", "parkingSpaces", "rent", "totalCost", "iptuPlusCondominium",
    "salePrice", "address", "neighbourhood", "regionName", "city", "location", "coverImage", "forRent", "forSale",
    "isPrimaryMarket", "isFurnished",
]
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) "
        "Version/18.1 Safari/605.1.15"
    ),
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "pt-BR,pt;q=0.9",
}
POST = {"Origin": ORIGIN, "Referer": ORIGIN + "/"}
SQFT_PER_M2 = 10.7639
_PHOTO = re.compile(r"^[\w\-.%]+\.(?:jpe?g|png|webp)$", re.I)


# One answer


def hits(data: Any) -> tuple[list[dict[str, Any]], int]:
    """(the page's homes, how many the search found)."""
    outer = data.get("hits") if isinstance(data, dict) else None
    if not isinstance(outer, dict) or not isinstance(outer.get("hits"), list):
        raise SourceError("QuintoAndar's answer has no hits")
    found = [h["_source"] for h in outer["hits"] if isinstance(h, dict) and isinstance(h.get("_source"), dict)]
    total = outer.get("total", {}).get("value") if isinstance(outer.get("total"), dict) else None
    return found, total if isinstance(total, int) and not isinstance(total, bool) and total >= 0 else len(found)


# One home


def _figure(v: Any) -> float | None:
    """A positive number ("0" and 0 are None)."""
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return None
    f = float(v)
    return f if math.isfinite(f) and f > 0 else None


def _count(v: Any) -> float | None:
    return float(v) if isinstance(v, int) and not isinstance(v, bool) and 0 < v <= 50 else None


def _text(v: Any) -> str | None:
    return " ".join(v.split()) if isinstance(v, str) and v.strip() else None


def photo(name: Any) -> str | None:
    """The cover photo at the size the website's list uses, when its name is a plain file name."""
    return PHOTOS + name if isinstance(name, str) and _PHOTO.match(name) else None


def to_listing(home: dict[str, Any], channel: str, region: RegionConfig) -> Listing | None:
    """One home, or None without a point or not offered on the channel asked for."""
    hid = home.get("id")
    if not isinstance(hid, int) or isinstance(hid, bool) or hid <= 0:
        return None
    rent = channel == "rent"
    if home.get("forRent" if rent else "forSale") is not True:
        return None
    loc = home.get("location") if isinstance(home.get("location"), dict) else {}
    lat, lon = loc.get("lat"), loc.get("lon")
    if not all(isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) for v in (lat, lon)):
        return None
    if (lat == 0 and lon == 0) or not (-90 <= lat <= 90 and -180 <= lon <= 180):
        return None
    amount = _figure(home.get("rent" if rent else "salePrice"))
    ours, tag = KINDS.get(home.get("type") or "", ("other", None))
    m2 = _figure(home.get("area"))
    parking = _count(home.get("parkingSpaces"))
    new = home.get("isPrimaryMarket") is True and not rent
    street, neighbourhood, city = _text(home.get("address")), _text(home.get("neighbourhood")), _text(home.get("city"))
    tags = [t for t in (tag, "parking" if parking else None, "newHome" if new else None) if t]
    return Listing(
        id=f"quintoandar:{hid}",
        lat=float(lat),
        lon=float(lon),
        url=f"{ORIGIN}/imovel/{hid}/{PAGE[channel]}",
        source="quintoandar",
        price=amount,
        currency=region.currency if amount is not None else None,
        pricePeriod="month" if rent and amount is not None else None,
        beds=_count(home.get("bedrooms")),
        baths=_count(home.get("bathrooms")),
        type=ours,
        address=", ".join(p for p in dict.fromkeys((street, neighbourhood)) if p) or None,
        sqft=round(m2 * SQFT_PER_M2) if m2 else None,
        m2=m2,
        status="Price on request" if amount is None else None,
        photo=photo(home.get("coverImage")),
        parking=parking,
        tags=tags or None,
        extra={
            k: v
            for k, v in {
                "kind": _text(home.get("type")),
                # the month's total as QuintoAndar shows it: rent, condominium fee, IPTU and fire insurance
                "totalCost": _figure(home.get("totalCost")) if rent else None,
                # condominium fee and IPTU (property tax) together, a month
                "fees": _figure(home.get("iptuPlusCondominium")),
                "furnished": True if home.get("isFurnished") is True and rent else None,
                "place": ", ".join(p for p in dict.fromkeys((neighbourhood, city)) if p) or None,
            }.items()
            if v is not None
        }
        or None,
    )


# The adapter


class QuintoAndarAdapter(Chained):
    name = "quintoandar"
    label = "QuintoAndar"
    country = "br"
    impersonate = "safari"
    headers = HEADERS
    attribution = {"text": "Listings via QuintoAndar", "url": ORIGIN}

    def body(self, channel: str, bbox: BBox, filters: Filters, offset: int = 0) -> dict[str, Any]:
        """The map's search for the box: the channel, the kinds of home, newest first, the page."""
        west, south, east, north = bbox
        return {
            "context": {"mapShowing": True, "listShowing": True, "numPhotos": 1, "isSSR": False},
            "filters": {
                "businessContext": CONTEXT[channel],
                "blocklist": [],
                "selectedHouses": [],
                "location": {
                    "coordinate": {"lat": (north + south) / 2, "lng": (east + west) / 2},
                    "viewport": {"east": east, "north": north, "south": south, "west": west},
                    "neighborhoods": [],
                    "countryCode": "BR",
                },
                "priceRange": [],
                "specialConditions": [],
                "excludedSpecialConditions": [],
                "houseSpecs": {
                    "area": {"range": {}},
                    "houseTypes": KINDS_ASKED.get(filters.type or "", []),
                    "amenities": [],
                    "installations": [],
                    "bathrooms": {"range": {}},
                    "bedrooms": {"range": {}},
                    "parkingSpace": {"range": {}},
                    "suites": {"range": {}},
                },
                "availability": "ANY",
                "occupancy": "ANY",
                "partnerIds": [],
                "categories": [],
            },
            "sorting": {"criteria": "MOST_RECENT", "order": "DESC"},
            "pagination": {"pageSize": self.size(), "offset": offset},
            "slug": "",
            "fields": FIELDS,
            "locationDescriptions": [],
            "topics": [],
        }

    def size(self) -> int:
        return max(1, min(100, self.s.quintoandar_page_size))

    async def pages(self, channel: str, bbox: BBox, filters: Filters) -> tuple[list[dict[str, Any]], int]:
        """The search's homes, page after page, at most `quintoandar_max_pages`: (homes, how many it found)."""
        found: dict[int, dict[str, Any]] = {}
        total, page = 0, 0
        size = self.size()
        cap = max(1, self.s.quintoandar_max_pages)
        if self.chain is not None and self.last_via:
            cap = self.chain.page_cap(self.last_via, cap)
        while page < cap:
            if page:
                await self.pause()
            items, total = hits(self.json(await self.fetch(SEARCH, self.body(channel, bbox, filters, page * size), POST)))
            page += 1
            before = len(found)
            for h in items:
                if isinstance(h.get("id"), int):
                    found.setdefault(h["id"], h)
            if len(found) >= total or len(found) == before or len(items) < size:
                break
        return list(found.values()), total

    async def search(self, channel: str, ring: Ring, bbox: BBox, filters: Filters, region: RegionConfig) -> tuple[list[Listing], bool]:
        if channel not in CONTEXT:
            return [], False
        found, total = await self.pages(channel, bbox, filters)
        inside = prep(Polygon(ring))
        homes = [h for x in found if (h := to_listing(x, channel, region)) is not None and inside.covers(Point(h.lon, h.lat))]
        return homes, total > len(found)


def create(client: httpx.AsyncClient, s: Settings) -> QuintoAndarAdapter:
    return QuintoAndarAdapter(client, s)
