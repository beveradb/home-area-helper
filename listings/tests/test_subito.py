"""Subito: the recorded pages, pins and their placement, kinds of home, the radius, refusals, the probe and the region.

The fixtures are Subito's radius search pages of 2026-12-10, 3 km round 45.465, 9.19 (central Milan; the probe's
box 9.165 to 9.215, 45.445 to 45.485), cut to the embedded search state and, in it, to a few adverts and the
fields read here (no descriptions, advertisers' names or shops):

- `subito_rent_milan.html`: flats to rent (885 in the circle); two adverts without a pin, two pinned outside
  the box, one at a rough zoom (13), one with an address from a private landlord.
- `subito_buy_milan.html`: flats for sale (870); one without a pin, two outside the box, agency pins at zoom 8 and 10.
- `subito_houses_buy_milan.html`: houses for sale (11, the whole circle); a new build with a garage, one with no
  price, two without a pin.
"""

import json
from dataclasses import replace

import httpx
import pytest

from conftest import fixture_text
from fakes import FakeClock, box, make_deps
from hah_listings import cli, transport
from hah_listings.adapters.base import Blocked, SourceError
from hah_listings.adapters.subito import (SubitoAdapter, address, adverts, centre, days_listed, photo, placement, point,
                                          radius_m, to_listing)
from hah_listings.catalogue import CATALOGUE
from hah_listings.config import REGIONS, Settings
from hah_listings.geo import cell_bbox, cell_ring
from hah_listings.models import Filters, SearchRequest
from hah_listings.service import lookup

S = Settings()
IT = REGIONS["it"]
MILAN_CELL = (183, 909)  # 9.15, 45.45 to 9.20, 45.50
RING, BBOX = cell_ring(MILAN_CELL, S), cell_bbox(MILAN_CELL, S)
PROBE_BOX = [(9.165, 45.445), (9.215, 45.445), (9.215, 45.485), (9.165, 45.485), (9.165, 45.445)]
T_NOW = 1_796_932_800.0  # 2026-12-10 20:00 UTC
RENT, BUY, HOUSES = "subito_rent_milan.html", "subito_buy_milan.html", "subito_houses_buy_milan.html"


class Answers:
    def __init__(self, *answers):
        self.answers = list(answers)
        self.asked: list[str] = []

    async def __call__(self, url, body, headers):
        self.asked.append(url)
        return self.answers.pop(0)


def adapter(fetch, s=S, slept=None) -> SubitoAdapter:
    async def sleep(seconds):
        (slept if slept is not None else []).append(seconds)

    return SubitoAdapter(httpx.AsyncClient(), s, fetch=fetch, sleep=sleep, rng=lambda a, b: 0.0, clock=lambda: T_NOW)


def ad(n, lat=45.47, lon=9.17, zoom="16", price="1200", **features):
    """One advert as the page has it."""
    f = {"/price": price, "/room": "3", "/size": "70", "/bathrooms": "1", **features}
    return {
        "kind": "AdItem", "urn": f"id:ad:00000000-0000-0000-0000-{n:012d}:list:{660000000 + n}", "subject": f"Trilocale {n}",
        "date": "2026-12-07 10:00:00",
        "images": [{"cdnBaseUrl": f"https://images.sbito.it/api/v1/sbt-ads-images-pro/images/ab/abcdef01-2345-6789-abcd-{n:012d}"}],
        "features": {k: {"uri": k, "values": [{"key": v, "value": v}]} for k, v in f.items() if v is not None},
        "advertiser": {"company": True, "type": 1},
        "geo": {"town": {"value": "Milano"}, "city": {"shortName": "MI"},
                **({"map": {"latitude": str(lat), "longitude": str(lon), "zoom": zoom}} if lat is not None else {})},
        "urls": {"default": f"https://www.subito.it/appartamenti/trilocale-{n}-milano-{660000000 + n}.htm"},
    }


def page(ads, total=None):
    data = {"props": {"pageProps": {"initialState": {"search": {"radiusSearch": {"radiusMeters": 3000}},
                                                     "items": {"total": len(ads) if total is None else total, "originalList": ads}}}}}
    return 200, f'<html><script id="__NEXT_DATA__" type="application/json">{json.dumps(data)}</script></html>'


def homes(name, channel="rent", house=False):
    ads, total = adverts(fixture_text(name))
    return [h for a in ads if (h := to_listing(a, channel, house, IT, T_NOW)) is not None], total, ads


