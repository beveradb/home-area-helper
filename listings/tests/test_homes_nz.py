"""homes.co.nz: the recorded answers, the area as it takes it, pages, filters, refusals, and the region.

The fixtures are the gateway's answers of 2026-12-08 for two small boxes (Ponsonby in Auckland,
central Wellington), trimmed to the fields read here, with agents, phone numbers and emails removed.
"""

import json
from dataclasses import replace

import httpx
import pytest
import respx

from conftest import fixture_json, fixture_text
from fakes import FakeClock, make_deps
from hah_listings import cli
from hah_listings.adapters import homesnz
from hah_listings.adapters.base import Blocked, SourceError
from hah_listings.adapters.funda import decode_polyline
from hah_listings.adapters.homesnz import CARDS, HomesNzAdapter, cards, polyline, price, to_listing
from hah_listings.app import build_adapters
from hah_listings.catalogue import CATALOGUE, base_ids, check, upstream
from hah_listings.config import REGIONS, Settings
from hah_listings.geo import cell_bbox, cell_ring
from hah_listings.models import Filters, Listing, SearchRequest
from hah_listings.service import lookup

S = Settings()
NZ = REGIONS["nz"]
CELL = (3495, -826)  # 174.75, -41.30 to 174.80, -41.25: central Wellington
RING, BBOX = cell_ring(CELL, S), cell_bbox(CELL, S)
# the boxes the fixtures were recorded for, (lon, lat)
PONSONBY = [(174.735, -36.845), (174.752, -36.845), (174.752, -36.862), (174.735, -36.862), (174.735, -36.845)]
WELLINGTON = {"type": "Polygon", "coordinates": [[[174.768, -41.295], [174.785, -41.295], [174.785, -41.28], [174.768, -41.28], [174.768, -41.295]]]}
T_NOW = 1_796_688_000.0  # 2026-12-08 00:00 UTC


def adapter(client, s=S, slept=None) -> HomesNzAdapter:
    async def sleep(seconds):
        (slept if slept is not None else []).append(seconds)

    return HomesNzAdapter(client, s, sleep=sleep, rng=lambda a, b: 0.0, clock=lambda: T_NOW)


def card(n: int, state: int = 3, **kw) -> dict:
    return {
        "id": f"id-{n}", "state": state, "url": f"/wellington/te-aro/{n}-test-street/x{n}",
        "point": {"lat": -41.29 + n * 1e-5, "long": 174.775}, "display_price": f"${500 + n} per week", "price": None,
        "property_details": {"display_address": f"{n} Test Street, Te Aro, Wellington City, Wellington", "num_bedrooms": 2, "num_bathrooms": 1},
        **kw,
    }


def answer(items, hits=None) -> str:
    return json.dumps({"map_items": None, "cards": items or None, "clusters": None, "hits": len(items) if hits is None else hits, "error": ""})


def sent(route) -> list[dict]:
    return [json.loads(c.request.content) for c in route.calls]


# The area


def test_area_is_latitude_first_as_the_gateway_took_it():
    # the string sent for the Ponsonby fixtures; every home in the answer was inside that box
    assert polyline(PONSONBY) == "fh{_Fw|ni`@?giBfiB??fiBgiB?"
    assert decode_polyline(polyline(RING)) == [(lat, lon) for lon, lat in RING]


# The recorded answers


def test_recorded_answers_parse():
    found, hits = cards(fixture_text("homesnz_rent_ponsonby.json"))
    assert len(found) == 35 and hits == 35 and {c["state"] for c in found} == {3}
    found, hits = cards(fixture_text("homesnz_sale_ponsonby_p1.json"))
    assert len(found) == 50 and hits == 82 and {c["state"] for c in found} == {0}
    assert cards(answer([])) == ([], 0)  # no homes: "cards" is null


