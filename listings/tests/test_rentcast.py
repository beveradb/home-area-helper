import json
import logging
from dataclasses import replace

import httpx
import pytest
import respx

from conftest import fixture_json, fixture_text
from hah_listings.adapters.base import Blocked, SourceError
from hah_listings.adapters.rentcast import LIMIT, RentCastAdapter, create
from hah_listings.config import REGIONS, Settings, load_settings
from hah_listings.geo import cell_bbox, cell_ring
from hah_listings.models import Filters

KEY = "rc-test-key-0123456789abcdef"
S = replace(Settings(), rentcast_key=KEY)
SC = REGIONS["us-sc"]
CELL = (-1599, 655)
RING, BBOX = cell_ring(CELL, S), cell_bbox(CELL, S)
SALE_URL = "https://api.rentcast.io/v1/listings/sale"
RENT_URL = "https://api.rentcast.io/v1/listings/rental/long-term"


async def search(channel="buy", filters=None):
    async with httpx.AsyncClient() as client:
        return await RentCastAdapter(client, S, KEY).search(channel, RING, BBOX, filters or Filters(), SC)


@respx.mock
async def test_sale_maps_fields():
    respx.get(SALE_URL).respond(200, text=fixture_text("rentcast_sale.json"))
    homes, capped = await search()
    assert capped is False and len(homes) == 3
    h = homes[0]
    assert h.id == "rentcast:12-Example-St,-Charleston,-SC-29401"
    assert h.source == "rentcast"
    assert (h.lat, h.lon) == (32.781234, -79.931234)
    # RentCast has no listing page: the link is a web search for the address.
    assert h.url == "https://www.google.com/search?q=12+Example+St%2C+Charleston%2C+SC+29401"
    assert (h.price, h.currency, h.pricePeriod) == (899000, "USD", None)
    assert (h.beds, h.baths, h.type) == (4, 2.5, "house")
    assert h.address == "12 Example St"
    assert (h.sqft, h.lotSqft, h.yearBuilt, h.daysOnMarket, h.status) == (2345, 3284, 1890, 37, "Active")
    assert h.photo is None and h.remarks is None and h.units is None
    assert h.extra == {
        "city": "Charleston", "state": "SC", "zip": "29401", "county": "Charleston", "hoa": 65,
        "listingType": "Standard", "listedDate": "2026-10-24", "mlsName": "ExampleMLS", "mlsNumber": "5519228",
        "office": "Example Residential RE",
    }
    condo = homes[1]
    assert (condo.type, condo.beds, condo.address) == ("flat", 0, "40 Sample Ave Apt 3")  # 0 beds is a studio
    assert condo.extra["builder"] == "Example Homes" and condo.extra["development"] == "Sample Lakes"
    assert condo.extra["listingType"] == "New Construction"
    land = homes[2]
    assert land.type == "land" and land.lotSqft == 10890
    assert "beds" not in land.model_dump() and "sqft" not in land.model_dump()


@respx.mock
async def test_rent_maps_fields():
    respx.get(RENT_URL).respond(200, text=fixture_text("rentcast_rent.json"))
    homes, capped = await search("rent")
    assert capped is False and len(homes) == 3
    h = homes[0]
    assert h.id == "rentcast:7-Fixture-Ct,-Unit-B,-Charleston,-SC-29401"
    assert h.url == "https://www.google.com/search?q=7+Fixture+Ct%2C+Unit+B%2C+Charleston%2C+SC+29401"
    assert (h.price, h.currency, h.pricePeriod) == (2100, "USD", "month")
    assert (h.beds, h.baths, h.type, h.address) == (2, 1, "flat", "7 Fixture Ct Unit B")
    assert (h.sqft, h.yearBuilt, h.daysOnMarket) == (950, 1972, 15)
    assert h.extra["office"] == "Example Property Management"
    assert homes[1].type == "townhouse" and "hoa" not in homes[1].extra
    unpriced = homes[2]
    assert unpriced.type == "other"
    assert unpriced.price is None and unpriced.pricePeriod is None and unpriced.currency is None


@respx.mock
@pytest.mark.parametrize("channel,url,fixture", [("buy", SALE_URL, "rentcast_sale.json"), ("rent", RENT_URL, "rentcast_rent.json")])
async def test_no_agent_or_contact_details_leave_the_adapter(channel, url, fixture):
    respx.get(url).respond(200, text=fixture_text(fixture))
    homes, _ = await search(channel)
    out = json.dumps([h.model_dump() for h in homes])
    for personal in ("Fixture Agent", "5550100", "example.com", "listingAgent", "phone", "email", "website"):
        assert personal not in out


@respx.mock
async def test_request_shape_and_key_header():
    route = respx.get(SALE_URL).respond(200, text="[]")
    assert await search() == ([], False)
    request = route.calls.last.request
    params = dict(request.url.params)
    assert params == {
        "latitude": "32.775", "longitude": "-79.925", "radius": "2.3", "status": "Active", "limit": "500", "offset": "0",
    }
    assert request.headers["x-api-key"] == KEY
    assert request.headers["accept"] == "application/json"
    assert request.headers["user-agent"].startswith("hah-listings/")
    assert KEY not in str(request.url)


