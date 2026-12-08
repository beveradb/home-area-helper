"""Bien'ici: the recorded answers, the area as it takes it, blurred positions, pages, filters, refusals, and the region.

The fixtures are the search's answers of 2026-12-08 for one grid cell of central Lyon (4.80 to 4.85,
45.75 to 45.80), cut to the fields read here with one photo each: no descriptions, titles, agencies,
phone numbers or emails.
"""

import json
from dataclasses import replace

import httpx
import pytest
import respx

from conftest import fixture_json, fixture_text
from fakes import FakeClock, box, make_deps
from hah_listings import cli
from hah_listings.adapters import bienici
from hah_listings.adapters.base import Blocked, SourceError
from hah_listings.adapters.bienici import SEARCH, BienIciAdapter, ads, point, polyline, to_listing
from hah_listings.adapters.funda import decode_polyline
from hah_listings.app import build_adapters
from hah_listings.catalogue import CATALOGUE, base_ids, check, upstream
from hah_listings.config import REGIONS, Settings
from hah_listings.geo import cell_bbox, cell_ring
from hah_listings.models import Filters, SearchRequest
from hah_listings.service import lookup

S = Settings()
S100 = replace(S, bienici_page_size=100)  # the page size the two recorded rent pages were asked with
FR = REGIONS["fr"]
CELL = (96, 915)  # 4.80, 45.75 to 4.85, 45.80: central Lyon, the cell the fixtures were recorded for
RING, BBOX = cell_ring(CELL, S), cell_bbox(CELL, S)
LYON = box(*BBOX)
T_NOW = 1_796_731_200.0  # 2026-12-08 12:00 UTC


def adapter(client, s=S, slept=None) -> BienIciAdapter:
    async def sleep(seconds):
        (slept if slept is not None else []).append(seconds)

    return BienIciAdapter(client, s, sleep=sleep, rng=lambda a, b: 0.0, clock=lambda: T_NOW)


def offline(s=S) -> BienIciAdapter:
    return BienIciAdapter(httpx.AsyncClient(), s, clock=lambda: T_NOW)


def ad(n: int, channel: str = "rent", **kw) -> dict:
    return {
        "id": f"test-{n}", "transactionType": channel, "adType": channel, "propertyType": "flat", "city": "Lyon 1er", "postalCode": "69001",
        "price": 600 + n, "roomsQuantity": 2, "bedroomsQuantity": 1, "surfaceArea": 40,
        "blurInfo": {"type": "exact", "position": {"lat": 45.76 + n * 1e-5, "lon": 4.83}},
        **kw,
    }


def answer(items, total=None) -> str:
    return json.dumps({"total": len(items) if total is None else total, "from": 0, "perPage": 300, "realEstateAds": items})


def sent(route) -> list[dict]:
    return [json.loads(c.request.url.params["filters"]) for c in route.calls]


# The area


def test_area_is_latitude_first_as_the_search_took_it():
    # the string sent for the fixtures; every ad in the answers was inside that cell
    assert polyline(RING) == "opfvG_oh\\?owHowH??nwHnwH?"
    assert decode_polyline(polyline(RING)) == [(lat, lon) for lon, lat in RING]


# The recorded answers


def test_recorded_answers_parse():
    found, total = ads(fixture_text("bienici_rent_lyon_p1.json"))
    assert len(found) == 100 and total == 476 and {a["transactionType"] for a in found} == {"rent"}
    found, total = ads(fixture_text("bienici_sale_lyon.json"))
    assert len(found) == 300 and total == 1649 and {a["transactionType"] for a in found} == {"buy"}
    assert ads(answer([])) == ([], 0)


