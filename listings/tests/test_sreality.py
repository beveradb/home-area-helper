"""Sreality: the recorded answers, the box, layouts as bedrooms, pages, filters, refusals, and the region.

The fixtures are the search's answers of 2026-12-08 for one grid cell of central Brno (16.60 to 16.65,
49.15 to 49.20), cut to the fields read here with one photo each: no agencies, advertisers, phone
numbers or emails (the search sends none of the last two).
"""

import json
from dataclasses import replace

import httpx
import pytest
import respx

from conftest import fixture_json, fixture_text
from fakes import FakeClock, box, make_deps
from hah_listings import cli
from hah_listings.adapters import sreality
from hah_listings.adapters.base import Blocked, SourceError
from hah_listings.adapters.sreality import SEARCH, SrealityAdapter, address, areas, layouts, results, slug, to_listing
from hah_listings.app import build_adapters
from hah_listings.catalogue import CATALOGUE, base_ids, check, upstream
from hah_listings.config import REGIONS, Settings
from hah_listings.geo import cell_bbox, cell_ring
from hah_listings.models import Filters, SearchRequest
from hah_listings.service import lookup

S = Settings()
S60 = replace(S, sreality_page_size=60)  # the page size the two recorded rent pages were asked with
CZ = REGIONS["cz"]
CELL = (332, 983)  # 16.60, 49.15 to 16.65, 49.20: central Brno, the cell the fixtures were recorded for
RING, BBOX = cell_ring(CELL, S), cell_bbox(CELL, S)
BRNO = box(*BBOX)
PLACE = {
    "city": "Brno", "city_seo_name": "brno", "citypart": "Veveří", "citypart_seo_name": "veveri", "district": "Brno-město",
    "street": "Gorkého", "street_seo_name": "gorkeho", "housenumber": "53", "streetnumber": "3", "inaccuracy_type": "address",
}


def adapter(client, s=S, slept=None) -> SrealityAdapter:
    async def sleep(seconds):
        (slept if slept is not None else []).append(seconds)

    return SrealityAdapter(client, s, sleep=sleep, rng=lambda a, b: 0.0)


def offline(s=S) -> SrealityAdapter:
    return SrealityAdapter(httpx.AsyncClient(), s)


def item(n: int, channel: str = "rent", sub=(4, "2+kk"), main=(1, "Byty"), **kw) -> dict:
    rent = channel == "rent"
    place = {**PLACE, "gps_lat": 49.17 + n * 1e-5, "gps_lon": 16.62, **kw.pop("locality", {})}
    return {
        "hash_id": 1000 + n, "advert_name": f"Pronájem bytu {sub[1]} 52\u00a0m²",
        "category_main_cb": {"name": main[1], "value": main[0]}, "category_sub_cb": {"name": sub[1], "value": sub[0]},
        "category_type_cb": {"name": "Pronájem" if rent else "Prodej", "value": 2 if rent else 1},
        "price": 15000 + n, "price_czk": 15000 + n, "price_currency_cb": {"name": "Kč", "value": 1},
        "price_unit_cb": {"name": "za měsíc", "value": 2} if rent else {"name": "za nemovitost", "value": 1},
        "advert_images": [], "locality": place,
        **kw,
    }


def answer(items, total=None) -> str:
    return json.dumps({"pagination": {"limit": 300, "offset": 0, "total": len(items) if total is None else total}, "results": items, "status_code": 200})


def sent(route) -> list[dict]:
    return [dict(c.request.url.params) for c in route.calls]


# The recorded answers


def test_recorded_answers_parse():
    found, total = results(fixture_text("sreality_rent_brno_p1.json"))
    assert len(found) == 60 and total == 182 and {r["category_type_cb"]["value"] for r in found} == {2}
    found, total = results(fixture_text("sreality_sale_brno.json"))
    assert len(found) == 300 and total == 495 and {r["category_type_cb"]["value"] for r in found} == {1}
    assert results(answer([])) == ([], 0)


