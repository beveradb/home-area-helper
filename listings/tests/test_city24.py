"""City24: the recorded answers, the one request, kinds, the ring, refusals and the region.

The fixtures are City24's search API's answers of 2026-12-09, fetched through Firecrawl: the 20
newest flats to rent in Tallinn's old town (24.73 to 24.76, 59.43 to 59.445), and the 20 newest
flats and houses for sale in central Tartu (26.65 to 26.80, 58.34 to 58.40), cut to the fields read
here (no brokers, offices, phone numbers or the photos beyond the main one).
"""

import json
from urllib.parse import parse_qs, urlsplit

import httpx
import pytest

from conftest import fixture_json
from fakes import FakeClock, box, make_deps
from hah_listings.adapters.base import Blocked, SourceError
from hah_listings.adapters.city24 import API, City24Adapter, address, homes, kind, to_listing
from hah_listings.catalogue import CATALOGUE
from hah_listings.config import REGIONS, Settings
from hah_listings.geo import cell_bbox
from hah_listings.models import Filters, SearchRequest
from hah_listings.service import lookup

S = Settings()
EE = REGIONS["ee"]
NOW = 1_796_817_600.0  # 2026-12-09, noon UTC
OLD_TOWN = [(24.73, 59.43), (24.76, 59.43), (24.76, 59.445), (24.73, 59.445), (24.73, 59.43)]
OBOX = (24.73, 59.43, 24.76, 59.445)


class Answers:
    def __init__(self, *answers):
        self.answers = list(answers)
        self.asked: list[str] = []

    async def __call__(self, url, body, headers):
        assert body is None  # GETs only
        self.asked.append(url)
        return self.answers.pop(0)


def adapter(fetch, s=S) -> City24Adapter:
    async def sleep(seconds):
        pass

    return City24Adapter(httpx.AsyncClient(), s, fetch=fetch, clock=lambda: NOW, sleep=sleep, rng=lambda a, b: 0.0)


def ad(fid, **kw):
    return {"id": str(fid + 1000), "friendly_id": str(fid), "unit_type": "Apartment", "transaction_type": "/transaction_types/2",
            "latitude": 59.4361, "longitude": 24.7497, "price": "900.00", "room_count": 3, "property_size": 64.5, "size_unit_id": 1,
            "year_built": 1935, "date_published": "2026-12-01T10:00:00+02:00",
            "address": {"street_name": "Valli tn", "house_number": "4", "export_house_number": True, "city_name": "Vanalinn",
                        "parish_name": "Tallinn"},
            "main_image": {"url": "https://static.img-city24.ee/object/{fmt:em}/1912/2v688731912.jpg"},
            "attributes": {"FLOOR": 4, "TOTAL_FLOORS": 6}, **kw}


def query(url):
    return parse_qs(urlsplit(url).query)


def test_recorded_answers_parse():
    rent = [h for a in homes(fixture_json("city24_rent_tallinn.json")) if (h := to_listing(a, EE, NOW))]
    assert len(rent) == 20 and all(h.pricePeriod == "month" and h.currency == "EUR" and h.type == "flat" for h in rent)
    assert all(h.url.startswith("https://www.city24.ee/real-estate/") for h in rent)
    assert all(h.photo is None or h.photo.startswith("https://static.img-city24.ee/object/13/") for h in rent)
    assert all(24.73 <= h.lon <= 24.76 and 59.43 <= h.lat <= 59.445 for h in rent)
    sale = [h for a in homes(fixture_json("city24_sale_tartu.json")) if (h := to_listing(a, EE, NOW))]
    assert len(sale) == 20 and all(h.pricePeriod is None and h.price for h in sale)
    assert {h.type for h in sale} == {"flat", "house"}


def test_one_home():
    h = to_listing(ad(9253619), EE, NOW)
    assert h.id == "city24:9253619" and h.url == "https://www.city24.ee/real-estate/9253619" and (h.lon, h.lat) == (24.7497, 59.4361)
    assert (h.price, h.currency, h.pricePeriod, h.beds, h.m2, h.yearBuilt, h.daysOnMarket) == (900, "EUR", "month", 2, 64.5, 1935, 8)
    assert h.address == "Valli tn 4, Vanalinn, Tallinn" and h.tags == ["apartment"]
    assert h.photo == "https://static.img-city24.ee/object/13/1912/2v688731912.jpg"
    assert h.extra == {"rooms": 3, "floor": 4, "floors": 6}
    # the advertiser's bedrooms when given; else Estonian rooms less the living room
    assert to_listing(ad(1, attributes={"NUMBER_OF_BEDROOMS": 1}), EE, NOW).beds == 1
    sale = to_listing(ad(2, unit_type="House", transaction_type="/transaction_types/1", price="249000.00", lot_size=1200), EE, NOW)
    assert (sale.price, sale.pricePeriod, sale.type, sale.tags, sale.lotSqft) == (249000, None, "house", ["house"], 12917)
    assert to_listing(ad(3, unit_type="Garage"), EE, NOW) is None
    assert to_listing(ad(4, latitude=None), EE, NOW) is None
    assert to_listing(ad(5, friendly_id="../x"), EE, NOW) is None
    assert to_listing(ad(6, main_image={"url": "https://evil.example/x.jpg"}), EE, NOW).photo is None


