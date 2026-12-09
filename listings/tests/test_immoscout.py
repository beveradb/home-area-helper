"""ImmoScout24: the recorded answers, the shape, rooms as bedrooms, pages, filters, refusals and the region.

The fixtures are ImmoScout24's answers of 2026-12-08 for two grid cells of Berlin, cut to a few homes and
the fields read here (no agents, report links or private landlords' streets): to rent in the cell 13.40
to 13.45, 52.50 to 52.55 (599 found), and to buy in 13.55 to 13.60, 52.40 to 52.45 (583 found, a
builder's catalogue house among them).
"""

import json
from urllib.parse import parse_qs, urlsplit

import httpx
import pytest

from conftest import fixture_json, fixture_text
from fakes import FakeClock, box, make_deps
from hah_listings.adapters.base import Blocked, SourceError
from hah_listings.adapters.immoscout import BODY, HEADERS, SEARCH, ImmoscoutAdapter, attributes, days_ago, figure, results, shape, to_listing
from hah_listings.catalogue import CATALOGUE
from hah_listings.config import REGIONS, Settings
from hah_listings.geo import cell_bbox, cell_ring
from hah_listings.models import Filters, SearchRequest
from hah_listings.service import lookup

S = Settings()
DE = REGIONS["de"]
MITTE = (268, 1050)  # 13.40, 52.50 to 13.45, 52.55
RING, BBOX = cell_ring(MITTE, S), cell_bbox(MITTE, S)


class Answers:
    def __init__(self, *answers):
        self.answers = list(answers)
        self.asked: list[str] = []
        self.bodies: list[bytes | None] = []

    async def __call__(self, url, body, headers):
        self.asked.append(url)
        self.bodies.append(body)
        return self.answers.pop(0)


def adapter(fetch, s=S, slept=None) -> ImmoscoutAdapter:
    async def sleep(seconds):
        (slept if slept is not None else []).append(seconds)

    return ImmoscoutAdapter(httpx.AsyncClient(), s, fetch=fetch, sleep=sleep, rng=lambda a, b: 0.0)


def item(n, **kw):
    return {
        "id": str(170000000 + n), "realEstateType": "apartmentrent", "published": "vor 2 Tagen",
        "address": {"line": f"Straße {n}, 10115 Berlin", "lat": 52.52 + n * 1e-5, "lon": 13.42},
        "attributes": [{"label": "", "value": "1.200 €"}, {"label": "", "value": "60 m²"}, {"label": "", "value": "2 Zi."}], **kw,
    }


def answer(items, total=None):
    entries = [{"type": "EXPOSE_RESULT", "item": i} for i in items]
    return 200, json.dumps({"totalResults": len(items) if total is None else total, "resultListItems": entries})


def query(url):
    return {k: v[0] for k, v in parse_qs(urlsplit(url).query).items()}


def decode(text):
    """A Google encoded polyline, as (lat, lon) pairs."""
    out, i, lat, lon = [], 0, 0, 0
    while i < len(text):
        pair = []
        for _ in range(2):
            shift = result = 0
            while True:
                b = ord(text[i]) - 63
                i += 1
                result |= (b & 0x1F) << shift
                shift += 5
                if b < 0x20:
                    break
            pair.append(~(result >> 1) if result & 1 else result >> 1)
        lat, lon = lat + pair[0], lon + pair[1]
        out.append((lat / 1e5, lon / 1e5))
    return out


def test_the_shape_is_a_polyline_latitude_first_and_open():
    # the drawn area the website itself sent (docs/research/2026-12-08-countries/de.md, base64-decoded)
    ring = [(13.37734, 52.51406), (13.38089, 52.52588), (13.39603, 52.52485), (13.39708, 52.51302), (13.41222, 52.50949)]
    assert shape(ring) == "{so_IkwspA{hAeUlEs}A|hAqE`Us}A"
    assert shape(ring + [ring[0]]) == shape(ring)
    assert decode(shape(RING)) == [(52.5, 13.4), (52.5, 13.45), (52.55, 13.45), (52.55, 13.4)]


