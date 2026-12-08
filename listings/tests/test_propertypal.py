"""PropertyPal: the recorded map answers, the signature, placeholder points, clusters, refusals and the regions.

The fixtures are the map API's answers of 2026-12-08 for one grid cell of central Belfast (-5.95 to
-5.90, 54.55 to 54.60) at zoom 18, cut to 16 single markers, three stacks and (rent) two clusters,
with the fields read here and no agents' details.
"""

import hashlib
import hmac
import json
from urllib.parse import parse_qs, urlsplit

import httpx
import pytest

from conftest import fixture_json, fixture_text
from fakes import FakeClock, box, make_deps
from hah_listings import transport
from hah_listings.adapters.base import Blocked, SourceError
from hah_listings.adapters.propertypal import (
    INTEGRITY_KEY, SEARCH, PropertyPalAdapter, beds, district, kind, markers, placeholder, sign, to_listing,
)
from hah_listings.catalogue import CATALOGUE
from hah_listings.config import REGIONS, Settings
from hah_listings.geo import cell_bbox, cell_ring
from hah_listings.models import Filters, SearchRequest
from hah_listings.service import lookup

S = Settings()
NIR, IE = REGIONS["nir"], REGIONS["ie"]
CELL = (-119, 1091)  # -5.95, 54.55 to -5.90, 54.60: central Belfast
RING, BBOX = cell_ring(CELL, S), cell_bbox(CELL, S)
NOW = 1_796_900_000.0


class Answers:
    def __init__(self, *answers):
        self.answers = list(answers)
        self.asked: list[tuple[str, bytes | None, dict | None]] = []

    async def __call__(self, url, body, headers):
        self.asked.append((url, body, headers))
        return self.answers.pop(0)


def adapter(fetch, s=S) -> PropertyPalAdapter:
    return PropertyPalAdapter(httpx.AsyncClient(), s, fetch=fetch, clock=lambda: NOW)


def home(n, channel="buy", **kw):
    return {
        "id": 100 + n, "path": f"/{n}-some-street-belfast/{100 + n}", "type": "property",
        "displayAddress": f"{n} Some Street, Belfast, BT9 6PS", "briefText": "3 Bed Semi-detached House",
        "price": {"priceType": "ASKING_PRICE", "rentFrequency": "PER_MONTH" if channel == "rent" else None, "currencyCode": "GBP",
                  "price": 1200 if channel == "rent" else 250000, "priceOnApplication": False, "priceHidden": False},
        "propertStyle": {"key": "semidetached", "text": "Semi-detached House"},
        "status": {"key": "toLet" if channel == "rent" else "forSale"}, "bathrooms": 1,
        "activationTime": "2026-12-01T10:00:00+0000", **kw,
    }


def marker(lat, lng, *props, units=None):
    return {"lat": lat, "lng": lng, "units": units or len(props), "properties": list(props) if props else None}


def answer(*ms, total=None) -> tuple[int, str]:
    return 200, json.dumps({"markers": list(ms), "totalProperties": total if total is not None else sum(m["units"] for m in ms)})


# The recorded answers


def test_recorded_sale_answer():
    homes, capped = adapter(Answers()).parse("buy", fixture_text("propertypal_sale_belfast.json"), NIR)
    # 16 single homes and a stack of 3 flats; the stack of 8 is sale agreed, and the stack of 5 from four
    # districts is a placeholder
    assert len(homes) == 16 + 3 and not capped
    h = homes[0]
    assert h.url.startswith("https://www.propertypal.com/") and h.currency == "GBP" and h.pricePeriod is None
    assert all(h.photo is None or h.photo.startswith("https://media.propertypal.com/") for h in homes)
    assert {t for h in homes for t in h.tags or ()} <= {"house", "apartment", "newHome"}


def test_recorded_rent_answer_counts_the_clusters():
    homes, capped = adapter(Answers()).parse("rent", fixture_text("propertypal_rent_belfast.json"), NIR)
    assert capped and len(homes) == 22  # the stack of 7 at the middle of Belfast is left out
    assert all(h.pricePeriod == "month" and h.currency == "GBP" for h in homes if h.price)
    _, _, clustered = markers(fixture_json("propertypal_rent_belfast.json"))
    assert clustered == 4


