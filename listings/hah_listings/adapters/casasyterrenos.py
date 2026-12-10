"""Casas y Terrenos (casasyterrenos.com), Mexico: homes to rent and for sale, by its website's map search.

`POST https://www.casasyterrenos.com/api/search` with `{"filters", "searchObject", "searchConfig"}` as JSON, as
the website's search sends it (its Next.js bundle, read 2026-12-09; Meilisearch behind it):
- `searchObject` is the map's box: `searchBox` [north, east, south, west], `searchCenter` {latitude, longitude}
  and `searchWidth`, the box's height in metres (the website's own measure: from its north-east corner to its
  south-east one). With `searchConfig.isSearchArea` true ("en esta área") no state or municipality is needed.
- `filters.transactionType` "renta" or "venta", `propertyType` ["Casa", "Departamento"], `fromPrice`/`toPrice`.
- `searchConfig` `{"page": 0, "hitsPerPage": 240, "isMap": true, "sortMode": "map"}`: the map's own search,
  the homes nearest the box's middle first (`_geoDistance`, metres), 240 a page.

The answer is `{"estimatedTotalHits", "totalHits", "nbPages", "hits": [...]}`; each hit has its `id`, `type`
(Casa, Departamento), `priceRent`/`priceSale` and `currency` (MXN, a few USD), `rooms` (bedrooms),
`bathrooms`, `parkingLots`, `construction` (floor area, m²) and `surface` (plot, m²), `neighborhood`,
`municipality`, `state`, its point (`_geo`, strings), `slugs` (its page for each channel), `photoPreview` and
`lastUpdate`. A few homes come back up to ~200 m outside the box; homes outside the ring are dropped. Hits
also carry the agent's name, email and phone, which are not read.

Coverage (2026-12-09, boxes of about 4 by 5 km, flats and houses): central Mexico City 869 for sale and 304
to rent; central Guadalajara 2,075 and 790; central Monterrey 37 and 59. Strongest in Jalisco; thin in
Monterrey, so it is Mexico's second source, after Inmuebles24.

Terms: Casas y Terrenos' terms (www.casasyterrenos.com/terminos-y-condiciones, read 2026-12-09) forbid using
"programas, dispositivos, scripts, robots ... (incluyendo crawlers ...) para plagiar (scrape) los Servicios",
and getting round its security or usage limits. It has no robots.txt (404). It answered plain requests from
the Mac (no bot check, 2026-12-09). Andrew's rule (2026-12-08): getting round a block is a yes if it can't
harm the service and our limits stay low and strict (`budget_casasyterrenos`, `pace_casasyterrenos_s`).
Transports: `transports_casasyterrenos` (direct, then a Mexican residential IP).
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

ORIGIN = "https://www.casasyterrenos.com"
SEARCH = ORIGIN + "/api/search"
CHANNEL = {"rent": "renta", "buy": "venta"}
KINDS_ASKED = {"flats": ["Departamento"], "houses": ["Casa"]}
ALL_KINDS = ["Casa", "Departamento"]
# type: ours, and filters.json's objectType tag
KINDS = {"Casa": ("house", "house"), "Departamento": ("flat", "apartment")}
# Casas y Terrenos' own photo hosts; photos on agents' own hosts are left out
PHOTOS = ("https://cyt-media.s3.amazonaws.com/", "https://cyt-media.s3-us-west-2.amazonaws.com/", "https://cdn.casasyterrenos.com/")
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) "
        "Version/18.1 Safari/605.1.15"
    ),
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "es-MX,es;q=0.9",
}
POST = {"Origin": ORIGIN, "Referer": ORIGIN + "/"}
SQFT_PER_M2 = 10.7639
EARTH_M = 6378137
_PAGE = re.compile(r"^/propiedad/[\w\-]+-(\d{4,12})$")
_PHOTO = re.compile(r"^[\w\-./%]+\.(?:jpe?g|png|webp)$", re.I)


# The area


def width_m(north: float, east: float, south: float) -> float:
    """The box's height in metres, as the website measures its `searchWidth` (haversine, north-east to south-east)."""
    d = math.radians(south - north)
    a = math.sin(d / 2) ** 2
    return EARTH_M * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def search_object(bbox: BBox) -> dict[str, Any]:
    west, south, east, north = bbox
    return {
        "searchBox": [north, east, south, west],
        "searchWidth": width_m(north, east, south),
        "searchCenter": {"latitude": (north + south) / 2, "longitude": (east + west) / 2},
    }


