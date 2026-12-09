"""willhaben (willhaben.at), Austria: homes to rent and for sale, from its website's own search pages.

`GET https://www.willhaben.at/iad/immobilien/<path>?sort=2&lat=<lat>&lon=<lon>&rows=<n>[&page=<p>]` is the
search a visitor gets with "in der Nähe" (sort 2, nearest first): every advert in Austria, ordered by its
distance from the point. The site's own script adds `lat` and `lon` from the browser's position; the search
takes any point. Paths: flats to rent `mietwohnungen/mietwohnung-angebote`, flats for sale
`eigentumswohnung/eigentumswohnung-angebote`, houses `haus-mieten/haus-angebote` and
`haus-kaufen/haus-angebote` (all four checked 2026-12-09). willhaben has no box or polygon search, so a
lookup asks for the homes nearest the middle of the cell and keeps those inside its ring.

The page is a Next.js page: `<script id="__NEXT_DATA__">` → `props.pageProps.searchResult` holds `rowsFound`
(all of Austria's) and `advertSummaryList.advertSummary[]`, each with `attributes.attribute[]` (name and
values): `COORDINATES` ("lat,lon"), `DISTANCE` (km from the point), `PRICE` (euros; a month for a rental:
the rent the list shows, whether with operating costs is up to the advertiser), `NUMBER_OF_ROOMS` (the
living room counts), `ESTATE_SIZE/LIVING_AREA` (m²), `PROPERTY_TYPE`, `POSTCODE`, `LOCATION`, `SEO_URL` (the
advert's page under `/iad/`), `MMO` (a photo on `cache.willhaben.at`), `PUBLISHED` (ms). `rows` is honoured at
least to 200 (2026-12-09); a page of 100 is about 0.9 MB, so `willhaben_rows` is 100.

**Where a home is.** Most points are the advertiser's (six decimals). Some are a district's or postcode's
middle (longer decimals, shared by several agents' adverts: `extra.placement` "approximate"), and one
point stands for "somewhere in Vienna" (48.208355, 16.372503, by the cathedral, on adverts in 1100, 1170,
1220…): a point shared on one page by adverts of different postcodes is such a stand-in, and those
adverts are left out. New-build projects (`adTypeId` 16: "ab €…", sometimes offices) are left out too:
their units are separate adverts.

So a lookup is up to `willhaben_max_pages` pages of flats (`willhaben_rows` each, `pace_willhaben_s`
apart), stopping once a page reaches past the cell's farthest corner, then, unless flats alone were asked
for, one page of houses. Checked 2026-12-09 round Stephansplatz: 22,110 flats to rent in Austria, the
200 nearest within 0.8 km; 44,657 flats for sale (90 within 0.44 km); 16,535 houses for sale (90 within
3.9 km); 1,555 houses to rent (90 within 8.4 km). So in central Vienna a cell is always `truncated`:
the homes kept are those nearest its middle, not the newest.

**Terms.** willhaben's `robots.txt` (read 2026-12-09) opens: "It is expressively forbidden to use spiders,
search robots or other automatic methods to access willhaben.at. Only if willhaben.at has given such
access is allowed." For all agents it disallows, among others, URLs carrying `PRICE_FROM`, `PRICE_TO`,
`ESTATE_SIZE`, `keyword`, `periode`, `sfId`, `isNavigation`, `/iad/immobilien/angebote*` and `/map/*`;
the search paths used here are not disallowed. So no price, size or room filter is sent (the service
applies those to what comes back). Andrew's rule (2026-12-08): getting round a block is a yes if it can't
harm the service and our limits stay low and strict: `budget_willhaben` lookups a day, at most three
requests each, `pace_willhaben_s` apart. Transports: `transports_willhaben` (direct, then an Austrian
residential IP). A 403 or 429, or a page without its search state (a check page), is `Blocked`, and the
service's breaker pauses the source.
"""

from __future__ import annotations

import json
import math
import re
import time
from collections import defaultdict
from typing import Any, Callable
from urllib.parse import urlencode

import httpx
from shapely.geometry import Point, Polygon
from shapely.prepared import prep

from ..config import RegionConfig, Settings
from ..models import Filters, Listing
from .base import BBox, Blocked, Ring, SourceError
from .chained import Chained, Fetch

