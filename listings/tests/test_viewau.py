"""view.com.au: the recorded pages, the box as it takes it, filters, refusals, and the region.

The fixtures are the site's pages of 2026-12-08 for one cell of Sydney's inner west (151.15 to
151.20, -33.90 to -33.85), cut to the `__NEXT_DATA__` fields read here, with the agency's name
kept and every agent, phone number and email removed.
"""

import json
from urllib.parse import parse_qsl, urlsplit

import httpx
import pytest
import respx

from conftest import fixture_text
from fakes import FakeClock, make_deps
from hah_listings import cli
from hah_listings.adapters import viewau
from hah_listings.adapters.base import Blocked, SourceError
from hah_listings.adapters.viewau import ViewAuAdapter, address, price, results, to_listing
from hah_listings.app import build_adapters
from hah_listings.catalogue import CATALOGUE, base_ids, check, upstream
from hah_listings.config import REGIONS, Settings
from hah_listings.geo import cell_bbox, cell_ring
from hah_listings.models import Filters, SearchRequest
from hah_listings.service import lookup

S = Settings()
AU = REGIONS["au"]
CELL = (3023, -678)  # 151.15, -33.90 to 151.20, -33.85: Glebe, Newtown, Leichhardt, Balmain
RING, BBOX = cell_ring(CELL, S), cell_bbox(CELL, S)
RENT, SALE = "https://view.com.au/for-rent/", "https://view.com.au/for-sale/"
INNER_WEST = {"type": "Polygon", "coordinates": [[[151.151, -33.899], [151.199, -33.899], [151.199, -33.851], [151.151, -33.851], [151.151, -33.899]]]}
T_NOW = 1_796_720_400.0  # 2026-12-08 09:00 UTC


def adapter(client, s=S) -> ViewAuAdapter:
    return ViewAuAdapter(client, s, clock=lambda: T_NOW)


def pin(n: int, method: str = "Lease", **kw) -> dict:
    return {
        "id": 1000 + n, "entityType": "listing", "saleMethod": method, "status": "On Market", "location": {"lat": -33.88 + n * 1e-5, "lon": 151.17},
        "streetNumber": str(n), "streetName": "Test Street", "suburbName": "GLEBE", "state": "NSW", "postcode": "2037",
        "priceText": f"${500 + n} per week", "bedrooms": 2, "bathrooms": 1, "carparks": 1, "primaryPropertyType": "Apartment & Unit",
        "listingDetailLink": f"/property/nsw/glebe-2037/{n}-test-street-{1000 + n}/",
        **kw,
    }


def page(pins, total=None, listings=None) -> str:
    data = {"listings": pins[:25] if listings is None else listings, "pins": pins, "filterTotal": len(pins) if total is None else total}
    return '<html><body><script id="__NEXT_DATA__" type="application/json">' + json.dumps({"props": {"pageProps": {"data": data}}}) + "</script></body></html>"


def query(url) -> dict:
    return dict(parse_qsl(urlsplit(str(url)).query))


# The recorded pages


def test_recorded_pages_parse():
    found, total = results(fixture_text("viewau_rent.html"))
    assert len(found) == 200 and total == 515 and {p["saleMethod"] for p in found} == {"Lease"}
    found, total = results(fixture_text("viewau_sale.html"))
    assert len(found) == 200 and total == 358 and {p["saleMethod"] for p in found} == {"Sale", "Auction"}
    assert results(page([])) == ([], 0)


def test_recorded_rentals_map_to_homes_priced_by_the_week():
    homes, capped = adapter(httpx.AsyncClient()).parse("rent", fixture_text("viewau_rent.html"), AU)
    assert len(homes) == 200 and capped is True  # 515 found: the page holds the first 200
    home = next(h for h in homes if h.id == "viewau:18293952")
    assert home.url == "https://view.com.au/property/nsw/camperdown-2050/204d-30-barr-street-18293952/" and home.source == "viewau"
    assert (home.price, home.currency, home.pricePeriod) == (800, "AUD", "week")
    assert (home.beds, home.baths, home.type, home.tags) == (1, 1, "flat", ["apartment"])
    assert home.address == "204D/30 Barr Street, Camperdown NSW 2050"
    assert (round(home.lon, 4), round(home.lat, 4)) == (151.1796, -33.8853)
    assert home.photo == "https://view.com.au/viewstatic/images/listing/1-bedroom-apartment-in-camperdown-nsw-2050/500-w/18293952-1-54794C4.jpg"
    assert home.daysOnMarket == 20 and home.status is None and home.parking is None
    assert home.extra == {
        "suburb": "CAMPERDOWN", "state": "NSW", "postcode": "2050", "propertyType": "Apartment & Unit", "office": "Raine And Horne Rhodes",
        "listedOn": "2026-11-18", "gnafId": "GANSW719350916",
    }
    priced = [h for h in homes if h.price is not None]
    assert len(priced) == 192 and all(h.pricePeriod == "week" and h.currency == "AUD" and 280 <= h.price <= 3500 for h in priced)
    assert all(h.photo and h.photo.startswith(viewau.PHOTOS) for h in homes)
    assert all(BBOX[0] <= h.lon <= BBOX[2] and BBOX[1] <= h.lat <= BBOX[3] for h in homes)  # the box asked for
    assert sum(1 for h in homes if h.beds == 0) == 10  # studios
    assert sum(1 for h in homes if h.status == "Deposit taken") == 17
    # a listing that hides its street is placed by its suburb alone
    assert sum(1 for h in homes if h.address == "Balmain NSW 2041") == 3


