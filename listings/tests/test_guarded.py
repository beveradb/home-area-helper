"""The guard on metered APIs (guarded.py): every answer recorded and reused, our caps below the
provider's, a ledger, no retries, and a 429 closes the API until next month."""

import asyncio
from datetime import datetime, timezone

import httpx
import pytest
from fastapi.testclient import TestClient

from fakes import make_deps
from hah_listings.app import create_app
from hah_listings.config import Settings
from hah_listings.guarded import GuardRefused, Guarded, UpstreamError, next_month_start, request_key, traveltime_hits
from hah_listings.store import Store

NOW = datetime(2027, 1, 14, 12, tzinfo=timezone.utc).timestamp()


def search(i: int = 0, minutes: int = 30) -> dict:
    return {"arrival_searches": [{"id": f"s{i}", "coords": {"lat": 52.09, "lng": 5.11 + i / 1000},
                                  "transportation": {"type": "public_transport"},
                                  "arrival_time": "2027-01-19T09:00:00+01:00", "travel_time": minutes * 60}]}


class Upstream:
    """A fake TravelTime: counts calls, answers with what it's told."""

    def __init__(self, status: int = 200):
        self.status = status
        self.calls: list[dict] = []

    async def __call__(self, endpoint: str, body: dict, accept: str) -> httpx.Response:
        self.calls.append(body)
        return httpx.Response(self.status, content=b'{"type":"FeatureCollection","features":[]}',
                              headers={"content-type": accept})


def make_guard(up: Upstream, clock=lambda: NOW, **settings) -> tuple[Guarded, Store, list]:
    store = Store(clock=clock)
    alerts: list = []

    async def notify(title, message):
        alerts.append(title)

    async def no_sleep(_):
        return None

    s = Settings(**{"guard_traveltime_day": 10, "guard_traveltime_month": 90, **settings})
    return Guarded("traveltime", store, s, up, clock, notify, sleep=no_sleep), store, alerts


def run(coro):
    return asyncio.run(coro)


def test_hits_are_counted_per_search():
    assert traveltime_hits(search()) == 1
    assert traveltime_hits({"arrival_searches": [search(1)["arrival_searches"][0]] * 3, "departure_searches": [{}]}) == 4
    assert traveltime_hits({"arrival_searches": {"many_to_one": [{}, {}], "one_to_many": [{}]}}) == 3
    assert traveltime_hits({}) == 0


def test_the_same_request_is_answered_from_the_record():
    up = Upstream()
    g, store, _ = make_guard(up)
    a = run(g.call("time-map", search(), accept="application/geo+json", charge=1))
    # the same body, keys in another order: one request
    reordered = {"arrival_searches": [dict(reversed(list(search()["arrival_searches"][0].items())))]}
    b = run(g.call("time-map", reordered, accept="application/geo+json", charge=1))
    assert (a.cached, a.charged, b.cached, b.charged) == (False, 1, True, 0)
    assert len(up.calls) == 1 and b.body == a.body
    assert g.usage()["day"]["used"] == 1 and g.usage()["cached"] == 1
    # another format or endpoint is another request
    assert request_key("traveltime", "time-map", search(), "application/json") != request_key("traveltime", "time-map", search(), "application/geo+json")


def test_daily_and_monthly_caps_refuse_before_anything_is_sent():
    up = Upstream()
    g, store, _ = make_guard(up, guard_traveltime_day=3)
    for i in range(3):
        run(g.call("time-map", search(i), accept="application/json", charge=1))
    with pytest.raises(GuardRefused) as e:
        run(g.call("time-map", search(9), accept="application/json", charge=1))
    assert e.value.reason == "day" and len(up.calls) == 3
    # the next day allows more, until the month's cap
    clock = [NOW + 86400]
    g2, store2, alerts = make_guard(up, clock=lambda: clock[0], guard_traveltime_day=10, guard_traveltime_month=5)
    for i in range(5):
        run(g2.call("time-map", search(10 + i), accept="application/json", charge=1))
    with pytest.raises(GuardRefused) as e:
        run(g2.call("time-map", search(20), accept="application/json", charge=1))
    assert e.value.reason == "month"
    assert alerts == ["traveltime: 80% of this month's cap"]
    # a request worth more than what's left is refused whole
    g3, _, _ = make_guard(up, guard_traveltime_day=2)
    with pytest.raises(GuardRefused):
        run(g3.call("time-map", search(30), accept="application/json", charge=3))


