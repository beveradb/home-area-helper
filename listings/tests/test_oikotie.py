"""Oikotie: the recorded answers, the postcodes a lookup searches, tokens, pages, filters, refusals, and the region.

The fixtures are the site's answers of 2026-12-08 for the postcodes 00100 and 00250 (central
Helsinki and Töölö), cut to the fields read here, one photo each, the office's name kept and
every agent, phone number and email removed. `oikotie_page.html` is made up: a page with the
three meta tags, none of them a real token.
"""

import json
import re
from dataclasses import replace
from urllib.parse import parse_qsl, urlsplit

import httpx
import pytest
import respx

from conftest import fixture_json, fixture_text
from fakes import FakeClock, make_deps
from hah_listings import cli
from hah_listings.adapters import oikotie
from hah_listings.adapters.base import Blocked, SourceError
from hah_listings.adapters.oikotie import LOCATION, PAGES, SEARCH, OikotieAdapter, cards, location, near, price, rooms_for, to_listing, tokens
from hah_listings.app import build_adapters
from hah_listings.catalogue import CATALOGUE, base_ids, check, upstream
from hah_listings.config import REGIONS, Settings
from hah_listings.geo import cell_bbox, cell_ring
from hah_listings.models import Filters, SearchRequest
from hah_listings.service import lookup

S = Settings()
FI = REGIONS["fi"]
CELL = (498, 1203)  # 24.90, 60.15 to 24.95, 60.20: Töölö, Kamppi, Punavuori
RING, BBOX = cell_ring(CELL, S), cell_bbox(CELL, S)
TOOLO = {"type": "Polygon", "coordinates": [[[24.901, 60.151], [24.949, 60.151], [24.949, 60.199], [24.901, 60.199], [24.901, 60.151]]]}
T_NOW = 1_796_720_400.0  # 2026-12-08 09:00 UTC
DATA = "https://data.homearea.info"
# a point inside each postcode area, as our data has them: two near the cell, one across town, one in Tampere
POINTS = {"00100": [24.9234, 60.1728], "00250": [24.8857, 60.1789], "00500": [24.9750, 60.1866], "33100": [23.7817, 61.4942]}
IDS = {"00100": 14694, "00250": 14705}
HEADERS = {"OTA-token": "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef", "OTA-loaded": "1796721009", "OTA-cuid": "fedcba9876543210fedcba9876543210fedcba98"}
BOTH = '[[14694,5,"00100"],[14705,5,"00250"]]'


def adapter(client, s=S, slept=None, clock=None) -> OikotieAdapter:
    async def sleep(seconds):
        (slept if slept is not None else []).append(seconds)

    return OikotieAdapter(client, s, sleep=sleep, rng=lambda a, b: 0.0, clock=clock or (lambda: T_NOW))


def our_data(points=POINTS, path="fi/2026-12-08"):
    """Our data host: the region's folder and its postcode shards (a shard with no postcodes is a 404)."""
    respx.get(f"{DATA}/regions.json").respond(200, json={"regions": [{"id": "fi", "path": path}]})
    shards: dict[str, dict] = {}
    for code, p in points.items():
        shards.setdefault(code[:2], {})[code] = p

    def shard(request):
        two = request.url.path.rsplit("/", 1)[-1][:2]
        return httpx.Response(200, json=shards[two]) if two in shards else httpx.Response(404)

    return respx.get(url__regex=rf"{DATA}/{path}/geocode/pc/\d\d\.json").mock(side_effect=shard)


