"""Casas y Terrenos: the recorded answers, the box sent, pages, refusals and the region.

The fixtures are Casas y Terrenos' map search answers of 2026-12-09 for the cell -99.20 to -99.15, 19.40 to
19.45 (Roma, Condesa, Juárez, Polanco in Mexico City), flats and houses, the nearest the middle first: to rent
(412 homes found for the box, 302 of them inside it) and for sale (the first page of a busier box), cut to ten homes each (one priced in
dollars and one house among them) and the fields read (no agents' names, emails or phones).
"""

import json
from dataclasses import replace

import httpx
import pytest

from conftest import fixture_json, fixture_text
from fakes import FakeClock, box, make_deps
from hah_listings.adapters.base import Blocked, SourceError
from hah_listings.adapters.casasyterrenos import POST, SEARCH, CasasYTerrenosAdapter, hits, page, search_object, to_listing, width_m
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


def adapter(fetch, s=S, slept=None) -> CasasYTerrenosAdapter:
    async def sleep(seconds):
        (slept if slept is not None else []).append(seconds)

    return CasasYTerrenosAdapter(httpx.AsyncClient(), s, fetch=fetch, sleep=sleep, rng=lambda a, b: 0.0)


def recorded(channel):
    return 200, fixture_text(f"casasyterrenos_{'rent' if channel == 'rent' else 'sale'}_cdmx.json")


def hit(n, lat="19.42", lng="-99.17", **kw):
    h = {"id": 3000000 + n, "type": "Departamento", "rooms": 2, "bathrooms": 1, "construction": 70, "surface": 0, "parkingLots": 0,
         "currency": "MXN", "priceRent": 20000, "priceSale": "0", "isRent": True, "isSale": False, "neighborhood": "roma norte",
         "municipality": "Cuauhtémoc", "state": "DF", "_geo": {"lat": lat, "lng": lng},
         "slugs": {"renta": f"/propiedad/departamento-renta-roma-norte-cuauhtemoc-df-{3000000 + n}", "venta": ""},
         "photoPreview": f"https://cyt-media.s3-us-west-2.amazonaws.com/img_casas/1-{n}.jpg"}
    h.update(kw)
    return h


def answer(items, total=None):
    return 200, json.dumps({"hits": items, "totalHits": len(items) if total is None else total})


def test_the_box_as_the_website_sends_it():
    o = search_object(BBOX)
    assert o["searchBox"] == [19.45, -99.15, 19.40, -99.20]
    assert o["searchCenter"] == {"latitude": pytest.approx(19.425), "longitude": pytest.approx(-99.175)}
    assert o["searchWidth"] == pytest.approx(5565, abs=2) == width_m(19.45, -99.15, 19.40)


def test_pages():
    h = hit(1)
    assert page(h, "rent") == "https://www.casasyterrenos.com/propiedad/departamento-renta-roma-norte-cuauhtemoc-df-3000001"
    # for sale: the channel's own slug is empty, so the canonical one
    assert page({**h, "canonical": "/propiedad/departamento-venta-roma-norte-cuauhtemoc-df-3000001"}, "buy").endswith("venta-roma-norte-cuauhtemoc-df-3000001")
    assert page({**h, "slugs": {"renta": "/propiedad/x-3000002"}}, "rent") is None  # another home's id
    assert page({**h, "slugs": {"renta": "https://evil.example/propiedad/x-3000001"}}, "rent") is None


def test_recorded_rentals():
    found, total = hits(fixture_json("casasyterrenos_rent_cdmx.json"))
    assert (len(found), total) == (10, 412)
    homes = [to_listing(x, "rent", MX) for x in found]
    assert all(homes)
    h = homes[0]
    assert (h.id, h.source, h.lat, h.lon) == ("casasyterrenos:3906479", "casasyterrenos", 19.4016818, -99.1693422)
    assert h.url == "https://www.casasyterrenos.com/propiedad/departamento-renta-nogales-roma-sur-cuauhtemoc-df-3906479"
    assert (h.price, h.currency, h.pricePeriod, h.beds, h.baths, h.m2, h.parking, h.type, h.tags) == (
        26000, "MXN", "month", 2, 2, 61, 1, "flat", ["apartment"])
    assert h.address == "Roma Sur, Cuauhtémoc" and h.photo.startswith("https://cyt-media.s3-us-west-2.amazonaws.com/img_casas/")
    assert h.extra == {"kind": "Departamento", "updated": "2026-11-18", "place": "Roma Sur, Cuauhtémoc, DF"}
    assert homes[2].address == "Cuauhtémoc"  # the colonia named as its borough, once
    dollars = next(h for h in homes if h.extra.get("price"))
    assert (dollars.price, dollars.currency, dollars.pricePeriod, dollars.status, dollars.extra["price"]) == (None, None, None, None, "USD 5,900")
    house = next(h for h in homes if h.type == "house")
    assert (house.price, house.m2, house.lotSqft, house.extra["plotM2"], house.tags) == (250000, 485, 2939, 273, ["house"])


async def test_a_recorded_sale_lookup():
    pages = Answers(recorded("buy"))
    homes, capped = await adapter(pages).search("buy", RING, BBOX, Filters(), MX)
    # ten homes of a busier box: fewer than a page, so one request
    assert len(pages.asked) == 1 and len(homes) == 10 and capped
    assert all(h.pricePeriod is None for h in homes) and sum(1 for h in homes if h.price) == 9


