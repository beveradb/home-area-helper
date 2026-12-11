"""Otodom: the recorded answers, the search sent, kinds of home, paging, refusals, the probe and the region.

The fixtures are Otodom's GraphQL answers of 2026-12-10 (`unifiedSearchAds`, newest first), cut to eight
adverts each, two photos each and the attributes read here (no agencies or contacts):

- `otodom_rent_warsaw.json`: flats to rent in the box 20.99 to 21.03, 52.225 to 52.245 (central Warsaw:
  966 found); two of the eight lie just outside the box (Otodom widens a drawn area a little).
- `otodom_buy_warsaw.json`: flats for sale in the same box (717); one placed within 100 m.
- `otodom_houses_buy_warsaw.json`: houses for sale in 20.95 to 21.10, 52.15 to 52.25 (220); detached,
  semi-detached and terraced, one new build, one with ten rooms or more ("more").
"""

import json
from dataclasses import replace

import httpx
import pytest

from conftest import fixture_json, fixture_text
from fakes import FakeClock, box, make_deps
from hah_listings import cli, transport
from hah_listings.adapters.base import Blocked, SourceError
from hah_listings.adapters.otodom import API, QUERY, OtodomAdapter, address, adverts, amount, geojson, to_listing, variables
from hah_listings.catalogue import CATALOGUE
from hah_listings.config import REGIONS, Settings
from hah_listings.models import Filters, SearchRequest
from hah_listings.service import lookup

S = Settings()
PL = REGIONS["pl"]
RING = [(20.99, 52.225), (21.03, 52.225), (21.03, 52.245), (20.99, 52.245), (20.99, 52.225)]
BBOX = (20.99, 52.225, 21.03, 52.245)
SOUTH = [(20.95, 52.15), (21.10, 52.15), (21.10, 52.25), (20.95, 52.25), (20.95, 52.15)]
T_NOW = 1_796_947_200.0  # 2026-12-11 00:00 UTC
RENT, BUY, HOUSES = "otodom_rent_warsaw.json", "otodom_buy_warsaw.json", "otodom_houses_buy_warsaw.json"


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


def adapter(fetch, s=S, slept=None) -> OtodomAdapter:
    async def sleep(seconds):
        (slept if slept is not None else []).append(seconds)

    return OtodomAdapter(httpx.AsyncClient(), s, fetch=fetch, sleep=sleep, rng=lambda a, b: 0.0, clock=lambda: T_NOW)


def ad(n, lat=52.235, lon=21.01, **kw):
    """One advert as Otodom answers it."""
    a = {
        "id": str(68000000 + n), "title": f"Mieszkanie {n}", "advertiserType": "BUSINESS",
        "attributes": {"m": "50", "rooms_num": "3"}, "metadata": {"seo": {"slug": f"mieszkanie-{n}-ID4Ab{n}"}},
        "images": [{"url": "https://ireland.apollo.olxcdn.com/v1/files/abc.def-ghi/image"}],
        "lifecycle": {"createdAt": "2026-12-08T10:00:00Z"},
        "price": {"__typename": "RentalPrice", "onRequest": False, "rentalPrice": {"value": 3000, "currency": "PLN"}, "totalMaintenanceFee": None},
        "location": {"streetName": "ul. Złota", "mapDetails": {"radius": 0}, "coordinates": {"latitude": lat, "longitude": lon},
                     "reverseGeocoding": {"locations": [{"locationLevel": "voivodeship", "name": "mazowieckie"},
                                                        {"locationLevel": "city_or_village", "name": "Warszawa"}]}},
    }
    a.update(kw)
    return a


def answer(ads, total=None):
    data = {"data": {"unifiedSearchAds": {"__typename": "UnifiedSearchAdsOutput", "total": len(ads) if total is None else total,
                                          "pageInfo": {"limit": 72}, "ads": [{"ad": a} for a in ads]}}}
    return 200, json.dumps(data)


