"""Portal Inmobiliario: the recorded map page, the URLs asked, refusals, and Chile's fallback.

`portalinmobiliario_rent_santiago.html` is the map view of 2026-12-10 for flats to rent in the box -70.62 to
-70.60, -33.44 to -33.42 (Providencia, Santiago; 417 found), cut to its state's first ten cards (three new
buildings' pages, two priced in UF), the fields read and the page's currency rates; agents' names are left out.
`portalinmobiliario_wall.html` is the head of the captcha wall Mercado Libre answered a second request with.
"""

from dataclasses import replace

import httpx
import pytest

from conftest import fixture_text
from fakes import FakeClock, box, make_deps
from hah_listings.adapters.base import Blocked, SourceError
from hah_listings.adapters.portalinmobiliario import PortalInmobiliarioAdapter, build_url, cards, figures, photo, state, to_listing
from hah_listings.catalogue import CATALOGUE
from hah_listings.config import REGIONS, Settings
from hah_listings.models import Filters, SearchRequest
from hah_listings.service import lookup

S = Settings()
CL = REGIONS["cl"]
BBOX = (-70.62, -33.44, -70.60, -33.42)
RING = [(-70.62, -33.44), (-70.60, -33.44), (-70.60, -33.42), (-70.62, -33.42), (-70.62, -33.44)]
RATES = {"CLP": 1.0, "CLF": 40000.0, "USD": 1000.0}
MAP = "https://www.portalinmobiliario.com/arriendo/departamento/_DisplayType_M_item*location_lat:-33.44*-33.42,lon:-70.62*-70.6"


class Answers:
    def __init__(self, *answers):
        self.answers = list(answers)
        self.asked: list[str] = []

    async def __call__(self, url, body, headers):
        assert body is None and headers is None
        self.asked.append(url)
        return self.answers.pop(0)


def adapter(fetch, s=S, slept=None) -> PortalInmobiliarioAdapter:
    async def sleep(seconds):
        (slept if slept is not None else []).append(seconds)

    return PortalInmobiliarioAdapter(httpx.AsyncClient(), s, fetch=fetch, sleep=sleep, rng=lambda a, b: 0.0)


def recorded():
    return 200, fixture_text("portalinmobiliario_rent_santiago.html")


def card(n=1, lat="-33.43", lon="-70.61", value=650000, currency="CLP", texts=("2 dormitorios", "1 baño", "55 m² útiles"),
         domain="MLC-APARTMENTS_FOR_RENT", prefix=None):
    price = {"current_price": {"value": value, "currency": currency}}
    if prefix:
        price["prefix"] = {"text": prefix}
    return {"metadata": {"id": f"MLC{1000000 + n}", "url": f"portalinmobiliario.com/MLC-{1000000 + n}-depto-_JM", "latitude": lat,
                         "longitude": lon, "domain_id": domain},
            "pictures": {"pictures": [{"id": f"1{n}-MLC1{n}_122026"}], "square": "NQ", "sanitized_title": "-depto"},
            "components": [{"type": "title", "title": {"text": "Depto  luminoso"}}, {"type": "price", "price": price},
                           {"type": "attributes_list", "attributes_list": {"texts": list(texts)}}]}


def page_of(cards_, total):
    import json

    st = {"results": [{"polycard": c} for c in cards_], "melidata_track": {"event_data": {"total": total}},
          "available_currencies": {"conversions": {"clf_clp": 40000.0, "usd_clp": 1000.0}}}
    return 200, "<html><script>_n.ctx.r=" + json.dumps({"appProps": {"pageProps": {"initialState": st}}}) + ";</script></html>"


def test_the_map_urls():
    assert build_url("rent", "departamento", BBOX) == MAP
    assert build_url("buy", "casa", BBOX, 3) == (
        "https://www.portalinmobiliario.com/venta/casa/_Desde_201_DisplayType_M_item*location_lat:-33.44*-33.42,lon:-70.62*-70.6")


