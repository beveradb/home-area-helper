"""Realtor.com's search endpoint (GraphQL), called directly with httpx.

The query has the shape the open-source HomeHarvest client (MIT) sends for a search around a
point: `home_search(query: {status, nearby: {coordinates, radius}, ...}, limit, offset)`.
HomeHarvest itself is not used: it brings pandas and numpy (about 140 MB installed, 45 MB
more memory once imported), makes a second request to look the location up, takes no
coordinates, and retries a 429 five times. Here: one request per cell, no retries, and the
query asks for no agent, broker or office fields at all.

The endpoint takes a centre and a radius, so a cell is asked for as the circle around it; the
service trims to the polygon. One request returns at most `PAGE` homes: when the source says
there are more, the cap flag is set. Never try to pass a challenge: 403, 429 or a body that is
not JSON is `Blocked`.
"""

from __future__ import annotations

import json
import math
import time
from datetime import datetime, timezone
from typing import Any, Callable

import httpx

from ..config import RegionConfig, Settings
from ..tags import room_share
from ..models import Filters, Listing, Units
from .base import BBox, Blocked, Ring, SourceError

ORIGIN = "https://www.realtor.com"
URL = ORIGIN + "/frontdoor/graphql"
OPERATION = "GetHomeSearch"
PAGE = 200  # the page size the site's own search uses
HEADERS = {
    "Content-Type": "application/json",
    "Accept": "application/json",
    "Origin": ORIGIN,
    "Referer": ORIGIN + "/",
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/131.0.0.0 Safari/537.36"
    ),
    "rdc-client-name": "RDC_WEB_SRP_FS_PAGE",
    "rdc-client-version": "3.0.2515",
}

# No `advertisers`, `branding` or `consumer_advertisers`: nothing about agents is asked for.
RESULT_FIELDS = """{
  count
  total
  results {
    property_id
    listing_id
    href
    permalink
    status
    mls_status
    list_date
    list_price
    list_price_min
    list_price_max
    price_per_sqft
    tags
    flags { is_pending is_contingent is_new_construction }
    description {
      type sub_type name text
      beds beds_min beds_max
      baths baths_full baths_half baths_min baths_max
      sqft sqft_min sqft_max
      lot_sqft year_built stories garage
    }
    hoa { fee }
    pet_policy { cats dogs }
    source { id listing_id }
    location {
      address { line unit city state_code postal_code coordinate { lon lat } }
      county { name }
      neighborhoods { name }
    }
    primary_photo(https: true) { href }
  }
}"""

QUERY = """query GetHomeSearch($coordinates: [Float]!, $radius: String!, $offset: Int!) {
  homeSearch: home_search(
    query: {
      status: %(status)s
      nearby: { coordinates: $coordinates, radius: $radius }
      %(filters)s
    }
    limit: %(limit)d
    offset: $offset
  ) %(fields)s
}"""

# `description.type`
TYPES = {
    "single_family": "house",
    "condos": "flat",
    "condo": "flat",
    "condo_townhome_rowhome_coop": "flat",
    "condo_townhome": "flat",
    "coop": "flat",
    "apartment": "flat",
    "townhomes": "townhouse",
    "townhouse": "townhouse",
    "land": "land",
    "farm": "land",
    "multi_family": "other",
    "duplex_triplex": "other",
    "mobile": "other",
    "other": "other",
}
STATUSES = {"for_sale": "Active", "for_rent": "Active"}
# `description.type` and `tags` in filters.json's words. Only what a listing says it has.
TYPE_TAGS = {
    "single_family": "house", "condos": "condo", "condo": "condo", "coop": "condo", "condo_townhome_rowhome_coop": "condo",
    "condo_townhome": "condo", "apartment": "apartment", "townhomes": "townhouse", "townhouse": "townhouse",
    "multi_family": "multiFamily", "duplex_triplex": "multiFamily", "land": "land", "farm": "land", "mobile": "manufactured",
}
TAG_WORDS = {
    "central_air": "ac", "pets_allowed": ("dogs", "cats"), "dog_friendly": "dogs", "cat_friendly": "cats",
    "garage_1_or_more": "garage", "garage_2_or_more": "garage", "garage_3_or_more": "garage", "swimming_pool": "pool",
    "community_swimming_pool": "pool", "basement": "basement", "fireplace": "fireplace", "waterfront": "waterfront",
    "view": "view", "dishwasher": "dishwasher", "washer_dryer": "laundryInUnit", "laundry_room": "laundryOnSite",
    "furnished": "furnished", "utilities_included": "utilities", "senior_community": "senior", "parking": "parking",
}
MILES_PER_DEG = 69.0934  # of latitude