# Placeholders, homes


@pytest.mark.parametrize(
    "address, want",
    [("Apartment 6 10 Kings Hall Lane, Belfast, BT9 6PS", "BT9"), ("12 Main St, Dublin 2, D02 FP82", "D02"),
     ("423 - 427 Ormeau Road, Belfast", None), ("Titanic Quar...Belfast, BT3 9FU", "BT3"), (None, None)],
)
def test_districts(address, want):
    assert district(address) == want


def test_a_stack_from_several_districts_is_a_placeholder():
    same = [{"displayAddress": "Flat 1, X, Belfast, BT7 1HR"}, {"displayAddress": "Flat 2, X, Belfast, BT7 1HR"}, {"displayAddress": "X, Belfast"}]
    mixed = [{"displayAddress": "A, Belfast, BT9 6PS"}, {"displayAddress": "B, Dundonald, BT16 1BH"}]
    assert not placeholder(same) and placeholder(mixed)


@pytest.mark.parametrize(
    "key, want",
    [("groundFloorApartment", ("flat", "apartment")), ("midTerrace", ("townhouse", "house")), ("semidetached", ("house", "house")),
     ("bungalow", ("house", "house")), ("site", ("land", None)), ("garage", ("other", None)), (None, (None, None))],
)
def test_kinds(key, want):
    assert kind({"key": key} if key else None) == want


def test_beds_from_the_short_text():
    assert beds("2 Bed Ground Floor Apartment") == 2 and beds("Studio Apartment") == 0 and beds("Apartment") is None


def test_homes_we_leave_out_and_rooms():
    assert to_listing(1, 2, home(1, status={"key": "saleAgreed"}), "buy", NOW) is None
    assert to_listing(1, 2, home(1, path="https://x.example/"), "buy", NOW) is None
    assert to_listing(1, 2, home(1, "rent"), "buy", NOW) is None
    poa = to_listing(1, 2, home(1, price={"priceOnApplication": True, "currencyCode": "GBP", "price": 5}), "buy", NOW)
    assert poa.price is None and poa.status == "Price on application"
    room = to_listing(1, 2, home(1, "rent", propertStyle={"key": "doubleRoom"}), "rent", NOW)
    assert room.type is None and room.tags == ["roomShare"]
    yearly = to_listing(1, 2, home(1, "rent", price={"rentFrequency": "YEARLY", "currencyCode": "GBP", "price": 9000}), "rent", NOW)
    assert yearly.price is None
    euro = to_listing(1, 2, home(1, price={"currencyCode": "EUR", "price": 300000}), "buy", NOW)
    assert (euro.price, euro.currency, euro.daysOnMarket, euro.beds, euro.baths) == (300000, "EUR", 9, 3, 1)
    dev = to_listing(1, 2, home(1, type="development", price={"currencyCode": "GBP", "minPrice": 200000, "maxPrice": 320000}), "buy", NOW)
    assert dev.units.minPrice == 200000 and dev.units.maxPrice == 320000 and "newHome" in dev.tags


# The request


def test_url_signature_and_filters():
    a = adapter(Answers())
    url = a.build_url("rent", RING, Filters(minPrice=500, maxPrice=1500, minBeds=2), NIR)
    q = {k: v[0] for k, v in parse_qs(urlsplit(url).query, keep_blank_values=True).items()}
    assert url.startswith(SEARCH + "?")
    assert q == {"category": "residential", "saleType": "rent", "currency": "GBP", "q": "", "format": "geoJson", "north": "54.600000",
                 "south": "54.550000", "east": "-5.900000", "west": "-5.950000", "zoom": "18", "minPrice": "500", "maxPrice": "1500", "minBeds": "2"}
    assert "currency=EUR" in a.build_url("buy", RING, Filters(), IE)
    assert sign("https://x/y?a=1", "k") == hmac.new(b"k", b"https://x/y?a=1", hashlib.sha256).hexdigest()
    assert len(INTEGRITY_KEY) == 25


