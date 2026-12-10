"""Inmuebles24 (inmuebles24.com), Mexico: homes to rent and for sale, by its website's drawn-area search.

`POST https://www.inmuebles24.com/rplis-api/postings` with the search as JSON, as the website's list sends it
(the Navent platform's `rplis` front end, shared with Zonaprop and Imovelweb; `682.js`, read 2026-12-09).
The drawn area goes in `coordenates`: the ring's points as "lat lon", joined by commas (the map's drawing
tool, `map_drawing.js`); the answer's `appliedFilters` echo it back as "Zona personalizada", widened by about
10 m, and every home in it came back inside (2026-12-09: a box of central Mexico City, 1,621 flats to rent).
`tipoDeOperacion` is 2 to rent and 1 to buy, `tipoDePropiedad` a comma-joined list of kinds (1 houses, 2 flats,
12 houses in a gated community), `habitacionesminimo`/`habitacionesmaximo` bedrooms, `preciomin`/`preciomax`
the price, `sort` "more_recent" the newest first, `pagina` the page. A page holds 30 homes.

The answer is `{"listPostings": [...], "paging": {"total", "totalPages", ...}, ...}`; each posting has its
`postingId`, `url` (its page, relative), `priceOperationTypes[].prices[]` (`currency` "MN" is pesos),
`mainFeatures` (CFT2 bedrooms, CFT3 bathrooms, CFT4 half bathrooms, CFT7 parking, CFT101 floor area m², CFT100
plot m², CFT5 age in years), `expenses` (maintenance a month), `realEstateType`, `postingType` (a
`DEVELOPMENT` is a new building's page: its price is where its units start), `postingLocation.address` (the
street, `visibility` EXACT where it is the advertiser's own point), the place's names, and its point
(`postingLocation.postingGeolocation.geolocation`), and `visiblePictures`. A home without a point is left out.

Coverage (2026-12-09, boxes of about 4 by 5 km, flats and houses): central Mexico City 2,699 for sale; central
Guadalajara 889 to rent; central Monterrey 1,334 to rent and 1,346 for sale. Casas y Terrenos, the fallback,
had 59 to rent in the same Monterrey box.

Terms: Inmuebles24's terms of use (help.inmuebles24.com, "Términos y Condiciones Generales de Uso", Grupo
QuintoAndar, read 2026-12-09) forbid "el uso o intento de uso de cualquier máquina, software, herramienta,
agente u otro mecanismo para navegar o buscar en el Sitio Web" other than its own search tools. Its
robots.txt (read 2026-12-09) disallows `/avisos-api/`, `/users-api/`, `/leads-api/` and others, not
`/rplis-api/`. Every request from the Mac (curl, then a Safari TLS fingerprint) was answered 403 with a
Cloudflare challenge ("Just a moment..."); through a Mexican residential IP (ProxyEmpire) the same request
answered 200. Andrew's rule (2026-12-08): getting round a block is a yes if it can't harm the service and our
limits stay low and strict (`budget_inmuebles24`, `pace_inmuebles24_s`). Transports: `transports_inmuebles24`
(a Mexican residential IP only: the direct route is known to be refused). A 403 or 429, or a page where JSON
was expected, is `Blocked`, and the service's breaker pauses the source.
"""

from __future__ import annotations

import math
import re
from typing import Any

import httpx
from shapely.geometry import Point, Polygon
from shapely.prepared import prep

from ..config import RegionConfig, Settings
from ..models import Filters, Listing, Units
from .base import BBox, Ring, SourceError
from .chained import Chained

