import asyncio

import httpx
import pytest
import respx

from fakes import make_deps
from hah_listings.bait import AddressBook, Rules, assess, street_of, words_key
from hah_listings.models import Filters, Listing, SearchRequest
from hah_listings.service import lookup
from hah_listings.store import Store

DATA = "https://data.test"
TEMPLATE = "Looking for a one bedroom that feels easy to love and easy to live in? This apartment puts you in the {} area of Austin"
MOJO = ("SCHEDULE A SHOWING ONLINE AT: showmojo.com/lrt/{} ---- REF: # A{} Refer this number when you reaching us about this AD. "
        "Please call / text 512-521-3014 Description: {}")


def test_words_key_ignores_what_changes_between_copies():
    assert words_key(TEMPLATE.format("Rainey Street")) == words_key(TEMPLATE.format("Plaza Saltillo"))
    a = words_key(MOJO.format("3c20be30b4", 1040, "Split by the serene creek"))
    assert a == words_key(MOJO.format("a50ead00b4", 136, "Welcome to HillTop, UT"))[: len(a)]
    assert a.startswith("ref refer this number")  # the ShowMojo link and its dashes are not words
    assert words_key("Available now!") is None  # too short to say two listings are one text
    assert words_key(None) is None


@pytest.mark.parametrize(
    "address,street",
    [("107 Rainey St", "107 rainey street"), ("301 W 29th St Unit D-203", "301 west 29th street"),
     ("1509 W 39th St #102", "1509 west 39th street"), ("3103-A Azalea Dr", "3103 azalea drive"),
     ("1110 W 22 1/2 St", None), ("Rainey St", None), (None, None)],
)
def test_street_of(address, street):
    assert street_of(address) == street


def _row(street, numbers, lon=-97.7385, lat=30.259):
    return [street, "Austin 78701", [[str(n), lon + i * 0.0002, lat] for i, n in enumerate(numbers)], [], 0]


def _data(router, shard=None, keys=None, manifest=True):
    router.get(f"{DATA}/regions.json").respond(200, json={"regions": [{"id": "us-tx", "path": "us-tx/v1"}, {"id": "gb", "path": "gb/v1"}]})
    find = {"addr": "geocode/addr/{key}.json", "addrKeys": "geocode/addr/keys/{c}.json"}
    router.get(f"{DATA}/us-tx/v1/manifest.json").respond(200, json={"geocode": {"find": find} if manifest else {}})
    router.get(f"{DATA}/gb/v1/manifest.json").respond(200, json={"geocode": {}})
    router.get(f"{DATA}/us-tx/v1/geocode/addr/keys/r.json").respond(200, json=keys or {"rai": 1})
    router.get(f"{DATA}/us-tx/v1/geocode/addr/rai.json").respond(200, json=shard if shard is not None else [_row("Rainey Street", [70, 71, 73, 74, 90, 91])])
    router.route(host="data.test").respond(404)  # every other file: none


@respx.mock
async def test_address_book_reads_our_own_address_files():
    _data(respx.mock)
    async with httpx.AsyncClient() as c:
        book = AddressBook(c, DATA, lambda: 0.0)
        assert await book.check("us-tx", "70 rainey street", -97.7385, 30.259) is True
        assert await book.check("us-tx", "107 rainey street", -97.7385, 30.259) is False
        assert await book.check("us-tx", "107 rainey street", -96.0, 30.259) is None  # that street isn't near here
        assert await book.check("us-tx", "5 other street", -97.7385, 30.259) is None  # no such street in our data
        assert await book.check("gb", "1 rainey street", -1.5, 53.8) is None  # a region without address files


@respx.mock
async def test_address_book_follows_split_keys_and_needs_enough_numbers():
    _data(respx.mock, keys={"rai": -1, "rain": 1})
    respx.get(f"{DATA}/us-tx/v1/geocode/addr/rain.json").respond(200, json=[_row("Rainey Street", [70, 71])])
    async with httpx.AsyncClient() as c:
        # a street with two numbers in our data can't say a third isn't real
        assert await AddressBook(c, DATA, lambda: 0.0).check("us-tx", "107 rainey street", -97.7385, 30.259) is None


class Book:
    """Addresses we know, by street ("107 rainey street"): True real, False not."""

    def __init__(self, known):
        self.known, self.asked = known, []

    async def check(self, region, street, lon, lat):
        self.asked.append(street)
        return self.known.get(street)


