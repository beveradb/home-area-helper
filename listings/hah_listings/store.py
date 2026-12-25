"""SQLite: the cell cache, counters, breaker state, seen Turnstile tokens, lookup log."""

from __future__ import annotations

import json
import sqlite3
import threading
import time
from dataclasses import dataclass
from typing import Callable

from .models import Listing

Cell = tuple[int, int]

SCHEMA = """
CREATE TABLE IF NOT EXISTS cells (
  region TEXT NOT NULL, key TEXT NOT NULL, ix INTEGER NOT NULL, iy INTEGER NOT NULL,
  source TEXT NOT NULL, fetched_at REAL NOT NULL, capped INTEGER NOT NULL, listings TEXT NOT NULL,
  PRIMARY KEY (region, key, ix, iy)
);
CREATE TABLE IF NOT EXISTS counters (
  name TEXT NOT NULL, window TEXT NOT NULL, value INTEGER NOT NULL, updated_at REAL NOT NULL,
  PRIMARY KEY (name, window)
);
CREATE TABLE IF NOT EXISTS breakers (source TEXT PRIMARY KEY, failures INTEGER NOT NULL, open_until REAL NOT NULL);
CREATE TABLE IF NOT EXISTS tokens (hash TEXT PRIMARY KEY, seen_at REAL NOT NULL);
CREATE TABLE IF NOT EXISTS log (ts REAL NOT NULL, line TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS log_ts ON log (ts);
CREATE TABLE IF NOT EXISTS seen (
  region TEXT NOT NULL, id TEXT NOT NULL, street TEXT, words TEXT, zip TEXT, beds REAL, price REAL,
  found INTEGER, seen_at REAL NOT NULL,
  PRIMARY KEY (region, id)
);
CREATE INDEX IF NOT EXISTS seen_words ON seen (region, words);
-- metered third-party APIs (guarded.py): every successful raw response, and every call. Kept for good.
CREATE TABLE IF NOT EXISTS api_cache (
  api TEXT NOT NULL, key TEXT NOT NULL, endpoint TEXT NOT NULL, request TEXT NOT NULL, response BLOB NOT NULL,
  content_type TEXT NOT NULL, created REAL NOT NULL, origin TEXT NOT NULL,
  PRIMARY KEY (api, key)
);
CREATE TABLE IF NOT EXISTS api_calls (
  id INTEGER PRIMARY KEY, api TEXT NOT NULL, endpoint TEXT NOT NULL, key TEXT NOT NULL, request TEXT NOT NULL,
  charged INTEGER NOT NULL, started REAL NOT NULL, status INTEGER, outcome TEXT
);
-- when each source last answered a visitor's cell with homes (health.py's evidence; written by put_cell)
CREATE TABLE IF NOT EXISTS source_homes (source TEXT PRIMARY KEY, at REAL NOT NULL);
-- feedback sent as GitHub issues (feedback.py): a contact the person chose to give, kept 90 days, never public
CREATE TABLE IF NOT EXISTS feedback (issue INTEGER PRIMARY KEY, created REAL NOT NULL, contact TEXT);
-- each source's daily check (health.py): its last state, kept across restarts
CREATE TABLE IF NOT EXISTS health (
  source TEXT PRIMARY KEY, checked_at REAL NOT NULL, homes INTEGER, failures INTEGER NOT NULL,
  alerted INTEGER NOT NULL, state TEXT NOT NULL, via TEXT NOT NULL
);
-- sources failing their checks (health.py): since when, the GitHub issue opened for it, and whether it has
-- recovered but the issue is still to be closed
CREATE TABLE IF NOT EXISTS source_down (
  source TEXT PRIMARY KEY, since REAL NOT NULL, issue INTEGER, recovered INTEGER NOT NULL DEFAULT 0
);
-- regions already pushed about for having no working source for a kind of listing (health.py)
CREATE TABLE IF NOT EXISTS region_down (region TEXT NOT NULL, channel TEXT NOT NULL, PRIMARY KEY (region, channel));
CREATE TABLE IF NOT EXISTS addresses (
  region TEXT NOT NULL, street TEXT NOT NULL, found INTEGER, checked_at REAL NOT NULL,
  PRIMARY KEY (region, street)
);
-- email alerts for new homes (alerts.py): deleted, not flagged, when an alert ends
CREATE TABLE IF NOT EXISTS alerts (
  id TEXT PRIMARY KEY, pool TEXT NOT NULL, region TEXT NOT NULL, kind TEXT NOT NULL, email TEXT NOT NULL UNIQUE,
  request TEXT NOT NULL, link TEXT, key TEXT NOT NULL, status TEXT NOT NULL, created REAL NOT NULL,
  confirmed REAL, expires REAL NOT NULL, last_day TEXT, last_sent REAL, reminded INTEGER NOT NULL DEFAULT 0,
  unfilled INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS alert_cells (
  alert TEXT NOT NULL, ix INTEGER NOT NULL, iy INTEGER NOT NULL, seeded INTEGER NOT NULL DEFAULT 0, source TEXT,
  PRIMARY KEY (alert, ix, iy)
);
CREATE TABLE IF NOT EXISTS alert_seen (alert TEXT NOT NULL, source TEXT NOT NULL, id TEXT NOT NULL, PRIMARY KEY (alert, source, id));
"""


