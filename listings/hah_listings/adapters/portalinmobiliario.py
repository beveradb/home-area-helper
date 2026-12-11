"""Portal Inmobiliario (portalinmobiliario.com, Mercado Libre's), Chile: homes to rent and for sale, by its map.

`GET https://www.portalinmobiliario.com/<arriendo|venta>/<departamento|casa>/_DisplayType_M_item*location_lat:<south>*<north>,lon:<west>*<east>`
is the website's own map view of a box (Mercado Libre's scheme; the next pages put `_Desde_101`, `_Desde_201`
before `_DisplayType_M`). It is a server-rendered page, about 1.4 MB, whose state is a script `_n.ctx.r={...}`:
`appProps.pageProps.initialState` holds `results` (100 a page), each a `polycard` with `metadata` (`id` "MLC…",
`url` the advert's page without its scheme, `latitude`/`longitude` as strings, `domain_id`
"MLC-APARTMENTS_FOR_RENT", "MLC-DEVELOPMENT_APARTMENTS_FOR_RENT", "MLC-HOUSES_FOR_SALE" …), `pictures` (ids
for the page's `polycard_context.picture_template`, on http2.mlstatic.com) and `components`: the title, the
price (`current_price` {value, currency}: CLP pesos, CLF the UF, USD; `prefix` "Desde" on a new building's
page, whose figures are ranges) and `attributes_list` ("2 dormitorios", "1 a 2 baños", "33 - 68 m² útiles").
`available_currencies.conversions` gives the page's own rates (`clf_clp`, `usd_clp`): a price in UF or dollars
is turned into pesos at them, to the thousand, and kept as written in `extra.price`. How many the box holds is
`melidata_track.event_data.total`.

Coverage (2026-12-10, the box -70.62 to -70.60, -33.44 to -33.42, Providencia): 417 flats to rent, the 100
on the first page all inside the box (66 priced in pesos, 34 in UF).

Terms and the block: Mercado Libre's terms forbid automated access. A plain request from the Mac is sent to
its captcha wall (2026-12-08). Of three requests on 2026-12-10, the first, through a Chilean residential IP
(ProxyEmpire) with a Safari TLS fingerprint, was answered with the map page; the second, from another
Chilean IP, and one through Firecrawl ("enhanced") were sent to `/captcha/wall/web-risk-verification`, and
inmuebles.mercadolibre.cl answered a proof-of-work bot check. So it is Chile's second source, after
Goplaceit: a page without the state (the wall, the check) is `Blocked` and the breaker rests it. Andrew's rule
(2026-12-08): getting round a block is a yes if it can't harm the service and our limits stay low and strict:
`budget_portalinmobiliario` lookups a day, one page of each kind of home a lookup
(`portalinmobiliario_max_pages`), `pace_portalinmobiliario_s` apart. Transports:
`transports_portalinmobiliario` (a Chilean residential IP only).
"""

from __future__ import annotations

import json
import math
import re
from typing import Any

import httpx
from shapely.geometry import Point, Polygon
from shapely.prepared import prep

from ..config import RegionConfig, Settings
from ..models import Filters, Listing, Units
from .base import BBox, Blocked, Ring, SourceError
from .chained import Chained

ORIGIN = "https://www.portalinmobiliario.com"
CHANNEL = {"rent": "arriendo", "buy": "venta"}
KINDS_ASKED = {"flats": ["departamento"], "houses": ["casa"]}
ALL_KINDS = ["departamento", "casa"]
PAGE_SIZE = 100
MARK = "_n.ctx.r="
PHOTOS = "https://http2.mlstatic.com/"
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) "
        "Version/18.1 Safari/605.1.15"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "es-CL,es;q=0.9",
}
SQFT_PER_M2 = 10.7639
SYMBOL = {"CLF": "UF", "USD": "US$"}
_PAGE = re.compile(r"^(?:www\.)?portalinmobiliario\.com/(MLC-(\d{6,13})-[\w\-]*-_JM)$")
_ID = re.compile(r"^MLC(\d{6,13})$")
_PICTURE = re.compile(r"^\d+-MLC\d+_\d+$")
_SLUG = re.compile(r"^[-a-z0-9]*$")
_RANGE = r"(\d+)(?:\s*a\s*(\d+))?"
_BEDS = re.compile(_RANGE + r"\s*dormitorio", re.I)
_BATHS = re.compile(_RANGE + r"\s*baño", re.I)
_AREA = re.compile(r"([\d.,]+)(?:\s*-\s*([\d.,]+))?\s*m²\s*(útiles|totales)", re.I)


