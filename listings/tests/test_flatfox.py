"""Flatfox: the recorded pins and details, the two requests, batches, kinds, refusals and the region.

The fixtures are Flatfox's answers of 2026-12-09 for central Zürich: rentals in Kreis 4 and 5
(8.51 to 8.535, 47.37 to 47.385), the 20 newest, and the 12 newest homes for sale in a wider box
(8.46 to 8.60, 47.33 to 47.42), their details cut to the fields read here with the cover photo
only (no descriptions, agencies, references or links to them).
"""

import json
from urllib.parse import parse_qs, urlsplit

import httpx
import pytest

from conftest import fixture_json
from fakes import FakeClock, box, make_deps
from hah_listings.adapters.base import Blocked, SourceError
from hah_listings.adapters.flatfox import DETAILS, PINS, FlatfoxAdapter, address, details, kind, pin_price, pins, to_listing
from hah_listings.catalogue import CATALOGUE
from hah_listings.config import REGIONS, Settings
from hah_listings.geo import cell_bbox, cell_ring
from hah_listings.models import Filters, SearchRequest
from hah_listings.service import lookup

S = Settings()
CH = REGIONS["ch"]
NOW = 1_796_817_600.0  # 2026-12-09, noon UTC
ZURICH = [(8.50, 47.36), (8.54, 47.36), (8.54, 47.39), (8.50, 47.39), (8.50, 47.36)]
ZBOX = (8.50, 47.36, 8.54, 47.39)


class Answers:
    def __init__(self, *answers):
        self.answers = list(answers)
        self.asked: list[str] = []

    async def __call__(self, url, body, headers):
        assert body is None  # GETs only
        self.asked.append(url)
        return self.answers.pop(0)


def adapter(fetch, s=S, slept=None) -> FlatfoxAdapter:
    async def sleep(seconds):
        (slept if slept is not None else []).append(seconds)

    return FlatfoxAdapter(httpx.AsyncClient(), s, fetch=fetch, clock=lambda: NOW, sleep=sleep, rng=lambda a, b: 0.0)


def pin(pk, lon=8.52, lat=47.375, price=2000, unit="monthly"):
    return {"pk": pk, "latitude": lat, "longitude": lon, "price_display": price, "price_display_type": "TOTAL", "price_unit": unit,
            "selling_price": price if unit == "sell" else None}


def ad(pk, **kw):
    return {"pk": pk, "url": f"/en/flat/backerstr-62-8004-zurich/{pk}/", "status": "act", "offer_type": "RENT",
            "object_category": "APARTMENT", "object_type": "APARTMENT", "price_display": 3050, "price_unit": "monthly",
            "rent_net": 2800, "rent_charges": 250, "rent_gross": 3050, "number_of_rooms": "3.5", "livingspace": 61,
            "latitude": 47.3759, "longitude": 8.5277, "public_address": "Bäckerstr. 62, 8004 Zürich",
            "published": "2026-12-01T10:00:00+01:00", "moving_date_type": "dat", "moving_date": "2027-01-01", "attributes": [], **kw}


def query(url):
    return parse_qs(urlsplit(url).query)


def test_recorded_answers_parse():
    for k in ("rent", "sale"):
        found = pins(fixture_json(f"flatfox_pins_{k}_zurich.json"))
        points = {p["pk"]: (p["longitude"], p["latitude"]) for p in found}
        ads = details(fixture_json(f"flatfox_details_{k}_zurich.json"))
        homes = [h for a in ads if (h := to_listing(a, points.get(a["pk"]), CH, NOW)) is not None]
        assert len(found) == len(ads) and homes
        assert all(h.url.startswith("https://flatfox.ch/en/") and h.currency in (None, "CHF") for h in homes)
        assert all(h.photo is None or h.photo.startswith("https://flatfox.ch/thumb/") for h in homes)
        if k == "rent":
            assert len(homes) == 20 and all(h.pricePeriod == "month" for h in homes if h.price)
            rooms = [h for h in homes if h.tags and "roomShare" in h.tags]
            assert len(rooms) == 6 and all(r.beds is None and r.type is None for r in rooms)
        else:
            # parking and commercial space are left out; homes for sale have no rent period
            assert len(homes) == 10 and all(h.pricePeriod is None and h.type in ("flat", "house") for h in homes)
            assert {h.price for h in homes if h.price} >= {2490000.0, 3215000.0}