def test_recorded_rentals_map_to_homes_priced_in_koruna_by_the_month():
    homes, capped = offline().parse("rent", fixture_text("sreality_rent_brno_p1.json"), CZ)
    assert len(homes) == 60 and capped is True  # 182 found, 60 on the page
    home = homes[0]
    assert home.id == "sreality:4096749644" and home.source == "sreality"
    assert home.url == "https://www.sreality.cz/detail/pronajem/byt/2+1/brno-zabrdovice-prikop/4096749644"
    assert (home.price, home.currency, home.pricePeriod) == (28490, "CZK", "month")
    assert (home.beds, home.type, home.m2, home.sqft) == (1, "flat", 112, 1206)  # "2+1 112 m²": not 1 112 m²
    assert home.address == "Příkop, Zábrdovice, Brno"
    assert (round(home.lon, 4), round(home.lat, 4)) == (16.6145, 49.1998)
    assert home.photo == "https://d18-a.sdn.cz/d_18/c_img_qH_D/kPXU1fy4LrDPHZ1LXtIdztns/e253.jpeg"
    assert home.status is None and home.tags == ["apartment"]
    assert home.extra == {"layout": "2+1", "rooms": 2, "placedBy": "street", "quarter": "Zábrdovice", "city": "Brno", "district": "Brno-město"}
    # every rental with a price says it by the month in koruna, has a photo on the one host the app allows, and is in the box asked for
    assert all(h.pricePeriod == "month" and h.currency == "CZK" and 5000 <= h.price <= 60000 for h in homes)
    assert all(h.photo and h.photo.startswith(sreality.PHOTOS) for h in homes)
    assert all(BBOX[0] <= h.lon <= BBOX[2] and BBOX[1] <= h.lat <= BBOX[3] for h in homes)
    assert all(h.m2 and 10 <= h.m2 <= 200 for h in homes)
    # one room of a shared flat says so, and carries the tag its filter reads
    room = next(h for h in homes if h.status == "Room in a shared flat")
    assert room.tags == ["apartment", "roomShare"] and room.beds is None and room.m2 == 13 and room.url.split("/")[6] == "pokoj"
    # 1+kk and 1+1 are studios
    assert sum(1 for h in homes if h.beds == 0) == 25
    second, _ = offline().parse("rent", fixture_text("sreality_rent_brno_p2.json"), CZ)
    assert len(second) == 60 and sum(1 for h in second if h.price is None and h.status == "Price on request") == 1


def test_recorded_sales():
    homes, capped = offline().parse("buy", fixture_text("sreality_sale_brno.json"), CZ)
    # 300 of 495; 6 give only the middle of a quarter or a ward and are left out
    assert len(homes) == 294 and capped is True and all(h.pricePeriod is None for h in homes)
    assert sum(1 for h in homes if h.extra.get("placedBy") == "street") == 63
    by = {h.id: h for h in homes}
    house = by["sreality:2606981196"]
    assert house.url == "https://www.sreality.cz/detail/prodej/dum/rodinny/brno-cernovice-jirankova/2606981196"
    assert (house.price, house.currency, house.type, house.beds, house.m2, house.lotSqft) == (15490000, "CZK", "house", None, 197, 3541)
    assert house.address == "Jiránkova 324/10, Černovice, Brno" and house.tags == ["house"]
    assert house.extra == {"layout": "Rodinný", "landM2": 329, "quarter": "Černovice", "city": "Brno", "district": "Brno-město"}
    # a price of 0 is a price on request: no price, no currency
    asked = by["sreality:1365205068"]
    assert asked.price is None and asked.currency is None and asked.status == "Price on request" and asked.beds is None  # "Atypický"
    assert asked.url.endswith("/detail/prodej/byt/atypicky/brno-cernovice-blatouchova/1365205068")
    assert sum(1 for h in homes if h.type == "house") == 8 and sum(1 for h in homes if h.price is None) == 3
    assert {h.url.split("/")[6] for h in homes if h.type == "house"} == {"rodinny", "vicegeneracni-dum"}


# One home


