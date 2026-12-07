"""Funda: the recorded results page, the drawn area, pages, placement by postcode, and the region."""

import json
from dataclasses import replace

import httpx
import pytest
import respx

from conftest import fixture_text
from fakes import FakeClock, make_deps
from hah_listings import cli, transport
from hah_listings.adapters import funda
from hah_listings.adapters.base import Blocked, SourceError
from hah_listings.adapters.funda import FundaAdapter, area, decode_polyline, encode_polyline, results, search_state
from hah_listings.catalogue import CATALOGUE, base_ids, check, upstream
from hah_listings.config import REGIONS, Settings
from hah_listings.geo import cell_bbox, cell_ring
from hah_listings.models import Filters, Listing, SearchRequest
from hah_listings.service import lookup

S = Settings()
NL = REGIONS["nl"]
CELL = (97, 1041)  # 4.85, 52.05 to 4.90, 52.10: Woerden
RING, BBOX = cell_ring(CELL, S), cell_bbox(CELL, S)
DATA = "https://data.homearea.info"
# the area of the recorded page as sent, and as Funda read it back (criteria.custom_area)
FIXTURE_AREA = "}ps\\__h}HqxUiYztA`rSpxUmY{tAi}Q"
FIXTURE_RING = [(4.85663, 52.1472), (4.97336, 52.15141), (4.95962, 52.04596), (4.84289, 52.05019), (4.85663, 52.1472)]
T_NOW = 1_796_515_200.0  # 2026-12-06 00:00 UTC


def page(items, total, *, criteria=None) -> str:
    """A results page in Funda's shape: the search state as a devalue reference array."""
    values: list = []

    def add(v):
        i = len(values)
        values.append(None)
        if isinstance(v, dict):
            values[i] = {k: add(x) for k, x in v.items()}
        elif isinstance(v, list):
            values[i] = [add(x) for x in v]
        else:
            values[i] = v
        return i

    add({"pinia": {"search": {"criteria": criteria or {}, "listings": items, "totalListingsCount": total}}})
    return f'<html><script type="application/json" id="__NUXT_DATA__">{json.dumps(values)}</script></html>'


def item(n: int, pc: str = "3442BT", kind: str = "house", **kw) -> dict:
    return {
        "id": n, "object_type": kind, "object_detail_page_relative_url": f"/detail/huur/woerden/huis-x-{n}/{n}/",
        "address": {"street_name": "Teststraat", "house_number": str(n), "postal_code": pc, "city": "Woerden"},
        "price": {"rent_price": [1500 + n], "rent_price_condition": "per_month"}, **kw,
    }


class Pages:
    """Stands in for curl_cffi: answers each URL from a list, and records what was asked."""

    def __init__(self, *answers):
        self.answers = list(answers)
        self.urls: list[str] = []

    async def __call__(self, url):
        self.urls.append(url)
        answer = self.answers.pop(0)
        return answer if isinstance(answer, tuple) else (200, answer)


def adapter(get, client, s=S, slept=None) -> FundaAdapter:
    async def sleep(seconds):
        (slept if slept is not None else []).append(seconds)

    return FundaAdapter(client, s, get=get, sleep=sleep, rng=lambda a, b: 0.0, clock=lambda: T_NOW)


def data_host(shards: dict[str, dict]):
    """Our data host: regions.json and the postcode shards given; any other shard is missing."""
    respx.get(f"{DATA}/regions.json").respond(200, json={"regions": [{"id": "gb", "path": "gb/x"}, {"id": "nl", "path": "nl/2026-12-05"}]})
    for four, shard in shards.items():
        respx.get(f"{DATA}/nl/2026-12-05/geocode/pc/{four}.json").respond(200, json=shard)
    respx.get(url__regex=rf"{DATA}/nl/2026-12-05/geocode/pc/\d+\.json").respond(404)


# Where each fixture home's postcode is, for these tests: inside the cell unless said otherwise.
SHARDS = {
    "3442": {"3442BT": [4.87794, 52.08593], "3442CG": [4.886, 52.087], "3442": [4.88, 52.08]},
    "3446": {"3446GJ": [4.912, 52.083]},  # east of the cell; 3446JD isn't in our data
    "3447": {"3447HA": [4.861, 52.077], "3447HB": [4.862, 52.078]},
}


