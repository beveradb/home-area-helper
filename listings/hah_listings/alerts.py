"""Email alerts for new homes (2026-12-14; design: docs/superpowers/specs/2026-12-13-home-alerts-design.md).

Andrew's decisions: a few slots per region (pools share a source's budget), claimed by setting an alert and
released when it isn't kept for 30 days; double opt-in; a daily email only when something is new; one click
to keep or stop; a full region says when a slot frees; Postmark sends.

What is kept: the email address, the search (region, rent or buy, polygon, filters), the app's link to
that search, the cells it covers and the listing ids already seen. Nothing about the caller (no IP) and no
open or click tracking. All of it is deleted, not flagged, when the alert ends.

Budgets: the daily run asks sources as the service's own caller (service.Caller): no visitor quota, but
each source only while alerts have taken less than alert_share of its day and its budget is no more than
alert_reserve used (Limits.alert_ok). Admission keeps a pool's worst case (distinct cells, by the cache key
they are fetched under) within its allowance (config.alert_pools).
"""

from __future__ import annotations

import asyncio
import hashlib
import hmac
import logging
import re
import secrets
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Literal
from zoneinfo import ZoneInfo

from . import alert_mail
from .bait import assess
from .config import AlertPool, alert_pools, pool_for
from .geo import Cell, cells_for, trim, validate_polygon
from .limits import RateLimiter, day_key
from .mailer import Mailer, Message
from .models import Listing, SearchRequest
from .service import Caller, Deps, cells_key, fill_cells, matches

log = logging.getLogger("hah_listings")

EMAIL = re.compile(r"^[^@\s]{1,64}@[^@\s]+\.[^@\s]{2,}$")
TICK_S = 600
START_DELAY_S = 120
Action = Literal["confirm", "keep", "delete"]


class AlertError(Exception):
    def __init__(self, code: str, status: int = 400, frees_on: str | None = None):
        super().__init__(code)
        self.code, self.status, self.frees_on = code, status, frees_on


@dataclass
class Alert:
    id: str
    pool: str
    region: str
    kind: str
    email: str
    request: SearchRequest
    link: str | None
    key: str
    status: str
    created: float
    confirmed: float | None
    expires: float
    last_day: str | None
    last_sent: float | None
    reminded: bool
    unfilled: int


COLUMNS = "id, pool, region, kind, email, request, link, key, status, created, confirmed, expires, last_day, last_sent, reminded, unfilled"


def _alert(row: tuple) -> Alert:
    (id_, pool, region, kind, email, request, link, key, status, created, confirmed, expires, last_day, last_sent,
     reminded, unfilled) = row
    return Alert(id_, pool, region, kind, email, SearchRequest.model_validate_json(request), link, key, status, created,
                 confirmed, expires, last_day, last_sent, bool(reminded), unfilled)


def normalise_email(raw: str) -> str | None:
    email = (raw or "").strip().lower()
    if len(email) > 254 or not EMAIL.match(email):
        return None
    return email


def mask(email: str) -> str:
    """a•••@gmail.com"""
    local, _, domain = email.partition("@")
    return f"{local[:1]}•••@{domain}"


def iso_date(ts: float) -> str:
    return datetime.fromtimestamp(ts, timezone.utc).strftime("%Y-%m-%d")


