"""Inmuebles24: the recorded answers, the area's points, the search sent, pages, refusals and the region.

The fixtures are Inmuebles24's answers of 2026-12-09 (through a Mexican residential IP) for the cell
-99.20 to -99.15, 19.40 to 19.45 (Roma, Condesa, Juárez, Polanco in Mexico City), flats and houses, newest
first: the first page to rent (2,702 homes in the area) and for sale (4,138), cut to eight postings each and
the fields read (no publishers, phone numbers or WhatsApp links). `inmuebles24_challenge.html` is the
Cloudflare challenge the same request got from the Mac without the proxy (HTTP 403).
"""

import json
import math
from dataclasses import replace

import httpx
import pytest
from shapely.geometry import Polygon

from conftest import fixture_json, fixture_text
from fakes import FakeClock, box, make_deps
from hah_listings.adapters.base import Blocked, SourceError
from hah_listings.adapters.inmuebles24 import (
    MAX_POINTS,
    POST,
    SEARCH,
    Inmuebles24Adapter,
    coordenates,
    features,
    page,
    postings,
    price,
    to_listing,
)
from hah_listings.catalogue import CATALOGUE
from hah_listings.config import REGIONS, Settings
from hah_listings.models import Filters, SearchRequest
from hah_listings.service import lookup

S = Settings()
MX = REGIONS["mx"]
RING = [(-99.20, 19.40), (-99.15, 19.40), (-99.15, 19.45), (-99.20, 19.45), (-99.20, 19.40)]
BBOX = (-99.20, 19.40, -99.15, 19.45)


class Answers:
    def __init__(self, *answers):
        self.answers = list(answers)
        self.asked: list[str] = []
        self.bodies: list[dict] = []
        self.headers: list[dict[str, str] | None] = []

    async def __call__(self, url, body, headers):
        self.asked.append(url)
        self.bodies.append(json.loads(body))
        self.headers.append(headers)
        return self.answers.pop(0)


def adapter(fetch, s=S, slept=None) -> Inmuebles24Adapter:
    async def sleep(seconds):
        (slept if slept is not None else []).append(seconds)

    return Inmuebles24Adapter(httpx.AsyncClient(), s, fetch=fetch, sleep=sleep, rng=lambda a, b: 0.0)


def recorded(channel):
    return 200, fixture_text(f"inmuebles24_{'rent' if channel == 'rent' else 'sale'}_cdmx.json")


def posting(n, **kw):
    """A posting in the cell, its own point and page."""
    p = {
        "postingId": str(100000 + n),
        "url": f"/propiedades/clasificado/alclapin-departamento-{100000 + n}.html",
        "priceOperationTypes": [{"operationType": {"name": "Renta", "operationTypeId": "2"},
                                 "prices": [{"currency": "MN", "amount": 20000, "formattedAmount": "20,000"}]}],
        "mainFeatures": {"CFT2": {"label": "Recámaras", "value": "2"}},
        "realEstateType": {"name": "Departamentos", "realEstateTypeId": "2"},
        "postingType": "PROPERTY",
        "postingLocation": {"address": {"name": "Calle 1", "visibility": "EXACT"},
                            "postingGeolocation": {"geolocation": {"latitude": 19.42, "longitude": -99.17}}},
    }
    p.update(kw)
    return p


def answer(items, total=None):
    return 200, json.dumps({"listPostings": items, "paging": {"total": len(items) if total is None else total}})


def test_the_area_is_latitude_first_closed_and_kept_short():
    assert coordenates(RING) == "19.4 -99.2,19.4 -99.15,19.45 -99.15,19.45 -99.2,19.4 -99.2"
    assert coordenates(RING[:-1]) == coordenates(RING)
    # a ring of 400 points goes as at most MAX_POINTS, and still holds the whole area
    circle = Polygon([(-99.17 + 0.02 * math.cos(i / 400 * math.tau), 19.42 + 0.02 * math.sin(i / 400 * math.tau)) for i in range(400)])
    sent = coordenates(list(circle.exterior.coords))
    points = [tuple(map(float, p.split()))[::-1] for p in sent.split(",")]
    assert len(points) <= MAX_POINTS + 1 and Polygon(points).covers(circle)


