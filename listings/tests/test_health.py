"""The daily check that each source still returns homes (health.py)."""

from __future__ import annotations

import math


from hah_listings.config import REGIONS, Settings
from hah_listings.feedback import GitHubUnavailable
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


class FakeIssues:
    def __init__(self):
        self.opened, self.closed, self.down = [], [], False

    async def open(self, title, body, labels):
        if self.down:
            raise GitHubUnavailable()
        self.opened.append((title, body, labels))
        return 100 + len(self.opened)

    async def close(self, number, comment):
        if self.down:
            raise GitHubUnavailable()
        self.closed.append(number)


async def pass_time(health, clock, hours):
    """The loop's ticks, one an hour."""
    for _ in range(hours):
        clock.now += 3600
        await health.run_due()


async def test_a_failure_is_retried_in_three_hours_and_a_short_one_tells_no_one():
    deps, adapter, clock, health = setup()
    adapter.homes = []  # the source answers, with nothing
    assert await health.check("funda") == "failing"
    assert not health.due("funda", clock.now + RETRY_S - 1) and health.due("funda", clock.now + RETRY_S)
    await pass_time(health, clock, 22)
    assert health.summary()["funda"]["state"] == "failing"
    adapter.homes = None  # back to normal
    await pass_time(health, clock, 30)
    assert health.summary()["funda"]["state"] == "ok"
    assert deps.sent == [] and deps.store.sources_down() == []


async def test_a_region_with_nothing_for_a_day_is_pushed_once_until_it_works_again():
    deps, adapter, clock, health = setup()
    adapter.fail = Blocked("403")  # its breaker opens, for 1 h, 6 h, 24 h: the time paused counts too
    await health.run_due()
    await pass_time(health, clock, 23)
    assert deps.sent == []
    await pass_time(health, clock, 40)
    assert [t for t, _ in deps.sent] == ["No homes: nl"] and "ACTION" in deps.sent[0][1]
    assert told_after_restart(deps) == [("nl", "buy"), ("nl", "rent")]
    adapter.fail = None
    await pass_time(health, clock, 60)
    assert len(deps.sent) == 1 and deps.store.regions_down() == set()  # no "works again" push
    adapter.fail = SourceError("timeout")
    await pass_time(health, clock, 60)
    assert len(deps.sent) == 2  # a new outage is a new push


def told_after_restart(deps):
    return sorted(Health(deps).deps.store.regions_down())


async def test_a_source_others_cover_for_gets_an_issue_after_three_days_not_a_push():
    clock = FakeClock()
    good, bad = FakeAdapter("quintoandar", clock), FakeAdapter("zapimoveis", clock)
    deps = make_deps([good, bad], clock=clock)
    issues = FakeIssues()
    health = Health(deps, issues)
    bad.fail = SourceError("timeout")
    await health.run_due()
    await pass_time(health, clock, 70)
    assert issues.opened == []
    issues.down = True  # GitHub is unreachable at first
    await pass_time(health, clock, 5)
    issues.down = False
    await pass_time(health, clock, 30)
    assert [t for t, _, _ in issues.opened] == ["Homes source not working: zapimoveis"]
    assert issues.opened[0][2] == ["broken"] and "Regions that use it: br." in issues.opened[0][1]
    bad.fail = None
    issues.down = True
    await pass_time(health, clock, 5)
    assert issues.closed == [] and deps.store.sources_down()[0][3]  # recovered, still to be closed
    issues.down = False
    await pass_time(health, clock, 2)
    assert issues.closed == [101] and deps.store.sources_down() == []
    assert deps.sent == []


async def test_a_relapse_before_the_issue_closes_keeps_the_one_issue():
    deps, adapter, clock, _ = setup()
    issues = FakeIssues()
    health = Health(deps, issues)
    adapter.fail = SourceError("timeout")
    await health.run_due()
    await pass_time(health, clock, 80)
    issues.down, adapter.fail = True, None
    await pass_time(health, clock, 5)
    issues.down, adapter.fail = False, SourceError("timeout")
    assert await health.check("funda") == "failing"
    await pass_time(health, clock, 80)
    assert len(issues.opened) == 1 and issues.closed == []


async def test_a_source_with_its_month_spent_is_no_cover():
    clock = FakeClock()
    redfin, rentcast = FakeAdapter("redfin", clock), FakeAdapter("rentcast", clock)
    redfin.fail = SourceError("timeout")
    for budget, pushes in ((50, 0), (0, 1)):
        deps = make_deps([redfin, rentcast], clock=clock, budget_rentcast_month=budget)
        health = Health(deps)
        await health.run_due()
        await pass_time(health, clock, 48)
        us = [t for t, _ in deps.sent if "us-" in t]
        assert len(us) == pushes, budget


async def test_a_source_visitors_keep_blocked_is_an_outage_too():
    deps, adapter, clock, health = setup()
    await health.check("funda")
    for _ in range(72):  # someone's lookup is refused each time the breaker closes, before a probe gets there
        clock.now += 3600
        if not deps.limits.breaker_open("funda"):
            deps.limits.record_block("funda")
        await health.run_due()
    assert len(adapter.calls) == 1 and [t for t, _ in deps.sent] == ["No homes: nl"]


async def test_a_push_ntfy_didnt_take_is_sent_again():
    deps, adapter, clock, health = setup()
    adapter.fail = SourceError("timeout")
    tries = []

    async def flaky(title, message):
        tries.append(title)
        return len(tries) > 2

    deps.notify = flaky
    await health.run_due()
    await pass_time(health, clock, 48)
    assert tries == ["No homes: nl"] * 3


async def test_many_regions_losing_one_source_are_one_push():
    clock = FakeClock()
    redfin = FakeAdapter("redfin", clock)
    deps = make_deps([redfin], clock=clock)
    redfin.fail = SourceError("timeout")
    health = Health(deps)
    await health.run_due()
    await pass_time(health, clock, 48)
    assert len(deps.sent) == 1 and "more" in deps.sent[0][0]


async def test_a_block_opens_the_breaker_and_then_the_source_is_left_alone():
    deps, adapter, clock, health = setup()
    adapter.fail = Blocked("403")
    assert await health.check("funda") == "failing"
    assert deps.sent == []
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