def test_recorded_rentals_map_to_homes_priced_by_the_month():
    homes, capped = offline().parse("rent", fixture_text("bienici_rent_lyon_p1.json"), FR)
    assert len(homes) == 93 and capped is True  # 476 found, 100 on the page, 93 with a usable point
    home = homes[0]
    assert home.id == "bienici:apimo-87672897" and home.source == "bienici"
    assert home.url == "https://www.bienici.com/annonce/apimo-87672897"
    assert (home.price, home.currency, home.pricePeriod) == (700, "EUR", "month")
    assert (home.beds, home.baths, home.type, home.m2, home.sqft) == (1, None, "flat", 34, 366)
    assert home.address == "Tête d'Or - Vitton, 69006 Lyon 6e"
    assert (round(home.lon, 4), round(home.lat, 4)) == (4.8481, 45.767)
    assert home.photo == "https://file.bienici.com/photo/apimo-87672897_media.apimo.pro_cache_a45a9bdc258f151fe2456e6c9d6ddc9d_0fa8332fe5_1920-original.jpg"
    assert home.daysOnMarket == 0 and home.status is None and home.tags == ["apartment"]
    assert home.extra == {
        "rooms": 2, "placedWithinM": 50, "charges": 20, "furnished": True, "floor": 0, "energyClass": "D", "postcode": "69006", "city": "Lyon 6e",
        "listedOn": "2026-12-08",
    }
    # every rental says its rent by the month in euros, and has a photo on the one host the app allows
    assert all(h.pricePeriod == "month" and h.currency == "EUR" and 300 <= h.price <= 6000 for h in homes)
    assert all(h.photo and h.photo.startswith(bienici.PHOTOS) for h in homes)
    assert all(BBOX[0] <= h.lon <= BBOX[2] and BBOX[1] <= h.lat <= BBOX[3] for h in homes)
    # a student residence says so, and carries the tag the filter hides by default
    second, _ = offline().parse("rent", fixture_text("bienici_rent_lyon_p2.json"), FR)
    assert sum(1 for h in second if h.status == "Student residence" and "student" in h.tags) == 3


def test_the_share_of_ads_with_a_usable_point():
    # exact, or blurred to a disc of at most 250 m: 179 of 200 rentals, 284 of 300 sales, 37 of 52 houses
    a = offline()
    rent = [h for p in (1, 2) for h in a.parse("rent", fixture_text(f"bienici_rent_lyon_p{p}.json"), FR)[0]]
    sale, _ = a.parse("buy", fixture_text("bienici_sale_lyon.json"), FR)
    houses, _ = a.parse("buy", fixture_text("bienici_sale_lyon_houses.json"), FR)
    assert (len(rent), len(sale), len(houses)) == (179, 284, 37)
    # only about one in nine is the home's own point; the others say how far off they may be
    assert sum(1 for h in rent if "placedWithinM" not in h.extra) == 26 and sum(1 for h in sale if "placedWithinM" not in h.extra) == 30
    assert {h.extra.get("placedWithinM") for h in sale} == {None, 50, 100, 125, 250}
    # asked for exact points alone, that is all that is kept; with no limit, every disc
    exact = offline(replace(S, bienici_max_blur_m=0))
    assert len(exact.parse("buy", fixture_text("bienici_sale_lyon.json"), FR)[0]) == 30
    wide = offline(replace(S, bienici_max_blur_m=1000))
    assert len(wide.parse("buy", fixture_text("bienici_sale_lyon.json"), FR)[0]) == 290  # the last 10 name only their arrondissement


