"""Daft: the recorded answers, the circle round the cell, prices and blocks of flats, pages, refusals, the region.

The fixtures are Daft's answers of 2026-12-08 for a circle round one grid cell of central Dublin
(-6.30 to -6.25, 53.30 to 53.35), cut to the fields read here with one photo each and no sellers;
the rent answer has one block of flats to let ("Private Rental Sector") from a wider search added.
"""

import json

import httpx
import pytest

from conftest import fixture_json, fixture_text
from fakes import FakeClock, box, make_deps
from hah_listings import cli, transport
from hah_listings.adapters.base import Blocked, SourceError
from hah_listings.adapters.daft import SEARCH, DaftAdapter, counts, kind, middle_and_reach, price, results, to_listing
from hah_listings.app import build_adapters
from hah_listings.catalogue import CATALOGUE
from hah_listings.config import REGIONS, Settings
from hah_listings.geo import cell_bbox, cell_ring
from hah_listings.models import Filters, SearchRequest
from hah_listings.service import lookup

S = Settings()
IE = REGIONS["ie"]
CELL = (-126, 1066)  # -6.30, 53.30 to -6.25, 53.35: central Dublin
RING, BBOX = cell_ring(CELL, S), cell_bbox(CELL, S)
NOW = 1_796_900_000.0  # 2026-12-10


class Answers:
    """Daft as a list of answers: (status, text). Records what was asked."""

    def __init__(self, *answers):
        self.answers = list(answers)
        self.asked: list[tuple[str, dict | None, dict | None]] = []

    async def __call__(self, url, body, headers):
        self.asked.append((url, json.loads(body) if body else None, headers))
        a = self.answers.pop(0)
        if isinstance(a, Exception):
            raise a
        return a


def adapter(fetch, s=S, slept=None) -> DaftAdapter:
    async def sleep(seconds):
        (slept if slept is not None else []).append(seconds)

    return DaftAdapter(httpx.AsyncClient(), s, fetch=fetch, clock=lambda: NOW, sleep=sleep, rng=lambda a, b: 0.0)


def item(n: int, channel: str = "rent", **kw) -> dict:
    return {"listing": {
        "id": 1000 + n, "title": f"{n} Francis Street, Dublin 8", "category": "Rent" if channel == "rent" else "Buy",
        "price": "€1,900 per month" if channel == "rent" else "€450,000", "numBedrooms": "2 Bed", "numBathrooms": "1 Bath",
        "propertyType": "Apartment", "point": {"type": "Point", "coordinates": [-6.27, 53.33 + n * 1e-5]},
        "seoFriendlyPath": f"/for-rent/{n}-francis-street/{1000 + n}", "publishDate": (NOW - 3 * 86400) * 1000, **kw,
    }}


def answer(items, total=None) -> tuple[int, str]:
    return 200, json.dumps({"listings": items, "paging": {"totalResults": len(items) if total is None else total}})


# The recorded answers


def test_recorded_answers_parse():
    found, total = results(fixture_json("daft_sale_dublin.json"))
    assert len(found) == 15 and total == 624
    homes, capped = adapter(Answers()).parse("buy", fixture_text("daft_sale_dublin.json"), IE)
    assert len(homes) == 15 and capped
    first = homes[0]
    assert first.id == "daft:6739737" and first.url == "https://www.daft.ie/for-sale/apartment-9-shelbourne-park-mews-grand-canal-dock-dublin-4/6739737"
    assert (first.price, first.currency, first.pricePeriod, first.beds, first.baths, first.type) == (450000, "EUR", None, 2, 1, "flat")
    assert first.photo.startswith("https://media.daft.ie/") and first.tags == ["apartment"] and first.daysOnMarket >= 0
    assert all(h.source == "daft" and h.currency == "EUR" for h in homes if h.price)
    new = [h for h in homes if h.tags and "newHome" in h.tags]
    assert len(new) == 1 and new[0].price is None and new[0].status == "Price on application"


def test_recorded_rent_answer_and_a_block_of_flats():
    homes, _ = adapter(Answers()).parse("rent", fixture_text("daft_rent_dublin.json"), IE)
    assert len(homes) == 15  # two of the seventeen have no point
    assert all(h.pricePeriod == "month" for h in homes if h.price)
    block = next(h for h in homes if h.id == "daft:6117164")
    assert block.price == 2395 and block.beds is None
    assert block.units.model_dump() == {"minPrice": 2395, "maxPrice": 3395, "minBeds": 1, "maxBeds": 2}
    assert block.extra["rentalSector"] is True and block.extra["unitTypes"] == 3


