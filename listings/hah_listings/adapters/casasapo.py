"""Casa Sapo (casa.sapo.pt), Portugal: homes to rent and for sale, by its website's "Desenhar zona" map.

Two kinds of request, both `POST https://casa.sapo.pt/pt-pt/realestate/getdrawareainfo` with a form body,
as the map's own script sends them (`map.bundle.min.js`, read 2026-12-09):

1. `bh=<2 to rent, 1 to buy>&action=SAVESHAPE&shapeid=&shape=<WKT>&pt=&EgoGUID=`. `shape` is the drawn ring
   as WKT, longitude first (`POLYGON ((lon lat, ...))`). The answer is `{"error", "shape", "shapeid", "count",
   "points"}`: every advert in the area with a point, grouped by place (`points[].list_group[]`, by kind of
   property: `value` is Casa Sapo's category, 1 flats, 2 houses (moradias), 5 farms and estates (quintas e
   herdades), 13 rooms, 4 shops, 6 offices…), each with its `id`, `uid`, `lat`, `lng` and `level` (how exact the
   point is: 1 the advertiser's own). `count` is every advert in the area, those without a point among them.
2. `action=GETRE&uids=<uid,uid,…>&EgoGUID=`: the map's pop-ups for those adverts, a JSON list with price
   (euros; a month for a rental), typology (`proptypeName`, "T2", "T2+1", "V3"), floor area (`areaU`, m²),
   kind (`categoryName`), parish and street (`neighborhoodName`, `zoneName`), a photo and the advert's page
   (`detailsUrl`, relative, or wrapped in Casa Sapo's click counter for paid adverts).

So a lookup is one SAVESHAPE, then up to `casasapo_max_batches` GETREs of `casasapo_batch` adverts (the
highest ids first: ids grow with time, but adverts fed from a second system (photos under `/S6/`) carry
ids from 200,000,000, so they come first; unverified against advert dates), `pace_casasapo_s` apart. Homes are flats, houses and
estates; rooms to rent, offices, shops, land and garages are left out. Every point outside the ring is
dropped (a few sat up to ~150 m outside the drawn box: Casa Sapo matches some adverts by their street).
Checked 2026-12-09 on a box of central Lisbon (-9.16 to -9.13, 38.71 to 38.73): 680 adverts to rent (345
flats and houses with a point) and 1,912 for sale (1,267); a GETRE of 100 adverts answered all 100.

A shape's id also opens the website's results list (`/alugar-apartamentos/?shape=<shapeid>`: "409 Casas
para alugar, Apartamentos Área personalizada"), but the id is made by the POST, so no link can carry an area.

Terms: robots.txt (read 2026-12-09) disallows `/ApiCall`, `/AJAX/`, `/MapaHTML/`, `/GespubProducts/` and
private areas, not `/pt-pt/realestate/` nor the search pages; its content signals are `search=yes,
ai-input=yes, ai-train=no`. Casa Sapo limits traffic: its ninth request from one IP in about 90 s (the
third SAVESHAPE) was answered 429 with a "Site Offline" page ("Foi detectado tráfego fora do normal
proveniente da sua localização"). Andrew's rule (2026-12-08): getting round a block is a yes if it can't
harm the service and our limits stay low and strict (`budget_casasapo`, `pace_casasapo_s`). Transports:
`transports_casasapo` (direct, then a Portuguese residential IP). A 403 or 429, or a page where JSON was
expected, is `Blocked`, and the service's breaker pauses the source.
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
from .base import BBox, Blocked, Ring, SourceError
from .chained import Chained, looks_like_a_page

ORIGIN = "https://casa.sapo.pt"
DRAW = ORIGIN + "/pt-pt/realestate/getdrawareainfo"
# bh: Casa Sapo's business ("BusinessFlagsHave"): 1 for sale, 2 to rent
BUSINESS = {"buy": 1, "rent": 2}
# Casa Sapo's categories (mca) that are homes: ours, filters.json's objectType tag
CATEGORIES = {1: ("flat", "apartment"), 2: ("house", "house"), 5: ("house", "house")}
# Filters.type as the categories asked for
KINDS_ASKED = {"flats": (1,), "houses": (2, 5)}
PHOTOS = "https://media.casasapo.pt/"
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) "
        "Version/18.1 Safari/605.1.15"
    ),
    "Accept": "application/json, text/javascript, */*; q=0.01",
    "Accept-Language": "pt-PT,pt;q=0.9",
}
FORM = {
    "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
    "X-Requested-With": "XMLHttpRequest",
    "Origin": ORIGIN,
    "Referer": ORIGIN + "/alugar-apartamentos/?map=1",
}
SQFT_PER_M2 = 10.7639
# "T2", "T2+1", "T0+1", "T3 Duplex", "V4" (a house): bedrooms, then rooms that don't count as bedrooms
_TYPOLOGY = re.compile(r"^\s*[TV]\s*(\d{1,2})(?:\s*\+\s*(\d{1,2}))?", re.I)
_UID = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")
# a home's page: "/alugar-apartamento-t2-lisboa-…-<uid>.html"
_PAGE = re.compile(r"^/[\w\-().%]+-([0-9a-f\-]{36})\.html$")


def wkt(ring: Ring) -> str:
    """The ring as the map's script sends it: `POLYGON ((lon lat, …))`, closed."""
    points = list(ring)
    if points and points[0] != points[-1]:
        points.append(points[0])
    return "POLYGON ((" + ", ".join(f"{_coord(lon)} {_coord(lat)}" for lon, lat in points) + "))"


