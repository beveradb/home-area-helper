import copy
import json

import httpx
import pytest
import respx

from conftest import fixture_json, fixture_text
from hah_listings.adapters.base import Blocked, SourceError
from hah_listings.adapters.redfin import RedfinAdapter, create
from hah_listings.config import REGIONS, Settings
from hah_listings.geo import cell_bbox, cell_ring
from hah_listings.models import Filters

S = Settings()
SC = REGIONS["us-sc"]
CELL = (-1599, 655)
RING, BBOX = cell_ring(CELL, S), cell_bbox(CELL, S)
SALE_URL = "https://www.redfin.com/stingray/api/gis"
RENT_URL = "https://www.redfin.com/stingray/api/v1/search/rentals"
ENCODED_RING = "-79.95%2032.75%2C-79.9%2032.75%2C-79.9%2032.8%2C-79.95%2032.8%2C-79.95%2032.75"


def sale_body(payload=None) -> str:
    # Redfin prefixes its sale responses with `{}&&`; the fixture file is the JSON after it.
    return "{}&&" + json.dumps(payload or fixture_json("redfin_sale.json"))


async def search(channel="buy", filters=None, **route):
    async with httpx.AsyncClient() as client:
        return await RedfinAdapter(client, S).search(channel, RING, BBOX, filters or Filters(), SC)


@respx.mock
async def test_sale_maps_fields():
    respx.get(SALE_URL).respond(200, text=sale_body())
    homes, capped = await search()
    assert capped is False
    assert len(homes) == 5
    h = homes[0]
    assert h.id == "redfin:68653687"
    assert h.source == "redfin"
    assert (h.lat, h.lon) == (32.7919555, -79.9360903)
    assert h.url == "https://www.redfin.com/SC/Charleston/36-Mary-St-29403/home/68653687"
    assert (h.price, h.currency, h.pricePeriod) == (2800000, "USD", None)
    assert (h.beds, h.baths, h.type) == (4, 3.5, "house")
    assert h.address == "36 Mary St"
    assert (h.sqft, h.lotSqft, h.yearBuilt, h.daysOnMarket) == (3407, 9147, 1835, 1)
    assert h.status == "Active"
    assert h.remarks.startswith("Behind a private gate")
    assert h.extra["city"] == "Charleston" and h.extra["zip"] == "29403"
    assert [x.type for x in homes] == ["house", "flat", "townhouse", "land", "house"]
    assert homes[3].beds is None and "beds" not in homes[3].model_dump()


@respx.mock
async def test_sale_photo_only_for_the_verified_pattern():
    respx.get(SALE_URL).respond(200, text=sale_body())
    homes, _ = await search()
    # photos "0-53:0": first photo, version 0 (the one URL shape that was checked against the CDN).
    assert homes[0].photo == "https://ssl.cdn-redfin.com/photo/151/mbphoto/538/genMid.26031538_0.jpg"
    assert homes[1].photo == "https://ssl.cdn-redfin.com/photo/151/mbphoto/209/genMid.26031209_0.jpg"
    # Other photo versions use a URL shape that has not been checked, so no photo is claimed.
    assert homes[2].photo is None and homes[4].photo is None


@respx.mock
async def test_rent_maps_ranges():
    respx.get(RENT_URL).respond(200, text=fixture_text("redfin_rent.json"))  # rentals carry no prefix
    homes, capped = await search("rent")
    assert capped is False and len(homes) == 5
    one = homes[0]
    assert one.id == "redfin:108107755"
    assert (one.lat, one.lon) == (32.790296, -79.942333)
    assert one.url == "https://www.redfin.com/SC/Charleston/Radcliffe-Manor/apartment/108107755"
    assert (one.price, one.pricePeriod, one.currency) == (1350, "month", "USD")
    assert one.units.model_dump() == {"minPrice": 1350, "maxPrice": 1350, "minBeds": 2, "maxBeds": 2}
    assert (one.beds, one.baths, one.type, one.address) == (2, 1, "flat", "200 Coming St")
    assert one.sqft is None  # a 0-0 range means unknown
    assert one.photo is None
    assert one.extra["name"] == "Radcliffe Manor"
    building = homes[1]
    assert building.price == 2235
    assert building.units.model_dump() == {"minPrice": 2235, "maxPrice": 10465, "minBeds": 0, "maxBeds": 2}
    assert building.beds is None and building.baths is None and building.sqft is None
    unpriced = homes[2]
    assert unpriced.price is None and unpriced.pricePeriod is None
    assert unpriced.units.model_dump() == {"minBeds": 2, "maxBeds": 2}
    assert homes[3].type == "house" and homes[3].sqft == 1450


@respx.mock
async def test_html_body_is_blocked():
    respx.get(SALE_URL).respond(200, text=fixture_text("redfin_challenge.html"), headers={"content-type": "text/html"})
    with pytest.raises(Blocked):
        await search()