async def test_each_request_is_signed():
    answers = Answers(answer(marker(54.57, -5.93, home(1))))
    homes, capped = await adapter(answers).search("buy", RING, BBOX, Filters(), NIR)
    url, body, headers = answers.asked[0]
    assert body is None and headers == {"X-API-Signature": sign(url, INTEGRITY_KEY)} and len(homes) == 1 and not capped


async def test_a_key_from_the_settings_wins():
    from dataclasses import replace

    answers = Answers(answer())
    await adapter(answers, replace(S, propertypal_key="new-key")).search("buy", RING, BBOX, Filters(), NIR)
    url, _, headers = answers.asked[0]
    assert headers["X-API-Signature"] == sign(url, "new-key")


async def test_homes_outside_the_ring_are_dropped_and_clusters_cap():
    answers = Answers(answer(marker(54.57, -5.93, home(1)), marker(54.70, -5.93, home(2)), marker(54.58, -5.92, units=12)))
    homes, capped = await adapter(answers).search("buy", RING, BBOX, Filters(), NIR)
    assert [h.id for h in homes] == ["propertypal:101"] and capped


@pytest.mark.parametrize(
    "reply, error",
    [((401, ""), SourceError), ((403, "<!DOCTYPE html><title>Just a moment...</title>"), Blocked), ((429, ""), Blocked),
     ((200, "<html>"), Blocked), ((200, "[]"), SourceError)],
)
async def test_refusals_and_failures(reply, error):
    with pytest.raises(error):
        await adapter(Answers(reply)).search("buy", RING, BBOX, Filters(), NIR)


async def test_the_chain_sends_the_signature(monkeypatch):
    sent = []

    async def fake_get(self, url, country, body=None, headers=None):
        sent.append((url, country, body, headers))
        return transport.Page(200, answer(marker(54.57, -5.93, home(1)))[1], self.name, 10)

    monkeypatch.setattr(transport.Direct, "get", fake_get)
    a = PropertyPalAdapter(httpx.AsyncClient(), S, clock=lambda: NOW)
    await a.search("buy", RING, BBOX, Filters(), NIR)
    url, country, body, headers = sent[0]
    assert country == "gb" and body is None and headers == {"X-API-Signature": sign(url, INTEGRITY_KEY)}
    await a.aclose()


# The regions and the service


def test_regions_and_settings():
    assert NIR.adapters == ["propertypal"] and NIR.currency == "GBP"
    assert (S.budget("propertypal"), S.pace("propertypal")) == ((150, "day"), 4.0)
    for f in ("objectType", "minBaths", "maxDays", "newHome", "roomShare", "student"):
        assert "propertypal" in CATALOGUE[f].sources


async def test_ireland_falls_through_to_propertypal_when_daft_is_paused():
    from fakes import FakeAdapter

    clock = FakeClock(NOW)
    answers = Answers(answer(marker(53.33, -6.27, home(1, displayAddress="1 X, Dublin 8, D08 X1Y2", price={"currencyCode": "EUR", "price": 400000}))))
    pp = PropertyPalAdapter(httpx.AsyncClient(), S, fetch=answers, clock=clock)
    deps = make_deps([FakeAdapter("daft", clock), pp], clock=clock)
    deps.limits.record_block("daft")
    res = await lookup(SearchRequest(region="ie", channel="buy", polygon=box(-6.30, 53.30, -6.25, 53.35)), "s", "1.1.1.1", deps)
    assert res.source == "propertypal" and res.listings[0].currency == "EUR" and len(answers.asked) == 1


def test_a_changed_key_is_a_refusal():
    from hah_listings.adapters.propertypal import PropertyPalAdapter
    assert PropertyPalAdapter.refused(401, "{}")
    assert PropertyPalAdapter.refused(403, "")
    assert not PropertyPalAdapter.refused(500, "{}")