def test_recorded_sales_say_how_they_are_sold():
    homes, capped = adapter(httpx.AsyncClient()).parse("buy", fixture_text("viewau_sale.html"), AU)
    assert len(homes) == 200 and capped is True and all(h.pricePeriod is None for h in homes)
    assert sum(1 for h in homes if h.price is not None) == 176
    house = next(h for h in homes if h.id == "viewau:18312500")
    assert (house.price, house.currency, house.type, house.tags, house.beds) == (1300000, "AUD", "house", ["house"], 2)
    assert house.lotSqft == 1939 and house.extra["landM2"] == 180.1 and house.address == "128 Moore Street, Leichhardt NSW 2040"
    statuses = {h.status for h in homes}
    assert {"Auction", "Auction on 12 Dec", "Under contract", None} <= statuses
    assert sum(1 for h in homes if h.status == "Under contract") == 6
    assert {h.type for h in homes} == {"flat", "house", "townhouse"}


def test_a_rentals_free_date_comes_with_the_pages_own_25():
    homes, capped = adapter(httpx.AsyncClient()).parse("rent", fixture_text("viewau_rent_filtered.html"), AU)
    assert len(homes) == 14 and capped is False and all(h.availableFrom for h in homes)
    assert next(h for h in homes if h.id == "viewau:18220790").availableFrom == "2026-10-26"


@pytest.mark.parametrize(
    ("words", "channel", "want"),
    [
        ("$700 per week", "rent", 700),
        ("$1,485 pw", "rent", 1485),
        ("$695.00 Per Week", "rent", 695),
        ("$690", "rent", 690),  # no period said: by the week, as every Australian rent is
        ("Deposit Taken $450 per week", "rent", 450),
        ("$480 + 1-week free rent", "rent", 480),
        ("$3,200 per month", "rent", None),  # not on the weekly scale: no price rather than a wrong one
        ("$2,600 pcm", "rent", None),
        ("Deposit Taken", "rent", None),
        ("995 furnished pw", "rent", None),
        ("For Sale | $1,450,000", "buy", 1450000),
        ("Price guide $760,000 - $790,000", "buy", 760000),
        ("FOR SALE- $2.9 million-$3.19 million", "buy", 2900000),
        ("Offers over $895k", "buy", 895000),
        ("Guide $1.25M", "buy", 1250000),
        ("Auction | Saturday 12 December at 1:30pm", "buy", None),
        ("Contact Agent", "buy", None),
        ("$1 reserve", "buy", None),
        ("", "buy", None),
        (None, "rent", None),
    ],
)
def test_prices_are_read_from_words(words, channel, want):
    assert price(words, channel) == want