def test_recorded_rent_page_parses():
    found, total, ads = homes(RENT)
    assert total == 885 and len(ads) == 10 and len(found) == 8  # two adverts show only the comune
    first = found[0]
    assert first.id == "subito:671453791" and first.source == "subito"
    assert (first.price, first.currency, first.pricePeriod, first.beds, first.baths, first.m2, first.sqft) == (1500, "EUR", "month", 1.0, 1.0, 60.0, 646)
    assert first.type == "flat" and first.tags == ["ac", "apartment"] and first.address == "Milano (MI)"
    assert first.url == "https://www.subito.it/appartamenti/appartamento-milano-cod-rif-piranesiarg-milano-671453791.htm"
    assert first.photo.startswith("https://images.sbito.it/api/v1/sbt-ads-images-pro/images/") and first.photo.endswith("?rule=large-fixed-card-1x-auto")
    assert first.daysOnMarket == 0 and first.extra["placement"] == "exact" and first.extra["rooms"] == 2
    private = next(h for h in found if h.id == "subito:659482121")
    assert private.address == "Via Federico Confalonieri, 20124 Milano MI" and private.extra["privateSeller"] is True and private.beds == 0
    assert next(h for h in found if h.id == "subito:667042090").extra["placement"] == "approximate"  # zoom 13
    parked = next(h for h in found if h.id == "subito:671385192")
    assert parked.tags == ["apartment", "garage", "parking"]
    assert all(abs(h.lat - 45.465) < 0.03 and abs(h.lon - 9.19) < 0.04 for h in found)


def test_sale_and_houses_pages():
    found, total, _ = homes(BUY, "buy")
    assert total == 870 and len(found) == 8 and all(h.pricePeriod is None and h.type == "flat" for h in found)
    assert {h.extra["placement"] for h in found} == {"exact", "approximate"}
    houses, total, ads = homes(HOUSES, "buy", house=True)
    assert total == 11 and len(ads) == 6 and len(houses) == 4
    assert all(h.type == "house" and "house" in h.tags for h in houses)
    new = next(h for h in houses if h.id == "subito:670505740")
    assert new.tags == ["garage", "house", "newHome", "parking"] and new.daysOnMarket == 8
    unpriced = next(h for h in houses if h.id == "subito:662844978")
    assert unpriced.price is None and unpriced.status == "Price on request"


def test_helpers():
    lat, lon = centre(RING)
    assert abs(lat - 45.475) < 1e-6 and abs(lon - 9.175) < 1e-6
    assert radius_m(RING) == 3400  # 3.36 km to a corner, rounded up
    assert radius_m(PROBE_BOX) == 3000
    one = adverts(page([ad(1)])[1])[0][0]
    assert point(one) == (45.47, 9.17) and placement(one) == "exact" and address(one) == "Milano (MI)"
    assert days_listed(one, T_NOW) == 3 and photo(one).startswith("https://images.sbito.it/")
    rough = adverts(page([ad(2, zoom="10")])[1])[0][0]
    assert placement(rough) == "approximate"
    assert point(adverts(page([ad(3, lat=None)])[1])[0][0]) is None
    assert to_listing(adverts(page([ad(4, lat=0, lon=0)])[1])[0][0], "rent", False, IT, T_NOW) is None
    elsewhere = ad(5)
    elsewhere["urls"]["default"] = "https://evil.example/x.htm"
    assert to_listing(elsewhere, "rent", False, IT, T_NOW) is None
    odd_photo = ad(6)
    odd_photo["images"] = [{"cdnBaseUrl": "https://evil.example/a.jpg"}]
    assert to_listing(odd_photo, "rent", False, IT, T_NOW).photo is None
    assert to_listing(ad(7), "buy", True, IT, T_NOW).type == "house"
    terrace = ad(8)
    terrace["subject"] = "Villetta a schiera con giardino"
    assert to_listing(terrace, "buy", True, IT, T_NOW).type == "townhouse"
    bikes = to_listing(ad(9, **{"/parking": "4"}), "rent", False, IT, T_NOW)
    assert "parking" not in bikes.tags


def test_url_is_a_circle_round_the_middle_with_no_filters_or_paging():
    a = adapter(Answers())
    url = a.build_url("rent", "flats", RING)
    assert url == "https://www.subito.it/annunci-locali/affitto/appartamenti/?rad=3400&lat=45.475&lon=9.175"
    assert a.build_url("buy", "houses", RING).startswith("https://www.subito.it/annunci-locali/vendita/ville-singole-e-a-schiera/?")
    assert "o=" not in url.split("?")[1].replace("lon=", "") and "ps=" not in url and "pe=" not in url