@respx.mock
@pytest.mark.parametrize("status", [403, 429])
async def test_429_is_blocked(status):
    respx.get(SALE_URL).respond(status, text="{}")
    respx.get(RENT_URL).respond(status, text="{}")
    with pytest.raises(Blocked):
        await search()
    with pytest.raises(Blocked):
        await search("rent")


@respx.mock
async def test_other_failures_are_source_errors():
    respx.get(SALE_URL).respond(200, text='{}&&{"resultCode":1,"errorMessage":"nope"}')
    with pytest.raises(SourceError):
        await search()
    respx.get(SALE_URL).respond(502, text="bad gateway")
    with pytest.raises(SourceError):
        await search()
    respx.get(SALE_URL).mock(side_effect=httpx.ConnectTimeout("slow"))
    with pytest.raises(SourceError):
        await search()
    respx.get(SALE_URL).respond(200, text="{}&&[1,2]")
    with pytest.raises(SourceError):
        await search()
    respx.get(SALE_URL).respond(200, text='{}&&{"resultCode":0,"payload":{}}')
    with pytest.raises(SourceError):
        await search()


@respx.mock
async def test_cap_reported():
    payload = fixture_json("redfin_sale.json")
    base = payload["payload"]["homes"][0]
    homes = []
    for i in range(350):
        h = copy.deepcopy(base)
        h["propertyId"] = 1000 + i
        homes.append(h)
    payload["payload"]["homes"] = homes
    respx.get(SALE_URL).respond(200, text=sale_body(payload))
    listings, capped = await search()
    assert capped is True and len(listings) == 350


@respx.mock
async def test_homes_without_a_position_or_link_are_skipped():
    payload = fixture_json("redfin_sale.json")
    homes = payload["payload"]["homes"]
    del homes[0]["latLong"]["value"]
    del homes[1]["url"]
    del homes[2]["propertyId"]
    homes[3]["price"] = {"level": 1}
    respx.get(SALE_URL).respond(200, text=sale_body(payload))
    listings, _ = await search()
    assert [h.id for h in listings] == ["redfin:68962156", "redfin:68558326"]
    assert listings[0].price is None


@respx.mock
async def test_request_shape():
    route = respx.get(SALE_URL).respond(200, text=sale_body())
    await search()
    request = route.calls.last.request
    query = request.url.query.decode()
    assert "market=south-carolina" in query
    assert f"&poly={ENCODED_RING}" in query
    assert f"&user_poly={ENCODED_RING}" in query
    for fixed in ("al=1", "include_nearby_homes=true", "mpt=99", "num_homes=350", "ord=redfin-recommended-asc",
                  "page_number=1", "sf=1,2,3,5,6,7", "start=0", "status=9", "uipt=1,2,3,4,5,6,7,8"):
        assert fixed in query.split("&")
    assert "price" not in query and "beds" not in query
    assert request.headers["user-agent"].startswith("Mozilla/5.0") and "Chrome/" in request.headers["user-agent"]
    assert request.headers["referer"] == "https://www.redfin.com/"
    assert request.headers["accept"] == "application/json"


@respx.mock
async def test_rent_request_shape_and_filters():
    route = respx.get(RENT_URL).respond(200, text=fixture_text("redfin_rent.json"))
    await search("rent", Filters(minPrice=1500, maxPrice=2500.0, minBeds=2, maxBeds=3))
    query = route.calls.last.request.url.query.decode()
    for part in ("al=1", "market=south-carolina", "num_homes=350", "uipt=1,2,3,4", "v=8", f"poly={ENCODED_RING}",
                 "min_price=1500", "max_price=2500", "num_beds=2", "max_num_beds=3"):
        assert part in query.split("&")
    assert "user_poly" not in query


@respx.mock
async def test_sale_filters_use_the_confirmed_names():
    route = respx.get(SALE_URL).respond(200, text=sale_body())
    await search("buy", Filters(minPrice=600000, maxPrice=1500000, minBeds=3, maxBeds=4, type="houses"))
    parts = route.calls.last.request.url.query.decode().split("&")
    for part in ("min_price=600000", "max_price=1500000", "num_beds=3", "max_num_beds=4"):
        assert part in parts
    assert "uipt=1,2,3,4,5,6,7,8" in parts  # type is filtered in the service, not upstream


async def test_region_without_a_market_is_an_error():
    from dataclasses import replace

    async with httpx.AsyncClient() as client:
        with pytest.raises(SourceError):
            await RedfinAdapter(client, S).search("buy", RING, BBOX, Filters(), replace(SC, redfin_market=None))


async def test_create_and_attribution():
    async with httpx.AsyncClient() as client:
        adapter = create(client, S)
        assert adapter.name == "redfin"
        assert adapter.attribution == {"text": "Listings via Redfin", "url": "https://www.redfin.com"}