def test_mapping_details():
    assert to_listing(pin(1), "rent", AU, T_NOW).id == "viewau:1001"
    # the other channel's home, a sold one, or a project isn't a home here
    assert to_listing(pin(1), "buy", AU, T_NOW) is None and to_listing(pin(1, "Sold"), "buy", AU, T_NOW) is None
    assert to_listing(pin(1, entityType="project"), "rent", AU, T_NOW) is None
    for bad in ({"location": None}, {"location": {"lat": "x", "lon": 151.1}}, {"location": {"lat": float("nan"), "lon": 151.1}},
                {"listingDetailLink": "https://evil.example/x"}, {"listingDetailLink": None}, {"id": None}, {"id": ""}):
        assert to_listing(pin(1, **bad), "rent", AU, T_NOW) is None
    # the figure the site searches by stands in when the words have no amount, unless the listing hides its price
    assert to_listing(pin(1, priceText="Available now", priceFrom=640), "rent", AU, T_NOW).price == 640
    hidden = to_listing(pin(1, priceText="Contact Agent", priceFrom=640, isPriceHidden=True), "rent", AU, T_NOW)
    assert hidden.price is None and hidden.currency is None and hidden.pricePeriod is None
    # a photo only from the site's own listing images
    assert to_listing(pin(1, heroImageUrl="pics/952/1-1-ABC.jpg", imageUrlSlug="2-bedroom-apartment-in-glebe-nsw-2037"), "rent", AU, T_NOW).photo == (
        viewau.PHOTOS + "2-bedroom-apartment-in-glebe-nsw-2037/500-w/1-1-ABC.jpg"
    )
    for hero, slug in (("https://images.example/1.jpg", "a-b"), ("pics/952/1.jpg", "../x"), ("pics/952/a b.jpg", "a-b"), ("pics/952/1.jpg", None)):
        assert to_listing(pin(1, heroImageUrl=hero, imageUrlSlug=slug), "rent", AU, T_NOW).photo is None
    land = to_listing(pin(1, "Sale", primaryPropertyType="Land", bedrooms=0, bathrooms=0, landSizeInSqm=500, priceText="$900,000"), "buy", AU, T_NOW)
    assert (land.type, land.tags, land.beds, land.baths, land.lotSqft, land.price) == ("land", ["otherType"], None, None, 5382, 900000)
    assert to_listing(pin(1, primaryPropertyType="Retirement Living"), "rent", AU, T_NOW).type == "other"
    bare = to_listing({"id": 7, "saleMethod": "Sale", "location": {"lat": -33.88, "lon": 151.17}, "listingDetailLink": "/property/nsw/glebe-2037/7/"}, "buy", AU, T_NOW)
    assert bare.model_dump() == {"id": "viewau:7", "lat": -33.88, "lon": 151.17, "url": "https://view.com.au/property/nsw/glebe-2037/7/", "source": "viewau"}
    old = to_listing(pin(1, createdAt="2026-11-08 10:00:00"), "rent", AU, T_NOW)
    assert old.daysOnMarket == 29 and old.extra["listedOn"] == "2026-11-08"
    assert to_listing(pin(1, createdAt="soon"), "rent", AU, T_NOW).daysOnMarket is None
    auction = to_listing(pin(1, "Auction", auctionAt="2026-12-19 09:00:00", priceText="Auction"), "buy", AU, T_NOW)
    assert auction.status == "Auction on 19 Dec" and auction.price is None
    assert to_listing(pin(1, "Auction", priceText="Auction Guide $2,200,000"), "buy", AU, T_NOW).status == "Auction"


def test_addresses():
    assert address({"unitNumber": "8", "streetNumber": "315", "streetName": "Glebe Point Road", "suburbName": "GLEBE", "state": "NSW", "postcode": "2037"}) == "8/315 Glebe Point Road, Glebe NSW 2037"
    assert address({"streetNumber": "128", "streetName": "Moore Street", "suburbName": "LEICHHARDT", "state": "NSW", "postcode": "2040"}) == "128 Moore Street, Leichhardt NSW 2040"
    assert address({"streetNumber": "22", "streetName": "Colgate Avenue", "isStreetHidden": True, "suburbName": "BALMAIN", "state": "NSW", "postcode": "2041"}) == "Balmain NSW 2041"
    assert address({"streetName": "Smith Lane"}) == "Smith Lane" and address({}) is None


# Pages we cannot read


def test_pages_we_cannot_read():
    with pytest.raises(Blocked):
        results("<html><title>Just a moment...</title></html>")
    for body in ('<script id="__NEXT_DATA__" type="application/json">{"props": {}}</script>', '<script id="__NEXT_DATA__">not json</script>', page([]).replace('"pins": []', '"pins": {"a": 1}')):
        with pytest.raises(SourceError):
            results(body)
    assert results(page([{"id": 1}, 7, {"name": "no id"}], total=-1)) == ([{"id": 1}], 1)  # no count: what came


@respx.mock
@pytest.mark.parametrize(("status", "error"), [(403, Blocked), (429, Blocked), (500, SourceError), (404, SourceError)])
async def test_refusals_and_failures(status, error):
    route = respx.get(RENT).respond(status, text="no")
    async with httpx.AsyncClient() as client:
        with pytest.raises(error):
            await adapter(client).search("rent", RING, BBOX, Filters(), AU)
    assert route.call_count == 1  # never asked again