ORIGIN = "https://www.willhaben.at"
SEARCH = ORIGIN + "/iad/immobilien/"
PATHS = {
    ("rent", "flats"): "mietwohnungen/mietwohnung-angebote",
    ("buy", "flats"): "eigentumswohnung/eigentumswohnung-angebote",
    ("rent", "houses"): "haus-mieten/haus-angebote",
    ("buy", "houses"): "haus-kaufen/haus-angebote",
}
PHOTOS = "https://cache.willhaben.at/mmo/"
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "de-AT,de;q=0.9",
}
MARK = 'id="__NEXT_DATA__"'
_STATE = re.compile(r'<script[^>]*id="__NEXT_DATA__"[^>]*>(.*?)</script>', re.S)
SQFT_PER_M2 = 10.7639
PROJECT = 16  # adTypeId of a new-build project (a development, not one home)
#: the point willhaben gives an advert placed only "in Vienna"
VIENNA = (48.208355, 16.372503)
# PROPERTY_TYPE: ours, filters.json's objectType tag
TOWNHOUSES = {"Reihenhaus", "Doppelhaushälfte", "Reihenhaus/Doppelhaushälfte"}
ROOMS = {"Zimmer/WG", "WG-Zimmer", "Zimmer"}
NOT_HOMES = {"Rohdachboden", "Sonstige"}  # an unbuilt attic; "other"
_PATH = re.compile(r"^immobilien/d/[\w\-/%.]+/$")
_PHOTO = re.compile(r"^https://cache\.willhaben\.at/mmo/[\w\-/.]+\.jpe?g$")
_DECIMALS = re.compile(r"\.(\d+)$")


def centre(ring: Ring) -> tuple[float, float]:
    """(lat, lon) of the ring's middle."""
    c = Polygon(ring).centroid
    return c.y, c.x


def km(a: tuple[float, float], b: tuple[float, float]) -> float:
    """Distance in km between two (lat, lon) points (equirectangular: fine at a cell's size)."""
    dy = (a[0] - b[0]) * 111.195
    dx = (a[1] - b[1]) * 111.195 * math.cos(math.radians((a[0] + b[0]) / 2))
    return math.hypot(dx, dy)


def reach(ring: Ring) -> float:
    """km from the ring's middle to its farthest corner: no home inside is farther."""
    c = centre(ring)
    return max(km(c, (lat, lon)) for lon, lat in ring)


# One page


def search_result(body: str) -> dict[str, Any]:
    """The page's search state. `Blocked` when the page has none (a check page), SourceError when it isn't usable."""
    m = _STATE.search(body)
    if not m:
        raise Blocked("willhaben answered with a page without its search results")
    try:
        data = json.loads(m.group(1))
    except ValueError as exc:
        raise SourceError("willhaben's search state is not JSON") from exc
    props = data.get("props") if isinstance(data, dict) else None
    page = props.get("pageProps") if isinstance(props, dict) else None
    result = page.get("searchResult") if isinstance(page, dict) else None
    if not isinstance(result, dict):
        raise SourceError("willhaben page has no search result")
    return result


def adverts(body: str) -> tuple[list[dict[str, Any]], int]:
    """The adverts on one page, each as {name: first value} plus its `adTypeId` and `id`; and how many the search found."""
    result = search_result(body)
    listed = result.get("advertSummaryList")
    items = listed.get("advertSummary") if isinstance(listed, dict) else None
    if not isinstance(items, list):
        raise SourceError("willhaben page has no adverts list")
    out = []
    for item in items:
        if not isinstance(item, dict):
            continue
        attrs = item.get("attributes", {}).get("attribute") if isinstance(item.get("attributes"), dict) else None
        flat: dict[str, Any] = {"_type": item.get("adTypeId"), "_id": item.get("id")}
        for a in attrs if isinstance(attrs, list) else []:
            if isinstance(a, dict) and isinstance(a.get("name"), str) and isinstance(a.get("values"), list) and a["values"]:
                flat.setdefault(a["name"], a["values"][0] if len(a["values"]) == 1 else a["values"])
        out.append(flat)
    total = result.get("rowsFound")
    return out, total if isinstance(total, int) and not isinstance(total, bool) and total >= 0 else len(out)


def point(ad: dict[str, Any]) -> tuple[float, float] | None:
    """(lat, lon) from `COORDINATES`, or None."""
    raw = ad.get("COORDINATES")
    if not isinstance(raw, str) or "," not in raw:
        return None
    try:
        lat, lon = (float(v) for v in raw.split(",", 1))
    except ValueError:
        return None
    if not (math.isfinite(lat) and math.isfinite(lon)) or (lat == 0 and lon == 0):
        return None
    return lat, lon


