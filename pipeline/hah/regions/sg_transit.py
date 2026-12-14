"""Singapore's timetable, made by homearea.info: there is no official GTFS (2026-12-10, buses
from LTA's DataMall rows since 2026-12-11).

A frequency-based GTFS feed (one weekday), put together here:

- **Buses: LTA DataMall's BusRoutes** (every service and direction, its stops in order, the
  distance along the road to each, and the weekday first and last bus). Read from DataMall itself
  with an AccountKey (``SINGAPORE_DATAMALL_ACCOUNT_KEY``), else from busrouter.sg's raw copy of the same
  rows (``github.com/cheeaun/sgbusdata``, MIT, refreshed by a scheduled job). **Times between stops**
  come from the road distance at ``BUS_KMH`` (16 km/h, stops included: LTA's first and last buses
  imply a median of 18 km/h end to end in the empty early morning and late evening, 17.6 for the
  last bus; daytime traffic is slower), at least ``MIN_HOP_S``. The per-stop first-bus times are
  not used as run times: they are whole minutes and go backwards on 40% of the routes.
- **Headways: DataMall's BusServices** (AM peak, AM off-peak, PM peak and PM off-peak frequency per
  service and direction, as a range of minutes: the middle is used), which needs the AccountKey;
  without it, the 2021 community feed's bands (RushOwl, from DataMall), and ``DEFAULT_BUS_HEADWAY``
  for a service that is in neither. Stops' names and places: busrouter.sg.
- **MRT and LRT: LTA DataMall's GTFS Schedule (Train)** (launched August 2026: LTA's own
  stops, trips and stop times) as a feed of its own when the AccountKey works (``train_feed``).
  Without it, **OpenStreetMap's route relations** (stations in order for each line and
  direction), so lines and stations opened since 2021 are in (Thomson-East Coast stages 2 to 4,
  Punggol Coast, Circle Line stage 6 where OSM has it as open); a relation or stop that OSM marks
  as under construction (the Jurong Region Line) is left out, and **run times are estimated** from the
  straight line between stations: ``RAIL_S`` for stopping plus ``RAIL_S_PER_M`` a metre (about 70
  km/h), which gives the published end-to-end times of the long lines (East-West about 70 minutes,
  North East 31, Thomson-East Coast 59). Headways per line come from the 2021 feed; lines it lacks
  run every ``DEFAULT_RAIL_HEADWAY`` seconds.

What is estimated is said in ``docs/DATA-SOURCES.md`` ("Singapore") and the region's credits.
The feed is cached under a versioned key (``NETWORK``): bump the version when this file changes,
or the builder's S3 cache serves the old one.
"""

from __future__ import annotations

import csv
import io
import json
import logging
import math
import os
import re
import time
import zipfile
from collections import defaultdict
from collections.abc import Iterable
from pathlib import Path

import requests

from ..sources import USER_AGENT, Source, cache_dir, fetch

log = logging.getLogger(__name__)

BUSROUTER_LICENCE = "MIT (github.com/cheeaun/sgbusdata), from LTA DataMall data"
BUSROUTER = "https://data.busrouter.sg/v1/{}.min.json"


def busrouter(name: str) -> Source:
    return Source(key=f"transit/sg/busrouter-{name}.min.json", url=BUSROUTER.format(name), licence=BUSROUTER_LICENCE,
                  attribution="busrouter.sg (Lim Chee Aun), from LTA DataMall")


BUS_STOPS, BUS_SERVICES = busrouter("stops"), busrouter("services")