ORIGIN = "https://www.inmuebles24.com"
SEARCH = ORIGIN + "/rplis-api/postings"
PHOTOS = "https://img10.naventcdn.com/avisos/"
OPERATION = {"buy": "1", "rent": "2"}
# Filters.type as Inmuebles24's kinds: 1 Casa, 2 Departamento, 12 Casa en condominio
KINDS_ASKED = {"flats": "2", "houses": "1,12"}
ALL_KINDS = "2,1,12"
# realEstateTypeId: ours, and filters.json's objectType tag. 33 to 35 are new buildings' pages
KINDS = {
    "1": ("house", "house"),
    "12": ("house", "house"),
    "2": ("flat", "apartment"),
    "34": ("flat", "apartment"),
    "33": ("house", "house"),
}
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) "
        "Version/18.1 Safari/605.1.15"
    ),
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "es-MX,es;q=0.9",
}
POST = {"X-Requested-With": "XMLHttpRequest", "Origin": ORIGIN, "Referer": ORIGIN + "/inmuebles-en-renta.html"}
# The rest of the website's search, as it sends it with nothing chosen
BLANK: dict[str, Any] = {
    "q": None, "direccion": None, "moneda": None, "preciomin": None, "preciomax": None, "services": "", "general": "",
    "searchbykeyword": "", "amenidades": "", "caracteristicasprop": None, "comodidades": "", "disposicion": None,
    "roomType": "", "outside": "", "areaPrivativa": "", "areaComun": "", "multipleRets": "", "subtipoDePropiedad": None,
    "garages": None, "antiguedad": None, "expensasminimo": None, "expensasmaximo": None, "habitacionesminimo": 0,
    "habitacionesmaximo": 0, "ambientesminimo": 0, "ambientesmaximo": 0, "banos": None, "superficieCubierta": 1,
    "idunidaddemedida": 1, "metroscuadradomin": None, "metroscuadradomax": None, "tipoAnunciante": "ALL",
    "grupoTipoDeMultimedia": "", "publicacion": None, "etapaDeDesarrollo": "", "auctions": None, "polygonApplied": None,
    "idInmobiliaria": None, "excludePostingContacted": "", "banks": "", "city": None, "province": None, "zone": None,
    "valueZone": None, "subZone": None,
}
# Pesos' code in the search (`moneda`) and the answers' name for them
PESOS_ID = "10"
PESOS = "MN"
PAGE_SIZE = 30
# The most points the area is sent with: a longer ring is simplified (homes are still cut to the exact one)
MAX_POINTS = 100
SQFT_PER_M2 = 10.7639
# its slug is the advert's title, with whatever the advertiser typed ("...-por-menos-de-$4-millones!-151829274.html")
_PAGE = re.compile(r"^/propiedades/(?:[a-z]+/)?[^\s\"'<>?#/\\]+-(\d{5,12})\.html$")
_PHOTO = re.compile(r"^[\w\-./]+\.(?:jpe?g|png|webp)$", re.I)
_ID = re.compile(r"^\d{5,12}$")


# The area


def _coord(v: float) -> str:
    return f"{v:.6f}".rstrip("0").rstrip(".")


def coordenates(ring: Ring) -> str:
    """The ring as the map's drawing tool sends it: "lat lon" points joined by commas, closed, at most
    MAX_POINTS (a longer ring is widened a little and simplified, so it still holds the whole area)."""
    points = list(ring)
    if len(points) > MAX_POINTS:
        shape = Polygon(points)
        tolerance = 1e-4
        while len(points) > MAX_POINTS:
            simpler = shape.buffer(tolerance).simplify(tolerance)
            points = list(simpler.exterior.coords) if isinstance(simpler, Polygon) else list(shape.envelope.exterior.coords)
            tolerance *= 2
    if points and points[0] != points[-1]:
        points.append(points[0])
    return ",".join(f"{_coord(lat)} {_coord(lon)}" for lon, lat in points)


# One answer


def postings(data: Any) -> tuple[list[dict[str, Any]], int]:
    """(the page's postings, how many the search found)."""
    if not isinstance(data, dict) or not isinstance(data.get("listPostings"), list):
        raise SourceError("Inmuebles24's answer has no listPostings")
    found = [p for p in data["listPostings"] if isinstance(p, dict)]
    paging = data.get("paging") if isinstance(data.get("paging"), dict) else {}
    total = paging.get("total")
    return found, total if isinstance(total, int) and not isinstance(total, bool) and total >= 0 else len(found)


# One home


