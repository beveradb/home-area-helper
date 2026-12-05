"""RentCast's listings API (https://developers.rentcast.io), with our own key.

`GET /v1/listings/sale` and `/v1/listings/rental/long-term` take a centre and a radius in
miles, so a cell is asked for as the circle around it; the service trims to the polygon.
RentCast gives no listing page and no photo: `url` is a web search for the address.

Without `RENTCAST_KEY` the adapter is not built at all. The key travels only in the
`X-Api-Key` header and is never put in a log line or an exception. Agent names, phones and
emails in the answer are dropped; only the office and builder names are kept.
"""

from __future__ import annotations

import json
import logging
import math
from typing import Any
from urllib.parse import quote_plus

import httpx

from ..config import RegionConfig, Settings
from ..models import Filters, Listing
from .base import BBox, Blocked, Ring, SourceError
from .realtor import radius_miles

log = logging.getLogger("hah_listings")

API = "https://api.rentcast.io/v1"
SALE_URL = API + "/listings/sale"
RENT_URL = API + "/listings/rental/long-term"
LIMIT = 500  # the most the API returns for one request
USER_AGENT = "hah-listings/0.2 (+https://homearea.info)"
SEARCH_URL = "https://www.google.com/search?q="

TYPES = {
    "Single Family": "house",
    "Condo": "flat",
    "Apartment": "flat",
    "Townhouse": "townhouse",
    "Land": "land",
    "Manufactured": "other",
    "Multi-Family": "other",
}


def _range(low: float | None, high: float | None) -> str | None:
    """`min:max`, inclusive, with `*` for an open end (RentCast's range syntax)."""
    if low is None and high is None:
        return None
    return f"{'*' if low is None else math.floor(low)}:{'*' if high is None else math.ceil(high)}"


def _number(v: Any) -> float | None:
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def _positive(v: Any) -> float | None:
    n = _number(v)
    return n if n is not None and n > 0 else None


def _text(v: Any) -> str | None:
    return v.strip() if isinstance(v, str) and v.strip() else None


def _obj(v: Any) -> dict[str, Any]:
    return v if isinstance(v, dict) else {}


