"""Public transport timetables for the browser ("HAHS" stops + "HAHT" connection tiles), read by
engine/src/transit.ts.

A region lists its GTFS feeds (``Feed``). The step picks one ordinary weekday (``service_date``),
keeps every vehicle movement between two consecutive stops (a *connection*) that arrives at or
before the arrive-by time and leaves no earlier than ``WINDOW_S`` before it, and writes them as tiles
by the departure stop's position. The engine scans them latest-first (a reverse Connection Scan),
so it finds, for every stop, the latest time you can be there and still arrive by the arrive-by time.

Connections are split into two layers so a long query doesn't have to load every bus in the country:
``fast`` (rail, coach, ferry: few, long) in large tiles and ``local`` (bus, metro, tram, the rest)
in small ones. The engine loads tiles around everything it reaches, as far as each layer's top
speed could have carried someone in the time left.

Layout (little-endian; u32 arrays before u16/u8 so typed-array views stay aligned)::

    stops.bin:  char[4] "HAHS" | u8 version=1 | u8[3] reserved | u32 n
                i32 lonE6[n] | i32 latE6[n]
    <layer>/<z>/<x>/<y>.bin:
                char[4] "HAHT" | u8 version=1 | u8 layer (0 local, 1 fast) | u8 z | u8 reserved   (20-byte header)
                u32 x | u32 y | u32 m
                u32 depStop[m] | u32 arrStop[m] | u32 trip[m]
                u16 dep[m] | u16 arr[m]    (seconds after the window's start)
                u8  cat[m]                 (category in the low 6 bits; 0x40: no boarding at the
                                            departure stop, 0x80: no alighting at the arrival stop)
                sorted by arr descending, then dep descending

Trips and stops are numbered across the whole region (every feed), so connections in different tiles
of one trip share a trip number.
"""

from __future__ import annotations

import datetime as dt
import json
import logging
import math
import shutil
import struct
import tempfile
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np

from .roads.tiles import lonlat_to_tile
from .sources import Source, fetch

log = logging.getLogger(__name__)

# how old a feed's cached copy may be before it is downloaded again, for a feed that says it can be
# (``Feed.max_age_days``): agencies replace their file in place every few weeks
FEED_MAX_AGE_DAYS = 7


# feeds downloaded again in this run because their copy had run out (build_timetable): once each
_refetched: set[str] = set()


def _path(feed: Feed) -> Path:
    """The feed's file: downloaded again when older than its ``max_age_days`` (when it has one)."""
    return fetch(feed.source) if feed.max_age_days is None else fetch(feed.source, max_age_days=feed.max_age_days)

# Connection categories (u8 in the tiles). The engine's modes are sets of these (MODE_CATEGORIES).
BUS, COACH, RAIL, METRO, TRAM, FERRY, OTHER = 1, 2, 3, 4, 5, 6, 7
# GTFS pickup_type / drop_off_type 1 ("no pickup" / "no drop off"), carried in the category byte
NO_BOARD, NO_ALIGHT = 0x40, 0x80
CATEGORY_NAMES = {BUS: "bus", COACH: "coach", RAIL: "rail", METRO: "metro", TRAM: "tram", FERRY: "ferry", OTHER: "other"}
# What each of the app's public transport modes may ride (walking is always allowed).
MODE_CATEGORIES = {
    "bus": [BUS],
    "coach": [COACH],
    "train": [RAIL, METRO, TRAM, OTHER],
    "transit": [BUS, COACH, RAIL, METRO, TRAM, FERRY, OTHER],
}
# A mode is offered only where the region's timetables have at least this many of its connections
# in the morning window (a stray route doesn't make "Coach" worth a button).
MIN_MODE_CONNECTIONS = 200

LAYERS = [
    # id, code, tile zoom, top speed as the crow flies (m/s): how far the engine looks for tiles
    {"id": "local", "code": 0, "z": 10, "maxSpeedMs": 18.0, "cats": [BUS, METRO, TRAM, OTHER]},
    {"id": "fast", "code": 1, "z": 7, "maxSpeedMs": 75.0, "cats": [RAIL, COACH, FERRY]},
]

WINDOW_S = 2 * 3600  # the longest journey the app offers (MINUTE_CHOICES in app/src/words.ts)

STOPS_HEADER = struct.Struct("<4sB3xI")
TILE_HEADER = struct.Struct("<4sBBBBIII")


def route_category(route_type: int) -> int | None:
    """GTFS route_type (basic or extended) to a category; None for what can't be planned on
    (taxis, demand-responsive buses, air)."""
    t = route_type
    basic = {0: TRAM, 1: METRO, 2: RAIL, 3: BUS, 4: FERRY, 5: TRAM, 6: OTHER, 7: OTHER, 11: BUS, 12: METRO}
    if t in basic:
        return basic[t]
    if 100 <= t < 200:
        return RAIL
    if 200 <= t < 300:
        return COACH
    if 400 <= t < 500:
        return METRO
    if t in (715, 1500, 1501, 1502, 1503, 1504, 1505, 1506, 1507) or 1100 <= t < 1200:
        return None  # demand-responsive bus, taxis, air
    if 700 <= t < 900:
        return BUS  # 800: trolleybus
    if 900 <= t < 1000:
        return TRAM
    if 1000 <= t < 1100 or t == 1200:
        return FERRY
    if 1300 <= t < 1500 or 1700 <= t < 1800:
        return OTHER  # aerial, funicular, miscellaneous
    if 300 <= t < 700:
        return RAIL  # suburban (300), urban rail (500/600)
    return None


