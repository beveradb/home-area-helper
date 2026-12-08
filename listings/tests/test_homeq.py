"""HomeQ: the recorded answers, the box as it takes it, pages, filters, rentals only, refusals, and the region.

The fixtures are the search's answers of 2026-12-08 for a box over Göteborg (11.85 to 12.10, 57.60
to 57.80) and one over central Stockholm, cut to the fields read here, one photo each. The search
sends no agents, phone numbers or emails.
"""

import json
from dataclasses import replace

import httpx
import pytest
import respx

from conftest import fixture_json, fixture_text
from fakes import FakeClock, make_deps
from hah_listings import cli
from hah_listings.adapters import homeq
from hah_listings.adapters.base import Blocked, SourceError
from hah_listings.adapters.homeq import SEARCH, HomeQAdapter, results, to_listing
from hah_listings.app import build_adapters
from hah_listings.catalogue import CATALOGUE, base_ids, check, upstream
from hah_listings.config import REGIONS, Settings
from hah_listings.geo import cell_bbox, cell_ring
from hah_listings.models import Filters, SearchRequest
from hah_listings.service import lookup

S = Settings()
SE = REGIONS["se"]
CELL = (239, 1154)  # 11.95, 57.70 to 12.00, 57.75: central Göteborg
RING, BBOX = cell_ring(CELL, S), cell_bbox(CELL, S)
# the box the Göteborg fixtures were recorded for, (lon, lat)
GOTEBORG = [(11.85, 57.6), (12.1, 57.6), (12.1, 57.8), (11.85, 57.8), (11.85, 57.6)]
CENTRE = {"type": "Polygon", "coordinates": [[[11.951, 57.701], [11.999, 57.701], [11.999, 57.749], [11.951, 57.749], [11.951, 57.701]]]}
T_NOW = 1_796_720_400.0  # 2026-12-08 09:00 UTC


def adapter(client, s=S, slept=None) -> HomeQAdapter:
    async def sleep(seconds):
        (slept if slept is not None else []).append(seconds)

    return HomeQAdapter(client, s, sleep=sleep, rng=lambda a, b: 0.0)


def flat(n: int, **kw) -> dict:
    return {
        "id": 9000 + n, "type": "individual", "uri": f"/lagenhet/{9000 + n}-2rum-göteborg-testgatan-{n}", "municipality": "Göteborg", "county": "Västra Götalands län",
        "city": "Göteborg", "location": {"lon": 11.97, "lat": 57.71 + n * 1e-5}, "title": f"Testgatan {n}", "audience": "everyone", "is_short_lease": False,
        "rent": 8000 + n, "rooms": 2.0, "area": 55.0, "date_access": "2027-02-01",
        **kw,
    }


def answer(items, hits=None) -> str:
    return json.dumps({"results": items, "total_hits": len(items) if hits is None else hits, "total_listings": len(items)})


def sent(route) -> list[dict]:
    return [json.loads(c.request.content) for c in route.calls]


# The recorded answers


def test_recorded_answers_parse():
    found, hits = results(fixture_text("homeq_goteborg_p1.json"))
    assert len(found) == 200 and hits == 289
    found, hits = results(fixture_text("homeq_stockholm.json"))
    assert len(found) == 12 and hits == 12 and sum(1 for r in found if r["type"] == "project") == 1
    assert results(answer([])) == ([], 0)


def test_recorded_rentals_map_to_homes_priced_by_the_month():
    homes, capped = HomeQAdapter(httpx.AsyncClient(), S).parse("rent", fixture_text("homeq_goteborg_p1.json"), SE)
    assert len(homes) == 199 and capped is True  # 289 found, 200 on the page; one is a project with no flats on offer yet
    home = homes[0]
    assert home.id == "homeq:298618" and home.source == "homeq"
    # the page's address has Swedish letters: they go into the link encoded
    assert home.url == "https://www.homeq.se/lagenhet/298618-3rum-g%C3%B6teborg-v%C3%A4stra-g%C3%B6talands-l%C3%A4n-lufttrycksgatan-5"
    assert (home.price, home.currency, home.pricePeriod) == (7686, "SEK", "month")
    assert (home.beds, home.m2, home.sqft, home.type) == (2, 78, 840, "flat")  # "3 rum": three rooms, two of them bedrooms
    assert home.address == "Lufttrycksgatan 5, Göteborg" and (home.lon, home.lat) == (11.8913104, 57.7344336)
    assert home.photo == "https://media.homeq.se/apartment_images/44085eeccc6749cbaf62edfbecf8571e.jpeg"
    assert home.availableFrom == "2027-03-01" and home.status is None and home.tags is None
    assert home.extra == {"rooms": 3, "municipality": "Göteborg", "county": "Västra Götalands län"}
    assert all(h.pricePeriod == "month" and h.currency == "SEK" and 4000 <= h.price <= 30000 for h in homes)
    assert sum(1 for h in homes if h.photo) == 196 and all(h.photo.startswith(homeq.PHOTOS) for h in homes if h.photo)
    assert all(11.85 <= h.lon <= 12.1 and 57.6 <= h.lat <= 57.8 for h in homes)  # the box asked for
    # who a flat is for, and a short lease, are said: student and senior homes as the filters' tags
    assert sum(1 for h in homes if h.tags == ["student"]) == 2 and sum(1 for h in homes if h.tags == ["senior"]) == 1
    assert sum(1 for h in homes if h.status == "Youth housing") == 4 and sum(1 for h in homes if h.status == "Short lease") == 22
    assert sum(1 for h in homes if h.beds == 0) == 65  # one room, or one and a half: a studio


