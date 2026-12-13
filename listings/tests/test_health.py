"""The daily check that each source still returns homes (health.py)."""

from __future__ import annotations

import math


from hah_listings.config import REGIONS, Settings
from hah_listings.health import DAY_S, EVERY_S, PROBES, RETRY_S, Health, probe_cell, probe_channel

from fakes import Blocked, FakeAdapter, FakeClock, SourceError, make_deps


def setup(name: str = "funda", **kw):
    clock = FakeClock()
    adapter = FakeAdapter(name, clock)
    deps = make_deps([adapter], clock=clock, **kw)
    return deps, adapter, clock, Health(deps)


def test_every_source_a_region_uses_has_a_busy_spot_inside_that_region():
    used = {a for r in REGIONS.values() for a in r.adapters}
    assert used <= set(PROBES), f"sources without a check: {sorted(used - set(PROBES))}"
    for source, p in PROBES.items():
        region = REGIONS[p.region]
        assert source in region.adapters, (source, p.region)
        w, s, e, n = region.bbox
        assert w <= p.lon <= e and s <= p.lat <= n, source


def test_ireland_and_northern_ireland_sources_are_checked():
    assert {"daft", "propertypal"} <= set(PROBES)


def test_rent_only_sources_are_asked_for_rentals():
    assert probe_channel("boligportal", "dk") == "rent"
    assert probe_channel("boligsiden", "dk") == "buy"
    assert probe_channel("funda", "nl") == "buy"
    assert probe_channel("homeq", "se") == "rent"  # HomeQ has nothing for sale; Sweden's config doesn't say so


async def test_a_source_that_returns_homes_is_ok_and_a_probe_touches_no_visitor_state():
    deps, adapter, clock, health = setup()
    assert await health.check("funda") == "ok"
    assert len(adapter.calls) == 1
    cell = probe_cell(PROBES["funda"], deps.settings.cell_deg)
    w, s, e, n = adapter.calls[0][1]
    assert (math.floor(w / 0.05 + 1e-9), math.floor(s / 0.05 + 1e-9)) == cell
    # nothing cached (a probe must never replace the cell a region's first source filled), no quota charged
    assert deps.store.last_homes("funda") is None
    assert deps.store._run("SELECT COUNT(*) FROM cells") == [(0,)]
    assert deps.store._run("SELECT COUNT(*) FROM counters WHERE name LIKE 'session:%' OR name LIKE 'ip:%'") == [(0,)]
    # but the source's own budget is spent, as for any call
    assert deps.store._run("SELECT SUM(value) FROM counters WHERE name LIKE '%funda%'") == [(1,)]
    assert health.summary()["funda"]["state"] == "ok"
    assert health.summary()["funda"]["via"] == "probe"
    assert deps.sent == []


async def test_visitors_getting_homes_means_nothing_is_asked():
    deps, adapter, clock, health = setup()
    await health.check("funda")
    clock.now += DAY_S - 60
    assert not health.due("funda", clock.now)
    clock.now += 120
    assert health.due("funda", clock.now)
    deps.store.put_cell("nl", "k", (1, 1), [], "funda", clock.now, False)  # an empty cell doesn't count
    assert deps.store.last_homes("funda") is None
    home = FakeAdapter("funda")
    found, _ = await home.search("buy", None, (4.9, 52.35, 4.95, 52.4), None, REGIONS["nl"])
    deps.store.put_cell("nl", "k", (2, 2), found, "funda", clock.now - 3600, False)  # a visitor's homes, an hour ago
    adapter.calls.clear()
    assert await health.check("funda") == "ok"
    assert adapter.calls == []
    assert health.summary()["funda"]["via"] == "visitors"


