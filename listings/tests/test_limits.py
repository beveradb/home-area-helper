from dataclasses import replace

import pytest

from fakes import FakeClock
from hah_listings.config import Settings
from hah_listings.limits import Limits, QuotaExceeded, RateLimiter
from hah_listings.store import Store


def make(**overrides):
    clock = FakeClock()
    s = replace(Settings(), **overrides)
    return Limits(Store(clock=clock), s, clock=clock, sleep=clock.sleep, rng=lambda a, b: 0.0), clock


def test_session_quota():
    limits, _ = make(session_quota=3)
    limits.charge("s1", "1.1.1.1", 2)
    assert limits.session_left("s1") == 1
    with pytest.raises(QuotaExceeded) as e:
        limits.charge("s1", "1.1.1.1", 2)
    assert e.value.retry_after == 1800
    assert limits.session_left("s1") == 1  # a refused charge takes nothing
    limits.charge("s1", "1.1.1.1", 1)
    limits.charge("s2", "1.1.1.1", 3)  # another session has its own allowance


def test_ip_quota_spans_sessions_and_resets_daily():
    limits, clock = make(ip_daily_quota=2)
    limits.charge("s1", "1.1.1.1")
    limits.charge("s2", "1.1.1.1")
    with pytest.raises(QuotaExceeded) as e:
        limits.charge("s3", "1.1.1.1")
    assert 0 < e.value.retry_after <= 86401
    assert limits.session_left("s3") == 30
    limits.charge("s3", "2.2.2.2")
    clock.now += e.value.retry_after
    limits.charge("s3", "1.1.1.1")


async def test_pace_spaces_calls_per_source():
    limits, clock = make()
    await limits.pace("redfin")
    assert clock.slept == []
    await limits.pace("redfin")
    assert clock.slept == [2.0]
    await limits.pace("realtor")  # another source is not held up
    assert clock.slept == [2.0]
    clock.now += 10
    await limits.pace("redfin")
    assert clock.slept == [2.0]


async def test_pace_jitter():
    clock = FakeClock()
    limits = Limits(Store(clock=clock), Settings(), clock=clock, sleep=clock.sleep, rng=lambda a, b: b)
    await limits.pace("redfin")
    await limits.pace("redfin")
    assert clock.slept == [2.5]


def test_budget_daily_and_monthly():
    limits, clock = make(budget_redfin=5, budget_rentcast_month=2)
    crossed = [limits.spend("redfin") for _ in range(5)]
    assert crossed == [False, False, False, True, False]  # the fourth call passes 80%
    assert limits.budget_ok("redfin") is False
    assert limits.budget_ok("realtor") is True
    clock.now += 86400
    assert limits.budget_ok("redfin") is True
    limits.spend("rentcast"), limits.spend("rentcast")
    clock.now += 86400
    assert limits.budget_ok("rentcast") is False  # a monthly budget does not reset overnight
    clock.now += 31 * 86400
    assert limits.budget_ok("rentcast") is True
    assert limits.budget_ok("unknown-source") is True and limits.spend("unknown-source") is False


def test_rentcast_budget_is_per_calendar_month_utc():
    from datetime import datetime, timezone

    assert Settings().budget("rentcast") == (50, "month")
    assert Settings().budget("realtor") == (200, "day") and Settings().budget("redfin") == (400, "day")
    limits, clock = make()
    clock.now = datetime(2027, 1, 31, 23, 59, 30, tzinfo=timezone.utc).timestamp()
    crossed = [limits.spend("rentcast") for _ in range(50)]
    assert crossed.index(True) == 39 and crossed.count(True) == 1  # the 40th call is 80% of 50
    assert limits.budget_ok("rentcast") is False
    clock.now += 29  # 23:59:59 on the last day of the month
    assert limits.budget_ok("rentcast") is False
    clock.now += 1  # 1 February, 00:00:00 UTC
    assert limits.budget_ok("rentcast") is True
    assert limits.spend("rentcast") is False and limits.store.get("budget:rentcast", "2027-02") == 1
    assert limits.store.get("budget:rentcast", "2027-01") == 50  # January's count is kept, not reused