DATAMALL = "https://datamall2.mytransport.sg/ltaodataservice/{}"
DATAMALL_LICENCE = "Singapore Open Data Licence (LTA DataMall's API Terms of Service)"
#: DataMall's BusRoutes as busrouter.sg keeps them (the same rows, refreshed by its scheduled job)
BUS_ROUTES_COPY = Source(
    key="transit/sg/sgbusdata-raw-bus-routes-datamall.json",
    url="https://raw.githubusercontent.com/cheeaun/sgbusdata/main/data/v1/raw/bus-routes.datamall.json",
    licence=f"{DATAMALL_LICENCE}; copy by busrouter.sg (MIT)",
    attribution="LTA DataMall (BusRoutes), via busrouter.sg",
)
#: the bus part of the feed, when the MRT and LRT come from DataMall's own train GTFS
NETWORK_BUSES = Source(
    key="transit/sg/sg-network-buses-v2.zip",
    url=BUS_ROUTES_COPY.url,
    licence="made by homearea.info from LTA DataMall (Singapore Open Data Licence), busrouter.sg (MIT) and RushOwl's 2021 feed",
    attribution="homearea.info's Singapore bus timetable (from LTA DataMall; see DATA-SOURCES.md)",
)
#: fewer stop times than this in DataMall's train GTFS is a broken file
MIN_TRAIN_STOP_TIMES = 1_000

#: the 2021 community feed: headways per bus service, MRT run times and headways
RUSHOWL = Source(
    key="transit/sg/mdb-1076-rushowl-2021.zip",
    url="https://files.mobilitydatabase.org/mdb-1076/latest.zip",
    licence="not stated (RushOwl, from LTA DataMall data)",
    attribution="RushOwl's GTFS feed of Singapore (2021, Mobility Database mdb-1076)",
)
#: the feed made here (bump the version when this module changes what it writes)
NETWORK = Source(
    key="transit/sg/sg-network-v2.zip",
    url=BUS_ROUTES_COPY.url,
    licence="made by homearea.info from LTA DataMall (Singapore Open Data Licence), busrouter.sg (MIT), "
            "OpenStreetMap (ODbL) and RushOwl's 2021 feed",
    attribution="homearea.info's Singapore timetable (buses from LTA DataMall; see DATA-SOURCES.md)",
)

BUS_KMH = 16.0
MIN_HOP_S = 30
DEFAULT_BUS_HEADWAY = 720
RAIL_S, RAIL_S_PER_M = 50.0, 0.052
DEFAULT_RAIL_HEADWAY = 300
#: a weekday service from the first to the last day the feed is meant for
SERVICE = ("WD", "20260101", "20271231")
#: DataMall's frequency bands (its API guide): AM peak 06:30-08:30, AM off-peak 08:31-16:59, PM peak
#: 17:00-19:00, PM off-peak after 19:00. Before 06:30 the AM off-peak frequency is used.
BANDS = (("AM_Offpeak_Freq", 0, 6 * 3600 + 1800), ("AM_Peak_Freq", 6 * 3600 + 1800, 8 * 3600 + 1800),
         ("AM_Offpeak_Freq", 8 * 3600 + 1800, 17 * 3600), ("PM_Peak_Freq", 17 * 3600, 19 * 3600),
         ("PM_Offpeak_Freq", 19 * 3600, 30 * 3600))
#: fewer bus services with trips than this is a broken download (605 in December 2026)
MIN_BUS_SERVICES = 400
#: with DataMall's BusServices read, at least this share of bus trips must take their headways from it
MIN_DATAMALL_HEADWAY_SHARE = 0.9


def metres(a: tuple[float, float], b: tuple[float, float]) -> float:
    return math.hypot((b[0] - a[0]) * 111_320 * math.cos(math.radians((a[1] + b[1]) / 2)), (b[1] - a[1]) * 110_540)


def hms(s: int) -> str:
    return f"{s // 3600:02d}:{s % 3600 // 60:02d}:{s % 60:02d}"


def secs(t: str) -> int:
    h, m, s = (int(x) for x in t.strip().split(":"))
    return h * 3600 + m * 60 + s


def hhmm(t: str) -> int | None:
    """'0545' -> seconds; '0044' after a late evening -> the next day's (handled by the caller)."""
    t = t.strip()
    if not re.fullmatch(r"\d{4}", t):
        return None
    return int(t[:2]) * 3600 + int(t[2:]) * 60


def station_key(name: str) -> str:
    """A station's name as the 2021 feed and OSM can both be matched on: 'Tampines (EW2)' -> 'TAMPINES'."""
    return re.sub(r"\s+", " ", re.sub(r"\(.*?\)|\bstation\b|\bmrt\b|\blrt\b", "", name, flags=re.I)).strip().upper()


