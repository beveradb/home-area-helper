"""Redfin's own search endpoints, plain HTTP.

The fixed query parameters are the ones the site itself sends; the polygon is honoured only
with `market` set and (for sales) both `poly` and `user_poly`. See listings/README.md for
what was probed. Never try to pass a challenge: anything that looks like one is `Blocked`.
"""

from __future__ import annotations

import json
import re
from typing import Any
from urllib.parse import quote

import httpx

from ..catalogue import OTHER_TYPE, upstream
from ..config import RegionConfig, Settings
from ..models import Filters, Listing, Units
from ..tags import key_fact_tags, room_share, sash_tags, whole_house
from .base import BBox, Blocked, Ring, SourceError

ORIGIN = "https://www.redfin.com"
SALE_PATH = (
    "/stingray/api/gis?al=1&include_nearby_homes=true&market={market}&mpt=99&num_homes={cap}"
    "&ord=redfin-recommended-asc&page_number=1&sf=1,2,3,5,6,7&start=0&status=9&uipt=1,2,3,4,5,6,7,8"
    "{filters}&poly={ring}&user_poly={ring}"
)
RENT_PATH = (
    "/stingray/api/v1/search/rentals?al=1&includeKeyFacts=true&isRentals=true&market={market}&num_homes={cap}"
    "&uipt=1,2,3,4&v=8{filters}&poly={ring}"
)
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json",
    "Referer": ORIGIN + "/",
}
PREFIX = "{}&&"
PHOTO_HOST = "https://ssl.cdn-redfin.com"
# `photos` is a list of position ranges with a version, e.g. "0-53:0" or "0-9:B,10:A".
_FIRST_PHOTO_V0 = re.compile(r"^0(-\d+)?:0$")

# Sale homes: `uiPropertyType`. 1 house, 2 condo, 3 townhouse, 4 multi-family, 5 land,
# 6 other, 7 manufactured, 8 co-op.
SALE_TYPES = {1: "house", 2: "flat", 3: "townhouse", 4: "other", 5: "land", 6: "other", 7: "other", 8: "flat"}
# Rentals: `propertyType`. 6 house, 5 apartment, 3 condo, 13 townhouse, 4 multi-family, 8 land.
RENT_TYPES = {6: "house", 5: "flat", 3: "flat", 13: "townhouse", 4: "other", 8: "land", 2: "other"}
# The same codes in filters.json's words (its "types" choices).
SALE_TYPE_TAGS = {1: "house", 2: "condo", 3: "townhouse", 4: "multiFamily", 5: "land", 7: "manufactured", 8: "condo"}
RENT_TYPE_TAGS = {6: "house", 5: "apartment", 3: "condo", 13: "townhouse", 4: "multiFamily", 8: "land"}
RENT_FLAGS = {"isStudent": "student", "isIncomeRestricted": "incomeRestricted", "isSeniorLiving": "senior", "isMilitary": "military"}
_DAY = re.compile(r"^\d{4}-\d{2}-\d{2}")


def _num(v: float) -> str:
    return str(int(v)) if float(v) == int(v) else format(round(v, 6), "f").rstrip("0")


def encode_ring(ring: Ring) -> str:
    """`lon lat` pairs joined by commas, percent-encoded the way the site sends them."""
    return "%2C".join(f"{_num(lon)}%20{_num(lat)}" for lon, lat in ring)


def _filter_params(f: Filters, channel: str = "buy") -> tuple[str, str | None]:
    """The filter parameters, and the property types (`uipt`) when a filter narrows them."""
    # Names confirmed by a probe on 2026-11-30 (README): the beds ones are not min_beds/max_beds.
    pairs = (("min_price", f.minPrice), ("max_price", f.maxPrice), ("num_beds", f.minBeds), ("max_num_beds", f.maxBeds))
    out = "".join(f"&{name}={_num(value)}" for name, value in pairs if value is not None)
    params, _ = upstream("redfin", channel, f.more)
    uipt = None
    for name, value in params:
        if name == "uipt":
            uipt = value
        else:
            out += f"&{name}={quote(value, safe=',-')}"
    return out, uipt


def _tags(*parts: Any) -> list[str] | None:
    out: set[str] = set()
    for p in parts:
        if isinstance(p, str):
            out.add(p)
        elif p:
            out |= set(p)
    return sorted(out) or None


def _value(obj: Any, key: str) -> Any:
    """Redfin wraps many fields as {"value": x, "level": n}; absent values have no "value"."""
    field = obj.get(key)
    return field.get("value") if isinstance(field, dict) else None


def _number(v: Any) -> Any:
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) and v >= 0 else None


def _positive(v: Any) -> Any:
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) and v > 0 else None


