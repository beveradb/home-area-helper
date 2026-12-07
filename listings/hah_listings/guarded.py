"""Guarded calls to metered third-party APIs (Andrew, 2026-12-07): every call to such an API goes
through here, never from a browser or an ad-hoc script.

- **Recorded and reused:** every successful raw response is kept for good (``api_cache``), keyed by
  the API, the endpoint and the request body in canonical form. The same request is answered from
  the record and costs nothing.
- **Our own caps, below the provider's:** counted in the provider's units (TravelTime: one hit per
  search), per UTC day and per calendar month (``Settings.guard_<api>_day``/``_month``). A request
  that would pass either is refused before anything is sent.
- **Ledger:** every call, with what it was charged and how it ended (``api_calls``), kept for good;
  ``usage()`` reads it.
- **One call at a time**, paced.
- **Never retried.** A refusal for quota (HTTP 429) closes the API until the next month (TravelTime's
  cap is monthly; a per-minute 429 would cost a month of waiting, which is the safe side) and alerts.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Awaitable, Callable

import httpx
import logging

from .config import Settings
from .limits import day_key, month_key
from .store import Store

log = logging.getLogger("hah_listings")

TRAVELTIME_URL = "https://api.traveltimeapp.com/v4/"
# The endpoints we may ask for. The routes and geocoding endpoints aren't needed.
TRAVELTIME_ENDPOINTS = frozenset({"time-map", "time-map/fast", "time-filter", "time-filter/fast"})


class GuardRefused(Exception):
    """Nothing was sent. ``reason``: day, month, closed, not_configured, bad_request."""

    def __init__(self, reason: str, detail: str = ""):
        super().__init__(f"{reason}: {detail}" if detail else reason)
        self.reason, self.detail = reason, detail


class UpstreamError(Exception):
    def __init__(self, status: int, body: bytes):
        super().__init__(f"HTTP {status}")
        self.status, self.body = status, body


@dataclass(frozen=True)
class Answer:
    status: int
    body: bytes
    content_type: str
    cached: bool
    charged: int


def canonical(body: dict) -> str:
    return json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def request_key(api: str, endpoint: str, body: dict, accept: str) -> str:
    return hashlib.sha256(f"{api}\n{endpoint}\n{accept}\n{canonical(body)}".encode()).hexdigest()


def traveltime_hits(body: dict) -> int:
    """TravelTime counts a hit per search block (and big public transport isochrones may count
    more: we charge at least the number of searches and refuse bodies we can't count)."""
    n = 0
    for k in ("departure_searches", "arrival_searches"):
        v = body.get(k)
        if isinstance(v, list):
            n += len(v)
        elif isinstance(v, dict):  # the /fast shape: {"many_to_one": [...], "one_to_many": [...]}
            n += sum(len(x) for x in v.values() if isinstance(x, list))
    return n


def next_month_start(now: float) -> float:
    d = datetime.fromtimestamp(now, timezone.utc)
    y, m = (d.year + 1, 1) if d.month == 12 else (d.year, d.month + 1)
    return datetime(y, m, 1, tzinfo=timezone.utc).timestamp()


class Guarded:
    """The guard for one API. ``send`` is the only way a request leaves."""

    def __init__(
        self,
        api: str,
        store: Store,
        s: Settings,
        send: Callable[[str, dict, str], Awaitable[httpx.Response]],
        clock: Callable[[], float],
        notify: Callable[[str, str], Awaitable[None]] | None = None,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    ):
        self.api, self.store, self.s, self._send, self.clock, self.notify, self.sleep = api, store, s, send, clock, notify, sleep
        self._lock = asyncio.Lock()
        self._last = 0.0

    @property
    def caps(self) -> tuple[int, int]:
        return getattr(self.s, f"guard_{self.api}_day"), getattr(self.s, f"guard_{self.api}_month")

    def usage(self) -> dict:
        now = self.clock()
        day_cap, month_cap = self.caps
        used_day = self.store.get(f"guard:{self.api}", day_key(now))
        used_month = self.store.get(f"guard:{self.api}", month_key(now))
        _, open_until = self.store.get_breaker(f"guard:{self.api}")
        return {"api": self.api, "day": {"used": used_day, "cap": day_cap}, "month": {"used": used_month, "cap": month_cap},
                "closedUntil": open_until if open_until > now else None, "cached": self.store.api_cache_count(self.api)}

    async def _alert(self, title: str, message: str) -> None:
        """An alert that fails doesn't change the answer, the charge or the breaker."""
        if not self.notify:
            return
        try:
            await self.notify(title, message)
        except Exception:  # noqa: BLE001
            log.warning("%s: alert failed: %s", self.api, title)

    async def call(self, endpoint: str, body: dict, *, accept: str, charge: int) -> Answer:
        key = request_key(self.api, endpoint, body, accept)
        hit = self.store.get_api_cache(self.api, key)
        if hit is not None:
            return Answer(200, hit[0], hit[1], cached=True, charged=0)
        if charge < 1:
            raise GuardRefused("bad_request", "nothing to charge for")
        async with self._lock:  # one at a time; a twin request waiting here finds the first one's answer
            hit = self.store.get_api_cache(self.api, key)
            if hit is not None:
                return Answer(200, hit[0], hit[1], cached=True, charged=0)
            # pace first, then read the clock: the call is charged to the day and month it is sent in
            wait = self._last + self.s.guard_pace_s - self.clock()
            if wait > 0:
                await self.sleep(wait)
            now = self.clock()
            _, open_until = self.store.get_breaker(f"guard:{self.api}")
            if open_until > now:
                raise GuardRefused("closed", f"until {datetime.fromtimestamp(open_until, timezone.utc):%Y-%m-%d}")
            day_cap, month_cap = self.caps
            used_day = self.store.get(f"guard:{self.api}", day_key(now))
            used_month = self.store.get(f"guard:{self.api}", month_key(now))
            if used_month + charge > month_cap:
                raise GuardRefused("month", f"{used_month} of {month_cap} used this month")
            if used_day + charge > day_cap:
                raise GuardRefused("day", f"{used_day} of {day_cap} used today")
            # charged before sending: a call that dies half way still counts
            self.store.incr(f"guard:{self.api}", day_key(now), charge)
            self.store.incr(f"guard:{self.api}", month_key(now), charge)
            call_id = self.store.api_call_start(self.api, endpoint, key, canonical(body), charge, now)
            self._last = self.clock()
            try:
                r = await self._send(endpoint, body, accept)
            except BaseException as e:  # cancelled too: the request may have reached the provider; recorded, charged, not retried
                self.store.api_call_end(call_id, None, f"{'cancelled' if isinstance(e, asyncio.CancelledError) else 'error'}: {type(e).__name__}")
                raise
            self.store.api_call_end(call_id, r.status_code, r.text[:300] if r.status_code != 200 else "ok")
            if r.status_code == 429:
                until = next_month_start(self.clock())
                self.store.set_breaker(f"guard:{self.api}", 1, until)
                await self._alert(f"{self.api}: quota refused (429)",
                                      f"Closed until {datetime.fromtimestamp(until, timezone.utc):%Y-%m-%d}; nothing will be retried.")
                raise UpstreamError(429, r.content)
            if r.status_code != 200:
                raise UpstreamError(r.status_code, r.content)
            ctype = r.headers.get("content-type", "application/json")
            self.store.put_api_cache(self.api, key, endpoint, canonical(body), r.content, ctype, self.clock(), "live")
            used = used_month + charge
            if used >= 0.8 * month_cap and used - charge < 0.8 * month_cap:
                await self._alert(f"{self.api}: 80% of this month's cap", f"{used} of {month_cap} used.")
            return Answer(200, r.content, ctype, cached=False, charged=charge)


def traveltime(store: Store, s: Settings, client: httpx.AsyncClient, clock: Callable[[], float],
               notify: Callable[[str, str], Awaitable[None]] | None = None) -> Guarded | None:
    """The TravelTime guard, or None without its keys."""
    if not (s.traveltime_app_id and s.traveltime_key):
        return None

    async def send(endpoint: str, body: dict, accept: str) -> httpx.Response:
        return await client.post(TRAVELTIME_URL + endpoint, json=body, timeout=s.guard_timeout_s, headers={
            "X-Application-Id": s.traveltime_app_id, "X-Api-Key": s.traveltime_key, "Accept": accept,
            "Content-Type": "application/json", "User-Agent": "homearea-listings"})

    return Guarded("traveltime", store, s, send, clock, notify)