def test_kinds_and_addresses():
    assert kind({"unit_type": "Apartment"}) == ("flat", "apartment") and kind({"unit_type": "House"}) == ("house", "house")
    assert kind({"unit_type": "Commercial"}) == (None, None)
    assert address({"address": {"street_name": "Riia tn", "house_number": "5", "export_house_number": False, "city_name": "Tartu linn",
                                "parish_name": "Tartu linn"}}) == "Riia tn, Tartu linn"
    assert address({}) is None


def test_the_request_asks_for_homes_in_the_box_newest_first():
    a = adapter(Answers())
    q = query(a.url("rent", OLD_TOWN, Filters()))
    assert q["address[cc]"] == ["1"] and q["tsType"] == ["rent"] and q["unitType[]"] == ["Apartment", "House"]
    assert q["boundingBox[nw]"] == ["59.445000,24.730000"] and q["boundingBox[se]"] == ["59.430000,24.760000"]
    assert q["order[datePublished]"] == ["desc"] and q["itemsPerPage"] == ["100"] and q["page"] == ["1"]
    assert query(a.url("buy", OLD_TOWN, Filters(type="houses")))["unitType[]"] == ["House"]
    assert query(a.url("buy", OLD_TOWN, Filters(type="flats")))["tsType"] == ["sale"]


async def test_one_request_cut_to_the_ring():
    tri = [(24.73, 59.43), (24.76, 59.43), (24.73, 59.445), (24.73, 59.43)]
    answers = Answers((200, json.dumps([ad(1, latitude=59.432, longitude=24.735), ad(2, latitude=59.444, longitude=24.759),
                                        ad(3, transaction_type="/transaction_types/1")])))
    found, capped = await adapter(answers).search("rent", tri, OBOX, Filters(), EE)
    assert answers.asked[0].startswith(API) and len(answers.asked) == 1
    assert [h.id for h in found] == ["city24:1"] and not capped  # 2 is outside the triangle, 3 is for sale


async def test_a_full_page_is_truncated():
    from dataclasses import replace

    answers = Answers((200, json.dumps([ad(i) for i in range(1, 4)])))
    found, capped = await adapter(answers, replace(S, city24_page_size=3)).search("rent", OLD_TOWN, OBOX, Filters(), EE)
    assert len(found) == 3 and capped


@pytest.mark.parametrize(
    "reply, error",
    [((403, "<html>Just a moment</html>"), Blocked), ((200, "<!DOCTYPE html>"), Blocked), ((500, ""), SourceError),
     ((200, "{}"), SourceError), ((429, ""), Blocked)],
)
async def test_refusals_and_failures(reply, error):
    with pytest.raises(error):
        await adapter(Answers(reply)).search("rent", OLD_TOWN, OBOX, Filters(), EE)


def test_settings_region_and_catalogue():
    assert (S.budget("city24"), S.pace("city24"), S.city24_page_size) == ((60, "day"), 4.0, 100)
    assert S.transports_city24 == ("direct", "firecrawl")
    assert EE.adapters == ["city24"] and EE.currency == "EUR" and EE.adapters_for("buy") == ["city24"]
    for f in ("objectType", "minM2", "maxM2", "maxDays"):
        assert "city24" in CATALOGUE[f].sources


async def test_a_rent_lookup_in_tallinn():
    clock = FakeClock(NOW)
    cell = (495, 1188)  # 24.75 to 24.80, 59.40 to 59.45
    w, s_, e, n = bbox = cell_bbox(cell, S)
    answers = Answers((200, json.dumps([ad(7, longitude=(w + e) / 2, latitude=(s_ + n) / 2)])))
    c24 = City24Adapter(httpx.AsyncClient(), S, fetch=answers, clock=clock, sleep=clock.sleep, rng=lambda a, b: 0.0)
    deps = make_deps([c24], clock=clock)
    res = await lookup(SearchRequest(region="ee", channel="rent", polygon=box(*bbox)), "s", "1.1.1.1", deps)
    assert res.source == "city24" and len(res.listings) == 1 and res.attribution.text == "Listings via City24"
    assert res.listings[0].price == 900 and res.listings[0].currency == "EUR"
