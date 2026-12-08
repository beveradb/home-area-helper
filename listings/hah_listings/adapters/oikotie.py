"""Oikotie Asunnot (asunnot.oikotie.fi), Finland's largest listings site: its website's own search, plain HTTP.

The search page (`/vuokra-asunnot`, `/myytavat-asunnot`) carries three meta tags, `api-token`,
`loaded` and `cuid`; they go as the headers `OTA-token`, `OTA-loaded` and `OTA-cuid` on

- `GET /api/3.0/location?query=<postcode>`: a list of places, the postcode itself among them with
  its `cardId` (`cardType` 5);
- `GET /api/search?cardType=<100 sale | 101 rent>&limit=200&offset=…&sortBy=published_sort_desc
  &locations=[[<cardId>,5,"<postcode>"],…]`: `{"found": n, "start": offset, "cards": [...]}`, newest
  first, every card with its own `latitude` and `longitude`. `price[min]`, `price[max]` and
  `roomCount[]` narrow it. See listings/README.md, "Oikotie", for what was probed (2026-12-08).

**There is no box or polygon to send.** A lookup searches the postcodes near the area drawn and
keeps the homes inside it by their coordinates. The postcodes come from our own published data
(`geocode/pc/<two digits>.json` on data.homearea.info, a point inside each Finnish postcode area):
those whose point is within `oikotie_reach_km` of the ring's box, nearest its middle first, at most
`oikotie_max_postcodes`. A postcode area whose point is further off than that is missed; when the
cap leaves out a postcode whose point is inside the ring itself, the answer says it is capped.

Finnish listings count rooms ("2h" is two rooms and a kitchen), not bedrooms: a home's `beds` is
its rooms less one (a one-room flat is a studio), and the bedroom filters are sent as rooms.
Rents are per month.

No key, no cookie. Getting round a refusal is not approved for this source: HTTP 403 or 429, a
search page without its tokens, or an answer that isn't JSON is `Blocked` and the service's
breaker pauses the source. Tokens are kept `oikotie_token_ttl_s`; HTTP 401 drops them, and the
lookup fails so that the next one reads the page afresh. Our data host failing is a failure too.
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
from .funda import Postcodes

ORIGIN = "https://asunnot.oikotie.fi"
PAGES = {"rent": ORIGIN + "/vuokra-asunnot", "buy": ORIGIN + "/myytavat-asunnot"}
SEARCH = ORIGIN + "/api/search"
LOCATION = ORIGIN + "/api/3.0/location"
CARD_TYPES = {"rent": 101, "buy": 100}
POSTCODE_LEVEL = 5  # a location's `cardType`: 5 a postcode, 6 a municipality
LIMIT = 200  # the largest page asked for and answered (2 MB)
MAX_ROOMS = 7  # roomCount[]=7 is "7 or more"
# the only photo host the app's Content-Security-Policy allows for this source (app/public/_headers)
PHOTOS = "https://cdn.asunnot.oikotie.fi/"
PHOTO_SIZE = "imageLargeJPEG"  # 708 x 444
USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/131.0.0.0 Safari/537.36"
)
# a card's `cardSubType` (the building): a block of flats, a row house, a detached house. Others are left unsaid
TYPES = {1: "flat", 2: "townhouse", 4: "house"}
TYPE_TAGS = {"flat": "apartment", "townhouse": "house", "house": "house"}
SQFT_PER_M2 = 10.7639
_META = re.compile(r'<meta\s+name="(api-token|loaded|cuid)"\s+content="([^"]+)"')
_TOKEN = re.compile(r"^[\w\-]{1,200}$")
_POSTCODE = re.compile(r"^\d{5}$")
_AMOUNT = re.compile(r"^\s*(\d[\d\s  ]*(?:,\d+)?)\s*€")
_PERIOD = re.compile(r"/\s*(\w+)")
_URL = re.compile(r"^https://asunnot\.oikotie\.fi/[\w\-./]+$")
_PHOTO = re.compile(r"^[\w\-./=():,%~]+$")
_STAMP = re.compile(r"^\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}:\d{2}")


# Where Finland's postcodes are: our own published data


class PostcodePoints(Postcodes):
    """A point inside every Finnish postcode area, from the region's `geocode/pc/<two digits>.json`.

    All hundred shards are read once (ten at a time) and kept `table_ttl_s`. A failure of the
    data host, or a region that isn't published yet, is a `SourceError`: the lookup fails and can
    be repeated, and nothing empty is cached for the cell.
    """

    table_ttl_s = 24 * 3600

    def __init__(self, client: httpx.AsyncClient, base: str, clock: Callable[[], float] = time.time):
        super().__init__(client, base, clock, keep=100)
        self._table: tuple[float, str, dict[str, tuple[float, float]]] = (-math.inf, "", {})

    async def table(self, region: str) -> dict[str, tuple[float, float]]:
        at, was, table = self._table
        if was == region and table and self.clock() - at <= self.table_ttl_s:
            return table
        folder = await self._folder(region)
        if folder is None:
            raise SourceError(f"no published data for {region}")
        gate = asyncio.Semaphore(10)

        async def one(two: str) -> dict[str, Any]:
            async with gate:
                return await self._shard(folder, two)

        table = {}
        for shard in await asyncio.gather(*(one(f"{n:02d}") for n in range(100))):
            for code, p in shard.items():
                if _POSTCODE.match(code) and isinstance(p, list) and len(p) >= 2 and all(isinstance(x, (int, float)) and math.isfinite(x) for x in p[:2]):
                    table[code] = (float(p[0]), float(p[1]))
        if not table:
            raise SourceError(f"no postcode points for {region}")
        self._table = (self.clock(), region, table)
        return table


def _km(a: tuple[float, float], b: tuple[float, float]) -> float:
    """Distance between two (lon, lat) points, near enough for sorting postcodes."""
    k = math.cos(math.radians((a[1] + b[1]) / 2))
    return math.hypot((a[0] - b[0]) * 111.32 * k, (a[1] - b[1]) * 110.57)


def near(ring: Ring, table: dict[str, tuple[float, float]], reach_km: float, most: int) -> tuple[list[str], bool]:
    """The postcodes to search for a ring, nearest its middle first, and whether the cap left
    out one whose point is inside the ring."""
    lons, lats = [p[0] for p in ring], [p[1] for p in ring]
    west, south, east, north = min(lons), min(lats), max(lons), max(lats)
    middle = ((west + east) / 2, (south + north) / 2)
    dy = reach_km / 110.57
    dx = reach_km / (111.32 * max(0.1, math.cos(math.radians(middle[1]))))
    close = sorted((_km(p, middle), code) for code, p in table.items() if west - dx <= p[0] <= east + dx and south - dy <= p[1] <= north + dy)
    kept = [code for _, code in close[: max(1, most)]]
    inside = prep(Polygon(ring))
    return kept, any(inside.covers(Point(table[code])) for _, code in close[len(kept):])


# One answer


def tokens(body: str) -> dict[str, str]:
    """The three values a search page carries for its own API calls. `Blocked` for a page without them."""
    found = {name: value for name, value in _META.findall(body) if _TOKEN.match(value)}
    if set(found) != {"api-token", "loaded", "cuid"}:
        raise Blocked("Oikotie answered with a page that has no API tokens")
    return {"OTA-token": found["api-token"], "OTA-loaded": found["loaded"], "OTA-cuid": found["cuid"]}


def _json(body: str) -> Any:
    try:
        return json.loads(body)
    except ValueError as exc:
        raise Blocked("Oikotie answered with something that is not JSON") from exc


def cards(body: str) -> tuple[list[dict[str, Any]], int]:
    """The homes in one answer, and how many the search found in all."""
    data = _json(body)
    if not isinstance(data, dict) or not isinstance(data.get("cards"), list):
        raise SourceError("Oikotie answer has no cards list")
    found = [c for c in data["cards"] if isinstance(c, dict)]
    total = data.get("found")
    return found, total if isinstance(total, int) and not isinstance(total, bool) and total >= 0 else len(found)


def location(body: str, code: str) -> int | None:
    """The postcode's own id among the places a location query answers with; None when it isn't there."""
    data = _json(body)
    if not isinstance(data, list):
        raise SourceError("Oikotie location answer has an unexpected shape")
    for item in data:
        card = item.get("card") if isinstance(item, dict) else None
        if isinstance(card, dict) and card.get("name") == code and card.get("cardType") == POSTCODE_LEVEL:
            cid = card.get("cardId")
            if isinstance(cid, int) and not isinstance(cid, bool):
                return cid
    return None


# One home


def _positive(v: Any) -> float | None:
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) and v > 0 else None


def _text(v: Any) -> str | None:
    return " ".join(v.split()) if isinstance(v, str) and v.strip() else None


def _compact(d: dict[str, Any]) -> dict[str, Any] | None:
    out = {k: v for k, v in d.items() if v not in (None, "", [], {})}
    return out or None


def price(words: Any, channel: str) -> float | None:
    """The euros in "1 800 € / kk" (a month) or "348 000 €"; None for anything else, a rent by
    another period, or a sale price too small to be one."""
    m = _AMOUNT.match(words) if isinstance(words, str) else None
    if not m:
        return None
    amount = float(re.sub(r"\s", "", m[1]).replace(",", "."))
    period = _PERIOD.search(words[m.end():])
    if channel == "rent":
        return amount if amount > 0 and (period is None or period[1].lower() in ("kk", "kuukausi")) else None
    return amount if period is None and amount >= 10_000 else None


def address(loc: dict[str, Any]) -> str | None:
    """"Humalistonkatu 2 C, 00250 Helsinki", as Finland writes it."""
    street = _text(loc.get("address"))
    place = " ".join(p for p in (_text(loc.get("zipCode")), _text(loc.get("city"))) if p)
    return ", ".join(p for p in (street, place) if p) or None


def _photo(card: dict[str, Any]) -> str | None:
    medias = card.get("medias") if isinstance(card.get("medias"), list) else []
    url = medias[0].get(PHOTO_SIZE) if medias and isinstance(medias[0], dict) else None
    return url if isinstance(url, str) and url.startswith(PHOTOS) and _PHOTO.match(url[len(PHOTOS):]) else None


def _when(v: Any) -> datetime | None:
    if not isinstance(v, str) or not _STAMP.match(v):
        return None
    try:
        return datetime.fromisoformat(v[:10] + "T" + v[11:19] + "+00:00")
    except ValueError:
        return None


def to_listing(card: dict[str, Any], channel: str, region: RegionConfig, now: float) -> Listing | None:
    """One card as a home, or None for one of the other channel or with no place or page."""
    if card.get("cardType") != CARD_TYPES[channel]:
        return None
    loc = card.get("location") if isinstance(card.get("location"), dict) else {}
    lat, lon = loc.get("latitude"), loc.get("longitude")
    if not all(isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) for v in (lat, lon)):
        return None
    url, cid = card.get("url"), card.get("cardId")
    if not isinstance(url, str) or not _URL.match(url) or not isinstance(cid, int) or isinstance(cid, bool):
        return None
    d = card.get("data") if isinstance(card.get("data"), dict) else {}
    meta = card.get("meta") if isinstance(card.get("meta"), dict) else {}
    company = card.get("company") if isinstance(card.get("company"), dict) else {}
    rent = channel == "rent"
    amount = price(d.get("price"), channel)
    kind = TYPES.get(card.get("cardSubType"))
    rooms = d.get("rooms") if _positive(d.get("rooms")) and float(d["rooms"]) == int(d["rooms"]) else None
    low, high = _positive(d.get("sizeMin")), _positive(d.get("sizeMax"))
    m2 = low if low is not None and high in (None, low) else None
    year = d.get("buildYear")
    floor, floors = d.get("floor"), d.get("buildingFloorCount")
    listed = _when(meta.get("published"))
    new = d.get("newDevelopment") is True
    land = _positive(d.get("sizeLot")) if kind == "house" else None  # a block of flats gives its whole plot
    tags = sorted({*([TYPE_TAGS[kind]] if kind else []), *(["newHome"] if new and not rent else [])})
    return Listing(
        id=f"oikotie:{cid}",
        lat=lat,
        lon=lon,
        url=url,
        source="oikotie",
        price=amount,
        currency=region.currency if amount is not None else None,
        pricePeriod="month" if rent and amount is not None else None,
        beds=rooms - 1 if rooms else None,
        type=kind,
        address=address(loc),
        sqft=round(m2 * SQFT_PER_M2) if m2 else None,
        m2=m2,
        lotSqft=round(land * SQFT_PER_M2) if land else None,
        yearBuilt=year if isinstance(year, int) and not isinstance(year, bool) and 1500 <= year <= 2100 else None,
        daysOnMarket=max(0, int((now - listed.timestamp()) // 86400)) if listed else None,
        photo=_photo(card),
        hoa=_positive(d.get("maintenanceFee")) if not rent else None,
        tags=tags or None,
        extra=_compact(
            {
                "headline": _text(d.get("description")),
                "rooms": rooms,
                "layout": _text(d.get("roomConfiguration")),
                "district": _text(loc.get("district")),
                "city": _text(loc.get("city")),
                "postcode": _text(loc.get("zipCode")),
                "floor": f"{floor}/{floors}" if _positive(floor) and _positive(floors) else None,
                "landM2": land,
                "deposit": _positive(d.get("securityDeposit")) if rent else None,
                "office": _text(company.get("companyName")),
                "listedOn": listed.date().isoformat() if listed else None,
            }
        ),
    )


# The adapter


def _num(v: float) -> str:
    return str(int(v)) if float(v) == int(v) else str(v)


def rooms_for(filters: Filters) -> list[int]:
    """The room counts to ask for, for the bedrooms wanted: a bedroom fewer than its rooms, 7 meaning 7 or more."""
    if filters.minBeds is None and filters.maxBeds is None:
        return []
    low = min(MAX_ROOMS, (filters.minBeds or 0) + 1)
    high = MAX_ROOMS if filters.maxBeds is None else min(MAX_ROOMS, filters.maxBeds + 1)
    return list(range(low, high + 1))


class OikotieAdapter:
    name = "oikotie"
    attribution = {"text": "Listings via Oikotie", "url": ORIGIN}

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
        self.postcodes = PostcodePoints(client, s.data_url, clock)
        self._tokens: tuple[float, dict[str, str]] = (-math.inf, {})
        self._ids: dict[str, int | None] = {}  # a postcode's Oikotie id, for as long as the process lives

    # Requests

    async def _get(self, url: str, params: list[tuple[str, str]] | None, headers: dict[str, str]) -> str:
        """One answer's text. Raises Blocked on 403 or 429, SourceError on other failures."""
        try:
            response = await self.client.get(url, params=params, headers={"User-Agent": USER_AGENT, **headers}, timeout=self.s.upstream_timeout_s)
        except httpx.HTTPError as exc:
            raise SourceError(f"Oikotie request failed: {type(exc).__name__}") from exc
        if response.status_code in (403, 429):
            raise Blocked(f"Oikotie answered HTTP {response.status_code}")
        if response.status_code == 401:
            self._tokens = (-math.inf, {})  # the next lookup reads the page afresh
            raise SourceError("Oikotie refused its page's tokens (HTTP 401)")
        if response.status_code != 200:
            raise SourceError(f"Oikotie answered HTTP {response.status_code}")
        return response.text

    async def headers(self, channel: str) -> dict[str, str]:
        """The token headers, from the channel's search page when the ones held are too old."""
        at, held = self._tokens
        if held and self.clock() - at <= self.s.oikotie_token_ttl_s:
            return held
        held = tokens(await self._get(PAGES[channel], None, {"Accept": "text/html"}))
        self._tokens = (self.clock(), held)
        await self.sleep(self.s.oikotie_pause_s)
        return held

    async def locations(self, channel: str, codes: list[str]) -> list[list[Any]]:
        """Each postcode as Oikotie names it, `[id, 5, "00100"]`; one it doesn't know is left out.
        One small request for each postcode not asked about before, `oikotie_pause_s` apart."""
        for code in codes:
            if code in self._ids:
                continue
            head = await self.headers(channel)
            self._ids[code] = location(await self._get(LOCATION, [("query", code)], {**head, "Accept": "application/json"}), code)
            await self.sleep(self.s.oikotie_pause_s)
        return [[self._ids[code], POSTCODE_LEVEL, code] for code in codes if self._ids.get(code) is not None]

    def build_params(self, channel: str, locations: list[list[Any]], filters: Filters, offset: int = 0) -> list[tuple[str, str]]:
        """What the search is sent: the channel, the postcodes, the price and room filters in its names."""
        params = [
            ("cardType", str(CARD_TYPES[channel])),
            ("limit", str(LIMIT)),
            ("offset", str(offset)),
            ("sortBy", "published_sort_desc"),
            ("locations", json.dumps(locations, separators=(",", ":"))),
        ]
        if filters.minPrice is not None:
            params.append(("price[min]", _num(filters.minPrice)))
        if filters.maxPrice is not None:
            params.append(("price[max]", _num(filters.maxPrice)))
        params += [("roomCount[]", str(n)) for n in rooms_for(filters)]
        return params

    async def fetch(self, channel: str, params: list[tuple[str, str]]) -> str:
        return await self._get(SEARCH, params, {**await self.headers(channel), "Accept": "application/json"})

    async def pages(self, channel: str, locations: list[list[Any]], filters: Filters) -> tuple[list[dict[str, Any]], int, int]:
        """The search's cards, page after page: (cards, how many the search found, pages fetched)."""
        found: dict[Any, dict[str, Any]] = {}
        total, page = 0, 0
        while page < max(1, self.s.oikotie_max_pages):
            if page:
                await self.sleep(max(0.0, self.s.pace_s + self.rng(-self.s.pace_jitter_s, self.s.pace_jitter_s)))
            items, total = cards(await self.fetch(channel, self.build_params(channel, locations, filters, page * LIMIT)))
            page += 1
            before = len(found)
            for item in items:
                found.setdefault(item.get("cardId"), item)
            if len(found) >= total or len(found) == before:
                break
        return list(found.values()), total, page

    # The adapter's own

    async def area(self, ring: Ring, region: RegionConfig) -> tuple[list[str], bool]:
        """The postcodes to search for the ring, and whether the cap left out one inside it."""
        return near(ring, await self.postcodes.table(region.id), self.s.oikotie_reach_km, self.s.oikotie_max_postcodes)

    async def raw(self, channel: str, ring: Ring, bbox: BBox, filters: Filters, region: RegionConfig) -> str:
        """The first page of the ring's search, as the source sent it (the probe, cli.py)."""
        codes, _ = await self.area(ring, region)
        locations = await self.locations(channel, codes)
        if not locations:
            return json.dumps({"found": 0, "start": 0, "cards": []})
        return await self.fetch(channel, self.build_params(channel, locations, filters))

    def parse(self, channel: str, body: str, region: RegionConfig) -> tuple[list[Listing], bool]:
        """One answer's homes (not trimmed to any area), and whether the search found more than it holds."""
        found, total = cards(body)
        now = self.clock()
        homes = [h for c in found if (h := to_listing(c, channel, region, now)) is not None]
        return homes, total > len(found)

    async def search(self, channel: str, ring: Ring, bbox: BBox, filters: Filters, region: RegionConfig) -> tuple[list[Listing], bool]:
        codes, cut = await self.area(ring, region)
        locations = await self.locations(channel, codes)
        if not locations:
            return [], cut  # no postcode near, or none Oikotie knows: nothing to ask
        found, total, _ = await self.pages(channel, locations, filters)
        inside = prep(Polygon(ring))
        now = self.clock()
        homes = [h for c in found if (h := to_listing(c, channel, region, now)) is not None and inside.covers(Point(h.lon, h.lat))]
        return homes, cut or total > len(found)


def create(client: httpx.AsyncClient, s: Settings) -> OikotieAdapter:
    return OikotieAdapter(client, s)