# The drawn area


def test_area_is_longitude_first_as_funda_read_it_back():
    criteria = search_state(fixture_text("funda_rent.html"))["criteria"]
    echoed = [tuple(p) for p in criteria["custom_area"][0][0]]
    assert echoed == FIXTURE_RING
    assert encode_polyline(FIXTURE_RING) == FIXTURE_AREA
    assert decode_polyline(FIXTURE_AREA) == FIXTURE_RING


def test_polyline_round_trips_negative_and_rounding():
    ring = [(-79.95, 32.75), (-79.9, 32.75), (-79.9, 32.8), (-79.95, 32.75)]
    assert decode_polyline(encode_polyline(ring)) == ring
    # Google's example, written longitude first
    assert encode_polyline([(-120.2, 38.5), (-120.95, 40.7), (-126.453, 43.252)]) == "~ps|U_p~iFnnqC_ulLvxq`@_mqN"
    assert encode_polyline([(4.000005, 52.000004)]) == encode_polyline([(4.00001, 52.0)])  # halves round up


def test_a_long_area_is_simplified_to_what_funda_takes():
    import math

    ring = [(4.9 + 0.05 * math.cos(t / 400 * 2 * math.pi), 52.1 + 0.03 * math.sin(t / 400 * 2 * math.pi)) for t in range(400)]
    ring.append(ring[0])
    assert len(encode_polyline(ring)) > funda.MAX_AREA_CHARS
    short = area(ring)
    assert len(short) <= funda.MAX_AREA_CHARS
    points = decode_polyline(short)
    assert 4 <= len(points) < 400 and points[0] == points[-1]
    assert area(RING) == encode_polyline(RING)  # a cell is never touched


# The page


def test_recorded_page_parses():
    items, total = results(fixture_text("funda_rent.html"))
    assert total == 7 and len(items) == 7
    assert [i["id"] for i in items][:3] == [8107391, 8243868, 8243432]
    assert items[0]["address"]["postal_code"] == "3442BT"


def test_recorded_page_maps_to_homes():
    home = funda.to_listing(results(fixture_text("funda_rent.html"))[0][0], "rent", NL, (4.87794, 52.08593), T_NOW)
    assert home.id == "funda:8107391" and home.source == "funda"
    assert (home.lon, home.lat) == (4.87794, 52.08593)
    assert home.url == "https://www.funda.nl/detail/huur/woerden/huis-willem-van-naaldwijkstraat-5/44552754/"
    assert (home.price, home.currency, home.pricePeriod) == (2500, "EUR", "month")
    assert (home.beds, home.type, home.m2, home.sqft, home.lotSqft) == (3, "house", 106, 1141, 2659)
    assert home.address == "Willem van Naaldwijkstraat 5, 3442 BT Woerden"
    assert home.photo == (
        "https://cloud.funda.nl/tiara-media/ea919e6e-ceda-40ec-8ca2-493ceb16d472/6b4785b8-d4d9-4a4e-bcd9-cc599bf06935?options=width=464"
    )
    assert home.status == "Active" and home.daysOnMarket == 113  # listed 2026-08-14
    assert home.tags == ["house"]
    assert home.extra["energyLabel"] == "E" and home.extra["rooms"] == 5 and home.extra["office"] == "LiNDA Makelaardij"
    assert home.extra["postcode"] == "3442BT" and home.extra["plotM2"] == 247 and home.extra["listedOn"] == "2026-08-14"
    assert "baths" not in home.model_dump()