def test_a_project_with_no_flats_on_offer_is_left_out():
    homes, _ = HomeQAdapter(httpx.AsyncClient(), S).parse("rent", fixture_text("homeq_stockholm.json"), SE)
    assert len(homes) == 11 and not any(h.id.startswith("homeq:p") for h in homes)
    project = {"id": 1200, "type": "project", "uri": "/projekt/1200", "municipality": "Stockholm", "city": "Hägersten", "location": {"lon": 18.0, "lat": 59.3}, "title": "Asta", "audience": [], "active_ads": 0}
    assert to_listing(project, SE) is None
    open_now = to_listing({**project, "active_ads": 3, "audience": ["student"], "rent": 9000}, SE)
    assert (open_now.id, open_now.url, open_now.price, open_now.address, open_now.tags) == ("homeq:p1200", "https://www.homeq.se/projekt/1200", None, "Hägersten", ["student"])
    assert open_now.extra == {"municipality": "Stockholm", "audience": ["student"], "project": "Asta", "homesOnOffer": 3}


def test_mapping_details():
    assert to_listing(flat(1), SE).id == "homeq:9001"
    for bad in ({"location": None}, {"location": {"lat": "x", "lon": 11.9}}, {"location": {"lat": float("nan"), "lon": 11.9}},
                {"uri": "https://evil.example/x"}, {"uri": "/lagenhet/../x"}, {"uri": "/annat/1"}, {"uri": None}, {"id": "9001"}, {"id": None}):
        assert to_listing(flat(1, **bad), SE) is None
    # a photo only from HomeQ's own image host
    assert to_listing(flat(1, images=[{"image": homeq.PHOTOS + "apartment_images/abc.jpeg"}]), SE).photo == homeq.PHOTOS + "apartment_images/abc.jpeg"
    for images in ([{"image": "https://images.example/1.jpg"}], [{"image": homeq.PHOTOS + "a?b"}], [{}], [], None):
        assert to_listing(flat(1, images=images), SE).photo is None
    # rooms as bedrooms: whole rooms, less one
    for rooms, beds in ((1.0, 0), (1.5, 0), (2.0, 1), (2.5, 1), (4.0, 3), (None, None), (0, None)):
        assert to_listing(flat(1, rooms=rooms), SE).beds == beds
    bare = to_listing({"id": 7, "uri": "/lagenhet/7", "location": {"lat": 57.7, "lon": 11.97}}, SE)
    assert bare.model_dump() == {"id": "homeq:7", "lat": 57.7, "lon": 11.97, "url": "https://www.homeq.se/lagenhet/7", "source": "homeq", "type": "flat"}
    odd = to_listing(flat(1, rent=None, date_access="soon", audience="youth", is_short_lease=True, city=None), SE)
    assert (odd.price, odd.currency, odd.pricePeriod, odd.availableFrom, odd.status) == (None, None, None, None, "Youth housing")
    assert odd.address == "Testgatan 1, Göteborg" and odd.extra["shortLease"] is True and odd.extra["audience"] == ["youth"]


# Answers we cannot read


def test_answers_we_cannot_read():
    with pytest.raises(Blocked):
        results("<html><title>Just a moment...</title></html>")
    for body in ("[]", '{"total_hits": 1}', '{"results": {"a": 1}, "total_hits": 1}'):
        with pytest.raises(SourceError):
            results(body)
    assert results('{"results": [{"id": 1}, 7]}') == ([{"id": 1}], 1)  # no count: what came