# The search


def _coord(v: float) -> str:
    return f"{v:.6f}".rstrip("0").rstrip(".")


def build_url(channel: str, kind: str, bbox: BBox, page: int = 1) -> str:
    """The map view of the box: one channel, one kind of home, one page (100 homes each)."""
    west, south, east, north = bbox
    start = f"_Desde_{(page - 1) * PAGE_SIZE + 1}" if page > 1 else ""
    return (f"{ORIGIN}/{CHANNEL[channel]}/{kind}/{start}_DisplayType_M_item*location_lat:{_coord(south)}*{_coord(north)},"
            f"lon:{_coord(west)}*{_coord(east)}")


# One answer


def state(text: str) -> dict[str, Any]:
    """The page's search state (`initialState`); Blocked when the page has none (a wall or a check)."""
    i = text.find(MARK)
    if i < 0:
        raise Blocked("Portal Inmobiliario answered without its search state")
    try:
        data, _ = json.JSONDecoder().raw_decode(text, i + len(MARK))
    except ValueError as exc:
        raise SourceError("Portal Inmobiliario's search state is not JSON") from exc
    st = (((data or {}).get("appProps") or {}).get("pageProps") or {}).get("initialState") if isinstance(data, dict) else None
    if not isinstance(st, dict) or not isinstance(st.get("results"), list):
        raise SourceError("Portal Inmobiliario's search state has no results")
    return st


def cards(st: dict[str, Any]) -> tuple[list[dict[str, Any]], int, dict[str, float], str | None]:
    """(the page's cards, how many the box holds, the page's rates to pesos, its picture template)."""
    found = [r["polycard"] for r in st["results"] if isinstance(r, dict) and isinstance(r.get("polycard"), dict)]
    event = (st.get("melidata_track") or {}).get("event_data") if isinstance(st.get("melidata_track"), dict) else None
    total = event.get("total") if isinstance(event, dict) else None
    conv = (st.get("available_currencies") or {}).get("conversions") if isinstance(st.get("available_currencies"), dict) else None
    rates = {"CLP": 1.0}
    for cur, key in (("CLF", "clf_clp"), ("USD", "usd_clp")):
        r = conv.get(key) if isinstance(conv, dict) else None
        if _number(r) and r > 0:
            rates[cur] = float(r)
    ctx = st.get("polycard_context") if isinstance(st.get("polycard_context"), dict) else {}
    template = ctx.get("picture_template") if isinstance(ctx.get("picture_template"), str) else None
    return found, total if _number(total) and total >= 0 else len(found), rates, template


# One home