def _compact(d: dict[str, Any]) -> dict[str, Any] | None:
    out = {k: v for k, v in d.items() if v not in (None, "", [], {})}
    return out or None


def _photo(home: dict[str, Any]) -> str | None:
    """The first photo's URL, built from the search response alone.

    Only the version-0 shape has been checked against the CDN, so only that one is emitted.
    """
    mls = _value(home, "mlsId")
    ranges = _value(home, "photos")
    source = home.get("dataSourceId")
    if not (isinstance(mls, str) and mls.isalnum() and len(mls) >= 3 and isinstance(ranges, str)):
        return None
    if not isinstance(source, int) or home.get("primaryPhotoDisplayLevel") != 1:
        return None
    if not _FIRST_PHOTO_V0.match(ranges.split(",")[0]):
        return None
    return f"{PHOTO_HOST}/photo/{source}/mbphoto/{mls[-3:]}/genMid.{mls}_0.jpg"


class RedfinAdapter:
    name = "redfin"
    attribution = {"text": "Listings via Redfin", "url": ORIGIN}

    def __init__(self, client: httpx.AsyncClient, s: Settings):
        self.client = client
        self.s = s

    def build_url(self, channel: str, ring: Ring, filters: Filters, region: RegionConfig) -> str:
        if not region.redfin_market:
            raise SourceError(f"region {region.id} has no Redfin market")
        template = RENT_PATH if channel == "rent" else SALE_PATH
        params, uipt = _filter_params(filters, channel)
        if uipt:
            template = re.sub(r"uipt=[\d,]+", f"uipt={uipt}", template)
        return region.redfin_origin + template.format(market=region.redfin_market, cap=self.s.source_cap, filters=params, ring=encode_ring(ring))

    async def fetch(self, url: str) -> str:
        """The response body. Raises Blocked on 403 or 429, SourceError on other failures."""
        try:
            response = await self.client.get(url, headers=HEADERS, timeout=self.s.upstream_timeout_s)
        except httpx.HTTPError as exc:
            raise SourceError(f"redfin request failed: {type(exc).__name__}") from exc
        if response.status_code in (403, 429):
            raise Blocked(f"redfin answered HTTP {response.status_code}")
        if response.status_code != 200:
            raise SourceError(f"redfin answered HTTP {response.status_code}")
        return response.text

    def parse(self, channel: str, body: str, region: RegionConfig) -> tuple[list[Listing], bool]:
        text = body.lstrip()
        if text.startswith(PREFIX):
            text = text[len(PREFIX):]
        try:
            data = json.loads(text)
        except ValueError as exc:
            raise Blocked("redfin answered with something that is not JSON") from exc
        if not isinstance(data, dict):
            raise SourceError("redfin answered with an unexpected shape")
        if data.get("resultCode", 0) != 0:
            raise SourceError(f"redfin resultCode {data.get('resultCode')}")
        payload = data.get("payload", data)
        homes = payload.get("homes") if isinstance(payload, dict) else None
        if not isinstance(homes, list):
            raise SourceError("redfin answer has no homes list")
        mapper = self._rent if channel == "rent" else self._sale
        listings = []
        for raw in homes:
            listing = mapper(raw, region) if isinstance(raw, dict) else None
            if listing is not None:
                listings.append(listing)
        return listings, len(homes) >= self.s.source_cap

    async def raw(self, channel: str, ring: Ring, bbox: BBox, filters: Filters, region: RegionConfig) -> str:
        """One request: the body as the source sent it."""
        return await self.fetch(self.build_url(channel, ring, filters, region))

    async def search(
        self, channel: str, ring: Ring, bbox: BBox, filters: Filters, region: RegionConfig
    ) -> tuple[list[Listing], bool]:
        return self.parse(channel, await self.raw(channel, ring, bbox, filters, region), region)

    @staticmethod
    def _sale(home: dict[str, Any], region: RegionConfig) -> Listing | None:
        position = _value(home, "latLong") or {}
        lat, lon = position.get("latitude"), position.get("longitude")
        path, pid = home.get("url"), home.get("propertyId")
        if lat is None or lon is None or not isinstance(path, str) or not path.startswith("/") or pid is None:
            return None
        price = _positive(_value(home, "price"))
        street, unit = _value(home, "streetLine"), _value(home, "unitNumber")
        return Listing(
            id=f"redfin:{pid}",
            lat=lat,
            lon=lon,
            url=region.redfin_origin + path,
            source="redfin",
            price=price,
            currency=region.currency if price is not None else None,
            beds=home.get("beds"),
            baths=home.get("baths"),
            type=SALE_TYPES.get(home.get("uiPropertyType")),
            address=(f"{street} {unit}" if unit and unit not in street else street) if street else None,
            sqft=_positive(_value(home, "sqFt")),
            lotSqft=_positive(_value(home, "lotSize")),
            yearBuilt=_positive(_value(home, "yearBuilt")),
            daysOnMarket=_value(home, "dom"),
            status=home.get("mlsStatus"),
            photo=_photo(home),
            remarks=home.get("listingRemarks") or None,
            hoa=_number(_value(home, "hoa")),
            stories=_positive(home.get("stories")),
            garage=_positive(home.get("skGarageSpaces")),
            parking=_positive(home.get("skParkingSpaces")),
            tags=_tags(
                SALE_TYPE_TAGS.get(home.get("uiPropertyType"), OTHER_TYPE),
                "garage" if _positive(home.get("skGarageSpaces")) else None,
                "newHome" if home.get("isNewConstruction") else None,
                sash_tags(home.get("sashes")),
                key_fact_tags(home.get("keyFacts")),
            ),
            extra=_compact(
                {
                    "city": home.get("city"),
                    "state": home.get("state"),
                    "zip": home.get("zip"),
                    "neighborhood": _value(home, "location"),
                    "hoa": _value(home, "hoa"),
                    "pricePerSqFt": _value(home, "pricePerSqFt"),
                    "stories": home.get("stories"),
                    "newConstruction": home.get("isNewConstruction") or None,
                    "tags": home.get("listingTags"),
                }
            ),
        )

    @staticmethod
    def _rent(home: dict[str, Any], region: RegionConfig) -> Listing | None:
        data, rental = home.get("homeData"), home.get("rentalExtension")
        if not isinstance(data, dict):
            return None
        rental = rental if isinstance(rental, dict) else {}
        address = data.get("addressInfo") or {}
        centre = (address.get("centroid") or {}).get("centroid") or {}
        lat, lon = centre.get("latitude"), centre.get("longitude")
        path, pid = data.get("url"), data.get("propertyId")
        if lat is None or lon is None or not isinstance(path, str) or not path.startswith("/") or pid is None:
            return None

        def span(key: str, positive: bool = False) -> tuple[Any, Any]:
            r = rental.get(key) or {}
            low, high = r.get("min"), r.get("max")
            if positive:
                low, high = _positive(low), _positive(high)
            return low, high

        min_price, max_price = span("rentPriceRange", positive=True)
        min_beds, max_beds = span("bedRange")
        min_baths, max_baths = span("bathRange")
        min_sqft, max_sqft = span("sqftRange", positive=True)
        price = min_price if min_price is not None else max_price
        street = address.get("formattedStreetLine") or None
        kind = data.get("propertyType")
        words = f"{rental.get('description') or ''} {rental.get('propertyName') or ''}"
        available = rental.get("dateAvailable")
        tags = _tags(
            RENT_TYPE_TAGS.get(kind, OTHER_TYPE),
            [tag for key, tag in RENT_FLAGS.items() if rental.get(key) is True],
            sash_tags(data.get("sashes")),
            key_fact_tags(home.get("keyFacts") or data.get("keyFacts")),
            "roomShare" if room_share(words) else None,
            "wholeHouse" if kind == 6 and "/apartment/" not in path and whole_house(street, words) else None,
        )
        units = Units(minPrice=min_price, maxPrice=max_price, minBeds=min_beds, maxBeds=max_beds)
        return Listing(
            id=f"redfin:{pid}",
            lat=lat,
            lon=lon,
            url=region.redfin_origin + path,
            source="redfin",
            price=price,
            currency=region.currency if price is not None else None,
            pricePeriod="month" if price is not None else None,
            beds=min_beds if min_beds == max_beds else None,
            baths=min_baths if min_baths == max_baths else None,
            type=RENT_TYPES.get(data.get("propertyType")),
            address=street,
            sqft=min_sqft if min_sqft == max_sqft else None,
            remarks=rental.get("description") or None,
            units=units if units.model_dump() else None,
            availableFrom=available[:10] if isinstance(available, str) and _DAY.match(available) else None,
            tags=tags,
            extra=_compact(
                {
                    "name": rental.get("propertyName"),
                    "city": address.get("city"),
                    "state": address.get("state"),
                    "zip": address.get("zip"),
                    "availableUnits": _positive(rental.get("numAvailableUnits")),
                    "dateAvailable": rental.get("dateAvailable"),
                    "minSqft": min_sqft if min_sqft != max_sqft else None,
                    "maxSqft": max_sqft if min_sqft != max_sqft else None,
                }
            ),
        )


def create(client: httpx.AsyncClient, s: Settings) -> RedfinAdapter:
    return RedfinAdapter(client, s)