def _number(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _text(v: Any) -> str | None:
    return " ".join(v.split()) if isinstance(v, str) and v.strip() else None


def _figure(v: Any) -> float | None:
    """A feature's value ("2", "80", "1.5"), when it is a positive number."""
    if _number(v):
        f = float(v)
    elif isinstance(v, str):
        try:
            f = float(v.strip().replace(",", ""))
        except ValueError:
            return None
    else:
        return None
    return f if f > 0 and math.isfinite(f) else None


def features(posting: dict[str, Any]) -> dict[str, float | None]:
    """The posting's main features by our names."""
    main = posting.get("mainFeatures") if isinstance(posting.get("mainFeatures"), dict) else {}

    def value(key: str) -> float | None:
        f = main.get(key)
        return _figure(f.get("value")) if isinstance(f, dict) else None

    age = main.get("CFT5")
    age_value = age.get("value") if isinstance(age, dict) else None
    return {
        "beds": value("CFT2"),
        "baths": value("CFT3"),
        "halfBaths": value("CFT4"),
        "parking": value("CFT7"),
        "m2": value("CFT101"),
        "plotM2": value("CFT100"),
        # "0" is a new home; a number of years otherwise
        "age": 0.0 if isinstance(age_value, str) and age_value.strip() == "0" else _figure(age_value),
    }


def price(posting: dict[str, Any], channel: str) -> tuple[float | None, str | None]:
    """(the price in pesos, or None; the price as the advert gives it when it is in another currency)."""
    for op in posting.get("priceOperationTypes") or []:
        if not isinstance(op, dict):
            continue
        kind = op.get("operationType") if isinstance(op.get("operationType"), dict) else {}
        if kind.get("operationTypeId") != OPERATION[channel]:
            continue
        prices = [p for p in op.get("prices") or [] if isinstance(p, dict) and _figure(p.get("amount"))]
        pesos = next((p for p in prices if p.get("currency") == PESOS), None)
        if pesos:
            return _figure(pesos["amount"]), None
        if prices:
            p = prices[0]
            return None, f"{_text(p.get('currency')) or ''} {_text(p.get('formattedAmount')) or p['amount']}".strip()
    return None, None


def page(url: Any) -> tuple[str, str] | None:
    """The posting's own page without tracking parameters, and its id; None when it isn't one."""
    if not isinstance(url, str):
        return None
    path = url.split("?", 1)[0].split("#", 1)[0]
    if path.startswith(ORIGIN):
        path = path[len(ORIGIN):]
    m = _PAGE.match(path)
    return (ORIGIN + path, m.group(1)) if m else None


def _photo(posting: dict[str, Any]) -> str | None:
    pictures = (posting.get("visiblePictures") or {}).get("pictures") if isinstance(posting.get("visiblePictures"), dict) else None
    for p in pictures or []:
        url = p.get("url730x532") or p.get("url360x266") if isinstance(p, dict) else None
        if isinstance(url, str):
            url = url.split("?", 1)[0]
            if url.startswith(PHOTOS) and _PHOTO.match(url[len(PHOTOS):]):
                return url
    return None


def _place(location: Any) -> list[str]:
    """The place's names, the smallest first: neighbourhood, municipality, state (not the country)."""
    names: list[str] = []
    while isinstance(location, dict) and len(names) < 4:
        name = _text(location.get("name"))
        if location.get("label") == "PAIS":
            break
        if name and name not in names:
            names.append(name)
        location = location.get("parent")
    return names


def to_listing(posting: dict[str, Any], channel: str, region: RegionConfig) -> Listing | None:
    """One home, or None without a point or a page of its own."""
    where = posting.get("postingLocation") if isinstance(posting.get("postingLocation"), dict) else {}
    geo = (where.get("postingGeolocation") or {}).get("geolocation") if isinstance(where.get("postingGeolocation"), dict) else None
    lat, lon = (geo.get("latitude"), geo.get("longitude")) if isinstance(geo, dict) else (None, None)
    if not (_number(lat) and _number(lon)) or (lat == 0 and lon == 0) or not (-90 <= lat <= 90 and -180 <= lon <= 180):
        return None
    found = page(posting.get("url"))
    if found is None:
        return None
    url, pid = found
    if not (isinstance(posting.get("postingId"), str) and _ID.match(posting["postingId"])):
        return None
    kind = posting.get("realEstateType") if isinstance(posting.get("realEstateType"), dict) else {}
    ours, tag = KINDS.get(str(kind.get("realEstateTypeId")), ("other", None))
    development = posting.get("postingType") == "DEVELOPMENT"
    amount, other_money = price(posting, channel)
    f = features(posting)
    baths = (f["baths"] or 0) + 0.5 * (f["halfBaths"] or 0) or None
    m2, plot = f["m2"], f["plotM2"]
    address = where.get("address") if isinstance(where.get("address"), dict) else {}
    places = _place(where.get("location"))
    expenses = posting.get("expenses") if isinstance(posting.get("expenses"), dict) else {}
    upkeep = _figure(expenses.get("amount")) if expenses.get("currency") in (PESOS, None) else None
    rent = channel == "rent"
    return Listing(
        id=f"inmuebles24:{posting['postingId']}",
        lat=lat,
        lon=lon,
        url=url,
        source="inmuebles24",
        price=None if development else amount,
        currency=region.currency if amount is not None else None,
        pricePeriod="month" if rent and amount is not None else None,
        units=Units(minPrice=amount) if development and amount is not None else None,
        beds=f["beds"],
        baths=baths,
        type=ours,
        address=", ".join(p for p in [_text(address.get("name")), *places[:2]] if p) or None,
        sqft=round(m2 * SQFT_PER_M2) if m2 else None,
        m2=m2,
        lotSqft=round(plot * SQFT_PER_M2) if plot and ours == "house" else None,
        status="Price on request" if amount is None and other_money is None else None,
        photo=_photo(posting),
        parking=f["parking"],
        hoa=upkeep,
        tags=[tag] if tag else None,
        extra={
            k: v
            for k, v in {
                "kind": _text(kind.get("name")),  # Departamentos, Casas, Casa en condominio, Desarrollos verticales
                "development": True if development else None,  # a new building's page: the price is where its units start
                "price": other_money,  # a price in another currency (USD), as the advert gives it
                "ageYears": f["age"],
                "plotM2": plot if ours == "house" else None,
                # EXACT: the advertiser's own address and point
                "placement": "exact" if address.get("visibility") == "EXACT" else ("approximate" if address.get("visibility") else None),
                "place": ", ".join(places) or None,
            }.items()
            if v is not None
        }
        or None,
    )


# The adapter


class Inmuebles24Adapter(Chained):
    name = "inmuebles24"
    label = "Inmuebles24"
    country = "mx"
    impersonate = "safari"
    headers = HEADERS
    attribution = {"text": "Listings via Inmuebles24", "url": ORIGIN}

    def body(self, channel: str, ring: Ring, filters: Filters, page: int = 1) -> dict[str, Any]:
        """The search: the drawn area, the kinds of home, the price and bedroom filters, the newest first, the page."""
        b = dict(BLANK)
        b.update(
            {
                "coordenates": coordenates(ring),
                "tipoDeOperacion": OPERATION[channel],
                "tipoDePropiedad": KINDS_ASKED.get(filters.type or "", ALL_KINDS),
                "sort": "more_recent",
                "pagina": page,
            }
        )
        if filters.minPrice is not None or filters.maxPrice is not None:
            b.update({"moneda": PESOS_ID, "preciomin": filters.minPrice and int(filters.minPrice),
                      "preciomax": filters.maxPrice and int(math.ceil(filters.maxPrice))})
        if filters.minBeds:
            b["habitacionesminimo"] = filters.minBeds
        if filters.maxBeds:
            b["habitacionesmaximo"] = filters.maxBeds
        return b

    async def pages(self, channel: str, ring: Ring, filters: Filters) -> tuple[list[dict[str, Any]], int]:
        """The search's postings, page after page, at most `inmuebles24_max_pages`: (postings, how many it found)."""
        found: dict[str, dict[str, Any]] = {}
        total, page = 0, 0
        cap = max(1, self.s.inmuebles24_max_pages)
        if self.chain is not None and self.last_via:
            cap = self.chain.page_cap(self.last_via, cap)
        while page < cap:
            if page:
                await self.pause()
            page += 1
            items, total = postings(self.json(await self.fetch(SEARCH, self.body(channel, ring, filters, page), POST)))
            before = len(found)
            for p in items:
                if isinstance(p.get("postingId"), str):
                    found.setdefault(p["postingId"], p)
            if len(found) >= total or len(found) == before or len(items) < PAGE_SIZE:
                break
        return list(found.values()), total

    async def search(self, channel: str, ring: Ring, bbox: BBox, filters: Filters, region: RegionConfig) -> tuple[list[Listing], bool]:
        if channel not in OPERATION:
            return [], False
        found, total = await self.pages(channel, ring, filters)
        inside = prep(Polygon(ring))
        homes = [h for p in found if (h := to_listing(p, channel, region)) is not None and inside.covers(Point(h.lon, h.lat))]
        return homes, total > len(found)


def create(client: httpx.AsyncClient, s: Settings) -> Inmuebles24Adapter:
    return Inmuebles24Adapter(client, s)
