"""Goplaceit: the recorded answers, the search sent, pages, refusals and the region.

The fixtures are Goplaceit's map list of 2026-12-10 for the box -70.62 to -70.60, -33.44 to -33.42 (Providencia,
Santiago): to rent, houses and flats (117 homes, cut to eleven: three houses, one without a photo) and flats for
sale (461 homes, cut to ten). Every field the answer has is kept; it carries no agents' names or contacts.
"""

from dataclasses import replace
from urllib.parse import parse_qsl, urlsplit

import httpx
import json
import pytest

from conftest import fixture_json, fixture_text
from fakes import FakeClock, box, make_deps
from hah_listings.adapters.base import Blocked, SourceError
from hah_listings.adapters.goplaceit import GET, SEARCH, GoplaceitAdapter, homes, pesos, query, to_listing
from hah_listings.catalogue import CATALOGUE
from hah_listings.config import REGIONS, Settings
from hah_listings.models import Filters, SearchRequest
from hah_listings.service import lookup

S = Settings()
CL = REGIONS["cl"]
BBOX = (-70.62, -33.44, -70.60, -33.42)
RING = [(-70.62, -33.44), (-70.60, -33.44), (-70.60, -33.42), (-70.62, -33.42), (-70.62, -33.44)]


class Answers:
    def __init__(self, *answers):
        self.answers = list(answers)
        self.asked: list[str] = []
        self.headers: list[dict[str, str] | None] = []

    async def __call__(self, url, body, headers):
        assert body is None
        self.asked.append(url)
        self.headers.append(headers)
        return self.answers.pop(0)

    def params(self, i=0):
        return parse_qsl(urlsplit(self.asked[i]).query)


def adapter(fetch, s=S, slept=None) -> GoplaceitAdapter:
    async def sleep(seconds):
        (slept if slept is not None else []).append(seconds)

    return GoplaceitAdapter(httpx.AsyncClient(), s, fetch=fetch, sleep=sleep, rng=lambda a, b: 0.0)


def recorded(channel):
    return 200, fixture_text(f"goplaceit_{'rent' if channel == 'rent' else 'sale'}_santiago.json")


def answer(n, start=0, mode=2, lat=-33.43, lng=-70.61):
    ids = list(range(13000000 + start, 13000000 + start + n))
    return 200, json.dumps({"response": {
        "num": n, "ids": ids, "lat_lng": [{"lat": lat, "lng": lng}] * n, "prices": [700.0] * n, "beds": [2] * n, "baths": [1] * n,
        "mts": [60.0] * n, "modes": [mode] * n, "types": [2] * n, "images": [None] * n, "created_at": ["2026-12-01T10:00:00Z"] * n}})


def home(**kw):
    h = {"ids": 13000001, "lat_lng": {"lat": -33.43, "lng": -70.61}, "prices": 685.8058746517385, "beds": 1, "baths": 1, "mts": 58.0,
         "modes": 2, "types": 2, "images": "https://gpi-resized-img.s3.amazonaws.com/1/2/13000001/220x220_1_abc.jpg",
         "created_at": "2026-12-01T10:00:00Z"}
    h.update(kw)
    return h


def test_the_search_as_the_map_sends_it():
    q = dict(parse_qsl(query("rent", BBOX, Filters(), 1, 500)))
    assert q["s[in_viewport]"] == "-33.44,-70.62|-33.42,-70.6"
    assert (q["country"], q["platform"], q["s[id_modalidad]"], q["s[center][lat]"], q["s[center][lng]"], q["page"], q["per_page"]) == (
        "cl", "web", "2", "-33.43", "-70.61", "1", "500")
    assert [v for k, v in parse_qsl(query("rent", BBOX, Filters(), 1, 500)) if k == "s[tipo_propiedad][]"] == ["1", "2"]
    assert [v for k, v in parse_qsl(query("buy", BBOX, Filters(type="houses"), 2, 9)) if k in ("s[tipo_propiedad][]", "s[id_modalidad]", "page")] == ["1", "1", "2"]
    # the brackets and the bar go encoded, the commas plain, as the website's own call
    assert "s%5Bin_viewport%5D=-33.44,-70.62%7C-33.42,-70.6" in query("rent", BBOX, Filters(), 1, 500)


def test_prices_back_in_pesos():
    assert pesos(685.8058746517385) == 650000 and pesos(263902.4897235876) == 250127000
    assert pesos(0) is None and pesos(None) is None and pesos(True) is None and pesos(float("nan")) is None


def test_recorded_rentals():
    found = homes(fixture_json("goplaceit_rent_santiago.json"))
    listings = [to_listing(x, "rent", CL) for x in found]
    assert len(found) == 11 and all(listings)
    h = listings[0]
    assert (h.id, h.source, h.lat, h.lon, h.url) == (
        "goplaceit:12461488", "goplaceit", -33.434961, -70.612706, "https://www.goplaceit.com/propiedad/12461488")
    assert (h.price, h.currency, h.pricePeriod, h.beds, h.baths, h.m2, h.sqft, h.type, h.tags, h.photo, h.extra) == (
        650000, "CLP", "month", 1, 1, 58, 624, "flat", ["apartment"], None, {"listed": "2024-07-23"})
    houses = [x for x in listings if x.type == "house"]
    assert len(houses) == 3 and all(x.tags == ["house"] for x in houses)
    assert houses[0].photo == "https://goplaceit.s3.amazonaws.com/propiedades/bd3137ce-1fb6-41b1-a957-89110b39b4e6-220x220.jpg"
    assert sum(1 for x in listings if x.photo) == 7  # four came without one