def the_site(search=None):
    """Oikotie: its page, its location lookup (as recorded for 00100; the same shape for the others), its search."""
    page = respx.get(PAGES["rent"]).respond(200, text=fixture_text("oikotie_page.html"))
    respx.get(PAGES["buy"]).respond(200, text=fixture_text("oikotie_page.html"))

    def place(request):
        code = dict(parse_qsl(request.url.query.decode()))["query"]
        if code == "00100":
            return httpx.Response(200, text=fixture_text("oikotie_location_00100.json"))
        if code in IDS:
            return httpx.Response(200, json=[{"card": {"name": code, "cardId": IDS[code], "cardType": 5}, "parent": {"name": "Helsinki", "cardId": 64, "cardType": 6}}])
        return httpx.Response(200, json=[])

    places = respx.get(LOCATION).mock(side_effect=place)
    found = respx.get(SEARCH).respond(200, text=search or fixture_text("oikotie_rent.json"))
    return page, places, found


def query(request) -> dict:
    return dict(parse_qsl(urlsplit(str(request.url)).query))


def card(n: int, kind: int = 101, **kw) -> dict:
    return {
        "cardId": 5000 + n, "cardType": kind, "cardSubType": 1, "url": f"https://asunnot.oikotie.fi/vuokra-asunnot/helsinki/{5000 + n}",
        "data": {"rooms": 2, "roomConfiguration": "2h+k", "price": f"{900 + n} € / kk", "size": "50 m²", "sizeMin": 50, "sizeMax": 50, "buildYear": 1960},
        "location": {"address": f"Testikatu {n}", "city": "Helsinki", "zipCode": "00100", "latitude": 60.17 + n * 1e-5, "longitude": 24.93},
        "meta": {"published": "2026-12-01 10:00:00"},
        **kw,
    }


def answer(items, found=None, start=0) -> str:
    return json.dumps({"found": len(items) if found is None else found, "start": start, "cards": items, "secondaryCards": []})


# The recorded answers


def test_recorded_answers_parse():
    found, total = cards(fixture_text("oikotie_rent.json"))
    assert len(found) == 200 and total == 298 and {c["cardType"] for c in found} == {101}
    found, total = cards(fixture_text("oikotie_sale_p1.json"))
    assert len(found) == 200 and total == 274 and {c["cardType"] for c in found} == {100}
    assert cards(answer([])) == ([], 0)
    assert location(fixture_text("oikotie_location_00100.json"), "00100") == 14694
    assert tokens(fixture_text("oikotie_page.html")) == HEADERS


def test_recorded_rentals_map_to_homes_priced_by_the_month():
    homes, capped = adapter(httpx.AsyncClient()).parse("rent", fixture_text("oikotie_rent.json"), FI)
    assert len(homes) == 200 and capped is True  # 298 found, 200 on the page
    home = homes[0]
    assert home.id == "oikotie:24814084" and home.source == "oikotie" and home.url == "https://asunnot.oikotie.fi/vuokra-asunnot/helsinki/24814084"
    assert (home.price, home.currency, home.pricePeriod) == (1800, "EUR", "month")
    assert (home.m2, home.sqft, home.yearBuilt, home.type, home.tags) == (92, 990, 1936, "flat", ["apartment"])
    assert home.address == "Mannerheimintie 41 a, 00250 Helsinki" and (home.lat, home.lon) == (60.1875, 24.9194)
    assert home.photo.startswith("https://cdn.asunnot.oikotie.fi/") and home.photo.endswith("/533/169/source/4961335.jpg")
    assert home.daysOnMarket == 0 and home.hoa is None
    assert home.extra == {
        "headline": "Neliö Töölössä", "rooms": 4, "layout": "1h+kk", "district": "Taka-Töölö", "city": "Helsinki", "postcode": "00250",
        "floor": "6/6", "deposit": 1800, "office": "Valion Eläkekassa", "listedOn": "2026-12-08",
    }
    assert all(h.pricePeriod == "month" and h.currency == "EUR" and 500 <= h.price <= 5000 for h in homes)
    assert all(h.photo and h.photo.startswith(oikotie.PHOTOS) and h.m2 for h in homes)
    # rooms, less one: 112 one-room flats are studios, 69 two-room flats have a bedroom
    assert sum(1 for h in homes if h.beds == 0) == 112 and sum(1 for h in homes if h.beds == 1) == 69


