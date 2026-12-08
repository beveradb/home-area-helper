"""BoligPortal: the recorded map and details, the two requests, batches, rooms, refusals and the region.

The fixtures are BoligPortal's answers of 2026-12-08 for one grid cell of inner Copenhagen (12.55 to
12.60, 55.65 to 55.70): the map's points for 13 of its 543 homes, and those homes' details cut to the
fields read here with one photo each (no descriptions, landlords or phone numbers).
"""

import json

import httpx
import pytest

from conftest import fixture_json
from fakes import FakeClock, box, make_deps
from hah_listings.adapters.base import Blocked, SourceError
from hah_listings.adapters.boligportal import DETAILS, MAP, BoligPortalAdapter, address, details, points, to_listing
from hah_listings.catalogue import CATALOGUE
from hah_listings.config import REGIONS, Settings
from hah_listings.geo import cell_bbox, cell_ring
from hah_listings.models import Filters, SearchRequest
from hah_listings.service import lookup

S = Settings()
DK = REGIONS["dk"]
CELL = (251, 1113)  # 12.55, 55.65 to 12.60, 55.70
RING, BBOX = cell_ring(CELL, S), cell_bbox(CELL, S)
NOW = 1_796_900_000.0


class Answers:
    def __init__(self, *answers):
        self.answers = list(answers)
        self.asked: list[tuple[str, object]] = []

    async def __call__(self, url, body, headers):
        self.asked.append((url, json.loads(body) if body else None))
        return self.answers.pop(0)


def adapter(fetch, s=S, slept=None) -> BoligPortalAdapter:
    async def sleep(seconds):
        (slept if slept is not None else []).append(seconds)

    return BoligPortalAdapter(httpx.AsyncClient(), s, fetch=fetch, clock=lambda: NOW, sleep=sleep, rng=lambda a, b: 0.0)


def feature(ad, lon=12.57, lat=55.67):
    return {"type": "Feature", "properties": {"ad_id": ad, "price_formatted": "10.000 kr", "type": "AD"}, "geometry": {"type": "Point", "coordinates": [lon, lat]}}


def mapped(*features):
    return 200, json.dumps({"results": {"type": "FeatureCollection", "features": list(features)}, "current_url": "/lejeboliger/"})


def ad(n, **kw):
    return {"id": n, "url": f"/lejligheder/k%C3%B8benhavn/70m2-3-vaer-id-{n}", "state": "ACTIVE_APPROVED", "category": "rental_apartment",
            "rooms": 3.0, "size_m2": 70.0, "monthly_rent": 12000.0, "location": {"lat": 55.671, "lng": 12.571},
            "advertised_date": "2026-12-01T10:00:00+00:00", "features": {}, **kw}


def test_recorded_answers_parse():
    found, named = points(fixture_json("boligportal_map_copenhagen.json"))
    assert len(found) == named == 13
    ads = details(fixture_json("boligportal_details_copenhagen.json"))
    homes = [h for a in ads if (h := to_listing(a, found.get(a["id"]), DK, NOW)) is not None]
    assert len(homes) == 13
    h = homes[0]
    assert h.url.startswith("https://www.boligportal.dk/lejligheder/") and h.currency == "DKK" and h.pricePeriod == "month"
    assert (h.lon, h.lat) == found[ads[0]["id"]]  # the map's point, not the details' rounded one
    rooms = [h for h in homes if h.tags and "roomShare" in h.tags]
    assert len(rooms) == 2 and all(r.beds is None and r.type is None for r in rooms)
    assert all(h.photo is None or h.photo.startswith("https://image-lambda.boligportal.dk/") for h in homes)


def test_one_home():
    h = to_listing(ad(1, rooms=2.5, street_name="Njalsgade", street_number="169", postal_code="2300", city_area="København S",
                      features={"parking": True, "student_only": True, "furnished": True}, rental_period=12, available_from="2027-01-01"),
                   (12.58, 55.66), DK, NOW)
    assert (h.beds, h.m2, h.price, h.daysOnMarket, h.availableFrom) == (1, 70, 12000, 9, "2027-01-01")
    assert h.address == "Njalsgade 169, 2300 København S" and h.tags == ["apartment", "parking", "student"]
    assert h.extra["monthsAtMost"] == 12 and h.extra["furnished"] is True
    assert to_listing(ad(1, state="RENTED_OUT"), None, DK, NOW) is None
    assert to_listing(ad(1, url="https://evil.example"), None, DK, NOW) is None
    assert (to_listing(ad(1), None, DK, NOW).lat, to_listing(ad(1, location={}), None, DK, NOW)) == (55.671, None)
    assert address({"postal_code": "2300"}) == "2300"