def test_one_home():
    h = to_listing(ad(1, attributes=[{"name": "garage"}, {"name": "petsallowed"}], floor=4, year_built=1931,
                      cover_image={"pk": 9, "url_thumb_m": "/thumb/ff/2026/12/abc.jpg?alias=thumb_m&signature=x-Y_z"}),
                   (8.53, 47.376), CH, NOW)
    assert (h.lon, h.lat) == (8.53, 47.376)  # the pin's point
    assert (h.price, h.currency, h.pricePeriod, h.beds, h.m2, h.yearBuilt, h.availableFrom) == (3050, "CHF", "month", 2, 61, 1931, "2027-01-01")
    assert h.daysOnMarket == 8 and h.address == "Bäckerstr. 62, 8004 Zürich" and h.type == "flat"
    assert h.tags == ["apartment", "parking"] and h.photo == "https://flatfox.ch/thumb/ff/2026/12/abc.jpg?alias=thumb_m&signature=x-Y_z"
    assert h.extra == {"rooms": 3.5, "rentNet": 2800, "charges": 250, "floor": 4, "pets": True}
    assert to_listing(ad(1, moving_date_type="imm"), None, CH, NOW).availableFrom == "2026-12-09"
    assert to_listing(ad(1, status="dea"), None, CH, NOW) is None
    assert to_listing(ad(1, reserved=True), None, CH, NOW) is None
    assert to_listing(ad(1, url="https://evil.example/"), None, CH, NOW) is None
    assert to_listing(ad(1, object_category="PARK"), None, CH, NOW) is None
    assert to_listing(ad(1, cover_image={"url_thumb_m": "https://evil.example/x.jpg"}), None, CH, NOW).photo is None
    assert (to_listing(ad(1), None, CH, NOW).lat, to_listing(ad(1, latitude=None), None, CH, NOW)) == (47.3759, None)
    sale = to_listing(ad(2, offer_type="SALE", object_category="HOUSE", object_type="ROW_HOUSE", price_display=1250000, price_unit="sell",
                         rent_gross=None), None, CH, NOW)
    assert (sale.price, sale.pricePeriod, sale.type, sale.availableFrom, sale.tags) == (1250000, None, "townhouse", None, ["house"])


def test_kinds_prices_and_addresses():
    assert kind({"object_category": "SHARED"}) == (None, None)
    assert kind({"object_category": "HOUSE", "object_type": "SINGLE_HOUSE"}) == ("house", "house")
    assert kind({"object_category": "APARTMENT", "object_type": "ATTIC_FLAT"}) == ("flat", "apartment")
    assert pin_price(pin(1)) == 2000 and pin_price(pin(1, price=900000, unit="sell")) == 900000
    assert pin_price({"price_display": 300, "price_display_type": "M2", "price_unit": "yearlym2"}) is None
    assert address({"street": "Via Nassa 5", "zipcode": 6900, "city": "Lugano"}) == "Via Nassa 5, 6900 Lugano"
    assert address({"zipcode": 8004, "city": "Zürich"}) == "8004 Zürich" and address({}) is None


def test_the_pins_ask_for_homes_in_the_box():
    a = adapter(Answers())
    q = query(a.pins_url("rent", ZURICH, Filters()))
    assert (q["west"], q["south"], q["east"], q["north"]) == (["8.5"], ["47.36"], ["8.54"], ["47.39"])
    assert q["offer_type"] == ["RENT"] and q["object_category"] == ["APARTMENT", "HOUSE", "SHARED"] and q["max_count"] == ["400"]
    assert query(a.pins_url("buy", ZURICH, Filters()))["object_category"] == ["APARTMENT", "HOUSE"]
    assert query(a.pins_url("buy", ZURICH, Filters(type="houses")))["offer_type"] == ["SALE"]
    assert query(a.pins_url("rent", ZURICH, Filters(type="flats")))["object_category"] == ["APARTMENT"]
    d = query(a.details_url([3, 2]))
    assert d == {"expand": ["cover_image"], "limit": ["0"], "pk": ["3", "2"]}