@respx.mock
@pytest.mark.parametrize(("status", "error"), [(403, Blocked), (429, Blocked), (500, SourceError), (404, SourceError)])
async def test_refusals_and_failures(status, error):
    route = respx.post(SEARCH).respond(status, text="no")
    async with httpx.AsyncClient() as client:
        with pytest.raises(error):
            await adapter(client).search("rent", RING, BBOX, Filters(), SE)
    assert route.call_count == 1  # never asked again


@respx.mock
async def test_a_challenge_page_and_a_dead_connection():
    respx.post(SEARCH).respond(200, text="<html>Checking your browser</html>")
    async with httpx.AsyncClient() as client:
        with pytest.raises(Blocked):
            await adapter(client).search("rent", RING, BBOX, Filters(), SE)
        respx.post(SEARCH).mock(side_effect=httpx.ConnectTimeout("slow"))
        with pytest.raises(SourceError):
            await adapter(client).search("rent", RING, BBOX, Filters(), SE)


# Rentals only


@respx.mock
async def test_nothing_is_for_sale_and_nothing_is_asked():
    route = respx.post(SEARCH).respond(200, text=fixture_text("homeq_goteborg_p1.json"))
    async with httpx.AsyncClient() as client:
        a = adapter(client)
        assert await a.search("buy", RING, BBOX, Filters(), SE) == ([], False)
        assert json.loads(await a.raw("buy", RING, BBOX, Filters(), SE)) == {"results": [], "total_hits": 0}
        assert a.parse("buy", fixture_text("homeq_goteborg_p1.json"), SE)[0] == []
    assert route.call_count == 0


# What is sent


def test_body_carries_the_box_and_the_filters():
    a = HomeQAdapter(httpx.AsyncClient(), S)
    # the body the Göteborg fixtures were recorded with
    assert a.build_body(GOTEBORG, Filters()) == {
        "sorting": "publish_date.desc", "geo_bounds": {"min_lat": 57.6, "min_lng": 11.85, "max_lat": 57.8, "max_lng": 12.1}, "zoom": 11, "page": 1, "amount": 200,
    }
    assert a.build_body(RING, Filters(), page=2)["geo_bounds"] == {"min_lat": 57.7, "min_lng": 11.95, "max_lat": 57.75, "max_lng": 12.0}
    # a ring that isn't a box is asked for by its box
    triangle = [(11.96, 57.71), (11.99, 57.71), (11.975, 57.74), (11.96, 57.71)]
    assert a.build_body(triangle, Filters())["geo_bounds"] == {"min_lat": 57.71, "min_lng": 11.96, "max_lat": 57.74, "max_lng": 11.99}
    # the filtered fixture's own: 8,000 to 10,000 kronor, two rooms (one bedroom)
    body = a.build_body(GOTEBORG, Filters(minPrice=8000, maxPrice=10000, minBeds=1, maxBeds=1, more={"minM2": 50}), page=2)
    assert (body["min_rent"], body["max_rent"], body["min_room"], body["max_room"], body["page"]) == (8000, 10000, 2, 2, 2)
    # nothing else goes upstream: floor area is checked on the homes that come back
    assert set(body) == set(a.build_body(GOTEBORG, Filters())) | {"min_rent", "max_rent", "min_room", "max_room"}
    # studios and up is every flat; at most a studio is at most one room
    assert "min_room" not in a.build_body(RING, Filters(minBeds=0)) and a.build_body(RING, Filters(maxBeds=0, maxPrice=7500.5))["max_room"] == 1
    assert a.build_body(RING, Filters(maxPrice=7500.5))["max_rent"] == 7500.5


@respx.mock
async def test_the_request_is_plain_json_with_no_cookie():
    route = respx.post(SEARCH).respond(200, text=answer([flat(1)]))
    async with httpx.AsyncClient() as client:
        homes, capped = await adapter(client).search("rent", RING, BBOX, Filters(maxPrice=9000), SE)
    request = route.calls.last.request
    assert request.headers["content-type"] == "application/json" and "cookie" not in request.headers
    assert json.loads(request.content)["max_rent"] == 9000 and len(homes) == 1 and capped is False


# Pages