def test_recorded_sales():
    a = adapter(httpx.AsyncClient())
    homes, capped = a.parse("buy", fixture_text("oikotie_sale_p1.json"), FI)
    assert len(homes) == 200 and capped is True and all(h.pricePeriod is None for h in homes)
    home = homes[0]
    assert (home.price, home.currency, home.beds, home.m2, home.yearBuilt, home.hoa) == (348000, "EUR", 2, 73.5, 1979, 367.5)
    assert home.address == "Humalistonkatu 2 C, 00250 Helsinki" and home.daysOnMarket == 80 and home.lotSqft is None  # a block's plot isn't the flat's
    assert sum(1 for h in homes if h.price is not None) == 199 and sum(1 for h in homes if h.tags and "newHome" in h.tags) == 3
    assert {h.type for h in homes} == {"flat", "townhouse", "house", None}
    more, capped = a.parse("buy", fixture_text("oikotie_sale_p2.json"), FI)
    assert len(more) == 74 and capped is True and not {h.id for h in more} & {h.id for h in homes}
    # a parking space sold for 400 euros is not a price of a home
    assert sum(1 for h in more if h.price is None) == 1


@pytest.mark.parametrize(
    ("words", "channel", "want"),
    [
        ("1 800 € / kk", "rent", 1800),
        ("727 € / kk", "rent", 727),
        ("1 234,50 € / kk", "rent", 1234.5),
        ("900 €", "rent", 900),  # no period said: a month, as every Finnish rent is
        ("350 € / vko", "rent", None),  # not on the monthly scale: no price rather than a wrong one
        ("348 000 €", "buy", 348000),
        ("1 595 000 €", "buy", 1595000),
        ("400 €", "buy", None),
        ("1 800 € / kk", "buy", None),
        ("Kysy hintaa", "buy", None),
        ("", "rent", None),
        (None, "buy", None),
    ],
)
def test_prices_are_read_from_words(words, channel, want):
    assert price(words, channel) == want


def test_mapping_details():
    assert to_listing(card(1), "rent", FI, T_NOW).id == "oikotie:5001"
    assert to_listing(card(1), "buy", FI, T_NOW) is None  # the other channel's card
    for bad in ({"location": None}, {"location": {"latitude": "x", "longitude": 24.9}}, {"location": {"latitude": float("nan"), "longitude": 24.9}},
                {"url": "https://evil.example/x"}, {"url": None}, {"cardId": "5001"}, {"cardId": None}):
        assert to_listing(card(1, **bad), "rent", FI, T_NOW) is None
    # a photo only from Oikotie's own image host
    assert to_listing(card(1, medias=[{"imageLargeJPEG": oikotie.PHOTOS + "abc=/full-fit-in/708x444/filters:format(jpeg)/bank/1.jpg"}]), "rent", FI, T_NOW).photo.endswith("/bank/1.jpg")
    for medias in ([{"imageLargeJPEG": "https://images.example/1.jpg"}], [{"imageLargeJPEG": oikotie.PHOTOS + "a b"}], [{}], [], None):
        assert to_listing(card(1, medias=medias), "rent", FI, T_NOW).photo is None
    house = to_listing(card(1, 100, cardSubType=4, data={"rooms": 5, "price": "450 000 €", "sizeMin": 140, "sizeMax": 140, "sizeLot": 900, "newDevelopment": True, "maintenanceFee": 0}), "buy", FI, T_NOW)
    assert (house.type, house.tags, house.beds, house.lotSqft, house.extra["landM2"], house.hoa) == ("house", ["house", "newHome"], 4, 9688, 900, None)
    row = to_listing(card(1, cardSubType=2), "rent", FI, T_NOW)
    assert (row.type, row.tags) == ("townhouse", ["house"])
    other = to_listing(card(1, cardSubType=128), "rent", FI, T_NOW)
    assert other.type is None and other.tags is None  # a building we can't name is left unsaid
    # a range of sizes (a new development's card) is not one home's size; no rooms is no bedrooms known
    ranged = to_listing(card(1, data={"rooms": 0, "price": "900 € / kk", "sizeMin": 30, "sizeMax": 80, "buildYear": 0}), "rent", FI, T_NOW)
    assert ranged.m2 is None and ranged.sqft is None and ranged.beds is None and ranged.yearBuilt is None
    bare = to_listing({"cardId": 7, "cardType": 100, "url": "https://asunnot.oikotie.fi/myytavat-asunnot/7", "location": {"latitude": 60.17, "longitude": 24.93}}, "buy", FI, T_NOW)
    assert bare.model_dump() == {"id": "oikotie:7", "lat": 60.17, "lon": 24.93, "url": "https://asunnot.oikotie.fi/myytavat-asunnot/7", "source": "oikotie"}
    old = to_listing(card(1), "rent", FI, T_NOW)
    assert old.daysOnMarket == 6 and old.extra["listedOn"] == "2026-12-01"
    assert to_listing(card(1, meta={"published": "soon"}), "rent", FI, T_NOW).daysOnMarket is None