@pytest.mark.parametrize(
    ("sub", "main", "locality", "want"),
    [
        # as the site's own search pages linked homes (2026-12-08): layout or house kind, then town-quarter-street
        ((4, "2+kk"), (1, "Byty"), {"citypart_seo_name": "zabrdovice", "street_seo_name": "stara"}, "/detail/pronajem/byt/2+kk/brno-zabrdovice-stara/1001"),
        # no street: the dash stays
        ((4, "2+kk"), (1, "Byty"), {"citypart_seo_name": "zabrdovice", "street_seo_name": None}, "/detail/pronajem/byt/2+kk/brno-zabrdovice-/1001"),
        ((37, "Rodinný"), (2, "Domy"), {"citypart_seo_name": "brno", "street_seo_name": None}, "/detail/pronajem/dum/rodinny/brno-brno-/1001"),
        ((54, "Vícegenerační dům"), (2, "Domy"), {"citypart_seo_name": "cerna-pole", "street_seo_name": "tomanova"}, "/detail/pronajem/dum/vicegeneracni-dum/brno-cerna-pole-tomanova/1001"),
        ((12, "6 a více"), (1, "Byty"), {}, "/detail/pronajem/byt/6-a-vice/brno-veveri-gorkeho/1001"),
    ],
)
def test_a_homes_page_is_written_as_the_site_writes_it(sub, main, locality, want):
    assert to_listing(item(1, sub=sub, main=main, locality=locality), "rent", CZ).url == "https://www.sreality.cz" + want


def test_mapping_details():
    home = to_listing(item(1), "rent", CZ)
    assert home.id == "sreality:1001" and home.beds == 1 and home.address == "Gorkého 53/3, Veveří, Brno" and "placedBy" not in home.extra
    # the other channel's home isn't one here; nor is land, a shop, or one with no point, id or page
    assert to_listing(item(1), "buy", CZ) is None
    assert to_listing(item(1, main=(3, "Pozemky")), "rent", CZ) is None
    for bad in ({"hash_id": None}, {"hash_id": "12"}, {"hash_id": True}, {"category_sub_cb": None}, {"category_main_cb": 1}):
        assert to_listing(item(1, **bad), "rent", CZ) is None
    assert to_listing({**item(1), "locality": None}, "rent", CZ) is None
    for place in ({"gps_lat": None}, {"gps_lon": "16.6"}, {"gps_lat": float("nan")}, {"city_seo_name": None}, {"street_seo_name": "a/../b"}, {"citypart_seo_name": 7}):
        assert to_listing(item(1, locality=place), "rent", CZ) is None
    # a point that is only the middle of a quarter, a ward or anything wider says nothing about the area drawn
    for how in ("quarter", "ward", "municipality", "district", None):
        assert to_listing(item(1, locality={"inaccuracy_type": how}), "rent", CZ) is None
    assert to_listing(item(1, locality={"inaccuracy_type": "gps"}), "rent", CZ) is not None
    assert to_listing(item(1, locality={"inaccuracy_type": "street"}), "rent", CZ).extra["placedBy"] == "street"
    # a photo on a host the app doesn't allow is left out
    assert to_listing(item(1, advert_images=["//d18-a.sdn.cz/d_18/a/b.jpeg"]), "rent", CZ).photo == "https://d18-a.sdn.cz/d_18/a/b.jpeg"
    for images in (["//images.example/1.jpg"], ["https://d18-a.sdn.cz/a.jpeg"], ["//d18-a.sdn.cz/a.jpeg?x=1"], [7], "x"):
        assert to_listing(item(1, advert_images=images), "rent", CZ).photo is None
    # a rent by the night, or a sale by the square metre, is not a price we can show
    nightly = to_listing(item(1, price_unit_cb={"name": "za noc", "value": 5}), "rent", CZ)
    assert nightly.price is None and nightly.currency is None and nightly.pricePeriod is None and nightly.status == "Price on request"
    assert to_listing(item(1, "buy", price_unit_cb={"name": "za m²", "value": 3}), "buy", CZ).price is None
    sale = to_listing(item(1, "buy"), "buy", CZ)
    assert (sale.price, sale.currency, sale.pricePeriod) == (15001, "CZK", None)
    # a room for sale is not a rental room share
    assert to_listing(item(1, "buy", sub=(47, "Pokoj")), "buy", CZ).tags == ["apartment"]


