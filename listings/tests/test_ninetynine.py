"""99.co: the recorded answers, the radius sent, pages, clipping to the ring, refusals and the region.

The fixtures are 99.co's answers of 2026-12-10 for homes within 1,000 m of 1.3700, 103.8500 (Ang Mo
Kio), nearest first, cut to eight homes and the fields read here (no agents, phone numbers or
WhatsApp texts): to rent (322 found, rooms in shared flats among them) and for sale (386 found).
"""

import httpx
import pytest

from conftest import fixture_json, fixture_text
from fakes import FakeClock, box, make_deps
from hah_listings.adapters.base import Blocked, SourceError
from hah_listings.adapters.ninetynine import API, NinetyNineAdapter, cards, kind, middle_and_radius, to_listing, url
from hah_listings.catalogue import CATALOGUE
from hah_listings.config import REGIONS, Settings
from hah_listings.models import Filters, SearchRequest
from hah_listings.service import lookup

S = Settings()
SG = REGIONS["sg"]
BBOX = (103.840, 1.360, 103.860, 1.380)
RING = [(103.840, 1.360), (103.860, 1.360), (103.860, 1.380), (103.840, 1.380), (103.840, 1.360)]
NOW = 1796956409.0  # 2026-12-10


class Answers:
    def __init__(self, *answers):
        self.answers = list(answers)
        self.asked: list[str] = []

    async def __call__(self, url, data, headers):
        assert data is None  # GET
        self.asked.append(url)
        return self.answers.pop(0)


def adapter(fetch, s=S, slept=None) -> NinetyNineAdapter:
    async def sleep(seconds):
        (slept if slept is not None else []).append(seconds)

    return NinetyNineAdapter(httpx.AsyncClient(), s, fetch=fetch, sleep=sleep, rng=lambda a, b: 0.0, clock=lambda: NOW)


def card(n, lat=1.37, lng=103.85, cat="hdb", path=None, **attrs):
    lid = f"Abcdefgh{n:06d}"
    return {"attributes": {"listing_id": lid, "main_category": cat, "price": {"value": 3000 + n}, "beds": {"value": "3"},
                           "lat": lat, "lng": lng, **attrs},
            "listing_url": path or f"/singapore/rent/property/{n}-ang-mo-kio-avenue-3-hdb-{lid}",
            "listing_title_formatted": [{"text": f"{n} Ang Mo Kio Avenue 3, 560{n:03d}"}]}


def answer(found, total=None):
    import json

    return 200, json.dumps({"data": {"main_results": {"headlines": [{"listing_count": {"value": len(found) if total is None else total}}],
                                                      "listing_cards": found}}})


def test_the_middle_and_the_radius_to_the_farthest_corner():
    lat, lon, r = middle_and_radius(RING, 4000)
    assert (round(lat, 3), round(lon, 3)) == (1.37, 103.85) and r == 1600  # 1,565 m to a corner, rounded up
    assert middle_and_radius([(103.6, 1.2), (104.0, 1.2), (104.0, 1.45), (103.6, 1.2)], 4000)[2] == 4000
    u = url("buy", 1.37, 103.85, 1600, 2, 50)
    assert u.startswith(API + "?listing_type=sale&") and "query_type=user_location" in u and "radius_max=1600" in u
    assert "query_coords=1.37000%2C103.85000" in u and "page_num=2" in u and "sort_field=distance" in u


def test_recorded_rentals():
    found, total = cards(fixture_json("ninetynine_rent_amk.json"))
    assert total == 322 and len(found) == 8
    homes = [to_listing(c, "rent", SG, NOW) for c in found]
    h = homes[0]
    assert h is not None and h.id == "ninetynine:FFaDYdVjY5Z5yvtydYwKbz" and h.source == "ninetynine"
    assert (h.price, h.currency, h.pricePeriod, h.beds, h.baths, h.type, h.sqft, h.yearBuilt) == (3450, "SGD", "month", 3, 2, "flat", 785, 1979)
    assert h.url == "https://www.99.co/singapore/rent/property/424-ang-mo-kio-avenue-3-hdb-FFaDYdVjY5Z5yvtydYwKbz"
    assert h.address.startswith("424 Ang Mo Kio Avenue 3") and h.extra["kind"] == "HDB 3 Rooms"
    assert h.photo.startswith("https://pic2.99.co/") and h.daysOnMarket == 25
    rooms = [x for x in homes if x and "roomShare" in (x.tags or [])]
    assert len(rooms) == 2 and all(x.beds is None and x.url.startswith("https://www.99.co/singapore/rooms/") for x in rooms)
    assert all(x is not None and x.pricePeriod == "month" for x in homes)


