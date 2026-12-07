"""Funda (funda.nl), the Dutch listings site: its own website search, with the cell drawn as an area.

`/zoeken/huur/` and `/zoeken/koop/` take `custom_area`, a Google encoded polyline of the ring
with **longitude first** in each pair. The answer is the website's page; the results are in its
`<script id="__NUXT_DATA__">` (a Nuxt "devalue" reference array), under `pinia.search`. A page
holds 15 homes; `page=N` (from 1) asks for the next.

Plain HTTP gets Funda's bot check, so pages are fetched with curl_cffi impersonating Safari
(Andrew approved getting round the check, 2026-12-06), through the transports in
`transports_funda` (transport.py): directly, then through a Dutch residential IP (ProxyEmpire),
then Firecrawl. A challenge page, or HTTP 403 or 429, rests that transport and the next is tried;
when all refuse it is `Blocked` and the service's breaker pauses the source.

Search results carry no coordinates. Each home is placed at its postcode's middle (a Dutch
postcode is a few doors) from our own published data, `geocode/pc/<4 digits>.json` on
data.homearea.info; a home whose postcode isn't there is dropped, and so is one whose point falls
outside the ring asked about.

The decoder is our own, written after pyfunda's (github.com/0xMH/pyfunda, MIT, `funda/_nuxt.py`).
"""

from __future__ import annotations

import asyncio
import json
import math
import random
import re
import time
from collections import OrderedDict
from datetime import datetime
from html.parser import HTMLParser
from typing import Any, Awaitable, Callable
from urllib.parse import quote

import httpx
from shapely.geometry import Point, Polygon
from shapely.prepared import prep

from .. import transport
from ..catalogue import upstream
from ..config import RegionConfig, Settings
from ..models import Filters, Listing, Units
from .base import BBox, Blocked, Ring, SourceError

ORIGIN = "https://www.funda.nl"
SEARCH = ORIGIN + "/zoeken/{path}/"
PATHS = {"rent": "huur", "buy": "koop"}
PHOTO = "https://cloud.funda.nl/{id}?options=width=464"
PAGE_SIZE = 15
IMPERSONATE = "safari"
COUNTRY = "nl"  # where a proxy's IP should be: Dutch sites trust Dutch addresses more
HEADERS = {"Accept-Language": "nl-NL,nl;q=0.9,en;q=0.8"}
# what Funda's bot check page says (title "Je bent bijna op de pagina die je zoekt", and its form)
CHALLENGE = ("__akam_recaptcha_validate", "Je bent bijna op de pagina")
# Funda accepted a 300-point area of about 1,460 encoded characters; keep well inside that
MAX_AREA_CHARS = 1400
SQFT_PER_M2 = 10.7639
# object types asked for when no filter narrows them: homes, not parking, berths or land
HOME_TYPES = ("house", "apartment")
TYPES = {"house": "house", "apartment": "flat"}
# Funda's range parameters take "min-max" with either end open
RANGES = ("price", "bedrooms", "floor_area")
_DAY = re.compile(r"^\d{4}-\d{2}-\d{2}")
_POSTCODE = re.compile(r"^(\d{4})\s?([A-Z]{2})$")

Get = Callable[[str], Awaitable[tuple[int, str]]]


# The polygon as Funda takes it


def _encode_value(v: int) -> str:
    v = ~(v << 1) if v < 0 else v << 1
    out = []
    while v >= 0x20:
        out.append(chr((0x20 | (v & 0x1F)) + 63))
        v >>= 5
    out.append(chr(v + 63))
    return "".join(out)


def encode_polyline(ring: Ring) -> str:
    """Google's encoded polyline (precision 5) of (lon, lat) points, longitude first, as Funda reads it."""
    out, last = [], (0, 0)
    for lon, lat in ring:
        point = (math.floor(lon * 1e5 + 0.5), math.floor(lat * 1e5 + 0.5))
        out.append(_encode_value(point[0] - last[0]) + _encode_value(point[1] - last[1]))
        last = point
    return "".join(out)


def decode_polyline(text: str) -> list[tuple[float, float]]:
    """The (lon, lat) points of an encoded polyline written longitude first."""
    values, i, n = [], 0, len(text)
    while i < n:
        shift = result = 0
        while True:
            b = ord(text[i]) - 63
            i += 1
            result |= (b & 0x1F) << shift
            shift += 5
            if b < 0x20:
                break
        values.append(~(result >> 1) if result & 1 else result >> 1)
    points, lon, lat = [], 0, 0
    for k in range(0, len(values) - 1, 2):
        lon += values[k]
        lat += values[k + 1]
        points.append((lon / 1e5, lat / 1e5))
    return points