@pytest.mark.parametrize(
    ("sub", "beds"),
    [((2, "1+kk"), 0), ((3, "1+1"), 0), ((4, "2+kk"), 1), ((5, "2+1"), 1), ((7, "3+1"), 2), ((9, "4+1"), 3), ((10, "5+kk"), 4), ((12, "6 a více"), 5),
     ((16, "Atypický"), None), ((47, "Pokoj"), None), ((99, "Nové"), None)],
)
def test_bedrooms_are_a_flats_rooms_less_one(sub, beds):
    assert to_listing(item(1, sub=sub), "rent", CZ).beds == beds
    assert to_listing(item(1, sub=sub, main=(2, "Domy")), "rent", CZ).beds is None  # a house's kind says no rooms


@pytest.mark.parametrize(
    ("name", "want"),
    [
        ("Pronájem bytu 2+1 112\u00a0m²", (112, None)),
        ("Prodej bytu 1+1 40 m²", (40, None)),
        ("Prodej rodinného domu 197\u00a0m², pozemek 1\u00a0329\u00a0m²", (197, 1329)),
        ("Prodej bytu 6 a více 250\u00a0m²", (250, None)),
        ("Pronájem bytu pokoje 13\u00a0m²", (13, None)),
        ("Prodej bytu 2+kk", (None, None)),
        (None, (None, None)),
    ],
)
def test_areas_are_read_from_the_adverts_name(name, want):
    assert areas(name) == want


def test_addresses_and_slugs():
    assert address(PLACE) == "Gorkého 53/3, Veveří, Brno"
    assert address({**PLACE, "housenumber": None, "streetnumber": None}) == "Gorkého, Veveří, Brno"
    assert address({**PLACE, "streetnumber": None}) == "Gorkého 53, Veveří, Brno"
    assert address({"city": "Telč", "citypart": "Telč", "street": None, "housenumber": "12"}) == "Telč"  # a number with no street is no address
    assert address({}) is None
    assert [slug(w) for w in ("2+kk", "6 a více", "Atypický", "Vícegenerační dům", "Rodinný", "Na klíč")] == ["2+kk", "6-a-vice", "atypicky", "vicegeneracni-dum", "rodinny", "na-klic"]


# Answers we cannot read


def test_answers_we_cannot_read():
    with pytest.raises(Blocked):
        results("<html><title>Just a moment...</title></html>")
    for body in ("[]", '{"results": {"a": 1}}', '{"status_code": 400, "status_message": "bad"}'):
        with pytest.raises(SourceError):
            results(body)
    assert results('{"results": [{"hash_id": 1}, 7]}') == ([{"hash_id": 1}], 1)  # no count: what came
    assert results('{"results": [{"hash_id": 1}], "pagination": {"total": "many"}}') == ([{"hash_id": 1}], 1)


@respx.mock
@pytest.mark.parametrize(("status", "error"), [(403, Blocked), (429, Blocked), (500, SourceError), (404, SourceError)])
async def test_refusals_and_failures(status, error):
    route = respx.get(SEARCH).respond(status, text="no")
    async with httpx.AsyncClient() as client:
        with pytest.raises(error):
            await adapter(client).search("rent", RING, BBOX, Filters(), CZ)
    assert route.call_count == 1  # never asked again


@respx.mock
async def test_a_challenge_page_and_a_dead_connection():
    respx.get(SEARCH).respond(200, text="<html>Checking your browser</html>")
    async with httpx.AsyncClient() as client:
        with pytest.raises(Blocked):
            await adapter(client).search("buy", RING, BBOX, Filters(), CZ)
        respx.get(SEARCH).mock(side_effect=httpx.ConnectTimeout("slow"))
        with pytest.raises(SourceError):
            await adapter(client).search("buy", RING, BBOX, Filters(), CZ)


# What is sent