# The postcodes a lookup searches


def test_postcodes_near_a_ring_nearest_first():
    table = {k: tuple(v) for k, v in POINTS.items()}
    # 00100 is in the cell; 00250's point is 0.8 km west of it, inside the reach; 00500 and Tampere are not
    assert near(RING, table, 1.0, 8) == (["00100", "00250"], False)
    assert near(RING, table, 0.5, 8) == (["00100"], False)
    assert near(RING, table, 2.0, 8) == (["00100", "00250", "00500"], False)
    # the cap keeps the nearest; leaving out a postcode whose point is outside the ring isn't a cut
    assert near(RING, table, 1.0, 1) == (["00100"], False)
    crowded = {**table, "00120": (24.94, 60.16), "00180": (24.92, 60.165)}
    assert near(RING, crowded, 1.0, 2) == (["00100", "00180"], True)  # 00120 is inside the ring and left out
    assert near(RING, {"33100": (23.7817, 61.4942)}, 1.0, 8) == ([], False)


@respx.mock
async def test_postcode_points_come_from_our_data_once():
    shards = our_data()
    clock = FakeClock(T_NOW)
    async with httpx.AsyncClient() as client:
        points = oikotie.PostcodePoints(client, DATA, clock)
        table = await points.table("fi")
        assert table == {k: tuple(v) for k, v in POINTS.items()} and shards.call_count == 100  # 00 to 99, once
        assert await points.table("fi") is table and shards.call_count == 100
        clock.now += 25 * 3600  # a day on, read again (the shards themselves are still held)
        assert await points.table("fi") == table


@respx.mock
async def test_a_region_not_published_or_a_data_host_down_fails_the_lookup_and_asks_oikotie_nothing():
    page, places, found = the_site()
    respx.get(f"{DATA}/regions.json").respond(200, json={"regions": [{"id": "nl", "path": "nl/2026-12-05"}]})
    async with httpx.AsyncClient() as client:
        with pytest.raises(SourceError, match="no published data for fi"):
            await adapter(client).search("rent", RING, BBOX, Filters(), FI)
        respx.get(f"{DATA}/regions.json").respond(503)
        with pytest.raises(SourceError):
            await adapter(client).search("rent", RING, BBOX, Filters(), FI)
        our_data(points={"99999": ["x", 1]})  # published, with no usable postcode point
        with pytest.raises(SourceError, match="no postcode points"):
            await adapter(client).search("rent", RING, BBOX, Filters(), FI)
    assert page.call_count == 0 and places.call_count == 0 and found.call_count == 0