def test_numbers_and_ages_in_german():
    assert (figure("1.400.434 €"), figure("49,13 m²"), figure("2,5 Zi."), figure("Bauen mit X"), figure(None)) == (1400434, 49.13, 2.5, None, None)
    assert attributes(item(1)) == (1200, 60, 2)
    assert attributes({"attributes": [{"value": "3 Zimmer"}, {"value": "88 m²"}]}) == (None, 88, 3)
    # an answer in English (the locale follows Accept-Language)
    assert attributes({"attributes": [{"value": "€1,145"}, {"value": "33.75\u00a0m²"}, {"value": "2.5\u00a0rms"}]}) == (1145, 33.75, 2.5)
    assert attributes({"attributes": [{"value": "€349,000"}, {"value": "1,204\u00a0m²"}, {"value": "1\u00a0rms"}]}) == (349000, 1204, 1)
    assert [days_ago(t) for t in ("3 minutes ago", "a day ago", "5 days ago", "a month ago")] == [0, 1, 5, None]
    assert HEADERS["Accept-Language"].startswith("de-DE")
    assert [days_ago(t) for t in ("vor 2 Minuten", "vor 3 Stunden", "vor einem Tag", "vor 18 Tagen", "vor einem Monat", "vor 3 Jahren", None)] == [0, 0, 1, 18, None, None, None]


def test_recorded_rentals_parse_and_homes_without_a_point_are_left_out():
    found, entries, total = results(fixture_json("immoscout_rent_berlin_mitte.json"))
    assert (len(found), entries, total) == (13, 13, 599)
    homes, capped = adapter(Answers()).parse("rent", fixture_text("immoscout_rent_berlin_mitte.json"), DE)
    assert len(homes) == 10 and capped  # three show only their postcode
    h = homes[1]
    assert (h.id, h.url) == ("immoscout:148335378", "https://www.immobilienscout24.de/expose/148335378")
    assert (h.price, h.currency, h.pricePeriod, h.m2, h.beds, h.type, h.tags) == (1676, "EUR", "month", 80, 1, "flat", ["apartment"])
    assert h.address.endswith("10179 Berlin, Mitte") and h.daysOnMarket == 0
    assert h.extra["rooms"] == 2 and h.extra["rent"] == "cold" and h.extra["listed"] == "vor 7 Stunden"
    assert h.photo.startswith("https://pictures.immobilienscout24.de/listings/") and "/400x300/" in h.photo
    assert all(52.5 <= x.lat <= 52.55 and 13.4 <= x.lon <= 13.45 for x in homes)


def test_recorded_sales_with_houses_and_a_builders_offer():
    found, entries, total = results(fixture_json("immoscout_buy_berlin_kopenick.json"))
    assert (len(found), entries, total) == (10, 11, 583)  # the builder's catalogue house is not a home
    homes, _ = adapter(Answers()).parse("buy", fixture_text("immoscout_buy_berlin_kopenick.json"), DE)
    assert len(homes) == 8
    house = homes[0]
    assert (house.type, house.tags, house.price, house.m2, house.beds, house.pricePeriod) == ("house", ["house"], 517000, 172, 6, None)
    assert "rent" not in house.extra
    assert {h.type for h in homes} == {"house", "flat"}


def test_homes_we_leave_out_and_what_we_mark():
    assert to_listing(item(1, address={"line": "10117 Berlin, Mitte", "postcode": "10117"}), "rent", DE) is None
    assert to_listing(item(1, id="../1"), "rent", DE) is None
    studio = to_listing(item(1, attributes=[{"value": "700 €"}, {"value": "1 Zi."}]), "rent", DE)
    assert studio.beds == 0 and studio.m2 is None
    unpriced = to_listing(item(1, attributes=[], isPrivate=True, paywallListing={"active": True, "text": "Noch exklusiv für Suchen+"}), "buy", DE)
    assert unpriced.price is None and unpriced.status == "Price on request" and unpriced.beds is None
    assert unpriced.extra == {"listed": "vor 2 Tagen", "private": True, "membersOnly": True}
    odd = to_listing(item(1, realEstateType="garagerent", pictures=[{"urlScaleAndCrop": "https://evil.example/x.jpg"}]), "rent", DE)
    assert odd.type == "other" and odd.tags is None and odd.photo is None