def test_recorded_rentals_map_to_homes_priced_by_the_week():
    a = HomesNzAdapter(httpx.AsyncClient(), S, clock=lambda: T_NOW)
    homes, capped = a.parse("rent", fixture_text("homesnz_rent_ponsonby.json"), NZ)
    assert len(homes) == 35 and capped is False
    home = homes[0]
    assert home.id == "homesnz:bf2537e3-0353-4630-9dea-e3181a3157a4" and home.source == "homesnz"
    assert home.url == "https://homes.co.nz/address/auckland/ponsonby/2d-38-douglas-street/OYkWw"
    assert (home.price, home.currency, home.pricePeriod) == (720, "NZD", "week")
    assert (home.beds, home.baths, home.type, home.m2, home.sqft) == (2, 1, "flat", 74, 797)
    assert home.address == "2D/38-40 Douglas Street, Ponsonby"
    assert (round(home.lon, 4), round(home.lat, 4)) == (174.7426, -36.8558)
    assert home.photo == "https://s3-ap-southeast-2.amazonaws.com/homes-listing-images/16953577563872394373"
    assert home.daysOnMarket == 1 and home.status is None and (home.garage, home.parking) == (1, 1)
    assert home.extra == {
        "headline": "Ponsonby, 2 bedrooms, $720 pw", "suburb": "PONSONBY", "city": "AUCKLAND", "ownership": "Unit Title", "landM2": 89,
        "decadeBuilt": "1990", "office": "Barfoot & Thompson Mt Albert Rentals", "listedOn": "2026-12-06", "tradeMeId": "5590942049",
    }
    # every rental says its rent by the week, and has a photo on the one host the app allows
    assert all(h.pricePeriod == "week" and h.currency == "NZD" and 400 <= h.price <= 3500 for h in homes)
    assert all(h.photo and h.photo.startswith(homesnz.PHOTOS) for h in homes)
    # a home with no street address is still a home: "Freemans Bay, Auckland City"
    assert sum(1 for h in homes if h.address == "Freemans Bay, Auckland City") == 2


def test_recorded_sales_say_how_they_are_sold():
    a = HomesNzAdapter(httpx.AsyncClient(), S, clock=lambda: T_NOW)
    homes, capped = a.parse("buy", fixture_text("homesnz_sale_ponsonby_p1.json"), NZ)
    assert len(homes) == 50 and capped is True  # 82 found, 50 on the page
    by = {h.address: h for h in homes}
    auction = by["1G/21 Hargreaves Street, Freemans Bay"]
    # an auction has no price ("$20,000 Declared Reserve!!!" is its headline, not a price)
    assert auction.price is None and auction.currency is None and auction.pricePeriod is None
    assert auction.status == "Auction on 9 Dec, 12:30 pm" and auction.type == "flat"
    asking = by["19 Chamberlain Street, Grey Lynn"]
    assert (asking.price, asking.currency, asking.pricePeriod, asking.status, asking.type) == (3695000, "NZD", None, None, "house")
    over = by["15 The Boardwalk, Freemans Bay"]
    assert over.price == 999000 and over.status == "Enquiries over $999,000" and over.type is None  # a unit title with no unit number
    assert by["123 John Street, Ponsonby"].status == "Price by negotiation"
    assert sum(1 for h in homes if h.price is not None) == 28
    # a development site (no bedrooms or bathrooms on record) carries neither
    site = by["12 Jervois Road, Herne Bay"]
    assert site.beds is None and site.baths is None
    wellington, capped = a.parse("buy", fixture_text("homesnz_sale_wellington.json"), NZ)
    assert len(wellington) == 116 and capped is False and sum(1 for h in wellington if h.price is not None) == 85


def test_a_rental_with_no_bedrooms_is_a_studio():
    a = HomesNzAdapter(httpx.AsyncClient(), S, clock=lambda: T_NOW)
    homes, _ = a.parse("rent", fixture_text("homesnz_rent_wellington.json"), NZ)
    assert len(homes) == 172 and sum(1 for h in homes if h.beds == 0) == 6