def area(ring: Ring) -> str:
    """The ring as `custom_area`, simplified until it is short enough for Funda to take."""
    text = encode_polyline(ring)
    tolerance = 1e-5
    while len(text) > MAX_AREA_CHARS and tolerance < 1:
        simple = Polygon(ring).simplify(tolerance, preserve_topology=True)
        text = encode_polyline(list(simple.exterior.coords))
        tolerance *= 2
    return text


# The page


class _NuxtData(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self._inside = False
        self._parts: list[str] = []
        self.payload: str | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "script" and dict(attrs).get("id") == "__NUXT_DATA__":
            self._inside, self._parts = True, []

    def handle_data(self, data: str) -> None:
        if self._inside:
            self._parts.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag == "script" and self._inside:
            self.payload, self._inside = "".join(self._parts), False


_SPECIAL = {-1: None, -2: None, -3: math.nan, -4: math.inf, -5: -math.inf, -6: -0.0}
# wrappers whose value is the one they hold
_WRAPPERS = {"Reactive", "ShallowReactive", "Ref", "ShallowRef", "EmptyRef", "EmptyShallowRef"}


def devalue(values: list[Any]) -> Any:
    """A Nuxt payload (devalue's flat reference array) as plain Python values.

    Every list item and dict value is an index into `values`; negative indexes are special values.
    A list starting with a type name is that type (Ref, Set, Map, Date, …).
    """
    memo: dict[int, Any] = {}

    def at(i: Any) -> Any:
        if not isinstance(i, int) or isinstance(i, bool):
            return i
        if i < 0:
            return _SPECIAL.get(i)
        if i >= len(values):
            raise SourceError("funda page: a reference out of range")
        if i in memo:
            return memo[i]
        v = values[i]
        if isinstance(v, dict):
            out: dict[str, Any] = {}
            memo[i] = out
            for k, item in v.items():
                out[k] = at(item)
            return out
        if isinstance(v, list):
            tag = v[0] if v and isinstance(v[0], str) else None
            if tag in _WRAPPERS and len(v) == 2:
                memo[i] = at(v[1])
                return memo[i]
            if tag in ("Date", "BigInt", "RegExp", "Object") and len(v) == 2:
                memo[i] = v[1]
                return v[1]
            if tag == "Set":
                memo[i] = [at(x) for x in v[1:]]
                return memo[i]
            if tag in ("Map", "null"):
                out = {}
                memo[i] = out
                pairs = v[1:]
                for k in range(0, len(pairs) - 1, 2):
                    out[str(at(pairs[k]))] = at(pairs[k + 1])
                return out
            items: list[Any] = []
            memo[i] = items
            items.extend(at(x) for x in v)
            return items
        memo[i] = v
        return v

    return at(0)


def search_state(body: str) -> dict[str, Any]:
    """The page's search state (`pinia.search`): the results, and the criteria Funda read from the URL.

    `Blocked` for the bot check or a page without results data; `SourceError` for data of a shape
    we don't know.
    """
    if any(mark in body for mark in CHALLENGE):
        raise Blocked("funda answered with its bot check")
    parser = _NuxtData()
    parser.feed(body)
    if not parser.payload:
        raise Blocked("funda answered with a page without search results")
    try:
        values = json.loads(parser.payload)
    except ValueError as exc:
        raise SourceError("funda page: the results data is not JSON") from exc
    if not isinstance(values, list) or not values:
        raise SourceError("funda page: the results data is not a reference array")
    try:
        root = devalue(values)
    except RecursionError as exc:
        raise SourceError("funda page: the results data nests too deep") from exc
    search = (root.get("pinia") or {}).get("search") if isinstance(root, dict) else None
    if not isinstance(search, dict):
        raise SourceError("funda page has no search state")
    return search


def results(body: str) -> tuple[list[dict[str, Any]], int]:
    """The homes on one results page, and how many the search found in all."""
    search = search_state(body)
    listings, total = search.get("listings"), search.get("totalListingsCount")
    if isinstance(listings, list) and len(listings) == 2 and listings[0] == "ShallowRef":
        listings = listings[1]  # older payloads leave the wrapper in
    if not isinstance(listings, list) or not isinstance(total, int) or isinstance(total, bool):
        raise SourceError("funda search state has an unexpected shape")
    return [x for x in listings if isinstance(x, dict)], total


# One home


def _first(v: Any) -> Any:
    return v[0] if isinstance(v, list) and v else v


def _positive(v: Any) -> float | None:
    v = _first(v)
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) and v > 0 else None