# ---- the 2021 feed ------------------------------------------------------------------------------
def read_2021(path: Path) -> dict:
    """Headway bands per trip key (``"10:WD:0"``, ``"EW.0"``)."""

    def rows(z: zipfile.ZipFile, name: str) -> list[dict]:
        return list(csv.DictReader(io.TextIOWrapper(z.open(name), encoding="utf-8-sig", newline="")))

    with zipfile.ZipFile(path) as z:
        bands: dict[str, list[tuple[int, int, int]]] = defaultdict(list)
        for r in rows(z, "frequencies.txt"):
            bands[r["trip_id"].strip()].append((secs(r["start_time"]), secs(r["end_time"]), int(r["headway_secs"])))
    return {"bands": {k: sorted(v) for k, v in bands.items()}}


# ---- LTA DataMall -----------------------------------------------------------------------------------
class DataMallRefused(RuntimeError):
    """DataMall refused the AccountKey (401/403): not a DataMall API key, or not active yet."""


def datamall_key() -> str:
    return os.environ.get("SINGAPORE_DATAMALL_ACCOUNT_KEY", "").strip()


def datamall_rows(dataset: str, key: str, *, session=None, sleep=time.sleep, page: int = 500) -> list[dict]:
    """Every row of a DataMall dataset (``BusServices``, ``BusRoutes``): 500 a call (``$skip``), a
    second apart. Raises :class:`DataMallRefused` when the key is refused."""
    s = session or requests
    rows: list[dict] = []
    while True:
        for attempt in range(5):
            r = s.get(DATAMALL.format(dataset), params={"$skip": len(rows)}, timeout=60,
                      headers={"AccountKey": key, "accept": "application/json", "User-Agent": USER_AGENT})
            if r.status_code in (401, 403):
                raise DataMallRefused(f"DataMall answered {r.status_code} to {dataset}: the AccountKey is not a DataMall API key")
            if r.status_code == 200:
                break
            sleep(5 + 10 * attempt)
        else:
            raise RuntimeError(f"DataMall: no answer for {dataset} at {len(rows)}")
        got = r.json().get("value") or []
        rows += got
        if len(got) < page:
            return rows
        sleep(1)


def datamall_cached(dataset: str, key: str, month: str | None = None) -> Path:
    """DataMall's ``dataset``, read once a month and kept raw in the cache (``transit/sg/datamall-…``)."""
    month = month or time.strftime("%Y%m")
    dest = cache_dir() / f"transit/sg/datamall-{dataset}-{month}.json"
    if dest.exists() and dest.stat().st_size > 2:
        return dest
    rows = datamall_rows(dataset, key)
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_name(dest.name + ".partial")
    tmp.write_text(json.dumps(rows), encoding="utf-8")
    tmp.replace(dest)
    return dest


def datamall_link(dataset: str, key: str, *, session=None) -> str:
    """The signed link (15 minutes) to a DataMall file dataset (``GTFSScheduleTrain``)."""
    s = session or requests
    r = s.get(DATAMALL.format(dataset), params={}, timeout=60,
              headers={"AccountKey": key, "accept": "application/json", "User-Agent": USER_AGENT})
    if r.status_code in (401, 403):
        raise DataMallRefused(f"DataMall answered {r.status_code} to {dataset}: the AccountKey is not a DataMall API key")
    if r.status_code != 200:
        raise RuntimeError(f"DataMall: HTTP {r.status_code} for {dataset}")
    body = r.json()
    value = body.get("value", body)
    if isinstance(value, list):
        value = value[0] if value else {}
    link = (value.get("Link") or value.get("link")) if isinstance(value, dict) else None  # LTA answers "link"
    if not link:
        raise RuntimeError(f"DataMall: no Link in the answer for {dataset}")
    return link