def _rental(i, address, remarks="", price=1000.0, beds=1.0, zip_code="78702"):
    return Listing(id=f"redfin:{i}", lat=30.26, lon=-97.73, url=f"https://www.redfin.com/h/{i}", source="redfin", price=price,
                   pricePeriod="month", beds=beds, address=address, remarks=remarks, extra={"zip": zip_code})


NAMES = ["Oak", "Elm", "Ash", "Fir", "Yew", "Bay", "Box", "Gum", "Ivy", "Lime", "Pine", "Rose"]


def _market(n=10, start=100, price=1500.0, **kw):
    return [_rental(start + i, f"{200 + i} {NAMES[i]} St", f"{NAMES[i]} Street: a home of its own, with a yard and a porch and a kitchen", price, **kw)
            for i in range(n)]


async def test_copied_words_at_addresses_that_mostly_dont_exist():
    copies = [_rental(i, f"{10 + i} Fake St", TEMPLATE.format(f"Area {i}")) for i in range(6)]
    known = {f"{10 + i} fake street": i == 0 for i in range(6)}  # one of six is a real address
    found = await assess(copies + _market(), "us-tx", Store(), Book(known), 5)
    assert set(found) == {h.id for h in copies}  # the real one too: it's the same ad
    assert found["redfin:1"] == {"copies": 6, "copiesNotFound": 0.83, "notFound": True, "rentShare": 0.67}
    assert "notFound" not in found["redfin:0"]


async def test_copied_words_at_real_addresses_are_a_landlords_own():
    reused = [_rental(i, f"{10 + i} Oak St", "Full Size Washer/Dryer and hookups Hardwoods, Granite countertops, fenced yard") for i in range(8)]
    known = {f"{10 + i} oak street": True for i in range(8)}
    assert await assess(reused + _market(), "us-tx", Store(), Book(known), 5) == {}


async def test_one_missing_address_needs_a_rent_far_below_the_areas():
    homes = _market() + [_rental(1, "2004 Myron Dr", "Prime location close to Rex Hospital, the museum and the park", 700),
                         _rental(2, "7 Nowhere Ln", "A brand new building, the first homes in it are ready now", 1450)]
    found = await assess(homes, "us-tx", Store(), Book({"2004 myron drive": False, "7 nowhere lane": False}), 5)
    assert found == {"redfin:1": {"notFound": True, "rentShare": 0.47}}  # the new building's rent is the area's


async def test_cheap_alone_or_too_few_rents_say_nothing():
    cheap_real = _market() + [_rental(1, "9 Real Ave", "Below market for a quick move in, owner managed home", 500)]
    assert await assess(cheap_real, "us-tx", Store(), Book({"9 real avenue": True}), 5) == {}
    few = _market(3) + [_rental(1, "2004 Myron Dr", "Prime location close to Rex Hospital, the museum", 500)]
    assert await assess(few, "us-tx", Store(), Book({"2004 myron drive": False}), 5) == {}


async def test_addresses_are_checked_once_and_groups_grow_across_lookups():
    store, book = Store(), Book({f"{10 + i} fake street": False for i in range(6)})
    copies = [_rental(i, f"{10 + i} Fake St", TEMPLATE.format(f"Area {i}")) for i in range(6)]
    assert await assess(copies[:3], "us-tx", store, book, 5) == {}  # three copies: not yet many
    found = await assess(copies[3:], "us-tx", store, book, 5)
    assert set(found) == {"redfin:3", "redfin:4", "redfin:5"} and found["redfin:3"]["copies"] == 6
    await assess(copies, "us-tx", store, book, 5)
    assert sorted(book.asked) == sorted(known for known in book.known)  # each address once


async def test_a_slow_address_check_is_left_for_next_time():
    class Slow(Book):
        async def check(self, region, street, lon, lat):
            await asyncio.sleep(5)
            return False

    store = Store()
    assert await assess([_rental(1, "2004 Myron Dr", "Prime location close to Rex Hospital, the museum", 500)], "us-tx", store, Slow({}), 0.05) == {}
    assert store.get_addresses("us-tx", ["2004 myron drive"]) == {}  # not remembered as checked


async def test_only_rentals_are_checked():
    sale = _rental(1, "107 Rainey St", TEMPLATE.format("Rainey")).model_copy(update={"pricePeriod": None})
    book = Book({})
    assert await assess([sale], "us-tx", Store(), book, 5) == {} and book.asked == []