def test_the_address_carries_the_box_the_channel_and_the_filters():
    a = offline()
    # as probed: flats and houses with a plain comma, the cell's box
    assert a.build_url("rent", RING, Filters()) == (
        "https://www.sreality.cz/api/v1/estates/search?category_main_cb=1,2&category_type_cb=2&limit=300&offset=0"
        "&lat_min=49.150000&lat_max=49.200000&lon_min=16.600000&lon_max=16.650000"
    )
    buy = a.build_url("buy", RING, Filters(minPrice=3000000, maxPrice=6000000.5, minBeds=1, maxBeds=1, type="houses"), page=3)
    assert "category_main_cb=2&category_type_cb=1&limit=300&offset=600&" in buy
    assert buy.endswith("&price_from=3000000&price_to=6000000.5&category_sub_cb=4,5,16")
    assert "category_main_cb=1&" in a.build_url("rent", RING, Filters(type="flats"))
    # the box of a ring that isn't one
    slanted = a.build_url("rent", [(16.6, 49.15), (16.65, 49.17), (16.62, 49.2), (16.6, 49.15)], Filters())
    assert "lat_min=49.150000&lat_max=49.200000&lon_min=16.600000&lon_max=16.650000" in slanted
    # nothing else goes upstream: floor area and type are checked on the homes that come back
    assert a.build_url("rent", RING, Filters(more={"minM2": 50, "objectType": "house"})) == a.build_url("rent", RING, Filters())


@pytest.mark.parametrize(
    ("low", "high", "want"),
    [
        (None, None, None),
        (1, 1, "4,5,16"),  # one bedroom: 2+kk and 2+1, and flats of no usual layout (their rooms unknown)
        (0, 0, "2,3,16,47"),  # studios: 1+kk, 1+1, and a room in a shared flat
        (2, None, "6,7,8,9,10,11,12,16"),
        (None, 2, "2,3,4,5,6,7,16,47"),
        (4, 9, "10,11,12,16"),
        (6, None, "12,16"),  # "6 and more" has no upper end
    ],
)
def test_bedroom_filters_go_upstream_as_layouts(low, high, want):
    assert layouts(low, high) == want


@respx.mock
async def test_the_request_is_a_plain_get_with_no_cookie():
    route = respx.get(SEARCH).respond(200, text=answer([item(1)]))
    async with httpx.AsyncClient() as client:
        homes, capped = await adapter(client).search("rent", RING, BBOX, Filters(maxPrice=20000), CZ)
    request = route.calls.last.request
    assert request.method == "GET" and "cookie" not in request.headers and request.headers["accept"] == "application/json"
    assert b"category_main_cb=1,2&" in request.url.query  # the comma as it was probed, not %2C
    assert sent(route)[0]["price_to"] == "20000" and len(homes) == 1 and capped is False


# Pages


@respx.mock
async def test_one_answer_is_one_request():
    route = respx.get(SEARCH).respond(200, text=fixture_text("sreality_rent_brno_filtered.json"))
    slept: list[float] = []
    async with httpx.AsyncClient() as client:
        homes, capped = await adapter(client, slept=slept).search("rent", RING, BBOX, Filters(minPrice=15000, maxPrice=25000, minBeds=1, maxBeds=1), CZ)
    assert route.call_count == 1 and slept == [] and len(homes) == 38 and capped is False


@respx.mock
async def test_a_second_page_is_asked_for_paced_and_no_more():
    # the two recorded pages of Brno's rentals: 60 and 60 of 182, none twice
    route = respx.get(SEARCH).mock(side_effect=[httpx.Response(200, text=fixture_text(f"sreality_rent_brno_p{p}.json")) for p in (1, 2)])
    slept: list[float] = []
    async with httpx.AsyncClient() as client:
        homes, capped = await adapter(client, S60, slept=slept).search("rent", RING, BBOX, Filters(), CZ)
    assert [(p["offset"], p["limit"]) for p in sent(route)] == [("0", "60"), ("60", "60")]
    assert slept == [2.0]  # pace_s between pages, none before the first
    assert len(homes) == 120 and len({h.id for h in homes}) == 120 and capped is True  # sreality_max_pages = 2


@respx.mock
async def test_pages_stop_at_the_cap_and_when_nothing_new_comes():
    many = [httpx.Response(200, text=answer([item(n + 10 * p) for n in range(10)], total=100)) for p in range(5)]
    route = respx.get(SEARCH).mock(side_effect=many)
    async with httpx.AsyncClient() as client:
        homes, capped = await adapter(client).search("rent", RING, BBOX, Filters(), CZ)
        assert route.call_count == 2 and len(homes) == 20 and capped is True
        route.respond(200, text=answer([item(n) for n in range(10)], total=100))
        found, total, pages = await adapter(client, replace(S, sreality_max_pages=5)).pages("rent", RING, Filters())
    assert (len(found), total, pages) == (10, 100, 2) and route.call_count == 4  # a page with nothing new ends it