def stand_ins(ads: list[dict[str, Any]]) -> set[str]:
    """Points that stand for a whole city on this page: shared by adverts of different postcodes."""
    codes: dict[str, set[Any]] = defaultdict(set)
    for ad in ads:
        if isinstance(ad.get("COORDINATES"), str):
            codes[ad["COORDINATES"]].add(ad.get("POSTCODE"))
    return {p for p, c in codes.items() if len(c) > 1}


def _positive(v: Any) -> float | None:
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return f if math.isfinite(f) and f > 0 else None


def _text(v: Any) -> str | None:
    return " ".join(v.split()) if isinstance(v, str) and v.strip() else None


def _compact(d: dict[str, Any]) -> dict[str, Any] | None:
    out = {k: v for k, v in d.items() if v not in (None, "", [], {})}
    return out or None


def kind(ad: dict[str, Any], house_search: bool) -> tuple[str | None, str | None, bool]:
    """(our type, filters.json's objectType tag, a room in a shared flat) from `PROPERTY_TYPE`."""
    word = _text(ad.get("PROPERTY_TYPE"))
    if word in ROOMS:
        return None, None, True
    if word in TOWNHOUSES:
        return "townhouse", "house", False
    if house_search:
        return "house", "house", False
    return "flat", "apartment", False


def placement(raw: str) -> str:
    """A point written with more than six decimals is a district's or postcode's middle (stored as a float)."""
    decimals = [len(m.group(1)) for v in raw.split(",") if (m := _DECIMALS.search(v.strip()))]
    return "approximate" if decimals and max(decimals) > 6 else "exact"


def address(ad: dict[str, Any]) -> str | None:
    """"1010 Wien, 01. Bezirk, Innere Stadt": the postcode, then willhaben's place (no street: the list shows none)."""
    code, place = _text(ad.get("POSTCODE")), _text(ad.get("LOCATION"))
    return " ".join(p for p in (code, place) if p) or None


