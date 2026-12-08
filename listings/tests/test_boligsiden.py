"""Boligsiden: the recorded answer, the polygon, rooms as bedrooms, pages, filters, refusals and the region.

The fixture is Boligsiden's answer of 2026-12-08 for one grid cell of inner Copenhagen (12.55 to
12.60, 55.65 to 55.70), cut to 14 homes and the fields read here (no estate agents, sale history or
building records).
"""

import json
from urllib.parse import parse_qs, urlsplit

import httpx
import pytest

from conftest import fixture_json, fixture_text
from fakes import FakeClock, box, make_deps
from hah_listings.adapters.base import Blocked, SourceError
from hah_listings.adapters.boligsiden import SEARCH, BoligsidenAdapter, address, polygon, results, to_listing
from hah_listings.catalogue import CATALOGUE, upstream
from hah_listings.config import REGIONS, Settings
from hah_listings.geo import cell_bbox, cell_ring
from hah_listings.models import Filters, SearchRequest
from hah_listings.service import lookup

S = Settings()
DK = REGIONS["dk"]
CELL = (251, 1113)  # 12.55, 55.65 to 12.60, 55.70
RING, BBOX = cell_ring(CELL, S), cell_bbox(CELL, S)


class Answers:
    def __init__(self, *answers):
        self.answers = list(answers)
        self.asked: list[str] = []

    async def __call__(self, url, body, headers):
        self.asked.append(url)
        return self.answers.pop(0)


def adapter(fetch, s=S, slept=None) -> BoligsidenAdapter:
    async def sleep(seconds):
        (slept if slept is not None else []).append(seconds)

    return BoligsidenAdapter(httpx.AsyncClient(), s, fetch=fetch, sleep=sleep, rng=lambda a, b: 0.0)


def case(n, **kw):
    return {
        "caseID": f"case-{n}", "slugAddress": f"vej-{n}-1000-koebenhavn", "status": "open", "addressType": "condo",
        "coordinates": {"lat": 55.67 + n * 1e-5, "lon": 12.57, "type": "EPSG4326"}, "priceCash": 4_000_000, "numberOfRooms": 3,
        "housingArea": 80, "address": {"roadName": "Vej", "houseNumber": str(n), "zipCode": 1000, "cityName": "København K"}, **kw,
    }


def answer(cases, total=None):
    return 200, json.dumps({"cases": cases, "totalHits": len(cases) if total is None else total})


def query(url):
    return {k: v[0] for k, v in parse_qs(urlsplit(url).query).items()}


def test_recorded_answer_parses():
    found, total = results(fixture_json("boligsiden_sale_copenhagen.json"))
    assert len(found) == 14 and total > 100
    homes, capped = adapter(Answers()).parse("buy", fixture_text("boligsiden_sale_copenhagen.json"), DK)
    assert len(homes) == 14 and capped
    h = homes[0]
    assert h.url == "https://www.boligsiden.dk/adresse/aaboulevard-35-2-th-1960-frederiksberg-c"
    assert (h.price, h.currency, h.beds, h.baths, h.m2, h.yearBuilt, h.type, h.tags) == (7695000, "DKK", 3, 2, 98, 1980, "flat", ["apartment"])
    assert h.address == "Åboulevard 35, 2. th., 1960 Frederiksberg C" and h.extra["kind"] == "Ejerlejlighed" and h.extra["rooms"] == 4
    assert "/300x200/" in h.photo and h.photo.startswith("https://images.boligsiden.dk/")
    assert adapter(Answers()).parse("rent", fixture_text("boligsiden_sale_copenhagen.json"), DK) == ([], False)


def test_homes_we_leave_out_and_kinds():
    assert to_listing(case(1, coordinates={}), DK) is None
    assert to_listing(case(1, slugAddress="../x"), DK) is None
    assert to_listing(case(1, status="sold"), DK) is None
    villa = to_listing(case(1, addressType="villa", lotArea=600, numberOfRooms=5), DK)
    assert (villa.type, villa.tags, villa.beds, villa.lotSqft) == ("house", ["house"], 4, round(600 * 10.7639))
    coop = to_listing(case(1, addressType="cooperative", priceCash=0), DK)
    assert coop.type == "flat" and coop.price is None and coop.status == "Price on request" and coop.extra["kind"] == "Andelsbolig"


