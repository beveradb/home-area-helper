"""Fotocasa: the recorded pages, the area code, placement, pages, kinds of home, refusals, the probe and the region.

The fixtures are Fotocasa's search pages of 2026-12-08, cut to the embedded search state and, in it, to
the fields read here with one photo each (no descriptions, agencies or phone numbers):

- `fotocasa_rent_madrid_p1.html`, `_p2.html`, `fotocasa_sale_madrid.html`: one grid cell of central Madrid
  (-3.70 to -3.65, 40.40 to 40.45), 2,788 rentals and 4,519 homes for sale in it. Page 1 also keeps the
  older list (`realEstates`) the page still carries beside `resultsV2`.
- `fotocasa_sale_houses_pozuelo.html`: houses only (`todas-las-casas`), -3.85 to -3.80, 40.45 to 40.50.
- `fotocasa_rent_empty.html`: a cell near Soria with no rentals (-2.60 to -2.55, 41.60 to 41.65).
"""

import json
import re
from dataclasses import replace

import httpx
import pytest

from conftest import fixture_text
from fakes import FakeClock, box, make_deps
from hah_listings import cli, transport
from hah_listings.adapters.base import Blocked, SourceError
from hah_listings.adapters.fotocasa import ORIGIN, FotocasaAdapter, address, results, search_area, to_listing
from hah_listings.catalogue import CATALOGUE
from hah_listings.config import REGIONS, Settings
from hah_listings.geo import cell_bbox, cell_ring
from hah_listings.models import Filters, SearchRequest
from hah_listings.service import lookup

S = Settings()
ES = REGIONS["es"]
MADRID = (-74, 808)  # -3.70, 40.40 to -3.65, 40.45
RING, BBOX = cell_ring(MADRID, S), cell_bbox(MADRID, S)
T_NOW = 1_796_731_200.0  # 2026-12-08 12:00 UTC
RENT_P1 = "fotocasa_rent_madrid_p1.html"


class Answers:
    def __init__(self, *answers):
        self.answers = list(answers)
        self.asked: list[str] = []

    async def __call__(self, url, body, headers):
        self.asked.append(url)
        return self.answers.pop(0)


def adapter(fetch, s=S, slept=None) -> FotocasaAdapter:
    async def sleep(seconds):
        (slept if slept is not None else []).append(seconds)

    return FotocasaAdapter(httpx.AsyncClient(), s, fetch=fetch, sleep=sleep, rng=lambda a, b: 0.0, clock=lambda: T_NOW)


def home(n, channel="rent", **kw):
    """One home as `resultsV2.items` has it."""
    item = {
        "id": 1000 + n, "subtypeId": 1, "transactionTypeId": 3 if channel == "rent" else 1, "rawPrice": 1500, "periodicityId": 3,
        "detail": {"es-ES": f"/es/alquiler/vivienda/madrid-capital/ascensor/{1000 + n}/d"},
        "address": {"coordinates": {"lat": 40.42 + n * 1e-5, "lng": -3.68}, "visibilityMode": 2, "street": {"name": "Calle de Ayala", "number": 0},
                    "neighborhood": "Goya", "zipCode": "28001", "locality": "Madrid"},
        "features": [{"key": "rooms", "value": 2}, {"key": "bathrooms", "value": 1}, {"key": "surface", "value": 70}],
        "multimedia": [{"type": "image", "src": "https://static.fotocasa.es/images/ads/17bf7b1a-bad5-4725-b6f7-27d9fc15e71b?rule=original"}],
        "publicationDate": "2026-12-01T10:00:00.000",
    }
    item.update(kw)
    return item


def page(items, count=None):
    state = {"initialSearch": {"result": {"count": len(items) if count is None else count, "resultsV2": {"items": items}}}}
    return 200, f'<html><body><script type="application/json" id="__initial_props__">{json.dumps(state)}</script></body></html>'