def _coord(v: float) -> str:
    return f"{v:.6f}".rstrip("0").rstrip(".")


# The answers


def _whole(v: Any) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _number(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _positive(v: Any) -> float | None:
    return float(v) if _number(v) and v > 0 else None


def _text(v: Any) -> str | None:
    return " ".join(v.split()) if isinstance(v, str) and v.strip() else None


def _compact(d: dict[str, Any]) -> dict[str, Any] | None:
    out = {k: v for k, v in d.items() if v not in (None, "", [], {})}
    return out or None


def adverts(data: Any, kinds: tuple[int, ...]) -> tuple[list[dict[str, Any]], int]:
    """The SAVESHAPE answer's adverts of these categories, each once: [{id, uid, lat, lng, level, category}],
    and how many adverts the area holds in all."""
    if not isinstance(data, dict) or not isinstance(data.get("points"), list):
        raise SourceError("Casa Sapo's area answer has no points")
    error = data.get("error")
    if isinstance(error, str) and error.strip():
        raise SourceError(f"Casa Sapo refused the area: {error.strip()[:100]}")
    found: dict[str, dict[str, Any]] = {}
    for point in data["points"]:
        groups = point.get("list_group") if isinstance(point, dict) else None
        for group in groups if isinstance(groups, list) else []:
            if not isinstance(group, dict) or group.get("value") not in kinds:
                continue
            for r in group.get("list") or []:
                if not isinstance(r, dict):
                    continue
                uid, lat, lng = r.get("uid"), r.get("lat"), r.get("lng")
                if not (isinstance(uid, str) and _UID.match(uid) and _number(lat) and _number(lng) and _whole(r.get("id"))):
                    continue
                if lat == 0 and lng == 0:
                    continue
                found.setdefault(uid, {"id": r["id"], "uid": uid, "lat": lat, "lng": lng, "level": r.get("level"), "category": group["value"]})
    total = data.get("count")
    return list(found.values()), total if _whole(total) and total >= 0 else len(found)


def page(details: Any, uid: str) -> str | None:
    """The advert's own page, without Casa Sapo's click counter or its tracking parameter."""
    if not isinstance(details, str):
        return None
    url = details
    if "&l=" in url and url.startswith("https://gespub.casa.sapo.pt/"):
        url = url.split("&l=", 1)[1]  # the counter's last parameter: the page, not escaped
    if url.startswith(ORIGIN):
        url = url[len(ORIGIN):]
    path = url.split("?", 1)[0].split("#", 1)[0]
    m = _PAGE.match(path)
    return ORIGIN + path if m and m.group(1) == uid else None


def typology(name: Any) -> tuple[int | None, int | None]:
    """Bedrooms and the extra rooms that aren't bedrooms: "T2+1" is (2, 1), "T0" a studio (0, None)."""
    m = _TYPOLOGY.match(name) if isinstance(name, str) else None
    if not m:
        return None, None
    return int(m.group(1)), int(m.group(2)) if m.group(2) else None


def _photo(url: Any) -> str | None:
    if isinstance(url, str) and url.startswith(PHOTOS) and " " not in url and '"' not in url:
        return url
    return None


def to_listing(advert: dict[str, Any], item: dict[str, Any], channel: str, region: RegionConfig) -> Listing | None:
    """One home from its point (SAVESHAPE) and its pop-up (GETRE), or None without a page."""
    uid = advert["uid"]
    if item.get("uid") != uid:
        return None
    url = page(item.get("detailsUrl"), uid)
    if url is None:
        return None
    rent = channel == "rent"
    category = item.get("masterCategoryID") if _whole(item.get("masterCategoryID")) else advert.get("category")
    ours, tag = CATEGORIES.get(category, ("other", None))
    kind = _text(item.get("categoryName"))
    if ours == "house" and kind and re.search(r"geminad|banda", kind, re.I):
        ours = "townhouse"  # semi-detached (geminada) or terraced (em banda)
    amount = _positive(item.get("price"))
    beds, extra_rooms = typology(item.get("proptypeName"))
    m2 = _positive(item.get("areaU"))
    level = item.get("gpsLevel") if _whole(item.get("gpsLevel")) else advert.get("level")
    street, parish = _text(item.get("zoneName")), _text(item.get("neighborhoodName"))
    return Listing(
        id=f"casasapo:{advert['id']}",
        lat=advert["lat"],
        lon=advert["lng"],
        url=url,
        source="casasapo",
        price=amount,
        currency=region.currency if amount is not None else None,
        pricePeriod="month" if rent and amount is not None else None,
        beds=beds,
        type=ours,
        address=", ".join(p for p in (street, parish) if p) or None,
        sqft=round(m2 * SQFT_PER_M2) if m2 else None,
        m2=m2,
        status="Price on request" if amount is None and not rent else None,
        photo=_photo(item.get("imageUrl")),
        tags=[tag] if tag else None,
        extra=_compact(
            {
                "kind": kind,  # Apartamento, Moradia Geminada, Duplex, Penthouse…
                "typology": _text(item.get("proptypeName")),  # T2+1: two bedrooms and a room that isn't one
                "extraRooms": extra_rooms,
                # 1: the advertiser's own point; others are approximate (Casa Sapo's map says "Localização aproximada")
                "placement": ("exact" if level == 1 else "approximate") if _whole(level) else None,
                "parish": parish,
            }
        ),
    )


# The adapter


class CasaSapoAdapter(Chained):
    name = "casasapo"
    label = "Casa Sapo"
    country = "pt"
    impersonate = "safari"
    headers = HEADERS
    attribution = {"text": "Listings via Casa Sapo", "url": ORIGIN}

    @staticmethod
    def refused(status: int, text: str) -> bool:
        """Casa Sapo turning us away: HTTP 403 or 429 (its "Site Offline" page), or a page where JSON was expected."""
        return status in (403, 429) or (status == 200 and looks_like_a_page(text))

    def kinds(self, filters: Filters) -> tuple[int, ...]:
        return KINDS_ASKED.get(filters.type or "", (1, 2, 5))

    async def post(self, form: list[tuple[str, str]]) -> Any:
        """One form POST to the map's endpoint (`form` names its action), its JSON answer.

        Raises Blocked on 403, 429, an empty answer or a page, SourceError on other failures.
        """
        try:
            status, text = await self._fetch(DRAW, urlencode(form).encode(), FORM)
        except httpx.HTTPError as exc:
            raise SourceError(f"Casa Sapo request failed: {type(exc).__name__}") from exc
        if status in (403, 429):
            raise Blocked(f"Casa Sapo answered HTTP {status}")
        if status != 200:
            raise SourceError(f"Casa Sapo answered HTTP {status}")
        if looks_like_a_page(text) or not text.strip():
            raise Blocked("Casa Sapo answered with a page, not JSON")
        if self.on_answer:
            self.on_answer(DRAW + "?action=" + dict(form).get("action", ""), text)
        return self.json(text)

    @staticmethod
    def area_form(channel: str, ring: Ring) -> list[tuple[str, str]]:
        return [("bh", str(BUSINESS[channel])), ("action", "SAVESHAPE"), ("shapeid", ""), ("shape", wkt(ring)), ("pt", ""), ("EgoGUID", "")]

    @staticmethod
    def details_form(uids: list[str]) -> list[tuple[str, str]]:
        return [("action", "GETRE"), ("uids", ",".join(uids)), ("EgoGUID", "")]

    async def search(self, channel: str, ring: Ring, bbox: BBox, filters: Filters, region: RegionConfig) -> tuple[list[Listing], bool]:
        if channel not in BUSINESS:
            return [], False
        found, _ = adverts(await self.post(self.area_form(channel, ring)), self.kinds(filters))
        inside = prep(Polygon(ring))
        found = [a for a in found if inside.covers(Point(a["lng"], a["lat"]))]
        found.sort(key=lambda a: a["id"], reverse=True)  # the highest ids (the newer) first
        size = max(1, min(200, self.s.casasapo_batch))
        cap = max(1, self.s.casasapo_max_batches)
        if self.chain is not None and self.last_via:
            cap = self.chain.page_cap(self.last_via, cap)
        wanted = found[: size * cap]
        items: dict[str, dict[str, Any]] = {}
        for start in range(0, len(wanted), size):
            await self.pause()
            answer = await self.post(self.details_form([a["uid"] for a in wanted[start : start + size]]))
            if not isinstance(answer, list):
                raise SourceError("Casa Sapo's advert details are not a list")
            for item in answer:
                if isinstance(item, dict) and isinstance(item.get("uid"), str):
                    items.setdefault(item["uid"], item)
        homes = [h for a in wanted if (x := items.get(a["uid"])) is not None and (h := to_listing(a, x, channel, region)) is not None]
        return homes, len(found) > len(wanted)


def create(client: httpx.AsyncClient, s: Settings) -> CasaSapoAdapter:
    return CasaSapoAdapter(client, s)