def test_pages_features_and_prices():
    assert page("/propiedades/clasificado/veclapin--compra-en-la-roma-por-menos-de-$4-millones!-151829274.html?n_src=Listado") == (
        "https://www.inmuebles24.com/propiedades/clasificado/veclapin--compra-en-la-roma-por-menos-de-$4-millones!-151829274.html", "151829274")
    assert page("/propiedades/desarrollo/ememvein-ri-a-country-143720777.html")[1] == "143720777"
    assert page("https://www.inmuebles24.com/propiedades/x-123456.html")[1] == "123456"
    for bad in ("/inmobiliarias/x-123456.html", "/propiedades/x.html", "//evil.example/propiedades/x-123456.html", None, 5):
        assert page(bad) is None
    f = features({"mainFeatures": {"CFT2": {"value": "3"}, "CFT3": {"value": "2"}, "CFT4": {"value": "1"}, "CFT5": {"value": "0"},
                                   "CFT7": {"value": "x"}, "CFT101": {"value": "120"}, "CFT100": {"value": "200"}}})
    assert f == {"beds": 3, "baths": 2, "halfBaths": 1, "parking": None, "m2": 120, "plotM2": 200, "age": 0}
    usd = {"priceOperationTypes": [{"operationType": {"operationTypeId": "1"}, "prices": [{"currency": "USD", "amount": 450000, "formattedAmount": "450,000"}]}]}
    assert price(usd, "buy") == (None, "USD 450,000") and price(usd, "rent") == (None, None)
    both = {"priceOperationTypes": [{"operationType": {"operationTypeId": "1"}, "prices": [
        {"currency": "USD", "amount": 450000}, {"currency": "MN", "amount": 8000000}]}]}
    assert price(both, "buy") == (8000000, None)


def test_recorded_rentals():
    found, total = postings(fixture_json("inmuebles24_rent_cdmx.json"))
    assert (len(found), total) == (8, 2702)
    homes = [to_listing(p, "rent", MX) for p in found]
    assert all(homes)
    h = homes[0]
    assert (h.id, h.source, h.lat, h.lon) == ("inmuebles24:151832418", "inmuebles24", 19.437462300000004, -99.161841)
    assert h.url == "https://www.inmuebles24.com/propiedades/clasificado/alclappa-totalmente-amueblado-y-equipado-151832418.html"
    assert (h.price, h.currency, h.pricePeriod, h.beds, h.baths, h.m2, h.sqft, h.type, h.tags) == (
        12500, "MXN", "month", 2, 2, 101, 1087, "flat", ["apartment"])
    assert h.address == "Calle José Rosas Moreno 85, San Rafael, Cuauhtémoc"
    assert h.photo == "https://img10.naventcdn.com/avisos/18/01/51/83/24/18/720x532/1647223802.jpg"
    assert h.extra == {"kind": "Departamentos", "placement": "exact", "place": "San Rafael, Cuauhtémoc, Ciudad de México"}
    polanco = homes[1]  # a half bathroom, maintenance a month, parking and the building's age
    assert (polanco.price, polanco.baths, polanco.hoa, polanco.parking, polanco.extra["ageYears"]) == (65000, 2.5, 5000, 1, 40)
    assert all(h.photo and h.photo.startswith("https://img10.naventcdn.com/avisos/") for h in homes)


async def test_a_recorded_sale_lookup():
    pages = Answers(recorded("buy"))
    homes, capped = await adapter(pages, replace_settings(max_pages=1)).search("buy", RING, BBOX, Filters(), MX)
    assert len(pages.asked) == 1 and capped and len(homes) == 8
    assert all(h.pricePeriod is None and h.price > 1_000_000 for h in homes)
    house = next(h for h in homes if h.type == "house")
    assert (house.price, house.beds, house.m2, house.lotSqft, house.extra["plotM2"]) == (42_000_000, 4, 290, 3122, 290)
    assert any("$4-millones!" in h.url for h in homes)  # a page whose slug the advertiser typed freely


def replace_settings(**kw):
    return replace(S, **{f"inmuebles24_{k}": v for k, v in kw.items()})


async def test_the_search_sent():
    pages = Answers(answer([]))
    await adapter(pages).search("rent", RING, BBOX, Filters(), MX)
    assert pages.asked == [SEARCH] and pages.headers == [POST]
    b = pages.bodies[0]
    assert (b["coordenates"], b["tipoDeOperacion"], b["tipoDePropiedad"], b["sort"], b["pagina"]) == (
        coordenates(RING), "2", "2,1,12", "more_recent", 1)
    assert (b["moneda"], b["preciomin"], b["preciomax"], b["habitacionesminimo"], b["habitacionesmaximo"]) == (None, None, None, 0, 0)
    pages = Answers(answer([]))
    await adapter(pages).search("buy", RING, BBOX, Filters(type="houses", minPrice=2e6, maxPrice=5e6, minBeds=3, maxBeds=4), MX)
    b = pages.bodies[0]
    assert (b["tipoDeOperacion"], b["tipoDePropiedad"], b["moneda"], b["preciomin"], b["preciomax"], b["habitacionesminimo"], b["habitacionesmaximo"]) == (
        "1", "1,12", "10", 2000000, 5000000, 3, 4)
    pages = Answers(answer([]))
    await adapter(pages).search("rent", RING, BBOX, Filters(type="flats", maxPrice=30000.5), MX)
    assert (pages.bodies[0]["tipoDePropiedad"], pages.bodies[0]["preciomin"], pages.bodies[0]["preciomax"]) == ("2", None, 30001)


