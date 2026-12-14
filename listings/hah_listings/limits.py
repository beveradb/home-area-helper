"""Quotas, pacing, per-source budgets and circuit breakers (state in the store), and
in-memory request rate limits."""

from __future__ import annotations

import asyncio
import math
import random
import time
from collections import deque
from datetime import datetime, timezone
from typing import Awaitable, Callable

from .config import ALERT_EXCLUDED, Settings
from .store import Store


class QuotaExceeded(Exception):
    def __init__(self, retry_after: int):
        super().__init__("quota")
        self.retry_after = retry_after


def day_key(now: float) -> str:
    return datetime.fromtimestamp(now, timezone.utc).strftime("%Y-%m-%d")


def month_key(now: float) -> str:
    return datetime.fromtimestamp(now, timezone.utc).strftime("%Y-%m")


class RateLimiter:
    """At most `limit` hits per key in any `window_s` seconds. In memory, for one process."""

    def __init__(self, limit: int, window_s: float, clock: Callable[[], float] = time.time, max_keys: int = 50_000):
        self.limit, self.window_s, self.clock, self.max_keys = limit, window_s, clock, max_keys
        self._hits: dict[str, deque[float]] = {}

    def __len__(self) -> int:
        return len(self._hits)

    def hit(self, key: str) -> int | None:
        """Count a request. None when it is allowed, else the seconds until one will be."""
        now = self.clock()
        cutoff = now - self.window_s
        hits = self._hits.get(key)
        if hits is None:
            if len(self._hits) >= self.max_keys:
                self._forget(cutoff)
            hits = self._hits[key] = deque()
        while hits and hits[0] <= cutoff:
            hits.popleft()
        if len(hits) >= self.limit:
            return max(1, math.ceil(hits[0] + self.window_s - now)) if hits else int(self.window_s)
        hits.append(now)
        return None

    def _forget(self, cutoff: float) -> None:
        """Drop keys with nothing in the window; if that is not enough, the longest-held keys."""
        for key in [k for k, hits in self._hits.items() if not hits or hits[-1] <= cutoff]:
            del self._hits[key]
        excess = len(self._hits) - self.max_keys + 1
        for key in list(self._hits)[: max(0, excess)]:
            del self._hits[key]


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

    def check_quota(self, session_id: str, ip: str, n: int = 1) -> None:
        """Raise if n units could not be charged. Takes nothing."""
        now = self.clock()
        if self.store.get(f"session:{session_id}", "-") + n > self.s.session_quota:
            raise QuotaExceeded(self.s.session_ttl_s)
        if self.store.get(f"ip:{ip}", day_key(now)) + n > self.s.ip_daily_quota:
            raise QuotaExceeded(int(86400 - now % 86400) + 1)

    def charge(self, session_id: str, ip: str, n: int = 1) -> None:
        """Take n units from the session and the IP's day, or raise without taking any."""
        self.check_quota(session_id, ip, n)
        self.store.incr(f"session:{session_id}", "-", n)
        self.store.incr(f"ip:{ip}", day_key(self.clock()), n)

    # Politeness

    def lock(self, source: str) -> asyncio.Lock:
        """One call at a time to a source. The lookup holds this from its checks to the answer."""
        return self._locks.setdefault(source, asyncio.Lock())

    def pace_wait(self, source: str) -> float:
        """Seconds until the next call to this source may go."""
        return max(0.0, self._next_at.get(source, 0.0) - self.clock())

    def mark_called(self, source: str) -> None:
        """A call is going now: the next one waits the source's pace (pace_s, or its own pace_<source>_s; jittered)."""
        gap = max(0.0, self.s.pace(source) + self.rng(-self.s.pace_jitter_s, self.s.pace_jitter_s))
        self._next_at[source] = max(self.clock(), self._next_at.get(source, 0.0)) + gap

    def mark_done(self, source: str) -> None:
        """A lookup's requests are over: the next call waits a full pace from now (at least)."""
        gap = max(0.0, self.s.pace(source) + self.rng(-self.s.pace_jitter_s, self.s.pace_jitter_s))
        self._next_at[source] = max(self._next_at.get(source, 0.0), self.clock() + gap)

    async def pace(self, source: str) -> None:
        """Wait so that calls to one source are at least pace_s (jittered) apart."""
        async with self.lock(source):
            wait = self.pace_wait(source)
            if wait > 0:
                await self.sleep(wait)
            self.mark_called(source)

    # Per-source budgets

    def _budget(self, source: str) -> tuple[int | None, str, str]:
        limit, window = self.s.budget(source)
        now = self.clock()
        return limit, f"budget:{source}", month_key(now) if window == "month" else day_key(now)

    def budget_ok(self, source: str) -> bool:
        limit, name, window = self._budget(source)
        return limit is None or self.store.get(name, window) < limit

    def spend(self, source: str, n: int = 1) -> bool:
        """Count one upstream call (or n units of a budget kept in other units, e.g. kB).
        True when this takes the budget past 80%."""
        limit, name, window = self._budget(source)
        used = self.store.incr(name, window, n)
        if limit is None:
            return False
        mark = 0.8 * limit
        return used - n < mark <= used

    # Alerts (alerts.py): their own share of each source's day, and a reserve kept for visitors

    def alert_ok(self, source: str) -> bool:
        """Whether an alert may ask this source now: its alerts have taken less than alert_share of its day
        budget today, and the budget itself is no more than alert_reserve used."""
        limit, window = self.s.budget(source)
        if limit is None or window != "day" or source in ALERT_EXCLUDED:
            return False
        day = day_key(self.clock())
        if self.store.get(f"alerts:{source}", day) >= int(limit * self.s.alert_share):
            return False
        return self.store.get(f"budget:{source}", day) <= limit * self.s.alert_reserve

    def alert_spend(self, source: str, n: int = 1) -> None:
        self.store.incr(f"alerts:{source}", day_key(self.clock()), n)

    # Circuit breakers

    def breaker_open(self, source: str) -> bool:
        return self.clock() < self.store.get_breaker(source)[1]

    def breaker_remaining(self, source: str) -> float:
        return max(0.0, self.store.get_breaker(source)[1] - self.clock())

    def record_block(self, source: str) -> float:
        """Open the breaker for the next step (1 h, 6 h, 24 h). Returns how long it is open.

        While it is already open this changes nothing: calls that were under way when the
        source first refused are the same incident, not a reason to take another step.
        """
        if self.breaker_open(source):
            return self.breaker_remaining(source)
        failures = self.store.get_breaker(source)[0] + 1
        steps = self.s.breaker_steps_s
        duration = steps[min(failures, len(steps)) - 1]
        self.store.set_breaker(source, failures, self.clock() + duration)
        return duration

    def record_success(self, source: str) -> None:
        if self.store.get_breaker(source) != (0, 0.0):
            self.store.set_breaker(source, 0, 0.0)