async def test_a_recorded_sale_lookup():
    pages = Answers(recorded("buy"))
    found, capped = await adapter(pages).search("buy", RING, BBOX, Filters(), CL)
    assert len(pages.asked) == 1 and pages.asked[0].startswith(SEARCH + "?") and pages.headers == [GET]
    assert len(found) == 10 and not capped
    assert all(h.pricePeriod is None and h.currency == "CLP" and h.price > 1e8 for h in found)


async def test_a_full_page_asks_for_a_second_paced_and_says_capped():
    s = replace(S, goplaceit_page_size=3)
    pages, slept = Answers(answer(3), answer(3, start=3)), []
    found, capped = await adapter(pages, s, slept).search("rent", RING, BBOX, Filters(), CL)
    assert [dict(pages.params(i))["page"] for i in range(2)] == ["1", "2"] and slept == [S.pace_goplaceit_s]
    assert len(found) == 6 and capped
    pages = Answers(answer(2))
    found, capped = await adapter(pages, s).search("rent", RING, BBOX, Filters(), CL)
    assert len(pages.asked) == 1 and len(found) == 2 and not capped


async def test_homes_outside_the_ring_and_of_the_other_channel_are_dropped():
    outside = answer(1, lat=-33.45)
    pages = Answers(outside)
    assert (await adapter(pages).search("rent", RING, BBOX, Filters(), CL)) == ([], False)
    assert to_listing(home(modes=1), "rent", CL) is None and to_listing(home(modes=1), "buy", CL) is not None


def test_homes_we_leave_out_and_what_we_mark():
    assert to_listing(home(ids="13000001"), "rent", CL) is None
    assert to_listing(home(ids=True), "rent", CL) is None
    assert to_listing(home(lat_lng={"lat": 0, "lng": 0}), "rent", CL) is None
    assert to_listing(home(lat_lng={"lat": "x", "lng": -70.6}), "rent", CL) is None
    assert to_listing(home(lat_lng=None), "rent", CL) is None
    h = to_listing(home(prices=0, beds=0, baths=None, mts=None, types=9, images="https://evil.example/x.jpg", created_at="soon"), "rent", CL)
    assert (h.price, h.currency, h.pricePeriod, h.status, h.beds, h.baths, h.m2, h.type, h.tags, h.photo, h.extra) == (
        None, None, None, "Price on request", None, None, None, "other", None, None, None)
    assert to_listing(home(), "rent", CL).photo == "https://gpi-resized-img.s3.amazonaws.com/1/2/13000001/220x220_1_abc.jpg"


def test_a_short_array_is_read_as_missing():
    found = homes({"response": {"ids": [1, 2], "lat_lng": [{"lat": -33.43, "lng": -70.61}], "prices": [1.0, 2.0]}})
    assert [h["lat_lng"] for h in found] == [None, None] and [h["prices"] for h in found] == [1.0, 2.0]


@pytest.mark.parametrize(
    "reply, error",
    [((403, "<html>Forbidden</html>"), Blocked), ((429, ""), Blocked), ((200, "<!DOCTYPE html><html></html>"), Blocked),
     ((200, "not json"), Blocked), ((500, '{"status":500,"error":"Internal Server Error"}'), SourceError),
     ((200, '{"response": {"num": 0}}'), SourceError), ((200, "[]"), SourceError)],
)
async def test_refusals_and_failures(reply, error):
    with pytest.raises(error):
        await adapter(Answers(reply)).search("rent", RING, BBOX, Filters(), CL)


async def test_an_unknown_channel_asks_nothing():
    pages = Answers()
    assert await adapter(pages).search("lease", RING, BBOX, Filters(), CL) == ([], False) and pages.asked == []


def test_region_settings_and_catalogue():
    assert CL.adapters == ["goplaceit", "portalinmobiliario"] and CL.currency == "CLP" and CL.adapters_for("rent") == CL.adapters_for("buy")
    assert (S.budget("goplaceit"), S.pace("goplaceit"), S.goplaceit_page_size, S.goplaceit_max_pages, S.transports_goplaceit) == (
        (150, "day"), 4.0, 500, 2, ("direct", "proxyempire"))
    assert GoplaceitAdapter.country == "cl"
    for f in ("objectType", "minM2", "maxM2", "minBaths"):
        assert "goplaceit" in CATALOGUE[f].sources


async def test_a_lookup_in_santiago():
    clock = FakeClock()
    pages = Answers(recorded("rent"))
    a = GoplaceitAdapter(httpx.AsyncClient(), S, fetch=pages, sleep=clock.sleep, rng=lambda a, b: 0.0)
    deps = make_deps([a], clock=clock)
    rent = await lookup(SearchRequest(region="cl", channel="rent", polygon=box(-70.62, -33.44, -70.60, -33.42)), "s", "1.1.1.1", deps)
    assert rent.source == "goplaceit" and rent.attribution.text == "Listings via Goplaceit"
    assert rent.listings and all(-70.62 <= h.lon <= -70.60 and -33.44 <= h.lat <= -33.42 for h in rent.listings)
    # the box sent is the grid cell's
    assert dict(pages.params())["s[in_viewport]"] == "-33.45,-70.65|-33.4,-70.6"