@respx.mock
async def test_a_second_page_is_asked_for_paced_and_no_more():
    # the two recorded pages of the Göteborg search: 200 and 89 of 289, none twice
    route = respx.post(SEARCH).mock(side_effect=[httpx.Response(200, text=fixture_text(f"homeq_goteborg_p{p}.json")) for p in (1, 2)])
    slept: list[float] = []
    async with httpx.AsyncClient() as client:
        homes, capped = await adapter(client, slept=slept).search("rent", GOTEBORG, BBOX, Filters(), SE)
    assert [b["page"] for b in sent(route)] == [1, 2] and slept == [2.0]  # pace_s between pages, none before the first
    # 289 results: four are projects with nothing on offer
    assert len(homes) == 285 and len({h.id for h in homes}) == 285 and capped is False


@respx.mock
async def test_pages_stop_at_the_cap_and_when_nothing_new_comes():
    many = [httpx.Response(200, text=answer([flat(n + 10 * p) for n in range(10)], hits=100)) for p in range(5)]
    route = respx.post(SEARCH).mock(side_effect=many)
    async with httpx.AsyncClient() as client:
        homes, capped = await adapter(client).search("rent", RING, BBOX, Filters(), SE)  # homeq_max_pages = 2
        assert route.call_count == 2 and len(homes) == 20 and capped is True
        route.side_effect = None
        route.respond(200, text=answer([flat(n) for n in range(10)], hits=100))
        found, hits, pages = await adapter(client, replace(S, homeq_max_pages=5)).pages(RING, Filters())
    assert (len(found), hits, pages) == (10, 100, 2) and route.call_count == 4  # a page with nothing new ends it


@respx.mock
async def test_a_block_on_a_later_page_is_a_block():
    respx.post(SEARCH).mock(side_effect=[httpx.Response(200, text=answer([flat(1)], hits=9)), httpx.Response(429, text="slow down")])
    async with httpx.AsyncClient() as client:
        with pytest.raises(Blocked):
            await adapter(client).search("rent", RING, BBOX, Filters(), SE)


@respx.mock
async def test_only_homes_inside_the_ring_are_kept():
    respx.post(SEARCH).respond(200, text=fixture_text("homeq_goteborg_p1.json"))
    async with httpx.AsyncClient() as client:
        homes, capped = await adapter(client).search("rent", RING, BBOX, Filters(), SE)
        assert len(homes) == 25 and capped is True
        assert all(BBOX[0] <= h.lon <= BBOX[2] and BBOX[1] <= h.lat <= BBOX[3] for h in homes)
        # a drawn shape inside its box: the corner flat is in the box, not in the triangle
        triangle = [(11.96, 57.71), (11.99, 57.71), (11.975, 57.74), (11.96, 57.71)]
        respx.post(SEARCH).respond(200, text=answer([flat(1, location={"lon": 11.975, "lat": 57.715}), flat(2, location={"lon": 11.961, "lat": 57.739})]))
        homes, _ = await adapter(client).search("rent", triangle, BBOX, Filters(), SE)
    assert [h.id for h in homes] == ["homeq:9001"]


# The region, its settings and its filters


async def test_region_and_settings():
    assert SE.adapters == ["homeq"] and SE.currency == "SEK" and SE.bbox == (10.5, 55.0, 24.3, 69.2) and SE.redfin_market is None
    assert S.budget("homeq") == (300, "day") and S.homeq_max_pages == 2
    async with httpx.AsyncClient() as client:
        assert homeq.create(client, S).name == "homeq"
        built = build_adapters(client, S)
    assert built["homeq"].attribution == {"text": "Listings via HomeQ", "url": "https://www.homeq.se"}


def test_catalogue_offers_se_what_homeq_can_do():
    offered = {e.id for e in CATALOGUE.values() if "homeq" in e.sources}
    assert offered == {"minM2", "maxM2", "student", "senior"}
    # student and senior flats are hidden unless asked for, as for the American sources
    assert CATALOGUE["student"].default["homeq"] == "hide" and CATALOGUE["senior"].default["homeq"] == "hide"
    # none goes upstream, and each is ours to check on every home: a cached answer without them stands in
    more = {"minM2": 50, "maxM2": 120, "student": "hide", "senior": "hide"}
    assert upstream("homeq", "rent", more) == ([], []) and base_ids("homeq", "rent", more) == []


def test_checks_on_homeq_homes():
    home, student = to_listing(flat(1), SE), to_listing(flat(2, audience="student"), SE)
    assert check("minM2", home, 50) and not check("minM2", home, 60) and check("maxM2", home, 55)
    assert check("student", home, "hide") and not check("student", student, "hide") and check("student", student, "only")
    assert not check("senior", to_listing(flat(3, audience="senior"), SE), "hide")
    assert check("minM2", to_listing(flat(4, area=None), SE), 100)  # a floor area HomeQ doesn't give passes: unknown is never hidden