@respx.mock
async def test_filters_go_upstream_as_ranges():
    route = respx.get(RENT_URL).respond(200, text="[]")
    await search("rent", Filters(minPrice=1500, maxPrice=2500.5, minBeds=2, maxBeds=3))
    params = dict(route.calls.last.request.url.params)
    assert (params["price"], params["bedrooms"]) == ("1500:2501", "2:3")
    await search("rent", Filters(minPrice=1500.9, maxBeds=3, type="flats"))
    params = dict(route.calls.last.request.url.params)
    assert (params["price"], params["bedrooms"]) == ("1500:*", "*:3")
    assert "propertyType" not in params  # type is filtered in the service


@respx.mock
async def test_cap_reported():
    base = fixture_json("rentcast_sale.json")[0]
    full = [{**base, "id": f"home-{i}"} for i in range(LIMIT)]
    respx.get(SALE_URL).respond(200, json=full)
    homes, capped = await search()
    assert LIMIT == 500 and capped is True and len(homes) == 500
    respx.get(SALE_URL).respond(200, json=full[:-1])
    assert (await search())[1] is False


@respx.mock
async def test_404_means_no_homes():
    respx.get(SALE_URL).respond(404, json={"status": 404, "error": "resource/not-found", "message": "No data found"})
    assert await search() == ([], False)


@respx.mock
async def test_429_is_blocked():
    respx.get(SALE_URL).respond(429, json={"status": 429, "error": "auth/rate-limit-exceeded"})
    with pytest.raises(Blocked):
        await search()


@respx.mock
async def test_a_page_where_json_was_expected_is_blocked():
    respx.get(SALE_URL).respond(200, text="<html><body>Just a moment...</body></html>")
    with pytest.raises(Blocked):
        await search()


@respx.mock
@pytest.mark.parametrize("status", [401, 403])
async def test_a_refused_key_is_our_error_not_a_block(status, caplog):
    respx.get(SALE_URL).respond(status, json={"status": status, "error": "auth/api-key-invalid", "message": f"key {KEY} bad"})
    with caplog.at_level(logging.ERROR, logger="hah_listings"):
        with pytest.raises(SourceError) as raised:
            await search()
    assert not isinstance(raised.value, Blocked)
    assert f"HTTP {status}" in caplog.text and "RENTCAST_KEY" in caplog.text
    assert KEY not in caplog.text and KEY not in str(raised.value)


@respx.mock
async def test_other_failures_are_source_errors():
    respx.get(SALE_URL).respond(500, text="oops")
    with pytest.raises(SourceError):
        await search()
    respx.get(SALE_URL).respond(504, text="slow")
    with pytest.raises(SourceError):
        await search()
    respx.get(SALE_URL).respond(400, json={"status": 400, "error": "resource/bad-request", "message": "bad"})
    with pytest.raises(SourceError):
        await search()
    respx.get(SALE_URL).respond(200, json={"unexpected": "shape"})
    with pytest.raises(SourceError):
        await search()


@respx.mock
async def test_the_key_never_appears_in_logs_or_exceptions(caplog):
    def explode(request):
        raise httpx.ConnectError(f"cannot connect with {request.headers['x-api-key']}", request=request)

    respx.get(SALE_URL).mock(side_effect=explode)
    with caplog.at_level(logging.DEBUG):
        with pytest.raises(SourceError) as raised:
            await search()
        respx.get(SALE_URL).respond(200, text=fixture_text("rentcast_sale.json"))
        await search()
        respx.get(SALE_URL).respond(429, text=f"slow down {KEY}")
        with pytest.raises(Blocked) as blocked:
            await search()
    assert "ConnectError" in str(raised.value)
    assert raised.value.__cause__ is None  # the httpx error, which holds the request and its headers, is not chained
    for text in (str(raised.value), repr(raised.value), str(blocked.value), caplog.text):
        assert KEY not in text
    async with httpx.AsyncClient() as client:
        adapter = RentCastAdapter(client, S, KEY)
        assert KEY not in repr(adapter) and KEY not in repr(S)


@respx.mock
async def test_homes_without_a_position_or_id_are_skipped():
    homes = fixture_json("rentcast_sale.json")
    del homes[0]["latitude"]
    del homes[1]["id"]
    homes[2]["formattedAddress"] = None
    homes.append("not a home")
    respx.get(SALE_URL).respond(200, json=homes)
    listings, _ = await search()
    assert listings == []


async def test_disabled_without_a_key():
    async with httpx.AsyncClient() as client:
        assert create(client, Settings()) is None
        assert create(client, load_settings({"RENTCAST_KEY": "  "})) is None
        adapter = create(client, load_settings({"RENTCAST_KEY": KEY}))
        assert isinstance(adapter, RentCastAdapter) and adapter.name == "rentcast"
        assert adapter.attribution == {"text": "Listings via RentCast", "url": "https://www.rentcast.io"}


@respx.mock
async def test_type_tags():
    respx.get(SALE_URL).respond(200, text=fixture_text("rentcast_sale.json"))
    homes, _ = await search("buy")
    assert "house" in homes[0].tags