@respx.mock
async def test_a_challenge_page_and_a_dead_connection():
    respx.get(SALE).respond(200, text="<html>Checking your browser</html>")
    async with httpx.AsyncClient() as client:
        with pytest.raises(Blocked):
            await adapter(client).search("buy", RING, BBOX, Filters(), AU)
        respx.get(SALE).mock(side_effect=httpx.ConnectTimeout("slow"))
        with pytest.raises(SourceError):
            await adapter(client).search("buy", RING, BBOX, Filters(), AU)


# What is asked


def test_url_carries_the_box_and_the_filters():
    a = ViewAuAdapter(httpx.AsyncClient(), S)
    # the north-west corner, then the south-east: the URL the rent fixture was recorded from
    assert a.build_url("rent", RING, Filters()) == "https://view.com.au/for-rent/?topLeft=-33.85,151.15&bottomRight=-33.9,151.2"
    assert a.build_url("buy", RING, Filters()) == "https://view.com.au/for-sale/?topLeft=-33.85,151.15&bottomRight=-33.9,151.2"
    # a ring that isn't a box is asked for by its box
    triangle = [(151.16, -33.89), (151.19, -33.89), (151.175, -33.86), (151.16, -33.89)]
    assert query(a.build_url("rent", triangle, Filters())) == {"topLeft": "-33.86,151.16", "bottomRight": "-33.89,151.19"}
    buy = a.build_url("buy", RING, Filters(minPrice=1000000, maxPrice=3000000.5, minBeds=3, maxBeds=5))
    assert buy.startswith("https://view.com.au/for-sale/3-bedrooms/?") and query(buy) == {
        "topLeft": "-33.85,151.15", "bottomRight": "-33.9,151.2", "priceFrom": "1000000", "priceTo": "3000000.5",
    }
    # the URL the filtered fixture was recorded from: two bedrooms exactly, up to $700 a week
    rent = a.build_url("rent", RING, Filters(maxPrice=700, minBeds=2, maxBeds=2, more={"minBaths": 2}))
    assert rent == "https://view.com.au/for-rent/2-bedrooms/?topLeft=-33.85,151.15&bottomRight=-33.9,151.2&priceTo=700&exactBeds=1"
    # studios and up is every home; a most without a fewest is ours to check
    assert a.build_url("rent", RING, Filters(minBeds=0, maxBeds=1)) == a.build_url("rent", RING, Filters())


@respx.mock
async def test_one_lookup_is_one_plain_request():
    route = respx.get(SALE).respond(200, text=fixture_text("viewau_sale.html"))
    async with httpx.AsyncClient() as client:
        homes, capped = await adapter(client).search("buy", RING, BBOX, Filters(), AU)
    request = route.calls.last.request
    assert route.call_count == 1 and "cookie" not in request.headers and query(request.url) == {"topLeft": "-33.85,151.15", "bottomRight": "-33.9,151.2"}
    assert len(homes) == 200 and capped is True  # 358 found: the page never holds more than its first 200


@respx.mock
async def test_only_homes_inside_the_ring_are_kept():
    outside = pin(2, location={"lat": -33.8, "lon": 151.17})  # north of the cell
    respx.get(RENT).respond(200, text=page([pin(1), outside, pin(3, "Sale")]))
    async with httpx.AsyncClient() as client:
        homes, capped = await adapter(client).search("rent", RING, BBOX, Filters(), AU)
        assert [h.id for h in homes] == ["viewau:1001"] and capped is False
        # a drawn shape inside its box: the corner home is in the box, not in the triangle
        triangle = [(151.16, -33.89), (151.19, -33.89), (151.175, -33.86), (151.16, -33.89)]
        corner = pin(4, location={"lat": -33.861, "lon": 151.161})
        respx.get(RENT).respond(200, text=page([pin(1, location={"lat": -33.885, "lon": 151.175}), corner]))
        homes, _ = await adapter(client).search("rent", triangle, BBOX, Filters(), AU)
    assert [h.id for h in homes] == ["viewau:1001"]


# The region, its settings and its filters


async def test_region_and_settings():
    assert AU.adapters == ["viewau"] and AU.currency == "AUD" and AU.bbox == (112.9, -43.8, 153.7, -9.1) and AU.redfin_market is None
    assert S.budget("viewau") == (300, "day")
    async with httpx.AsyncClient() as client:
        assert viewau.create(client, S).name == "viewau"
        built = build_adapters(client, S)
    assert built["viewau"].attribution == {"text": "Listings via view.com.au", "url": "https://view.com.au"}


