"""ZAP Imóveis (zapimoveis.com.br), Brazil: homes to rent and for sale, by Grupo OLX's search API for a box.

`GET https://glue-api.zapimoveis.com.br/v2/listings?business=RENTAL|SALE&portal=ZAP&viewport=<east>,<north>|<west>,<south>
&size=24&from=<offset>&includeFields=...` with `x-domain: .zapimoveis.com.br` (the API behind ZAP's and VivaReal's
websites, which share their adverts: glue-api.vivareal.com answered the same ids, 2026-12-10). The kinds of home
are asked for as the website does, all four parameters together (`usageTypes`, `unitTypes`, `unitSubTypes`,
`unitTypesV3`: flats and houses; any one alone is ignored and offices come back). A page holds at most 24 homes
("Size is above acceptable limit" above that). Photos (`medias`) are not asked for: they were 90% of an answer
(172 kB of 24 homes with them, 30 kB without).

The answer is `{"search": {"totalCount", "result": {"listings": [{"listing": {...}}]}}}`; each listing has its
`id` (digits), `unitTypes` (APARTMENT, HOME, ...), `pricingInfos` (per `businessType`: `price`, `monthlyCondoFee`,
`yearlyIptu`, `rentalInfo.monthlyRentalTotalPrice`), `address` (street, number, neighbourhood, city, and `point`
{lat, lon}; an approximate point has `approximateLat` instead, and such homes are left out), `usableAreas`,
`bedrooms`, `bathrooms`, `parkingSpaces` (each a list), `createdAt`. Its page is
www.zapimoveis.com.br/imovel/id-<id>/, which the site sends on to the home's long address (checked 2026-12-10).

Coverage (2026-12-10, central São Paulo, -46.67 to -46.63, -23.57 to -23.54): 9,001 flats and houses to rent and
35,594 flats for sale found for the box (ZAP counts each advertiser's advert, so one home can appear twice).
Every point returned was inside the box.

Terms: the Mac is refused (403, Cloudflare "Attention Required", 2026-12-08); a Brazilian residential IP
(ProxyEmpire) is answered 200. Andrew's rule (2026-12-08): getting round a block is a yes if it can't harm the
service and our limits stay low and strict (`budget_zapimoveis`, `pace_zapimoveis_s`). Transports:
`transports_zapimoveis` (a Brazilian residential IP only). Price and bedroom filters are not sent (not confirmed);
the service applies them.
"""

from __future__ import annotations

import math
from typing import Any
from urllib.parse import urlencode

import httpx
from shapely.geometry import Point, Polygon
from shapely.prepared import prep

from ..config import RegionConfig, Settings
from ..models import Filters, Listing
from .base import BBox, Ring, SourceError
from .chained import Chained

ORIGIN = "https://www.zapimoveis.com.br"
SEARCH = "https://glue-api.zapimoveis.com.br/v2/listings"
BUSINESS = {"rent": "RENTAL", "buy": "SALE"}
PAGE_SIZE = 24
# flats and houses, as the website asks for them (2026-12-10)
KIND_PARAMS = {
    "usageTypes": "RESIDENTIAL,RESIDENTIAL",
    "unitTypes": "APARTMENT,HOME",
    "unitSubTypes": "UnitSubType_NONE,DUPLEX,LOFT,STUDIO,TRIPLEX|UnitSubType_NONE,SINGLE_STOREY_HOUSE,VILLAGE_HOUSE,KITNET",
    "unitTypesV3": "APARTMENT,HOME",
}
INCLUDE = (
    "search(result(listings(listing(id,unitTypes,unitSubTypes,usageTypes,pricingInfos,address,usableAreas,"
    "bedrooms,bathrooms,parkingSpaces,createdAt))),totalCount)"
)
# unitTypes: ours, and filters.json's objectType tag
KINDS = {
    "APARTMENT": ("flat", "apartment"),
    "PENTHOUSE": ("flat", "apartment"),
    "FLAT": ("flat", "apartment"),
    "KITNET": ("flat", "apartment"),
    "HOME": ("house", "house"),
    "CONDOMINIUM": ("house", "house"),
    "TWO_STORY_HOUSE": ("house", "house"),
    "VILLAGE_HOUSE": ("house", "house"),
}
HEADERS = {
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "pt-BR,pt;q=0.9",
    "x-domain": ".zapimoveis.com.br",
    "Origin": ORIGIN,
    "Referer": ORIGIN + "/",
}
SQFT_PER_M2 = 10.7639


def url(channel: str, bbox: BBox, offset: int = 0) -> str:
    west, south, east, north = bbox
    q = {
        "business": BUSINESS[channel],
        "categoryPage": "RESULT",
        "listingType": "USED",
        "portal": "ZAP",
        **KIND_PARAMS,
        "size": PAGE_SIZE,
        "from": offset,
        "viewport": f"{east:.6f},{north:.6f}|{west:.6f},{south:.6f}",
        "includeFields": INCLUDE,
    }
    return SEARCH + "?" + urlencode(q, safe=",()|")


# One answer


def listings(data: Any) -> tuple[list[dict[str, Any]], int]:
    """(the page's listings, how many the search found)."""
    search = data.get("search") if isinstance(data, dict) else None
    result = search.get("result") if isinstance(search, dict) else None
    items = result.get("listings") if isinstance(result, dict) else None
    if not isinstance(items, list):
        raise SourceError("ZAP Imóveis' answer has no listings")
    found = [x["listing"] for x in items if isinstance(x, dict) and isinstance(x.get("listing"), dict)]
    total = search.get("totalCount")
    return found, total if isinstance(total, int) and not isinstance(total, bool) and total >= 0 else len(found)


