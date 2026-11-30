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

    # Housekeeping

    def purge(self, now: float) -> None:
        """Drop cache entries past stale-if-error, and counters, tokens and logs past retention."""
        self._run("DELETE FROM cells WHERE fetched_at < ?", (now - self.cache_keep_s,))
        self._run("DELETE FROM counters WHERE updated_at < ?", (now - self.keep_s,))
        self._run("DELETE FROM tokens WHERE seen_at < ?", (now - self.keep_s,))
        self._run("DELETE FROM log WHERE ts < ?", (now - self.keep_s,))
