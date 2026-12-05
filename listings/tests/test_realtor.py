import copy
import json
from datetime import datetime, timezone

import httpx
import pytest
import respx

from conftest import fixture_json, fixture_text
from hah_listings.adapters import realtor
from hah_listings.adapters.base import Blocked, SourceError
from hah_listings.adapters.realtor import RealtorAdapter, create, radius_miles
from hah_listings.config import REGIONS, Settings
from hah_listings.geo import cell_bbox, cell_ring
from hah_listings.models import Filters

S = Settings()
SC = REGIONS["us-sc"]
CELL = (-1599, 655)
RING, BBOX = cell_ring(CELL, S), cell_bbox(CELL, S)
URL = "https://www.realtor.com/frontdoor/graphql"
NOW = datetime(2026, 11, 30, 22, 12, tzinfo=timezone.utc).timestamp()  # when the fixtures were recorded


async def search(channel="buy", filters=None):
    async with httpx.AsyncClient() as client:
        return await RealtorAdapter(client, S, clock=lambda: NOW).search(channel, RING, BBOX, filters or Filters(), SC)


@respx.mock
async def test_sale_maps_fields():
    respx.post(URL).respond(200, text=fixture_text("realtor_sale.json"))
    homes, capped = await search()
    assert capped is False and len(homes) == 5
    h = homes[0]
    assert h.id == "realtor:6969542149"
    assert h.source == "realtor"
    assert (h.lat, h.lon) == (32.774781, -79.928219)
    assert h.url == "https://www.realtor.com/realestateandhomes-detail/17-Tradd-St_Charleston_SC_29401_M69695-42149"
    assert (h.price, h.currency, h.pricePeriod) == (4900000, "USD", None)
    # 3 full baths and 1 half: 3.5 (the source's own `baths` says 4).
    assert (h.beds, h.baths, h.type) == (3, 3.5, "house")
    assert h.address == "17 Tradd St"
    assert (h.sqft, h.lotSqft, h.yearBuilt, h.daysOnMarket) == (3054, 2178, 1754, 38)
    assert h.status == "Active"
    assert h.photo == "https://ap.rdcpix.com/bb96fc881d719d2d7c44984b1878d205l-m1789032714s.jpg"
    assert h.remarks.startswith("Circa 1754")
    assert h.units is None
    assert h.extra == {
        "city": "Charleston", "state": "SC", "zip": "29401", "county": "Charleston", "pricePerSqFt": 1604,
        "stories": 2, "tags": h.extra["tags"], "mlsStatus": "Active", "mlsId": "26029050", "mlsSource": "CHSC",
        "listedDate": "2026-10-23",
    }
    assert [x.type for x in homes] == ["house", "flat", "townhouse", "land", "other"]
    assert [x.status for x in homes] == ["Active", "Contingent", "Active", "Contingent", "Active"]
    assert homes[1].address == "8 Elliott St Apt B"  # the unit is already in the line
    assert homes[1].extra["subType"] == "condo" and "hoa" not in homes[1].extra  # a fee of 0 is unknown
    assert homes[2].extra["newConstruction"] is True
    land = homes[3].model_dump()
    assert "beds" not in land and "baths" not in land and "sqft" not in land and land["lotSqft"] == 3485


@respx.mock
async def test_rent_maps_fields_and_ranges():
    respx.post(URL).respond(200, text=fixture_text("realtor_rent.json"))
    homes, capped = await search("rent")
    assert capped is False and len(homes) == 5
    one = homes[0]
    assert one.id == "realtor:9845267587"
    assert one.url == "https://www.realtor.com/rentals/details/58-12-Broad-St_Charleston_SC_29401_M98452-67587"
    assert (one.price, one.pricePeriod, one.currency) == (14500, "month", "USD")
    assert (one.beds, one.baths, one.type, one.address) == (4, 3, "house", "58 1/2 Broad St")
    assert (one.sqft, one.yearBuilt, one.daysOnMarket, one.units) == (2382, 1800, 34, None)
    building = homes[1]
    assert building.price == 3495 and building.pricePeriod == "month"
    assert building.units.model_dump() == {"minPrice": 3495, "maxPrice": 11850, "minBeds": 1, "maxBeds": 2}
    assert building.beds is None and building.baths is None and building.sqft is None
    assert building.type == "flat" and building.status == "Active"
    assert building.extra["name"] == "Society at Laurens"
    assert (building.extra["minSqft"], building.extra["maxSqft"]) == (825, 2304)
    assert (building.extra["cats"], building.extra["dogs"]) == (True, True)
    assert homes[2].extra["cats"] is False and homes[2].address == "67 Legare St Apt 108"
    assert homes[3].photo is None and "photo" not in homes[3].model_dump()
    assert homes[4].type == "townhouse" and homes[4].baths == 2.5