@respx.mock
async def test_nothing_is_asked_where_no_postcode_is_near():
    our_data(points={"33100": POINTS["33100"]})
    page, places, found = the_site()
    async with httpx.AsyncClient() as client:
        assert await adapter(client).search("rent", RING, BBOX, Filters(), FI) == ([], False)
    assert page.call_count == 0 and found.call_count == 0


# Answers we cannot read


def test_answers_we_cannot_read():
    for body in ("<html><title>Just a moment...</title></html>", '<meta name="api-token" content="abc"><meta name="loaded" content="1">',
                 '<meta name="api-token" content="a b"><meta name="loaded" content="1"><meta name="cuid" content="c">'):
        with pytest.raises(Blocked):
            tokens(body)
    with pytest.raises(Blocked):
        cards("<html>Checking your browser</html>")
    for body in ("[]", '{"found": 1}', '{"found": 1, "cards": {"a": 1}}'):
        with pytest.raises(SourceError):
            cards(body)
    assert cards('{"cards": [{"cardId": 1}, 7]}') == ([{"cardId": 1}], 1)  # no count: what came
    with pytest.raises(SourceError):
        location('{"card": {}}', "00100")
    # the postcode itself, not a place that merely starts like it, and not a municipality of the same name
    assert location('[{"card": {"name": "00101", "cardId": 5, "cardType": 5}}, {"card": {"name": "00100", "cardId": 6, "cardType": 6}}, 7, {"card": {"name": "00100", "cardId": "x", "cardType": 5}}]', "00100") is None


@respx.mock
@pytest.mark.parametrize(("status", "error"), [(403, Blocked), (429, Blocked), (500, SourceError), (404, SourceError)])
async def test_refusals_and_failures(status, error):
    our_data()
    page, places, _ = the_site()
    found = respx.get(SEARCH).respond(status, text="no")
    async with httpx.AsyncClient() as client:
        with pytest.raises(error):
            await adapter(client).search("rent", RING, BBOX, Filters(), FI)
    assert found.call_count == 1  # never asked again


@respx.mock
async def test_a_refusal_at_the_page_or_the_location_lookup_is_a_block():
    our_data()
    page, places, found = the_site()
    respx.get(PAGES["rent"]).respond(200, text="<html>Checking your browser</html>")
    async with httpx.AsyncClient() as client:
        with pytest.raises(Blocked):
            await adapter(client).search("rent", RING, BBOX, Filters(), FI)
        assert places.call_count == 0 and found.call_count == 0
        respx.get(PAGES["rent"]).respond(200, text=fixture_text("oikotie_page.html"))
        respx.get(LOCATION).respond(403, text="no")
        with pytest.raises(Blocked):
            await adapter(client).search("rent", RING, BBOX, Filters(), FI)
        respx.get(LOCATION).mock(side_effect=httpx.ConnectTimeout("slow"))
        with pytest.raises(SourceError):
            await adapter(client).search("rent", RING, BBOX, Filters(), FI)
    assert found.call_count == 0


@respx.mock
async def test_tokens_are_kept_and_dropped_when_refused_or_old():
    our_data()
    page, places, found = the_site(answer([card(1)]))
    clock = FakeClock(T_NOW)
    async with httpx.AsyncClient() as client:
        a = adapter(client, clock=clock)
        await a.search("rent", RING, BBOX, Filters(), FI)
        await a.search("rent", RING, BBOX, Filters(), FI)
        assert page.call_count == 1 and places.call_count == 2 and found.call_count == 2  # the page and each postcode's id once
        clock.now += S.oikotie_token_ttl_s + 1
        await a.search("rent", RING, BBOX, Filters(), FI)
        assert page.call_count == 2
        # refused tokens: this lookup fails (no second try), the next reads the page afresh
        respx.get(SEARCH).respond(401, text="no")
        with pytest.raises(SourceError, match="401"):
            await a.search("rent", RING, BBOX, Filters(), FI)
        assert page.call_count == 2
        respx.get(SEARCH).respond(200, text=answer([card(1)]))
        homes, _ = await a.search("rent", RING, BBOX, Filters(), FI)
    assert page.call_count == 3 and places.call_count == 2 and len(homes) == 1