async def test_the_pins_then_the_details_of_the_homes_inside_paced():
    answers = Answers((200, json.dumps([pin(5), pin(7), pin(9, lat=47.5), pin(11, price=4000)])), (200, json.dumps([ad(7), ad(5)])))
    slept: list[float] = []
    homes, capped = await adapter(answers, slept=slept).search("rent", ZURICH, ZBOX, Filters(maxPrice=3500), CH)
    assert answers.asked[0].startswith(PINS) and answers.asked[1].startswith(DETAILS)
    assert query(answers.asked[1])["pk"] == ["7", "5"]  # newest first; 9 is outside, 11 over the price
    assert slept == [S.pace_flatfox_s] and sorted(h.id for h in homes) == ["flatfox:5", "flatfox:7"] and not capped


async def test_batches_are_capped_and_a_busier_cell_is_truncated():
    from dataclasses import replace

    s = replace(S, flatfox_batch=2, flatfox_max_batches=2)
    answers = Answers((200, json.dumps([pin(i) for i in range(1, 7)])), (200, json.dumps([ad(6), ad(5)])), (200, json.dumps({"results": [ad(4), ad(3)]})))
    homes, capped = await adapter(answers, s).search("rent", ZURICH, ZBOX, Filters(), CH)
    assert [query(u)["pk"] for u in answers.asked[1:]] == [["6", "5"], ["4", "3"]] and len(homes) == 4 and capped
    # as many pins as were asked for: there may be more
    full = Answers((200, json.dumps([pin(i) for i in range(1, 3)])), (200, json.dumps([ad(2), ad(1)])))
    _, capped = await adapter(full, replace(S, flatfox_max_pins=2)).search("rent", ZURICH, ZBOX, Filters(), CH)
    assert capped


async def test_an_empty_box_asks_no_details():
    answers = Answers((200, "[]"))
    assert await adapter(answers).search("buy", ZURICH, ZBOX, Filters(), CH) == ([], False) and len(answers.asked) == 1


@pytest.mark.parametrize(
    "replies, error",
    [([(403, "<html>Just a moment</html>")], Blocked), ([(200, "<!DOCTYPE html>")], Blocked), ([(500, "")], SourceError),
     ([(200, "{}")], SourceError), ([(200, json.dumps([pin(1)])), (429, "")], Blocked), ([(200, json.dumps([pin(1)])), (200, "{}")], SourceError)],
)
async def test_refusals_and_failures(replies, error):
    with pytest.raises(error):
        await adapter(Answers(*replies)).search("rent", ZURICH, ZBOX, Filters(), CH)


def test_settings_region_and_catalogue():
    assert (S.budget("flatfox"), S.pace("flatfox"), S.flatfox_batch, S.flatfox_max_batches, S.flatfox_max_pins) == ((150, "day"), 4.0, 50, 2, 400)
    assert S.transports_flatfox == ("direct", "proxyempire")
    assert CH.adapters == ["flatfox"] and CH.currency == "CHF" and CH.adapters_for("buy") == ["flatfox"]
    for f in ("objectType", "minM2", "maxM2", "roomShare", "maxDays"):
        assert "flatfox" in CATALOGUE[f].sources


async def test_a_rent_lookup_in_zurich():
    clock = FakeClock(NOW)
    cell = (170, 947)  # 8.50 to 8.55, 47.35 to 47.40
    w, s_, e, n = bbox = cell_bbox(cell, S)
    assert cell_ring(cell, S)[0] == (w, s_)
    answers = Answers((200, json.dumps([pin(5, lon=(w + e) / 2, lat=(s_ + n) / 2)])), (200, json.dumps([ad(5)])))
    ff = FlatfoxAdapter(httpx.AsyncClient(), S, fetch=answers, clock=clock, sleep=clock.sleep, rng=lambda a, b: 0.0)
    deps = make_deps([ff], clock=clock)
    res = await lookup(SearchRequest(region="ch", channel="rent", polygon=box(*bbox)), "s", "1.1.1.1", deps)
    assert res.source == "flatfox" and len(res.listings) == 1 and res.attribution.text == "Listings via Flatfox"
    assert res.listings[0].price == 3050 and res.listings[0].currency == "CHF"
