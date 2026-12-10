"""QuintoAndar: the recorded answers, the search sent, pages, refusals and the region.

The fixtures are QuintoAndar's map search answers of 2026-12-10 for the cell -46.67 to -46.63, -23.57 to -23.54
(central São Paulo: Consolação, Bela Vista, República), newest first: to rent (3,578 found) and for sale
(8,646 found), each cut to ten homes (flats, studios, a house and a house in a condominium) without their
photo lists.
"""

import json
from dataclasses import replace

import httpx
import pytest

from conftest import fixture_json, fixture_text
from fakes import FakeClock, box, make_deps
from hah_listings.adapters.base import Blocked, SourceError
from hah_listings.adapters.quintoandar import FIELDS, POST, SEARCH, QuintoAndarAdapter, hits, photo, to_listing
from hah_listings.catalogue import CATALOGUE
from hah_listings.config import REGIONS, Settings
from hah_listings.models import Filters, SearchRequest
from hah_listings.service import lookup

S = Settings()
BR = REGIONS["br"]
RING = [(-46.67, -23.57), (-46.63, -23.57), (-46.63, -23.54), (-46.67, -23.54), (-46.67, -23.57)]
BBOX = (-46.67, -23.57, -46.63, -23.54)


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


def adapter(fetch, s=S, slept=None) -> QuintoAndarAdapter:
    async def sleep(seconds):
        (slept if slept is not None else []).append(seconds)

    return QuintoAndarAdapter(httpx.AsyncClient(), s, fetch=fetch, sleep=sleep, rng=lambda a, b: 0.0)


def recorded(channel):
    return 200, fixture_text(f"quintoandar_{'rent' if channel == 'rent' else 'sale'}_sao_paulo.json")


def home(n, lat=-23.55, lon=-46.65, **kw):
    h = {"id": 890000000 + n, "type": "Apartamento", "area": 50, "bathrooms": 1, "bedrooms": 2, "parkingSpaces": 0,
         "rent": 2500, "totalCost": 3200, "iptuPlusCondominium": 600, "salePrice": 0, "address": "Rua Augusta",
         "neighbourhood": "Consolação", "city": "São Paulo", "location": {"lat": lat, "lon": lon},
         "coverImage": f"original{890000000 + n}-1.jpg", "forRent": True, "forSale": False, "isPrimaryMarket": False}
    h.update(kw)
    return h


def answer(items, total=None):
    return 200, json.dumps({"hits": {"total": {"value": len(items) if total is None else total, "relation": "eq"},
                                     "hits": [{"_id": str(h["id"]), "_source": h} for h in items]}})


def test_recorded_rentals():
    found, total = hits(fixture_json("quintoandar_rent_sao_paulo.json"))
    assert (len(found), total) == (10, 3578)
    homes = [to_listing(x, "rent", BR) for x in found]
    assert all(homes)
    h = homes[0]
    assert (h.id, h.source, h.lat, h.lon) == ("quintoandar:894621324", "quintoandar", -23.5449396, -46.6486065)
    assert h.url == "https://www.quintoandar.com.br/imovel/894621324/alugar"
    assert (h.price, h.currency, h.pricePeriod, h.beds, h.baths, h.m2, h.sqft, h.type, h.tags) == (
        1976, "BRL", "month", 1, 1, 33, 355, "flat", ["apartment"])
    assert h.address == "Rua General Jardim, Vila Buarque"
    assert h.photo == "https://www.quintoandar.com.br/img/med/original894621324-91.05930116697924MG1677.JPG"
    assert h.extra == {"kind": "Apartamento", "totalCost": 2553, "fees": 500, "furnished": True, "place": "Vila Buarque, São Paulo"}
    assert [(x.type, x.extra["kind"]) for x in homes if x.type == "house"] == [("house", "Casa"), ("house", "CasaCondominio")]
    assert all(x.url.endswith("/alugar") and x.photo.startswith("https://www.quintoandar.com.br/img/med/") for x in homes)


def test_recorded_sales():
    found, total = hits(fixture_json("quintoandar_sale_sao_paulo.json"))
    assert (len(found), total) == (10, 8646)
    homes = [to_listing(x, "buy", BR) for x in found]
    # one home the sale search returned is not for sale (forSale false): left out
    assert sum(1 for h in homes if h is None) == 1 and to_listing(found[2], "buy", BR) is None
    h = homes[0]
    assert (h.id, h.url, h.price, h.currency, h.pricePeriod, h.m2) == (
        "quintoandar:895925122", "https://www.quintoandar.com.br/imovel/895925122/comprar", 800000, "BRL", None, 37)
    assert h.extra == {"kind": "Apartamento", "fees": 625, "place": "Consolação, São Paulo"}