def train_source(month: str | None = None) -> Source:
    month = month or time.strftime("%Y%m")
    return Source(key=f"transit/sg/datamall-GTFSScheduleTrain-{month}.zip", url=DATAMALL.format("GTFSScheduleTrain"),
                  licence=DATAMALL_LICENCE, attribution="LTA DataMall: GTFS Schedule (Train)")


def check_train_gtfs(path: Path) -> None:
    """Refuse a train GTFS that would ship no trains (a page in place of the zip, no stop times)."""
    with zipfile.ZipFile(path) as z:
        names = set(z.namelist())
        if not {"stops.txt", "trips.txt", "stop_times.txt"} <= names:
            raise RuntimeError(f"DataMall's train GTFS lacks files: {sorted(names)}")
        with z.open("stop_times.txt") as f:
            n = sum(1 for _ in f) - 1
    if n < MIN_TRAIN_STOP_TIMES:
        raise RuntimeError(f"DataMall's train GTFS has only {n} stop times")


def train_feed(key: str | None = None) -> Source | None:
    """DataMall's own train GTFS, read once a month into the cache, or None without a working key
    (the MRT and LRT then come from OpenStreetMap, estimated)."""
    key = datamall_key() if key is None else key
    src = train_source()
    dest = cache_dir() / src.key
    if dest.exists() and dest.stat().st_size > 0:
        return src
    if not key:
        return None
    try:
        link = datamall_link("GTFSScheduleTrain", key)
    except DataMallRefused as e:
        log.warning("%s; MRT and LRT from OpenStreetMap, estimated", e)
        return None
    fetch(Source(key=src.key, url=link, licence=src.licence, attribution=src.attribution))
    try:
        check_train_gtfs(dest)
    except Exception:
        dest.rename(dest.with_name(dest.name + ".refused"))  # kept to look at, never read as the feed
        raise
    return src


def bus_sources() -> tuple[list[dict], list[dict] | None, str]:
    """(BusRoutes rows, BusServices rows or None, where they came from). With a working DataMall key
    both come from DataMall; without one (or refused) BusRoutes come from busrouter.sg's copy and
    there are no BusServices (headways then from the 2021 feed)."""
    key = datamall_key()
    if key:
        try:
            routes = json.loads(datamall_cached("BusRoutes", key).read_text(encoding="utf-8"))
            services = json.loads(datamall_cached("BusServices", key).read_text(encoding="utf-8"))
            return routes, services, "LTA DataMall"
        except DataMallRefused as e:
            log.warning("%s; bus routes from busrouter.sg's copy, headways from the 2021 feed", e)
    else:
        log.warning("no SINGAPORE_DATAMALL_ACCOUNT_KEY: bus routes from busrouter.sg's copy, headways from the 2021 feed")
    return json.loads(fetch(BUS_ROUTES_COPY).read_text(encoding="utf-8")), None, "busrouter.sg's copy of DataMall's BusRoutes"


# ---- buses ----------------------------------------------------------------------------------------
def minutes(freq: str) -> float | None:
    """A DataMall frequency in minutes: '08-12' -> 10, '10' -> 10; '-', '' or 0 (no bus in that band) -> None."""
    nums = [int(x) for x in re.findall(r"\d+", str(freq or ""))]
    nums = [n for n in nums if n > 0]
    return sum(nums[:2]) / len(nums[:2]) if nums else None


def datamall_bands(services: list[dict]) -> dict[tuple[str, int], list[tuple[int, int, int]]]:
    """``{(service, direction): [(start, end, headway s)]}`` from DataMall's BusServices."""
    out = {}
    for r in services:
        bands = []
        for field, a, b in BANDS:
            m = minutes(r.get(field, ""))
            if m:
                bands.append((a, b, round(m * 60)))
        if bands:
            out[(str(r.get("ServiceNo", "")).strip(), int(r.get("Direction") or 1))] = bands
    return out


def by_direction(rows: list[dict]) -> dict[tuple[str, int], list[dict]]:
    """DataMall's BusRoutes rows grouped by (service, direction), in stop order."""
    out: dict[tuple[str, int], list[dict]] = defaultdict(list)
    for r in rows:
        out[(str(r["ServiceNo"]).strip(), int(r["Direction"]))].append(r)
    for v in out.values():
        v.sort(key=lambda r: int(r["StopSequence"]))
    return dict(out)