@pytest.mark.parametrize(
    ("words", "channel", "want"),
    [
        ("$720 per week", "rent", 720),
        ("$1,485 per week", "rent", 1485),
        ("$650pw", "rent", 650),
        ("$2,800 per month", "rent", None),  # not on the weekly scale: no price rather than a wrong one
        ("Asking price $590,000", "buy", 590000),
        ("Enquiries over $1.2M", "buy", 1200000),
        ("Offers over $895k", "buy", 895000),
        ("Auction on 9 Dec, 12:30 pm", "buy", None),
        ("Price by negotiation", "buy", None),
        ("$1 reserve auction", "buy", None),
        ("", "buy", None),
        (None, "rent", None),
    ],
)
def test_prices_are_read_from_words(words, channel, want):
    assert price(words, channel) == want


def test_mapping_details():
    assert to_listing(card(1), "rent", NZ, T_NOW).id == "homesnz:id-1"
    # a card of another state (sold, not listed), or the other channel's, isn't a home here
    assert to_listing(card(1, state=1), "rent", NZ, T_NOW) is None and to_listing(card(1), "buy", NZ, T_NOW) is None
    for bad in ({"point": None}, {"point": {"lat": "x", "long": 174.7}}, {"point": {"lat": float("nan"), "long": 174.7}}, {"url": "https://evil.example/x"}, {"url": None}, {"id": ""}):
        assert to_listing(card(1, **bad), "rent", NZ, T_NOW) is None
    # a picture drawn from the map, or one on a host the app doesn't allow, is left out
    details = {"cover_image_url": homesnz.PHOTOS + "123", "cover_image_url_source": "listing"}
    assert to_listing(card(1, property_details=details), "rent", NZ, T_NOW).photo == homesnz.PHOTOS + "123"
    assert to_listing(card(1, property_details={**details, "cover_image_url_source": "map"}), "rent", NZ, T_NOW).photo is None
    assert to_listing(card(1, property_details={**details, "cover_image_url": "https://images.example/1.jpg"}), "rent", NZ, T_NOW).photo is None
    bare = to_listing({"id": "x", "state": 0, "url": "/a/b/c/d", "point": {"lat": -41.29, "long": 174.775}}, "buy", NZ, T_NOW)
    assert bare.model_dump() == {"id": "homesnz:x", "lat": -41.29, "lon": 174.775, "url": "https://homes.co.nz/address/a/b/c/d", "source": "homesnz"}
    old = to_listing(card(1, date="2026-11-08T10:00:00.5Z"), "rent", NZ, T_NOW)
    assert old.daysOnMarket == 29 and old.extra["listedOn"] == "2026-11-08"
    assert to_listing(card(1, date="soon"), "rent", NZ, T_NOW).daysOnMarket is None


@pytest.mark.parametrize(
    ("details", "want"),
    [
        ({"ownership_type": "Unit Title", "unit_identifier": "2D", "display_address": "2D/38 Douglas Street, Ponsonby"}, "flat"),
        ({"ownership_type": "Freehold", "unit_identifier": None, "display_address": "10 Hepburn Street, Ponsonby"}, "house"),
        ({"ownership_type": "Freehold", "unit_identifier": None, "display_address": "2/11 Leighton Street, Grey Lynn"}, None),
        ({"ownership_type": "Cross Lease", "unit_identifier": "8", "display_address": "8/89 Richmond Road, Ponsonby"}, None),
        ({"ownership_type": "Unit Title", "unit_identifier": None, "display_address": "15 The Boardwalk, Freemans Bay"}, None),
        ({}, None),
    ],
)
def test_kind_is_said_only_where_the_title_says(details, want):
    assert homesnz.kind(details) == want


# Answers we cannot read


def test_answers_we_cannot_read():
    with pytest.raises(Blocked):
        cards("<html><title>Just a moment...</title></html>")
    for body in ("[]", '{"cards": {"a": 1}, "hits": 1}', '{"cards": null, "hits": 0, "error": "polylines required"}'):
        with pytest.raises(SourceError):
            cards(body)
    assert cards('{"cards": [{"id": "a"}, 7]}') == ([{"id": "a"}], 1)  # no count: what came


@respx.mock
@pytest.mark.parametrize(("status", "error"), [(403, Blocked), (429, Blocked), (500, SourceError), (404, SourceError)])
async def test_refusals_and_failures(status, error):
    route = respx.post(CARDS).respond(status, text="no")
    async with httpx.AsyncClient() as client:
        with pytest.raises(error):
            await adapter(client).search("rent", RING, BBOX, Filters(), NZ)
    assert route.call_count == 1  # never asked again


