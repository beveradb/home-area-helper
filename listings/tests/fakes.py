"""Test doubles shared by the service and app tests."""

from __future__ import annotations

import asyncio
from dataclasses import replace

from hah_listings.adapters.base import Blocked, SourceError
from hah_listings.config import REGIONS, Settings
from hah_listings.limits import Limits
from hah_listings.models import Listing
from hah_listings.service import Deps
from hah_listings.store import Store

T0 = 1_800_000_000.0  # 2027-01-15 08:00:00 UTC


class FakeClock:
    def __init__(self, now: float = T0):
        self.now = now
        self.slept: list[float] = []

    def __call__(self) -> float:
        return self.now

    async def sleep(self, seconds: float) -> None:
        self.slept.append(seconds)
        self.now += seconds


class FakeAdapter:
    """Returns one home at the centre of each cell asked for (plus any extras configured)."""

    def __init__(self, name: str = "redfin", clock: FakeClock | None = None):
        self.name = name
        self.attribution = {"text": f"Listings via {name.title()}", "url": f"https://www.{name}.com"}
        self.calls: list[tuple] = []
        self.fail: Exception | None = None
        self.capped = False
        self.homes: list[Listing] | None = None
        self.clock = clock
        self.takes_s = 0.0
        self.delay = 0.0  # real seconds: lets other tasks run while a call is in flight

    async def search(self, channel, ring, bbox, filters, region):
        self.calls.append((channel, bbox, filters))
        if self.delay:
            await asyncio.sleep(self.delay)
        if self.clock:
            self.clock.now += self.takes_s
        if self.fail:
            raise self.fail
        if self.homes is not None:
            w, s, e, n = bbox
            return [h for h in self.homes if w <= h.lon < e and s <= h.lat < n], self.capped
        w, s, e, n = bbox
        lon, lat = round((w + e) / 2, 6), round((s + n) / 2, 6)
        home = Listing(
            id=f"{self.name}:{lon},{lat}", lat=lat, lon=lon, url="https://example.test/home", source=self.name,
            price=300000, currency=region.currency, beds=3, type="house",
        )
        return [home], self.capped

    def cells_called(self):
        return [bbox for _, bbox, _ in self.calls]


def make_deps(adapters=None, settings: Settings | None = None, clock: FakeClock | None = None, **overrides):
    clock = clock or FakeClock()
    s = replace(settings or Settings(), **overrides)
    store = Store(":memory:", clock=clock, cache_keep_s=s.cache_stale_s, keep_s=s.log_retention_days * 86400)
    limits = Limits(store, s, clock=clock, sleep=clock.sleep, rng=lambda a, b: 0.0)
    adapters = adapters if adapters is not None else [FakeAdapter("redfin", clock)]
    sent: list[tuple[str, str]] = []

    async def notify(title, message):
        sent.append((title, message))

    deps = Deps(settings=s, store=store, limits=limits, adapters={a.name: a for a in adapters}, clock=clock, notify=notify,
                regions=dict(REGIONS))
    deps.sent = sent  # type: ignore[attr-defined]
    return deps


class FakeMailer:
    """Records what would have been sent."""

    def __init__(self):
        self.sent = []
        self.ok = True
        self.last_error = None

    async def send(self, msg):
        if not self.ok:
            self.last_error = "422 300: Invalid email"
            return False
        self.sent.append(msg)
        return True

    def to(self, email):
        return [m for m in self.sent if m.to == email]


def box(w, s, e, n):
    return {"type": "Polygon", "coordinates": [[[w, s], [e, s], [e, n], [w, n], [w, s]]]}


__all__ = ["T0", "FakeClock", "FakeAdapter", "FakeMailer", "make_deps", "box", "Blocked", "SourceError"]
