"""Quotas, pacing, per-source budgets and circuit breakers. State lives in the store."""

from __future__ import annotations

import asyncio
import random
import time
from datetime import datetime, timezone
from typing import Awaitable, Callable

from .config import Settings
from .store import Store


class QuotaExceeded(Exception):
    def __init__(self, retry_after: int):
        super().__init__("quota")
        self.retry_after = retry_after


def day_key(now: float) -> str:
    return datetime.fromtimestamp(now, timezone.utc).strftime("%Y-%m-%d")


def month_key(now: float) -> str:
    return datetime.fromtimestamp(now, timezone.utc).strftime("%Y-%m")


class Limits:
    def __init__(
        self,
        store: Store,
        s: Settings,
        clock: Callable[[], float] = time.time,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
        rng: Callable[[float, float], float] = random.uniform,
    ):
        self.store, self.s, self.clock, self.sleep, self.rng = store, s, clock, sleep, rng
        self._next_at: dict[str, float] = {}
        self._locks: dict[str, asyncio.Lock] = {}

    # Visitor quotas, counted in upstream calls

    def session_left(self, session_id: str) -> int:
        return max(0, self.s.session_quota - self.store.get(f"session:{session_id}", "-"))

    def charge(self, session_id: str, ip: str, n: int = 1) -> None:
        """Take n units from the session and the IP's day, or raise without taking any."""
        now = self.clock()
        if self.store.get(f"session:{session_id}", "-") + n > self.s.session_quota:
            raise QuotaExceeded(self.s.session_ttl_s)
        if self.store.get(f"ip:{ip}", day_key(now)) + n > self.s.ip_daily_quota:
            raise QuotaExceeded(int(86400 - now % 86400) + 1)
        self.store.incr(f"session:{session_id}", "-", n)
        self.store.incr(f"ip:{ip}", day_key(now), n)

    # Politeness

    async def pace(self, source: str) -> None:
        """Wait so that calls to one source are at least pace_s (jittered) apart."""
        lock = self._locks.setdefault(source, asyncio.Lock())
        async with lock:
            wait = self._next_at.get(source, 0.0) - self.clock()
            if wait > 0:
                await self.sleep(wait)
            gap = max(0.0, self.s.pace_s + self.rng(-self.s.pace_jitter_s, self.s.pace_jitter_s))
            self._next_at[source] = max(self.clock(), self._next_at.get(source, 0.0)) + gap

    # Per-source budgets

    def _budget(self, source: str) -> tuple[int | None, str, str]:
        limit, window = self.s.budget(source)
        now = self.clock()
        return limit, f"budget:{source}", month_key(now) if window == "month" else day_key(now)

    def budget_ok(self, source: str) -> bool:
        limit, name, window = self._budget(source)
        return limit is None or self.store.get(name, window) < limit

    def spend(self, source: str) -> bool:
        """Count one upstream call. True when this call takes the budget past 80%."""
        limit, name, window = self._budget(source)
        used = self.store.incr(name, window)
        if limit is None:
            return False
        mark = 0.8 * limit
        return used - 1 < mark <= used

    # Circuit breakers

    def breaker_open(self, source: str) -> bool:
        return self.clock() < self.store.get_breaker(source)[1]

    def breaker_remaining(self, source: str) -> float:
        return max(0.0, self.store.get_breaker(source)[1] - self.clock())

    def record_block(self, source: str) -> float:
        """Open the breaker for the next step (1 h, 6 h, 24 h). Returns how long it is open."""
        failures = self.store.get_breaker(source)[0] + 1
        steps = self.s.breaker_steps_s
        duration = steps[min(failures, len(steps)) - 1]
        self.store.set_breaker(source, failures, self.clock() + duration)
        return duration

    def record_success(self, source: str) -> None:
        if self.store.get_breaker(source) != (0, 0.0):
            self.store.set_breaker(source, 0, 0.0)