def test_the_recorded_page():
    found, total, rates, template = cards(state(fixture_text("portalinmobiliario_rent_santiago.html")))
    assert (len(found), total) == (10, 417) and rates["CLF"] == pytest.approx(41340.02) and rates["USD"] == pytest.approx(1024.18)
    homes = [to_listing(c, "rent", CL, rates, template) for c in found]
    assert all(homes)
    dev = homes[0]  # a new building's page: "Desde UF 15.2", 1 to 2 bedrooms, 33 to 68 m²
    assert (dev.id, dev.url, dev.lat, dev.lon) == (
        "portalinmobiliario:MLC4647165294", "https://www.portalinmobiliario.com/MLC-4647165294-nomad-bellet-_JM", pytest.approx(-33.42622), pytest.approx(-70.61749))
    assert (dev.price, dev.beds, dev.m2, dev.units.minPrice, dev.units.minBeds, dev.units.maxBeds) == (None, None, None, 628000, 1, 2)
    assert dev.extra == {"development": True, "price": "UF 15.2", "m2Range": "33-68"} and dev.remarks == "Nomad Bellet"
    assert dev.photo == "https://http2.mlstatic.com/D_NQ_NP_981102-MLC118995408952_112026-C-nomad-bellet.webp"
    uf = homes[3]
    assert (uf.price, uf.currency, uf.pricePeriod, uf.beds, uf.baths, uf.m2, uf.sqft, uf.type, uf.tags, uf.extra) == (
        1323000, "CLP", "month", 1, 2, 71, 764, "flat", ["apartment"], {"price": "UF 32"})
    pesos = homes[4]
    assert (pesos.price, pesos.beds, pesos.baths, pesos.m2, pesos.extra, pesos.units) == (650000, 1, 1, 46, None, None)
    assert sum(1 for h in homes if h.extra and h.extra.get("development")) == 3


async def test_a_recorded_lookup_asks_flats_then_houses():
    pages, slept = Answers(recorded(), page_of([card(2, domain="MLC-HOUSES_FOR_RENT")], 1)), []
    homes, capped = await adapter(pages, slept=slept).search("rent", RING, BBOX, Filters(), CL)
    assert pages.asked == [MAP, MAP.replace("/departamento/", "/casa/")] and slept == [S.pace_portalinmobiliario_s]
    # 417 flats in the box, one page read: capped
    assert len(homes) == 11 and capped and homes[-1].type == "house" and homes[-1].tags == ["house"]
    pages = Answers(page_of([card(1)], 1))
    homes, capped = await adapter(pages).search("buy", RING, BBOX, Filters(type="flats"), CL)
    assert pages.asked == [MAP.replace("/arriendo/", "/venta/")] and len(homes) == 1 and not capped and homes[0].pricePeriod is None


async def test_more_pages_when_allowed():
    s = replace(S, portalinmobiliario_max_pages=2)
    first = page_of([card(i) for i in range(100)], 150)
    second = page_of([card(i) for i in range(100, 150)], 150)
    pages = Answers(first, second)
    homes, capped = await adapter(pages, s).search("rent", RING, BBOX, Filters(type="flats"), CL)
    assert pages.asked == [MAP, MAP.replace("_DisplayType", "_Desde_101_DisplayType")] and len(homes) == 150 and not capped


async def test_homes_outside_the_ring_are_dropped():
    pages = Answers(page_of([card(1), card(2, lat="-33.45")], 2))
    homes, _ = await adapter(pages).search("rent", RING, BBOX, Filters(type="flats"), CL)
    assert [h.id for h in homes] == ["portalinmobiliario:MLC1000001"]


def test_figures():
    assert figures(["1 a 2 dormitorios", "2 baños", "1.250 m² totales", "45,5 m² útiles"]) == {
        "beds": (1, 2), "baths": (2, 2), "m2": (45.5, 45.5), "totalM2": (1250, 1250)}
    assert figures(["Monoambiente", None, "x"]) == {"beds": None, "baths": None, "m2": None, "totalM2": None}