def homes(name, channel="rent", house=False):
    ads, total = adverts(fixture_json(name))
    return [h for a in ads if (h := to_listing(a, channel, house, PL, T_NOW)) is not None], total


def test_recorded_rentals_parse():
    found, total = homes(RENT)
    assert total == 966 and len(found) == 8
    first = found[0]
    assert first.id == "otodom:68726652" and first.source == "otodom"
    assert first.url == "https://www.otodom.pl/pl/oferta/panska-wyposazone-balkon-11-pietro-metro-rondo-onz-ID4EmVo"
    assert (first.lat, first.lon) == (52.231865, 20.995747)
    assert (first.price, first.currency, first.pricePeriod, first.beds, first.m2, first.sqft) == (3000, "PLN", "month", 1.0, 38.0, 409)
    assert first.type == "flat" and first.tags == ["apartment"] and first.hoa is None
    assert first.address == "ul. Pańska, Mirów, Wola, Warszawa" and first.daysOnMarket == 0
    assert first.extra["charges"] == 980 and first.extra["placement"] == "exact" and first.extra["rooms"] == 2
    assert first.availableFrom == "2027-01-01" and first.yearBuilt == 1966 and first.extra["furnished"] is True
    assert first.photo.startswith("https://ireland.apollo.olxcdn.com/v1/files/") and first.photo.endswith("/image;s=655x491;q=80")
    dobra = next(h for h in found if h.id == "otodom:68726278")
    assert dobra.tags == ["ac", "apartment", "dishwasher", "parking"] and dobra.extra["privateSeller"] is True and dobra.beds == 2


def test_recorded_sales_parse():
    found, total = homes(BUY, "buy")
    assert total == 717 and len(found) == 8 and all(h.pricePeriod is None and h.currency == "PLN" for h in found)
    first = next(h for h in found if h.id == "otodom:68726262")
    assert (first.price, first.beds, first.m2) == (3300000, 2.0, 82.0) and first.tags == ["apartment", "basement", "parking"]
    near = next(h for h in found if h.id == "otodom:68725215")
    assert near.extra["placement"] == "approximate" and near.extra["radiusM"] == 100 and near.address.startswith("Śródmieście Południowe")
    assert near.beds == 0.0  # a studio: one room


def test_recorded_houses_parse():
    found, total = homes(HOUSES, "buy", house=True)
    assert total == 220 and len(found) == 8
    kinds = {h.id: h.type for h in found}
    assert kinds["otodom:68718154"] == "house" and kinds["otodom:68726524"] == "townhouse" and kinds["otodom:68717059"] == "townhouse"
    assert all("house" in h.tags for h in found)
    assert "newHome" in next(h for h in found if h.id == "otodom:68717059").tags
    big = next(h for h in found if h.id == "otodom:68723450")
    assert big.beds is None and big.extra["rooms"] == "10+"


def test_search_sent():
    v = variables("rent", "flats", RING, Filters(minPrice=2000, maxPrice=3500.5), 72, 72)["input"]
    assert v["filterAttributes"] == {"estate": "FLAT", "transaction": "RENT", "market": "ALL", "priceMin": 2000, "priceMax": 3501}
    assert v["page"] == {"offset": 72, "limit": 72} and v["sort"] == "NEWEST"
    area = json.loads(v["filterLocations"]["byGeometry"][0]["byGeoJson"])
    assert area["type"] == "Feature" and area["geometry"]["coordinates"] == [[list(p) for p in RING]]
    assert variables("buy", "houses", RING, Filters(), 0, 72)["input"]["filterAttributes"] == {"estate": "HOUSE", "transaction": "SELL", "market": "ALL"}
    # an open ring is closed
    assert json.loads(geojson(RING[:-1]))["geometry"]["coordinates"][0][-1] == [20.99, 52.225]
    assert "coordinates { latitude longitude }" in QUERY