# One home


def _figure(v: Any) -> float | None:
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return None
    f = float(v)
    return f if math.isfinite(f) and f > 0 else None


def _first(v: Any) -> Any:
    return v[0] if isinstance(v, list) and v else None


def _count(v: Any) -> float | None:
    n = _first(v)
    return float(n) if isinstance(n, int) and not isinstance(n, bool) and 0 < n <= 50 else None


def _text(v: Any) -> str | None:
    return " ".join(v.split()) if isinstance(v, str) and v.strip() else None


def pricing(listing: dict[str, Any], channel: str) -> dict[str, Any] | None:
    """The listing's prices for this channel, or None when it isn't offered on it."""
    for p in listing.get("pricingInfos") or ():
        if isinstance(p, dict) and p.get("businessType") == BUSINESS[channel]:
            return p
    return None


def to_listing(listing: dict[str, Any], channel: str, region: RegionConfig) -> Listing | None:
    """One home, or None without an exact point, an id or the channel asked for."""
    lid = listing.get("id")
    if not isinstance(lid, str) or not lid.isdigit():
        return None
    p = pricing(listing, channel)
    if p is None:
        return None
    address = listing.get("address") if isinstance(listing.get("address"), dict) else {}
    point = address.get("point") if isinstance(address.get("point"), dict) else {}
    lat, lon = point.get("lat"), point.get("lon")
    if not all(isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) for v in (lat, lon)):
        return None  # an approximate point (approximateLat, a radius) or none
    if (lat == 0 and lon == 0) or not (-90 <= lat <= 90 and -180 <= lon <= 180):
        return None
    rent = channel == "rent"
    amount = _figure(p.get("price"))
    kind = _first(listing.get("unitTypes"))
    ours, tag = KINDS.get(kind or "", ("other", None))
    m2 = _figure(_first(listing.get("usableAreas")))
    parking = _count(listing.get("parkingSpaces"))
    condo = _figure(p.get("monthlyCondoFee"))
    rental = p.get("rentalInfo") if isinstance(p.get("rentalInfo"), dict) else {}
    street = _text(address.get("street"))
    number = _text(address.get("streetNumber"))
    neighbourhood, city = _text(address.get("neighborhood")), _text(address.get("city"))
    created = _text(listing.get("createdAt"))
    tags = [t for t in (tag, "parking" if parking else None) if t]
    return Listing(
        id=f"zapimoveis:{lid}",
        lat=float(lat),
        lon=float(lon),
        url=f"{ORIGIN}/imovel/id-{lid}/",
        source="zapimoveis",
        price=amount,
        currency=region.currency if amount is not None else None,
        pricePeriod="month" if rent and amount is not None else None,
        beds=_count(listing.get("bedrooms")),
        baths=_count(listing.get("bathrooms")),
        type=ours,
        address=", ".join(x for x in (f"{street}, {number}" if street and number else street, neighbourhood) if x) or None,
        sqft=round(m2 * SQFT_PER_M2) if m2 else None,
        m2=m2,
        status="Price on request" if amount is None else None,
        hoa=condo if not rent else None,
        parking=parking,
        tags=tags or None,
        extra={
            k: v
            for k, v in {
                "kind": kind if isinstance(kind, str) else None,
                # rent, condominium fee and IPTU, a month, as ZAP adds them up
                "totalCost": _figure(rental.get("monthlyRentalTotalPrice")) if rent else None,
                "condoFee": condo if rent else None,
                "iptuYear": _figure(p.get("yearlyIptu")),
                "listed": created[:10] if created else None,
                "place": ", ".join(x for x in dict.fromkeys((neighbourhood, city)) if x) or None,
            }.items()
            if v is not None
        }
        or None,
    )


# The adapter


class ZapImoveisAdapter(Chained):
    name = "zapimoveis"
    label = "ZAP Imóveis"
    country = "br"
    impersonate = "chrome"
    headers = HEADERS
    attribution = {"text": "Listings via ZAP Imóveis", "url": ORIGIN}

    async def pages(self, channel: str, bbox: BBox) -> tuple[list[dict[str, Any]], int]:
        """The search's listings, page after page, at most `zapimoveis_max_pages`: (listings, how many it found)."""
        found: dict[str, dict[str, Any]] = {}
        total, page = 0, 0
        cap = max(1, self.s.zapimoveis_max_pages)
        if self.chain is not None and self.last_via:
            cap = self.chain.page_cap(self.last_via, cap)
        while page < cap:
            if page:
                await self.pause()
            items, total = listings(self.json(await self.fetch(url(channel, bbox, page * PAGE_SIZE))))
            page += 1
            before = len(found)
            for x in items:
                if isinstance(x.get("id"), str):
                    found.setdefault(x["id"], x)
            if len(found) >= total or len(found) == before or len(items) < PAGE_SIZE:
                break
        return list(found.values()), total

    async def search(self, channel: str, ring: Ring, bbox: BBox, filters: Filters, region: RegionConfig) -> tuple[list[Listing], bool]:
        if channel not in BUSINESS:
            return [], False
        found, total = await self.pages(channel, bbox)
        inside = prep(Polygon(ring))
        homes = [h for x in found if (h := to_listing(x, channel, region)) is not None and inside.covers(Point(h.lon, h.lat))]
        return homes, total > len(found)


def create(client: httpx.AsyncClient, s: Settings) -> ZapImoveisAdapter:
    return ZapImoveisAdapter(client, s)