class RentCastAdapter:
    name = "rentcast"
    attribution = {"text": "Listings via RentCast", "url": "https://www.rentcast.io"}

    def __init__(self, client: httpx.AsyncClient, s: Settings, key: str):
        self.client = client
        self.s = s
        self._headers = {"X-Api-Key": key, "Accept": "application/json", "User-Agent": USER_AGENT}

    def __repr__(self) -> str:
        return "RentCastAdapter()"

    @staticmethod
    def build_params(bbox: BBox, filters: Filters) -> dict[str, str]:
        west, south, east, north = bbox
        params = {
            "latitude": f"{round((south + north) / 2, 6):g}",
            "longitude": f"{round((west + east) / 2, 6):g}",
            "radius": f"{radius_miles(bbox):g}",
            "status": "Active",
            "limit": str(LIMIT),
            "offset": "0",
        }
        price, beds = _range(filters.minPrice, filters.maxPrice), _range(filters.minBeds, filters.maxBeds)
        if price:
            params["price"] = price
        if beds:
            params["bedrooms"] = beds
        return params

    async def fetch(self, url: str, params: dict[str, str]) -> str:
        """The response body. 429 is Blocked; a refused key and everything else is SourceError."""
        try:
            response = await self.client.get(url, params=params, headers=self._headers, timeout=self.s.upstream_timeout_s)
        except httpx.HTTPError as exc:
            # The exception's own text is left out: only its type is safe to repeat.
            raise SourceError(f"rentcast request failed: {type(exc).__name__}") from None
        status = response.status_code
        if status == 429:
            raise Blocked("rentcast answered HTTP 429")
        if status in (401, 403):
            # Our fault, not a block: a wrong or restricted key, or a billing problem.
            log.error("rentcast refused the API key (HTTP %d): check RENTCAST_KEY and the account's billing", status)
            raise SourceError(f"rentcast refused the API key (HTTP {status})")
        if status == 404:
            return "[]"  # RentCast answers 404 when nothing matches
        if status != 200:
            raise SourceError(f"rentcast answered HTTP {status}")
        return response.text

    async def raw(self, channel: str, ring: Ring, bbox: BBox, filters: Filters, region: RegionConfig) -> str:
        return await self.fetch(RENT_URL if channel == "rent" else SALE_URL, self.build_params(bbox, filters))

    def parse(self, channel: str, body: str, region: RegionConfig) -> tuple[list[Listing], bool]:
        try:
            data = json.loads(body)
        except ValueError:
            raise Blocked("rentcast answered with something that is not JSON") from None
        if not isinstance(data, list):
            raise SourceError("rentcast answered with an unexpected shape")
        listings = []
        for raw in data:
            listing = self._listing(raw, channel, region) if isinstance(raw, dict) else None
            if listing is not None:
                listings.append(listing)
        return listings, len(data) >= LIMIT

    async def search(
        self, channel: str, ring: Ring, bbox: BBox, filters: Filters, region: RegionConfig
    ) -> tuple[list[Listing], bool]:
        return self.parse(channel, await self.raw(channel, ring, bbox, filters, region), region)

    @staticmethod
    def _listing(home: dict[str, Any], channel: str, region: RegionConfig) -> Listing | None:
        lat, lon = _number(home.get("latitude")), _number(home.get("longitude"))
        pid, formatted = _text(home.get("id")), _text(home.get("formattedAddress"))
        if lat is None or lon is None or pid is None or formatted is None:
            return None
        price = _positive(home.get("price"))
        line1, line2 = _text(home.get("addressLine1")), _text(home.get("addressLine2"))
        year = _positive(home.get("yearBuilt"))
        days = _number(home.get("daysOnMarket"))
        listed = _text(home.get("listedDate"))
        builder = _obj(home.get("builder"))
        extra = {
            "city": _text(home.get("city")),
            "state": _text(home.get("state")),
            "zip": _text(home.get("zipCode")),
            "county": _text(home.get("county")),
            "hoa": _positive(_obj(home.get("hoa")).get("fee")),
            "listingType": _text(home.get("listingType")),
            "listedDate": listed[:10] if listed else None,
            "mlsName": _text(home.get("mlsName")),
            "mlsNumber": _text(home.get("mlsNumber")),
            # Names of businesses only. The agent, and every phone, email and website, is left out.
            "office": _text(_obj(home.get("listingOffice")).get("name")),
            "builder": _text(builder.get("name")),
            "development": _text(builder.get("development")),
        }
        extra = {k: v for k, v in extra.items() if v is not None}
        return Listing(
            id=f"rentcast:{pid}",
            lat=lat,
            lon=lon,
            url=SEARCH_URL + quote_plus(formatted),
            source="rentcast",
            price=price,
            currency=region.currency if price is not None else None,
            pricePeriod="month" if channel == "rent" and price is not None else None,
            beds=_number(home.get("bedrooms")),
            baths=_number(home.get("bathrooms")),
            type=TYPES.get(home.get("propertyType")) if isinstance(home.get("propertyType"), str) else None,
            address=(f"{line1} {line2}" if line2 else line1) if line1 else formatted,
            sqft=_positive(home.get("squareFootage")),
            lotSqft=_positive(home.get("lotSize")),
            yearBuilt=int(year) if year is not None else None,
            daysOnMarket=int(days) if days is not None and days >= 0 else None,
            status=_text(home.get("status")),
            hoa=_number(_obj(home.get("hoa")).get("fee")),
            tags=sorted(
                {t for t in (TYPE_TAGS.get(home.get("propertyType")) if isinstance(home.get("propertyType"), str) else None,
                             "newHome" if home.get("listingType") == "New Construction" else None) if t}
            ) or None,
            extra=extra or None,
        )


# `propertyType` in filters.json's words
TYPE_TAGS = {"Single Family": "house", "Condo": "condo", "Townhouse": "townhouse", "Manufactured": "manufactured",
             "Multi-Family": "multiFamily", "Apartment": "apartment", "Land": "land"}


def create(client: httpx.AsyncClient, s: Settings) -> RentCastAdapter | None:
    """None without `RENTCAST_KEY`: the source is then not built and not shown in /healthz."""
    key = (s.rentcast_key or "").strip()
    return RentCastAdapter(client, s, key) if key else None