@respx.mock
async def test_a_challenge_page_and_a_dead_connection():
    respx.post(CARDS).respond(200, text="<html>Checking your browser</html>")
    async with httpx.AsyncClient() as client:
        with pytest.raises(Blocked):
            await adapter(client).search("buy", RING, BBOX, Filters(), NZ)
        respx.post(CARDS).mock(side_effect=httpx.ConnectTimeout("slow"))
        with pytest.raises(SourceError):
            await adapter(client).search("buy", RING, BBOX, Filters(), NZ)


# What is sent


def test_body_carries_the_area_the_channel_and_the_filters():
    a = HomesNzAdapter(httpx.AsyncClient(), S)
    assert a.build_body("rent", RING, Filters()) == {
        "polylines": [polyline(RING)], "limit": 350, "page": 1, "for_sale": False, "for_rent": True, "display_rentals": True,
        "just_sold": False, "off_market": False,
    }
    buy = a.build_body("buy", RING, Filters(minPrice=1000000, maxPrice=2000000.5, minBeds=3, maxBeds=4), page=2)
    assert (buy["for_sale"], buy["for_rent"], buy["display_rentals"], buy["page"]) == (True, False, False, 2)
    assert (buy["sale_min"], buy["sale_max"], buy["num_bedrooms"], buy["num_bedrooms_max"]) == (1000000, 2000000.5, 3, 4)
    assert not any(k.startswith("rent_") for k in buy)
    rent = a.build_body("rent", RING, Filters(maxPrice=700, minBeds=2, maxBeds=2, more={"minBaths": 2, "minM2": 50}))
    assert (rent["rent_max"], rent["rent_bedrooms"], rent["rent_bedrooms_max"]) == (700, 2, 2)
    # nothing else goes upstream: bathrooms and floor area are checked on the homes that come back
    assert set(rent) == set(a.build_body("rent", RING, Filters())) | {"rent_max", "rent_bedrooms", "rent_bedrooms_max"}


@respx.mock
async def test_the_request_is_plain_json_with_no_cookie():
    route = respx.post(CARDS).respond(200, text=answer([card(1)]))
    async with httpx.AsyncClient() as client:
        homes, capped = await adapter(client).search("rent", RING, BBOX, Filters(maxPrice=600), NZ)
    request = route.calls.last.request
    assert request.headers["content-type"] == "application/json" and "cookie" not in request.headers
    assert json.loads(request.content)["rent_max"] == 600 and len(homes) == 1 and capped is False


# Pages


@respx.mock
async def test_one_answer_is_one_request():
    route = respx.post(CARDS).respond(200, text=fixture_text("homesnz_sale_wellington.json"))
    slept: list[float] = []
    async with httpx.AsyncClient() as client:
        homes, capped = await adapter(client, slept=slept).search("buy", RING, BBOX, Filters(), NZ)
    assert route.call_count == 1 and slept == [] and len(homes) == 116 and capped is False
    assert all(BBOX[0] <= h.lon <= BBOX[2] and BBOX[1] <= h.lat <= BBOX[3] for h in homes)


@respx.mock
async def test_a_second_page_is_asked_for_paced_and_no_more():
    # the two recorded pages of the Ponsonby search: 50 and 32 of 82, none twice
    route = respx.post(CARDS).mock(side_effect=[httpx.Response(200, text=fixture_text(f"homesnz_sale_ponsonby_p{p}.json")) for p in (1, 2)])
    slept: list[float] = []
    async with httpx.AsyncClient() as client:
        homes, capped = await adapter(client, slept=slept).search("buy", PONSONBY, (174.735, -36.862, 174.752, -36.845), Filters(), NZ)
    assert [b["page"] for b in sent(route)] == [1, 2] and slept == [2.0]  # pace_s between pages, none before the first
    assert len(homes) == 82 and len({h.id for h in homes}) == 82 and capped is False