def _text(v: Any) -> str | None:
    return v.strip() if isinstance(v, str) and v.strip() else None


def postcode(v: Any) -> str | None:
    """"3442BT" from "3442 BT" or "3442bt", or None."""
    m = _POSTCODE.match(_text(v).upper()) if _text(v) else None
    return f"{m[1]}{m[2]}" if m else None


def _postcode_of(item: dict[str, Any]) -> str | None:
    a = item.get("address")
    return postcode(a.get("postal_code")) if isinstance(a, dict) else None


def address(a: dict[str, Any]) -> str | None:
    """In Dutch order: "Willem van Naaldwijkstraat 5A, 3442 BT Woerden"."""
    street, number = _text(a.get("street_name")), _text(str(a.get("house_number") or ""))
    if not street:
        return None
    line = street
    if number:
        # "5A", "12-2" (Funda sends "2"), "12-2" (sent "-2"), "8 BS"
        suffix = _text(a.get("house_number_suffix")) or ""
        if suffix.isdigit():
            suffix = "-" + suffix
        elif suffix and not (suffix[:1] in ("-", "/") or (suffix.isalpha() and len(suffix) == 1)):
            suffix = " " + suffix
        line = f"{street} {number}{suffix}"
    pc, city = postcode(a.get("postal_code")), _text(a.get("city"))
    place = " ".join(p for p in (f"{pc[:4]} {pc[4:]}" if pc else None, city) if p)
    return f"{line}, {place}" if place else line


def _status(v: Any) -> str:
    text = _text(v)
    if not text or text == "none":
        return "Active"
    return text.replace("_", " ").capitalize()


def _compact(d: dict[str, Any]) -> dict[str, Any] | None:
    out = {k: v for k, v in d.items() if v not in (None, "", [], {})}
    return out or None


