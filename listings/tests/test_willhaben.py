"""willhaben: the recorded pages, stand-in points, kinds of home, paging, refusals, the probe and the region.

The fixtures are willhaben's search pages of 2026-12-09, nearest first from Stephansplatz (48.2055, 16.3725),
cut to the embedded search state and, in it, to a few adverts and the fields read here (no agencies,
descriptions or phone numbers):

- `willhaben_rent_vienna.html`: flats to rent (22,110 in Austria); a room in a shared flat, a new-build
  project and the 200th advert (0.79 km away) kept.
- `willhaben_buy_vienna.html`: flats for sale (44,657); two adverts of other districts placed at
  willhaben's "somewhere in Vienna" point, and an attic ("Sonstige").
- `willhaben_houses_buy_vienna.html`: houses for sale (16,535); the Vienna point shared by a house in
  Donaustadt and one in Simmering, district-middle points, a project.
"""

import json
from dataclasses import replace

import httpx
import pytest

from conftest import fixture_text
from fakes import FakeClock, box, make_deps
from hah_listings import cli, transport
from hah_listings.adapters.base import Blocked, SourceError
from hah_listings.adapters.willhaben import (VIENNA, WillhabenAdapter, address, adverts, centre, placement, reach, stand_ins,
                                             to_listing)
from hah_listings.catalogue import CATALOGUE
from hah_listings.config import REGIONS, Settings
from hah_listings.geo import cell_bbox, cell_ring
from hah_listings.models import Filters, SearchRequest
from hah_listings.service import lookup

S = Settings()
AT = REGIONS["at"]
VIENNA_CELL = (327, 964)  # 16.35, 48.20 to 16.40, 48.25
RING, BBOX = cell_ring(VIENNA_CELL, S), cell_bbox(VIENNA_CELL, S)
T_NOW = 1_796_860_800.0  # 2026-12-10 00:00 UTC
RENT, BUY, HOUSES = "willhaben_rent_vienna.html", "willhaben_buy_vienna.html", "willhaben_houses_buy_vienna.html"


class Answers:
    def __init__(self, *answers):
        self.answers = list(answers)
        self.asked: list[str] = []

    async def __call__(self, url, body, headers):
        self.asked.append(url)
        return self.answers.pop(0)


def adapter(fetch, s=S, slept=None) -> WillhabenAdapter:
    async def sleep(seconds):
        (slept if slept is not None else []).append(seconds)

    return WillhabenAdapter(httpx.AsyncClient(), s, fetch=fetch, sleep=sleep, rng=lambda a, b: 0.0, clock=lambda: T_NOW)


def ad(n, lat=48.21, lon=16.37, dist=0.1, **kw):
    """One advert as the page has it."""
    attrs = {"ADID": str(1000 + n), "COORDINATES": f"{lat},{lon}", "DISTANCE": str(dist), "PRICE": "1200", "PRICE/AMOUNT": "1200.0",
             "NUMBER_OF_ROOMS": "3", "ESTATE_SIZE/LIVING_AREA": "70", "PROPERTY_TYPE": "Wohnung", "POSTCODE": "1090",
             "LOCATION": "Wien, 09. Bezirk, Alsergrund", "SEO_URL": f"immobilien/d/mietwohnungen/wien/wien-1090-alsergrund/flat-{1000 + n}/",
             "PUBLISHED": str(int((T_NOW - 3 * 86400) * 1000)), **kw}
    return {"id": str(1000 + n), "adTypeId": 2, "attributes": {"attribute": [{"name": k, "values": [v]} for k, v in attrs.items() if v is not None]}}


def page(ads, total=None):
    data = {"props": {"pageProps": {"searchResult": {"rowsFound": len(ads) if total is None else total, "rowsReturned": len(ads),
                                                     "advertSummaryList": {"advertSummary": ads}}}}}
    return 200, f'<html><script id="__NEXT_DATA__" type="application/json">{json.dumps(data)}</script></html>'


def homes(name, channel="rent", house=False):
    ads, total = adverts(fixture_text(name))
    skip = stand_ins(ads)
    return [h for a in ads if (h := to_listing(a, channel, house, AT, T_NOW, skip)) is not None], total, ads