@dataclass(frozen=True)
class Feed:
    """One GTFS feed of a region."""

    id: str  # short, unique in the region: "ovapi", "bods-scotland"
    source: Source
    # Times in the feed are in the agency's timezone (agency.txt); a feed that says UTC for local
    # services (FlixBus's) can be told otherwise here.
    timezone: str | None = None
    # Intercity operators that file their routes as buses (FlixBus, Greyhound): count them as coaches.
    coach: bool = False
    # A feed whose dates stop short of the service date, for a network whose timetable hardly
    # changes (Metro de Madrid's last file ended in May 2026; Vigo publishes one rolling week): read
    # on the nearest same weekday inside its dates. Said in the feed's entry in transit-meta.json.
    same_weekday: bool = False
    # A statement the publisher's terms require wherever its data is shown (MCTS: "not sponsored or
    # operated by MTS or MCTS"). Such a feed is always named in the app's credits, with the date its
    # file was last updated and the date its service runs to (manifest._feed_credits).
    credit: str | None = None
    # Download the feed again when the cached copy is older than this many days (sources.fetch).
    # None: read as cached. Only for a feed whose Source URL is the file itself: a feed made from
    # another file (Victoria's inner zips, EMT Madrid without frequencies, Hong Kong's trams) is
    # cached under its parent's URL, and downloading that would put the parent in its place.
    max_age_days: float | None = None
    # With ``same_weekday``: the dates to read it inside, where its own span misleads. Mexico City's
    # feed (2026-12-09) has one small 2026 service and twelve, Metro's and RTP's among them, that end
    # on 2025-12-31: its span holds the service date, but its network doesn't run on it.
    within: tuple[dt.date, dt.date] | None = None
    # With ``same_weekday``: take its dates from feed_info.txt or calendar.txt, not from every day
    # calendar_dates.txt adds. Zaragoza's file (2026-12-11) has buses in calendar.txt to 2026-10-05
    # and its tram in calendar_dates.txt to 2026-12-31: by all its days the service date is inside,
    # and only the tram runs on it. These follow the file when the operator publishes new dates.
    weekday_by_calendar: bool = False


@dataclass
class Timetable:
    """Connections of every feed for one day, numbered across the region."""

    date: dt.date
    arrive_by_s: int
    stop_lon: np.ndarray = field(default_factory=lambda: np.zeros(0))
    stop_lat: np.ndarray = field(default_factory=lambda: np.zeros(0))
    dep_stop: np.ndarray = field(default_factory=lambda: np.zeros(0, np.uint32))
    arr_stop: np.ndarray = field(default_factory=lambda: np.zeros(0, np.uint32))
    trip: np.ndarray = field(default_factory=lambda: np.zeros(0, np.uint32))
    dep: np.ndarray = field(default_factory=lambda: np.zeros(0, np.int32))  # seconds after midnight
    arr: np.ndarray = field(default_factory=lambda: np.zeros(0, np.int32))
    cat: np.ndarray = field(default_factory=lambda: np.zeros(0, np.uint8))
    # the departure stop's place in its trip: orders a trip's simultaneous hops (zero-length ones)
    seq: np.ndarray | None = None
    # NO_BOARD / NO_ALIGHT per connection (None: none restricted)
    flags: np.ndarray | None = None
    n_trips: int = 0
    feeds: list[dict] = field(default_factory=list)
    # how many feeds' own dates hold the day, of those with dates (None: the day was given)
    date_coverage: dict | None = None


def service_date(today: dt.date, country: str, subdiv: str | None = None, *, ranges: list[tuple[dt.date, dt.date]] = ()) -> dt.date:
    """An ordinary Tuesday: not in a week with a public holiday or round Christmas and New Year,
    and inside as many feeds' dates as possible. The first one at least a week ahead that every
    feed covers, as before (feeds firm up close to the day, and the build is published days later).
    Failing that, the one inside the most feeds among the next two months *and the last three
    weeks*, the nearest to a week ahead on a tie: a recent Tuesday the feeds still hold is as real
    a timetable. Built on 2026-12-09, the first ordinary Tuesday ahead was 2027-01-12, past the
    end of most Canadian feeds (their winter timetables weren't out): no TTC, STM or TransLink."""
    import holidays

    hols = holidays.country_holidays(country, subdiv=subdiv, years=range(today.year - 1, today.year + 2))

    def ordinary(d: dt.date) -> bool:
        week = [d - dt.timedelta(days=1) + dt.timedelta(days=k) for k in range(5)]  # Mon..Fri
        festive = (d.month == 12 and d.day >= 20) or (d.month == 1 and d.day <= 6)
        return not festive and not any(w in hols for w in week)

    def tuesday_on_or_after(d: dt.date) -> dt.date:
        return d + dt.timedelta(days=(1 - d.weekday()) % 7)

    ahead = tuesday_on_or_after(today + dt.timedelta(days=7))
    for i in range(26):
        d = ahead + dt.timedelta(days=7 * i)
        if ordinary(d) and all(a <= d <= b for a, b in ranges):
            return d
    candidates = [d for i in range(-4, 9) if ordinary(d := ahead + dt.timedelta(days=7 * i)) and d >= today - dt.timedelta(days=21)]
    if not candidates:
        raise RuntimeError("no ordinary Tuesday near this date")
    best = max(candidates, key=lambda d: (sum(a <= d <= b for a, b in ranges), -abs((d - ahead).days)))
    covered = sum(a <= best <= b for a, b in ranges)
    log.warning("no ordinary Tuesday from a week ahead suits every feed's dates; %s (from the last few weeks or the "
                "next two months) suits %d of %d", best, covered, len(ranges))
    return best


# Legacy zone names some agencies still write (agency.txt). Debian moved them to tzdata-legacy, which
# the builder's image lacks: on 2026-12-09 three Wisconsin feeds were skipped for "US/Central".
_LEGACY_ZONES = {
    "US/Eastern": "America/New_York", "US/Central": "America/Chicago", "US/Mountain": "America/Denver",
    "US/Pacific": "America/Los_Angeles", "US/Alaska": "America/Anchorage", "US/Hawaii": "Pacific/Honolulu",
    "US/Arizona": "America/Phoenix", "US/East-Indiana": "America/Indiana/Indianapolis", "US/Michigan": "America/Detroit",
    "US/Aleutian": "America/Adak", "US/Samoa": "Pacific/Pago_Pago", "Canada/Eastern": "America/Toronto",
    "Canada/Central": "America/Winnipeg", "Canada/Mountain": "America/Edmonton", "Canada/Pacific": "America/Vancouver",
    "Canada/Atlantic": "America/Halifax", "Canada/Newfoundland": "America/St_Johns", "Canada/Saskatchewan": "America/Regina",
}