def to_listing(ad: dict[str, Any], channel: str, house_search: bool, region: RegionConfig, now: float,
               skip: frozenset[str] | set[str] = frozenset()) -> Listing | None:
    """One home, or None for a project, a stand-in point, something that isn't a home, or no page."""
    if ad.get("_type") == PROJECT:
        return None
    raw = ad.get("COORDINATES")
    where = point(ad)
    if where is None or raw in skip:
        return None
    if where == VIENNA and ad.get("POSTCODE") != "1010":
        return None  # "somewhere in Vienna"
    path, hid = ad.get("SEO_URL"), ad.get("ADID") or ad.get("_id")
    if not isinstance(path, str) or not _PATH.match(path) or not isinstance(hid, (str, int)) or not str(hid).isdigit():
        return None
    word = _text(ad.get("PROPERTY_TYPE"))
    if word in NOT_HOMES:
        return None
    ours, tag, room = kind(ad, house_search)
    rent = channel == "rent"
    amount = _positive(ad.get("PRICE/AMOUNT")) or _positive(ad.get("PRICE"))
    rooms = _positive(ad.get("NUMBER_OF_ROOMS"))
    m2 = _positive(ad.get("ESTATE_SIZE/LIVING_AREA"))
    published = _positive(ad.get("PUBLISHED"))
    days = max(0, int((now - published / 1000) // 86400)) if published else None
    photo = ad.get("MMO") if isinstance(ad.get("MMO"), str) and _PHOTO.match(ad["MMO"]) else None
    outside = ad.get("FREE_AREA_TYPE_NAME")
    outside = [outside] if isinstance(outside, str) else outside if isinstance(outside, list) else []
    floor = ad.get("FLOOR")
    tags = sorted({*([tag] if tag else []), *(["roomShare"] if room else [])})
    lat, lon = where
    return Listing(
        id=f"willhaben:{hid}",
        lat=lat,
        lon=lon,
        url=ORIGIN + "/iad/" + path,
        source="willhaben",
        price=amount,
        currency=region.currency if amount is not None else None,
        pricePeriod="month" if rent and amount is not None else None,
        beds=float(max(0, math.floor(rooms) - 1)) if rooms and not room else None,  # Austrian rooms: the living room counts
        type=ours,
        address=address(ad),
        sqft=round(m2 * SQFT_PER_M2) if m2 else None,
        m2=m2,
        daysOnMarket=days,
        status="Room in a shared flat" if room else ("Price on request" if amount is None and not rent else None),
        photo=photo,
        tags=tags or None,
        remarks=_text(ad.get("HEADING")),
        extra=_compact(
            {
                "kind": word,  # Wohnung, Dachgeschoßwohnung, Einfamilienhaus, Reihenhaus…
                "rooms": rooms,
                "floor": _text(floor) if isinstance(floor, str) else None,
                "outdoor": [o for o in outside if isinstance(o, str)],  # Balkon, Terrasse, Garten, Loggia…
                "placement": placement(raw),
                "privateSeller": True if ad.get("ISPRIVATE") == "1" else None,
            }
        ),
    )


# The adapter


class WillhabenAdapter(Chained):
    name = "willhaben"
    label = "willhaben"
    country = "at"
    impersonate = "chrome"
    headers = HEADERS
    attribution = {"text": "Listings via willhaben", "url": ORIGIN}

    def __init__(self, client: httpx.AsyncClient, s: Settings, fetch: Fetch | None = None, clock: Callable[[], float] = time.time, **kw: Any):
        super().__init__(client, s, fetch, **kw)
        self.clock = clock

    @staticmethod
    def refused(status: int, text: str) -> bool:
        """willhaben turning us away: HTTP 403 or 429, or a page without its search state (a check page)."""
        return status in (403, 429) or (status == 200 and MARK not in text)

    def build_url(self, channel: str, kind: str, ring: Ring, page: int = 1) -> str:
        """Nearest first from the ring's middle; one channel, one kind, one page. No price or size filters (robots.txt)."""
        lat, lon = centre(ring)
        q: list[tuple[str, Any]] = [("sort", 2), ("lat", round(lat, 5)), ("lon", round(lon, 5)), ("rows", self.s.willhaben_rows)]
        if page > 1:
            q.append(("page", page))
        return SEARCH + PATHS[(channel, kind)] + "?" + urlencode(q)

    async def fetch(self, url: str, body: Any = None, headers: dict[str, str] | None = None) -> str:
        """The page. Raises Blocked on 403, 429 or a page without results, SourceError on other failures."""
        try:
            status, text = await self._fetch(url, None, None)
        except httpx.HTTPError as exc:
            raise SourceError(f"willhaben request failed: {type(exc).__name__}") from exc
        if status in (403, 429):
            raise Blocked(f"willhaben answered HTTP {status}")
        if status != 200:
            raise SourceError(f"willhaben answered HTTP {status}")
        if MARK not in text:
            raise Blocked("willhaben answered with a page without its search results")
        if self.on_answer:
            self.on_answer(url, text)
        return text

    async def nearest(self, channel: str, kind: str, ring: Ring, pages: int, asked: list[int]) -> tuple[list[dict[str, Any]], set[str], bool]:
        """Adverts of one kind nearest the ring's middle, page after page until past its farthest corner:
        (adverts, stand-in points, whether pages ran out before the corner)."""
        mid, far = centre(ring), reach(ring)
        found: dict[Any, dict[str, Any]] = {}
        skip: set[str] = set()
        page = 0
        while page < pages:
            if asked[0]:
                await self.pause()
            page += 1
            asked[0] += 1
            ads, total = adverts(await self.fetch(self.build_url(channel, kind, ring, page)))
            if self.chain is not None and self.last_via:
                pages = self.chain.page_cap(self.last_via, pages)
            skip |= stand_ins(ads)
            before = len(found)
            for ad in ads:
                found.setdefault(ad.get("_id"), ad)
            dists = []
            for ad in ads:
                d = _positive(ad.get("DISTANCE"))
                if d is None and (p := point(ad)) is not None:
                    d = km(mid, p)
                if d is not None:
                    dists.append(d)
            if len(found) >= total or len(found) == before or len(ads) < self.s.willhaben_rows or (dists and max(dists) >= far):
                return list(found.values()), skip, False
        return list(found.values()), skip, True

    async def search(self, channel: str, ring: Ring, bbox: BBox, filters: Filters, region: RegionConfig) -> tuple[list[Listing], bool]:
        if (channel, "flats") not in PATHS:
            return [], False
        kinds = ["houses"] if filters.type == "houses" else ["flats"] if filters.type == "flats" else ["flats", "houses"]
        inside = prep(Polygon(ring))
        now = self.clock()
        asked = [0]
        homes: dict[str, Listing] = {}
        capped = False
        for k in kinds:
            pages = max(1, self.s.willhaben_max_pages) if k == kinds[0] else 1
            ads, skip, more = await self.nearest(channel, k, ring, pages, asked)
            capped = capped or more
            for ad in ads:
                h = to_listing(ad, channel, k == "houses", region, now, skip)
                if h is not None and inside.covers(Point(h.lon, h.lat)):
                    homes.setdefault(h.id, h)
        return list(homes.values()), capped


def create(client: httpx.AsyncClient, s: Settings) -> WillhabenAdapter:
    return WillhabenAdapter(client, s)