# One home


@pytest.mark.parametrize(
    "text, want",
    [("€349,000", (349000, None)), ("From €2,395 per month", (2395, "month")), ("€305 per week", (305, "week")),
     ("Price on Application", (None, None)), ("AMV: €1,250,000", (1250000, None)), (None, (None, None))],
)
def test_prices(text, want):
    assert price(text) == want


@pytest.mark.parametrize("text, want", [("2 Bed", [2]), ("1, 2 & 3 bed", [1, 2, 3]), ("Studio", [0]), ("", []), (None, [])])
def test_counts(text, want):
    assert counts(text) == want


@pytest.mark.parametrize(
    "words, want",
    [("Apartment", ("flat", "apartment")), ("Studio", ("flat", "apartment")), ("Semi-D", ("house", "house")),
     ("End of Terrace", ("townhouse", "house")), ("Bungalow", ("house", "house")), ("Site", ("land", None)),
     ("Private Rental Sector", ("other", None)), (None, (None, None))],
)
def test_kinds(words, want):
    assert kind(words) == want


def test_homes_we_leave_out():
    assert to_listing(item(1)["listing"], "buy", IE, NOW) is None  # another channel
    assert to_listing(item(1, point=None)["listing"], "rent", IE, NOW) is None
    assert to_listing(item(1, seoFriendlyPath="https://evil.example/x")["listing"], "rent", IE, NOW) is None
    weekly = to_listing(item(1, price="€300 per week")["listing"], "rent", IE, NOW)
    assert (weekly.price, weekly.pricePeriod) == (300, "week")
    unsaid = to_listing(item(1, price="€1,900")["listing"], "rent", IE, NOW)  # a rent with no period isn't compared
    assert unsaid.price is None and unsaid.daysOnMarket == 3


# The question


def test_middle_and_reach():
    lat, lon, reach = middle_and_reach(RING)
    assert (round(lat, 3), round(lon, 3)) == (53.325, -6.275) and reach == 3300  # metres to the farthest corner


def test_question_carries_the_circle_and_the_filters():
    q = adapter(Answers()).question("buy", RING, Filters(minPrice=300000, maxPrice=600000, minBeds=2, type="houses"), page=2)
    assert q["section"] == "residential-for-sale" and q["sort"] == "distance"
    assert q["geoFilter"] == {"geoSearchType": "POINT_AND_RADIUS", "lat": 53.325, "lon": -6.275, "rad": 3300}
    assert q["paging"] == {"from": "50", "pageSize": "50"}
    assert {"name": "propertyType", "values": ["houses"]} in q["filters"]
    assert q["ranges"] == [{"name": "salePrice", "from": "300000", "to": "600000"}, {"name": "numBeds", "from": "2", "to": ""}]
    rent = adapter(Answers()).question("rent", RING, Filters(maxPrice=2000))
    assert rent["section"] == "residential-to-rent" and rent["ranges"] == [{"name": "rentalPrice", "from": "", "to": "2000"}]
    assert "ranges" not in adapter(Answers()).question("rent", RING, Filters())


# Pages, the ring, refusals


async def test_one_full_page_asks_for_a_second_paced_and_no_more():
    pages = Answers(answer([item(i) for i in range(50)], total=300), answer([item(i) for i in range(50, 100)], total=300))
    slept: list[float] = []
    homes, capped = await adapter(pages, slept=slept).search("rent", RING, BBOX, Filters(), IE)
    assert len(pages.asked) == 2 and slept == [S.pace_daft_s] and len(homes) == 100 and capped
    assert pages.asked[0][0] == SEARCH and pages.asked[1][1]["paging"]["from"] == "50"


async def test_a_short_page_is_the_last_and_homes_outside_the_ring_are_dropped():
    outside = item(99)
    outside["listing"]["point"]["coordinates"] = [-6.20, 53.33]
    pages = Answers(answer([item(1), item(2), outside]))
    homes, capped = await adapter(pages).search("rent", RING, BBOX, Filters(), IE)
    assert [h.id for h in homes] == ["daft:1001", "daft:1002"] and not capped and len(pages.asked) == 1


@pytest.mark.parametrize(
    "reply, error",
    [((403, "<html>Service Unavailable | Daft</html>"), Blocked), ((429, "slow"), Blocked), ((200, "<!doctype html><html>"), Blocked),
     ((500, "{}"), SourceError), ((200, "{\"nope\": 1}"), SourceError), ((200, "not json"), Blocked)],
)
async def test_refusals_and_failures(reply, error):
    with pytest.raises(error):
        await adapter(Answers(reply)).search("rent", RING, BBOX, Filters(), IE)


