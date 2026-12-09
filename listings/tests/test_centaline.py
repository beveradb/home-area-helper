"""Centaline: the recorded answers, the box, pages, clipping to the ring, refusals and the region.

The fixtures are Centaline's answers of 2026-12-09 (with the header `lang: en`) for a box over
Taikoo Shing (114.2130 to 114.2220, 22.2830 to 22.2900), cut to eight homes and the fields read
here (no agents' WhatsApp links): to rent (97 found) and for sale (546 found).
"""

import json

import httpx
import pytest

from conftest import fixture_json, fixture_text
from fakes import FakeClock, box, make_deps
from hah_listings.adapters.base import Blocked, SourceError
from hah_listings.adapters.centaline import HEADERS, SEARCH, CentalineAdapter, address, body, results, to_listing
from hah_listings.catalogue import CATALOGUE
from hah_listings.config import REGIONS, Settings
from hah_listings.models import Filters, SearchRequest
from hah_listings.service import lookup

S = Settings()
HK = REGIONS["hk"]
BBOX = (114.2130, 22.2830, 114.2220, 22.2900)
RING = [(114.2130, 22.2830), (114.2220, 22.2830), (114.2220, 22.2900), (114.2130, 22.2900), (114.2130, 22.2830)]


class Answers:
    def __init__(self, *answers):
        self.answers = list(answers)
        self.asked: list[str] = []
        self.bodies: list[dict] = []

    async def __call__(self, url, data, headers):
        self.asked.append(url)
        self.bodies.append(json.loads(data))
        return self.answers.pop(0)


def adapter(fetch, s=S, slept=None) -> CentalineAdapter:
    async def sleep(seconds):
        (slept if slept is not None else []).append(seconds)

    return CentalineAdapter(httpx.AsyncClient(), s, fetch=fetch, sleep=sleep, rng=lambda a, b: 0.0)


def home(n, lat=22.286, lng=114.218, **kw):
    return {"id": f"guid-{n}", "refNo": f"DA{n:04d}", "priceInfo": {"rent": 20000 + n}, "areaInfo": {"size": 700, "nSize": 500},
            "bedroomCount": 2, "isHouse": False, "address": "2 Tai Wing Avenue",
            "detailUrl": f"https://hk.centanet.com/findproperty/en/detail/TAIKOO-SHING_DA{n:04d}",
            "gMap": {"lat": lat, "lng": lng}, **kw}


def answer(homes, total=None):
    return 200, json.dumps({"count": len(homes) if total is None else total, "data": homes})


def test_the_box_is_sent_as_the_maps_four_corners():
    b = body("rent", BBOX, 100, 200)
    assert b["postType"] == "Rent" and b["size"] == 100 and b["offset"] == 200 and b["pageSource"] == "search"
    assert b["geoFilter"]["points"] == ["22.290000, 114.222000", "22.283000, 114.213000", "22.290000, 114.213000", "22.283000, 114.222000"]
    assert body("buy", BBOX, 100)["postType"] == "Sale"
    assert HEADERS["lang"] == "en"  # English names and pages


def test_recorded_rentals():
    found, total = results(fixture_json("centaline_rent_taikoo_shing.json"))
    assert total == 97 and len(found) == 8
    homes = [to_listing(h, "rent", HK) for h in found]
    h = homes[0]
    assert h is not None and h.id == "centaline:RDAA859" and h.source == "centaline"
    assert (h.price, h.currency, h.pricePeriod, h.beds, h.type, h.sqft) == (23500, "HKD", "month", 2, "flat", 508)
    assert h.m2 is None  # square feet, as Hong Kong gives it
    assert h.address == "Nam Hoi Mansion, Kwun Hoi Terrace, Taikoo Shing, 2 Tai Wing Avenue"
    assert h.url == "https://hk.centanet.com/findproperty/en/detail/TAIKOO-SHING_DAA859"
    assert h.photo.startswith("https://hkvrdata.centanet.com/")
    assert h.extra["area"] == "saleable" and h.extra["grossSqft"] == 662 and h.extra["buildingAge"] == 41
    assert all(x is not None and x.price and x.pricePeriod == "month" for x in homes)


