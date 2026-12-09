"""Casa Sapo: the recorded answers, the area as WKT, typologies, pages, batches, refusals and the region.

The fixtures are Casa Sapo's answers of 2026-12-09 for a box of central Lisbon (-9.16 to -9.13, 38.71 to
38.73), cut to a few points and the fields read here (no click-counter pixels): the drawn area's points to
rent (680 adverts in the area) and to buy (1,912), and the pop-ups (GETRE) of 60 rentals and 30 homes for
sale among them. `casasapo_busy.html` is the page Casa Sapo answered with HTTP 429 after nine requests in
about 90 seconds.
"""

import json
from urllib.parse import parse_qs

import httpx
import pytest

from conftest import fixture_json, fixture_text
from fakes import FakeClock, box, make_deps
from hah_listings.adapters.base import Blocked, SourceError
from hah_listings.adapters.casasapo import DRAW, FORM, CasaSapoAdapter, adverts, page, to_listing, typology, wkt
from hah_listings.catalogue import CATALOGUE
from hah_listings.config import REGIONS, Settings
from hah_listings.models import Filters, SearchRequest
from hah_listings.service import lookup

S = Settings()
PT = REGIONS["pt"]
RING = [(-9.16, 38.71), (-9.13, 38.71), (-9.13, 38.73), (-9.16, 38.73), (-9.16, 38.71)]
BBOX = (-9.16, 38.71, -9.13, 38.73)
UID = "a8e653cd-7440-11ef-8359-060000000051"


class Answers:
    def __init__(self, *answers):
        self.answers = list(answers)
        self.asked: list[str] = []
        self.forms: list[dict[str, str]] = []
        self.headers: list[dict[str, str] | None] = []

    async def __call__(self, url, body, headers):
        self.asked.append(url)
        self.forms.append({k: v[0] for k, v in parse_qs(body.decode(), keep_blank_values=True).items()})
        self.headers.append(headers)
        return self.answers.pop(0)


def adapter(fetch, s=S, slept=None) -> CasaSapoAdapter:
    async def sleep(seconds):
        (slept if slept is not None else []).append(seconds)

    return CasaSapoAdapter(httpx.AsyncClient(), s, fetch=fetch, sleep=sleep, rng=lambda a, b: 0.0)


def recorded(channel):
    return (200, fixture_text(f"casasapo_saveshape_{channel}_lisbon.json")), (200, fixture_text(f"casasapo_getre_{channel}_lisbon.json"))


def uid(n):
    return f"00000000-0000-0000-0000-{n:012d}"


def area(n, value=1, total=None, lat=38.72, lng=-9.14):
    """A SAVESHAPE answer with n adverts of one category, one point each."""
    points = [{"id": i, "lat": lat, "lng": lng, "list_group": [{"value": value, "count": 1, "list": [
        {"id": 1000 + i, "uid": uid(i), "lat": lat, "lng": lng + i * 1e-6, "level": 1}]}]} for i in range(n)]
    return 200, json.dumps({"error": "", "shapeid": "x", "count": n if total is None else total, "points": points})


def details(uids, **kw):
    return 200, json.dumps([{"uid": u, "id": 1, "masterCategoryID": 1, "categoryName": "Apartamento", "proptypeName": "T2", "price": 1200.0,
                             "areaU": 70.0, "gpsLevel": 1, "detailsUrl": f"/alugar-apartamento-t2-lisboa-{u}.html", **kw} for u in uids])


def test_the_area_is_wkt_longitude_first_and_closed():
    assert wkt(RING) == "POLYGON ((-9.16 38.71, -9.13 38.71, -9.13 38.73, -9.16 38.73, -9.16 38.71))"
    assert wkt(RING[:-1]) == wkt(RING)
    assert wkt([(-9.123456789, 38.5), (-9.1, 38.5), (-9.1, 38.6)]) == "POLYGON ((-9.123457 38.5, -9.1 38.5, -9.1 38.6, -9.123457 38.5))"


def test_typologies_and_pages():
    assert [typology(t) for t in ("T2", "T2+1", "T0+1", "T3 Duplex", "V4", "t1", "Loja", None)] == [
        (2, None), (2, 1), (0, 1), (3, None), (4, None), (1, None), (None, None), (None, None)]
    counted = ("https://gespub.casa.sapo.pt/v3/webinterface/client/counter.aspx?c=1&p=1101519&s=0&MCA=1&BU=2&l="
               f"https://casa.sapo.pt/alugar-apartamento-t2-lisboa-avenidas-novas-(sao-sebastiao-da-pedreira)-{UID}.html?g3pid=1101519")
    assert page(counted, UID) == f"https://casa.sapo.pt/alugar-apartamento-t2-lisboa-avenidas-novas-(sao-sebastiao-da-pedreira)-{UID}.html"
    assert page(f"/comprar-apartamento-t3-lisboa-arroios-{UID}.html", UID) == f"https://casa.sapo.pt/comprar-apartamento-t3-lisboa-arroios-{UID}.html"
    # another advert's page, another site, a path out of the site, nothing
    assert page(f"/comprar-apartamento-{uid(1)}.html", UID) is None
    assert page(f"https://evil.example/x-{UID}.html", UID) is None
    assert page(f"/../x-{UID}.html", UID) is None
    assert page(None, UID) is None