def test_breaker_steps_and_reset():
    limits, clock = make()
    assert limits.breaker_open("redfin") is False
    assert limits.record_block("redfin") == 3600
    assert limits.breaker_open("redfin") is True and limits.breaker_remaining("redfin") == 3600
    clock.now += 3601
    assert limits.breaker_open("redfin") is False
    assert limits.record_block("redfin") == 6 * 3600
    clock.now += 6 * 3600 + 1
    assert limits.record_block("redfin") == 24 * 3600
    clock.now += 24 * 3600 + 1
    assert limits.record_block("redfin") == 24 * 3600  # stays at the longest step
    clock.now += 24 * 3600 + 1
    limits.record_success("redfin")
    assert limits.record_block("redfin") == 3600


def test_block_while_open_is_one_incident():
    limits, clock = make()
    assert limits.record_block("redfin") == 3600
    clock.now += 10
    assert limits.record_block("redfin") == 3590  # already open: nothing changes
    assert limits.record_block("redfin") == 3590
    assert limits.store.get_breaker("redfin")[0] == 1
    clock.now += 3591
    assert limits.record_block("redfin") == 6 * 3600  # a new incident takes the next step


def test_can_charge_takes_nothing():
    limits, _ = make(session_quota=1)
    limits.check_quota("s1", "1.1.1.1")
    assert limits.session_left("s1") == 1
    limits.charge("s1", "1.1.1.1")
    with pytest.raises(QuotaExceeded):
        limits.check_quota("s1", "1.1.1.1")


async def test_pace_wait_and_mark():
    limits, clock = make()
    assert limits.pace_wait("redfin") == 0
    limits.mark_called("redfin")
    assert limits.pace_wait("redfin") == 2.0
    clock.now += 0.5
    assert limits.pace_wait("redfin") == 1.5
    assert limits.lock("redfin") is limits.lock("redfin") and limits.lock("redfin") is not limits.lock("realtor")


def test_rate_limiter_sliding_window():
    clock = FakeClock()
    rate = RateLimiter(2, 60, clock)
    assert rate.hit("a") is None
    clock.now += 10
    assert rate.hit("a") is None
    assert rate.hit("a") == 50  # until the oldest hit leaves the window
    assert rate.hit("b") is None  # keys are independent
    clock.now += 50
    assert rate.hit("a") is None
    assert rate.hit("a") == 10
    clock.now += 0.5
    assert rate.hit("a") == 10  # rounded up to whole seconds


def test_rate_limiter_forgets_idle_keys():
    clock = FakeClock()
    rate = RateLimiter(5, 60, clock, max_keys=10)
    for i in range(10):
        rate.hit(f"old{i}")
    clock.now += 61
    rate.hit("new")
    assert len(rate) == 1
    for i in range(30):  # a flood of new keys inside one window stays bounded
        rate.hit(f"k{i}")
    assert len(rate) <= 10


def test_a_source_with_its_own_pace_waits_that_long():
    from dataclasses import replace

    from fakes import FakeClock
    from hah_listings.config import Settings
    from hah_listings.limits import Limits
    from hah_listings.store import Store

    clock = FakeClock()
    s = replace(Settings(), pace_s=2.0, pace_daft_s=4.0)
    limits = Limits(Store(":memory:", clock=clock), s, clock=clock, rng=lambda a, b: 0.0)
    limits.mark_called("daft")
    limits.mark_called("redfin")
    assert limits.pace_wait("daft") == 4.0 and limits.pace_wait("redfin") == 2.0
    assert s.pace("daft") == 4.0 and s.pace("funda") == 2.0 and s.pace("nope") == 2.0


async def test_pace_counts_from_the_end_of_a_long_lookup():
    limits, clock = make()
    await limits.pace("redfin")
    clock.now += 10  # the lookup made more requests and took 10 s
    limits.mark_done("redfin")
    await limits.pace("redfin")  # the next waits a full pace from the last request
    assert clock.slept == [2.0]