def test_recorded_sales():
    homes, capped = offline().parse("buy", fixture_text("bienici_sale_lyon.json"), FR)
    assert capped is True and all(h.pricePeriod is None for h in homes)
    by = {h.id: h for h in homes}
    flat = by["bienici:century-21-202_3404_4204"]
    assert (flat.price, flat.currency, flat.beds, flat.baths, flat.type, flat.m2, flat.yearBuilt) == (132000, "EUR", 1, 1, "flat", 23, 2026)
    assert flat.address == "Vaise - Rochecardon, 69009 Lyon 9e" and flat.availableFrom is None and "charges" not in flat.extra
    # a new development gives a range of prices and rooms: shown as "from", its rooms less one as bedrooms
    development = by["bienici:visiteonline-p_6413343"]
    assert development.price is None and development.currency == "EUR" and development.type is None and development.beds is None
    assert development.units.model_dump() == {"minPrice": 290000, "maxPrice": 545000, "minBeds": 1, "maxBeds": 3}
    assert development.status == "New development" and development.tags == ["newHome"]
    # one flat of a development: a price of its own, bedrooms from its rooms (it counts none)
    lot = by["bienici:mgc-BPLYOSTRO281474977588788"]
    assert (lot.price, lot.beds, lot.type, lot.status, lot.tags) == (340000, 1, None, "New development", ["newHome"])
    # a life annuity sale says so: its price is not what the home costs
    assert by["bienici:ag756537-562678046"].status == "Life annuity sale (viager)"
    assert sum(1 for h in homes if "newHome" in (h.tags or [])) == 13 and sum(1 for h in homes if h.type == "house") == 6
    houses, capped = offline().parse("buy", fixture_text("bienici_sale_lyon_houses.json"), FR)
    assert capped is False and {h.type for h in houses} == {"house"} and all(h.tags == ["house"] for h in houses)
    assert sum(1 for h in houses if h.lotSqft) > 0


@pytest.mark.parametrize(
    ("blur", "want"),
    [
        ({"type": "exact", "position": {"lat": 45.76, "lon": 4.83}}, (45.76, 4.83, None)),
        ({"type": "disk", "radius": 50, "position": {"lat": 45.76, "lon": 4.83}}, (45.76, 4.83, 50)),
        ({"type": "disk", "radius": 250, "position": {"lat": 45.76, "lon": 4.83}}, (45.76, 4.83, 250)),
        ({"type": "disk", "radius": 500, "position": {"lat": 45.76, "lon": 4.83}}, None),
        ({"type": "disk", "position": {"lat": 45.76, "lon": 4.83}}, None),  # a disc of unknown size
        ({"type": "cityOrArrondissement", "position": {"lat": 45.76, "lon": 4.83}}, None),
        ({"type": "postalCode", "radius": 50, "position": {"lat": 45.76, "lon": 4.83}}, None),  # a kind we have not met
        ({"type": "exact", "position": {"lat": "45.76", "lon": 4.83}}, None),
        ({"type": "exact", "position": {"lat": float("nan"), "lon": 4.83}}, None),
        ({"type": "exact"}, None),
        (None, None),
    ],
)
def test_a_point_is_used_only_when_it_is_near_the_home(blur, want):
    assert point({"blurInfo": blur}, 250) == want