@respx.mock
async def test_pages_stop_at_the_cap_and_when_nothing_new_comes():
    many = [httpx.Response(200, text=answer([card(n + 10 * p) for n in range(10)], hits=100)) for p in range(5)]
    route = respx.post(CARDS).mock(side_effect=many)
    async with httpx.AsyncClient() as client:
        homes, capped = await adapter(client).search("rent", RING, BBOX, Filters(), NZ)  # homesnz_max_pages = 2
        assert route.call_count == 2 and len(homes) == 20 and capped is True
        route.respond(200, text=answer([card(n) for n in range(10)], hits=100))
        found, hits, pages = await adapter(client, replace(S, homesnz_max_pages=5)).pages("rent", RING, Filters())
    assert (len(found), hits, pages) == (10, 100, 2) and route.call_count == 4  # a page with nothing new ends it


@respx.mock
async def test_a_block_on_a_later_page_is_a_block():
    respx.post(CARDS).mock(side_effect=[httpx.Response(200, text=answer([card(1)], hits=9)), httpx.Response(429, text="slow down")])
    async with httpx.AsyncClient() as client:
        with pytest.raises(Blocked):
            await adapter(client).search("rent", RING, BBOX, Filters(), NZ)


@respx.mock
async def test_only_homes_inside_the_ring_are_kept():
    outside = card(2, point={"lat": -41.2, "long": 174.775})  # north of the cell
    respx.post(CARDS).respond(200, text=answer([card(1), outside, card(3, state=0)]))
    async with httpx.AsyncClient() as client:
        homes, capped = await adapter(client).search("rent", RING, BBOX, Filters(), NZ)
    assert [h.id for h in homes] == ["homesnz:id-1"] and capped is False


# The region, its settings and its filters


async def test_region_and_settings():
    assert NZ.adapters == ["homesnz"] and NZ.currency == "NZD" and NZ.bbox == (166.3, -47.4, 178.7, -34.3) and NZ.redfin_market is None
    assert S.budget("homesnz") == (300, "day") and S.homesnz_max_pages == 2
    async with httpx.AsyncClient() as client:
        assert homesnz.create(client, S).name == "homesnz"
        built = build_adapters(client, S)
    assert built["homesnz"].attribution == {"text": "Listings via homes.co.nz", "url": "https://homes.co.nz"}


def test_catalogue_offers_nz_what_homes_co_nz_can_do():
    offered = {e.id for e in CATALOGUE.values() if "homesnz" in e.sources}
    assert offered == {"minBaths", "minM2", "maxM2", "maxDays"}
    assert CATALOGUE["maxDays"].channels == ("buy",)
    # none goes upstream, and each is ours to check on every home: a cached answer without them stands in
    more = {"minBaths": 2, "minM2": 50, "maxM2": 120, "maxDays": 30}
    assert upstream("homesnz", "buy", more) == ([], []) and base_ids("homesnz", "buy", more) == []


def test_checks_on_homes_co_nz_homes():
    home = Listing(id="homesnz:1", lat=-41.29, lon=174.77, url="https://homes.co.nz/address/x", source="homesnz", m2=74, baths=1, daysOnMarket=3)
    assert check("minBaths", home, 1) and not check("minBaths", home, 2)
    assert check("minM2", home, 50) and not check("minM2", home, 100) and check("maxM2", home, 80) and check("maxDays", home, 7)
    # a floor area homes.co.nz doesn't have passes: unknown is never hidden
    assert check("minM2", home.model_copy(update={"m2": None}), 100)