def test_helpers():
    assert amount(ad(1, price={"__typename": "SalePrice", "onRequest": True, "salePrice": {"value": 1, "currency": "PLN"}})) == (None, None)
    assert amount(ad(2, price={"__typename": "SalePrice", "onRequest": False, "salePrice": {"value": 900000, "currency": "EUR"}})) == (None, None)
    assert amount(ad(3, price={"__typename": "SalePrice", "onRequest": False, "salePrice": {"value": 900000, "currency": "PLN"},
                               "totalMaintenanceFee": {"value": 650, "currency": "PLN"}})) == (900000, 650)
    assert address({"location": {}}) is None
    on_request = to_listing(ad(4, price={"__typename": "SalePrice", "onRequest": True}), "buy", False, PL, T_NOW)
    assert on_request.price is None and on_request.status == "Price on request"
    assert to_listing(ad(5, location={"coordinates": None}), "rent", False, PL, T_NOW) is None
    assert to_listing(ad(6, metadata={"seo": {"slug": "../evil"}}), "rent", False, PL, T_NOW) is None
    assert to_listing(ad(7, id="x1"), "rent", False, PL, T_NOW) is None
    assert to_listing(ad(8, images=[{"url": "https://evil.example/x.jpg"}]), "rent", False, PL, T_NOW).photo is None
    assert to_listing(ad(9), "rent", False, PL, T_NOW).daysOnMarket == 2


async def test_flats_then_houses_paged_and_paced():
    small = replace(S, otodom_page_size=2)
    first = answer([ad(1), ad(2)], total=500)
    second = answer([ad(3), ad(4)], total=500)
    houses = answer([ad(5, attributes={"m": "120", "rooms_num": "5", "building_type": "detached"})], total=1)
    answers, slept = Answers(first, second, houses), []
    found, capped = await adapter(answers, small, slept).search("rent", RING, BBOX, Filters(), PL)
    assert [h.id for h in found] == [f"otodom:{68000000 + n}" for n in (1, 2, 3, 4, 5)] and capped
    assert answers.asked == [API] * 3 and slept == [4.0, 4.0]
    estates = [b["variables"]["input"]["filterAttributes"]["estate"] for b in answers.bodies]
    offsets = [b["variables"]["input"]["page"]["offset"] for b in answers.bodies]
    assert estates == ["FLAT", "FLAT", "HOUSE"] and offsets == [0, 2, 0]
    assert answers.headers[0]["Origin"] == "https://www.otodom.pl" and "wynajem" in answers.headers[0]["Referer"]
    assert found[-1].type == "house"


async def test_a_short_page_ends_it_and_homes_outside_are_dropped():
    answers = Answers(answer([ad(1), ad(2, lat=52.30)], total=2))
    found, capped = await adapter(answers).search("buy", RING, BBOX, Filters(type="flats"), PL)
    assert [h.id for h in found] == ["otodom:68000001"] and not capped and len(answers.asked) == 1


async def test_houses_only_asks_once():
    answers = Answers(answer([ad(1)]))
    found, capped = await adapter(answers).search("buy", RING, BBOX, Filters(type="houses"), PL)
    assert len(answers.asked) == 1 and answers.bodies[0]["variables"]["input"]["filterAttributes"]["estate"] == "HOUSE"
    assert found[0].type == "house" and not capped


async def test_recorded_answers_make_a_lookup():
    answers = Answers((200, fixture_text(RENT)), answer([]))
    found, capped = await adapter(answers).search("rent", RING, BBOX, Filters(), PL)
    # 8 adverts of 966 on a short page; the two just outside the box are dropped
    assert len(found) == 6 and not capped
    answers = Answers((200, fixture_text(HOUSES)))
    found, _ = await adapter(answers).search("buy", SOUTH, (20.95, 52.15, 21.10, 52.25), Filters(type="houses"), PL)
    assert len(found) == 7