# What is sent


def test_search_parameters():
    a = OikotieAdapter(httpx.AsyncClient(), S)
    both = [[14694, 5, "00100"], [14705, 5, "00250"]]
    assert a.build_params("rent", both, Filters()) == [
        ("cardType", "101"), ("limit", "200"), ("offset", "0"), ("sortBy", "published_sort_desc"), ("locations", BOTH),
    ]
    buy = a.build_params("buy", both, Filters(minPrice=200000, maxPrice=400000.5, minBeds=2, maxBeds=3, more={"minM2": 50}), offset=200)
    assert buy[:3] == [("cardType", "100"), ("limit", "200"), ("offset", "200")]
    # bedrooms as rooms, one more each; floor area isn't sent: it is checked on the homes that come back
    assert buy[5:] == [("price[min]", "200000"), ("price[max]", "400000.5"), ("roomCount[]", "3"), ("roomCount[]", "4")]


@pytest.mark.parametrize(
    ("low", "high", "want"),
    [(None, None, []), (1, 1, [2]), (0, 0, [1]), (None, 1, [1, 2]), (2, None, [3, 4, 5, 6, 7]), (6, 9, [7]), (9, None, [7])],
)
def test_bedrooms_are_asked_for_as_rooms(low, high, want):
    assert rooms_for(Filters(minBeds=low, maxBeds=high)) == want


@respx.mock
async def test_a_lookup_reads_the_page_names_the_postcodes_and_searches_them():
    our_data()
    page, places, found = the_site()
    slept: list[float] = []
    async with httpx.AsyncClient() as client:
        homes, capped = await adapter(client, slept=slept).search("rent", RING, BBOX, Filters(maxPrice=1200), FI)
    assert page.call_count == 1 and [query(c.request)["query"] for c in places.calls] == ["00100", "00250"]  # nearest first
    request = found.calls[0].request
    assert query(request) == {"cardType": "101", "limit": "200", "offset": "0", "sortBy": "published_sort_desc", "locations": BOTH, "price[max]": "1200"}
    for sent in (places.calls.last.request, request):
        assert {k: sent.headers[k] for k in HEADERS} == HEADERS and "cookie" not in sent.headers
    assert "ota-token" not in page.calls.last.request.headers
    # a second page was asked for (298 found): the same recorded answer again adds nothing, and that ends it
    assert found.call_count == 2 and query(request)["offset"] == "0" and query(found.calls[1].request)["offset"] == "200"
    assert slept == [0.5, 0.5, 0.5, 2.0]  # after the page and each postcode; pace_s between the search's pages
    assert capped is True and 150 < len(homes) < 200
    # one of the 200 carries coordinates in eastern Finland, and Töölö's west lies in the next cell: outside, so left out
    assert all(BBOX[0] <= h.lon <= BBOX[2] and BBOX[1] <= h.lat <= BBOX[3] for h in homes)


@respx.mock
async def test_a_second_page_is_asked_for_paced_and_no_more():
    our_data()
    the_site()
    found = respx.get(SEARCH).mock(side_effect=[httpx.Response(200, text=fixture_text(f"oikotie_sale_p{p}.json")) for p in (1, 2)])
    slept: list[float] = []
    wide = [(24.85, 60.14), (25.0, 60.14), (25.0, 60.21), (24.85, 60.21), (24.85, 60.14)]
    async with httpx.AsyncClient() as client:
        a = adapter(client, replace(S, oikotie_reach_km=0.0), slept=slept)
        homes, capped = await a.search("buy", wide, BBOX, Filters(), FI)
        assert [query(c.request)["offset"] for c in found.calls] == ["0", "200"] and slept[-1] == 2.0
        assert capped is False and len({h.id for h in homes}) == len(homes) == 269  # 274 found: five lie outside the ring by their own coordinates
        # never a third page (oikotie_max_pages 2), and a page with nothing new ends it
        found.side_effect = None
        found.respond(200, text=answer([card(n, 100) for n in range(5)], found=900))
        cards_found, total, pages = await adapter(client, replace(S, oikotie_max_pages=5)).pages("buy", [[14694, 5, "00100"]], Filters())
    assert (len(cards_found), total, pages) == (5, 900, 2)


