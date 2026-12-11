"""Goplaceit (goplaceit.com), Chile: homes to rent and for sale, by its website's map search.

`GET https://api.goplaceit.com/api/v4/search/list?country=cl&platform=web&s[...]=...&page=1&per_page=500`, the
call the website's map makes for its list (its React bundle, `13.*.chunk.js`, read 2026-12-10). The search is
in `s`, as nested query parameters (`s[center][lat]`, `s[tipo_propiedad][]`): `in_viewport`
"<south>,<west>|<north>,<east>" is the map's box; `id_modalidad` 1 for sale, 2 to rent; `tipo_propiedad[]`
1 houses, 2 flats (both may be sent); `center`, `zoom`, `sort`, `proyectos`, `id_tipo_poligono` and the two
`id_moneda_*` as the map sends them (without them the API answers 500). It takes a drawn polygon too
(`s[polygon][points]`), not tried: the box is sent and homes are cut to the ring.

The answer is `{"response": {"num", "ids", "lat_lng", "prices", "beds", "baths", "mts", "modes", "types",
"images", "created_at", "featured", "grid_lat_lng", "location_ids", "projects"}}`: one array per field, a home
per index. `num` is how many came back, not how many the box holds, so a full page means more may be left.
`lat_lng` is the home's own point (`grid_lat_lng` a coarser grid's). `prices` are in US dollars at Goplaceit's
own fixed rate, whatever the currency sent: 67 of 112 prices of 2026-12-10 come to whole tens of thousands of
pesos at 947.8 pesos a dollar (the rest were priced in UF), so a price is turned back into pesos at that rate
and rounded to the thousand. `images` is a 220-pixel thumbnail or null. A home's page is
`https://www.goplaceit.com/propiedad/<id>` (the map's own "Ver propiedad" link). There is no address or title.

Coverage (2026-12-10, the box -70.62 to -70.60, -33.44 to -33.42, Providencia): 117 to rent (105 flats, 12
houses) and 461 flats for sale, every one inside the box, each in one request (24 kB and 99 kB). Portal
Inmobiliario had 417 flats to rent in the same box: Goplaceit is thinner but answers plain requests.

Terms: robots.txt (read 2026-12-10) disallows the website's `/cl/mapa?*` and listing paths, not the API
host. Every request from the Mac was answered (5 requests, no bot check; one 500 for a search missing the
map's fields). Andrew's rule (2026-12-08): getting round a block is a yes if it can't harm the service and our
limits stay low and strict (`budget_goplaceit`, `pace_goplaceit_s`). Transports: `transports_goplaceit`
(direct, then a Chilean residential IP).
"""

from __future__ import annotations

import math
import re
from typing import Any
from urllib.parse import urlencode

import httpx
from shapely.geometry import Point, Polygon
from shapely.prepared import prep

from ..config import RegionConfig, Settings
from ..models import Filters, Listing
from .base import BBox, Ring, SourceError
from .chained import Chained

ORIGIN = "https://www.goplaceit.com"
SEARCH = "https://api.goplaceit.com/api/v4/search/list"
MODE = {"buy": 1, "rent": 2}
KINDS_ASKED = {"flats": [2], "houses": [1]}
ALL_KINDS = [1, 2]
# types: ours, and filters.json's objectType tag
KINDS = {1: ("house", "house"), 2: ("flat", "apartment")}
# Goplaceit's prices are dollars at this rate (see above)
PESOS_A_DOLLAR = 947.8
PHOTOS = ("https://goplaceit.s3.amazonaws.com/", "https://gpi-resized-img.s3.amazonaws.com/")
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) "
        "Version/18.1 Safari/605.1.15"
    ),
    "Accept": "application/json",
    "Accept-Language": "es-CL,es;q=0.9",
}
GET = {"Origin": ORIGIN, "Referer": ORIGIN + "/"}
SQFT_PER_M2 = 10.7639
FIELDS = ("ids", "lat_lng", "prices", "beds", "baths", "mts", "modes", "types", "images", "created_at")
_PHOTO = re.compile(r"^[\w\-./%]+\.(?:jpe?g|png|webp)$", re.I)
_DAY = re.compile(r"^\d{4}-\d{2}-\d{2}")


# The search


def _coord(v: float) -> str:
    return f"{v:.6f}".rstrip("0").rstrip(".")


def query(channel: str, bbox: BBox, filters: Filters, page: int, per_page: int) -> str:
    """The map's search for the box as its query string: the channel, the kinds of home, the page."""
    west, south, east, north = bbox
    q: list[tuple[str, Any]] = [("country", "cl"), ("platform", "web"), ("s[proyectos]", "false")]
    q += [("s[tipo_propiedad][]", k) for k in KINDS_ASKED.get(filters.type or "", ALL_KINDS)]
    q += [
        ("s[id_modalidad]", MODE[channel]),
        ("s[sort]", 1),
        ("s[center][lat]", _coord((south + north) / 2)),
        ("s[center][lng]", _coord((west + east) / 2)),
        ("s[zoom]", 15),
        ("s[id_moneda_venta]", 2),
        ("s[id_moneda_arriendo]", 1),
        ("s[id_tipo_poligono]", 1),
        ("s[in_viewport]", f"{_coord(south)},{_coord(west)}|{_coord(north)},{_coord(east)}"),
        ("page", page),
        ("per_page", per_page),
    ]
    return urlencode(q, safe=",")