def test_recorded_rent_page_parses():
    found, total, ads = homes(RENT)
    assert total == 22110 and len(ads) == 9 and len(found) == 8  # the project is left out
    first = found[0]
    assert first.id == "willhaben:1224488862" and first.source == "willhaben"
    assert (first.price, first.currency, first.pricePeriod, first.beds, first.m2, first.sqft) == (1671.29, "EUR", "month", 1.0, 51.0, 549)
    assert first.type == "flat" and first.tags == ["apartment"] and first.address == "1010 Wien, 01. Bezirk, Innere Stadt"
    assert first.url.startswith("https://www.willhaben.at/iad/immobilien/d/mietwohnungen/wien/wien-1010-innere-stadt/")
    assert first.photo.startswith("https://cache.willhaben.at/mmo/") and first.daysOnMarket == 0
    assert first.extra["placement"] == "exact" and first.extra["rooms"] == 2
    room = next(h for h in found if h.tags == ["roomShare"])
    assert room.type is None and room.beds is None and room.status == "Room in a shared flat" and room.price == 750
    assert all(abs(h.lat - 48.2) < 0.02 and abs(h.lon - 16.37) < 0.02 for h in found)


def test_vienna_stand_in_and_attics_are_left_out():
    found, total, ads = homes(BUY, "buy")
    assert total == 44657 and len(ads) == 8
    kept = {h.id for h in found}
    assert "willhaben:1255199612" not in kept and "willhaben:882690095" not in kept  # 1100 and 1140 placed at the cathedral
    assert "willhaben:950975946" not in kept  # "Sonstige"
    assert len(found) == 5 and all(h.pricePeriod is None for h in found)
    assert next(h for h in found if h.id == "willhaben:2107702538").status == "Price on request"


def test_houses_page_stand_ins_and_approximate_points():
    found, total, ads = homes(HOUSES, "buy", house=True)
    assert total == 16535
    assert "48.208355,16.372503" in stand_ins(ads)  # a Donaustadt and a Simmering house at one point
    assert all(h.type == "house" and h.tags == ["house"] for h in found)
    assert {h.extra["placement"] for h in found} == {"exact", "approximate"}


def test_helpers():
    assert placement("48.208355,16.372503") == "exact" and placement("48.22783660888672,16.33757209777832") == "approximate"
    assert address({"POSTCODE": "8010", "LOCATION": "Graz, Innere Stadt"}) == "8010 Graz, Innere Stadt"
    assert address({}) is None
    lat, lon = centre(RING)
    assert abs(lat - 48.225) < 1e-6 and abs(lon - 16.375) < 1e-6 and 3.0 < reach(RING) < 3.5
    # one advert alone at the Vienna point, outside the first district, is dropped too
    alone = adverts(page([ad(1, *VIENNA)])[1])[0][0]
    assert to_listing(alone, "rent", False, AT, T_NOW) is None
    townhouse = adverts(page([ad(2, PROPERTY_TYPE="Reihenhaus")])[1])[0][0]
    assert to_listing(townhouse, "buy", True, AT, T_NOW).type == "townhouse"
    no_page = adverts(page([ad(3, SEO_URL="https://evil.example/")])[1])[0][0]
    assert to_listing(no_page, "rent", False, AT, T_NOW) is None


def test_url_is_nearest_first_from_the_middle_with_no_filters():
    a = adapter(Answers())
    url = a.build_url("rent", "flats", RING, 2)
    assert url == "https://www.willhaben.at/iad/immobilien/mietwohnungen/mietwohnung-angebote?sort=2&lat=48.225&lon=16.375&rows=100&page=2"
    assert "haus-kaufen/haus-angebote" in a.build_url("buy", "houses", RING)
    assert "PRICE" not in url and "ESTATE_SIZE" not in url


async def test_a_full_page_near_the_middle_asks_for_a_second_then_houses():
    rows = replace(S, willhaben_rows=2)
    full = page([ad(1, dist=0.1), ad(2, dist=0.2)], total=500)
    second = page([ad(3, dist=0.3), ad(4, dist=0.4)], total=500)
    houses = page([ad(5, dist=0.5, PROPERTY_TYPE="Einfamilienhaus")], total=40)
    answers, slept = Answers(full, second, houses), []
    found, capped = await adapter(answers, rows, slept).search("rent", RING, BBOX, Filters(), AT)
    assert [h.id for h in found] == [f"willhaben:{1000 + n}" for n in (1, 2, 3, 4, 5)] and capped
    assert ["page=2" in u for u in answers.asked] == [False, True, False] and "haus-mieten" in answers.asked[2]
    assert slept == [4.0, 4.0]
    assert found[-1].type == "house"