@respx.mock
@pytest.mark.parametrize("fixture", ["realtor_sale.json", "realtor_rent.json"])
async def test_nothing_about_agents_is_asked_for_or_returned(fixture):
    route = respx.post(URL).respond(200, text=fixture_text(fixture))
    homes, _ = await search()
    query = json.loads(route.calls.last.request.content)["query"]
    out = json.dumps([h.model_dump() for h in homes])
    for word in ("advertiser", "agent", "broker", "office", "phone", "email", "branding"):
        assert word not in query.lower()
        assert word not in fixture_text(fixture).lower()
        assert f'"{word}' not in out.lower()


@respx.mock
async def test_request_shape():
    route = respx.post(URL).respond(200, text=fixture_text("realtor_sale.json"))
    await search()
    request = route.calls.last.request
    body = json.loads(request.content)
    assert body["operationName"] == "GetHomeSearch"
    # The centre of the cell and a radius that reaches its corners (lon first).
    assert body["variables"] == {"coordinates": [-79.925, 32.775], "radius": "2.3mi", "offset": 0}
    query = body["query"]
    assert query.startswith("query GetHomeSearch($coordinates: [Float]!, $radius: String!, $offset: Int!)")
    assert "status: for_sale nearby: { coordinates: $coordinates, radius: $radius } }" in query
    assert "limit: 200 offset: $offset" in query
    assert "list_price:" not in query and "beds:" not in query
    assert "\n" not in query
    assert request.headers["content-type"] == "application/json"
    assert request.headers["origin"] == "https://www.realtor.com"
    assert request.headers["referer"] == "https://www.realtor.com/"
    assert request.headers["user-agent"].startswith("Mozilla/5.0")
    assert request.headers["rdc-client-name"] == "RDC_WEB_SRP_FS_PAGE"
    assert "x-is-bot" not in request.headers


@respx.mock
async def test_rent_request_and_upstream_filters():
    route = respx.post(URL).respond(200, text=fixture_text("realtor_rent.json"))
    await search("rent", Filters(minPrice=1500.5, maxPrice=2500.5, minBeds=2, maxBeds=3, type="flats"))
    query = json.loads(route.calls.last.request.content)["query"]
    assert "status: for_rent" in query
    assert "list_price: { min: 1500, max: 2501 } beds: { min: 2, max: 3 }" in query
    await search("buy", Filters(maxPrice=900000, minBeds=3))
    query = json.loads(route.calls.last.request.content)["query"]
    assert "list_price: { max: 900000 } beds: { min: 3 }" in query
    assert "type:" not in query.split("results")[0]  # type is filtered in the service


def test_radius_reaches_the_corners_of_the_cell():
    assert radius_miles(BBOX) == 2.3
    assert radius_miles((-79.95, 32.75, -79.90, 32.80)) == 2.3
    assert radius_miles((-0.05, 0.0, 0.0, 0.05)) == 2.5  # wider at the equator
    assert radius_miles((-80.0, 34.0, -79.9, 34.1)) == 4.5


@respx.mock
async def test_cap_reported_from_the_total():
    payload = fixture_json("realtor_sale.json")
    payload["data"]["homeSearch"]["total"] = 265  # as recorded: 200 returned of 265
    respx.post(URL).respond(200, json=payload)
    assert (await search())[1] is True
    payload["data"]["homeSearch"]["total"] = 5
    respx.post(URL).respond(200, json=payload)
    assert (await search())[1] is False


@respx.mock
async def test_cap_reported_from_a_full_page_when_there_is_no_total():
    payload = fixture_json("realtor_sale.json")
    base = payload["data"]["homeSearch"]["results"][0]
    homes = []
    for i in range(200):
        h = copy.deepcopy(base)
        h["property_id"] = str(1000 + i)
        homes.append(h)
    payload["data"]["homeSearch"] = {"results": homes}
    respx.post(URL).respond(200, json=payload)
    listings, capped = await search()
    assert capped is True and len(listings) == 200
    payload["data"]["homeSearch"] = {"results": homes[:199]}
    respx.post(URL).respond(200, json=payload)
    assert (await search())[1] is False