def test_a_429_is_never_retried_and_closes_the_api_until_next_month():
    up = Upstream(status=429)
    g, store, alerts = make_guard(up)
    with pytest.raises(UpstreamError):
        run(g.call("time-map", search(), accept="application/json", charge=1))
    assert len(up.calls) == 1  # once
    with pytest.raises(GuardRefused) as e:
        run(g.call("time-map", search(1), accept="application/json", charge=1))
    assert e.value.reason == "closed" and len(up.calls) == 1
    assert g.usage()["closedUntil"] == next_month_start(NOW)
    assert alerts and "429" in alerts[0]
    # the failed call is in the ledger and was charged; nothing was recorded as an answer
    (row,) = store.api_calls("traveltime")
    assert row[2] == 1 and row[3] == 429 and g.usage()["cached"] == 0


def test_monthly_counts_survive_the_store_purge():
    up = Upstream()
    g, store, _ = make_guard(up)
    run(g.call("time-map", search(), accept="application/json", charge=1))
    store.purge(NOW + 20 * 86400)  # a quiet fortnight and more
    assert store.get("guard:traveltime", "2027-01") == 1
    assert store.api_cache_count("traveltime") == 1


def test_next_month_start():
    assert next_month_start(datetime(2027, 12, 31, 23, tzinfo=timezone.utc).timestamp()) == datetime(2028, 1, 1, tzinfo=timezone.utc).timestamp()


def test_the_endpoints_are_for_the_operator_only():
    up = Upstream()
    deps = make_deps(None, dev=True, session_key="k", admin_token="secret-token")
    g = Guarded("traveltime", deps.store, deps.settings, up, deps.clock, None)
    client = TestClient(create_app(deps=deps, guard=g), headers={"CF-Connecting-IP": "203.0.113.7"})
    assert client.post("/v1/traveltime/time-map", json=search()).status_code == 403
    assert client.post("/v1/traveltime/time-map", json=search(), headers={"Authorization": "Bearer wrong"}).status_code == 403
    auth = {"Authorization": "Bearer secret-token", "Accept": "application/geo+json"}
    assert client.post("/v1/traveltime/routes", json=search(), headers=auth).status_code == 404
    assert client.post("/v1/traveltime/time-map", json={"nothing": 1}, headers=auth).status_code == 400
    r1 = client.post("/v1/traveltime/time-map", json=search(), headers=auth)
    r2 = client.post("/v1/traveltime/time-map", json=search(), headers=auth)
    assert (r1.status_code, r1.headers["X-Guard-Cached"], r2.headers["X-Guard-Cached"]) == (200, "0", "1")
    assert len(up.calls) == 1
    u = client.get("/v1/traveltime/usage", headers=auth).json()
    assert u["day"] == {"used": 1, "cap": 10} and u["cached"] == 1 and len(u["recent"]) == 1
    # without an admin token configured, no one is the operator
    deps2 = make_deps(None, dev=True, session_key="k")
    c2 = TestClient(create_app(deps=deps2, guard=g), headers={"CF-Connecting-IP": "203.0.113.7"})
    assert c2.post("/v1/traveltime/time-map", json=search(), headers={"Authorization": "Bearer "}).status_code == 403


def test_a_cancelled_call_is_recorded_and_stays_charged():
    async def hang(endpoint, body, accept):
        await asyncio.sleep(10)

    g, store, _ = make_guard(hang)

    async def go():
        task = asyncio.create_task(g.call("time-map", search(), accept="application/json", charge=1))
        await asyncio.sleep(0.01)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task

    run(go())
    (row,) = store.api_calls("traveltime")
    assert row[2] == 1 and row[3] is None and row[4].startswith("cancelled")
    assert g.usage()["day"]["used"] == 1


def test_a_failing_alert_changes_nothing():
    up = Upstream(status=429)
    g, store, _ = make_guard(up)

    async def broken(title, message):
        raise RuntimeError("ntfy down")

    g.notify = broken
    with pytest.raises(UpstreamError):  # still the upstream's error, not the alert's
        run(g.call("time-map", search(), accept="application/json", charge=1))
    assert g.usage()["closedUntil"] is not None