def _zone(name: str) -> ZoneInfo:
    """A time zone by name, legacy names ("US/Central") included whatever the system holds."""
    try:
        return ZoneInfo(name)
    except Exception:  # noqa: BLE001 - ZoneInfoNotFoundError, or a malformed name
        if name in _LEGACY_ZONES:
            return ZoneInfo(_LEGACY_ZONES[name])
        raise


def _last_modified(url: str) -> dt.date | None:
    """The day the server says the file at ``url`` last changed (its Last-Modified), or None."""
    import email.utils

    import requests

    from .sources import USER_AGENT

    try:
        r = requests.head(url, allow_redirects=True, timeout=30, headers={"User-Agent": USER_AGENT})
        stamp = r.headers.get("Last-Modified") if r.ok else None
        return email.utils.parsedate_to_datetime(stamp).date() if stamp else None
    except Exception:  # noqa: BLE001 - no date is shown rather than a wrong one
        return None


def _weekday_range(feed: Feed, path: Path) -> tuple[dt.date, dt.date] | None:
    """The dates a ``same_weekday`` feed is read inside (``Feed.within``, ``weekday_by_calendar``)."""
    if feed.within:
        return feed.within
    return feed_dates(path) if feed.weekday_by_calendar else feed_dates(path, calendar_dates=True)


def _credit(feed: Feed, path: Path) -> dict:
    """What a feed's terms ask the app to show beside its name: the statement, the day its file was
    last updated (its newest member, as the publisher wrote it) and the last day its service runs."""
    out: dict = {"credit": feed.credit}
    try:
        with zipfile.ZipFile(path) as z:
            # (a zip written without dates says 1980: no date, then)
            stamps = [dt.date(*i.date_time[:3]) for i in z.infolist() if i.date_time[0] >= 2000]
        if stamps:
            out["updated"] = max(stamps).isoformat()
        elif updated := _last_modified(feed.source.url):
            # (MCTS's members are all dated 1980 and it has no feed_info.txt: its server's date)
            out["updated"] = updated.isoformat()
        if dates := feed_dates(path, calendar_dates=True):
            out["validTo"] = dates[1].isoformat()
    except Exception as e:  # noqa: BLE001 - the statement is still shown; the dates are only missing
        log.warning("transit feed %s: no dates for its credit line (%s)", feed.id, e)
    return out


def feed_dates(zip_path: Path, *, calendar_dates: bool = False) -> tuple[dt.date, dt.date] | None:
    """The dates a feed says it covers (feed_info.txt, else calendar.txt's extremes; with
    ``calendar_dates``, calendar.txt and calendar_dates.txt only: the days it actually runs)."""
    import duckdb

    sources = (("calendar.txt", ("start_date", "end_date")), ("calendar_dates.txt", ("date", "date"))) if calendar_dates else \
        (("feed_info.txt", ("feed_start_date", "feed_end_date")), ("calendar.txt", ("start_date", "end_date")))
    found: list[tuple[dt.date, dt.date]] = []
    with zipfile.ZipFile(zip_path) as z, tempfile.TemporaryDirectory() as tmp:
        names = {Path(n).name: n for n in z.namelist() if not n.endswith("/")}
        con = duckdb.connect()
        for name, cols in sources:
            if name not in names:
                continue
            path = str(Path(tmp) / name)
            with z.open(names[name]) as fin, open(path, "wb") as fout:
                shutil.copyfileobj(fin, fout)
            try:
                row = con.execute(f"SELECT min(trim({cols[0]})), max(trim({cols[1]})) FROM read_csv(?, all_varchar=true, header=true)", [path]).fetchone()
            except Exception:  # noqa: BLE001 - a feed_info without the optional dates
                continue
            if row and row[0] and row[1]:
                r = dt.datetime.strptime(row[0].strip(), "%Y%m%d").date(), dt.datetime.strptime(row[1].strip(), "%Y%m%d").date()
                if not calendar_dates:
                    return r
                found.append(r)
    return (min(a for a, _ in found), max(b for _, b in found)) if found else None