@respx.mock
async def test_a_lookup_in_sweden():
    route = respx.post(SEARCH).respond(200, text=fixture_text("homeq_goteborg_p1.json"))
    clock = FakeClock(T_NOW)
    async with httpx.AsyncClient() as client:
        a = HomeQAdapter(client, S, sleep=clock.sleep, rng=lambda a, b: 0.0)
        deps = make_deps([a], clock=clock)
        r = await lookup(SearchRequest(region="se", channel="rent", polygon=CENTRE), "s1", "1.2.3.4", deps)
        assert r.source == "homeq" and r.attribution.text == "Listings via HomeQ" and r.attribution.url == "https://www.homeq.se"
        assert 0 < len(r.listings) <= 25 and r.cached is False and r.truncated is True
        assert all(h.currency == "SEK" and h.pricePeriod == "month" for h in r.listings) and {"m2", "photo", "availableFrom"} <= set(r.fields)
        asked = route.call_count
        # floor area is ours to check: the fresh answer serves, no request
        filtered = SearchRequest(region="se", channel="rent", polygon=CENTRE, filters={"more": {"minM2": 60}})
        r = await lookup(filtered, "s1", "1.2.3.4", deps)
        assert r.cached is True and route.call_count == asked and r.listings and all(h.m2 >= 60 for h in r.listings)
        # rent and bedrooms are HomeQ's to apply (as rooms), and are checked on what it sends all the same
        respx.post(SEARCH).respond(200, text=fixture_text("homeq_goteborg_filtered.json"))
        priced = SearchRequest(region="se", channel="rent", polygon=CENTRE, filters={"minPrice": 8000, "maxPrice": 10000, "minBeds": 1, "maxBeds": 1})
        r = await lookup(priced, "s1", "1.2.3.4", deps)
        body = json.loads(respx.calls.last.request.content)
        assert (body["min_rent"], body["max_rent"], body["min_room"], body["max_room"]) == (8000, 10000, 2, 2)
        assert r.truncated is False and r.listings and all(8000 <= h.price <= 10000 and h.beds == 1 for h in r.listings)
        # buying: nothing found, not an error, and HomeQ isn't asked
        asked = len(respx.calls)
        r = await lookup(SearchRequest(region="se", channel="buy", polygon=CENTRE), "s1", "1.2.3.4", deps)
    assert r.listings == [] and r.incomplete is False and r.truncated is False and len(respx.calls) == asked


def test_homeqs_own_filtered_answer_is_what_our_reading_picks():
    # recorded with min_rent 8000, max_rent 10000, min_room 2, max_room 2: the 27 of Göteborg's 289 that fit
    theirs = {r["id"] for r in fixture_json("homeq_goteborg_filtered.json")["results"]}
    both = fixture_json("homeq_goteborg_p1.json")["results"] + fixture_json("homeq_goteborg_p2.json")["results"]
    ours = {r["id"] for r in both if r.get("rooms") == 2 and 8000 <= (r.get("rent") or 0) <= 10000}
    assert len(theirs) == 27 and ours == theirs


# The probe


async def no_sleep(seconds):
    no_sleep.calls.append(seconds)


@respx.mock
async def test_probe_homeq(tmp_path, capsys):
    no_sleep.calls = []
    route = respx.post(SEARCH).respond(200, text=fixture_text("homeq_goteborg_p1.json"))
    code = await cli.probe(cli._parser().parse_args(["probe", "homeq", "--save", str(tmp_path), "--max-price", "12000"]), no_sleep)
    # buy asks nothing; rent is one request for the default cell, central Göteborg
    assert code == 0 and route.call_count == 1 and no_sleep.calls == [5.0]
    body = sent(route)[0]
    assert body["max_rent"] == 12000 and body["geo_bounds"] == {"min_lat": 57.7, "min_lng": 11.95, "max_lat": 57.75, "max_lng": 12.0}
    assert (tmp_path / "homeq_rent.raw").exists()
    out = capsys.readouterr().out
    assert "buy: 0 homes" in out and "rent: 199 homes, 25 inside the box, capped=True" in out


@respx.mock
async def test_probe_homeq_stops_at_a_block(capsys):
    no_sleep.calls = []
    route = respx.post(SEARCH).respond(403, text="no")
    assert await cli.probe(cli._parser().parse_args(["probe", "homeq", "--channel", "rent"]), no_sleep) == 3
    assert route.call_count == 1 and "BLOCKED" in capsys.readouterr().out