@respx.mock
async def test_each_region_sends_its_own_market():
    """North Carolina's searches name Redfin's north-carolina market (without `market` the polygon is ignored)."""
    nc = REGIONS["us-nc"]
    sale = respx.get(SALE_URL).respond(200, text=sale_body())
    rent = respx.get(RENT_URL).respond(200, text=fixture_text("redfin_rent.json"))
    async with httpx.AsyncClient() as client:
        adapter = RedfinAdapter(client, S)
        await adapter.search("buy", RING, BBOX, Filters(), nc)
        await adapter.search("rent", RING, BBOX, Filters(), nc)
    for route in (sale, rent):
        parts = route.calls.last.request.url.query.decode().split("&")
        assert "market=north-carolina" in parts and "market=south-carolina" not in parts


@respx.mock
async def test_ontario_is_asked_of_redfin_ca_and_its_homes_link_there():
    """A Canadian province: the same search on redfin.ca, its `ontario` market, links to redfin.ca."""
    on = REGIONS["ca-on"]
    assert (on.redfin_origin, on.redfin_market, on.currency, on.adapters) == ("https://www.redfin.ca", "ontario", "CAD", ["redfin"])
    sale = respx.get(SALE_URL.replace("redfin.com", "redfin.ca")).respond(200, text=sale_body())
    async with httpx.AsyncClient() as client:
        homes, _ = await RedfinAdapter(client, S).search("buy", RING, BBOX, Filters(), on)
    assert sale.called and "market=ontario" in sale.calls.last.request.url.query.decode().split("&")
    assert all(h.url.startswith("https://www.redfin.ca/") and h.currency == "CAD" for h in homes if h.price is not None)
    assert REGIONS["us-sc"].redfin_origin == "https://www.redfin.com"


def test_canada_is_one_redfin_ca_region_whatever_the_province():
    """Redfin.ca searches by the drawn shape, not the market: the whole country has one."""
    ca = REGIONS["ca"]
    assert (ca.redfin_origin, ca.currency, ca.adapters, ca.channels) == ("https://www.redfin.ca", "CAD", ["redfin"], {})
    w, s, e, n = ca.bbox
    assert w < -140 and e > -53 and s < 42 and n > 83  # Yukon to Newfoundland, Point Pelee to Ellesmere


@respx.mock
async def test_rent_tags_from_the_record():
    respx.get(RENT_URL).respond(200, json=fixture_json("redfin_rent.json"))
    homes, _ = await search("rent")
    radcliffe = next(h for h in homes if h.extra and h.extra.get("name") == "Radcliffe Manor")
    assert {"incomeRestricted", "apartment"} <= set(radcliffe.tags)
    assert "student" not in radcliffe.tags


def _rental(kind=6, street="1133 Denfield St", url="/TX/Austin/1133-Denfield-St/home/1", **ext):
    return {"homeData": {"propertyId": 1, "url": url, "propertyType": kind,
                         "addressInfo": {"formattedStreetLine": street, "centroid": {"centroid": {"latitude": 32.77, "longitude": -79.93}}}},
            "rentalExtension": {"rentPriceRange": {"min": 1400, "max": 1400}, **ext},
            "keyFacts": [{"description": "Pets welcome"}]}


@respx.mock
async def test_whole_house_and_room_share():
    homes = [_rental(), _rental(street="5501 Rose Hill Cir Apt C"), _rental(kind=5, url="/TX/Austin/x/apartment/2"),
             _rental(description="Private rooms available in a 4 bed house", isStudent=True, dateAvailable="2026-12-20T00:00:00Z"),
             _rental(street="463 Navasota St", description="Looking for a one bedroom? This apartment puts you in the Plaza Saltillo area"),
             _rental(street="301 W 29th St Unit D-203")]
    respx.get(RENT_URL).respond(200, json={"homes": homes})
    got, _ = await search("rent")
    # "Apt C" alone doesn't make a flat (a back house has one); the listing's words and a building's unit number do
    assert ["wholeHouse" in (h.tags or []) for h in got] == [True, True, False, True, False, False]
    assert {"roomShare", "student", "dogs", "cats"} <= set(got[3].tags)
    assert got[3].availableFrom == "2026-12-20"


@respx.mock
async def test_sale_fields_and_tags():
    payload = fixture_json("redfin_sale.json")
    payload["payload"]["homes"][4].update(skGarageSpaces=2, skParkingSpaces=3, isNewConstruction=True, hoa={"value": 120, "level": 1})
    respx.get(SALE_URL).respond(200, text=sale_body(payload))
    homes, _ = await search()
    h = homes[4]
    assert (h.garage, h.parking, h.hoa) == (2, 3, 120)
    assert {"house", "garage", "newHome"} <= set(h.tags)
    assert "condo" in homes[1].tags


@respx.mock
async def test_more_filters_go_upstream():
    route = respx.get(RENT_URL).respond(200, json={"homes": []})
    await search("rent", Filters(more={"types": "house,townhouse", "dogs": True, "student": "hide", "moveIn": "2026-12-18"}))
    q = str(route.calls[0].request.url)
    assert "uipt=1,3&" in q and "uipt=1,2,3,4" not in q
    assert "dogs_allowed=true" in q and "move_in_date=12%2F18%2F2026" in q
    assert "is_student" not in q