async def test_flats_then_houses_paced_and_homes_outside_dropped():
    flats = page([ad(1), ad(2, lat=45.60)], total=500)  # the second is outside the cell
    houses = page([ad(3, lat=45.48, lon=9.18)], total=1)
    answers, slept = Answers(flats, houses), []
    found, capped = await adapter(answers, S, slept).search("rent", RING, BBOX, Filters(), IT)
    assert [h.id for h in found] == ["subito:660000001", "subito:660000003"] and capped
    assert "appartamenti" in answers.asked[0] and "ville-singole-e-a-schiera" in answers.asked[1]
    assert slept == [4.0] and found[-1].type == "house"


async def test_one_kind_asks_once_and_a_whole_circle_is_not_capped():
    answers = Answers(page([ad(1)]))
    found, capped = await adapter(answers).search("buy", RING, BBOX, Filters(type="houses"), IT)
    assert len(answers.asked) == 1 and "vendita/ville-singole-e-a-schiera" in answers.asked[0] and not capped
    answers = Answers(page([ad(1)]))
    await adapter(answers).search("rent", RING, BBOX, Filters(type="flats"), IT)
    assert len(answers.asked) == 1 and "affitto/appartamenti" in answers.asked[0]


async def test_recorded_page_makes_a_lookup():
    answers = Answers((200, fixture_text(RENT)), page([]))
    found, capped = await adapter(answers).search("rent", PROBE_BOX, BBOX, Filters(), IT)
    assert len(found) == 6 and capped  # 8 with a pin, 6 of them inside the box; 885 in the circle


@pytest.mark.parametrize(
    "reply,error",
    [((403, "<html>captcha-delivery</html>"), Blocked), ((429, ""), Blocked), ((200, "<html><title>subito.it</title></html>"), Blocked),
     ((404, "<html>Pagina non trovata</html>"), SourceError), ((502, ""), SourceError),
     ((200, '<script id="__NEXT_DATA__">{not json</script>'), SourceError), ((200, '<script id="__NEXT_DATA__">{}</script>'), SourceError)],
)
async def test_refusals_and_failures(reply, error):
    with pytest.raises(error):
        await adapter(Answers(reply)).search("rent", RING, BBOX, Filters(), IT)


def test_refused_is_a_403_429_or_a_page_without_results():
    assert SubitoAdapter.refused(403, "") and SubitoAdapter.refused(429, "")
    assert SubitoAdapter.refused(200, "<html>check</html>")
    assert not SubitoAdapter.refused(200, fixture_text(RENT))
    assert not SubitoAdapter.refused(404, "<html>Pagina non trovata</html>")


def test_region_settings_and_catalogue():
    assert IT.adapters == ["subito"] and IT.currency == "EUR"
    assert IT.adapters_for("rent") == ["subito"] and IT.adapters_for("buy") == ["subito"]
    assert (S.budget("subito"), S.pace("subito")) == ((150, "day"), 4.0)
    assert S.transports_subito == ("direct", "proxyempire") and SubitoAdapter.country == "it"
    for f in ("objectType", "minBaths", "minM2", "maxM2", "maxDays", "parking", "garage", "ac", "newHome"):
        assert "subito" in CATALOGUE[f].sources and not CATALOGUE[f].up.get("subito")


async def test_a_lookup_in_milan():
    clock = FakeClock()
    pages = Answers(page([ad(1), ad(2, price="900")]), page([]))
    sb = SubitoAdapter(httpx.AsyncClient(), S, fetch=pages, sleep=clock.sleep, rng=lambda a, b: 0.0, clock=lambda: T_NOW)
    deps = make_deps([sb], clock=clock)
    req = SearchRequest(region="it", channel="rent", polygon=box(*BBOX), filters=Filters(maxPrice=1000))
    answer = await lookup(req, "s", "1.1.1.1", deps)
    assert answer.source == "subito" and [h.id for h in answer.listings] == ["subito:660000002"]
    assert answer.attribution.text == "Listings via Subito"


async def test_probe_subito(tmp_path, capsys, monkeypatch):
    async def fake_get(self, url, country, body=None, headers=None):
        assert country == "it" and "rad=" in url and "lat=45.465" in url
        return transport.Page(200, page([ad(1, lat=45.46, lon=9.19)] if "appartamenti" in url else [])[1], self.name, 10)

    monkeypatch.setattr(transport.Direct, "get", fake_get)

    async def sleep(s):
        pass

    args = cli._parser().parse_args(["probe", "subito", "--save", str(tmp_path)])
    assert await cli.probe(args, sleep=sleep) == 0
    out = capsys.readouterr().out
    assert "buy: 1 homes" in out and "rent: 1 homes" in out and "fetched via direct" in out