def test_catalogue_offers_au_what_view_com_au_can_do():
    offered = {e.id for e in CATALOGUE.values() if "viewau" in e.sources}
    assert offered == {"objectType", "minBaths", "maxDays"}
    # none goes upstream, and each is ours to check on every home: a cached answer without them stands in
    more = {"objectType": "house", "minBaths": 2, "maxDays": 30}
    assert upstream("viewau", "buy", more) == ([], []) and base_ids("viewau", "buy", more) == []


def test_checks_on_view_com_au_homes():
    flat, house = to_listing(pin(1), "rent", AU, T_NOW), to_listing(pin(2, primaryPropertyType="Townhouse", bathrooms=2), "rent", AU, T_NOW)
    assert check("objectType", flat, "apartment") and not check("objectType", flat, "house")
    assert check("objectType", house, "house") and house.type == "townhouse"  # a townhouse is a house to the filter
    assert check("minBaths", house, 2) and not check("minBaths", flat, 2)
    assert not check("objectType", to_listing(pin(3, primaryPropertyType="Rural"), "rent", AU, T_NOW), "house")


@respx.mock
async def test_a_lookup_in_australia():
    route = respx.get(RENT).respond(200, text=fixture_text("viewau_rent.html"))
    clock = FakeClock(T_NOW)
    async with httpx.AsyncClient() as client:
        deps = make_deps([ViewAuAdapter(client, S, clock=clock)], clock=clock)
        r = await lookup(SearchRequest(region="au", channel="rent", polygon=INNER_WEST), "s1", "1.2.3.4", deps)
        assert r.source == "viewau" and r.attribution.text == "Listings via view.com.au" and r.attribution.url == "https://view.com.au"
        assert 150 < len(r.listings) <= 200 and r.cached is False and r.truncated is True and route.call_count == 1
        assert all(h.pricePeriod == "week" for h in r.listings if h.price is not None) and {"photo", "baths", "tags"} <= set(r.fields)
        # the type and bathrooms are ours to check: the fresh answer serves, no request
        filtered = SearchRequest(region="au", channel="rent", polygon=INNER_WEST, filters={"more": {"objectType": "house", "minBaths": 2}})
        r = await lookup(filtered, "s1", "1.2.3.4", deps)
        assert r.cached is True and route.call_count == 1 and r.listings
        assert all(h.type in ("house", "townhouse") and h.baths >= 2 for h in r.listings)
        # a price or bedroom filter is the site's to apply, and is checked on what it sends all the same
        respx.get("https://view.com.au/for-rent/2-bedrooms/").respond(200, text=fixture_text("viewau_rent_filtered.html"))
        priced = SearchRequest(region="au", channel="rent", polygon=INNER_WEST, filters={"maxPrice": 700, "minBeds": 2, "maxBeds": 2})
        r = await lookup(priced, "s1", "1.2.3.4", deps)
    assert r.truncated is False and 0 < len(r.listings) <= 14 and all(h.price <= 700 and h.beds == 2 for h in r.listings)


# The probe


async def no_sleep(seconds):
    no_sleep.calls.append(seconds)


@respx.mock
async def test_probe_viewau(tmp_path, capsys):
    no_sleep.calls = []
    sale = respx.get(SALE).respond(200, text=fixture_text("viewau_sale.html"))
    rent = respx.get(RENT).respond(200, text=fixture_text("viewau_rent.html"))
    code = await cli.probe(cli._parser().parse_args(["probe", "viewau", "--save", str(tmp_path), "--max-price", "900000"]), no_sleep)
    assert code == 0 and sale.call_count == 1 and rent.call_count == 1 and no_sleep.calls == [5.0]
    # the default cell: Sydney's inner west
    assert query(sale.calls.last.request.url) == {"topLeft": "-33.85,151.15", "bottomRight": "-33.9,151.2", "priceTo": "900000"}
    assert (tmp_path / "viewau_sale.raw").exists() and (tmp_path / "viewau_rent.raw").exists()
    out = capsys.readouterr().out
    assert "buy: 200 homes, 200 inside the box, capped=True" in out and "rent: 200 homes, 200 inside the box" in out


@respx.mock
async def test_probe_viewau_stops_at_a_block(capsys):
    no_sleep.calls = []
    route = respx.get(SALE).respond(403, text="no")
    assert await cli.probe(cli._parser().parse_args(["probe", "viewau"]), no_sleep) == 3
    assert route.call_count == 1 and "BLOCKED" in capsys.readouterr().out