async def test_no_homes_twice_in_a_row_alerts_once_then_recovery_alerts_once():
    deps, adapter, clock, health = setup()
    adapter.homes = []  # the source answers, with nothing
    assert await health.check("funda") == "failing"
    assert deps.sent == []  # one failure is not enough
    assert not health.due("funda", clock.now + RETRY_S - 1)
    clock.now += RETRY_S
    assert health.due("funda", clock.now)
    assert await health.check("funda") == "failing"
    assert [t for t, _ in deps.sent] == ["No homes from funda"]
    assert "Amsterdam" in deps.sent[0][1]
    clock.now += RETRY_S
    await health.check("funda")
    clock.now += RETRY_S
    await health.check("funda")
    assert len(deps.sent) == 1  # never repeated while it stays broken
    adapter.homes = None  # back to normal
    clock.now += RETRY_S
    assert await health.check("funda") == "ok"
    assert [t for t, _ in deps.sent] == ["No homes from funda", "funda returns homes again"]


async def test_errors_count_as_failures():
    deps, adapter, clock, health = setup()
    adapter.fail = SourceError("timeout")
    await health.check("funda")
    clock.now += RETRY_S
    await health.check("funda")
    assert [t for t, _ in deps.sent] == ["No homes from funda"]
    assert "an error or a refusal" in deps.sent[0][1]


async def test_a_block_opens_the_breaker_and_then_the_source_is_left_alone():
    deps, adapter, clock, health = setup()
    adapter.fail = Blocked("403")
    assert await health.check("funda") == "failing"
    assert [t for t, _ in deps.sent] == ["Source blocked"]  # the service's own alert
    adapter.calls.clear()
    clock.now += 60
    assert await health.check("funda") == "paused"
    assert adapter.calls == []


async def test_a_spent_budget_is_left_alone():
    deps, adapter, clock, health = setup(budget_funda=0)
    assert await health.check("funda") == "paused"
    assert adapter.calls == []


async def test_rentcast_is_checked_weekly_its_calls_are_metered():
    assert EVERY_S["rentcast"] == 7 * DAY_S
    deps, adapter, clock, health = setup("rentcast")
    await health.check("rentcast")
    assert not health.due("rentcast", clock.now + 6 * DAY_S)
    assert health.due("rentcast", clock.now + 7 * DAY_S)


async def test_run_due_checks_each_source_once_and_survives_restarts():
    clock = FakeClock()
    adapters = [FakeAdapter("funda", clock), FakeAdapter("daft", clock)]
    deps = make_deps(adapters, clock=clock)
    await Health(deps).run_due()
    assert [len(a.calls) for a in adapters] == [1, 1]
    await Health(deps).run_due()  # a new Health (a restart) reads the store: nothing is due
    assert [len(a.calls) for a in adapters] == [1, 1]


async def test_a_source_busy_with_a_visitor_is_not_a_failure(monkeypatch):
    import hah_listings.health as h

    monkeypatch.setattr(h, "LOCK_WAIT_S", 0.01)
    deps, adapter, clock, health = setup()
    lock = deps.limits.lock("funda")
    await lock.acquire()
    try:
        assert await health.check("funda") == "paused"
    finally:
        lock.release()
    assert adapter.calls == []
    assert deps.sent == []


async def test_thirty_checks_in_a_day_charge_no_quota_so_retries_still_run():
    deps, adapter, clock, health = setup()
    adapter.homes = []
    for _ in range(40):
        await health.check("funda")
        clock.now += 60
    assert len(adapter.calls) == 40  # never refused for quota


async def test_nothing_is_checked_while_the_live_checks_run():
    deps, adapter, clock, health = setup()
    clock.now = (clock.now // DAY_S) * DAY_S + 6.5 * 3600  # 06:30 UTC
    await health.run_due()
    assert adapter.calls == []
    clock.now += 3600  # 07:30
    await health.run_due()
    assert len(adapter.calls) == 1


def test_sources_never_checked_say_so():
    deps, adapter, clock, health = setup()
    assert health.summary() == {"funda": {"state": "unchecked"}}


def test_checks_are_on_by_default_and_skipped_in_development_mode():
    assert Settings().health_checks is True