def test_mapping_details():
    assert to_listing(ad(1), "rent", FR, T_NOW).id == "bienici:test-1"
    # the other channel's ad isn't a home here; nor is one with no usable point, id or page
    assert to_listing(ad(1), "buy", FR, T_NOW) is None
    for bad in ({"blurInfo": {"type": "cityOrArrondissement", "position": {"lat": 45.76, "lon": 4.83}}}, {"id": "a/../b"}, {"id": None}, {"id": ""}):
        assert to_listing(ad(1, **bad), "rent", FR, T_NOW) is None
    # a photo on a host the app doesn't allow is left out
    assert to_listing(ad(1, photos=[{"url": bienici.PHOTOS + "a_b-1.jpg"}]), "rent", FR, T_NOW).photo == bienici.PHOTOS + "a_b-1.jpg"
    for photos in ([{"url": "https://images.example/1.jpg"}], [{"url": bienici.PHOTOS + "a?b=1"}], [7], "x"):
        assert to_listing(ad(1, photos=photos), "rent", FR, T_NOW).photo is None
    bare = to_listing({"id": "x", "transactionType": "buy", "blurInfo": {"type": "exact", "position": {"lat": 45.76, "lon": 4.83}}}, "buy", FR, T_NOW)
    assert bare.model_dump() == {"id": "bienici:x", "lat": 45.76, "lon": 4.83, "url": "https://www.bienici.com/annonce/x", "source": "bienici"}
    # a studio counts no bedrooms: one room is none; an ad with neither says nothing
    assert to_listing(ad(1, bedroomsQuantity=None, roomsQuantity=1), "rent", FR, T_NOW).beds == 0
    assert to_listing(ad(1, bedroomsQuantity=None, roomsQuantity=4), "rent", FR, T_NOW).beds == 3
    assert to_listing(ad(1, bedroomsQuantity=None, roomsQuantity=None), "rent", FR, T_NOW).beds is None
    # bathrooms and shower rooms both count
    assert to_listing(ad(1, bathroomsQuantity=1, showerRoomsQuantity=1), "rent", FR, T_NOW).baths == 2
    old = to_listing(ad(1, publicationDate="2026-11-08T10:00:00.500Z", availableDate="2027-01-01T00:00:00.000Z"), "rent", FR, T_NOW)
    assert old.daysOnMarket == 30 and old.extra["listedOn"] == "2026-11-08" and old.availableFrom == "2027-01-01"
    assert to_listing(ad(1, publicationDate="soon"), "rent", FR, T_NOW).daysOnMarket is None
    assert to_listing(ad(1, publicationDate="2026-13-45T00:00:00Z"), "rent", FR, T_NOW).daysOnMarket is None
    assert to_listing(ad(1, yearOfConstruction=1930), "rent", FR, T_NOW).yearBuilt == 1930
    assert to_listing(ad(1, yearOfConstruction=19), "rent", FR, T_NOW).yearBuilt is None
    # no price: no currency either
    free = to_listing(ad(1, price=None), "rent", FR, T_NOW)
    assert free.price is None and free.currency is None and free.pricePeriod is None
    assert to_listing(ad(1, isInSeniorResidence=True), "rent", FR, T_NOW).status == "Senior residence"
    new = to_listing(ad(1, "buy", newProperty=True), "buy", FR, T_NOW)
    assert new.tags == ["apartment", "newHome"] and to_listing(ad(1, newProperty=True), "rent", FR, T_NOW).tags == ["apartment"]


# Answers we cannot read


def test_answers_we_cannot_read():
    with pytest.raises(Blocked):
        ads("<html><title>Just a moment...</title></html>")
    for body in ("[]", '{"realEstateAds": {"a": 1}, "total": 1}', '{"error": "bad filters"}'):
        with pytest.raises(SourceError):
            ads(body)
    assert ads('{"realEstateAds": [{"id": "a"}, 7]}') == ([{"id": "a"}], 1)  # no count: what came


@respx.mock
@pytest.mark.parametrize(("status", "error"), [(403, Blocked), (429, Blocked), (500, SourceError), (400, SourceError)])
async def test_refusals_and_failures(status, error):
    route = respx.get(SEARCH).respond(status, text="no")
    async with httpx.AsyncClient() as client:
        with pytest.raises(error):
            await adapter(client).search("rent", RING, BBOX, Filters(), FR)
    assert route.call_count == 1  # never asked again


@respx.mock
async def test_a_challenge_page_and_a_dead_connection():
    respx.get(SEARCH).respond(200, text="<html>Checking your browser</html>")
    async with httpx.AsyncClient() as client:
        with pytest.raises(Blocked):
            await adapter(client).search("buy", RING, BBOX, Filters(), FR)
        respx.get(SEARCH).mock(side_effect=httpx.ConnectTimeout("slow"))
        with pytest.raises(SourceError):
            await adapter(client).search("buy", RING, BBOX, Filters(), FR)


# What is sent