@respx.mock
async def test_a_block_on_a_later_page_is_a_block():
    respx.get(SEARCH).mock(side_effect=[httpx.Response(200, text=answer([item(1)], total=9)), httpx.Response(429, text="slow down")])
    async with httpx.AsyncClient() as client:
        with pytest.raises(Blocked):
            await adapter(client).search("rent", RING, BBOX, Filters(), CZ)


@respx.mock
async def test_only_homes_inside_the_ring_are_kept():
    # a triangle: the box is asked for, and the home in the box's other half is dropped
    triangle = [(16.6, 49.15), (16.65, 49.15), (16.6, 49.2), (16.6, 49.15)]
    inside = item(1, locality={"gps_lat": 49.16, "gps_lon": 16.61})
    corner = item(2, locality={"gps_lat": 49.19, "gps_lon": 16.64})
    respx.get(SEARCH).respond(200, text=answer([inside, corner, item(3, "buy")]))
    async with httpx.AsyncClient() as client:
        homes, capped = await adapter(client).search("rent", triangle, BBOX, Filters(), CZ)
    assert [h.id for h in homes] == ["sreality:1001"] and capped is False


# The region, its settings and its filters


async def test_region_and_settings():
    assert CZ.adapters == ["sreality"] and CZ.currency == "CZK" and CZ.bbox == (12.0, 48.5, 18.9, 51.1) and CZ.redfin_market is None
    assert S.budget("sreality") == (300, "day") and (S.sreality_page_size, S.sreality_max_pages) == (300, 2)
    async with httpx.AsyncClient() as client:
        assert sreality.create(client, S).name == "sreality"
        built = build_adapters(client, S)
    assert built["sreality"].attribution == {"text": "Listings via Sreality.cz", "url": "https://www.sreality.cz"}
    assert list(REGIONS)[9:12] == ["se", "fr", "cz"]  # appended after the regions before them, ahead of the states


def test_catalogue_offers_cz_what_sreality_can_do():
    offered = {e.id for e in CATALOGUE.values() if "sreality" in e.sources}
    assert offered == {"objectType", "minM2", "maxM2", "roomShare"}
    # none goes upstream, and each is ours to check on every home: a cached answer without them stands in
    more = {"objectType": "apartment", "minM2": 50, "maxM2": 120, "roomShare": "hide"}
    assert upstream("sreality", "rent", more) == ([], []) and base_ids("sreality", "rent", more) == []


def test_checks_on_sreality_homes():
    flat = to_listing(item(1), "rent", CZ)
    assert check("objectType", flat, "apartment") and not check("objectType", flat, "house")
    assert check("minM2", flat, 50) and not check("minM2", flat, 60) and check("maxM2", flat, 52)
    assert check("roomShare", flat, "hide") and not check("roomShare", flat, "only")
    room = to_listing(item(2, sub=(47, "Pokoj")), "rent", CZ)
    assert check("roomShare", room, "only") and not check("roomShare", room, "hide")
    house = to_listing(item(3, main=(2, "Domy"), sub=(37, "Rodinný")), "rent", CZ)
    assert check("objectType", house, "house") and not check("objectType", house, "apartment")