def test_question_carries_the_box_and_the_filters():
    q = adapter(Answers()).question(RING, Filters(minPrice=8000, maxPrice=15000, type="houses"))
    box_ = {"min_lat": 55.65, "max_lat": 55.7, "min_lng": 12.55, "max_lng": 12.6}
    assert q["bbox"] == box_ and {k: q["filter"][k] for k in box_} == box_
    assert q["filter"]["min_monthly_rent"] == 8000 and q["filter"]["max_monthly_rent"] == 15000
    assert "rental_townhouse" in q["filter"]["categories"]["values"]
    assert adapter(Answers()).question(RING, Filters())["filter"]["categories"] == {"values": None}


async def test_the_map_then_the_details_of_the_homes_inside_paced():
    answers = Answers(mapped(feature(5), feature(7), feature(9, lat=55.9)), (200, json.dumps([ad(7), ad(5)])))
    slept: list[float] = []
    homes, capped = await adapter(answers, slept=slept).search("rent", RING, BBOX, Filters(), DK)
    assert [u for u, _ in answers.asked] == [MAP, DETAILS] and answers.asked[1][1] == [7, 5]  # newest first; 9 is outside
    assert slept == [S.pace_boligportal_s] and sorted(h.id for h in homes) == ["boligportal:5", "boligportal:7"] and not capped


async def test_batches_are_capped_and_a_busier_cell_is_truncated():
    from dataclasses import replace

    s = replace(S, boligportal_batch=2, boligportal_max_batches=2)
    answers = Answers(mapped(*(feature(i) for i in range(1, 7))), (200, json.dumps([ad(6), ad(5)])), (200, json.dumps([ad(4), ad(3)])))
    homes, capped = await adapter(answers, s).search("rent", RING, BBOX, Filters(), DK)
    assert [b for _, b in answers.asked[1:]] == [[6, 5], [4, 3]] and len(homes) == 4 and capped


async def test_an_empty_map_asks_no_details_and_buy_asks_nothing():
    answers = Answers(mapped())
    assert await adapter(answers).search("rent", RING, BBOX, Filters(), DK) == ([], False) and len(answers.asked) == 1
    none = Answers()
    assert await adapter(none).search("buy", RING, BBOX, Filters(), DK) == ([], False) and none.asked == []


@pytest.mark.parametrize(
    "replies, error",
    [([(403, "<html>Just a moment</html>")], Blocked), ([(200, "<!DOCTYPE html>")], Blocked), ([(500, "")], SourceError),
     ([(200, "{}")], SourceError), ([mapped(feature(1)), (429, "")], Blocked), ([mapped(feature(1)), (200, "{}")], SourceError)],
)
async def test_refusals_and_failures(replies, error):
    with pytest.raises(error):
        await adapter(Answers(*replies)).search("rent", RING, BBOX, Filters(), DK)


def test_settings_and_catalogue():
    assert (S.budget("boligportal"), S.pace("boligportal"), S.boligportal_batch, S.boligportal_max_batches) == ((100, "day"), 4.0, 100, 2)
    for f in ("objectType", "minM2", "maxM2", "roomShare", "student", "parking"):
        assert "boligportal" in CATALOGUE[f].sources
    assert CATALOGUE["student"].default["boligportal"] == "hide"


async def test_a_rent_lookup_in_copenhagen():
    clock = FakeClock(NOW)
    answers = Answers(mapped(feature(5)), (200, json.dumps([ad(5)])))
    bp = BoligPortalAdapter(httpx.AsyncClient(), S, fetch=answers, clock=clock, sleep=clock.sleep, rng=lambda a, b: 0.0)
    deps = make_deps([bp], clock=clock)
    res = await lookup(SearchRequest(region="dk", channel="rent", polygon=box(*BBOX)), "s", "1.1.1.1", deps)
    assert res.source == "boligportal" and len(res.listings) == 1 and res.attribution.text == "Listings via BoligPortal.dk"
    # a sale lookup has no source here (Boligsiden isn't built in this test): an unknown region for that channel
    from hah_listings.service import UnknownRegion

    with pytest.raises(UnknownRegion):
        await lookup(SearchRequest(region="dk", channel="buy", polygon=box(*BBOX)), "s", "1.1.1.1", deps)