def test_search_area_matches_the_sites_own_codes():
    # the research's vectors (docs/research/2026-12-08-countries/es-impl.md); the first was confirmed on the site
    assert search_area([(-3.71, 40.43), (-3.69, 40.43), (-3.69, 40.415), (-3.71, 40.415), (-3.71, 40.43)]) == "-xin50iujBwrq0HkippEvum0H8-rpE"
    assert search_area([(-0.01, 39.99), (0.02, 40.0), (0.0, 40.03), (-0.01, 39.99)]) == "v2-pmqqjdw47we3k71vB4tv1vB"
    palma = [(2.6402, 39.5667), (2.6611, 39.5598), (2.6689, 39.5743), (2.6523, 39.5852), (2.6377, 39.5791)]
    assert search_area(palma) == "ii8u0y9sgB4833O2s0vJhiztOu3tlIqlvnE"  # closed here when it isn't
    # the code the recorded page was fetched with: its ring, in the order it was drawn
    assert search_area([(-3.7, 40.45), (-3.65, 40.45), (-3.65, 40.4), (-3.7, 40.4), (-3.7, 40.45)]) == "nosmhjzujB44q2vB4n31vBngh2vBogh2vB"
    assert re.fullmatch(r"[A-Za-z0-9_\-]+", search_area(RING))


def test_recorded_rent_page_parses():
    found, total = results(fixture_text(RENT_P1))
    assert len(found) == 31 and total == 2788
    homes, capped = adapter(Answers()).parse("rent", fixture_text(RENT_P1), ES)
    assert len(homes) == 31 and capped
    assert all(h.type == "flat" and h.currency == "EUR" and h.pricePeriod == "month" for h in homes)
    w, s, e, n = BBOX
    assert all(w <= h.lon <= e and s <= h.lat <= n for h in homes)  # every home inside the drawn cell
    assert sorted({h.extra["placement"] for h in homes}) == ["area", "exact", "street"]
    h = homes[0]
    assert h.id == "fotocasa:191388493" and h.url == ORIGIN + "/es/alquiler/vivienda/madrid-capital/ascensor/191388493/d"
    assert (h.price, h.beds, h.baths, h.m2, h.sqft, h.tags) == (1250, 1, 1, 60, 646, ["apartment"])
    assert h.address == "Calle de Santa Elena, Ventas, 28017 Madrid" and h.extra["placement"] == "street" and h.extra["kind"] == "Piso"
    assert h.photo == "https://static.fotocasa.es/images/ads/17bf7b1a-bad5-4725-b6f7-27d9fc15e71b?rule=web_412x257"
    assert (h.daysOnMarket, h.extra["listedOn"]) == (25, "2026-11-13")
    exact = next(x for x in homes if x.extra["placement"] == "exact")
    assert exact.address == "Calle del General Díaz Porlier, 33, Goya, 28001 Madrid"
    # the page's rentals are none of them for sale
    assert adapter(Answers()).parse("buy", fixture_text(RENT_P1), ES) == ([], True)


def test_the_older_list_reads_the_same_homes():
    state = json.loads(re.search(r'id="__initial_props__">(.*?)</script>', fixture_text(RENT_P1), re.S).group(1))
    result = state["initialSearch"]["result"]
    old = result["realEstates"]
    del result["resultsV2"]
    body = f'<script type="application/json" id="__initial_props__">{json.dumps(state)}</script>'
    homes, _ = adapter(Answers()).parse("rent", body, ES)
    new, _ = adapter(Answers()).parse("rent", fixture_text(RENT_P1), ES)
    assert len(homes) == len(old) == 31
    assert [(h.id, round(h.lat, 5), round(h.lon, 5), h.price, h.beds) for h in homes] == [
        (h.id, round(h.lat, 5), round(h.lon, 5), h.price, h.beds) for h in new]
    assert sum(h.extra.get("placement") == "exact" for h in homes) == 2  # from coordinates.accuracy


def test_recorded_sale_and_houses_pages():
    homes, capped = adapter(Answers()).parse("buy", fixture_text("fotocasa_sale_madrid.html"), ES)
    assert len(homes) == 31 and capped and all(h.pricePeriod is None for h in homes)
    new = [h for h in homes if "newHome" in (h.tags or ())]
    assert len(new) == 1 and new[0].status == "New build" and "/obra-nueva/" in new[0].url
    houses, _ = adapter(Answers()).parse("buy", fixture_text("fotocasa_sale_houses_pozuelo.html"), ES)
    assert len(houses) == 30 and {h.type for h in houses} == {"house", "townhouse"} and all(h.tags == ["house"] for h in houses)
    assert {h.extra["kind"] for h in houses} == {"Casa o chalet", "Adosado"}
    assert adapter(Answers()).parse("rent", fixture_text("fotocasa_rent_empty.html"), ES) == ([], False)