def test_mapping_details():
    to = funda.to_listing
    assert to(item(1, kind="parking"), "rent", NL, (5, 52), T_NOW) is None  # not a home
    assert to(item(1, object_detail_page_relative_url="https://evil.test/"), "rent", NL, (5, 52), T_NOW) is None
    flat = to(item(2, kind="apartment", status="under_option", construction_type="newly_built"), "rent", NL, (5, 52), T_NOW)
    assert flat.type == "flat" and flat.status == "Under option" and flat.tags == ["apartment", "newHome"]
    sale = to(
        {**item(3), "price": {"selling_price": [425000, 475000], "selling_price_range": {"gte": 425000, "lte": 475000}}},
        "buy", NL, (5, 52), T_NOW,
    )
    assert (sale.price, sale.pricePeriod) == (425000, None)
    assert sale.units.model_dump() == {"minPrice": 425000, "maxPrice": 475000}
    on_request = to({**item(4), "price": {"selling_price_condition": "on_request"}}, "buy", NL, (5, 52), T_NOW)
    assert on_request.price is None and on_request.currency is None
    weekly = to({**item(5), "price": {"rent_price": [300], "rent_price_condition": "per_week"}}, "rent", NL, (5, 52), T_NOW)
    assert weekly.price is None


@pytest.mark.parametrize(
    ("a", "want"),
    [
        ({"street_name": "Kerkstraat", "house_number": "12", "house_number_suffix": "A", "postal_code": "1017gb", "city": "Amsterdam"}, "Kerkstraat 12A, 1017 GB Amsterdam"),
        ({"street_name": "Kerkstraat", "house_number": 12, "house_number_suffix": "-2", "postal_code": "1017 GB", "city": "Amsterdam"}, "Kerkstraat 12-2, 1017 GB Amsterdam"),
        ({"street_name": "Kerkstraat", "house_number": "12", "house_number_suffix": "2", "postal_code": "1017GB"}, "Kerkstraat 12-2, 1017 GB"),
        ({"street_name": "Kerkstraat", "house_number": "12", "house_number_suffix": "BS", "city": "Amsterdam"}, "Kerkstraat 12 BS, Amsterdam"),
        ({"street_name": "Kerkstraat"}, "Kerkstraat"),
        ({"house_number": "12", "city": "Amsterdam"}, None),
    ],
)
def test_dutch_addresses(a, want):
    assert funda.address(a) == want


def test_challenge_page_is_blocked():
    with pytest.raises(Blocked):
        results(fixture_text("funda_challenge.html"))


@pytest.mark.parametrize(
    ("body", "error"),
    [
        ("<html><body>Something else</body></html>", Blocked),
        ('<script id="__NUXT_DATA__">{not json</script>', SourceError),
        ('<script id="__NUXT_DATA__">{"a": 1}</script>', SourceError),
        ('<script id="__NUXT_DATA__">[{"pinia": 1}, {}]</script>', SourceError),
        ('<script id="__NUXT_DATA__">[{"x": 5}]</script>', SourceError),
    ],
)
def test_pages_we_cannot_read(body, error):
    with pytest.raises(error):
        results(body)


def test_devalue_types():
    values = [{"a": 1, "b": 2, "c": 3, "d": -1, "e": 5, "f": 4}, ["Ref", 3], ["Set", 3, 3], 9, ["Date", "2026-12-06"], ["Map", 6, 3], "k"]
    assert funda.devalue(values) == {"a": 9, "b": [9, 9], "c": 9, "d": None, "e": {"k": 9}, "f": "2026-12-06"}
    with pytest.raises(SourceError):
        funda.devalue([{"a": 99}])


# Fetching


@pytest.mark.parametrize(("status", "error"), [(403, Blocked), (429, Blocked), (500, SourceError), (404, SourceError)])
async def test_refusals_and_failures(status, error):
    async with httpx.AsyncClient() as client:
        a = adapter(Pages((status, "no")), client)
        with pytest.raises(error):
            await a.search("rent", RING, BBOX, Filters(), NL)


async def test_a_challenge_with_http_200_is_blocked():
    async with httpx.AsyncClient() as client:
        with pytest.raises(Blocked):
            await adapter(Pages(fixture_text("funda_challenge.html")), client).search("rent", RING, BBOX, Filters(), NL)