def test_filters_carry_the_area_the_channel_and_the_filters():
    a = offline()
    assert a.build_filters("rent", RING, Filters()) == {
        "size": 300, "from": 0, "page": 1, "filterType": "rent", "propertyType": ["house", "flat"], "sortBy": "publicationDate", "sortOrder": "desc",
        "onTheMarket": [True], "limit": polyline(RING),
    }
    buy = a.build_filters("buy", RING, Filters(minPrice=200000, maxPrice=400000.5, minBeds=2, maxBeds=3, type="houses"), page=3)
    assert (buy["filterType"], buy["from"], buy["page"], buy["propertyType"]) == ("buy", 600, 3, ["house"])
    assert (buy["minPrice"], buy["maxPrice"], buy["minBedrooms"], buy["maxBedrooms"]) == (200000, 400000.5, 2, 3)
    assert a.build_filters("rent", RING, Filters(type="flats"))["propertyType"] == ["flat"]
    # nothing else goes upstream: floor area, type and the rest are checked on the homes that come back
    more = a.build_filters("rent", RING, Filters(maxPrice=900, more={"minM2": 50, "objectType": "house"}))
    assert set(more) == set(a.build_filters("rent", RING, Filters())) | {"maxPrice"} and more["propertyType"] == ["house", "flat"]


@respx.mock
async def test_the_request_is_a_plain_get_with_no_cookie():
    route = respx.get(SEARCH).respond(200, text=answer([ad(1)]))
    async with httpx.AsyncClient() as client:
        homes, capped = await adapter(client).search("rent", RING, BBOX, Filters(maxPrice=900), FR)
    request = route.calls.last.request
    assert request.method == "GET" and "cookie" not in request.headers and request.headers["accept"] == "application/json"
    assert sent(route)[0]["maxPrice"] == 900 and len(homes) == 1 and capped is False


# Pages


@respx.mock
async def test_one_answer_is_one_request():
    route = respx.get(SEARCH).respond(200, text=fixture_text("bienici_sale_lyon_houses.json"))
    slept: list[float] = []
    async with httpx.AsyncClient() as client:
        homes, capped = await adapter(client, slept=slept).search("buy", RING, BBOX, Filters(type="houses"), FR)
    assert route.call_count == 1 and slept == [] and len(homes) == 37 and capped is False


@respx.mock
async def test_a_second_page_is_asked_for_paced_and_no_more():
    # the two recorded pages of Lyon's rentals: 100 and 100 of 476, none twice
    route = respx.get(SEARCH).mock(side_effect=[httpx.Response(200, text=fixture_text(f"bienici_rent_lyon_p{p}.json")) for p in (1, 2)])
    slept: list[float] = []
    async with httpx.AsyncClient() as client:
        homes, capped = await adapter(client, S100, slept=slept).search("rent", RING, BBOX, Filters(), FR)
    assert [(f["from"], f["size"], f["page"]) for f in sent(route)] == [(0, 100, 1), (100, 100, 2)]
    assert slept == [2.0]  # pace_s between pages, none before the first
    assert len(homes) == 179 and len({h.id for h in homes}) == 179 and capped is True  # bienici_max_pages = 2


@respx.mock
async def test_pages_stop_at_the_cap_and_when_nothing_new_comes():
    many = [httpx.Response(200, text=answer([ad(n + 10 * p) for n in range(10)], total=100)) for p in range(5)]
    route = respx.get(SEARCH).mock(side_effect=many)
    async with httpx.AsyncClient() as client:
        homes, capped = await adapter(client).search("rent", RING, BBOX, Filters(), FR)
        assert route.call_count == 2 and len(homes) == 20 and capped is True
        route.respond(200, text=answer([ad(n) for n in range(10)], total=100))
        found, total, pages = await adapter(client, replace(S, bienici_max_pages=5)).pages("rent", RING, Filters())
    assert (len(found), total, pages) == (10, 100, 2) and route.call_count == 4  # a page with nothing new ends it


@respx.mock
async def test_a_block_on_a_later_page_is_a_block():
    respx.get(SEARCH).mock(side_effect=[httpx.Response(200, text=answer([ad(1)], total=9)), httpx.Response(429, text="slow down")])
    async with httpx.AsyncClient() as client:
        with pytest.raises(Blocked):
            await adapter(client).search("rent", RING, BBOX, Filters(), FR)