async def test_the_search_sent():
    pages = Answers(answer([]))
    await adapter(pages).search("rent", RING, BBOX, Filters(), BR)
    assert pages.asked == [SEARCH] and pages.headers == [POST]
    b = pages.bodies[0]
    f = b["filters"]
    assert f["businessContext"] == "RENT" and f["location"]["countryCode"] == "BR"
    assert f["location"]["viewport"] == {"east": -46.63, "north": -23.54, "south": -23.57, "west": -46.67}
    assert f["location"]["coordinate"] == {"lat": pytest.approx(-23.555), "lng": pytest.approx(-46.65)}
    assert f["houseSpecs"]["houseTypes"] == [] and f["priceRange"] == []
    assert b["pagination"] == {"pageSize": 100, "offset": 0} and b["sorting"] == {"criteria": "MOST_RECENT", "order": "DESC"}
    assert b["fields"] == FIELDS
    pages = Answers(answer([]))
    await adapter(pages).search("buy", RING, BBOX, Filters(type="houses", minPrice=5e5), BR)
    f = pages.bodies[0]["filters"]
    assert (f["businessContext"], f["houseSpecs"]["houseTypes"]) == ("SALE", ["Casa", "CasaCondominio"])


async def test_a_busy_box_asks_for_two_pages_paced_and_no_more():
    s = replace(S, quintoandar_page_size=3)
    pages, slept = Answers(answer([home(i) for i in range(3)], 50), answer([home(i) for i in range(3, 6)], 50)), []
    homes, capped = await adapter(pages, s, slept).search("rent", RING, BBOX, Filters(), BR)
    assert [b["pagination"] for b in pages.bodies] == [{"pageSize": 3, "offset": 0}, {"pageSize": 3, "offset": 3}]
    assert slept == [S.pace_quintoandar_s] and len(homes) == 6 and capped


async def test_a_quiet_box_is_one_request():
    pages = Answers(answer([home(1), home(2)]))
    homes, capped = await adapter(pages).search("rent", RING, BBOX, Filters(), BR)
    assert len(pages.asked) == 1 and len(homes) == 2 and not capped


async def test_homes_outside_the_ring_and_the_wrong_channel_are_dropped():
    pages = Answers(answer([home(1), home(2, lat=-23.50), home(3, forRent=False, forSale=True, salePrice=500000)]))
    homes, _ = await adapter(pages).search("rent", RING, BBOX, Filters(), BR)
    assert [h.id for h in homes] == ["quintoandar:890000001"]


def test_homes_we_leave_out_and_what_we_mark():
    assert to_listing(home(1, location={"lat": "x", "lon": -46.6}), "rent", BR) is None
    assert to_listing(home(1, location={"lat": 0, "lon": 0}), "rent", BR) is None
    assert to_listing(home(1, location=None), "rent", BR) is None
    assert to_listing(home(1, id="890000001"), "rent", BR) is None
    h = to_listing(home(1, rent=0, bedrooms=0, coverImage="../x.jpg", parkingSpaces=2, address=None), "rent", BR)
    assert (h.price, h.status, h.beds, h.photo, h.parking, h.tags, h.address) == (None, "Price on request", None, None, 2, ["apartment", "parking"], "Consolação")
    new = to_listing(home(1, forSale=True, salePrice=900000, isPrimaryMarket=True, type="Casa"), "buy", BR)
    assert (new.price, new.type, new.tags) == (900000, "house", ["house", "newHome"])
    assert to_listing(home(1, type="Terreno"), "rent", BR).type == "other"
    assert photo("original1-2.jpg") == "https://www.quintoandar.com.br/img/med/original1-2.jpg"
    assert photo("https://evil.example/x.jpg") is None and photo(None) is None


@pytest.mark.parametrize(
    "reply, error",
    [((403, "<html>Forbidden</html>"), Blocked), ((200, "<!DOCTYPE html><html></html>"), Blocked), ((429, ""), Blocked),
     ((200, "not json"), Blocked), ((500, ""), SourceError), ((200, '{"hits": 3}'), SourceError)],
)
async def test_refusals_and_failures(reply, error):
    with pytest.raises(error):
        await adapter(Answers(reply)).search("rent", RING, BBOX, Filters(), BR)


def test_region_settings_and_catalogue():
    assert BR.adapters == ["quintoandar", "zapimoveis"] and BR.currency == "BRL" and BR.bbox == (-74.72, -34.48, -34.05, 6.01)
    assert BR.adapters_for("buy") == BR.adapters_for("rent") == ["quintoandar", "zapimoveis"]
    assert (S.budget("quintoandar"), S.pace("quintoandar"), S.quintoandar_page_size, S.quintoandar_max_pages,
            S.transports_quintoandar) == ((150, "day"), 4.0, 100, 2, ("direct", "proxyempire"))
    assert QuintoAndarAdapter.country == "br"
    for f in ("objectType", "minM2", "maxM2", "minBaths", "parking", "newHome"):
        assert "quintoandar" in CATALOGUE[f].sources


async def test_a_lookup_in_sao_paulo():
    clock = FakeClock()
    pages = Answers(recorded("rent"))
    a = QuintoAndarAdapter(httpx.AsyncClient(), S, fetch=pages, sleep=clock.sleep, rng=lambda a, b: 0.0)
    deps = make_deps([a], clock=clock)
    rent = await lookup(SearchRequest(region="br", channel="rent", polygon=box(-46.649, -23.549, -46.631, -23.541)), "s", "1.1.1.1", deps)
    assert rent.source == "quintoandar" and rent.listings and rent.attribution.text == "Listings via QuintoAndar"
    assert all(-46.649 <= h.lon <= -46.631 and -23.549 <= h.lat <= -23.541 for h in rent.listings)
    # one grid cell: its box is what is sent
    assert len(pages.asked) == 1
    assert all(h.currency == "BRL" and h.pricePeriod == "month" for h in rent.listings)