def test_recorded_sales():
    found, total = cards(fixture_json("ninetynine_sale_amk.json"))
    homes = [to_listing(c, "buy", SG, NOW) for c in found]
    assert total == 386 and homes[0].price == 2_856_000 and homes[0].pricePeriod is None and homes[0].type == "flat"
    assert homes[0].address == "Ang Mo Kio Xchange, 2450 Ang Mo Kio Avenue 8, 569811" and homes[0].extra["tenure"] == "99 yrs"


def test_kinds_and_homes_left_out():
    assert kind({"main_category": "landed", "sub_category": "terraced_house"}) == ("townhouse", "house")
    assert kind({"main_category": "landed", "sub_category": "bungalow"}) == ("house", "house")
    assert kind({"main_category": "commercial"}) == (None, None)
    assert to_listing(card(1, lat=None), "rent", SG, NOW) is None
    assert to_listing(card(1, path="https://evil.example/x"), "rent", SG, NOW) is None
    assert to_listing(card(1, listing_id="<script>"), "rent", SG, NOW) is None
    assert to_listing(card(1, cat="commercial"), "rent", SG, NOW) is None
    h = to_listing({**card(1), "photo_urls": ["https://evil.example/x.jpg"]}, "rent", SG, NOW)
    assert h.photo is None and h.price == 3001


async def test_a_full_page_asks_for_a_second_paced_and_no_more():
    pages = Answers(answer([card(i) for i in range(50)], 300), answer([card(i) for i in range(50, 100)], 300))
    slept: list[float] = []
    homes, capped = await adapter(pages, slept=slept).search("rent", RING, BBOX, Filters(), SG)
    assert len(pages.asked) == 2 and slept == [S.pace_ninetynine_s] and len(homes) == 100 and capped
    assert "page_num=1" in pages.asked[0] and "page_num=2" in pages.asked[1]


async def test_a_short_page_is_the_last_and_homes_outside_the_ring_are_dropped():
    triangle = [(103.840, 1.360), (103.860, 1.360), (103.840, 1.380), (103.840, 1.360)]
    pages = Answers(answer([card(1, lat=1.362, lng=103.842), card(2, lat=1.378, lng=103.858)]))
    homes, capped = await adapter(pages).search("buy", triangle, BBOX, Filters(), SG)
    assert [h.id for h in homes] == ["ninetynine:Abcdefgh000001"] and not capped and len(pages.asked) == 1


async def test_type_filter():
    pages = Answers(answer([card(1), card(2, cat="landed", sub_category="bungalow")]))
    homes, _ = await adapter(pages).search("buy", RING, BBOX, Filters(type="houses"), SG)
    assert [h.type for h in homes] == ["house"]


@pytest.mark.parametrize(
    "reply, error",
    [((403, "<html>"), Blocked), ((429, ""), Blocked), ((200, "<html>"), Blocked), ((200, ""), Blocked),
     ((502, ""), SourceError), ((200, "{}"), SourceError)],
)
async def test_refusals_and_failures(reply, error):
    with pytest.raises(error):
        await adapter(Answers(reply)).search("rent", RING, BBOX, Filters(), SG)


def test_region_settings_and_catalogue():
    assert SG.adapters == ["ninetynine"] and SG.currency == "SGD" and SG.bbox == (103.598, 1.203, 104.095, 1.478)
    assert SG.adapters_for("buy") == SG.adapters_for("rent") == ["ninetynine"]
    assert (S.budget("ninetynine"), S.pace("ninetynine"), S.ninetynine_max_pages, S.transports_ninetynine) == (
        (150, "day"), 4.0, 2, ("direct", "proxyempire", "firecrawl"))
    assert "ninetynine" in CATALOGUE["objectType"].sources


async def test_a_lookup_in_ang_mo_kio():
    clock = FakeClock()
    pages = Answers((200, fixture_text("ninetynine_rent_amk.json")))
    a = NinetyNineAdapter(httpx.AsyncClient(), S, fetch=pages, sleep=clock.sleep, rng=lambda a, b: 0.0)
    deps = make_deps([a], clock=clock)
    # inside one of the service's cells (0.05 degrees: 103.80 to 103.85, 1.35 to 1.40)
    rent = await lookup(SearchRequest(region="sg", channel="rent", polygon=box(103.805, 1.355, 103.849, 1.395)), "s", "1.1.1.1", deps)
    assert rent.source == "ninetynine" and rent.listings and rent.truncated
    assert rent.attribution.text == "Listings via 99.co"
