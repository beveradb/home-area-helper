"""ImmoScout24 (immobilienscout24.de), Germany: homes to rent and for sale, by the API behind its apps.

`POST https://api.mobile.immobilienscout24.de/search/list?searchType=shape&shape=<polyline>
&realestatetype=apartmentrent,houserent&pagesize=100&pagenumber=1` with the body
`{"supportedResultListTypes": [], "userData": {}}` and the app's User-Agent (`ImmoScout_<app>_<os>_._`)
answers `{"totalResults", "numberOfPages", "resultListItems": [{"type": "EXPOSE_RESULT", "item": {...}}]}`.
`shape` is the area as a Google encoded polyline, latitude first, precision 5, not closed (the form
the website's drawn-area searches send it on in, `lastSearchApiUrl`); every home with a point came
back inside it (2026-12-08: a cell of central Berlin, 599 to rent and 1,982 for sale). A page holds
at most 100. `realestatetype` takes a comma-joined list (flats and houses together), `price` and
`numberofrooms` a range "min-max" with either side left out, `sorting=-firstactivation` puts the newest
first, and `exclusioncriteria=swapflat` leaves out flat swaps (the website's default for rentals). Each
was seen to narrow the answer (2026-12-08). A parameter a type doesn't take is refused with 412.

Each home (`item`) has `address {line, lat, lon, postcode}`, `attributes` (three texts with empty
labels: "1.600 €", "49,13 m²", "2,5 Zi."), `realEstateType`, `titlePicture`, `published` ("vor 3
Stunden"), `isPrivate` and, for the newest, `paywallListing` (open only to paying members for a few
days). **About half the homes have no point** (the landlord shows only the postcode: 36 of 100 rentals
in central Berlin, 53 of 76 homes for sale in Köpenick): those are left out, as a postcode's middle is
too far from the home to show on a map. A rent is the cold rent (Kaltmiete, before service charges;
checked against one home's exposé). German homes are counted in rooms (Zimmer), the living room among
them and kitchen and bathroom not: a home's `beds` is its whole rooms less one, and the bedroom filters
go upstream as rooms. Builders' catalogue houses (`NEW_HOME_BUILDER_RESULT`, "Bauen mit ...") have no
point or plot and are left out.

Terms: ImmoScout24's terms of use (www.immobilienscout24.de/agb/nutzungsagb.html, 8.2, read
2026-12-08) say automated queries by scripts, bots or crawlers are not allowed ("Eine automatisierte
Abfrage durch Skripte, Bots, Crawler, o.ä. ... sind nicht gestattet"). The website's robots.txt
allows its searches (`/Suche/`) to every robot; the API's host has no robots.txt (404). The API
answered plain requests (no bot check, 2026-12-08). Andrew's rule (2026-12-08): getting round a block
is a yes if it can't harm the service and our limits stay strict and low (`budget_immoscout`,
`pace_immoscout_s`). Transports: `transports_immoscout` (direct, then a German residential IP).
"""

from __future__ import annotations

import math
import re
from typing import Any
from urllib.parse import quote

import httpx
from shapely.geometry import Point, Polygon
from shapely.prepared import prep

from ..config import RegionConfig, Settings
from ..models import Filters, Listing
from .base import BBox, Ring, SourceError
from .chained import Chained

ORIGIN = "https://www.immobilienscout24.de"
SEARCH = "https://api.mobile.immobilienscout24.de/search/list"
PAGE = ORIGIN + "/expose/{id}"
PHOTOS = "https://pictures.immobilienscout24.de/"
# The app's version, as the search expects it: another answers 200 with an empty page (fredy's notes)
APP_AGENT = "ImmoScout_28.9_27.2_._"
# The answer's texts follow Accept-Language ("1.145 €", "2 Zi." in German; "€1,145", "2 rms" in English, the
# browser default): German is asked for, and either is read
HEADERS = {"User-Agent": APP_AGENT, "Accept": "application/json", "Accept-Language": "de-DE,de;q=0.9"}
BODY = {"supportedResultListTypes": [], "userData": {}}
SQFT_PER_M2 = 10.7639
CHANNEL = {"rent": "rent", "buy": "buy"}
ASKED = {"flats": ("apartment",), "houses": ("house",)}
# realEstateType: ours, and filters.json's objectType tag
KINDS = {
    "apartmentrent": ("flat", "apartment"),
    "apartmentbuy": ("flat", "apartment"),
    "houserent": ("house", "house"),
    "housebuy": ("house", "house"),
}
PHOTO_SIZE = "400x300"
_ID = re.compile(r"^\d{4,12}$")
_PHOTO = re.compile(r"^[\w\-./=?&%]+$")
_NUMBER = re.compile(r"\d[\d.]*(?:,\d+)?")
_NUMBER_EN = re.compile(r"\d[\d,]*(?:\.\d+)?")
_ROOMS = re.compile(r"\b(Zi(\.|mmer)?|rms|rooms?)(\b|$)")
_ROOMS_EN = re.compile(r"\b(rms|rooms?)\b")
_AGO = re.compile(r"^vor (einer|einem|\d+) (Minute|Minuten|Stunde|Stunden|Tag|Tagen)$")
_AGO_EN = re.compile(r"^(an?|\d+) (minute|minutes|hour|hours|day|days) ago$")