@respx.mock
async def test_the_postcode_cap_says_so_when_it_cuts_inside_the_ring():
    our_data(points={**POINTS, "00120": [24.94, 60.16], "00180": [24.92, 60.165]})
    page, places, found = the_site(answer([card(1)]))
    async with httpx.AsyncClient() as client:
        homes, capped = await adapter(client, replace(S, oikotie_max_postcodes=2)).search("rent", RING, BBOX, Filters(), FI)
    assert [query(c.request)["query"] for c in places.calls] == ["00100", "00180"]
    # 00180 isn't a place Oikotie answers with here: it is left out of the search, not guessed
    assert query(found.calls.last.request)["locations"] == '[[14694,5,"00100"]]'
    assert len(homes) == 1 and capped is True


# The region, its settings and its filters


async def test_region_and_settings():
    assert FI.adapters == ["oikotie"] and FI.currency == "EUR" and FI.bbox == (18.93, 59.42, 32.23, 70.46) and FI.redfin_market is None
    assert S.budget("oikotie") == (200, "day") and (S.oikotie_max_postcodes, S.oikotie_reach_km, S.oikotie_max_pages) == (8, 1.0, 2)
    async with httpx.AsyncClient() as client:
        assert oikotie.create(client, S).name == "oikotie"
        built = build_adapters(client, S)
    assert built["oikotie"].attribution == {"text": "Listings via Oikotie", "url": "https://asunnot.oikotie.fi"}


def test_catalogue_offers_fi_what_oikotie_can_do():
    offered = {e.id for e in CATALOGUE.values() if "oikotie" in e.sources}
    assert offered == {"objectType", "minM2", "maxM2", "minYear", "maxYear", "newHome", "maxDays"}
    # none goes upstream, and each is ours to check on every home: a cached answer without them stands in
    more = {"objectType": "apartment", "minM2": 50, "maxM2": 120, "minYear": 1950, "maxYear": 2020, "newHome": "hide", "maxDays": 30}
    assert upstream("oikotie", "buy", more) == ([], []) and base_ids("oikotie", "buy", more) == []


def test_checks_on_oikotie_homes():
    flat = to_listing(card(1), "rent", FI, T_NOW)
    assert check("objectType", flat, "apartment") and not check("objectType", flat, "house")
    assert check("minM2", flat, 50) and not check("minM2", flat, 60) and check("maxM2", flat, 50)
    new = to_listing(card(2, 100, data={"price": "300 000 €", "newDevelopment": True, "buildYear": 2026}), "buy", FI, T_NOW)
    assert check("newHome", new, "only") and not check("newHome", new, "hide") and check("minYear", new, 2020)
    # a size or a building Oikotie doesn't give passes: unknown is never hidden
    assert check("minM2", new, 100) and check("objectType", to_listing(card(3, cardSubType=128), "rent", FI, T_NOW), "house")