@pytest.mark.parametrize(
    "reply,error",
    [((403, "<html>Access denied</html>"), Blocked), ((429, ""), Blocked), ((200, "<html>check</html>"), Blocked),
     ((200, '{"data":{"unifiedSearchAds":{"__typename":"ErrorRateLimited"}}}'), Blocked),
     ((200, "{not json"), Blocked), ((404, ""), SourceError), ((502, ""), SourceError),
     ((200, '{"data":{"unifiedSearchAds":{"__typename":"ErrorInternal"}}}'), SourceError),
     ((400, '{"errors":[{"message":"invalid request"}],"data":null}'), SourceError),
     ((200, '{"errors":[{"message":"x"}],"data":null}'), SourceError),
     ((200, '{"data":{"unifiedSearchAds":{"__typename":"UnifiedSearchAdsOutput","total":1}}}'), SourceError)],
)
async def test_refusals_and_failures(reply, error):
    with pytest.raises(error):
        await adapter(Answers(reply)).search("rent", RING, BBOX, Filters(), PL)


def test_refused():
    assert OtodomAdapter.refused(403, "") and OtodomAdapter.refused(429, "") and OtodomAdapter.refused(200, "<html>")
    assert OtodomAdapter.refused(200, '{"data":{"unifiedSearchAds":{"__typename":"ErrorRateLimited"}}}')
    assert not OtodomAdapter.refused(200, fixture_text(RENT)) and not OtodomAdapter.refused(404, "")


def test_region_settings_and_catalogue():
    assert PL.adapters == ["otodom"] and PL.currency == "PLN"
    assert PL.adapters_for("rent") == ["otodom"] and PL.adapters_for("buy") == ["otodom"]
    assert (S.budget("otodom"), S.pace("otodom"), S.otodom_max_pages, S.otodom_page_size) == ((150, "day"), 4.0, 2, 72)
    assert S.transports_otodom == ("direct", "proxyempire") and OtodomAdapter.country == "pl"
    for f in ("objectType", "minM2", "maxM2", "maxDays", "parking", "ac", "basement", "newHome", "dishwasher", "minYear", "maxYear"):
        assert "otodom" in CATALOGUE[f].sources and not CATALOGUE[f].up.get("otodom")


async def test_a_lookup_in_warsaw():
    clock = FakeClock()
    pages = Answers(answer([ad(1), ad(2, price={"__typename": "RentalPrice", "onRequest": False, "rentalPrice": {"value": 2500, "currency": "PLN"}})]),
                    answer([]))
    oto = OtodomAdapter(httpx.AsyncClient(), S, fetch=pages, sleep=clock.sleep, rng=lambda a, b: 0.0, clock=lambda: T_NOW)
    deps = make_deps([oto], clock=clock)
    req = SearchRequest(region="pl", channel="rent", polygon=box(21.0, 52.2, 21.05, 52.25), filters=Filters(maxPrice=2800))  # one cell
    result = await lookup(req, "s", "1.1.1.1", deps)
    assert result.source == "otodom" and [h.id for h in result.listings] == ["otodom:68000002"]
    assert result.attribution.text == "Listings via Otodom"
    assert pages.bodies[0]["variables"]["input"]["filterAttributes"]["priceMax"] == 2800


async def test_probe_otodom(tmp_path, capsys, monkeypatch):
    async def fake_get(self, url, country, body=None, headers=None):
        assert country == "pl" and url == API
        estate = json.loads(body)["variables"]["input"]["filterAttributes"]["estate"]
        return transport.Page(200, answer([ad(1)] if estate == "FLAT" else [])[1], self.name, 10)

    monkeypatch.setattr(transport.Direct, "get", fake_get)

    async def sleep(s):
        pass

    args = cli._parser().parse_args(["probe", "otodom", "--save", str(tmp_path)])
    assert await cli.probe(args, sleep=sleep) == 0
    out = capsys.readouterr().out
    assert "buy: 1 homes" in out and "rent: 1 homes" in out and "fetched via direct" in out