# The area


def _encode_value(v: int) -> str:
    v = ~(v << 1) if v < 0 else v << 1
    out = ""
    while v >= 0x20:
        out += chr((0x20 | (v & 0x1F)) + 63)
        v >>= 5
    return out + chr(v + 63)


def shape(ring: Ring) -> str:
    """The ring as a Google encoded polyline, latitude first, precision 5, the closing point left off."""
    points = list(ring)
    if len(points) > 1 and points[0] == points[-1]:
        points = points[:-1]
    out, last_lat, last_lon = "", 0, 0
    for lon, lat in points:
        la, lo = round(lat * 1e5), round(lon * 1e5)
        out += _encode_value(la - last_lat) + _encode_value(lo - last_lon)
        last_lat, last_lon = la, lo
    return out


# One answer


def results(data: Any) -> tuple[list[dict[str, Any]], int, int]:
    """(the page's homes, how many entries the page held, how many the search found)."""
    if not isinstance(data, dict) or not isinstance(data.get("resultListItems"), list):
        raise SourceError("ImmoScout24 answer has no resultListItems")
    entries = [e for e in data["resultListItems"] if isinstance(e, dict)]
    homes = [e["item"] for e in entries if e.get("type") == "EXPOSE_RESULT" and isinstance(e.get("item"), dict)]
    total = data.get("totalResults")
    return homes, len(entries), total if isinstance(total, int) and not isinstance(total, bool) and total >= 0 else len(homes)


# One home