def test_recorded_rentals():
    found, total = adverts(fixture_json("casasapo_saveshape_rent_lisbon.json"), (1, 2, 5))
    assert (len(found), total) == (62, 680)
    offices, _ = adverts(fixture_json("casasapo_saveshape_rent_lisbon.json"), (6,))
    assert offices and not {a["uid"] for a in offices} & {a["uid"] for a in found}
    item = next(x for x in fixture_json("casasapo_getre_rent_lisbon.json") if x["uid"] == UID)
    point = next(a for a in found if a["uid"] == UID)
    h = to_listing(point, item, "rent", PT)
    assert (h.id, h.source, h.lat, h.lon) == ("casasapo:21469774", "casasapo", 38.7299181073, -9.1487775769)
    assert h.url == f"https://casa.sapo.pt/alugar-apartamento-t2-lisboa-avenidas-novas-avenida-antonio-augusto-aguiar-(sao-sebastiao-da-pedreira)-{UID}.html"
    assert (h.price, h.currency, h.pricePeriod, h.beds, h.m2, h.sqft, h.type, h.tags) == (2300, "EUR", "month", 2, 90, 969, "flat", ["apartment"])
    assert h.address == "Avenida António Augusto Aguiar (São Sebastião da Pedreira), Avenidas Novas"
    assert h.photo.startswith("https://media.casasapo.pt/")
    assert h.extra == {"kind": "Apartamento", "typology": "T2", "placement": "approximate", "parish": "Avenidas Novas"}


async def test_a_recorded_rental_lookup_keeps_homes_inside_the_ring_highest_ids_first():
    pages = Answers(*recorded("rent"))
    slept: list[float] = []
    homes, capped = await adapter(pages, slept=slept).search("rent", RING, BBOX, Filters(), PT)
    # 62 flats and houses with a point, two of them outside the box: one SAVESHAPE, one GETRE of the 60 inside
    assert len(pages.asked) == 2 and pages.asked == [DRAW, DRAW] and slept == [S.pace_casasapo_s]
    assert pages.forms[0] == {"bh": "2", "action": "SAVESHAPE", "shapeid": "", "shape": wkt(RING), "pt": "", "EgoGUID": ""}
    assert pages.forms[1]["action"] == "GETRE" and len(pages.forms[1]["uids"].split(",")) == 60
    assert all(h == FORM for h in pages.headers) and FORM["Content-Type"].startswith("application/x-www-form-urlencoded")
    assert len(homes) == 60 and not capped
    assert all(-9.16 <= h.lon <= -9.13 and 38.71 <= h.lat <= 38.73 for h in homes)
    ids = [int(h.id.split(":")[1]) for h in homes]
    assert ids == sorted(ids, reverse=True)
    assert {h.type for h in homes} == {"flat", "townhouse"}  # a Moradia Geminada (semi-detached)
    assert sum(1 for h in homes if h.extra.get("placement") == "exact") == 43


async def test_a_recorded_sale_lookup():
    pages = Answers(*recorded("buy"))
    homes, capped = await adapter(pages).search("buy", RING, BBOX, Filters(), PT)
    assert pages.forms[0]["bh"] == "1" and len(homes) == 30 and not capped
    assert all(h.pricePeriod is None and h.price > 10000 for h in homes)
    assert sum(1 for h in homes if h.photo is None) == 1  # an advert without a photo


def test_homes_we_leave_out_and_what_we_mark():
    point = {"id": 5, "uid": UID, "lat": 38.72, "lng": -9.14, "level": 1, "category": 2}
    base = {"uid": UID, "masterCategoryID": 2, "categoryName": "Moradia", "proptypeName": "V3", "price": 0.0, "areaU": 0.0,
            "detailsUrl": f"/comprar-moradia-t3-{UID}.html", "imageUrl": "https://evil.example/x.jpg"}
    h = to_listing(point, base, "buy", PT)
    assert (h.type, h.tags, h.beds, h.price, h.status, h.m2, h.photo) == ("house", ["house"], 3, None, "Price on request", None, None)
    assert h.extra == {"kind": "Moradia", "typology": "V3", "placement": "exact"}
    assert to_listing(point, {**base, "categoryName": "Moradia em Banda"}, "buy", PT).type == "townhouse"
    assert to_listing(point, {**base, "detailsUrl": "/somewhere-else.html"}, "buy", PT) is None
    assert to_listing(point, {**base, "uid": uid(9)}, "buy", PT) is None
    studio = to_listing(point, {**base, "masterCategoryID": 1, "proptypeName": "T0", "price": 650.0}, "rent", PT)
    assert (studio.beds, studio.type, studio.pricePeriod, studio.status) == (0, "flat", "month", None)