def clip_bands(bands: Iterable[tuple[int, int, int]], first: int, last: int) -> list[tuple[int, int, int]]:
    out = []
    for s0, s1, h in bands:
        a, b = max(s0, first), min(s1, last + 1)
        if b > a and h > 0:
            out.append((a, b, h))
    return out


def window(row: dict) -> tuple[int, int] | None:
    """The weekday first and last bus at a stop, in seconds (a last bus after midnight is past 24:00);
    None where there is no weekday service ('-')."""
    first, last = hhmm(str(row.get("WD_FirstBus") or "")), hhmm(str(row.get("WD_LastBus") or ""))
    if first is None or last is None:
        return None
    return first, last + 24 * 3600 if last <= first else last


def hop_seconds(km: float) -> int:
    return max(MIN_HOP_S, round(km * 3600 / BUS_KMH))


def bus_trips(stops: dict, names: dict, routes_rows: list[dict], services: list[dict] | None, old: dict) -> tuple[list, list, list, dict]:
    """(routes, trips with their stop times, frequencies, counts) for every bus service and direction:
    stops and road distances from DataMall's BusRoutes, headways from its BusServices, else the
    2021 feed, else ``DEFAULT_BUS_HEADWAY``. ``counts`` says how many trips took each headway source."""
    dm = datamall_bands(services or [])
    routes, trips, freqs = {}, [], []
    counts = {"datamall": 0, "2021": 0, "default": 0, "no weekday service": 0}
    for (svc, direction), rows in sorted(by_direction(routes_rows).items()):
        rows = [r for r in rows if str(r["BusStopCode"]) in stops]
        if len(rows) < 2:
            continue
        w = window(rows[0])
        if w is None:
            counts["no weekday service"] += 1
            continue
        d = direction - 1
        if (svc, direction) in dm:
            bands, src = dm[(svc, direction)], "datamall"
        elif old.get("bands", {}).get(f"{svc}:WD:{d}") or old.get("bands", {}).get(f"{svc}:WD:{1 - d}"):
            bands, src = old["bands"].get(f"{svc}:WD:{d}") or old["bands"][f"{svc}:WD:{1 - d}"], "2021"
        else:
            bands, src = [(w[0], w[1] + 1, DEFAULT_BUS_HEADWAY)], "default"
        bands = clip_bands(bands, *w)
        if not bands:
            continue
        counts[src] += 1
        routes.setdefault(svc, {"route_id": f"bus-{svc}", "agency_id": "SG", "route_short_name": svc,
                                "route_long_name": names.get(svc, ""), "route_type": "3"})
        trip_id = f"bus-{svc}-{d}"
        t, times = 0, []
        for i, r in enumerate(rows):
            if i:
                km = float(r.get("Distance") or 0) - float(rows[i - 1].get("Distance") or 0)
                t += hop_seconds(max(km, 0.0))
            times.append((str(r["BusStopCode"]), t))
        trips.append(({"route_id": f"bus-{svc}", "service_id": SERVICE[0], "trip_id": trip_id, "direction_id": str(d)}, times))
        freqs += [{"trip_id": trip_id, "start_time": hms(a), "end_time": hms(b), "headway_secs": str(h)} for a, b, h in bands]
    return list(routes.values()), trips, freqs, counts


# ---- MRT and LRT from OpenStreetMap ----------------------------------------------------------------
RAIL_ROUTES = ("subway", "light_rail", "monorail", "train")