@respx.mock
async def test_only_homes_inside_the_ring_are_kept():
    outside = ad(2, blurInfo={"type": "exact", "position": {"lat": 45.9, "lon": 4.83}})  # north of the cell
    respx.get(SEARCH).respond(200, text=answer([ad(1), outside, ad(3, "buy")]))
    async with httpx.AsyncClient() as client:
        homes, capped = await adapter(client).search("rent", RING, BBOX, Filters(), FR)
    assert [h.id for h in homes] == ["bienici:test-1"] and capped is False


# The region, its settings and its filters


async def test_region_and_settings():
    assert FR.adapters == ["bienici"] and FR.currency == "EUR" and FR.bbox == (-5.6, 41.2, 9.8, 51.3) and FR.redfin_market is None
    assert S.budget("bienici") == (300, "day") and (S.bienici_page_size, S.bienici_max_pages, S.bienici_max_blur_m) == (300, 2, 250)
    async with httpx.AsyncClient() as client:
        assert bienici.create(client, S).name == "bienici"
        built = build_adapters(client, S)
    assert built["bienici"].attribution == {"text": "Listings via Bien'ici", "url": "https://www.bienici.com"}


def test_catalogue_offers_fr_what_bienici_can_do():
    offered = {e.id for e in CATALOGUE.values() if "bienici" in e.sources}
    assert offered == {"objectType", "minM2", "maxM2", "minYear", "maxYear", "newHome", "student", "maxDays"}
    assert CATALOGUE["student"].default["bienici"] == "hide"
    # none goes upstream, and each is ours to check on every home: a cached answer without them stands in
    more = {"objectType": "apartment", "minM2": 50, "maxM2": 120, "minYear": 1950, "maxYear": 2020, "newHome": "hide", "maxDays": 30}
    assert upstream("bienici", "buy", more) == ([], []) and base_ids("bienici", "buy", more) == []
    assert upstream("bienici", "rent", {"student": "only"}) == ([], []) and base_ids("bienici", "rent", {"student": "only"}) == []


def test_checks_on_bienici_homes():
    flat = to_listing(ad(1), "rent", FR, T_NOW)
    assert check("objectType", flat, "apartment") and not check("objectType", flat, "house")
    assert check("minM2", flat, 40) and not check("minM2", flat, 50) and check("maxM2", flat, 40)
    assert check("student", flat, "hide") and not check("student", flat, "only")
    residence = to_listing(ad(2, isInStudentResidence=True), "rent", FR, T_NOW)
    assert check("student", residence, "only") and not check("student", residence, "hide")
    new = to_listing(ad(3, "buy", propertyType="programme", yearOfConstruction=2027, publicationDate="2026-12-01T00:00:00.000Z"), "buy", FR, T_NOW)
    assert check("newHome", new, "only") and not check("newHome", new, "hide") and check("minYear", new, 2000) and check("maxDays", new, 14)
    # a development names no type: a type filter doesn't hide what it can't tell
    assert check("objectType", new, "house") and check("objectType", new, "apartment")