@respx.mock
async def test_a_lookup_in_new_zealand():
    route = respx.post(CARDS).respond(200, text=fixture_text("homesnz_rent_wellington.json"))
    clock = FakeClock(T_NOW)
    async with httpx.AsyncClient() as client:
        a = HomesNzAdapter(client, S, sleep=clock.sleep, clock=clock)
        deps = make_deps([a], clock=clock)
        r = await lookup(SearchRequest(region="nz", channel="rent", polygon=WELLINGTON), "s1", "1.2.3.4", deps)
        assert r.source == "homesnz" and r.attribution.text == "Listings via homes.co.nz" and r.attribution.url == "https://homes.co.nz"
        assert len(r.listings) == 172 and r.cached is False and r.truncated is False and route.call_count == 1
        assert all(h.currency == "NZD" and h.pricePeriod == "week" for h in r.listings) and {"m2", "photo", "baths"} <= set(r.fields)
        # bathrooms and floor area are ours to check: the fresh answer serves, no request
        filtered = SearchRequest(region="nz", channel="rent", polygon=WELLINGTON, filters={"more": {"minBaths": 2, "minM2": 60}})
        r = await lookup(filtered, "s1", "1.2.3.4", deps)
        assert r.cached is True and route.call_count == 1 and 0 < len(r.listings) < 172
        assert all(h.baths >= 2 and (h.m2 is None or h.m2 >= 60) for h in r.listings)
        # a price or bedroom filter is the gateway's to apply, and is checked on what it sends all the same:
        # this answer ignores the filter (the recorded one has every rent), and only what passes is shown
        priced = SearchRequest(region="nz", channel="rent", polygon=WELLINGTON, filters={"maxPrice": 500, "minBeds": 1, "maxBeds": 1})
        r = await lookup(priced, "s1", "1.2.3.4", deps)
    body = sent(route)[-1]
    assert route.call_count == 2 and (body["rent_max"], body["rent_bedrooms"], body["rent_bedrooms_max"]) == (500, 1, 1)
    assert r.listings and all(h.price <= 500 and h.beds == 1 for h in r.listings)


@respx.mock
async def test_the_gateways_own_filtered_answer():
    # recorded with rent_max 700 and bedrooms 2 to 2: the 4 of Ponsonby's 35 rentals that fit
    respx.post(CARDS).respond(200, text=fixture_text("homesnz_rent_ponsonby_filtered.json"))
    all_rentals = {c["id"]: c for c in fixture_json("homesnz_rent_ponsonby.json")["cards"]}
    async with httpx.AsyncClient() as client:
        homes, _ = await adapter(client).search("rent", PONSONBY, (174.735, -36.862, 174.752, -36.845), Filters(maxPrice=700, minBeds=2, maxBeds=2), NZ)
    assert sorted(h.price for h in homes) == [600, 650, 670, 695] and {h.beds for h in homes} == {2}
    ours = {f"homesnz:{i}" for i, c in all_rentals.items() if c["property_details"]["num_bedrooms"] == 2 and price(c["display_price"], "rent") <= 700}
    assert {h.id for h in homes} == ours  # the same four our own reading of the unfiltered answer picks


# The probe


async def no_sleep(seconds):
    no_sleep.calls.append(seconds)


@respx.mock
async def test_probe_homesnz(tmp_path, capsys):
    no_sleep.calls = []
    route = respx.post(CARDS).mock(
        side_effect=[httpx.Response(200, text=fixture_text("homesnz_sale_wellington.json")), httpx.Response(200, text=fixture_text("homesnz_rent_wellington.json"))]
    )
    code = await cli.probe(cli._parser().parse_args(["probe", "homesnz", "--save", str(tmp_path), "--max-price", "900000"]), no_sleep)
    assert code == 0 and route.call_count == 2 and no_sleep.calls == [5.0]
    first, second = sent(route)
    assert first["for_sale"] is True and first["sale_max"] == 900000 and second["for_rent"] is True and second["rent_max"] == 900000
    assert decode_polyline(first["polylines"][0])[0] == (-41.3, 174.75)  # the default cell: central Wellington
    assert (tmp_path / "homesnz_sale.raw").exists() and (tmp_path / "homesnz_rent.raw").exists()
    out = capsys.readouterr().out
    assert "buy: 116 homes, 116 inside the box, capped=False" in out and "rent: 172 homes, 172 inside the box" in out


@respx.mock
async def test_probe_homesnz_stops_at_a_block(capsys):
    no_sleep.calls = []
    route = respx.post(CARDS).respond(403, text="no")
    assert await cli.probe(cli._parser().parse_args(["probe", "homesnz"]), no_sleep) == 3
    assert route.call_count == 1 and "BLOCKED" in capsys.readouterr().out