def radius_miles(bbox: BBox) -> float:
    """The distance from the centre of the box to its corners, rounded up to a tenth of a mile."""
    west, south, east, north = bbox
    lat = math.radians((south + north) / 2)
    half_ns = (north - south) / 2 * MILES_PER_DEG
    half_ew = (east - west) / 2 * MILES_PER_DEG * math.cos(lat)
    return math.ceil(math.hypot(half_ns, half_ew) * 10 - 1e-9) / 10


def _range(name: str, low: float | None, high: float | None) -> str:
    if low is None and high is None:
        return ""
    parts = []
    if low is not None:
        parts.append(f"min: {math.floor(low)}")
    if high is not None:
        parts.append(f"max: {math.ceil(high)}")
    return f"{name}: {{ {', '.join(parts)} }}"


def _number(v: Any) -> float | None:
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def _positive(v: Any) -> float | None:
    n = _number(v)
    return n if n is not None and n > 0 else None


def _compact(d: dict[str, Any]) -> dict[str, Any] | None:
    out = {k: v for k, v in d.items() if v not in (None, "", [], {})}
    return out or None


def _obj(v: Any) -> dict[str, Any]:
    return v if isinstance(v, dict) else {}


def _span(low: Any, high: Any) -> tuple[float | None, float | None]:
    low, high = _number(low), _number(high)
    return (low if low is not None else high), (high if high is not None else low)