@respx.mock
async def test_no_homes():
    respx.post(URL).respond(200, json={"data": {"homeSearch": {"count": 0, "total": 0, "results": None}}})
    assert await search() == ([], False)


@respx.mock
@pytest.mark.parametrize("status", [403, 429])
async def test_403_and_429_are_blocked(status):
    route = respx.post(URL).respond(status, text="<html>denied</html>")
    with pytest.raises(Blocked):
        await search()
    assert route.call_count == 1  # no retry


@respx.mock
async def test_a_page_where_json_was_expected_is_blocked():
    respx.post(URL).respond(200, text=fixture_text("redfin_challenge.html"), headers={"content-type": "text/html"})
    with pytest.raises(Blocked):
        await search()


@respx.mock
async def test_other_failures_are_source_errors():
    # Recorded: what the source answers (HTTP 200) when `limit` is over 200.
    respx.post(URL).respond(200, text=fixture_text("realtor_error.json"))
    with pytest.raises(SourceError, match="must be less than or equal to 200") as raised:
        await search()
    assert not isinstance(raised.value, Blocked)
    for body in ('{"data": {"homeSearch": null}}', "[1, 2]", '{"data": null}', '{"data": {"homeSearch": {"results": {}}}}',
                 '{"errors": "nope"}'):
        respx.post(URL).respond(200, text=body)
        with pytest.raises(SourceError):
            await search()
    respx.post(URL).respond(502, text="bad gateway")
    with pytest.raises(SourceError):
        await search()
    respx.post(URL).mock(side_effect=httpx.ReadTimeout("slow"))
    with pytest.raises(SourceError):
        await search()


@respx.mock
async def test_homes_without_a_position_id_or_link_are_skipped():
    payload = fixture_json("realtor_sale.json")
    homes = payload["data"]["homeSearch"]["results"]
    homes[0]["location"]["address"]["coordinate"] = None
    homes[1]["property_id"] = None
    homes[2]["href"] = "https://elsewhere.example/home"
    homes[2]["permalink"] = None
    homes[3]["href"] = None  # the link is rebuilt from the permalink
    homes[4]["list_price"] = None
    homes[4]["list_date"] = "not a date"
    homes.append("not a home")
    respx.post(URL).respond(200, json=payload)
    listings, _ = await search()
    assert [h.id for h in listings] == ["realtor:5424941102", "realtor:9339476616"]
    assert listings[0].url == "https://www.realtor.com/realestateandhomes-detail/29-Henrietta-St_Charleston_SC_29403_M54249-41102"
    assert listings[1].price is None and listings[1].currency is None and listings[1].daysOnMarket is None


@respx.mock
async def test_rent_link_from_the_permalink_and_future_dates():
    payload = fixture_json("realtor_rent.json")
    home = payload["data"]["homeSearch"]["results"][0]
    home["href"] = None
    home["list_date"] = "2027-01-01T00:00:00Z"
    home["flags"]["is_pending"] = True
    payload["data"]["homeSearch"]["results"] = [home]
    respx.post(URL).respond(200, json=payload)
    listings, _ = await search("rent")
    assert listings[0].url == "https://www.realtor.com/rentals/details/58-12-Broad-St_Charleston_SC_29401_M98452-67587"
    assert listings[0].daysOnMarket is None and listings[0].status == "Pending"


async def test_create_and_attribution():
    async with httpx.AsyncClient() as client:
        adapter = create(client, S)
        assert adapter.name == "realtor" and realtor.PAGE == 200
        assert adapter.attribution == {"text": "Listings via Realtor.com", "url": "https://www.realtor.com"}


@respx.mock
async def test_tags_in_filters_words():
    respx.post(URL).respond(200, text=fixture_text("realtor_rent.json"))
    homes, _ = await search("rent")
    h = homes[0]  # single_family with central_air among its tags
    assert {"house", "ac"} <= set(h.tags)
    assert all(not t.startswith("ok:") for x in homes for t in (x.tags or []))