async def test_the_search_sent():
    pages = Answers(answer([]))
    await adapter(pages).search("rent", RING, BBOX, Filters(), MX)
    assert pages.asked == [SEARCH] and pages.headers == [POST]
    b = pages.bodies[0]
    assert b["searchObject"] == search_object(BBOX)
    assert b["searchConfig"] == {"page": 0, "hitsPerPage": 240, "isMap": True, "sortMode": "map", "isSearchArea": True}
    f = b["filters"]
    assert (f["transactionType"], f["propertyType"], f["fromPrice"], f["toPrice"], f["state"], f["municipality"]) == (
        "renta", ["Casa", "Departamento"], 0, None, "", "")
    pages = Answers(answer([]))
    await adapter(pages).search("buy", RING, BBOX, Filters(type="flats", minPrice=2e6, maxPrice=4.5e6), MX)
    f = pages.bodies[0]["filters"]
    assert (f["transactionType"], f["propertyType"], f["fromPrice"], f["toPrice"]) == ("venta", ["Departamento"], 2000000, 4500000)


async def test_a_busy_box_asks_for_two_pages_paced_and_no_more():
    s = replace(S, casasyterrenos_page_size=3)
    pages, slept = Answers(answer([hit(i) for i in range(3)], 50), answer([hit(i) for i in range(3, 6)], 50)), []
    homes, capped = await adapter(pages, s, slept).search("rent", RING, BBOX, Filters(), MX)
    assert [b["searchConfig"]["page"] for b in pages.bodies] == [0, 1] and slept == [S.pace_casasyterrenos_s]
    assert len(homes) == 6 and capped


async def test_homes_outside_the_ring_and_the_wrong_channel_are_dropped():
    outside = hit(2, lat="19.47")
    sale_only = hit(3, isRent=False, isSale=True)
    pages = Answers(answer([hit(1), outside, sale_only]))
    homes, capped = await adapter(pages).search("rent", RING, BBOX, Filters(), MX)
    assert [h.id for h in homes] == ["casasyterrenos:3000001"] and not capped


def test_homes_we_leave_out_and_what_we_mark():
    assert to_listing(hit(1, _geo={"lat": "x", "lng": "-99.1"}), "rent", MX) is None
    assert to_listing(hit(1, _geo={"lat": "0", "lng": "0"}), "rent", MX) is None
    assert to_listing(hit(1, id="3000001"), "rent", MX) is None
    assert to_listing(hit(1, slugs={}), "rent", MX) is None
    h = to_listing(hit(1, priceRent="0", rooms=0, bathrooms=0, photoPreview="https://cdn.remax.com.mx/p/1.jpg", currency="mxn",
                       neighborhood="REAL", isPrototype=True, lastUpdate=None), "rent", MX)
    assert (h.price, h.status, h.beds, h.baths, h.photo, h.address) == (None, "Price on request", None, None, None, "Real, Cuauhtémoc")
    assert h.extra == {"kind": "Departamento", "development": True, "place": "Real, Cuauhtémoc, DF"}
    land = to_listing(hit(1, type="Terreno"), "rent", MX)
    assert (land.type, land.tags) == ("other", None)


@pytest.mark.parametrize(
    "reply, error",
    [((403, "<html>Forbidden</html>"), Blocked), ((200, "<!DOCTYPE html><html></html>"), Blocked), ((429, ""), Blocked),
     ((200, "not json"), Blocked), ((500, ""), SourceError), ((200, '{"hits": 3}'), SourceError)],
)
async def test_refusals_and_failures(reply, error):
    with pytest.raises(error):
        await adapter(Answers(reply)).search("rent", RING, BBOX, Filters(), MX)


def test_region_settings_and_catalogue():
    assert (S.budget("casasyterrenos"), S.pace("casasyterrenos"), S.casasyterrenos_page_size, S.casasyterrenos_max_pages,
            S.transports_casasyterrenos) == ((150, "day"), 4.0, 240, 2, ("direct", "proxyempire"))
    assert CasasYTerrenosAdapter.country == "mx"
    for f in ("objectType", "minM2", "maxM2", "minBaths"):
        assert "casasyterrenos" in CATALOGUE[f].sources


async def test_a_lookup_in_mexico_city_falls_back_to_casas_y_terrenos():
    """With Inmuebles24 refusing every route, the cell is asked of Casas y Terrenos."""
    from hah_listings.adapters.inmuebles24 import Inmuebles24Adapter

    clock = FakeClock()
    refused = Inmuebles24Adapter(httpx.AsyncClient(), S, fetch=Answers((403, fixture_text("inmuebles24_challenge.html"))),
                                 sleep=clock.sleep, rng=lambda a, b: 0.0)
    pages = Answers(recorded("rent"))
    a = CasasYTerrenosAdapter(httpx.AsyncClient(), S, fetch=pages, sleep=clock.sleep, rng=lambda a, b: 0.0)
    deps = make_deps([refused, a], clock=clock)
    rent = await lookup(SearchRequest(region="mx", channel="rent", polygon=box(-99.18, 19.41, -99.15, 19.44)), "s", "1.1.1.1", deps)
    assert rent.source == "casasyterrenos" and rent.listings and rent.attribution.text == "Listings via Casas y Terrenos"
    assert all(-99.18 <= h.lon <= -99.15 and 19.41 <= h.lat <= 19.44 for h in rent.listings)
    # the box sent is the grid cell's; homes are cut to the area drawn
    assert pages.bodies[0]["searchObject"]["searchBox"] == pytest.approx([19.45, -99.15, 19.40, -99.20])