def test_homes_we_leave_out_and_what_we_mark():
    assert to_listing(card(lat="x"), "rent", CL, RATES) is None
    assert to_listing(card(lat="0", lon="0"), "rent", CL, RATES) is None
    bad = card()
    bad["metadata"]["url"] = "evil.example/MLC-1000001-depto-_JM"
    assert to_listing(bad, "rent", CL, RATES) is None
    other = card()
    other["metadata"]["id"] = "MLC9"
    assert to_listing(other, "rent", CL, RATES) is None
    h = to_listing(card(value=1200, currency="USD", texts=("3 dormitorios", "2 baños", "120 m² útiles", "300 m² totales"),
                        domain="MLC-HOUSES_FOR_SALE"), "buy", CL, RATES)
    assert (h.price, h.pricePeriod, h.type, h.m2, h.lotSqft, h.extra, h.remarks, h.photo) == (
        1200000, None, "house", 120, 3229, {"price": "US$ 1,200"}, "Depto luminoso", None)
    free = to_listing(card(value=0, domain="MLC-LANDS_FOR_SALE"), "buy", CL, RATES)
    assert (free.price, free.status, free.currency, free.type, free.tags) == (None, "Price on request", None, "other", None)
    odd = to_listing(card(currency="EUR"), "rent", CL, RATES)
    assert (odd.price, odd.status) == (None, "Price on request")


def test_photos_only_from_the_page_template():
    c = card()
    tpl = "https://http2.mlstatic.com/D_{square}_NP{2x}_{id}-{size}{sanitized_title}.webp"
    assert photo(c, tpl) == "https://http2.mlstatic.com/D_NQ_NP_11-MLC11_122026-C-depto.webp"
    assert photo(c, "https://evil.example/{id}.webp") is None and photo(c, None) is None
    c["pictures"]["sanitized_title"] = "<script>"
    assert photo(c, tpl) is None


@pytest.mark.parametrize(
    "reply, error",
    [((200, fixture_text("portalinmobiliario_wall.html")), Blocked), ((403, ""), Blocked), ((429, ""), Blocked),
     ((500, ""), SourceError), ((200, "<script>_n.ctx.r=nope</script>"), SourceError), ((200, '_n.ctx.r={"appProps": {}}'), SourceError)],
)
async def test_refusals_and_failures(reply, error):
    with pytest.raises(error):
        await adapter(Answers(reply)).search("rent", RING, BBOX, Filters(), CL)


def test_the_wall_is_a_refusal_to_the_transports():
    assert PortalInmobiliarioAdapter.refused(200, fixture_text("portalinmobiliario_wall.html"))
    assert not PortalInmobiliarioAdapter.refused(200, fixture_text("portalinmobiliario_rent_santiago.html"))
    assert PortalInmobiliarioAdapter.refused(403, "") and not PortalInmobiliarioAdapter.refused(500, "")


def test_region_settings_and_catalogue():
    assert (S.budget("portalinmobiliario"), S.pace("portalinmobiliario"), S.portalinmobiliario_max_pages,
            S.transports_portalinmobiliario) == ((40, "day"), 4.0, 1, ("proxyempire",))
    assert PortalInmobiliarioAdapter.country == "cl"
    for f in ("objectType", "minM2", "maxM2", "minBaths"):
        assert "portalinmobiliario" in CATALOGUE[f].sources


async def test_a_lookup_in_santiago_falls_back_to_portal_inmobiliario():
    """With Goplaceit refusing, the cell is asked of Portal Inmobiliario."""
    from hah_listings.adapters.goplaceit import GoplaceitAdapter

    clock = FakeClock()

    async def refusing(url, body, headers):
        return 403, "<html>Forbidden</html>"

    refused = GoplaceitAdapter(httpx.AsyncClient(), S, fetch=refusing, sleep=clock.sleep, rng=lambda a, b: 0.0)
    pages = Answers(recorded())
    a = PortalInmobiliarioAdapter(httpx.AsyncClient(), S, fetch=pages, sleep=clock.sleep, rng=lambda a, b: 0.0)
    deps = make_deps([refused, a], clock=clock)
    req = SearchRequest(region="cl", channel="rent", polygon=box(-70.62, -33.44, -70.60, -33.42), filters={"type": "flats"})
    rent = await lookup(req, "s", "1.1.1.1", deps)
    assert rent.source == "portalinmobiliario" and rent.attribution.text == "Listings via Portal Inmobiliario"
    assert rent.listings and all(-70.62 <= h.lon <= -70.60 and -33.44 <= h.lat <= -33.42 for h in rent.listings)
    # the box asked is the grid cell's
    assert pages.asked == ["https://www.portalinmobiliario.com/arriendo/departamento/_DisplayType_M_item*location_lat:-33.45*-33.4,lon:-70.65*-70.6"]