@respx.mock
async def test_a_lookup_in_czechia():
    route = respx.get(SEARCH).mock(side_effect=[httpx.Response(200, text=fixture_text(f"sreality_rent_brno_p{p}.json")) for p in (1, 2)])
    clock = FakeClock()
    async with httpx.AsyncClient() as client:
        a = SrealityAdapter(client, S60, sleep=clock.sleep)
        deps = make_deps([a], settings=S60, clock=clock)
        r = await lookup(SearchRequest(region="cz", channel="rent", polygon=BRNO), "s1", "1.2.3.4", deps)
        assert r.source == "sreality" and r.attribution.text == "Listings via Sreality.cz" and r.attribution.url == "https://www.sreality.cz"
        assert len(r.listings) == 120 and r.cached is False and r.truncated is True and route.call_count == 2
        assert all(h.currency == "CZK" and h.pricePeriod == "month" for h in r.listings if h.price is not None)
        assert {"m2", "photo", "beds", "extra"} <= set(r.fields)
        # floor area, type and room shares are ours to check: the fresh answer serves, no request
        filtered = SearchRequest(region="cz", channel="rent", polygon=BRNO, filters={"more": {"minM2": 60, "objectType": "apartment", "roomShare": "hide"}})
        r = await lookup(filtered, "s1", "1.2.3.4", deps)
        assert r.cached is True and route.call_count == 2 and 0 < len(r.listings) < 120
        assert all(h.m2 >= 60 and h.type == "flat" and "roomShare" not in h.tags for h in r.listings)
        # a price or bedroom filter is the search's to apply, and is checked on what it sends all the same
        route.side_effect = None
        route.respond(200, text=fixture_text("sreality_rent_brno_filtered.json"))
        priced = SearchRequest(region="cz", channel="rent", polygon=BRNO, filters={"minPrice": 15000, "maxPrice": 20000, "minBeds": 1, "maxBeds": 1})
        r = await lookup(priced, "s1", "1.2.3.4", deps)
    last = sent(route)[-1]
    assert route.call_count == 3 and (last["price_from"], last["price_to"], last["category_sub_cb"]) == ("15000", "20000", "4,5,16")
    assert r.listings and all(15000 <= h.price <= 20000 and h.beds == 1 for h in r.listings) and r.truncated is False


@respx.mock
async def test_the_searchs_own_filtered_answer():
    # recorded with price_from 15000, price_to 25000 and category_sub_cb 4,5 (2+kk, 2+1): 38 of the cell's 182 rentals
    respx.get(SEARCH).respond(200, text=fixture_text("sreality_rent_brno_filtered.json"))
    unfiltered = [r for p in (1, 2) for r in fixture_json(f"sreality_rent_brno_p{p}.json")["results"]]
    async with httpx.AsyncClient() as client:
        homes, capped = await adapter(client).search("rent", RING, BBOX, Filters(minPrice=15000, maxPrice=25000, minBeds=1, maxBeds=1), CZ)
    assert len(homes) == 38 and capped is False and {h.beds for h in homes} == {1} and all(15000 <= h.price <= 25000 for h in homes)
    # each of the first 120's 26 that fit by our own reading is in the search's answer
    ours = {f"sreality:{r['hash_id']}" for r in unfiltered if r["category_sub_cb"]["value"] in (4, 5) and 15000 <= r["price_czk"] <= 25000}
    assert len(ours) == 26 and ours <= {h.id for h in homes}


# The probe


async def no_sleep(seconds):
    no_sleep.calls.append(seconds)


@respx.mock
async def test_probe_sreality(tmp_path, capsys):
    no_sleep.calls = []
    route = respx.get(SEARCH).mock(
        side_effect=[httpx.Response(200, text=fixture_text("sreality_sale_brno.json")), httpx.Response(200, text=fixture_text("sreality_rent_brno_p1.json"))]
    )
    code = await cli.probe(cli._parser().parse_args(["probe", "sreality", "--save", str(tmp_path), "--max-price", "9000000"]), no_sleep)
    assert code == 0 and route.call_count == 2 and no_sleep.calls == [5.0]
    first, second = sent(route)
    assert first["category_type_cb"] == "1" and first["price_to"] == "9000000" and second["category_type_cb"] == "2"
    assert (first["lon_min"], first["lat_min"], first["lon_max"], first["lat_max"]) == ("16.600000", "49.150000", "16.650000", "49.200000")  # central Brno
    assert (tmp_path / "sreality_sale.raw").exists() and (tmp_path / "sreality_rent.raw").exists()
    out = capsys.readouterr().out
    assert "buy: 294 homes, 294 inside the box, capped=True" in out and "rent: 60 homes, 60 inside the box" in out


@respx.mock
async def test_probe_sreality_stops_at_a_block(capsys):
    no_sleep.calls = []
    route = respx.get(SEARCH).respond(403, text="no")
    assert await cli.probe(cli._parser().parse_args(["probe", "sreality"]), no_sleep) == 3
    assert route.call_count == 1 and "BLOCKED" in capsys.readouterr().out