# One answer


def homes(data: Any) -> list[dict[str, Any]]:
    """The answer's homes, one dict per index of its arrays."""
    r = data.get("response") if isinstance(data, dict) else None
    if not isinstance(r, dict) or not isinstance(r.get("ids"), list):
        raise SourceError("Goplaceit's answer has no response.ids")
    n = len(r["ids"])
    columns = {f: r.get(f) if isinstance(r.get(f), list) and len(r[f]) == n else [None] * n for f in FIELDS}
    return [{f: columns[f][i] for f in FIELDS} for i in range(n)]


# One home


def _number(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _positive(v: Any) -> float | None:
    return float(v) if _number(v) and v > 0 else None


def pesos(dollars: Any) -> float | None:
    """Goplaceit's price (dollars at its own rate) back in pesos, to the thousand."""
    d = _positive(dollars)
    if d is None:
        return None
    return float(round(d * PESOS_A_DOLLAR, -3)) or None


def _photo(url: Any) -> str | None:
    if not isinstance(url, str):
        return None
    url = url.split("?", 1)[0]
    host = next((h for h in PHOTOS if url.startswith(h)), None)
    return url if host and _PHOTO.match(url[len(host):]) else None


def to_listing(home: dict[str, Any], channel: str, region: RegionConfig) -> Listing | None:
    """One home, or None without an id or a point, or of the other channel."""
    hid = home.get("ids")
    if not isinstance(hid, int) or isinstance(hid, bool) or hid <= 0:
        return None
    if home.get("modes") is not None and home.get("modes") != MODE[channel]:
        return None
    p = home.get("lat_lng") if isinstance(home.get("lat_lng"), dict) else {}
    lat, lon = p.get("lat"), p.get("lng")
    if not (_number(lat) and _number(lon)) or (lat == 0 and lon == 0) or not (-90 <= lat <= 90 and -180 <= lon <= 180):
        return None
    ours, tag = KINDS.get(home.get("types"), ("other", None))  # type: ignore[arg-type]
    price = pesos(home.get("prices"))
    m2 = _positive(home.get("mts"))
    listed = home.get("created_at")
    return Listing(
        id=f"goplaceit:{hid}",
        lat=lat,
        lon=lon,
        url=f"{ORIGIN}/propiedad/{hid}",
        source="goplaceit",
        price=price,
        currency=region.currency if price is not None else None,
        pricePeriod="month" if channel == "rent" and price is not None else None,
        beds=_positive(home.get("beds")),
        baths=_positive(home.get("baths")),
        type=ours,
        sqft=round(m2 * SQFT_PER_M2) if m2 else None,
        m2=m2,
        status="Price on request" if price is None else None,
        photo=_photo(home.get("images")),
        tags=[tag] if tag else None,
        extra={"listed": listed[:10]} if isinstance(listed, str) and _DAY.match(listed) else None,
    )


# The adapter


class GoplaceitAdapter(Chained):
    name = "goplaceit"
    label = "Goplaceit"
    country = "cl"
    impersonate = "safari"
    headers = HEADERS
    attribution = {"text": "Listings via Goplaceit", "url": ORIGIN + "/cl/"}

    async def pages(self, channel: str, bbox: BBox, filters: Filters) -> tuple[list[dict[str, Any]], bool]:
        """The search's homes, page after page, at most `goplaceit_max_pages`: (homes, whether a full page was the last)."""
        found: dict[int, dict[str, Any]] = {}
        size = max(1, self.s.goplaceit_page_size)
        cap = max(1, self.s.goplaceit_max_pages)
        if self.chain is not None and self.last_via:
            cap = self.chain.page_cap(self.last_via, cap)
        page, full = 0, False
        while page < cap:
            if page:
                await self.pause()
            page += 1
            items = homes(self.json(await self.fetch(f"{SEARCH}?{query(channel, bbox, filters, page, size)}", None, GET)))
            before = len(found)
            for h in items:
                if isinstance(h.get("ids"), int):
                    found.setdefault(h["ids"], h)
            full = len(items) >= size
            if not full or len(found) == before:
                break
        return list(found.values()), full

    async def search(self, channel: str, ring: Ring, bbox: BBox, filters: Filters, region: RegionConfig) -> tuple[list[Listing], bool]:
        if channel not in MODE:
            return [], False
        found, more = await self.pages(channel, bbox, filters)
        inside = prep(Polygon(ring))
        listings = [h for x in found if (h := to_listing(x, channel, region)) is not None and inside.covers(Point(h.lon, h.lat))]
        return listings, more


def create(client: httpx.AsyncClient, s: Settings) -> GoplaceitAdapter:
    return GoplaceitAdapter(client, s)