def test_url_carries_the_area_and_the_filters():
    a = FundaAdapter(httpx.AsyncClient(), S, get=Pages())
    url = a.build_url("rent", RING, Filters())
    assert url.startswith("https://www.funda.nl/zoeken/huur/?custom_area=")
    assert "&availability=available,negotiations&object_type=house,apartment" in url and "page=" not in url
    assert decode_polyline(httpx.URL(url).params["custom_area"]) == RING
    f = Filters(minPrice=1000, maxPrice=2000.5, minBeds=2, type="flats", more={"minM2": 50, "maxM2": 120})
    params = httpx.URL(a.build_url("buy", RING, f, page=3)).params
    assert httpx.URL(a.build_url("buy", RING, f)).path == "/zoeken/koop/"
    assert params["price"] == "1000-2000.5" and params["bedrooms"] == "2-" and params["floor_area"] == "50-120"
    assert params["object_type"] == "apartment" and params["page"] == "3"
    # the catalogue's type filter wins over the basic one; one half of a range alone stays open
    params = httpx.URL(a.build_url("rent", RING, Filters(type="flats", maxBeds=3, more={"objectType": "house", "maxM2": 80}))).params
    assert params["object_type"] == "house" and params["bedrooms"] == "-3" and params["floor_area"] == "-80"
    assert httpx.URL(a.build_url("rent", RING, Filters(type="houses"))).params["object_type"] == "house"


# Pages


@respx.mock
async def test_pages_until_a_short_one_paced():
    data_host(SHARDS)
    pages = Pages(page([item(n) for n in range(15)], 40), page([item(n) for n in range(15, 30)], 40), page([item(n) for n in range(30, 33)], 40))
    slept: list[float] = []
    async with httpx.AsyncClient() as client:
        a = adapter(pages, client, replace(S, funda_max_pages=5), slept)
        homes, capped = await a.search("rent", RING, BBOX, Filters(), NL)
    assert len(pages.urls) == 3 and [httpx.URL(u).params.get("page") for u in pages.urls] == [None, "2", "3"]
    assert slept == [2.0, 2.0]  # pace_s between pages, none before the first
    assert len(homes) == 33 and capped is True  # Funda said 40; only 33 came (a short page)


@respx.mock
async def test_pages_stop_at_the_total_and_at_the_cap():
    data_host(SHARDS)
    async with httpx.AsyncClient() as client:
        full = Pages(page([item(n) for n in range(15)], 15))
        homes, capped = await adapter(full, client).search("rent", RING, BBOX, Filters(), NL)
        assert len(full.urls) == 1 and len(homes) == 15 and capped is False
        many = Pages(*(page([item(n + 15 * p) for n in range(15)], 100) for p in range(5)))
        homes, capped = await adapter(many, client).search("rent", RING, BBOX, Filters(), NL)  # funda_max_pages = 3
        assert len(many.urls) == 3 and len(homes) == 45 and capped is True
        same = Pages(page([item(n) for n in range(15)], 100), page([item(n) for n in range(15)], 100))
        _, total, fetched = await adapter(same, client).pages("rent", RING, Filters())
        assert fetched == 2 and total == 100  # a page with nothing new ends it


async def test_a_block_on_a_later_page_is_a_block():
    async with httpx.AsyncClient() as client:
        a = adapter(Pages(page([item(n) for n in range(15)], 40), (429, "slow down")), client)
        with pytest.raises(Blocked):
            await a.search("rent", RING, BBOX, Filters(), NL)


# Placement


@respx.mock
async def test_homes_are_placed_at_their_postcode_inside_the_ring():
    data_host(SHARDS)
    async with httpx.AsyncClient() as client:
        homes, capped = await adapter(Pages(fixture_text("funda_rent.html")), client).search("rent", RING, BBOX, Filters(), NL)
    # 7 results: the parking space isn't a home, 3446GJ is east of the cell, 3446JD isn't in our data
    assert [h.id for h in homes] == ["funda:8107391", "funda:8248323", "funda:8227537", "funda:8173491"]
    assert (homes[0].lon, homes[0].lat) == (4.87794, 52.08593)
    assert capped is False


@respx.mock
async def test_postcode_shards_are_fetched_once():
    data_host(SHARDS)
    async with httpx.AsyncClient() as client:
        a = adapter(Pages(page([item(1)], 1), page([item(2, pc="3442CG")], 1)), client)
        await a.search("rent", RING, BBOX, Filters(), NL)
        await a.search("rent", RING, BBOX, Filters(), NL)
    shard = respx.routes[1]
    assert shard.call_count == 1 and respx.routes[0].call_count == 1
    assert shard.calls.last.request.headers["user-agent"] == "homearea-listings"