def to_listing(item: dict[str, Any], channel: str, region: RegionConfig, point: tuple[float, float], now: float) -> Listing | None:
    """One search result as a home at `point`, or None for one that isn't a home we show."""
    kind = item.get("object_type")
    path, fid = item.get("object_detail_page_relative_url"), item.get("id")
    if kind not in TYPES or not isinstance(path, str) or not path.startswith("/detail/") or fid is None:
        return None
    a = item.get("address") if isinstance(item.get("address"), dict) else {}
    price_info = item.get("price") if isinstance(item.get("price"), dict) else {}
    key = "rent_price" if channel == "rent" else "selling_price"
    price = _positive(price_info.get(key))
    span = price_info.get(f"{key}_range") if isinstance(price_info.get(f"{key}_range"), dict) else {}
    low, high = _positive(span.get("gte")), _positive(span.get("lte"))
    condition = price_info.get(f"{key}_condition")
    if channel == "rent" and condition not in (None, "per_month"):
        price = low = high = None  # a rent by the week or year isn't on our scale
    if price is None:
        price = low
    units = Units(minPrice=low, maxPrice=high) if low is not None and high is not None and low != high else None
    m2 = _positive(item.get("floor_area"))
    plot = _positive(item.get("plot_area"))
    photos = [p for p in item.get("photo_image_id") or [] if isinstance(p, str) and re.match(r"^[\w\-/]+$", p)]
    published = item.get("publish_date")
    days = None
    if isinstance(published, str) and _DAY.match(published):
        try:
            listed = datetime.fromisoformat(published[:19]).timestamp()
            days = max(0, int((now - listed) // 86400))
        except ValueError:
            pass
    agents = [x for x in item.get("agent") or [] if isinstance(x, dict)]
    office = next((_text(x.get("name")) for x in agents if x.get("is_primary")), None) or (_text(agents[0].get("name")) if agents else None)
    new = item.get("construction_type") == "newly_built"
    return Listing(
        id=f"funda:{fid}",
        lon=point[0],
        lat=point[1],
        url=ORIGIN + path,
        source="funda",
        price=price,
        currency=region.currency if price is not None else None,
        pricePeriod="month" if channel == "rent" and price is not None else None,
        beds=_positive(item.get("number_of_bedrooms")),
        type=TYPES[kind],
        address=address(a),
        sqft=round(m2 * SQFT_PER_M2) if m2 else None,
        m2=m2,
        lotSqft=round(plot * SQFT_PER_M2) if plot else None,
        daysOnMarket=days,
        status=_status(item.get("status")),
        photo=PHOTO.format(id=photos[0]) if photos else None,
        units=units,
        tags=sorted({kind, *(["newHome"] if new else [])}),
        extra=_compact(
            {
                "postcode": postcode(a.get("postal_code")),
                "city": _text(a.get("city")),
                "municipality": _text(a.get("municipality")),
                "neighbourhood": _text(a.get("neighbourhood")),
                "province": _text(a.get("province")),
                "rooms": _positive(item.get("number_of_rooms")),
                "energyLabel": _text(item.get("energy_label")),
                "plotM2": plot,
                "office": office,
                "listedOn": published[:10] if isinstance(published, str) and _DAY.match(published) else None,
                "newConstruction": new or None,
            }
        ),
    )


# Where a postcode is: our own published data


class Postcodes:
    """Each Dutch postcode's middle, from the region's `geocode/pc/<4 digits>.json` on our data host.

    Shards are kept in memory (the most recent `keep`), and `regions.json` for `ttl_s`. A failure of
    the data host is a `SourceError`: the lookup fails and can be repeated.
    """

    def __init__(self, client: httpx.AsyncClient, base: str, clock: Callable[[], float] = time.time, keep: int = 1000, ttl_s: float = 3600):
        self.client, self.base, self.clock, self.keep, self.ttl_s = client, base.rstrip("/"), clock, keep, ttl_s
        self._shards: OrderedDict[str, dict[str, Any]] = OrderedDict()
        self._paths: tuple[float, dict[str, str]] = (-math.inf, {})

    async def _json(self, url: str) -> Any:
        try:
            r = await self.client.get(url, timeout=10, headers={"User-Agent": "homearea-listings"})
        except httpx.HTTPError as exc:
            raise SourceError(f"postcode data: {type(exc).__name__}") from exc
        if r.status_code == 404:
            return None
        if r.status_code != 200:
            raise SourceError(f"postcode data answered HTTP {r.status_code}")
        try:
            return r.json()
        except ValueError as exc:
            raise SourceError("postcode data is not JSON") from exc

    async def _folder(self, region: str) -> str | None:
        at, paths = self._paths
        if self.clock() - at > self.ttl_s:
            index = await self._json(f"{self.base}/regions.json") or {}
            paths = {r["id"]: r["path"] for r in index.get("regions", []) if isinstance(r, dict) and "id" in r and "path" in r}
            self._paths = (self.clock(), paths)
        path = paths.get(region)
        return f"{self.base}/{path}" if path else None

    async def _shard(self, folder: str, four: str) -> dict[str, Any]:
        url = f"{folder}/geocode/pc/{four}.json"
        if url in self._shards:
            self._shards.move_to_end(url)
            return self._shards[url]
        data = await self._json(url)
        shard = data if isinstance(data, dict) else {}
        self._shards[url] = shard
        while len(self._shards) > self.keep:
            self._shards.popitem(last=False)
        return shard

    async def points(self, region: str, codes: set[str]) -> dict[str, tuple[float, float]]:
        """The middle of each postcode ("3442BT") that our data has."""
        folder = await self._folder(region)
        if folder is None or not codes:
            return {}
        fours = sorted({c[:4] for c in codes})
        shards = dict(zip(fours, await asyncio.gather(*(self._shard(folder, f) for f in fours))))
        out = {}
        for c in codes:
            p = shards[c[:4]].get(c)
            if isinstance(p, list) and len(p) >= 2 and all(isinstance(x, (int, float)) and math.isfinite(x) for x in p[:2]):
                out[c] = (float(p[0]), float(p[1]))
        return out


# The adapter


def _num(v: float) -> str:
    return str(int(v)) if float(v) == int(v) else format(round(v, 6), "f").rstrip("0")


def _span(low: float | None, high: float | None) -> str | None:
    if low is None and high is None:
        return None
    return f"{'' if low is None else _num(low)}-{'' if high is None else _num(high)}"


def _merge_range(value: str) -> str:
    """"50-,-120" (two filters' halves, merged by name) as "50-120"."""
    low = high = ""
    for part in value.split(","):
        a, _, b = part.partition("-")
        low, high = a or low, b or high
    return f"{low}-{high}"


class FundaAdapter:
    name = "funda"
    attribution = {"text": "Listings via Funda", "url": ORIGIN}
    paged = True  # the probe asks it for whole searches (cli.py)

    def __init__(
        self,
        client: httpx.AsyncClient,
        s: Settings,
        get: Get | None = None,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
        rng: Callable[[float, float], float] = random.uniform,
        clock: Callable[[], float] = time.time,
    ):
        self.s = s
        self.max_pages = s.funda_max_pages
        self.postcodes = Postcodes(client, s.data_url, clock)
        self.chain: transport.Chain | None = None
        if get is None:
            self.chain = transport.build("funda", client, s, refused, IMPERSONATE, HEADERS)
        self._get = get or self._chain_get
        self.last_via: str | None = None
        self.sleep, self.rng, self.clock = sleep, rng, clock
        # for the probe (cli.py): called with (page number, body) for each page fetched; raw parameters added to each URL
        self.on_page: Callable[[int, str], None] | None = None
        self.extra = ""

    async def _chain_get(self, url: str) -> tuple[int, str]:
        assert self.chain is not None
        page = await self.chain.get(url, COUNTRY)
        self.last_via = page.via
        return page.status, page.text

    async def use_transports(self, names: list[str]) -> None:
        """Fetch through these transports, in this order (the probe's --transport)."""
        await self.aclose()
        chain = transport.build("funda", self.postcodes.client, self.s, refused, IMPERSONATE, HEADERS, names)
        if self.chain is not None and self.chain.limits is not None:
            chain.attach(self.chain.limits, self.chain.notify)
        self.chain = chain
        self._get = self._chain_get

    async def aclose(self) -> None:
        if self.chain is not None:
            await self.chain.aclose()

    def build_url(self, channel: str, ring: Ring, filters: Filters, page: int = 1) -> str:
        params: dict[str, str] = {"availability": "available,negotiations"}
        if filters.type == "flats":
            params["object_type"] = "apartment"
        elif filters.type == "houses":
            params["object_type"] = "house"
        else:
            params["object_type"] = ",".join(HOME_TYPES)
        if (v := _span(filters.minPrice, filters.maxPrice)) is not None:
            params["price"] = v
        if (v := _span(filters.minBeds, filters.maxBeds)) is not None:
            params["bedrooms"] = v
        for name, value in upstream(self.name, channel, filters.more)[0]:
            params[name] = _merge_range(value) if name in RANGES else value
        query = "".join(f"&{k}={quote(v, safe=',-')}" for k, v in params.items())
        more = f"&page={page}" if page > 1 else ""
        return SEARCH.format(path=PATHS[channel]) + "?custom_area=" + quote(area(ring), safe="") + query + self.extra + more

    async def fetch(self, url: str) -> str:
        """The page. Raises Blocked on 403, 429 or the bot check, SourceError on other failures."""
        status, body = await self._get(url)
        if status in (403, 429):
            raise Blocked(f"funda answered HTTP {status}")
        if status != 200:
            raise SourceError(f"funda answered HTTP {status}")
        if any(mark in body for mark in CHALLENGE):
            raise Blocked("funda answered with its bot check")
        return body

    async def pages(self, channel: str, ring: Ring, filters: Filters) -> tuple[list[dict[str, Any]], int, int]:
        """The search's results, page after page: (homes, how many the search found, pages fetched)."""
        found: dict[Any, dict[str, Any]] = {}
        total, page, cap = 0, 0, max(1, self.max_pages)
        while page < cap:
            if page:
                await self.sleep(max(0.0, self.s.pace_s + self.rng(-self.s.pace_jitter_s, self.s.pace_jitter_s)))
            page += 1
            body = await self.fetch(self.build_url(channel, ring, filters, page))
            if self.on_page:
                self.on_page(page, body)
            if self.chain is not None and self.last_via:
                cap = self.chain.page_cap(self.last_via, cap)  # Firecrawl is slow: fewer pages
            items, total = results(body)
            before = len(found)
            for item in items:
                found.setdefault(item.get("id"), item)
            if len(items) < PAGE_SIZE or len(found) >= total or len(found) == before:
                break
        return list(found.values()), total, page

    async def place(self, channel: str, items: list[dict[str, Any]], ring: Ring, region: RegionConfig) -> list[Listing]:
        """The homes with a postcode our data has, at its middle, inside the ring."""
        codes = {pc for item in items if (pc := _postcode_of(item))}
        points = await self.postcodes.points(region.id, codes)
        inside = prep(Polygon(ring))
        now = self.clock()
        out = []
        for item in items:
            point = points.get(_postcode_of(item) or "")
            if point is None or not inside.covers(Point(point)):
                continue
            home = to_listing(item, channel, region, point, now)
            if home is not None:
                out.append(home)
        return out

    async def search(self, channel: str, ring: Ring, bbox: BBox, filters: Filters, region: RegionConfig) -> tuple[list[Listing], bool]:
        items, total, _ = await self.pages(channel, ring, filters)
        return await self.place(channel, items, ring, region), total > len(items)


def refused(status: int, body: str) -> bool:
    """Funda turning us away: HTTP 403 or 429, or its bot check page."""
    return status in (403, 429) or any(mark in body for mark in CHALLENGE)


def create(client: httpx.AsyncClient, s: Settings) -> FundaAdapter:
    return FundaAdapter(client, s)