async def test_a_busy_area_asks_for_two_pages_paced_and_no_more():
    first, second = answer([posting(i) for i in range(30)], 500), answer([posting(i) for i in range(30, 60)], 500)
    pages, slept = Answers(first, second), []
    homes, capped = await adapter(pages, slept=slept).search("rent", RING, BBOX, Filters(), MX)
    assert [b["pagina"] for b in pages.bodies] == [1, 2] and slept == [S.pace_inmuebles24_s]
    assert len(homes) == 60 and capped


async def test_a_quiet_area_is_one_request_and_homes_outside_are_dropped():
    outside = posting(2, postingLocation={"address": {}, "postingGeolocation": {"geolocation": {"latitude": 19.5, "longitude": -99.17}}})
    pages = Answers(answer([posting(1), outside]))
    homes, capped = await adapter(pages).search("rent", RING, BBOX, Filters(), MX)
    assert len(pages.asked) == 1 and [h.id for h in homes] == ["inmuebles24:100001"] and not capped
    assert homes[0].extra == {"kind": "Departamentos", "placement": "exact"}


def test_homes_we_leave_out_and_what_we_mark():
    assert to_listing(posting(1, postingLocation={"address": {}}), "rent", MX) is None  # no point
    assert to_listing(posting(1, postingLocation={"postingGeolocation": {"geolocation": {"latitude": 0, "longitude": 0}}}), "rent", MX) is None
    assert to_listing(posting(1, url="/inmobiliarias/x-1234567.html"), "rent", MX) is None
    assert to_listing(posting(1, postingId=5), "rent", MX) is None
    dev = to_listing(posting(1, postingType="DEVELOPMENT", realEstateType={"name": "Desarrollos verticales", "realEstateTypeId": "34"}), "rent", MX)
    assert (dev.price, dev.units.minPrice, dev.type, dev.extra["development"]) == (None, 20000, "flat", True)
    usd = to_listing(posting(1, priceOperationTypes=[{"operationType": {"operationTypeId": "1"},
                                                       "prices": [{"currency": "USD", "amount": 450000, "formattedAmount": "450,000"}]}]), "buy", MX)
    assert (usd.price, usd.currency, usd.status, usd.extra["price"]) == (None, None, None, "USD 450,000")
    none = to_listing(posting(1, priceOperationTypes=[]), "buy", MX)
    assert (none.price, none.status) == (None, "Price on request")
    shop = to_listing(posting(1, realEstateType={"name": "Local comercial", "realEstateTypeId": "5"}), "rent", MX)
    assert (shop.type, shop.tags) == ("other", None)
    assert to_listing(posting(1, visiblePictures={"pictures": [{"url730x532": "https://evil.example/x.jpg"}]}), "rent", MX).photo is None


@pytest.mark.parametrize(
    "reply, error",
    [((403, fixture_text("inmuebles24_challenge.html")), Blocked), ((200, fixture_text("inmuebles24_challenge.html")), Blocked),
     ((429, ""), Blocked), ((200, "not json"), Blocked), ((500, ""), SourceError), ((200, '{"listPostings": 3}'), SourceError)],
)
async def test_refusals_and_failures(reply, error):
    with pytest.raises(error):
        await adapter(Answers(reply)).search("rent", RING, BBOX, Filters(), MX)


def test_region_settings_and_catalogue():
    assert MX.adapters == ["inmuebles24", "casasyterrenos"] and MX.currency == "MXN" and MX.bbox == (-118.55, 14.38, -86.54, 32.88)
    assert MX.adapters_for("buy") == MX.adapters_for("rent") == ["inmuebles24", "casasyterrenos"]
    assert (S.budget("inmuebles24"), S.pace("inmuebles24"), S.inmuebles24_max_pages, S.transports_inmuebles24) == (
        (100, "day"), 4.0, 2, ("proxyempire",))
    assert Inmuebles24Adapter.country == "mx"
    for f in ("objectType", "minM2", "maxM2", "minBaths"):
        assert "inmuebles24" in CATALOGUE[f].sources


async def test_a_lookup_in_mexico_city():
    clock = FakeClock()
    pages = Answers(recorded("rent"))
    a = Inmuebles24Adapter(httpx.AsyncClient(), S, fetch=pages, sleep=clock.sleep, rng=lambda a, b: 0.0)
    deps = make_deps([a], clock=clock)
    rent = await lookup(SearchRequest(region="mx", channel="rent", polygon=box(-99.18, 19.41, -99.15, 19.44)), "s", "1.1.1.1", deps)
    assert rent.source == "inmuebles24" and rent.listings and rent.attribution.text == "Listings via Inmuebles24"
    assert all(-99.18 <= h.lon <= -99.15 and 19.41 <= h.lat <= 19.44 for h in rent.listings)