@respx.mock
async def test_a_failing_data_host_fails_the_lookup():
    respx.get(f"{DATA}/regions.json").respond(503)
    async with httpx.AsyncClient() as client:
        with pytest.raises(SourceError):
            await adapter(Pages(page([item(1)], 1)), client).search("rent", RING, BBOX, Filters(), NL)


@respx.mock
async def test_a_region_without_data_places_nothing():
    respx.get(f"{DATA}/regions.json").respond(200, json={"regions": []})
    async with httpx.AsyncClient() as client:
        homes, _ = await adapter(Pages(page([item(1)], 1)), client).search("rent", RING, BBOX, Filters(), NL)
    assert homes == []


# The region, its settings and its filters


def test_region_and_settings():
    assert NL.adapters == ["funda"] and NL.currency == "EUR" and NL.bbox == (3.2, 50.7, 7.3, 53.7)
    assert S.budget("funda") == (300, "day") and S.funda_max_pages == 3
    assert funda.create(httpx.AsyncClient(), S).name == "funda"


def test_catalogue_offers_nl_what_funda_can_do():
    offered = {e.id for e in CATALOGUE.values() if "funda" in e.sources}
    assert offered == {"objectType", "minM2", "maxM2", "newHome", "maxDays"}
    params, ids = upstream("funda", "rent", {"objectType": "house,apartment", "minM2": 50, "maxM2": 120, "newHome": "only", "maxDays": 7})
    assert dict(params) == {"object_type": "house,apartment", "floor_area": "-120,50-"} and sorted(ids) == ["maxM2", "minM2", "objectType"]
    # everything Funda offers we can check on every home: a cached answer without them stands in
    assert base_ids("funda", "buy", {"objectType": "house", "minM2": 50}) == []


def test_checks_on_funda_homes():
    house = Listing(id="funda:1", lat=52, lon=5, url="https://www.funda.nl/detail/x/", source="funda", m2=90, tags=["house"], daysOnMarket=3)
    assert check("objectType", house, "house") and not check("objectType", house, "apartment")
    assert check("minM2", house, 80) and not check("minM2", house, 100) and check("maxM2", house, 90)
    assert check("newHome", house, "hide") and not check("newHome", house, "only") and check("maxDays", house, 7)


@respx.mock
async def test_a_lookup_in_the_netherlands(monkeypatch):
    data_host(SHARDS)
    clock = FakeClock(T_NOW)
    pages = Pages(fixture_text("funda_rent.html"))
    async with httpx.AsyncClient() as client:
        a = FundaAdapter(client, S, get=pages, sleep=clock.sleep, clock=clock)
        deps = make_deps([a], clock=clock)
        polygon = {"type": "Polygon", "coordinates": [[[4.86, 52.06], [4.89, 52.06], [4.89, 52.095], [4.86, 52.095], [4.86, 52.06]]]}
        r = await lookup(SearchRequest(region="nl", channel="rent", polygon=polygon), "s1", "1.2.3.4", deps)
        assert r.source == "funda" and r.attribution.text == "Listings via Funda" and r.attribution.url == "https://www.funda.nl"
        assert [h.id for h in r.listings] == ["funda:8107391", "funda:8248323", "funda:8227537", "funda:8173491"]
        assert all(h.currency == "EUR" for h in r.listings) and "m2" in r.fields and "photo" in r.fields
        # every Funda filter is one we can check ourselves: the fresh answer without it serves, no request
        filtered = SearchRequest(region="nl", channel="rent", polygon=polygon, filters={"more": {"objectType": "apartment", "minM2": 82}})
        r = await lookup(filtered, "s1", "1.2.3.4", deps)
    assert r.cached is True and len(pages.urls) == 1
    assert [h.id for h in r.listings] == ["funda:8248323"]  # 8173491 is an 81 m² flat
    assert r.without == {"objectType": 2, "minM2": 1}