def _number(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _text(v: Any) -> str | None:
    return " ".join(v.split()) if isinstance(v, str) and v.strip() else None


def _float(v: Any) -> float | None:
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return f if math.isfinite(f) else None


def _m2(v: str) -> float | None:
    """A Chilean figure: "1.250" is 1250, "45,5" is 45.5."""
    f = _float(v.replace(".", "").replace(",", "."))
    return f if f and f > 0 else None


def figures(texts: list[Any]) -> dict[str, tuple[float, float] | None]:
    """The card's attributes as (low, high): bedrooms, bathrooms, floor area (útiles) and total area (m²)."""
    out: dict[str, tuple[float, float] | None] = {"beds": None, "baths": None, "m2": None, "totalM2": None}
    for t in texts:
        if not isinstance(t, str):
            continue
        for key, rx in (("beds", _BEDS), ("baths", _BATHS)):
            if out[key] is None and (m := rx.search(t)):
                out[key] = (float(m.group(1)), float(m.group(2) or m.group(1)))
        if m := _AREA.search(t):
            low, high = _m2(m.group(1)), _m2(m.group(2) or m.group(1))
            key = "m2" if m.group(3).lower() == "útiles" else "totalM2"
            if low and high and out[key] is None:
                out[key] = (low, high)
    return out


def page(meta: dict[str, Any]) -> tuple[str, str] | None:
    """The advert's own page and its id; None when it isn't one."""
    url = meta.get("url")
    m = _PAGE.match(url.split("#", 1)[0].split("?", 1)[0]) if isinstance(url, str) else None
    if not m or meta.get("id") != f"MLC{m.group(2)}":
        return None
    return f"{ORIGIN}/{m.group(1)}", meta["id"]


def photo(card: dict[str, Any], template: str | None) -> str | None:
    """The first picture, 400 pixels wide, by the page's own template."""
    pics = card.get("pictures") if isinstance(card.get("pictures"), dict) else {}
    first = next((p for p in pics.get("pictures") or [] if isinstance(p, dict)), None)
    pid = first.get("id") if first else None
    slug = pics.get("sanitized_title") if isinstance(pics.get("sanitized_title"), str) else ""
    square = pics.get("square") if isinstance(pics.get("square"), str) and pics["square"].isalpha() else "Q"
    if not (template and template.startswith(PHOTOS) and isinstance(pid, str) and _PICTURE.match(pid) and _SLUG.match(slug)):
        return None
    return (template.replace("{square}", square).replace("{2x}", "").replace("{id}", pid)
            .replace("{size}", "C").replace("{sanitized_title}", slug))


def price(card: dict[str, Any], rates: dict[str, float]) -> tuple[float | None, str | None, bool]:
    """(the price in pesos, the price as written when it isn't in pesos, whether it is a "from" price)."""
    comp = next((c for c in card.get("components") or [] if isinstance(c, dict) and c.get("type") == "price"), None)
    p = comp.get("price") if comp and isinstance(comp.get("price"), dict) else {}
    cur = p.get("current_price") if isinstance(p.get("current_price"), dict) else {}
    value, currency = cur.get("value"), cur.get("currency")
    from_price = isinstance(p.get("prefix"), dict) and _text(p["prefix"].get("text")) == "Desde"
    if not (_number(value) and value > 0) or currency not in rates:
        return None, None, from_price
    if currency == "CLP":
        return float(value), None, from_price
    written = f"{SYMBOL.get(currency, currency)} {value:,.2f}".rstrip("0").rstrip(".")
    return float(round(value * rates[currency], -3)) or None, written, from_price


def to_listing(card: dict[str, Any], channel: str, region: RegionConfig, rates: dict[str, float],
               template: str | None = None) -> Listing | None:
    """One home, or None without a point or a page of its own."""
    meta = card.get("metadata") if isinstance(card.get("metadata"), dict) else {}
    lat, lon = _float(meta.get("latitude")), _float(meta.get("longitude"))
    if lat is None or lon is None or (lat == 0 and lon == 0) or not (-90 <= lat <= 90 and -180 <= lon <= 180):
        return None
    found = page(meta)
    if found is None:
        return None
    url, mid = found
    domain = meta.get("domain_id") if isinstance(meta.get("domain_id"), str) else ""
    ours, tag = ("flat", "apartment") if "APARTMENTS" in domain else ("house", "house") if "HOUSES" in domain else ("other", None)
    amount, written, from_price = price(card, rates)
    development = from_price or "DEVELOPMENT" in domain
    comps = {c.get("type"): c for c in card.get("components") or [] if isinstance(c, dict)}
    attrs = (comps.get("attributes_list") or {}).get("attributes_list") or {}
    f = figures(attrs.get("texts") or [] if isinstance(attrs, dict) else [])
    beds, baths, area, total = f["beds"], f["baths"], f["m2"], f["totalM2"]
    m2 = area[0] if area else None
    title = ((comps.get("title") or {}).get("title") or {}).get("text")
    ranged = development or any(r and r[0] != r[1] for r in (beds, baths, area))
    rent = channel == "rent"
    return Listing(
        id=f"portalinmobiliario:{mid}",
        lat=lat,
        lon=lon,
        url=url,
        source="portalinmobiliario",
        price=None if development else amount,
        currency=region.currency if amount is not None else None,
        pricePeriod="month" if rent and amount is not None else None,
        units=Units(minPrice=amount, minBeds=beds[0] if beds else None, maxBeds=beds[1] if beds else None) if ranged and (amount or beds) else None,
        beds=None if ranged or not beds else beds[0] or None,
        baths=None if ranged or not baths else baths[0] or None,
        type=ours,
        sqft=round(m2 * SQFT_PER_M2) if m2 and not ranged else None,
        m2=m2 if not ranged else None,
        lotSqft=round(total[0] * SQFT_PER_M2) if total and ours == "house" and not ranged else None,
        status="Price on request" if amount is None and written is None else None,
        photo=photo(card, template),
        remarks=_text(title),
        tags=[tag] if tag else None,
        extra={
            k: v
            for k, v in {
                "development": True if development else None,  # a new building's page: its figures are ranges, the price where units start
                "price": written,  # the price as written, when not in pesos (UF, dollars)
                "m2Range": f"{area[0]:g}-{area[1]:g}" if ranged and area else None,
            }.items()
            if v is not None
        }
        or None,
    )


# The adapter


class PortalInmobiliarioAdapter(Chained):
    name = "portalinmobiliario"
    label = "Portal Inmobiliario"
    country = "cl"
    impersonate = "safari"
    headers = HEADERS
    attribution = {"text": "Listings via Portal Inmobiliario", "url": ORIGIN}

    @staticmethod
    def refused(status: int, text: str) -> bool:
        """Mercado Libre turning us away: HTTP 403 or 429, or a page without the search state (its wall, its check)."""
        return status in (403, 429) or (status == 200 and MARK not in text)

    async def fetch(self, url: str, body: Any = None, headers: dict[str, str] | None = None) -> str:
        """The page. Raises Blocked on 403, 429 or a page without the search state, SourceError on other failures."""
        try:
            status, text = await self._fetch(url, None, None)
        except httpx.HTTPError as exc:
            raise SourceError(f"Portal Inmobiliario request failed: {type(exc).__name__}") from exc
        if status in (403, 429):
            raise Blocked(f"Portal Inmobiliario answered HTTP {status}")
        if status != 200:
            raise SourceError(f"Portal Inmobiliario answered HTTP {status}")
        if MARK not in text:
            raise Blocked("Portal Inmobiliario answered without its search state (a captcha wall or a bot check)")
        if self.on_answer:
            self.on_answer(url, text)
        return text

    async def search(self, channel: str, ring: Ring, bbox: BBox, filters: Filters, region: RegionConfig) -> tuple[list[Listing], bool]:
        if channel not in CHANNEL:
            return [], False
        inside = prep(Polygon(ring))
        homes: dict[str, Listing] = {}
        capped, asked = False, 0
        for kind in KINDS_ASKED.get(filters.type or "", ALL_KINDS):
            pages = max(1, self.s.portalinmobiliario_max_pages)
            p, seen, more = 0, 0, False
            while p < pages:
                if asked:
                    await self.pause()
                p += 1
                asked += 1
                found, total, rates, template = cards(state(await self.fetch(build_url(channel, kind, bbox, p))))
                if self.chain is not None and self.last_via:
                    pages = self.chain.page_cap(self.last_via, pages)
                before = len(homes)
                for c in found:
                    h = to_listing(c, channel, region, rates, template)
                    if h is not None and inside.covers(Point(h.lon, h.lat)):
                        homes.setdefault(h.id, h)
                seen += len(found)
                more = total > seen
                if not more or len(found) < PAGE_SIZE or len(homes) == before:
                    break
            capped = capped or more
        return list(homes.values()), capped


def create(client: httpx.AsyncClient, s: Settings) -> PortalInmobiliarioAdapter:
    return PortalInmobiliarioAdapter(client, s)
