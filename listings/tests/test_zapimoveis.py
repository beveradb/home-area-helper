"""ZAP Imóveis: the recorded answers, the URL sent, pages, refusals and the fallback from QuintoAndar.

The fixtures are the glue API's answers of 2026-12-10 for the cell -46.67 to -46.63, -23.57 to -23.54 (central
São Paulo), flats and houses, fetched through a Brazilian residential IP: to rent (9,001 found) and for sale
(37,026 found), cut to eight or nine listings (one with an approximate point, one house for sale) and their
addresses cut to the fields read.
"""

import json
from dataclasses import replace
from urllib.parse import parse_qs, urlsplit

import httpx
import pytest

from conftest import fixture_json, fixture_text
from fakes import FakeClock, box, make_deps
from hah_listings.adapters.base import Blocked, SourceError
from hah_listings.adapters.zapimoveis import PAGE_SIZE, SEARCH, ZapImoveisAdapter, listings, to_listing, url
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

    async def __call__(self, url, body, headers):
        assert body is None
        self.asked.append(url)
        return self.answers.pop(0)


def adapter(fetch, s=S, slept=None) -> ZapImoveisAdapter:
    async def sleep(seconds):
        (slept if slept is not None else []).append(seconds)

    return ZapImoveisAdapter(httpx.AsyncClient(), s, fetch=fetch, sleep=sleep, rng=lambda a, b: 0.0)


def recorded(channel):
    return 200, fixture_text(f"zapimoveis_{'rent' if channel == 'rent' else 'sale'}_sao_paulo.json")


def item(n, lat=-23.55, lon=-46.65, business="RENTAL", **kw):
    x = {"id": str(2900000000 + n), "unitTypes": ["APARTMENT"], "usableAreas": [50], "bedrooms": [2], "bathrooms": [1],
         "parkingSpaces": [0], "createdAt": "2026-12-01T10:00:00.000+00:00",
         "pricingInfos": [{"businessType": business, "price": 2500, "monthlyCondoFee": 500, "yearlyIptu": 120}],
         "address": {"street": "Rua Augusta", "streetNumber": "10", "neighborhood": "Consolação", "city": "São Paulo",
                     "point": {"lat": lat, "lon": lon}}}
    x.update(kw)
    return x


def answer(items, total=None):
    return 200, json.dumps({"search": {"result": {"listings": [{"listing": x} for x in items]},
                                       "totalCount": len(items) if total is None else total}})


def test_the_url_sent():
    q = parse_qs(urlsplit(url("rent", BBOX, 24)).query)
    assert url("rent", BBOX).startswith(SEARCH + "?")
    assert (q["business"], q["portal"], q["size"], q["from"]) == (["RENTAL"], ["ZAP"], ["24"], ["24"])
    assert q["viewport"] == ["-46.630000,-23.540000|-46.670000,-23.570000"]  # east,north|west,south
    assert (q["unitTypes"], q["unitTypesV3"], q["usageTypes"]) == (["APARTMENT,HOME"], ["APARTMENT,HOME"], ["RESIDENTIAL,RESIDENTIAL"])
    assert "medias" not in q["includeFields"][0] and q["includeFields"][0].endswith("totalCount)")
    assert parse_qs(urlsplit(url("buy", BBOX)).query)["business"] == ["SALE"]


def test_recorded_rentals():
    found, total = listings(fixture_json("zapimoveis_rent_sao_paulo.json"))
    assert (len(found), total) == (8, 9001)
    homes = [to_listing(x, "rent", BR) for x in found]
    # the last has only an approximate point (approximateLat, a radius): left out
    assert [h is None for h in homes] == [False] * 7 + [True]
    h = homes[0]
    assert (h.id, h.source, h.lat, h.lon, h.url) == (
        "zapimoveis:2926363410", "zapimoveis", -23.560202, -46.633312, "https://www.zapimoveis.com.br/imovel/id-2926363410/")
    assert (h.price, h.currency, h.pricePeriod, h.beds, h.baths, h.m2, h.type, h.tags, h.hoa, h.photo) == (
        1300, "BRL", "month", 1, 1, 43, "flat", ["apartment"], None, None)
    assert h.address == "Rua São Joaquim, 592, Liberdade"
    assert h.extra == {"kind": "APARTMENT", "totalCost": 1737, "condoFee": 437, "iptuYear": 65, "listed": "2026-12-08",
                       "place": "Liberdade, São Paulo"}


def test_recorded_sales():
    found, total = listings(fixture_json("zapimoveis_sale_sao_paulo.json"))
    assert (len(found), total) == (9, 37026)
    homes = [h for x in found if (h := to_listing(x, "buy", BR))]
    assert len(homes) == 8
    h = homes[0]
    assert (h.id, h.price, h.pricePeriod, h.hoa, h.m2) == ("zapimoveis:2926345888", 201000, None, 349, 40)
    assert h.extra == {"kind": "APARTMENT", "iptuYear": 504, "listed": "2026-12-08", "place": "República, São Paulo"}
    assert [x.type for x in homes].count("house") == 1


