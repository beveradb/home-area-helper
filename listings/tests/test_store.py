from fakes import T0, FakeClock
from hah_listings.models import Listing
from hah_listings.store import Store


def home(i=1):
    return Listing(id=f"t:{i}", lat=32.7, lon=-79.9, url="https://example.test", source="t", price=5)


def test_cell_round_trip():
    store = Store()
    assert store.get_cell("us-sc", "buy|", (1, 2)) is None
    store.put_cell("us-sc", "buy|", (1, 2), [home(1), home(2)], "redfin", 123.0, True)
    cell = store.get_cell("us-sc", "buy|", (1, 2))
    assert [h.id for h in cell.listings] == ["t:1", "t:2"]
    assert cell.listings[0].price == 5 and cell.listings[0].beds is None
    assert (cell.source, cell.fetched_at, cell.capped) == ("redfin", 123.0, True)
    assert store.get_cell("us-sc", "rent|", (1, 2)) is None
    assert store.get_cell("us-sc", "buy|", (2, 1)) is None
    store.put_cell("us-sc", "buy|", (1, 2), [], "realtor", 200.0, False)
    assert store.get_cell("us-sc", "buy|", (1, 2)).source == "realtor"


def test_counters():
    store = Store()
    assert store.get("ip:1.2.3.4", "2026-11-30") == 0
    assert store.incr("ip:1.2.3.4", "2026-11-30") == 1
    assert store.incr("ip:1.2.3.4", "2026-11-30", by=3) == 4
    assert store.get("ip:1.2.3.4", "2026-11-30") == 4
    assert store.get("ip:1.2.3.4", "2026-12-01") == 0


def test_breaker_state():
    store = Store()
    assert store.get_breaker("redfin") == (0, 0.0)
    store.set_breaker("redfin", 2, 500.0)
    assert store.get_breaker("redfin") == (2, 500.0)


def test_seen_token_records():
    store = Store()
    assert store.seen_token("abc") is False
    assert store.seen_token("abc") is True
    assert store.seen_token("def") is False


def test_purge():
    clock = FakeClock()
    store = Store(clock=clock)
    store.put_cell("us-sc", "buy|", (1, 1), [home()], "redfin", T0 - 8 * 86400, False)
    store.put_cell("us-sc", "buy|", (2, 2), [home()], "redfin", T0 - 6 * 86400, False)
    clock.now = T0 - 15 * 86400
    store.incr("ip:old", "d")
    store.seen_token("old")
    store.log("old line")
    clock.now = T0 - 86400
    store.incr("ip:new", "d")
    store.seen_token("new")
    store.log("new line")
    store.purge(T0)
    assert store.get_cell("us-sc", "buy|", (1, 1)) is None
    assert store.get_cell("us-sc", "buy|", (2, 2)) is not None
    assert (store.get("ip:old", "d"), store.get("ip:new", "d")) == (0, 1)
    assert store.seen_token("old") is False and store.seen_token("new") is True
    assert store.log_lines() == ["new line"]


def test_file_store_persists(tmp_path):
    path = str(tmp_path / "listings.sqlite")
    first = Store(path)
    first.incr("budget:redfin", "2026-11-30")
    first.close()
    assert Store(path).get("budget:redfin", "2026-11-30") == 1


def test_has_token_does_not_record():
    store = Store()
    assert store.has_token("abc") is False
    assert store.has_token("abc") is False
    assert store.seen_token("abc") is False
    assert store.has_token("abc") is True


def test_store_is_usable_from_other_threads(tmp_path):
    from concurrent.futures import ThreadPoolExecutor

    store = Store(str(tmp_path / "t.sqlite"))
    with ThreadPoolExecutor(8) as pool:
        list(pool.map(lambda i: store.incr("n", "w"), range(200)))
        cells = list(pool.map(lambda i: store.put_cell("us-sc", "buy|", (i, 0), [home(i)], "t", 1.0, False), range(20)))
    assert store.get("n", "w") == 200 and len(cells) == 20
    assert store.get_cell("us-sc", "buy|", (7, 0)).listings[0].id == "t:7"