@respx.mock
async def test_a_lookup_in_france():
    route = respx.get(SEARCH).mock(side_effect=[httpx.Response(200, text=fixture_text(f"bienici_rent_lyon_p{p}.json")) for p in (1, 2)])
    clock = FakeClock(T_NOW)
    async with httpx.AsyncClient() as client:
        a = BienIciAdapter(client, S100, sleep=clock.sleep, clock=clock)
        deps = make_deps([a], settings=S100, clock=clock)
        r = await lookup(SearchRequest(region="fr", channel="rent", polygon=LYON), "s1", "1.2.3.4", deps)
        assert r.source == "bienici" and r.attribution.text == "Listings via Bien'ici" and r.attribution.url == "https://www.bienici.com"
        assert len(r.listings) == 179 and r.cached is False and r.truncated is True and route.call_count == 2
        assert all(h.currency == "EUR" and h.pricePeriod == "month" for h in r.listings) and {"m2", "photo", "beds", "extra"} <= set(r.fields)
        # floor area, type and student housing are ours to check: the fresh answer serves, no request
        filtered = SearchRequest(region="fr", channel="rent", polygon=LYON, filters={"more": {"minM2": 60, "objectType": "apartment", "student": "hide"}})
        r = await lookup(filtered, "s1", "1.2.3.4", deps)
        assert r.cached is True and route.call_count == 2 and 0 < len(r.listings) < 179
        assert all((h.m2 is None or h.m2 >= 60) and h.type == "flat" and "student" not in h.tags for h in r.listings)
        # a price or bedroom filter is the search's to apply, and is checked on what it sends all the same
        route.side_effect = None
        route.respond(200, text=fixture_text("bienici_rent_lyon_filtered.json"))
        priced = SearchRequest(region="fr", channel="rent", polygon=LYON, filters={"minPrice": 700, "maxPrice": 1000, "minBeds": 2, "maxBeds": 2})
        r = await lookup(priced, "s1", "1.2.3.4", deps)
    last = sent(route)[-1]
    assert route.call_count == 3 and (last["minPrice"], last["maxPrice"], last["minBedrooms"], last["maxBedrooms"]) == (700, 1000, 2, 2)
    assert r.listings and all(700 <= h.price <= 1000 and h.beds == 2 for h in r.listings) and r.truncated is False


@respx.mock
async def test_the_searchs_own_filtered_answer():
    # recorded with minPrice 700, maxPrice 1200 and bedrooms 2 to 2: 55 of the cell's 476 rentals
    respx.get(SEARCH).respond(200, text=fixture_text("bienici_rent_lyon_filtered.json"))
    unfiltered = [a for p in (1, 2) for a in fixture_json(f"bienici_rent_lyon_p{p}.json")["realEstateAds"]]
    async with httpx.AsyncClient() as client:
        homes, capped = await adapter(client).search("rent", RING, BBOX, Filters(minPrice=700, maxPrice=1200, minBeds=2, maxBeds=2), FR)
    assert len(homes) == 53 and capped is False and {h.beds for h in homes} == {2} and all(700 <= h.price <= 1200 for h in homes)
    # each of the newest 200's 18 that fit by our own reading is in the search's answer
    ours = {f"bienici:{a['id']}" for a in unfiltered if a.get("bedroomsQuantity") == 2 and 700 <= a["price"] <= 1200}
    usable = {h.id for p in (1, 2) for h in offline().parse("rent", fixture_text(f"bienici_rent_lyon_p{p}.json"), FR)[0]}
    assert len(ours) == 18 and ours & usable <= {h.id for h in homes}


# The probe


async def no_sleep(seconds):
    no_sleep.calls.append(seconds)


@respx.mock
async def test_probe_bienici(tmp_path, capsys):
    no_sleep.calls = []
    route = respx.get(SEARCH).mock(
        side_effect=[httpx.Response(200, text=fixture_text("bienici_sale_lyon.json")), httpx.Response(200, text=fixture_text("bienici_rent_lyon_p1.json"))]
    )
    code = await cli.probe(cli._parser().parse_args(["probe", "bienici", "--save", str(tmp_path), "--max-price", "900000"]), no_sleep)
    assert code == 0 and route.call_count == 2 and no_sleep.calls == [5.0]
    first, second = sent(route)
    assert first["filterType"] == "buy" and first["maxPrice"] == 900000 and second["filterType"] == "rent"
    assert decode_polyline(first["limit"])[0] == (45.75, 4.8)  # the default cell: central Lyon
    assert (tmp_path / "bienici_sale.raw").exists() and (tmp_path / "bienici_rent.raw").exists()
    out = capsys.readouterr().out
    assert "buy: 284 homes, 284 inside the box, capped=True" in out and "rent: 93 homes, 93 inside the box" in out


@respx.mock
async def test_probe_bienici_stops_at_a_block(capsys):
    no_sleep.calls = []
    route = respx.get(SEARCH).respond(403, text="no")
    assert await cli.probe(cli._parser().parse_args(["probe", "bienici"]), no_sleep) == 3
    assert route.call_count == 1 and "BLOCKED" in capsys.readouterr().out