class RealtorAdapter:
    name = "realtor"
    attribution = {"text": "Listings via Realtor.com", "url": ORIGIN}

    def __init__(self, client: httpx.AsyncClient, s: Settings, clock: Callable[[], float] = time.time):
        self.client = client
        self.s = s
        self.clock = clock

    def build_payload(self, channel: str, bbox: BBox, filters: Filters) -> dict[str, Any]:
        west, south, east, north = bbox
        upstream = " ".join(
            part
            for part in (
                _range("list_price", filters.minPrice, filters.maxPrice),
                _range("beds", filters.minBeds, filters.maxBeds),
            )
            if part
        )
        query = QUERY % {
            "status": "for_rent" if channel == "rent" else "for_sale",
            "filters": upstream,
            "limit": PAGE,
            "fields": RESULT_FIELDS,
        }
        return {
            "operationName": OPERATION,
            "query": " ".join(query.split()),
            "variables": {
                # GeoJSON order: lon, lat
                "coordinates": [round((west + east) / 2, 6), round((south + north) / 2, 6)],
                "radius": f"{radius_miles(bbox):g}mi",
                "offset": 0,
            },
        }

    async def fetch(self, payload: dict[str, Any]) -> str:
        """The response body. Raises Blocked on 403 or 429, SourceError on other failures."""
        try:
            response = await self.client.post(
                URL,
                content=json.dumps(payload, separators=(",", ":")),
                headers=HEADERS,
                timeout=self.s.upstream_timeout_s,
            )
        except httpx.HTTPError as exc:
            raise SourceError(f"realtor request failed: {type(exc).__name__}") from exc
        if response.status_code in (403, 429):
            raise Blocked(f"realtor answered HTTP {response.status_code}")
        if response.status_code != 200:
            raise SourceError(f"realtor answered HTTP {response.status_code}")
        return response.text

    async def raw(self, channel: str, ring: Ring, bbox: BBox, filters: Filters, region: RegionConfig) -> str:
        return await self.fetch(self.build_payload(channel, bbox, filters))

    def parse(self, channel: str, body: str, region: RegionConfig) -> tuple[list[Listing], bool]:
        try:
            data = json.loads(body)
        except ValueError as exc:
            raise Blocked("realtor answered with something that is not JSON") from exc
        if not isinstance(data, dict):
            raise SourceError("realtor answered with an unexpected shape")
        errors = data.get("errors")
        if errors:
            first = errors[0].get("message") if isinstance(errors, list) and isinstance(errors[0], dict) else None
            raise SourceError(f"realtor answered with an error: {str(first)[:200]}")
        search = _obj(data.get("data")).get("homeSearch")
        if not isinstance(search, dict):
            raise SourceError("realtor answer has no homeSearch")
        results = search.get("results")
        if results is None:
            results = []  # an empty area
        if not isinstance(results, list):
            raise SourceError("realtor answer has no results list")
        today = datetime.fromtimestamp(self.clock(), timezone.utc).date()
        listings = []
        for raw in results:
            listing = self._listing(raw, channel, region, today) if isinstance(raw, dict) else None
            if listing is not None:
                listings.append(listing)
        total = _number(search.get("total"))
        capped = len(results) >= PAGE if total is None else total > len(results)
        return listings, capped

    async def search(
        self, channel: str, ring: Ring, bbox: BBox, filters: Filters, region: RegionConfig
    ) -> tuple[list[Listing], bool]:
        return self.parse(channel, await self.raw(channel, ring, bbox, filters, region), region)

    @staticmethod
    def _url(home: dict[str, Any], rent: bool) -> str | None:
        href, permalink = home.get("href"), home.get("permalink")
        if isinstance(href, str) and href.startswith(ORIGIN + "/"):
            return href
        if isinstance(permalink, str) and permalink and "/" not in permalink:
            return f"{ORIGIN}/{'rentals/details' if rent else 'realestateandhomes-detail'}/{permalink}"
        return None

    @staticmethod
    def _days(home: dict[str, Any], today) -> int | None:
        listed = home.get("list_date")
        if not isinstance(listed, str):
            return None
        try:
            days = (today - datetime.fromisoformat(listed[:10]).date()).days
        except ValueError:
            return None
        return days if days >= 0 else None

    @classmethod
    def _listing(cls, home: dict[str, Any], channel: str, region: RegionConfig, today) -> Listing | None:
        rent = channel == "rent"
        address = _obj(_obj(home.get("location")).get("address"))
        position = _obj(address.get("coordinate"))
        lat, lon = _number(position.get("lat")), _number(position.get("lon"))
        pid, url = home.get("property_id"), cls._url(home, rent)
        if lat is None or lon is None or not pid or url is None:
            return None
        d, flags, location = _obj(home.get("description")), _obj(home.get("flags")), _obj(home.get("location"))

        min_price, max_price = _span(_positive(home.get("list_price_min")), _positive(home.get("list_price_max")))
        price = _positive(home.get("list_price"))
        if price is None:
            price = min_price
        min_beds, max_beds = _span(d.get("beds_min"), d.get("beds_max"))
        min_baths, max_baths = _span(d.get("baths_min"), d.get("baths_max"))
        min_sqft, max_sqft = _span(_positive(d.get("sqft_min")), _positive(d.get("sqft_max")))
        beds = _number(d.get("beds"))
        if beds is None and min_beds == max_beds:
            beds = min_beds
        # `baths` counts a half bath as one (4 full + 1 half is 5): build 4.5 from the parts instead.
        full, half = _number(d.get("baths_full")), _number(d.get("baths_half"))
        baths = (full or 0) + 0.5 * (half or 0) if full is not None or half is not None else _number(d.get("baths"))
        if baths is None and min_baths == max_baths:
            baths = min_baths
        sqft = _positive(d.get("sqft"))
        if sqft is None and min_sqft == max_sqft:
            sqft = min_sqft
        is_range = (min_price != max_price) or (min_beds != max_beds)
        units = Units(minPrice=min_price, maxPrice=max_price, minBeds=min_beds, maxBeds=max_beds) if is_range else None

        street, unit = address.get("line"), address.get("unit")
        status = home.get("status")
        if flags.get("is_pending"):
            status = "Pending"
        elif flags.get("is_contingent"):
            status = "Contingent"
        else:
            status = STATUSES.get(status, status)
        photo = _obj(home.get("primary_photo")).get("href")
        year = _positive(d.get("year_built"))
        neighbourhoods = location.get("neighborhoods")
        neighbourhood = _obj(neighbourhoods[0]).get("name") if isinstance(neighbourhoods, list) and neighbourhoods else None
        pets = _obj(home.get("pet_policy"))
        tags: set[str] = set()
        if isinstance(d.get("type"), str) and d["type"] in TYPE_TAGS:
            tags.add(TYPE_TAGS[d["type"]])
        for t in home.get("tags") if isinstance(home.get("tags"), list) else []:
            word = TAG_WORDS.get(t) if isinstance(t, str) else None
            tags |= set(word) if isinstance(word, tuple) else {word} if word else set()
        if pets.get("dogs") is True:
            tags.add("dogs")
        if pets.get("cats") is True:
            tags.add("cats")
        if flags.get("is_new_construction"):
            tags.add("newHome")
        if _positive(d.get("garage")):
            tags.add("garage")
        if rent and room_share(d.get("text") if isinstance(d.get("text"), str) else None):
            tags.add("roomShare")
        return Listing(
            id=f"realtor:{pid}",
            lat=lat,
            lon=lon,
            url=url,
            source="realtor",
            price=price,
            currency=region.currency if price is not None else None,
            pricePeriod="month" if rent and price is not None else None,
            beds=beds,
            baths=baths,
            type=TYPES.get(d.get("type")) if isinstance(d.get("type"), str) else None,
            address=(f"{street} {unit}" if unit and unit not in street else street) if isinstance(street, str) and street else None,
            sqft=sqft,
            lotSqft=_positive(d.get("lot_sqft")),
            yearBuilt=int(year) if year is not None else None,
            daysOnMarket=cls._days(home, today),
            status=status if isinstance(status, str) and status else None,
            photo=photo if isinstance(photo, str) and photo.startswith("https://") else None,
            remarks=d.get("text") if isinstance(d.get("text"), str) and d.get("text") else None,
            units=units,
            hoa=_number(_obj(home.get("hoa")).get("fee")),
            stories=_positive(d.get("stories")),
            garage=_positive(d.get("garage")),
            tags=sorted(tags) or None,
            extra=_compact(
                {
                    "name": d.get("name"),
                    "city": address.get("city"),
                    "state": address.get("state_code"),
                    "zip": address.get("postal_code"),
                    "county": _obj(location.get("county")).get("name"),
                    "neighborhood": neighbourhood,
                    "hoa": _positive(_obj(home.get("hoa")).get("fee")),
                    "pricePerSqFt": _positive(home.get("price_per_sqft")),
                    "stories": _positive(d.get("stories")),
                    "garage": _positive(d.get("garage")),
                    "subType": d.get("sub_type"),
                    "newConstruction": flags.get("is_new_construction") or None,
                    "tags": home.get("tags"),
                    "mlsStatus": home.get("mls_status"),
                    "mlsId": _obj(home.get("source")).get("listing_id"),
                    "mlsSource": _obj(home.get("source")).get("id"),
                    "listedDate": home.get("list_date")[:10] if isinstance(home.get("list_date"), str) else None,
                    "cats": pets.get("cats"),
                    "dogs": pets.get("dogs"),
                    "minSqft": min_sqft if min_sqft != max_sqft else None,
                    "maxSqft": max_sqft if min_sqft != max_sqft else None,
                }
            ),
        )


def create(client: httpx.AsyncClient, s: Settings) -> RealtorAdapter:
    return RealtorAdapter(client, s)