def osm_rail(pbf: Path) -> list[dict]:
    """Every open rail route relation: ``{id, ref, name, route, stops: [(node id, name, lon, lat)]}``.
    Skipped: relations under construction or proposed, the airport's Skytrain, and stops OSM marks
    as under construction."""
    import osmium

    rels = []
    for r in osmium.FileProcessor(str(pbf), osmium.osm.RELATION):
        t = r.tags
        if t.get("type") != "route" or t.get("route") not in RAIL_ROUTES:
            continue
        if "construction" in t or "proposed" in t or t.get("state") in ("construction", "proposed") or t.get("ref") == "Skytrain":
            continue
        stops = [m.ref for m in r.members if m.type == "n" and m.role.startswith("stop")]
        if len(stops) >= 2:
            rels.append({"id": r.id, "ref": t.get("ref", ""), "name": t.get("name", ""), "route": t.get("route"), "stops": stops})
    want = {n for r in rels for n in r["stops"]}
    nodes = {}
    for n in osmium.FileProcessor(str(pbf), osmium.osm.NODE):
        if n.id in want and n.location.valid():
            tg = n.tags
            if tg.get("railway") == "construction" or "construction" in tg or tg.get("disused") == "yes":
                continue
            nodes[n.id] = (tg.get("name:en") or tg.get("name") or "", n.location.lon, n.location.lat)
    for r in rels:
        r["stops"] = [(n, *nodes[n]) for n in r["stops"] if n in nodes]
    return [r for r in rels if len(r["stops"]) >= 2]


def line_key(rel: dict) -> str | None:
    """The 2021 feed's trip for a relation's line ('EW.0'), or None where it has none."""
    ref, name = rel["ref"].upper(), rel["name"]
    if ref == "EWL":
        return "CG.0" if any(station_key(s[1]) == "CHANGI AIRPORT" for s in rel["stops"]) and len(rel["stops"]) <= 4 else "EW.0"
    if ref in ("SKLRT", "PGLRT"):
        side = "E" if "East" in name else "W" if "West" in name else None
        return f"{ref[0]}{side}.0" if side else None
    return {"NSL": "NS.0", "NEL": "NE.0", "DTL": "DT.0", "TEL": "TE.0", "CCL": "CC.0", "BPLRT": "BP.0"}.get(ref)


def rail_trips(rels: list[dict], old: dict) -> tuple[list, list, list, dict]:
    """(routes, trips with stop times, frequencies, stops) for the MRT and LRT. The Circle Line's
    loop relations are left out where a through one (Prince Edward Road to Dhoby Ghaut) exists."""
    through_ccl = any(r["ref"].upper() == "CCL" and "Loop" not in r["name"] for r in rels)
    routes, trips, freqs, stops = [], [], [], {}
    for rel in rels:
        if rel["ref"].upper() == "CCL" and through_ccl and "Loop" in rel["name"]:
            continue
        key = line_key(rel)
        bands = old["bands"].get(key or "") or [(5 * 3600 + 30 * 60, 23 * 3600 + 30 * 60, DEFAULT_RAIL_HEADWAY)]
        route_id = f"rail-{rel['id']}"
        routes.append({"route_id": route_id, "agency_id": "SG", "route_short_name": rel["ref"], "route_long_name": rel["name"],
                       "route_type": "12" if rel["route"] == "monorail" and rel["ref"] not in ("BPLRT", "PGLRT") else "1"})
        t, times = 0, []
        for i, (node, name, lon, lat) in enumerate(rel["stops"]):
            sid = f"osm{node}"
            stops[sid] = (lon, lat, name)
            if i:
                prev = rel["stops"][i - 1]
                t += round(RAIL_S + RAIL_S_PER_M * metres((prev[2], prev[3]), (lon, lat)))
            if times and times[-1][0] == sid:
                continue
            times.append((sid, t))
        trip_id = route_id
        trips.append(({"route_id": route_id, "service_id": SERVICE[0], "trip_id": trip_id, "direction_id": "0"}, times))
        freqs += [{"trip_id": trip_id, "start_time": hms(a), "end_time": hms(b), "headway_secs": str(h)} for a, b, h in bands]
    return routes, trips, freqs, stops


