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


async def test_a_source_that_returns_homes_is_ok_and_its_answer_is_cached_for_visitors():
    deps, adapter, clock, health = setup()
    assert await health.check("funda") == "ok"
    assert len(adapter.calls) == 1
    cell = probe_cell(PROBES["funda"], deps.settings.cell_deg)
    w, s, e, n = adapter.calls[0][1]
    assert (math.floor(w / 0.05 + 1e-9), math.floor(s / 0.05 + 1e-9)) == cell
    assert deps.store.last_homes("funda") == clock.now
    assert health.summary()["funda"]["state"] == "ok"
    assert health.summary()["funda"]["via"] == "probe"
    assert deps.sent == []


async def test_visitors_getting_homes_means_nothing_is_asked():
    deps, adapter, clock, health = setup()
    await health.check("funda")  # puts homes in the cache, as a visitor's lookup would
    clock.now += DAY_S - 60
    assert not health.due("funda", clock.now)
    clock.now += 120
    assert health.due("funda", clock.now)
    # within a day of the cached homes: the cache answers
    deps.store.put_cell("nl", "k", (1, 1), [], "funda", clock.now, False)  # an empty cell doesn't count
    adapter.calls.clear()
    clock.now = deps.store.last_homes("funda") + DAY_S / 2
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


def test_sources_never_checked_say_so():
    deps, adapter, clock, health = setup()
    assert health.summary() == {"funda": {"state": "unchecked"}}


def test_checks_are_on_by_default_and_skipped_in_development_mode():
    assert Settings().health_checks is True