@dataclass(frozen=True)
class CachedCell:
    listings: list[Listing]
    source: str
    fetched_at: float
    capped: bool


class Store:
    def __init__(
        self,
        path: str = ":memory:",
        clock: Callable[[], float] = time.time,
        cache_keep_s: float = 7 * 86400,
        keep_s: float = 14 * 86400,
    ):
        self.clock = clock
        self.cache_keep_s = cache_keep_s
        self.keep_s = keep_s
        # One connection shared by the event loop and worker threads; every use takes the lock.
        self._lock = threading.Lock()
        self._db = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
        if path != ":memory:":
            self._db.execute("PRAGMA journal_mode=WAL")
        self._db.executescript(SCHEMA)

    def close(self) -> None:
        self._db.close()

    def __del__(self) -> None:
        try:
            self._db.close()
        except Exception:
            pass

    def _run(self, sql: str, args: tuple = ()) -> list[tuple]:
        with self._lock:
            return self._db.execute(sql, args).fetchall()

    # Cell cache

    def get_cell(self, region: str, key: str, cell: Cell) -> CachedCell | None:
        rows = self._run(
            "SELECT listings, source, fetched_at, capped FROM cells WHERE region=? AND key=? AND ix=? AND iy=?",
            (region, key, cell[0], cell[1]),
        )
        if not rows:
            return None
        raw, source, fetched_at, capped = rows[0]
        return CachedCell([Listing.model_validate(x) for x in json.loads(raw)], source, fetched_at, bool(capped))

    def put_cell(
        self, region: str, key: str, cell: Cell, listings: list[Listing], source: str, fetched_at: float, capped: bool
    ) -> None:
        raw = json.dumps([x.model_dump() for x in listings], separators=(",", ":"))
        self._run(
            "INSERT OR REPLACE INTO cells (region, key, ix, iy, source, fetched_at, capped, listings) VALUES (?,?,?,?,?,?,?,?)",
            (region, key, cell[0], cell[1], source, fetched_at, int(capped), raw),
        )
        if listings:
            self._run("INSERT OR REPLACE INTO source_homes (source, at) VALUES (?, ?)", (source, fetched_at))

    def last_homes(self, source: str) -> float | None:
        """When the source last answered a visitor's cell with at least one home, or None."""
        rows = self._run("SELECT at FROM source_homes WHERE source=?", (source,))
        return rows[0][0] if rows else None

    # Feedback

    def put_feedback(self, issue: int, contact: str | None) -> None:
        self._run("INSERT OR REPLACE INTO feedback (issue, created, contact) VALUES (?,?,?)", (issue, self.clock(), contact))

    def feedback_contact(self, issue: int) -> str | None:
        rows = self._run("SELECT contact FROM feedback WHERE issue=?", (issue,))
        return rows[0][0] if rows else None

    # Health checks

    def get_health(self, source: str) -> dict | None:
        rows = self._run(
            "SELECT checked_at, homes, failures, alerted, state, via FROM health WHERE source=?", (source,)
        )
        if not rows:
            return None
        return dict(zip(("checked_at", "homes", "failures", "alerted", "state", "via"), rows[0]))

    def put_health(
        self, source: str, checked_at: float, homes: int | None, failures: int, alerted: int, state: str, via: str
    ) -> None:
        self._run(
            "INSERT OR REPLACE INTO health (source, checked_at, homes, failures, alerted, state, via) VALUES (?,?,?,?,?,?,?)",
            (source, checked_at, homes, failures, alerted, state, via),
        )

    def source_failed(self, source: str, now: float) -> None:
        """A failed check. The first one sets `since`; so does a new failure after a recovery."""
        self._run(
            "INSERT INTO source_down (source, since) VALUES (?,?) ON CONFLICT (source) DO UPDATE SET "
            "since = CASE WHEN recovered THEN excluded.since ELSE since END, recovered = 0",
            (source, now),
        )

    def source_recovered(self, source: str) -> None:
        self._run("DELETE FROM source_down WHERE source=? AND issue IS NULL", (source,))
        self._run("UPDATE source_down SET recovered=1 WHERE source=?", (source,))

    def sources_down(self) -> list[tuple[str, float, int | None, bool]]:
        """(source, failing since, its issue, recovered with the issue still open)."""
        rows = self._run("SELECT source, since, issue, recovered FROM source_down ORDER BY source")
        return [(source, since, issue, bool(recovered)) for source, since, issue, recovered in rows]

    def set_down_issue(self, source: str, issue: int) -> None:
        self._run("UPDATE source_down SET issue=? WHERE source=?", (issue, source))

    def forget_down(self, source: str) -> None:
        self._run("DELETE FROM source_down WHERE source=? AND recovered=1", (source,))

    def regions_down(self) -> set[tuple[str, str]]:
        return set(self._run("SELECT region, channel FROM region_down"))

    def mark_region_down(self, region: str, channel: str, down: bool) -> None:
        if down:
            self._run("INSERT OR IGNORE INTO region_down (region, channel) VALUES (?,?)", (region, channel))
        else:
            self._run("DELETE FROM region_down WHERE region=? AND channel=?", (region, channel))

    # Counters

    def incr(self, counter: str, window_key: str, by: int = 1) -> int:
        rows = self._run(
            "INSERT INTO counters (name, window, value, updated_at) VALUES (?,?,?,?) "
            "ON CONFLICT (name, window) DO UPDATE SET value = value + excluded.value, updated_at = excluded.updated_at "
            "RETURNING value",
            (counter, window_key, by, self.clock()),
        )
        return rows[0][0]

    def get(self, counter: str, window_key: str) -> int:
        rows = self._run("SELECT value FROM counters WHERE name=? AND window=?", (counter, window_key))
        return rows[0][0] if rows else 0

    # Breakers

    def get_breaker(self, source: str) -> tuple[int, float]:
        """(consecutive blocks, open until)."""
        rows = self._run("SELECT failures, open_until FROM breakers WHERE source=?", (source,))
        return (rows[0][0], rows[0][1]) if rows else (0, 0.0)

    def set_breaker(self, source: str, failures: int, open_until: float) -> None:
        self._run(
            "INSERT OR REPLACE INTO breakers (source, failures, open_until) VALUES (?,?,?)", (source, failures, open_until)
        )

    # Turnstile tokens

    def has_token(self, token_hash: str) -> bool:
        """Whether this token was recorded before. Records nothing."""
        return bool(self._run("SELECT 1 FROM tokens WHERE hash=?", (token_hash,)))

    def seen_token(self, token_hash: str) -> bool:
        """Whether this token was seen before. Records it either way."""
        with self._lock:
            cur = self._db.execute("INSERT OR IGNORE INTO tokens (hash, seen_at) VALUES (?,?)", (token_hash, self.clock()))
            return cur.rowcount == 0

    # Lookup log

    def log(self, line: str) -> None:
        self._run("INSERT INTO log (ts, line) VALUES (?,?)", (self.clock(), line))

    def log_lines(self) -> list[str]:
        return [r[0] for r in self._run("SELECT line FROM log ORDER BY ts, rowid")]

    # Rentals seen, for the bait check (bait.py): what each said, and whether its address is a real one

    def put_seen(self, region: str, rows: list[tuple]) -> None:
        """Rows of (id, street, words, zip, beds, price, found)."""
        now = self.clock()
        with self._lock:
            self._db.execute("BEGIN")
            try:
                self._db.executemany(
                    "INSERT OR REPLACE INTO seen (region, id, street, words, zip, beds, price, found, seen_at) VALUES (?,?,?,?,?,?,?,?,?)",
                    [(region, *r, now) for r in rows],
                )
                self._db.execute("COMMIT")
            except BaseException:
                self._db.execute("ROLLBACK")
                raise

    def word_groups(self, region: str, words: list[str]) -> dict[str, tuple[int, int, int]]:
        """For each text: (different streets it's used at, how many of those were checked, how many weren't found)."""
        out: dict[str, tuple[int, int, int]] = {}
        for i in range(0, len(words), 500):
            part = words[i : i + 500]
            rows = self._run(
                "SELECT words, COUNT(DISTINCT street), COUNT(DISTINCT CASE WHEN found IS NOT NULL THEN street END), "
                "COUNT(DISTINCT CASE WHEN found = 0 THEN street END) FROM seen "
                f"WHERE region=? AND words IN ({','.join('?' * len(part))}) GROUP BY words",
                (region, *part),
            )
            out.update({r[0]: (r[1], r[2], r[3]) for r in rows})
        return out

    def rents(self, region: str, zips: list[str]) -> list[tuple[str, float, float, str | None]]:
        """(zip, beds, rent, words) of every rental seen in these ZIP codes."""
        out: list = []
        for i in range(0, len(zips), 500):
            part = zips[i : i + 500]
            out += self._run(
                f"SELECT zip, beds, price, words FROM seen WHERE region=? AND zip IN ({','.join('?' * len(part))}) "
                "AND beds IS NOT NULL AND price IS NOT NULL",
                (region, *part),
            )
        return out

    def get_addresses(self, region: str, streets: list[str]) -> dict[str, bool | None]:
        out: dict[str, bool | None] = {}
        for i in range(0, len(streets), 500):
            part = streets[i : i + 500]
            rows = self._run(
                f"SELECT street, found FROM addresses WHERE region=? AND street IN ({','.join('?' * len(part))})", (region, *part)
            )
            out.update({r[0]: None if r[1] is None else bool(r[1]) for r in rows})
        return out

    def put_addresses(self, region: str, found: dict[str, bool | None]) -> None:
        now = self.clock()
        with self._lock:
            self._db.execute("BEGIN")
            try:
                self._db.executemany(
                    "INSERT OR REPLACE INTO addresses (region, street, found, checked_at) VALUES (?,?,?,?)",
                    [(region, k, None if v is None else int(v), now) for k, v in found.items()],
                )
                self._db.execute("COMMIT")
            except BaseException:
                self._db.execute("ROLLBACK")
                raise

    # Metered APIs (guarded.py): the record of raw responses and the ledger of calls, never purged

    def get_api_cache(self, api: str, key: str) -> tuple[bytes, str] | None:
        rows = self._run("SELECT response, content_type FROM api_cache WHERE api=? AND key=?", (api, key))
        return (bytes(rows[0][0]), rows[0][1]) if rows else None

    def put_api_cache(self, api: str, key: str, endpoint: str, request: str, response: bytes, content_type: str,
                      created: float, origin: str) -> None:
        self._run("INSERT OR REPLACE INTO api_cache (api, key, endpoint, request, response, content_type, created, origin) "
                  "VALUES (?,?,?,?,?,?,?,?)", (api, key, endpoint, request, response, content_type, created, origin))

    def api_cache_count(self, api: str) -> int:
        return self._run("SELECT count(*) FROM api_cache WHERE api=?", (api,))[0][0]

    def api_call_start(self, api: str, endpoint: str, key: str, request: str, charged: int, started: float) -> int:
        rows = self._run("INSERT INTO api_calls (api, endpoint, key, request, charged, started) VALUES (?,?,?,?,?,?) RETURNING id",
                         (api, endpoint, key, request, charged, started))
        return rows[0][0]

    def api_call_end(self, call_id: int, status: int | None, outcome: str) -> None:
        self._run("UPDATE api_calls SET status=?, outcome=? WHERE id=?", (status, outcome, call_id))

    def api_calls(self, api: str, limit: int = 50) -> list[tuple]:
        return self._run("SELECT started, endpoint, charged, status, outcome FROM api_calls WHERE api=? ORDER BY id DESC LIMIT ?",
                         (api, limit))

    # Housekeeping

    def purge(self, now: float) -> None:
        """Drop cache entries past stale-if-error, and counters, tokens and logs past retention."""
        self._run("DELETE FROM cells WHERE fetched_at < ?", (now - self.cache_keep_s,))
        # (a metered API's counters are its monthly allowance: never purged, or a quiet fortnight would reset the month)
        self._run("DELETE FROM counters WHERE updated_at < ? AND name NOT LIKE 'guard:%'", (now - self.keep_s,))
        self._run("DELETE FROM tokens WHERE seen_at < ?", (now - self.keep_s,))
        self._run("DELETE FROM log WHERE ts < ?", (now - self.keep_s,))
        # rentals and addresses last seen a month ago: listings come and go, and our address data is rebuilt
        self._run("DELETE FROM seen WHERE seen_at < ?", (now - 30 * 86400,))
        self._run("DELETE FROM addresses WHERE checked_at < ?", (now - 30 * 86400,))
        self._run("DELETE FROM feedback WHERE created < ?", (now - 90 * 86400,))