def test_address_words():
    assert address({"roadName": "Vej", "houseNumber": "3", "floor": "st", "door": "tv", "zipCode": 2100, "cityName": "København Ø"}) == "Vej 3, st tv., 2100 København Ø"
    assert address({}) is None


def test_polygon_is_longitude_first_and_closed():
    assert polygon([(12.55, 55.65), (12.6, 55.65), (12.6, 55.7)]) == "12.550000,55.650000|12.600000,55.650000|12.600000,55.700000|12.550000,55.650000"


def test_url_carries_the_polygon_and_the_filters():
    a = adapter(Answers())
    q = query(a.build_url("buy", RING, Filters(minPrice=2e6, maxPrice=5e6, minBeds=2, maxBeds=3, type="flats", more={"minM2": 60}), page=2))
    assert q["polygon"].count("|") == 4 and q["page"] == "2" and q["per_page"] == "100"
    assert q["addressTypes"] == "condo,cooperative,villa apartment"
    assert (q["priceMin"], q["priceMax"], q["numberOfRoomsMin"], q["numberOfRoomsMax"], q["areaMin"]) == ("2000000", "5000000", "3", "4", "60")
    assert upstream("boligsiden", "buy", {"minM2": 60, "maxM2": 90})[1] == ["maxM2", "minM2"]
    assert "villa" in query(a.build_url("buy", RING, Filters()))["addressTypes"]


async def test_a_full_page_asks_for_a_second_paced_and_no_more():
    pages = Answers(answer([case(i) for i in range(100)], 500), answer([case(i) for i in range(100, 200)], 500))
    slept: list[float] = []
    homes, capped = await adapter(pages, slept=slept).search("buy", RING, BBOX, Filters(), DK)
    assert len(pages.asked) == 2 and slept == [S.pace_boligsiden_s] and len(homes) == 200 and capped
    assert all(u.startswith(SEARCH + "?") for u in pages.asked)


async def test_homes_outside_the_ring_are_dropped_and_rent_asks_nothing():
    pages = Answers(answer([case(1), case(2, coordinates={"lat": 55.8, "lon": 12.57})]))
    homes, capped = await adapter(pages).search("buy", RING, BBOX, Filters(), DK)
    assert [h.id for h in homes] == ["boligsiden:case-1"] and not capped
    none = Answers()
    assert await adapter(none).search("rent", RING, BBOX, Filters(), DK) == ([], False) and none.asked == []


@pytest.mark.parametrize(
    "reply, error",
    [((403, "<!DOCTYPE html>Just a moment..."), Blocked), ((429, ""), Blocked), ((200, "<html>"), Blocked), ((502, ""), SourceError),
     ((200, "{}"), SourceError)],
)
async def test_refusals_and_failures(reply, error):
    with pytest.raises(error):
        await adapter(Answers(reply)).search("buy", RING, BBOX, Filters(), DK)


def test_region_settings_and_catalogue():
    assert DK.adapters == ["boligsiden", "boligportal"] and DK.currency == "DKK"
    assert DK.adapters_for("buy") == ["boligsiden"] and DK.adapters_for("rent") == ["boligportal"]
    assert (S.budget("boligsiden"), S.pace("boligsiden"), S.boligsiden_max_pages) == ((150, "day"), 4.0, 2)
    for f in ("objectType", "minM2", "maxM2", "minBaths", "minYear", "maxYear", "maxDays"):
        assert "boligsiden" in CATALOGUE[f].sources


async def test_a_lookup_in_copenhagen_asks_only_the_source_for_its_channel():
    from fakes import FakeAdapter

    clock = FakeClock()
    pages = Answers(answer([case(1)]))
    bs = BoligsidenAdapter(httpx.AsyncClient(), S, fetch=pages, sleep=clock.sleep, rng=lambda a, b: 0.0)
    portal = FakeAdapter("boligportal", clock)
    deps = make_deps([bs, portal], clock=clock)
    sale = await lookup(SearchRequest(region="dk", channel="buy", polygon=box(*BBOX)), "s", "1.1.1.1", deps)
    assert sale.source == "boligsiden" and len(sale.listings) == 1 and portal.calls == []
    rent = await lookup(SearchRequest(region="dk", channel="rent", polygon=box(*BBOX)), "s", "1.1.1.1", deps)
    assert rent.source == "boligportal" and len(pages.asked) == 1 and len(portal.calls) == 1