def test_recorded_sales_take_the_sale_price():
    found, total = results(fixture_json("centaline_buy_taikoo_shing.json"))
    homes = [to_listing(h, "buy", HK) for h in found]
    assert total == 546 and homes[0].price == 12_900_000 and homes[0].pricePeriod is None and homes[0].id == "centaline:SDAQ339"
    # a home both to let and for sale carries both prices: the sale's is the one used here
    both = home(1, priceInfo={"rent": 30000, "price": 9_800_000})
    assert to_listing(both, "buy", HK).price == 9_800_000 and to_listing(both, "rent", HK).price == 30000


def test_homes_without_a_point_or_a_page_of_their_own_are_left_out():
    assert to_listing(home(1, gMap={}), "rent", HK) is None
    assert to_listing(home(1, detailUrl="https://example.com/x"), "rent", HK) is None
    assert to_listing(home(1, refNo="<script>"), "rent", HK) is None
    h = to_listing(home(1, priceInfo={}, picture={"thumbnailPath": "https://evil.example/x.jpg"}), "rent", HK)
    assert h.price is None and h.status == "Price on request" and h.photo is None
    assert to_listing(home(2, isHouse=True), "buy", HK).type == "house"


def test_address_reads_the_building_estate_and_street():
    h = {"displayText": {"addr": {"line1": "Taikoo Shing・Kao Shan Terrace・(T-06)  Tung Shan Mansion"}}, "address": "18 Taikoo Shing Road"}
    assert address(h) == "Tung Shan Mansion, Kao Shan Terrace, Taikoo Shing, 18 Taikoo Shing Road"
    assert address({}) is None


async def test_a_full_page_asks_for_a_second_paced_and_no_more():
    pages = Answers(answer([home(i) for i in range(100)], 900), answer([home(i) for i in range(100, 200)], 900))
    slept: list[float] = []
    homes, capped = await adapter(pages, slept=slept).search("rent", RING, BBOX, Filters(), HK)
    assert len(pages.asked) == 2 and slept == [S.pace_centaline_s] and len(homes) == 200 and capped
    assert pages.asked == [SEARCH, SEARCH] and [b["offset"] for b in pages.bodies] == [0, 100]


async def test_a_short_page_is_the_last_and_homes_outside_the_ring_are_dropped():
    # the search keeps to the box: a ring smaller than it drops what is outside
    triangle = [(114.2130, 22.2830), (114.2220, 22.2830), (114.2130, 22.2900), (114.2130, 22.2830)]
    pages = Answers(answer([home(1, lat=22.2840, lng=114.2140), home(2, lat=22.2890, lng=114.2210)]))
    homes, capped = await adapter(pages).search("buy", triangle, BBOX, Filters(), HK)
    assert [h.id for h in homes] == ["centaline:SDA0001"] and not capped and len(pages.asked) == 1


async def test_type_filter():
    pages = Answers(answer([home(1), home(2, isHouse=True)]))
    homes, _ = await adapter(pages).search("buy", RING, BBOX, Filters(type="houses"), HK)
    assert [h.type for h in homes] == ["house"]


@pytest.mark.parametrize(
    "reply, error",
    [((403, "<html>"), Blocked), ((429, ""), Blocked), ((200, "<html>"), Blocked), ((200, ""), Blocked),
     ((502, ""), SourceError), ((200, "{}"), SourceError)],
)
async def test_refusals_and_failures(reply, error):
    with pytest.raises(error):
        await adapter(Answers(reply)).search("rent", RING, BBOX, Filters(), HK)


def test_region_settings_and_catalogue():
    assert HK.adapters == ["centaline"] and HK.currency == "HKD" and HK.bbox == (113.78, 22.12, 114.47, 22.61)
    assert HK.adapters_for("buy") == HK.adapters_for("rent") == ["centaline"]
    assert (S.budget("centaline"), S.pace("centaline"), S.centaline_max_pages, S.transports_centaline) == ((150, "day"), 4.0, 2, ("direct", "proxyempire"))
    assert "centaline" in CATALOGUE["objectType"].sources


async def test_a_lookup_in_taikoo_shing():
    clock = FakeClock()
    pages = Answers((200, fixture_text("centaline_rent_taikoo_shing.json")))
    a = CentalineAdapter(httpx.AsyncClient(), S, fetch=pages, sleep=clock.sleep, rng=lambda a, b: 0.0)
    deps = make_deps([a], clock=clock)
    rent = await lookup(SearchRequest(region="hk", channel="rent", polygon=box(*BBOX)), "s", "1.1.1.1", deps)
    assert rent.source == "centaline" and rent.listings and rent.truncated
    assert rent.attribution.text == "Listings via Centaline Property"