def test_url_carries_the_shape_the_kinds_and_the_filters():
    a = adapter(Answers())
    q = query(a.build_url("rent", RING, Filters(minPrice=500, maxPrice=1200, minBeds=1, maxBeds=2), page=2))
    assert a.build_url("rent", RING, Filters()).startswith(SEARCH + "?")
    assert q["searchType"] == "shape" and decode(q["shape"])[0] == (52.5, 13.4)
    assert q["realestatetype"] == "apartmentrent,houserent" and q["exclusioncriteria"] == "swapflat"
    assert (q["price"], q["numberofrooms"], q["sorting"], q["pagesize"], q["pagenumber"]) == ("500.0-1200.0", "2.0-3.5", "-firstactivation", "100", "2")
    b = query(a.build_url("buy", RING, Filters(type="houses", maxPrice=900000, minBeds=3)))
    assert b["realestatetype"] == "housebuy" and "exclusioncriteria" not in b
    assert (b["price"], b["numberofrooms"]) == ("-900000.0", "4.0-")
    assert query(a.build_url("buy", RING, Filters(type="flats")))["realestatetype"] == "apartmentbuy"


async def test_a_full_page_asks_for_a_second_paced_and_no_more():
    pages = Answers(answer([item(i) for i in range(100)], 900), answer([item(i) for i in range(100, 200)], 900))
    slept: list[float] = []
    homes, capped = await adapter(pages, slept=slept).search("rent", RING, BBOX, Filters(), DE)
    assert len(pages.asked) == 2 and slept == [S.pace_immoscout_s] and len(homes) == 200 and capped
    assert query(pages.asked[1])["pagenumber"] == "2"
    assert all(json.loads(b) == BODY for b in pages.bodies)  # a POST, as the app sends it


async def test_a_short_page_is_the_last_and_homes_outside_the_ring_are_dropped():
    pages = Answers(answer([item(1), item(2, address={"line": "x", "lat": 52.6, "lon": 13.42})]))
    homes, capped = await adapter(pages).search("buy", RING, BBOX, Filters(), DE)
    assert [h.id for h in homes] == ["immoscout:170000001"] and not capped and len(pages.asked) == 1


@pytest.mark.parametrize(
    "reply, error",
    [((403, "<html>"), Blocked), ((429, ""), Blocked), ((200, "<html>"), Blocked), ((200, ""), Blocked), ((412, '{"errors":[]}'), SourceError),
     ((502, ""), SourceError), ((200, "{}"), SourceError)],
)
async def test_refusals_and_failures(reply, error):
    # an app version the API no longer takes is answered 200 with an empty body: a refusal
    with pytest.raises(error):
        await adapter(Answers(reply)).search("rent", RING, BBOX, Filters(), DE)


def test_region_settings_and_catalogue():
    assert DE.adapters == ["immoscout"] and DE.currency == "EUR" and DE.bbox == (5.47, 46.99, 15.43, 55.34)
    assert DE.adapters_for("buy") == DE.adapters_for("rent") == ["immoscout"]
    assert (S.budget("immoscout"), S.pace("immoscout"), S.immoscout_max_pages, S.transports_immoscout) == ((150, "day"), 4.0, 2, ("direct", "proxyempire"))
    assert HEADERS["User-Agent"].startswith("ImmoScout_")
    for f in ("objectType", "minM2", "maxM2"):
        assert "immoscout" in CATALOGUE[f].sources


async def test_a_lookup_in_berlin():
    clock = FakeClock()
    pages = Answers((200, fixture_text("immoscout_rent_berlin_mitte.json")))
    a = ImmoscoutAdapter(httpx.AsyncClient(), S, fetch=pages, sleep=clock.sleep, rng=lambda a, b: 0.0)
    deps = make_deps([a], clock=clock)
    rent = await lookup(SearchRequest(region="de", channel="rent", polygon=box(*BBOX)), "s", "1.1.1.1", deps)
    assert rent.source == "immoscout" and len(rent.listings) == 10 and rent.truncated
    assert rent.attribution.text == "Listings via ImmoScout24"