# One answer


def hits(data: Any) -> tuple[list[dict[str, Any]], int]:
    """(the page's homes, how many the search found)."""
    if not isinstance(data, dict) or not isinstance(data.get("hits"), list):
        raise SourceError("Casas y Terrenos' answer has no hits")
    found = [h for h in data["hits"] if isinstance(h, dict)]
    total = data.get("totalHits", data.get("estimatedTotalHits"))
    return found, total if isinstance(total, int) and not isinstance(total, bool) and total >= 0 else len(found)


# One home


def _figure(v: Any) -> float | None:
    """A positive number, from a number or a numeric string ("20.6677515", "0" is None)."""
    if isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        f = float(v)
    elif isinstance(v, str):
        try:
            f = float(v.strip())
        except ValueError:
            return None
    else:
        return None
    return f if math.isfinite(f) and f > 0 else None


def _coordinate(v: Any) -> float | None:
    try:
        f = float(v) if isinstance(v, (str, int, float)) and not isinstance(v, bool) else None
    except ValueError:
        return None
    return f if f is not None and math.isfinite(f) else None


def _text(v: Any) -> str | None:
    return " ".join(v.split()) if isinstance(v, str) and v.strip() else None


def _name(v: Any) -> str | None:
    """A place's name as people write it: "roma norte" and "REAL" are written "Roma Norte" and "Real"."""
    t = _text(v)
    return t.title() if t and (t.islower() or t.isupper()) else t


def page(hit: dict[str, Any], channel: str) -> str | None:
    """The home's page for this channel (else its canonical one), when it is one of the site's own."""
    slugs = hit.get("slugs") if isinstance(hit.get("slugs"), dict) else {}
    for slug in (slugs.get(CHANNEL[channel]), slugs.get("canonical"), hit.get("canonical")):
        if isinstance(slug, str):
            m = _PAGE.match(slug)
            if m and m.group(1) == str(hit.get("id")):
                return ORIGIN + slug
    return None


def _photo(url: Any) -> str | None:
    if not isinstance(url, str):
        return None
    for host in PHOTOS:
        if url.startswith(host) and _PHOTO.match(url[len(host):]):
            return url
    return None


def to_listing(hit: dict[str, Any], channel: str, region: RegionConfig) -> Listing | None:
    """One home, or None without a point, a page or the channel asked for."""
    hid = hit.get("id")
    if not isinstance(hid, int) or isinstance(hid, bool) or hid <= 0:
        return None
    if hit.get("isRent" if channel == "rent" else "isSale") is False:
        return None
    geo = hit.get("_geo") if isinstance(hit.get("_geo"), dict) else {}
    lat, lon = _coordinate(geo.get("lat")), _coordinate(geo.get("lng"))
    if lat is None or lon is None or (lat == 0 and lon == 0) or not (-90 <= lat <= 90 and -180 <= lon <= 180):
        return None
    url = page(hit, channel)
    if url is None:
        return None
    rent = channel == "rent"
    amount = _figure(hit.get("priceRent" if rent else "priceSale"))
    currency = (_text(hit.get("currency")) or region.currency).upper()
    other_money = None
    if amount is not None and currency != region.currency:
        other_money, amount = f"{currency} {amount:,.0f}", None  # a price in dollars, as the advert gives it
    ours, tag = KINDS.get(hit.get("type") or "", ("other", None))
    m2, plot = _figure(hit.get("construction")), _figure(hit.get("surface"))
    beds = hit.get("rooms")
    neighbourhood, municipality = _name(hit.get("neighborhood")), _text(hit.get("municipality"))
    return Listing(
        id=f"casasyterrenos:{hid}",
        lat=lat,
        lon=lon,
        url=url,
        source="casasyterrenos",
        price=amount,
        currency=region.currency if amount is not None else None,
        pricePeriod="month" if rent and amount is not None else None,
        beds=float(beds) if isinstance(beds, int) and not isinstance(beds, bool) and 0 < beds <= 50 else None,
        baths=_figure(hit.get("bathrooms")),
        type=ours,
        address=", ".join(p for p in dict.fromkeys((neighbourhood, municipality)) if p) or None,
        sqft=round(m2 * SQFT_PER_M2) if m2 else None,
        m2=m2,
        lotSqft=round(plot * SQFT_PER_M2) if plot and ours == "house" else None,
        status="Price on request" if amount is None and other_money is None else None,
        photo=_photo(hit.get("photoPreview")),
        parking=_figure(hit.get("parkingLots")),
        tags=[tag] if tag else None,
        extra={
            k: v
            for k, v in {
                "kind": _text(hit.get("type")),
                "price": other_money,
                "plotM2": plot if ours == "house" else None,
                "development": True if hit.get("isPrototype") is True else None,  # a model home in a new development
                "updated": _text(hit.get("lastUpdate"))[:10] if _text(hit.get("lastUpdate")) else None,
                "place": ", ".join(p for p in dict.fromkeys((neighbourhood, municipality, _text(hit.get("state")))) if p) or None,
            }.items()
            if v is not None
        }
        or None,
    )