@respx.mock
async def test_a_lookup_in_finland():
    our_data()
    page, places, found = the_site()
    clock = FakeClock(T_NOW)
    async with httpx.AsyncClient() as client:
        a = OikotieAdapter(client, S, sleep=clock.sleep, rng=lambda a, b: 0.0, clock=clock)
        deps = make_deps([a], clock=clock)
        r = await lookup(SearchRequest(region="fi", channel="rent", polygon=TOOLO), "s1", "1.2.3.4", deps)
        assert r.source == "oikotie" and r.attribution.text == "Listings via Oikotie" and r.attribution.url == "https://asunnot.oikotie.fi"
        assert 150 < len(r.listings) < 200 and r.cached is False and r.truncated is True
        assert all(h.currency == "EUR" and h.pricePeriod == "month" for h in r.listings) and {"m2", "photo", "yearBuilt", "tags"} <= set(r.fields)
        asked = found.call_count
        # floor area is ours to check: the fresh answer serves, no request
        filtered = SearchRequest(region="fi", channel="rent", polygon=TOOLO, filters={"more": {"minM2": 60}})
        r = await lookup(filtered, "s1", "1.2.3.4", deps)
        assert r.cached is True and found.call_count == asked and r.listings and all(h.m2 >= 60 for h in r.listings)
        # price and bedrooms are Oikotie's to apply (as rooms), and are checked on what it sends all the same
        respx.get(SEARCH).respond(200, text=fixture_text("oikotie_rent_filtered.json"))
        priced = SearchRequest(region="fi", channel="rent", polygon=TOOLO, filters={"maxPrice": 1200, "minBeds": 1, "maxBeds": 1})
        r = await lookup(priced, "s1", "1.2.3.4", deps)
    sent = query(respx.calls.last.request)
    assert (sent["price[max]"], sent["roomCount[]"]) == ("1200", "2") and r.truncated is False
    assert r.listings and all(h.price <= 1200 and h.beds == 1 for h in r.listings)


def test_oikotie_own_filtered_answer_is_what_our_reading_picks():
    # recorded with price[max] 1200 and roomCount[] 2: 31 two-room flats at up to 1,200 euros a month
    theirs = {c["cardId"] for c in fixture_json("oikotie_rent_filtered.json")["cards"]}
    ours = {c["cardId"] for c in fixture_json("oikotie_rent.json")["cards"] if c["data"]["rooms"] == 2 and price(c["data"]["price"], "rent") <= 1200}
    assert len(theirs) == 31 and len(ours) == 29 and ours <= theirs  # the other two lie beyond the first 200 of 298


# The probe


async def no_sleep(seconds):
    no_sleep.calls.append(seconds)


@respx.mock
async def test_probe_oikotie(tmp_path, capsys, monkeypatch):
    monkeypatch.setenv("HAH_LISTINGS_OIKOTIE_PAUSE_S", "0")
    no_sleep.calls = []
    our_data()
    page, places, found = the_site()
    found.mock(side_effect=[httpx.Response(200, text=fixture_text("oikotie_sale_p1.json")), httpx.Response(200, text=fixture_text("oikotie_rent.json"))])
    code = await cli.probe(cli._parser().parse_args(["probe", "oikotie", "--save", str(tmp_path), "--max-price", "500000"]), no_sleep)
    assert code == 0 and found.call_count == 2 and no_sleep.calls == [5.0]
    first, second = (query(c.request) for c in found.calls)
    assert (first["cardType"], first["price[max]"], first["locations"]) == ("100", "500000", BOTH) and second["cardType"] == "101"  # the default cell: Töölö
    assert (tmp_path / "oikotie_sale.raw").exists() and (tmp_path / "oikotie_rent.raw").exists()
    out = capsys.readouterr().out
    assert re.search(r"buy: 200 homes, \d+ inside the box, capped=True", out) and "rent: 200 homes" in out


@respx.mock
async def test_probe_oikotie_stops_at_a_block(capsys, monkeypatch):
    monkeypatch.setenv("HAH_LISTINGS_OIKOTIE_PAUSE_S", "0")
    no_sleep.calls = []
    our_data()
    the_site()
    found = respx.get(SEARCH).respond(403, text="no")
    assert await cli.probe(cli._parser().parse_args(["probe", "oikotie"]), no_sleep) == 3
    assert found.call_count == 1 and "BLOCKED" in capsys.readouterr().out