def test_homes_we_leave_out_or_mark():
    now = T_NOW
    assert to_listing(home(1, address={}), "rent", ES, now) is None  # no point
    assert to_listing(home(1, detail={"es-ES": "https://elsewhere.example/1001/d"}), "rent", ES, now) is None
    assert to_listing(home(1, detail={"es-ES": "/es/alquiler/vivienda/madrid/9999/d"}), "rent", ES, now) is None  # not its page
    assert to_listing(home(1, id="x"), "rent", ES, now) is None
    assert to_listing(home(1), "buy", ES, now) is None  # a rental asked for as a sale
    daily = to_listing(home(1, periodicityId=1), "rent", ES, now)
    assert daily.price is None and daily.pricePeriod is None
    studio = to_listing(home(1, subtypeId=54, features=[]), "rent", ES, now)
    assert (studio.beds, studio.type, studio.extra["kind"]) == (0, "flat", "Estudio")
    bare = to_listing(home(1, "buy", isBareOwnership=True, rawPrice=0), "buy", ES, now)
    assert bare.status.startswith("Bare ownership") and bare.price is None
    assert to_listing(home(1, "buy", rawPrice=0), "buy", ES, now).status == "Price on request"
    odd = to_listing(home(1, subtypeId=999, multimedia=[{"src": "https://elsewhere.example/a.jpg"}]), "rent", ES, now)
    assert odd.type == "other" and odd.tags is None and odd.photo is None


def test_address_words():
    assert address(home(1)) == "Calle de Ayala, Goya, 28001 Madrid"
    shown = home(1)
    shown["address"]["street"]["number"] = 20
    assert address(shown) == "Calle de Ayala, 20, Goya, 28001 Madrid"
    assert address({"location": "Calle de Santa Elena, Ventas"}) == "Calle de Santa Elena, Ventas"
    assert address({}) is None


def test_url_carries_the_area_the_kind_and_the_page_and_no_filters():
    a = adapter(Answers())
    assert a.build_url("rent", RING, Filters()) == ORIGIN + "/es/alquiler/viviendas/espana/todas-las-zonas/l?searchArea=" + search_area(RING)
    assert a.build_url("buy", RING, Filters(type="houses"), page=2).startswith(ORIGIN + "/es/comprar/todas-las-casas/espana/todas-las-zonas/l/2?searchArea=")
    assert "/es/alquiler/pisos/" in a.build_url("rent", RING, Filters(type="flats"))
    # robots.txt disallows URLs with Fotocasa's price and room filters: the service applies ours
    url = a.build_url("buy", RING, Filters(minPrice=1e5, maxPrice=5e5, minBeds=2, maxBeds=3, more={"minM2": 60}))
    assert url.count("?") == 1 and "&" not in url and not re.search(r"(?i)price|rooms|sort", url)


async def test_a_full_page_asks_for_a_second_paced_and_no_more():
    pages = Answers(page([home(i) for i in range(30)], 2788), page([home(i) for i in range(30, 60)], 2788))
    slept: list[float] = []
    homes, capped = await adapter(pages, slept=slept).search("rent", RING, BBOX, Filters(), ES)
    assert len(pages.asked) == 2 and slept == [S.pace_fotocasa_s] and len(homes) == 60 and capped
    assert "/l?searchArea=" in pages.asked[0] and "/l/2?searchArea=" in pages.asked[1]


async def test_recorded_pages_one_and_two_make_one_lookup():
    pages = Answers((200, fixture_text(RENT_P1)), (200, fixture_text("fotocasa_rent_madrid_p2.html")))
    homes, capped = await adapter(pages).search("rent", RING, BBOX, Filters(), ES)
    assert len(pages.asked) == 2 and len(homes) == 62 and len({h.id for h in homes}) == 62 and capped