def test_rules_defaults():
    r = Rules()
    assert (r.min_copies, r.missing_share, r.cheap, r.min_rents) == (5, 0.5, 0.6, 8)


async def test_lookup_tags_bait_and_hides_it_when_asked():
    deps = make_deps()
    copies = [_rental(i, f"{10 + i} Fake St", TEMPLATE.format(f"Area {i}")).model_copy(update={"lat": 32.77 + i * 0.001, "lon": -79.93})
              for i in range(6)]
    market = [h.model_copy(update={"lat": 32.78, "lon": -79.92}) for h in _market()]
    deps.adapters["redfin"].homes = copies + market
    deps.addresses = Book({f"{10 + i} fake street": False for i in range(6)})
    poly = {"type": "Polygon", "coordinates": [[[-79.95, 32.75], [-79.90, 32.75], [-79.90, 32.80], [-79.95, 32.80], [-79.95, 32.75]]]}

    def rent(**more):
        return SearchRequest(region="us-sc", channel="rent", polygon=poly, filters=Filters(more=more or None))

    shown = await lookup(rent(), "s1", "1.1.1.1", deps)
    bait = [h for h in shown.listings if "bait" in (h.tags or [])]
    assert len(bait) == 6 and bait[0].extra["bait"]["copies"] == 6 and bait[0].extra["zip"] == "78702"
    hidden = await lookup(rent(bait="hide"), "s1", "1.1.1.1", deps)
    assert len(hidden.listings) == 10 and hidden.without == {"bait": 6}
    # the cache keeps what the source said: the check is made again on each lookup, on what's known then
    assert all('"bait"' not in raw for (raw,) in deps.store._run("SELECT listings FROM cells"))


async def test_lookup_survives_a_failing_check():
    class Broken(Book):
        async def check(self, region, street, lon, lat):
            raise RuntimeError("data host down")

    deps = make_deps()
    deps.adapters["redfin"].homes = [_rental(1, "107 Rainey St", TEMPLATE.format("Rainey")).model_copy(update={"lat": 32.77, "lon": -79.93})]
    deps.addresses = Broken({})
    poly = {"type": "Polygon", "coordinates": [[[-79.95, 32.75], [-79.90, 32.75], [-79.90, 32.80], [-79.95, 32.80], [-79.95, 32.75]]]}
    r = await lookup(SearchRequest(region="us-sc", channel="rent", polygon=poly), "s1", "1.1.1.1", deps)
    assert [h.id for h in r.listings] == ["redfin:1"] and "bait" not in (r.listings[0].tags or [])


@respx.mock
async def test_a_lookup_that_gives_up_doesnt_spoil_a_shared_fetch():
    _data(respx.mock)
    gate = asyncio.Event()

    async def slow(request):
        await gate.wait()
        return httpx.Response(200, json=[_row("Rainey Street", [70, 71, 73, 74, 90, 91])])

    respx.get(f"{DATA}/us-tx/v1/geocode/addr/rai.json").mock(side_effect=slow)
    async with httpx.AsyncClient() as c:
        book = AddressBook(c, DATA, lambda: 0.0)
        first = asyncio.ensure_future(book.check("us-tx", "107 rainey street", -97.7385, 30.259))
        second = asyncio.ensure_future(book.check("us-tx", "70 rainey street", -97.7385, 30.259))
        await asyncio.sleep(0.05)
        first.cancel()  # its lookup's budget ran out
        await asyncio.sleep(0)
        gate.set()
        assert await second is True


@respx.mock
async def test_a_failing_data_host_pauses_the_checks():
    now = [0.0]
    respx.get(f"{DATA}/regions.json").respond(503)
    async with httpx.AsyncClient() as c:
        book = AddressBook(c, DATA, lambda: now[0])
        with pytest.raises(httpx.HTTPStatusError):
            await book.check("us-tx", "107 rainey street", -97.7385, 30.259)
        calls = respx.calls.call_count
        assert await book.check("us-tx", "107 rainey street", -97.7385, 30.259) is None
        assert respx.calls.call_count == calls  # nothing asked while paused
        now[0] = 301
        with pytest.raises(httpx.HTTPStatusError):
            await book.check("us-tx", "107 rainey street", -97.7385, 30.259)