def test_adverts_skips_bad_points_and_reads_an_error():
    data = json.loads(area(3)[1])
    data["points"].append({"list_group": [{"value": 1, "list": [{"id": 9, "uid": "../x", "lat": 38.7, "lng": -9.1}]}]})
    data["points"].append({"list_group": [{"value": 1, "list": [{"id": 9, "uid": uid(9), "lat": 0, "lng": 0}]}]})
    data["points"].append({"list_group": [{"value": 1, "list": [{"id": 1000, "uid": uid(0), "lat": 38.7, "lng": -9.1}]}]})  # again
    found, total = adverts(data, (1,))
    assert [a["uid"] for a in found] == [uid(0), uid(1), uid(2)] and total == 3
    assert adverts(data, (2, 5)) == ([], 3)
    with pytest.raises(SourceError, match="refused the area"):
        adverts({"error": "Área demasiado grande", "points": []}, (1,))
    with pytest.raises(SourceError):
        adverts({"error": ""}, (1,))


async def test_types_asked_narrow_the_categories():
    answer = json.loads(area(0)[1])
    answer["points"] = [{"list_group": [{"value": v, "list": [{"id": v, "uid": uid(v), "lat": 38.72, "lng": -9.14}]}]} for v in (1, 2, 5, 13, 6)]
    for kind, wanted in ((None, {1, 2, 5}), ("flats", {1}), ("houses", {2, 5})):
        pages = Answers((200, json.dumps(answer)), details([]))
        await adapter(pages).search("rent", RING, BBOX, Filters(type=kind), PT)
        assert {int(u[-2:]) for u in pages.forms[1]["uids"].split(",")} == wanted


async def test_a_busy_area_asks_for_two_batches_paced_and_no_more():
    found = area(250)
    pages = Answers(found, details([uid(i) for i in range(249, 149, -1)]), details([uid(i) for i in range(149, 49, -1)]))
    slept: list[float] = []
    homes, capped = await adapter(pages, slept=slept).search("rent", RING, BBOX, Filters(), PT)
    assert len(pages.asked) == 3 and slept == [S.pace_casasapo_s] * 2
    assert len(homes) == 200 and capped and homes[0].id == "casasapo:1249"
    assert pages.forms[1]["uids"].split(",")[0] == uid(249) and pages.forms[2]["uids"].split(",")[-1] == uid(50)


async def test_an_empty_area_is_one_request():
    pages = Answers(area(0))
    assert await adapter(pages).search("buy", RING, BBOX, Filters(), PT) == ([], False)
    assert len(pages.asked) == 1


@pytest.mark.parametrize(
    "reply, error",
    [((429, fixture_text("casasapo_busy.html")), Blocked), ((200, fixture_text("casasapo_busy.html")), Blocked), ((403, ""), Blocked),
     ((200, ""), Blocked), ((200, "not json"), Blocked), ((500, ""), SourceError), ((200, '{"points": 3}'), SourceError)],
)
async def test_refusals_and_failures(reply, error):
    with pytest.raises(error):
        await adapter(Answers(reply)).search("rent", RING, BBOX, Filters(), PT)


async def test_details_that_are_not_a_list_fail():
    with pytest.raises(SourceError):
        await adapter(Answers(area(1), (200, "{}"))).search("rent", RING, BBOX, Filters(), PT)


def test_region_settings_and_catalogue():
    assert PT.adapters == ["casasapo"] and PT.currency == "EUR" and PT.bbox == (-9.6, 36.9, -6.1, 42.2)
    assert PT.adapters_for("buy") == PT.adapters_for("rent") == ["casasapo"]
    assert (S.budget("casasapo"), S.pace("casasapo"), S.casasapo_batch, S.casasapo_max_batches, S.transports_casasapo) == (
        (150, "day"), 4.0, 100, 2, ("direct", "proxyempire"))
    assert CasaSapoAdapter.country == "pt"
    for f in ("objectType", "minM2", "maxM2"):
        assert "casasapo" in CATALOGUE[f].sources


async def test_a_lookup_in_lisbon():
    clock = FakeClock()
    pages = Answers(*recorded("rent"))
    a = CasaSapoAdapter(httpx.AsyncClient(), S, fetch=pages, sleep=clock.sleep, rng=lambda a, b: 0.0)
    deps = make_deps([a], clock=clock)
    # inside one grid cell (-9.15 to -9.10, 38.70 to 38.75)
    rent = await lookup(SearchRequest(region="pt", channel="rent", polygon=box(-9.15, 38.71, -9.13, 38.73)), "s", "1.1.1.1", deps)
    assert rent.source == "casasapo" and rent.listings and rent.attribution.text == "Listings via Casa Sapo"
    assert all(-9.15 <= h.lon <= -9.13 and 38.71 <= h.lat <= 38.73 for h in rent.listings)