class Alerts:
    def __init__(self, deps: Deps, mailer: Mailer):
        self.deps, self.mailer = deps, mailer
        s = deps.settings
        self.s = s
        self.pools: dict[str, AlertPool] = alert_pools(s, deps.regions) if s.alerts_enabled else {}
        self._key = hashlib.sha256(b"alerts:" + (s.session_key or "").encode()).digest()
        self.resend_rate = RateLimiter(1, 3600, deps.clock)
        self.tasks: set[asyncio.Task] = set()
        self._mail_alerted: str | None = None

    # Storage

    def _run(self, sql: str, args: tuple = ()) -> list[tuple]:
        return self.deps.store._run(sql, args)

    def get(self, alert_id: str) -> Alert | None:
        rows = self._run(f"SELECT {COLUMNS} FROM alerts WHERE id=?", (alert_id,))
        return _alert(rows[0]) if rows else None

    def by_email(self, email: str) -> Alert | None:
        rows = self._run(f"SELECT {COLUMNS} FROM alerts WHERE email=?", (email,))
        return _alert(rows[0]) if rows else None

    def in_pool(self, pool: str) -> list[Alert]:
        return [_alert(r) for r in self._run(f"SELECT {COLUMNS} FROM alerts WHERE pool=?", (pool,))]

    def all(self) -> list[Alert]:
        return [_alert(r) for r in self._run(f"SELECT {COLUMNS} FROM alerts")]

    def cells(self, alert_id: str) -> dict[Cell, bool]:
        return {(ix, iy): bool(seeded) for ix, iy, seeded in self._run("SELECT ix, iy, seeded FROM alert_cells WHERE alert=?", (alert_id,))}

    def cell_sources(self, alert_id: str) -> dict[Cell, str | None]:
        """The source each seeded cell was first seen from: homes are compared only with that source's."""
        return {(ix, iy): src for ix, iy, src in self._run("SELECT ix, iy, source FROM alert_cells WHERE alert=? AND seeded=1", (alert_id,))}

    def delete(self, alert_id: str) -> None:
        with self.deps.store._lock:
            db = self.deps.store._db
            db.execute("DELETE FROM alerts WHERE id=?", (alert_id,))
            db.execute("DELETE FROM alert_cells WHERE alert=?", (alert_id,))
            db.execute("DELETE FROM alert_seen WHERE alert=?", (alert_id,))

    # Tokens: <id>.<hmac>, carried in the URL fragment

    def token_for(self, alert_id: str) -> str:
        return f"{alert_id}.{hmac.new(self._key, alert_id.encode(), hashlib.sha256).hexdigest()[:32]}"

    def from_token(self, token: str) -> Alert | None:
        if not isinstance(token, str) or len(token) > 100 or "." not in token:
            return None
        alert_id, _, sig = token.partition(".")
        if not hmac.compare_digest(self.token_for(alert_id).encode(), token.encode()):
            return None
        return self.get(alert_id)

    def manage_url(self, alert_id: str) -> str:
        return f"{self.s.alerts_site}/alerts#{self.token_for(alert_id)}"

    def unsubscribe_url(self, alert_id: str) -> str:
        return f"{self.s.alerts_service}/v1/alerts/unsubscribe/{self.token_for(alert_id)}"

    # Slots

    def _taken(self, pool: AlertPool) -> tuple[list[Alert], set[tuple[str, int, int]]]:
        alerts = self.in_pool(pool.id)
        cost: set[tuple[str, int, int]] = set()
        for a in alerts:
            cost |= {(a.key, ix, iy) for ix, iy in self.cells(a.id)}
        return alerts, cost

    def frees_on(self, alerts: list[Alert]) -> str | None:
        return iso_date(min(a.expires for a in alerts)) if alerts else None

    def regions(self) -> dict[str, dict]:
        """Whether each region with alerts has a free slot now, and when one frees if not."""
        out: dict[str, dict] = {}
        for pool in self.pools.values():
            alerts, _ = self._taken(pool)
            free = len(alerts) < pool.slots
            entry = {"available": True} if free else {"available": False, "freesOn": self.frees_on(alerts)}
            for rid in pool.regions:
                out[rid] = entry
        return out

    # Setting an alert

    async def create(self, raw_email: str, req: SearchRequest, link: str | None) -> str:
        """Records a pending alert and sends its confirm email. Returns the alert's id; raises AlertError."""
        email = normalise_email(raw_email)
        if email is None:
            raise AlertError("bad_email")
        pool = pool_for(req.region, self.pools)
        if pool is None:
            raise AlertError("unsupported_region")
        region, _ = self.deps.region_adapters(req.region, req.channel)  # UnknownRegion if it has no source for the channel
        shape = await asyncio.to_thread(validate_polygon, req.polygon, region, self.s)  # BadPolygon
        cells = await asyncio.to_thread(cells_for, shape, self.s)
        key = cells_key(req, self.deps)
        existing = self.by_email(email)
        if existing is not None:
            # said the same as a new alert, so this can't be used to learn who has one; the owner gets its link
            if self.resend_rate.hit(email) is None:
                await self._send(email, *alert_mail.manage_link(self.manage_url(existing.id)), alert_id=existing.id)
            return existing.id
        alerts, cost = self._taken(pool)
        if len(alerts) >= pool.slots or len(cost | {(key, ix, iy) for ix, iy in cells}) > pool.cells_per_day:
            raise AlertError("full", 409, self.frees_on(alerts) or iso_date(self.deps.clock() + self.s.alert_pending_s))
        now = self.deps.clock()
        alert_id = secrets.token_urlsafe(12)
        try:
            self._run(
                f"INSERT INTO alerts ({COLUMNS}) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (alert_id, pool.id, req.region, "free", email, req.model_dump_json(exclude_none=True), link, key, "pending",
                 now, None, now + self.s.alert_pending_s, None, None, 0, 0),
            )
        except Exception as exc:  # the email's UNIQUE: another request set one a moment ago
            if "UNIQUE" in str(exc):
                raise AlertError("busy", 409) from None
            raise
        try:
            with self.deps.store._lock:
                self.deps.store._db.executemany("INSERT INTO alert_cells (alert, ix, iy, seeded) VALUES (?,?,?,0)",
                                                [(alert_id, ix, iy) for ix, iy in cells])
        except Exception:
            self.delete(alert_id)
            raise
        currency = region.currency
        subject, html, text = alert_mail.confirm(self.manage_url(alert_id), req.channel, req.filters, currency)
        if not await self._send(email, subject, html, text, alert_id):
            self.delete(alert_id)
            raise AlertError("unavailable", 503)
        self.deps.store.incr("alerts:created", day_key(now))
        log.info("alert %s set (%s, %s, %d cells)", alert_id, req.region, req.channel, len(cells))
        return alert_id

    async def resend(self, raw_email: str) -> None:
        email = normalise_email(raw_email)
        if email is None or self.resend_rate.hit(email) is not None:
            return
        alert = self.by_email(email)
        if alert is None:
            return
        await self._send(email, *alert_mail.manage_link(self.manage_url(alert.id)), alert_id=alert.id)

    # The alert's page

    def view(self, token: str) -> dict | None:
        alert = self.from_token(token)
        if alert is None:
            return None
        return self._state(alert)

    def _state(self, alert: Alert) -> dict:
        req = alert.request
        return {
            "status": alert.status,
            "region": alert.region,
            "currency": (self.deps.regions.get(alert.region).currency if self.deps.regions.get(alert.region) else None),
            "channel": req.channel,
            "filters": req.filters.model_dump(exclude_none=True),
            "polygon": req.polygon,
            "link": alert.link,
            "email": mask(alert.email),
            "expires": datetime.fromtimestamp(alert.expires, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "actions": ["confirm", "delete"] if alert.status == "pending" else ["keep", "delete"],
        }

    async def act(self, token: str, action: Action) -> dict | None:
        """Confirm, keep or delete. None when the token names no alert (ended, or never was)."""
        alert = self.from_token(token)
        if alert is None:
            return None
        now = self.deps.clock()
        if action == "delete":
            self.delete(alert.id)
            log.info("alert %s stopped", alert.id)
            return {"status": "deleted"}
        if action == "confirm" and alert.status == "pending":
            self._run("UPDATE alerts SET status='active', confirmed=?, expires=?, reminded=0 WHERE id=?",
                      (now, now + self.s.alert_life_s, alert.id))
            log.info("alert %s confirmed", alert.id)
            self._spawn(self.seed(alert.id))
        elif action in ("keep", "confirm") and alert.status == "active":
            self._run("UPDATE alerts SET expires=?, reminded=0 WHERE id=?", (now + self.s.alert_life_s, alert.id))
        else:
            return self._state(alert)
        updated = self.get(alert.id)
        return self._state(updated) if updated else {"status": "deleted"}

    async def unsubscribe(self, token: str) -> bool:
        alert = self.from_token(token)
        if alert is None:
            return False
        self.delete(alert.id)
        log.info("alert %s stopped (one-click)", alert.id)
        return True

    def forget_email(self, raw_email: str) -> bool:
        """A hard bounce or a spam complaint: that address's alert goes, at once."""
        email = normalise_email(raw_email)
        alert = self.by_email(email) if email else None
        if alert is None:
            return False
        self.delete(alert.id)
        log.info("alert %s deleted after a bounce or complaint", alert.id)
        return True

    # The daily run

    def _caller(self) -> Caller:
        return Caller(system=True, allow=self.deps.limits.alert_ok)

    async def _homes(self, alert: Alert) -> tuple[dict[Cell, list[Listing]], list[Cell], dict[Cell, str]]:
        """Each filled cell's homes that fit the alert, the cells that couldn't be filled today, and which
        source filled each."""
        req = alert.request
        region, _ = self.deps.region_adapters(req.region, req.channel)
        shape = await asyncio.to_thread(validate_polygon, req.polygon, region, self.s)
        wanted = list(self.cells(alert.id))
        got = await fill_cells(req, wanted, self._caller(), self.deps)
        inside = {cell: await asyncio.to_thread(trim, cc.listings, shape) for cell, cc in got.items()}
        if req.channel == "rent" and self.deps.addresses is not None:
            inside = await self._tag_bait(inside, region.id)
        # possible bait is hidden on the map unless asked for: the same here
        f = req.filters if "bait" in (req.filters.more or {}) or req.channel != "rent" else req.filters.model_copy(
            update={"more": {**(req.filters.more or {}), "bait": "hide"}})
        out = {cell: [h for h in homes if matches(h, f)] for cell, homes in inside.items()}
        return out, [c for c in wanted if c not in got], {cell: cc.source for cell, cc in got.items()}

    async def _tag_bait(self, by_cell: dict[Cell, list[Listing]], region: str) -> dict[Cell, list[Listing]]:
        """Tag possible bait rentals, as a visitor's lookup does (service._mark_bait), so the filter applies."""
        homes = [h for hs in by_cell.values() for h in hs]
        try:
            found = await assess(homes, region, self.deps.store, self.deps.addresses, self.s.bait_check_s)
        except Exception as exc:
            log.warning("alerts: bait check failed: %s", type(exc).__name__)
            return by_cell
        if not found:
            return by_cell

        def mark(h: Listing) -> Listing:
            return h.model_copy(update={"tags": sorted(set(h.tags or ()) | {"bait"})}) if h.id in found else h

        return {c: [mark(h) for h in hs] for c, hs in by_cell.items()}

    def _seen(self, alert_id: str) -> set[tuple[str, str]]:
        return {(s, i) for s, i in self._run("SELECT source, id FROM alert_seen WHERE alert=?", (alert_id,))}

    def _remember(self, alert_id: str, homes: list[Listing], seeded: dict[Cell, str]) -> None:
        """Record homes as seen, and newly seeded cells with their source. Nothing for an alert that has gone
        (stopped while a run awaited): its rows were deleted and must stay deleted."""
        with self.deps.store._lock:
            db = self.deps.store._db
            if not db.execute("SELECT 1 FROM alerts WHERE id=?", (alert_id,)).fetchall():
                return
            db.executemany("INSERT OR IGNORE INTO alert_seen (alert, source, id) VALUES (?,?,?)",
                           [(alert_id, h.source, h.id) for h in homes])
            db.executemany("UPDATE alert_cells SET seeded=1, source=? WHERE alert=? AND ix=? AND iy=? AND seeded=0",
                           [(src, alert_id, ix, iy) for (ix, iy), src in seeded.items()])

    async def seed(self, alert_id: str) -> None:
        """Right after confirming: what's there now is recorded as seen, and nothing is emailed for it."""
        alert = self.get(alert_id)
        if alert is None or alert.status != "active":
            return
        try:
            by_cell, _, sources = await self._homes(alert)
        except Exception as exc:
            log.warning("alert %s: seeding failed: %s", alert_id, type(exc).__name__)
            return
        self._remember(alert_id, [h for hs in by_cell.values() for h in hs], sources)

    async def check(self, alert: Alert, today: str) -> int:
        """One alert's daily look. Returns how many new homes were emailed (0 when none or not sent)."""
        by_cell, unfilled, sources = await self._homes(alert)
        if self.get(alert.id) is None:
            return 0
        seeded = self.cells(alert.id)
        seeded_from = self.cell_sources(alert.id)
        seen = self._seen(alert.id)
        fresh: dict[tuple[str, str], Listing] = {}
        for cell, homes in by_cell.items():
            # a cell is compared only with the source it was seeded from: a fallback's ids (Realtor's for
            # Redfin's) are all unseen, and would otherwise all look new. Its homes are still remembered.
            if not seeded.get(cell) or seeded_from.get(cell) != sources.get(cell):
                continue
            for h in homes:
                k = (h.source, h.id)
                if k not in seen:
                    fresh.setdefault(k, h)
        new = sorted(fresh.values(), key=lambda h: (h.daysOnMarket if h.daysOnMarket is not None else 9999, h.price or 0))
        unfilled_days = alert.unfilled + 1 if unfilled else 0
        self._run("UPDATE alerts SET last_day=?, unfilled=? WHERE id=?", (today, unfilled_days, alert.id))
        if unfilled_days == self.s.alert_unfilled_days:
            await self.deps.notify(
                "Alerts short of budget",
                f"FYI: alert {alert.id} ({alert.region}) couldn't look at all of its area for {unfilled_days} days running "
                f"({len(unfilled)} of {len(seeded)} cells today).",
            )
        sent = 0
        if new:
            adapter = self.deps.adapters.get(new[0].source)
            credit = (adapter.attribution or {}).get("text") if adapter else None
            shown = new[: self.s.alert_max_homes]
            subject, html, text = alert_mail.new_homes(shown, len(new), alert.request.channel, self.manage_url(alert.id),
                                                       alert.link, alert.expires, credit)
            if await self._send(alert.email, subject, html, text, alert.id):
                sent = len(new)
                self._run("UPDATE alerts SET last_sent=? WHERE id=?", (self.deps.clock(), alert.id))
                self.deps.store.incr("alerts:sent", day_key(self.deps.clock()))
            else:
                return 0  # not remembered: tomorrow's email has them
        self._remember(alert.id, [h for hs in by_cell.values() for h in hs], sources)
        return sent

    def _local_day(self, pool: AlertPool, now: float) -> tuple[str, int]:
        local = datetime.fromtimestamp(now, ZoneInfo(pool.tz))
        return local.strftime("%Y-%m-%d"), local.hour

    async def expire_due(self) -> None:
        now = self.deps.clock()
        for alert in self.all():
            if alert.status == "pending" and now >= alert.expires:
                self.delete(alert.id)
            elif alert.status == "active" and now >= alert.expires:
                self.delete(alert.id)
                await self._send(alert.email, *alert_mail.ended(self.s.alerts_site), alert_id=None)
                log.info("alert %s ended", alert.id)
            elif alert.status == "active" and not alert.reminded and alert.expires - now <= self.s.alert_remind_s:
                if await self._send(alert.email, *alert_mail.ending(self.manage_url(alert.id), alert.expires), alert_id=alert.id):
                    self._run("UPDATE alerts SET reminded=1 WHERE id=?", (alert.id,))

    async def run_due(self) -> None:
        """Each active alert once a local day, from alert_run_hour in its pool's zone; endings first."""
        await self.expire_due()
        now = self.deps.clock()
        for pool in self.pools.values():
            today, hour = self._local_day(pool, now)
            if hour < self.s.alert_run_hour:
                continue
            for alert in self.in_pool(pool.id):
                if alert.status != "active" or alert.last_day == today:
                    continue
                try:
                    await self.check(alert, today)
                except Exception as exc:
                    log.warning("alert %s: run failed: %s: %s", alert.id, type(exc).__name__, exc)
                    if self.deps.store.incr("alert:run-failed", day_key(now)) == 1:
                        await self.deps.notify("Alert run failed", f"ACTION: alert {alert.id} ({alert.region}): {type(exc).__name__}: {exc}")
                    self._run("UPDATE alerts SET last_day=? WHERE id=?", (today, alert.id))

    async def loop(self) -> None:
        await asyncio.sleep(START_DELAY_S)
        while True:
            try:
                await self.run_due()
            except Exception as exc:
                log.warning("alerts loop: %s", type(exc).__name__)
            await asyncio.sleep(TICK_S)

    # Housekeeping

    def _spawn(self, coro) -> None:
        task = asyncio.get_running_loop().create_task(coro)
        self.tasks.add(task)
        task.add_done_callback(self.tasks.discard)

    async def _send(self, to: str, subject: str, html: str, text: str, alert_id: str | None) -> bool:
        headers = {}
        if alert_id:
            headers = {
                "List-Unsubscribe": f"<{self.unsubscribe_url(alert_id)}>, <mailto:feedback@homearea.info?subject=unsubscribe>",
                "List-Unsubscribe-Post": "List-Unsubscribe=One-Click",
            }
        ok = await self.mailer.send(Message(to, subject, html, text, headers))
        if not ok:
            day = day_key(self.deps.clock())
            if self.deps.store.incr("alert:mail-failed", day) == 1:
                err = getattr(self.mailer, "last_error", None) or "unknown"
                await self.deps.notify("Alert email failed", f"ACTION: Postmark didn't take an alert email: {err}")
        return ok

    def summary(self) -> dict:
        """For /healthz: how many alerts, emails sent today, and each source's alert share of its day
        (`used` of `cap`, beside the source's own `budget` and how much of it is spent)."""
        alerts = self.all()
        day = day_key(self.deps.clock())
        share: dict[str, dict[str, int]] = {}
        for source in sorted({n for p in self.pools.values() for n in p.sources}):
            limit, _ = self.s.budget(source)
            if limit is None:
                continue
            share[source] = {
                "used": self.deps.store.get(f"alerts:{source}", day),
                "cap": int(limit * self.s.alert_share),
                "budget": limit,
                "budgetUsed": self.deps.store.get(f"budget:{source}", day),
            }
        return {
            "enabled": bool(self.pools),
            "active": sum(1 for a in alerts if a.status == "active"),
            "pending": sum(1 for a in alerts if a.status == "pending"),
            "sentToday": self.deps.store.get("alerts:sent", day),
            "share": share,
        }