async def test_a_short_or_whole_page_stops_and_homes_outside_are_dropped():
    pages = Answers(page([home(1), home(2, address={"coordinates": {"lat": 40.6, "lng": -3.68}})]))
    homes, capped = await adapter(pages).search("rent", RING, BBOX, Filters(), ES)
    assert [h.id for h in homes] == ["fotocasa:1001"] and not capped and len(pages.asked) == 1
    one = Answers(page([home(i) for i in range(30)], 2788))
    await adapter(one, s=replace(S, fotocasa_max_pages=1)).search("rent", RING, BBOX, Filters(), ES)
    assert len(one.asked) == 1


@pytest.mark.parametrize(
    "reply, error",
    [((403, "<html>Access denied</html>"), Blocked), ((429, ""), Blocked), ((200, "<html><title>Un momento…</title></html>"), Blocked),
     ((404, "<html>No encontrado</html>"), SourceError), ((502, ""), SourceError),
     ((200, '<script id="__initial_props__">{not json</script>'), SourceError), ((200, '<script id="__initial_props__">{}</script>'), SourceError)],
)
async def test_refusals_and_failures(reply, error):
    with pytest.raises(error):
        await adapter(Answers(reply)).search("rent", RING, BBOX, Filters(), ES)


def test_refused_is_a_403_429_or_a_page_without_results():
    assert FotocasaAdapter.refused(403, "") and FotocasaAdapter.refused(429, "")
    assert FotocasaAdapter.refused(200, "<html>check</html>")
    assert not FotocasaAdapter.refused(200, fixture_text("fotocasa_rent_empty.html"))
    assert not FotocasaAdapter.refused(404, "<html>No encontrado</html>")  # a failure, not a refusal


def test_region_settings_and_catalogue():
    assert ES.adapters == ["fotocasa"] and ES.currency == "EUR"
    assert ES.adapters_for("rent") == ["fotocasa"] and ES.adapters_for("buy") == ["fotocasa"]
    assert (S.budget("fotocasa"), S.pace("fotocasa"), S.fotocasa_max_pages) == ((150, "day"), 4.0, 2)
    assert S.transports_fotocasa == ("direct", "proxyempire") and FotocasaAdapter.country == "es"
    for f in ("objectType", "minBaths", "minM2", "maxM2", "newHome", "maxDays"):
        assert "fotocasa" in CATALOGUE[f].sources and not CATALOGUE[f].up.get("fotocasa")


async def test_a_lookup_in_madrid():
    clock = FakeClock()
    pages = Answers(page([home(1), home(2, rawPrice=900)]))
    fc = FotocasaAdapter(httpx.AsyncClient(), S, fetch=pages, sleep=clock.sleep, rng=lambda a, b: 0.0, clock=lambda: T_NOW)
    deps = make_deps([fc], clock=clock)
    req = SearchRequest(region="es", channel="rent", polygon=box(*BBOX), filters=Filters(maxPrice=1000))
    answer = await lookup(req, "s", "1.1.1.1", deps)
    assert answer.source == "fotocasa" and [h.id for h in answer.listings] == ["fotocasa:1002"] and len(pages.asked) == 1
    assert answer.attribution.text == "Listings via Fotocasa"


async def test_probe_fotocasa(tmp_path, capsys, monkeypatch):
    async def fake_get(self, url, country, body=None, headers=None):
        assert country == "es" and "searchArea=" in url
        return transport.Page(200, page([home(1, "buy" if "/comprar/" in url else "rent")])[1], self.name, 10)

    monkeypatch.setattr(transport.Direct, "get", fake_get)

    async def sleep(s):
        pass

    args = cli._parser().parse_args(["probe", "fotocasa", "--save", str(tmp_path)])
    assert await cli.probe(args, sleep=sleep) == 0
    out = capsys.readouterr().out
    assert "buy: 1 homes" in out and "rent: 1 homes" in out and "fetched via direct" in out
    assert sorted(p.name for p in tmp_path.iterdir()) == ["fotocasa_rent_1.html", "fotocasa_sale_1.html"]