async def test_a_page_past_the_corner_stops_and_homes_outside_are_dropped():
    rows = replace(S, willhaben_rows=2)
    answers = Answers(page([ad(1), ad(2, lat=48.30, dist=9.0)], total=500))
    found, capped = await adapter(answers, rows).search("buy", RING, BBOX, Filters(type="flats"), AT)
    assert [h.id for h in found] == ["willhaben:1001"] and not capped and len(answers.asked) == 1


async def test_houses_only_asks_once():
    answers = Answers(page([ad(1, PROPERTY_TYPE="Villa")]))
    found, capped = await adapter(answers).search("buy", RING, BBOX, Filters(type="houses"), AT)
    assert len(answers.asked) == 1 and "haus-kaufen" in answers.asked[0] and found[0].type == "house" and not capped


async def test_recorded_page_makes_a_lookup():
    answers = Answers((200, fixture_text(RENT)), page([]))
    found, capped = await adapter(answers).search("rent", RING, BBOX, Filters(), AT)
    assert len(found) == 8 and not capped  # 9 adverts of 22,110: a short page ends it


@pytest.mark.parametrize(
    "reply,error",
    [((403, "<html>Access denied</html>"), Blocked), ((429, ""), Blocked), ((200, "<html><title>Einen Moment…</title></html>"), Blocked),
     ((404, "<html>Nicht gefunden</html>"), SourceError), ((502, ""), SourceError),
     ((200, '<script id="__NEXT_DATA__">{not json</script>'), SourceError), ((200, '<script id="__NEXT_DATA__">{}</script>'), SourceError)],
)
async def test_refusals_and_failures(reply, error):
    with pytest.raises(error):
        await adapter(Answers(reply)).search("rent", RING, BBOX, Filters(), AT)


def test_refused_is_a_403_429_or_a_page_without_results():
    assert WillhabenAdapter.refused(403, "") and WillhabenAdapter.refused(429, "")
    assert WillhabenAdapter.refused(200, "<html>check</html>")
    assert not WillhabenAdapter.refused(200, fixture_text(RENT))
    assert not WillhabenAdapter.refused(404, "<html>Nicht gefunden</html>")


def test_region_settings_and_catalogue():
    assert AT.adapters == ["willhaben"] and AT.currency == "EUR"
    assert AT.adapters_for("rent") == ["willhaben"] and AT.adapters_for("buy") == ["willhaben"]
    assert (S.budget("willhaben"), S.pace("willhaben"), S.willhaben_max_pages, S.willhaben_rows) == ((150, "day"), 4.0, 2, 100)
    assert S.transports_willhaben == ("direct", "proxyempire") and WillhabenAdapter.country == "at"
    for f in ("objectType", "minM2", "maxM2", "roomShare", "maxDays"):
        assert "willhaben" in CATALOGUE[f].sources and not CATALOGUE[f].up.get("willhaben")


async def test_a_lookup_in_vienna():
    clock = FakeClock()
    pages = Answers(page([ad(1), ad(2, PRICE="900", **{"PRICE/AMOUNT": "900.0"})]), page([]))
    wh = WillhabenAdapter(httpx.AsyncClient(), S, fetch=pages, sleep=clock.sleep, rng=lambda a, b: 0.0, clock=lambda: T_NOW)
    deps = make_deps([wh], clock=clock)
    req = SearchRequest(region="at", channel="rent", polygon=box(*BBOX), filters=Filters(maxPrice=1000))
    answer = await lookup(req, "s", "1.1.1.1", deps)
    assert answer.source == "willhaben" and [h.id for h in answer.listings] == ["willhaben:1002"]
    assert answer.attribution.text == "Listings via willhaben"


async def test_probe_willhaben(tmp_path, capsys, monkeypatch):
    async def fake_get(self, url, country, body=None, headers=None):
        assert country == "at" and "sort=2" in url
        return transport.Page(200, page([ad(1)] if "wohnung" in url else [])[1], self.name, 10)

    monkeypatch.setattr(transport.Direct, "get", fake_get)

    async def sleep(s):
        pass

    args = cli._parser().parse_args(["probe", "willhaben", "--save", str(tmp_path)])
    assert await cli.probe(args, sleep=sleep) == 0
    out = capsys.readouterr().out
    assert "buy: 1 homes" in out and "rent: 1 homes" in out and "fetched via direct" in out