def test_refused_is_a_403_a_429_or_a_page():
    assert DaftAdapter.refused(403, "{}") and DaftAdapter.refused(429, "") and DaftAdapter.refused(200, "  <html>")
    assert not DaftAdapter.refused(200, '{"listings": []}') and not DaftAdapter.refused(500, "<html>")


async def test_the_chain_posts_the_question_through_its_transports(monkeypatch):
    sent = []

    async def fake_get(self, url, country, body=None, headers=None):
        sent.append((self.name, url, country, json.loads(body)))
        return transport.Page(200, answer([item(1)])[1], self.name, 10)

    monkeypatch.setattr(transport.Direct, "get", fake_get)
    a = DaftAdapter(httpx.AsyncClient(), S, clock=lambda: NOW)
    assert [t.name for t in a.chain.transports] == ["direct"]  # no proxy configured here
    homes, _ = await a.search("rent", RING, BBOX, Filters(), IE)
    assert len(homes) == 1 and a.last_via == "direct"
    assert sent[0][:3] == ("direct", SEARCH, "ie") and sent[0][3]["section"] == "residential-to-rent"
    assert a.chain.transports[0].headers["brand"] == "daft" and a.chain.transports[0].impersonate == "chrome"
    await a.aclose()


# The region, the settings and the service


def test_region_settings_and_catalogue():
    assert IE.adapters == ["daft", "propertypal"] and IE.currency == "EUR" and IE.adapters_for("rent") == ["daft", "propertypal"]
    assert (S.budget("daft"), S.pace("daft"), S.daft_max_pages) == ((150, "day"), 4.0, 2)
    assert S.transports_daft == ("direct", "proxyempire")
    for f in ("objectType", "minM2", "maxM2", "minBaths", "maxDays", "newHome"):
        assert "daft" in CATALOGUE[f].sources and "daft" not in CATALOGUE[f].up


async def test_a_lookup_in_dublin_is_cached_and_counted_against_the_budget():
    clock = FakeClock(NOW)
    pages = Answers(answer([item(1), item(2)]))
    a = DaftAdapter(httpx.AsyncClient(), S, fetch=pages, clock=clock, sleep=clock.sleep, rng=lambda a, b: 0.0)
    deps = make_deps([a], clock=clock)
    req = SearchRequest(region="ie", channel="rent", polygon=box(*BBOX))
    first = await lookup(req, "s1", "1.2.3.4", deps)
    assert first.source == "daft" and len(first.listings) == 2 and not first.cached
    again = await lookup(req, "s2", "5.6.7.8", deps)
    assert again.cached and len(pages.asked) == 1
    assert deps.store.get("budget:daft", "2026-12-10") == 1


async def test_a_spent_budget_is_the_usual_unavailable():
    from hah_listings.service import Unavailable

    clock = FakeClock(NOW)
    pages = Answers()
    a = DaftAdapter(httpx.AsyncClient(), S, fetch=pages, clock=clock, sleep=clock.sleep, rng=lambda a, b: 0.0)
    deps = make_deps([a], clock=clock, budget_daft=0)
    with pytest.raises(Unavailable):
        await lookup(SearchRequest(region="ie", channel="rent", polygon=box(*BBOX)), "s1", "1.2.3.4", deps)
    assert pages.asked == []


def test_build_adapters_makes_daft():
    async def go():
        async with httpx.AsyncClient() as client:
            return build_adapters(client, S, {"ie": IE})

    import asyncio

    assert list(asyncio.run(go())) == ["daft", "propertypal"]


async def test_probe_daft(tmp_path, capsys, monkeypatch):
    async def fake_get(self, url, country, body=None, headers=None):
        return transport.Page(200, answer([item(1)])[1], self.name, 10)

    monkeypatch.setattr(transport.Direct, "get", fake_get)
    slept: list[float] = []

    async def sleep(s):
        slept.append(s)

    args = cli._parser().parse_args(["probe", "daft", "--save", str(tmp_path)])
    assert await cli.probe(args, sleep=sleep) == 0
    out = capsys.readouterr().out
    assert "buy: 0 homes" in out and "rent: 1 homes" in out and "fetched via direct" in out
    assert sorted(p.name for p in tmp_path.iterdir()) == ["daft_rent_1.json", "daft_sale_1.json"]