async def test_probe_funda(tmp_path, capsys, monkeypatch):
    bodies = [page([item(n) for n in range(15)], 20, criteria={"page": 1, "price": {"min": 1000, "max": None}}), fixture_text("funda_rent.html")]
    asked = []

    async def fake_get(self, url, country):
        asked.append((url, country))
        return transport.Page(200, bodies.pop(0), self.name, 1)

    async def no_sleep(seconds):
        pass

    monkeypatch.setattr(transport.Direct, "get", fake_get)
    with respx.mock:
        data_host(SHARDS)
        argv = ["probe", "funda", "--channel", "rent", "--pages", "2", "--min-price", "1000", "--save", str(tmp_path), "--extra", "sort=date_down"]
        code = await cli.probe(cli._parser().parse_args(argv), no_sleep)
    assert code == 0 and len(asked) == 2 and {c for _, c in asked} == {"nl"}
    assert "price=1000-" in asked[0][0] and "sort=date_down" in asked[0][0] and "page=2" in asked[1][0]
    assert (tmp_path / "funda_rent_p1.html").exists() and (tmp_path / "funda_rent_p2.html").exists()
    out = capsys.readouterr().out
    assert "rent: 2 page(s), 22 results of 7" in out and "'offering_type': 'rent'" in out and "fetched via direct" in out


async def test_probe_funda_stops_at_a_block(capsys, monkeypatch):
    async def blocked(self, url, country):
        return transport.Page(403, "no", self.name, 2)

    async def no_sleep(seconds):
        pass

    monkeypatch.setattr(transport.Direct, "get", blocked)
    assert await cli.probe(cli._parser().parse_args(["probe", "funda"]), no_sleep) == 3
    assert "BLOCKED" in capsys.readouterr().out


async def test_probe_refuses_a_transport_without_its_secret(capsys):
    args = cli._parser().parse_args(["probe", "funda", "--transport", "firecrawl"])
    assert await cli.probe(args) == 2
    assert "not configured: firecrawl" in capsys.readouterr().out


async def test_probe_uses_the_transports_asked_for(capsys, monkeypatch):
    monkeypatch.setenv("FIRECRAWL_API_KEY", "fc-test")
    used = []

    async def fake_firecrawl(self, url, country):
        used.append(self.name)
        return transport.Page(200, page([item(1)], 1), self.name, 1)

    async def no_sleep(seconds):
        pass

    monkeypatch.setattr(transport.Firecrawl, "get", fake_firecrawl)
    with respx.mock:
        data_host(SHARDS)
        args = cli._parser().parse_args(["probe", "funda", "--channel", "rent", "--transport", "firecrawl"])
        assert await cli.probe(args, no_sleep) == 0
    assert used == ["firecrawl"] and "fetched via firecrawl" in capsys.readouterr().out


def test_funda_fetches_through_its_transports_in_order(monkeypatch):
    monkeypatch.setenv("PROXYEMPIRE_PROXY", "v2.proxyempire.io:5000:r_abc-country-us-sid-x:pw")
    monkeypatch.setenv("FIRECRAWL_API_KEY", "fc-test")
    from hah_listings.config import load_settings

    a = funda.create(httpx.AsyncClient(), load_settings())
    assert [t.name for t in a.chain.transports] == ["direct", "proxyempire", "firecrawl"]
    assert [t.name for t in funda.create(httpx.AsyncClient(), S).chain.transports] == ["direct"]
    assert funda.refused(403, "") and funda.refused(200, "x __akam_recaptcha_validate x") and not funda.refused(200, "<html>")


async def test_through_firecrawl_a_lookup_fetches_one_page():
    """Firecrawl takes ~12 s a page: after a page from it, the search stops (firecrawl_max_pages)."""
    from test_transport import Fake

    fire = Fake("firecrawl", (200, page([item(n) for n in range(15)], 40)), max_pages=1)
    direct = Fake("direct", (403, "no"))
    a = adapter(None, httpx.AsyncClient())
    a.chain = transport.Chain("funda", [direct, fire], funda.refused)
    a._get = a._chain_get
    items, total, pages = await a.pages("rent", RING, Filters())
    assert (len(items), total, pages, a.last_via) == (15, 40, 1, "firecrawl")
    assert fire.asked[0][1] == "nl"