async def test_a_busy_box_asks_for_two_pages_paced_and_no_more():
    pages, slept = Answers(answer([item(i) for i in range(PAGE_SIZE)], 500), answer([item(i) for i in range(PAGE_SIZE, 2 * PAGE_SIZE)], 500)), []
    homes, capped = await adapter(pages, S, slept).search("rent", RING, BBOX, Filters(), BR)
    assert [parse_qs(urlsplit(u).query)["from"] for u in pages.asked] == [["0"], ["24"]]
    assert slept == [S.pace_zapimoveis_s] and len(homes) == 2 * PAGE_SIZE and capped


async def test_a_quiet_box_is_one_request():
    pages = Answers(answer([item(1), item(2)]))
    homes, capped = await adapter(pages).search("rent", RING, BBOX, Filters(), BR)
    assert len(pages.asked) == 1 and len(homes) == 2 and not capped


async def test_homes_outside_the_ring_and_the_wrong_channel_are_dropped():
    pages = Answers(answer([item(1), item(2, lat=-23.50), item(3, business="SALE")]))
    homes, _ = await adapter(pages).search("rent", RING, BBOX, Filters(), BR)
    assert [h.id for h in homes] == ["zapimoveis:2900000001"]


def test_homes_we_leave_out_and_what_we_mark():
    assert to_listing(item(1, id="abc"), "rent", BR) is None
    assert to_listing(item(1, id=2900000001), "rent", BR) is None
    assert to_listing(item(1, lat=0, lon=0), "rent", BR) is None
    assert to_listing(item(1, pricingInfos=[]), "rent", BR) is None
    h = to_listing(item(1, pricingInfos=[{"businessType": "RENTAL"}], bedrooms=[], parkingSpaces=[2], unitTypes=["HOME"]), "rent", BR)
    assert (h.price, h.status, h.beds, h.parking, h.type, h.tags) == (None, "Price on request", None, 2, "house", ["house", "parking"])
    assert to_listing(item(1, unitTypes=["FARM"]), "rent", BR).type == "other"
    sale = to_listing(item(1, business="SALE"), "buy", BR)
    assert (sale.hoa, sale.pricePeriod, "condoFee" in sale.extra) == (500, None, False)


@pytest.mark.parametrize(
    "reply, error",
    [((403, "<html>Attention Required</html>"), Blocked), ((200, "<!DOCTYPE html><html></html>"), Blocked), ((429, ""), Blocked),
     ((200, "not json"), Blocked), ((400, '{"err": "Size is above acceptable limit"}'), SourceError), ((200, '{"search": 3}'), SourceError)],
)
async def test_refusals_and_failures(reply, error):
    with pytest.raises(error):
        await adapter(Answers(reply)).search("rent", RING, BBOX, Filters(), BR)


def test_settings_and_catalogue():
    assert (S.budget("zapimoveis"), S.pace("zapimoveis"), S.zapimoveis_max_pages, S.transports_zapimoveis) == (
        (100, "day"), 4.0, 2, ("proxyempire",))
    assert ZapImoveisAdapter.country == "br" and ZapImoveisAdapter.headers["x-domain"] == ".zapimoveis.com.br"
    for f in ("objectType", "minM2", "maxM2", "minBaths", "parking"):
        assert "zapimoveis" in CATALOGUE[f].sources


async def test_a_lookup_in_sao_paulo_falls_back_to_zap():
    """With QuintoAndar refusing, the cell is asked of ZAP Imóveis."""
    from hah_listings.adapters.quintoandar import QuintoAndarAdapter

    clock = FakeClock()
    refused = QuintoAndarAdapter(httpx.AsyncClient(), S, fetch=lambda u, b, h: _forbidden(), sleep=clock.sleep, rng=lambda a, b: 0.0)
    pages = Answers(recorded("rent"))
    zap = ZapImoveisAdapter(httpx.AsyncClient(), S, fetch=pages, sleep=clock.sleep, rng=lambda a, b: 0.0)
    deps = make_deps([refused, zap], clock=clock)
    rent = await lookup(SearchRequest(region="br", channel="rent", polygon=box(-46.649, -23.569, -46.631, -23.551)), "s", "1.1.1.1", deps)
    assert rent.source == "zapimoveis" and rent.listings and rent.attribution.text == "Listings via ZAP Imóveis"
    assert all(-46.649 <= h.lon <= -46.631 and -23.569 <= h.lat <= -23.551 for h in rent.listings)
    assert len(pages.asked) == 1


async def _forbidden():
    return 403, "<html>Forbidden</html>"