def same_weekday_inside(date: dt.date, start: dt.date, end: dt.date) -> dt.date:
    """``date`` moved by whole weeks to the nearest day inside ``start``..``end`` (``date`` itself when inside)."""
    if date > end:
        return date - dt.timedelta(days=7 * -(-(date - end).days // 7))
    if date < start:
        return date + dt.timedelta(days=7 * -(-(start - date).days // 7))
    return date


def _utf8(path: Path) -> None:
    """A feed file that isn't UTF-8 (GTFS says it must be; some are Windows-1252) rewritten as
    UTF-8, so the reader doesn't drop its rows."""
    import codecs

    dec = codecs.getincrementaldecoder("utf-8")()
    try:
        with open(path, "rb") as f:
            while chunk := f.read(1 << 20):
                dec.decode(chunk)
            dec.decode(b"", final=True)
        return
    except UnicodeDecodeError:
        pass
    tmp = path.with_name(path.name + ".utf8")
    with open(path, encoding="cp1252", errors="replace", newline="") as fin, open(tmp, "w", encoding="utf-8", newline="") as fout:
        shutil.copyfileobj(fin, fout, 1 << 20)
    tmp.replace(path)


_SECS = """CREATE OR REPLACE MACRO secs(t) AS CASE WHEN t IS NULL OR trim(t) = '' THEN NULL ELSE
    TRY_CAST(split_part(trim(t), ':', 1) AS INT) * 3600 + TRY_CAST(split_part(trim(t), ':', 2) AS INT) * 60
    + TRY_CAST(split_part(trim(t), ':', 3) AS INT) END"""
_WEEKDAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]


def read_feed(zip_path: Path, date: dt.date, lo_s: int, hi_s: int, *, region_tz: str | None, feed_tz: str | None = None) -> dict:
    """Connections of one feed on ``date`` that leave at or after ``lo_s`` and arrive by ``hi_s``
    (seconds after the region's local midnight). Returns arrays keyed like ``Timetable``'s plus the
    feed's own stop and trip ids."""
    import duckdb

    want = ["agency.txt", "stops.txt", "routes.txt", "trips.txt", "stop_times.txt", "calendar.txt", "calendar_dates.txt", "frequencies.txt"]
    with zipfile.ZipFile(zip_path) as z, tempfile.TemporaryDirectory() as tmp:
        names = {Path(n).name: n for n in z.namelist() if not n.endswith("/")}
        have = {}
        for w in want:
            if w in names:
                with z.open(names[w]) as fin, open(Path(tmp) / w, "wb") as fout:
                    shutil.copyfileobj(fin, fout)
                _utf8(Path(tmp) / w)
                if (Path(tmp) / w).stat().st_size > 0:
                    have[w] = str(Path(tmp) / w)
        for need in ("stops.txt", "routes.txt", "trips.txt", "stop_times.txt"):
            if need not in have:
                raise RuntimeError(f"{zip_path}: no {need}")
        con = duckdb.connect()
        con.execute("SET preserve_insertion_order = false")
        con.execute(_SECS)

        def table(name: str) -> str:
            # (the delimiter said, not sniffed: GTFS is always commas; and not strict, for quotes
            # inside quotes left undoubled: Andalusia's stops.txt has `"Oasis " Viveros ""`, and
            # DuckDB's sniffer gave up on the file or took it for one column)
            return f"read_csv('{have[name]}', all_varchar=true, header=true, delim=',', quote='\"', ignore_errors=true, strict_mode=false)"

        # the feed's time zone, against the region's: times shift by the difference on the day
        tz = feed_tz
        if tz is None and "agency.txt" in have:
            # the zone most agencies give (an aggregate feed may list several)
            row = con.execute(f"SELECT mode(trim(agency_timezone)) FROM {table('agency.txt')}").fetchone()
            tz = (row[0] or "").strip() if row else None
        shift = 0
        # (no region time zone: a country with several, Australia. Each feed is read on its own
        # clock, so "arrive by 09:00" is 09:00 where the journey is)
        if tz and region_tz and tz != region_tz:
            noon = dt.datetime.combine(date, dt.time(12))
            shift = int((noon.replace(tzinfo=_zone(region_tz)).utcoffset() - noon.replace(tzinfo=_zone(tz)).utcoffset()).total_seconds())

        ymd = date.strftime("%Y%m%d")
        parts = []
        if "calendar.txt" in have:
            parts.append(f"SELECT trim(service_id) s FROM {table('calendar.txt')} WHERE trim(start_date) <= '{ymd}' "
                         f"AND trim(end_date) >= '{ymd}' AND trim({_WEEKDAYS[date.weekday()]}) = '1'")
        if "calendar_dates.txt" in have:
            parts.append(f"SELECT trim(service_id) s FROM {table('calendar_dates.txt')} WHERE trim(date) = '{ymd}' AND trim(exception_type) = '1'")
        if not parts:
            raise RuntimeError(f"{zip_path}: no calendar")
        removed = (f"SELECT trim(service_id) s FROM {table('calendar_dates.txt')} WHERE trim(date) = '{ymd}' AND trim(exception_type) = '2'"
                   if "calendar_dates.txt" in have else "SELECT NULL::VARCHAR s WHERE false")
        con.execute(f"CREATE TEMP TABLE active AS SELECT DISTINCT s FROM ({' UNION ALL '.join(parts)}) WHERE s NOT IN ({removed})")
        con.execute(f"""CREATE TEMP TABLE tr AS SELECT trim(t.trip_id) trip_id, TRY_CAST(trim(r.route_type) AS INT) route_type
            FROM {table('trips.txt')} t JOIN {table('routes.txt')} r ON trim(t.route_id) = trim(r.route_id)
            WHERE trim(t.service_id) IN (SELECT s FROM active) AND TRY_CAST(trim(r.route_type) AS INT) IS NOT NULL""")
        # optional columns: "1" means no pickup / no drop off there
        with open(have["stop_times.txt"], encoding="utf-8-sig", errors="replace") as fh:
            st_cols = {c.strip().strip('"') for c in fh.readline().split(",")}

        def flag(col: str) -> str:
            return f"coalesce(TRY_CAST(trim({col}) AS INT), 0) = 1" if col in st_cols else "false"

        # stop times of the day's trips. A stop without a time (most of Orlando's LYNX and
        # Huntsville's Orbit: only timepoints are timed) is timed between the timed stops either
        # side, as GTFS says: by shape_dist_traveled where the feed gives it, else by its place
        # along the trip. Untimed stops before a trip's first time or after its last are dropped.
        # (Until 2026-12-09 every untimed stop was dropped, so you could board only at timepoints)
        dist = "TRY_CAST(trim(shape_dist_traveled) AS DOUBLE)" if "shape_dist_traveled" in st_cols else "NULL::DOUBLE"
        con.execute(f"""CREATE TEMP TABLE st0 AS SELECT trim(trip_id) trip_id, TRY_CAST(trim(stop_sequence) AS INT) seq, trim(stop_id) stop_id,
                coalesce(secs(arrival_time), secs(departure_time)) a, coalesce(secs(departure_time), secs(arrival_time)) d,
                {dist} x, {flag('pickup_type')} no_board, {flag('drop_off_type')} no_alight
            FROM {table('stop_times.txt')} WHERE trim(trip_id) IN (SELECT trip_id FROM tr)""")
        con.execute("""CREATE TEMP TABLE st AS
            WITH n AS (SELECT *, row_number() OVER (PARTITION BY trip_id ORDER BY seq) i FROM st0),
            w AS (SELECT *,
                last_value(CASE WHEN a IS NOT NULL THEN i END IGNORE NULLS) OVER before pi,
                -- (the distance of that same timed stop: NaN when it has none, not an earlier one's)
                last_value(CASE WHEN a IS NOT NULL THEN coalesce(x, 'NaN'::DOUBLE) END IGNORE NULLS) OVER before px,
                last_value(d IGNORE NULLS) OVER before pd,
                first_value(CASE WHEN a IS NOT NULL THEN i END IGNORE NULLS) OVER after ni,
                first_value(CASE WHEN a IS NOT NULL THEN coalesce(x, 'NaN'::DOUBLE) END IGNORE NULLS) OVER after nx,
                first_value(a IGNORE NULLS) OVER after na
              FROM n WINDOW before AS (PARTITION BY trip_id ORDER BY i ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW),
                            after AS (PARTITION BY trip_id ORDER BY i ROWS BETWEEN CURRENT ROW AND UNBOUNDED FOLLOWING)),
            t AS (SELECT *, CASE WHEN a IS NOT NULL THEN NULL
                     WHEN x IS NOT NULL AND NOT isnan(px) AND NOT isnan(nx) AND nx > px THEN least(greatest((x - px) / (nx - px), 0), 1)
                     ELSE least(greatest((i - pi)::DOUBLE / (ni - pi), 0), 1) END f FROM w)
            SELECT trip_id, seq, stop_id,
                   coalesce(a, CAST(round(pd + (na - pd) * f) AS INTEGER)) a, coalesce(d, CAST(round(pd + (na - pd) * f) AS INTEGER)) d,
                   no_board, no_alight
            FROM t WHERE a IS NOT NULL OR (pd IS NOT NULL AND na IS NOT NULL AND na >= pd)""")
        con.execute("""CREATE TEMP TABLE conn AS SELECT * FROM (
                SELECT trip_id, trip_id base, stop_id dep_stop, d dep, lead(stop_id) OVER w arr_stop, lead(a) OVER w arr, seq,
                       no_board, lead(no_alight) OVER w no_alight
                FROM st WINDOW w AS (PARTITION BY trip_id ORDER BY seq)) WHERE arr_stop IS NOT NULL AND arr >= dep""")
        # frequency-based trips: the stop times are a pattern, repeated every headway
        if "frequencies.txt" in have:
            con.execute(f"""CREATE TEMP TABLE fq AS SELECT trim(trip_id) trip_id, secs(start_time) s0, secs(end_time) s1,
                    TRY_CAST(trim(headway_secs) AS INT) h FROM {table('frequencies.txt')}
                WHERE TRY_CAST(trim(headway_secs) AS INT) > 0 AND trip_id IS NOT NULL AND secs(start_time) IS NOT NULL AND secs(end_time) IS NOT NULL""")
            con.execute("""CREATE TEMP TABLE conn2 AS
                SELECT c.trip_id || '#' || f.s0 || '#' || k.k trip_id, c.base, c.dep_stop, c.dep - f.first + f.s0 + k.k * f.h dep,
                       c.arr_stop, c.arr - f.first + f.s0 + k.k * f.h arr, c.seq, c.no_board, c.no_alight
                FROM conn c JOIN (SELECT fq.*, (SELECT min(d) FROM st WHERE st.trip_id = fq.trip_id) first FROM fq) f ON c.trip_id = f.trip_id,
                     LATERAL (SELECT unnest(range(0, (f.s1 - f.s0 - 1) // f.h + 1)) k) k
                UNION ALL SELECT * FROM conn WHERE trip_id NOT IN (SELECT trip_id FROM fq)""")
            con.execute("DROP TABLE conn")
            con.execute("ALTER TABLE conn2 RENAME TO conn")
        rows = con.execute(f"""SELECT c.trip_id, c.dep_stop, c.arr_stop, c.dep + {shift}, c.arr + {shift}, tr.route_type, coalesce(c.seq, 0) seq,
                (CASE WHEN c.no_board THEN 64 ELSE 0 END) + (CASE WHEN c.no_alight THEN 128 ELSE 0 END) flags
            FROM conn c JOIN tr ON c.base = tr.trip_id
            WHERE c.dep + {shift} >= {lo_s} AND c.arr + {shift} <= {hi_s}""").fetchnumpy()
        stops = con.execute(f"""SELECT trim(stop_id) stop_id, TRY_CAST(trim(stop_lon) AS DOUBLE) lon, TRY_CAST(trim(stop_lat) AS DOUBLE) lat
            FROM {table('stops.txt')} WHERE TRY_CAST(trim(stop_lon) AS DOUBLE) BETWEEN -180 AND 180
                AND TRY_CAST(trim(stop_lat) AS DOUBLE) BETWEEN -90 AND 90
                AND NOT (TRY_CAST(trim(stop_lon) AS DOUBLE) = 0 AND TRY_CAST(trim(stop_lat) AS DOUBLE) = 0)""").fetchnumpy()
    cats = np.array([route_category(int(t)) if t is not None and not (isinstance(t, float) and math.isnan(t)) else None
                     for t in _values(rows["route_type"])], dtype=object)
    keep = np.array([c is not None for c in cats], dtype=bool)
    return {
        "trip": np.asarray(_values(rows["trip_id"]), dtype=object)[keep],
        "dep_stop": np.asarray(_values(rows["dep_stop"]), dtype=object)[keep],
        "arr_stop": np.asarray(_values(rows["arr_stop"]), dtype=object)[keep],
        "dep": np.asarray(_values(rows[list(rows)[3]]), dtype=np.int64)[keep],
        "arr": np.asarray(_values(rows[list(rows)[4]]), dtype=np.int64)[keep],
        "cat": cats[keep].astype(np.uint8),
        "seq": np.asarray(_values(rows["seq"]), dtype=np.int64)[keep],
        "flags": np.asarray(_values(rows["flags"]), dtype=np.uint8)[keep],
        "stop_id": np.asarray(_values(stops["stop_id"]), dtype=object),
        "stop_lon": np.asarray(_values(stops["lon"]), dtype=np.float64),
        "stop_lat": np.asarray(_values(stops["lat"]), dtype=np.float64),
        "timezone": tz,
        "shift_s": shift,
    }


def _values(a) -> list:
    """A duckdb numpy column (possibly masked) as a plain list."""
    if isinstance(a, np.ma.MaskedArray):
        return a.filled(None if a.dtype == object else 0).tolist() if a.dtype == object else a.filled(0).tolist()
    return a.tolist()


def build_timetable(feeds: list[Feed], date: dt.date, *, arrive_by: str = "09:00", region_tz: str | None,
                    bbox: tuple[float, float, float, float] | None = None) -> Timetable:
    h, m = (int(x) for x in arrive_by.split(":"))
    hi = h * 3600 + m * 60
    lo = hi - WINDOW_S
    tt = Timetable(date=date, arrive_by_s=hi)
    stop_index: dict[tuple[str, str], int] = {}
    lons: list[float] = []
    lats: list[float] = []
    trip_index: dict[tuple[str, str], int] = {}
    cols: dict[str, list[np.ndarray]] = {k: [] for k in ("dep_stop", "arr_stop", "trip", "dep", "arr", "cat", "seq", "flags")}
    for feed in feeds:
        read_on = date
        try:
            path = _path(feed)
            if feed.same_weekday and (r := _weekday_range(feed, path)):
                read_on = same_weekday_inside(date, *r)
                if read_on != date:
                    log.info("transit feed %s: its dates are %s to %s; read on %s", feed.id, r[0], r[1], read_on)
            f = read_feed(path, read_on, lo, hi, region_tz=region_tz, feed_tz=feed.timezone)
            if (not len(f["dep"]) and feed.max_age_days is not None and feed.source.key not in _refetched
                    and (own := feed_dates(path, calendar_dates=True)) and own[1] < read_on):
                # nothing on the day, from a copy younger than max_age_days whose own service ends
                # before it: the agency has likely replaced its file since (Tulsa's, 2026-12-10: the
                # copy from two days before had ended, and validate failed Oklahoma). Downloaded
                # once more, once a run, and read again. (A feed that simply runs nothing that
                # morning, a ferry or a weekend service, isn't asked again)
                _refetched.add(feed.source.key)
                try:
                    fresh = fetch(feed.source, refresh=True)
                except Exception as e:  # noqa: BLE001 - the copy we have stands
                    log.warning("transit feed %s: its copy ends %s, and downloading it again failed (%s)", feed.id, own[1], e)
                else:
                    log.info("transit feed %s: no service on %s in the cached copy; downloaded it again", feed.id, read_on)
                    path = fresh
                    if feed.same_weekday and (r := _weekday_range(feed, path)):
                        read_on = same_weekday_inside(date, *r)
                    f = read_feed(path, read_on, lo, hi, region_tz=region_tz, feed_tz=feed.timezone)
            credit = _credit(feed, path) if feed.credit else {}
        except Exception as e:  # noqa: BLE001 - one broken feed of a hundred mustn't stop a state
            log.warning("transit feed %s skipped: %s", feed.id, e)
            tt.feeds.append({"id": feed.id, "name": feed.source.attribution, "licence": feed.source.licence,
                             "url": feed.source.url, "connections": 0, "error": str(e)[:300]})
            continue
        if feed.coach:
            f["cat"] = np.where(f["cat"] == BUS, COACH, f["cat"]).astype(np.uint8)
        coords = {sid: (lon, lat) for sid, lon, lat in zip(f["stop_id"], f["stop_lon"], f["stop_lat"], strict=True)}
        ok = np.array([d in coords and a in coords for d, a in zip(f["dep_stop"], f["arr_stop"], strict=True)], dtype=bool)
        # the feed's stops in the region, whatever runs on the day: how big a part of the region's
        # transit it is, so a big feed with no service on the day fails validation (validate.check_transit_feeds)
        if bbox is not None:
            w, s, e, n = bbox
            inside = {sid for sid, (lon, lat) in coords.items() if w <= lon <= e and s <= lat <= n}
            feed_stops = len(inside)
            if ok.any():
                ok &= np.array([d in inside or a in inside for d, a in zip(f["dep_stop"], f["arr_stop"], strict=True)], dtype=bool)
        else:
            feed_stops = len(coords)

        def sidx(sid: str, feed_id: str = feed.id) -> int:
            k = (feed_id, sid)
            i = stop_index.get(k)
            if i is None:
                i = stop_index[k] = len(lons)
                lon, lat = coords[sid]
                lons.append(lon)
                lats.append(lat)
            return i

        def tidx(tid: str, feed_id: str = feed.id) -> int:
            k = (feed_id, tid)
            i = trip_index.get(k)
            if i is None:
                i = trip_index[k] = len(trip_index)
            return i

        cols["dep_stop"].append(np.array([sidx(s) for s in f["dep_stop"][ok]], dtype=np.uint32))
        cols["arr_stop"].append(np.array([sidx(s) for s in f["arr_stop"][ok]], dtype=np.uint32))
        cols["trip"].append(np.array([tidx(t) for t in f["trip"][ok]], dtype=np.uint32))
        for k in ("dep", "arr", "cat", "seq", "flags"):
            cols[k].append(f[k][ok])
        n_conn = int(ok.sum())
        counts = {CATEGORY_NAMES[c]: int((f["cat"][ok] == c).sum()) for c in CATEGORY_NAMES if (f["cat"][ok] == c).any()}
        log.info("transit feed %s: %d connections %s (tz %s, shift %ds)", feed.id, n_conn, counts, f["timezone"], f["shift_s"])
        tt.feeds.append({"id": feed.id, "name": feed.source.attribution, "licence": feed.source.licence, "url": feed.source.url,
                         "connections": n_conn, "stops": feed_stops, "categories": counts,
                         **({"readOn": read_on.isoformat()} if read_on != date else {}),
                         **credit})
    tt.stop_lon = np.array(lons, dtype=np.float64)
    tt.stop_lat = np.array(lats, dtype=np.float64)
    tt.dep_stop = np.concatenate(cols["dep_stop"]) if cols["dep_stop"] else np.zeros(0, np.uint32)
    tt.arr_stop = np.concatenate(cols["arr_stop"]) if cols["arr_stop"] else np.zeros(0, np.uint32)
    tt.trip = np.concatenate(cols["trip"]) if cols["trip"] else np.zeros(0, np.uint32)
    tt.dep = np.concatenate(cols["dep"]).astype(np.int32) if cols["dep"] else np.zeros(0, np.int32)
    tt.arr = np.concatenate(cols["arr"]).astype(np.int32) if cols["arr"] else np.zeros(0, np.int32)
    tt.cat = np.concatenate(cols["cat"]).astype(np.uint8) if cols["cat"] else np.zeros(0, np.uint8)
    tt.seq = np.concatenate(cols["seq"]).astype(np.int64) if cols["seq"] else np.zeros(0, np.int64)
    tt.flags = np.concatenate(cols["flags"]).astype(np.uint8) if cols["flags"] else np.zeros(0, np.uint8)
    tt.n_trips = len(trip_index)
    return tt


def write_transit(tt: Timetable, out_dir: Path) -> dict:
    """Write stops.bin and the layers' tiles under ``out_dir/transit``; returns the step's meta."""
    root = out_dir / "transit"
    if root.exists():
        shutil.rmtree(root)
    root.mkdir(parents=True)
    n = len(tt.stop_lon)
    lon_e6 = np.round(tt.stop_lon * 1e6).astype("<i4")
    lat_e6 = np.round(tt.stop_lat * 1e6).astype("<i4")
    with open(root / "stops.bin", "wb") as f:
        f.write(STOPS_HEADER.pack(b"HAHS", 1, n))
        f.write(lon_e6.tobytes())
        f.write(lat_e6.tobytes())
    w0 = tt.arrive_by_s - WINDOW_S
    dep = (tt.dep - w0).astype(np.int64)
    arr = (tt.arr - w0).astype(np.int64)
    if len(dep) and (dep.min() < 0 or arr.max() > 65535):
        raise RuntimeError("connection times outside the window")
    flags = tt.flags if tt.flags is not None and len(tt.flags) == len(tt.cat) else np.zeros(len(tt.cat), np.uint8)
    layers_meta = []
    max_tile = 0
    for layer in LAYERS:
        sel = np.isin(tt.cat, layer["cats"])
        idx = np.nonzero(sel)[0]
        z = layer["z"]
        tx, ty = lonlat_to_tile(tt.stop_lon[tt.dep_stop[idx]], tt.stop_lat[tt.dep_stop[idx]], z)
        key = (tx.astype(np.int64) << 32) | ty.astype(np.int64)
        # by tile, then arrival and departure descending, then a trip's earlier stop first: the engine
        # scans a tile's ties last to first, so of two simultaneous hops of one trip the later is seen first
        seq = tt.seq[idx] if tt.seq is not None and len(tt.seq) == len(tt.cat) else np.arange(len(idx))
        order = np.lexsort((seq, -dep[idx], -arr[idx], key))
        idx, key = idx[order], key[order]
        bounds = np.flatnonzero(np.diff(key)) + 1
        tiles = 0
        nbytes = 0
        for chunk in np.split(np.arange(len(idx)), bounds) if len(idx) else []:
            ci = idx[chunk]
            x, y = int(key[chunk[0]] >> 32), int(key[chunk[0]] & 0xFFFFFFFF)
            p = root / layer["id"] / str(z) / str(x) / f"{y}.bin"
            p.parent.mkdir(parents=True, exist_ok=True)
            body = b"".join([
                TILE_HEADER.pack(b"HAHT", 1, layer["code"], z, 0, x, y, len(ci)),
                tt.dep_stop[ci].astype("<u4").tobytes(), tt.arr_stop[ci].astype("<u4").tobytes(), tt.trip[ci].astype("<u4").tobytes(),
                dep[ci].astype("<u2").tobytes(), arr[ci].astype("<u2").tobytes(), (tt.cat[ci] | flags[ci]).astype("u1").tobytes(),
            ])
            p.write_bytes(body)
            tiles += 1
            nbytes += len(body)
            max_tile = max(max_tile, len(body))
        layers_meta.append({"id": layer["id"], "z": z, "maxSpeedMs": layer["maxSpeedMs"], "cats": layer["cats"],
                            "tiles": tiles, "connections": int(len(idx)), "bytes": nbytes})
    cat_counts = {CATEGORY_NAMES[c]: int((tt.cat == c).sum()) for c in CATEGORY_NAMES}
    modes = {m: cats for m, cats in MODE_CATEGORIES.items() if int(np.isin(tt.cat, cats).sum()) >= MIN_MODE_CONNECTIONS}
    meta = {
        "date": tt.date.isoformat(),
        "windowStartS": int(w0),
        "windowS": WINDOW_S,
        "stops": n,
        "trips": int(tt.n_trips),
        "connections": int(len(tt.cat)),
        "categories": cat_counts,
        "layers": layers_meta,
        "modes": modes,
        "maxTileBytes": max_tile,
        "feeds": tt.feeds,
        **({"dateCoverage": tt.date_coverage} if tt.date_coverage else {}),
    }
    (out_dir / "transit-meta.json").write_text(json.dumps(meta, indent=1))
    log.info("transit: %d stops, %d trips, %d connections, %s; modes %s", n, tt.n_trips, len(tt.cat), cat_counts, list(modes))
    return meta


#: How far in the past a pinned service day (``HAH_TRANSIT_DATE``, or a region's own pin) may be.
#: A pin outlives the reason for it: a stale cached feed still runs on its old day, so the build
#: would pass every check and publish an old timetable (lead review, 2026-12-13; docs/REFRESH.md).
PIN_MAX_AGE_DAYS = 21


def pin_service_date(day: str, today: dt.date | None = None) -> None:
    """A region's own pin of the service day (a feed with no service on the day the step would
    choose): set ``HAH_TRANSIT_DATE`` to ``day`` unless it is already set, and only until
    ``PIN_MAX_AGE_DAYS`` after it. Past that the step chooses a coming Tuesday itself, so a
    scheduled refresh never needs the pin removed by hand (docs/REFRESH.md)."""
    import os

    today = today or dt.date.today()
    if not os.environ.get("HAH_TRANSIT_DATE") and (today - dt.date.fromisoformat(day)).days <= PIN_MAX_AGE_DAYS:
        os.environ["HAH_TRANSIT_DATE"] = day


def timetable_year(today: dt.date | None = None) -> int:
    """The timetable year a build made today reads: European railways change timetable on the
    second Sunday of December, and the year's file is named for the year it mostly covers (ÖBB's
    ``GTFS_Fahrplan_2027`` from 13 December 2026). The step's day is at least a week ahead."""
    d = (today or dt.date.today()) + dt.timedelta(days=7)
    second_sunday = 8 + (6 - dt.date(d.year, 12, 8).weekday()) % 7
    return d.year + 1 if d.month == 12 and d.day >= second_sunday else d.year


def check_pinned_date(date: dt.date, today: dt.date) -> None:
    """Refuse a pinned service day more than ``PIN_MAX_AGE_DAYS`` before ``today``, unless
    ``HAH_ALLOW_OLD_TRANSIT_DATE=1`` (a deliberate rebuild of an old day)."""
    import os

    if (today - date).days > PIN_MAX_AGE_DAYS and not os.environ.get("HAH_ALLOW_OLD_TRANSIT_DATE"):
        raise SystemExit(f"transit: the service day is pinned to {date}, {(today - date).days} days ago "
                         f"(over {PIN_MAX_AGE_DAYS}). Remove the pin (HAH_TRANSIT_DATE, or the region's TRANSIT_DATE) "
                         "so the build picks a coming Tuesday, or set HAH_ALLOW_OLD_TRANSIT_DATE=1 to rebuild that day.")


def build_transit(out_dir: Path, feeds: list[Feed], *, country: str, subdiv: str | None = None, region_tz: str | None,
                  bbox: tuple[float, float, float, float] | None = None, date: dt.date | None = None) -> dict:
    """The region's ``build_transit`` step. ``HAH_TRANSIT_DATE`` (YYYY-MM-DD) fixes the day."""
    import os

    if date is None and os.environ.get("HAH_TRANSIT_DATE"):
        date = dt.date.fromisoformat(os.environ["HAH_TRANSIT_DATE"])
        check_pinned_date(date, dt.date.today())
    coverage = None
    if date is None:
        ranges = []
        for f in feeds:
            if f.same_weekday:  # read on a day inside its own dates, whatever the date
                continue
            try:
                r = feed_dates(_path(f))
            except Exception as e:  # noqa: BLE001 - reported again, and skipped, when the feed is read
                log.warning("transit feed %s: no dates (%s)", f.id, e)
                continue
            if r:
                ranges.append(r)
        date = service_date(dt.date.today(), country, subdiv, ranges=ranges)
        coverage = {"suits": sum(a <= date <= b for a, b in ranges), "of": len(ranges)}
    log.info("transit: service date %s", date)
    tt = build_timetable(feeds, date, region_tz=region_tz, bbox=bbox)
    tt.date_coverage = coverage
    return write_transit(tt, out_dir)


def read_transit(out_dir: Path) -> Timetable:
    """A written region's timetable back as a ``Timetable`` (for clipping test regions)."""
    meta = json.loads((out_dir / "transit-meta.json").read_text())
    root = out_dir / "transit"
    raw = (root / "stops.bin").read_bytes()
    _, _, n = STOPS_HEADER.unpack_from(raw)
    lon = np.frombuffer(raw, "<i4", n, STOPS_HEADER.size) / 1e6
    lat = np.frombuffer(raw, "<i4", n, STOPS_HEADER.size + 4 * n) / 1e6
    cols: dict[str, list[np.ndarray]] = {k: [] for k in ("dep_stop", "arr_stop", "trip", "dep", "arr", "cat")}
    for p in sorted(root.rglob("*.bin")):
        if p.name == "stops.bin":
            continue
        b = p.read_bytes()
        *_, m = TILE_HEADER.unpack_from(b)
        o = TILE_HEADER.size
        for k, dt_, size in (("dep_stop", "<u4", 4), ("arr_stop", "<u4", 4), ("trip", "<u4", 4), ("dep", "<u2", 2), ("arr", "<u2", 2), ("cat", "u1", 1)):
            cols[k].append(np.frombuffer(b, dt_, m, o).copy())
            o += m * size
    w0 = meta["windowStartS"]
    d = dt.date.fromisoformat(meta["date"])
    empty = {"dep_stop": np.uint32, "arr_stop": np.uint32, "trip": np.uint32, "dep": np.uint16, "arr": np.uint16, "cat": np.uint8}
    c = {k: np.concatenate(v) if v else np.zeros(0, empty[k]) for k, v in cols.items()}  # a timetable may have no tiles
    return Timetable(date=d, arrive_by_s=w0 + meta["windowS"], stop_lon=lon, stop_lat=lat,
                     dep_stop=c["dep_stop"], arr_stop=c["arr_stop"], trip=c["trip"],
                     dep=c["dep"].astype(np.int32) + w0, arr=c["arr"].astype(np.int32) + w0,
                     cat=(c["cat"] & 0x3F).astype(np.uint8), flags=(c["cat"] & (NO_BOARD | NO_ALIGHT)).astype(np.uint8),
                     n_trips=meta["trips"], feeds=meta["feeds"])


def clip_timetable(tt: Timetable, bbox: tuple[float, float, float, float]) -> Timetable:
    """Only the connections between two stops inside ``bbox``, stops and trips renumbered."""
    w, s, e, n = bbox
    inside = (tt.stop_lon >= w) & (tt.stop_lon <= e) & (tt.stop_lat >= s) & (tt.stop_lat <= n)
    keep = inside[tt.dep_stop] & inside[tt.arr_stop]
    stops = np.flatnonzero(inside)
    new = np.full(len(tt.stop_lon), -1, np.int64)
    new[stops] = np.arange(len(stops))
    trips, trip = np.unique(tt.trip[keep], return_inverse=True)
    return Timetable(date=tt.date, arrive_by_s=tt.arrive_by_s, stop_lon=tt.stop_lon[stops], stop_lat=tt.stop_lat[stops],
                     dep_stop=new[tt.dep_stop[keep]].astype(np.uint32), arr_stop=new[tt.arr_stop[keep]].astype(np.uint32),
                     trip=trip.astype(np.uint32), dep=tt.dep[keep], arr=tt.arr[keep], cat=tt.cat[keep], n_trips=len(trips),
                     seq=tt.seq[keep] if tt.seq is not None and len(tt.seq) == len(tt.cat) else None,
                     flags=tt.flags[keep] if tt.flags is not None and len(tt.flags) == len(tt.cat) else None,
                     feeds=tt.feeds)