# The adapter


class CasasYTerrenosAdapter(Chained):
    name = "casasyterrenos"
    label = "Casas y Terrenos"
    country = "mx"
    impersonate = "safari"
    headers = HEADERS
    attribution = {"text": "Listings via Casas y Terrenos", "url": ORIGIN}

    def body(self, channel: str, bbox: BBox, filters: Filters, page: int = 0) -> dict[str, Any]:
        """The map's search for the box: the channel, the kinds of home, the price, the page (from 0)."""
        return {
            "filters": {
                "propertyType": KINDS_ASKED.get(filters.type or "", ALL_KINDS),
                "transactionType": CHANNEL[channel],
                "onlyNewDevelopments": False,
                "municipality": "",
                "state": "",
                "neighborhood": "",
                "rooms": 0,
                "bathrooms": 0,
                "parkingLots": 0,
                "fromPrice": int(filters.minPrice) if filters.minPrice else 0,
                "toPrice": int(math.ceil(filters.maxPrice)) if filters.maxPrice else None,
                "orderBy": "",
                "amenities": [],
            },
            "searchObject": search_object(bbox),
            "searchConfig": {
                "page": page,
                "hitsPerPage": max(1, min(240, self.s.casasyterrenos_page_size)),
                "isMap": True,
                "sortMode": "map",
                "isSearchArea": True,
            },
        }

    async def pages(self, channel: str, bbox: BBox, filters: Filters) -> tuple[list[dict[str, Any]], int]:
        """The search's homes, page after page, at most `casasyterrenos_max_pages`: (homes, how many it found)."""
        found: dict[int, dict[str, Any]] = {}
        total, page = 0, 0
        size = max(1, min(240, self.s.casasyterrenos_page_size))
        cap = max(1, self.s.casasyterrenos_max_pages)
        if self.chain is not None and self.last_via:
            cap = self.chain.page_cap(self.last_via, cap)
        while page < cap:
            if page:
                await self.pause()
            items, total = hits(self.json(await self.fetch(SEARCH, self.body(channel, bbox, filters, page), POST)))
            page += 1
            before = len(found)
            for h in items:
                if isinstance(h.get("id"), int):
                    found.setdefault(h["id"], h)
            if len(found) >= total or len(found) == before or len(items) < size:
                break
        return list(found.values()), total

    async def search(self, channel: str, ring: Ring, bbox: BBox, filters: Filters, region: RegionConfig) -> tuple[list[Listing], bool]:
        if channel not in CHANNEL:
            return [], False
        found, total = await self.pages(channel, bbox, filters)
        inside = prep(Polygon(ring))
        homes = [h for x in found if (h := to_listing(x, channel, region)) is not None and inside.covers(Point(h.lon, h.lat))]
        return homes, total > len(found)


def create(client: httpx.AsyncClient, s: Settings) -> CasasYTerrenosAdapter:
    return CasasYTerrenosAdapter(client, s)