def _number(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _text(v: Any) -> str | None:
    return " ".join(v.split()) if isinstance(v, str) and v.strip() else None


def figure(text: str | None, english: bool = False) -> float | None:
    """A number in a text, German by default: "1.400.434 €" is 1400434, "49,13 m²" is 49.13, "2,5 Zi." is 2.5;
    in English "€1,400,434", "49.13 m²", "2.5 rms"."""
    if not text:
        return None
    m = (_NUMBER_EN if english else _NUMBER).search(text)
    if not m:
        return None
    try:
        value = float(m.group(0).replace(",", "") if english else m.group(0).replace(".", "").replace(",", "."))
    except ValueError:
        return None
    return value if value > 0 and math.isfinite(value) else None


def attributes(item: dict[str, Any]) -> tuple[float | None, float | None, float | None]:
    """(price, m², rooms) from the item's unlabelled attribute texts, told apart by their units."""
    texts = [a.get("value") for a in item.get("attributes") or [] if isinstance(a, dict) and isinstance(a.get("value"), str)]
    # English puts the euro sign first and counts "rms"
    english = any(t.strip().startswith("€") or _ROOMS_EN.search(t) for t in texts)

    def by(unit: re.Pattern[str]) -> float | None:
        return next((figure(t, english) for t in texts if unit.search(t)), None)

    return by(re.compile("€")), by(re.compile("m²")), by(_ROOMS)


def days_ago(text: Any) -> int | None:
    """Days since the home was listed, where `published` says it to the day: "vor 3 Stunden" is 0, "vor 5 Tagen" 5
    ("3 hours ago", "5 days ago" in English).
    Months and years ("vor einem Monat") are too rough to count, and give None."""
    m = _AGO.match(_text(text) or "") or _AGO_EN.match(_text(text) or "")
    if not m:
        return None
    n = int(m.group(1)) if m.group(1).isdigit() else 1
    return n if m.group(2).startswith(("Tag", "day")) else 0


def _photo(item: dict[str, Any]) -> str | None:
    pictures = [p for p in item.get("pictures") or [] if isinstance(p, dict) and isinstance(p.get("urlScaleAndCrop"), str)]
    if pictures:
        url = pictures[0]["urlScaleAndCrop"].replace("%WIDTH%x%HEIGHT%", PHOTO_SIZE)
    else:
        title = item.get("titlePicture") if isinstance(item.get("titlePicture"), dict) else {}
        url = title.get("full") or title.get("preview")
        url = url.replace(">", "%3E") if isinstance(url, str) else None
    return url if url and url.startswith(PHOTOS) and _PHOTO.match(url[len(PHOTOS):]) else None


def to_listing(item: dict[str, Any], channel: str, region: RegionConfig) -> Listing | None:
    """One home, or None when it has no point of its own or no page."""
    a = item.get("address") if isinstance(item.get("address"), dict) else {}
    lat, lon = a.get("lat"), a.get("lon")
    if not (_number(lat) and _number(lon)):
        return None
    hid = item.get("id")
    if not isinstance(hid, str) or not _ID.match(hid):
        return None
    ours, tag = KINDS.get(item.get("realEstateType") or "", ("other", None))
    price, m2, rooms = attributes(item)
    paywall = item.get("paywallListing") if isinstance(item.get("paywallListing"), dict) else {}
    energy = _text(item.get("energyEfficiencyClass"))
    return Listing(
        id=f"immoscout:{hid}",
        lat=lat,
        lon=lon,
        url=PAGE.format(id=hid),
        source="immoscout",
        price=price,
        currency=region.currency if price is not None else None,
        pricePeriod="month" if channel == "rent" and price is not None else None,
        beds=max(0, math.floor(rooms) - 1) if rooms else None,
        type=ours,
        address=_text(a.get("line")),
        sqft=round(m2 * SQFT_PER_M2) if m2 else None,
        m2=m2,
        daysOnMarket=days_ago(item.get("published")),
        status="Price on request" if price is None else None,
        photo=_photo(item),
        tags=[tag] if tag else None,
        extra={
            k: v
            for k, v in {
                "rooms": rooms,  # Zimmer, the living room among them
                "rent": "cold" if channel == "rent" and price is not None else None,  # Kaltmiete, before service charges
                "energyClass": energy.upper() if energy and len(energy) <= 4 else None,
                "listed": _text(item.get("published")),  # "vor 3 Stunden", as the source says it
                "private": True if item.get("isPrivate") is True else None,  # a private landlord or seller
                # open only to ImmoScout24's paying members for the first days
                "membersOnly": True if paywall.get("active") is True else None,
            }.items()
            if v is not None
        }
        or None,
    )


# The adapter


def _range(low: float | None, high: float | None) -> str | None:
    if low is None and high is None:
        return None
    return f"{'' if low is None else f'{low:.1f}'}-{'' if high is None else f'{high:.1f}'}"


class ImmoscoutAdapter(Chained):
    name = "immoscout"
    label = "ImmoScout24"
    country = "de"
    impersonate = "chrome"
    headers = HEADERS
    attribution = {"text": "Listings via ImmoScout24", "url": ORIGIN}

    def build_url(self, channel: str, ring: Ring, filters: Filters, page: int = 1) -> str:
        """The search's address: the ring, the kinds of home, the price and room filters, the page."""
        kinds = ASKED.get(filters.type or "", ("apartment", "house"))
        params: list[tuple[str, str | None]] = [
            ("searchType", "shape"),
            ("shape", shape(ring)),
            ("realestatetype", ",".join(k + CHANNEL[channel] for k in kinds)),
            ("exclusioncriteria", "swapflat" if channel == "rent" else None),
            ("price", _range(filters.minPrice, filters.maxPrice)),
            # beds are whole rooms less one, so "2 bedrooms at most" is up to 3.5 rooms
            ("numberofrooms", _range(None if filters.minBeds is None else filters.minBeds + 1.0,
                                     None if filters.maxBeds is None else filters.maxBeds + 1.5)),
            ("sorting", "-firstactivation"),
            ("pagesize", str(max(1, min(100, self.s.immoscout_page_size)))),
            ("pagenumber", str(page)),
        ]
        return SEARCH + "?" + "&".join(f"{k}={quote(v, safe=',.-')}" for k, v in params if v is not None)

    async def raw(self, channel: str, ring: Ring, bbox: BBox, filters: Filters, region: RegionConfig) -> str:
        """One request, the first page: the body as the source sent it (the probe, cli.py)."""
        return await self.fetch(self.build_url(channel, ring, filters), BODY)

    def parse(self, channel: str, body: str, region: RegionConfig) -> tuple[list[Listing], bool]:
        found, _, total = results(self.json(body))
        return [h for item in found if (h := to_listing(item, channel, region)) is not None], total > len(found)

    async def pages(self, channel: str, ring: Ring, filters: Filters) -> tuple[list[dict[str, Any]], int, int]:
        """The search's homes, page after page: (homes, how many the search found, pages fetched)."""
        found: dict[Any, dict[str, Any]] = {}
        total, page, seen = 0, 0, 0
        size = max(1, min(100, self.s.immoscout_page_size))
        while page < max(1, self.s.immoscout_max_pages):
            if page:
                await self.pause()
            page += 1
            items, entries, total = results(self.json(await self.fetch(self.build_url(channel, ring, filters, page), BODY)))
            seen += entries
            before = len(found)
            for item in items:
                found.setdefault(item.get("id"), item)
            if seen >= total or len(found) == before or entries < size:
                break
        return list(found.values()), total, page

    async def search(self, channel: str, ring: Ring, bbox: BBox, filters: Filters, region: RegionConfig) -> tuple[list[Listing], bool]:
        if channel not in CHANNEL:
            return [], False
        found, total, _ = await self.pages(channel, ring, filters)
        inside = prep(Polygon(ring))
        homes = [h for item in found if (h := to_listing(item, channel, region)) is not None and inside.covers(Point(h.lon, h.lat))]
        return homes, total > len(found)


def create(client: httpx.AsyncClient, s: Settings) -> ImmoscoutAdapter:
    return ImmoscoutAdapter(client, s)