# ---- the feed ---------------------------------------------------------------------------------------
def write_feed(dest: Path, bus_stops: dict, routes: list, trips: list, freqs: list, rail_stops: dict) -> Path:
    files: dict[str, list[dict]] = {
        "agency.txt": [{"agency_id": "SG", "agency_name": "Singapore buses, MRT and LRT (timetable estimated by homearea.info)",
                        "agency_url": "https://homearea.info", "agency_timezone": "Asia/Singapore"}],
        "calendar.txt": [{"service_id": SERVICE[0], "monday": "1", "tuesday": "1", "wednesday": "1", "thursday": "1", "friday": "1",
                          "saturday": "0", "sunday": "0", "start_date": SERVICE[1], "end_date": SERVICE[2]}],
        "routes.txt": routes,
        "trips.txt": [t for t, _ in trips],
        "frequencies.txt": freqs,
    }
    used = {s for _, times in trips for s, _ in times}
    files["stops.txt"] = [{"stop_id": code, "stop_name": v[2], "stop_lat": f"{v[1]:.6f}", "stop_lon": f"{v[0]:.6f}"}
                          for code, v in sorted({**bus_stops, **rail_stops}.items()) if code in used]
    files["stop_times.txt"] = [{"trip_id": t["trip_id"], "arrival_time": hms(s), "departure_time": hms(s), "stop_id": sid,
                                "stop_sequence": str(i + 1)} for t, times in trips for i, (sid, s) in enumerate(times)]
    tmp = dest.with_name(dest.name + ".partial")
    dest.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as out:
        for name, rows in files.items():
            buf = io.StringIO()
            w = csv.DictWriter(buf, fieldnames=list(dict.fromkeys(k for r in rows for k in r)), lineterminator="\n")
            w.writeheader()
            w.writerows(rows)
            out.writestr(name, buf.getvalue())
    tmp.replace(dest)
    return dest


def check_buses(trips: list, freqs: list, counts: dict, services_read: bool, source: str) -> None:
    """Refuse a bus network that would ship broken: too few services with a timetabled trip (count
    those, not those with a stop list: a changed file once left every bus without a trip and still
    passed), or, with DataMall's BusServices read, too few trips timed by them (a renamed field)."""
    running = {t["route_id"] for t, _ in trips}
    if len(running) < MIN_BUS_SERVICES or not freqs:
        raise RuntimeError(f"only {len(running)} bus services with trips read from {source} (605 in December 2026)")
    if services_read:
        share = counts["datamall"] / max(1, len(trips))
        if share < MIN_DATAMALL_HEADWAY_SHARE:
            raise RuntimeError(f"only {share:.0%} of bus trips have DataMall's headways ({counts})")


def build_network(pbf: Path, dest: Path | None = None, *, rail: bool = True) -> Path:
    """Make (once) and return the feed: buses from DataMall's rows, MRT and LRT from ``pbf``
    (``rail=False``: buses only, when the trains come from DataMall's own GTFS)."""
    dest = dest or cache_dir() / (NETWORK if rail else NETWORK_BUSES).key
    if dest.exists() and dest.stat().st_size > 0:
        return dest
    old = read_2021(fetch(RUSHOWL))
    stops = json.loads(fetch(BUS_STOPS).read_text(encoding="utf-8"))
    names = {k: v.get("name", "") for k, v in json.loads(fetch(BUS_SERVICES).read_text(encoding="utf-8")).items()}
    routes_rows, services, source = bus_sources()
    routes, trips, freqs, counts = bus_trips(stops, names, routes_rows, services, old)
    log.info("buses from %s: %d services, %d trips; headways: %s", source, len(routes), len(trips), counts)
    check_buses(trips, freqs, counts, services is not None, source)
    bus_stops = {code: (v[0], v[1], v[2]) for code, v in stops.items()}
    if not rail:
        return write_feed(dest, bus_stops, routes, trips, freqs, {})
    rails = osm_rail(pbf)
    r_routes, r_trips, r_freqs, rail_stops = rail_trips(rails, old)
    if len(r_routes) < 12:
        raise RuntimeError(f"only {len(r_routes)} MRT/LRT routes in OpenStreetMap's relations")
    if not r_freqs or any(not times for _t, times in r_trips):
        raise RuntimeError("MRT/LRT routes with no timetabled trip")
    return write_feed(dest, bus_stops, routes + r_routes, trips + r_trips, freqs + r_freqs, rail_stops)
