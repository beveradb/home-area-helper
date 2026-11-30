from dataclasses import replace

import pytest

from fakes import FakeClock
from hah_listings.config import Settings
from hah_listings.limits import Limits, QuotaExceeded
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
