"""Singapore's timetable, made by homearea.info (2026-12-10): there is no official GTFS.

LTA's DataMall (bus routes, first and last buses, headways) needs an AccountKey, and its sign-up
form has a picture captcha; OneMap's has a reCAPTCHA. Neither could be done by a script, so the
timetable is put together from open parts, as a frequency-based GTFS feed (one weekday):

- **Buses: busrouter.sg's data** (``github.com/cheeaun/sgbusdata``, MIT; rebuilt from LTA's data
  by a scheduled job): every stop, every service's stops in order for each direction, and the first
  and last bus of each service at each stop on weekdays. **Headways** come from the 2021 community
  feed (RushOwl, from LTA's DataMall: peak and off-peak bands per service and direction), as the
  pattern of a service changes little; a service that is not in it (new since 2021) runs every
  ``DEFAULT_BUS_HEADWAY`` seconds. **Times between stops are estimated**: the straight line between
  them at ``BUS_S_PER_M`` seconds a metre (about 12 km/h as the crow flies, the rate the 2021 feed
  uses), at least ``MIN_HOP_S``.
- **MRT and LRT: OpenStreetMap's route relations** (stations in order for each line and
  direction), so lines and stations opened since 2021 are in (Thomson-East Coast stages 2 to 4,
  Punggol Coast, Circle Line stage 6 where OSM has it as open); a relation or stop that OSM marks
  as under construction (the Jurong Region Line) is left out. **Run times are estimated** from the
  straight line between stations: ``RAIL_S`` for stopping plus ``RAIL_S_PER_M`` a metre (about 70
  km/h), which gives the published end-to-end times of the long lines (East-West about 70 minutes,
  North East 31, Thomson-East Coast 59). The 2021 feed's own run times (whole minutes, East-West
  101 minutes end to end) are not used. Headways per line come from the 2021 feed; lines it lacks
  run every ``DEFAULT_RAIL_HEADWAY`` seconds.

What is estimated is said in ``docs/DATA-SOURCES.md`` ("Singapore") and the region's credits.
The feed is cached under a versioned key (``NETWORK``): bump the version when this file changes,
or the builder's S3 cache serves the old one.
"""

from __future__ import annotations

import csv
import io
import json
import math
import re
import zipfile
from collections import defaultdict
from collections.abc import Iterable
from pathlib import Path

from ..sources import Source, cache_dir, fetch

BUSROUTER_LICENCE = "MIT (github.com/cheeaun/sgbusdata), from LTA DataMall data"
BUSROUTER = "https://data.busrouter.sg/v1/{}.min.json"


def busrouter(name: str) -> Source:
    return Source(key=f"transit/sg/busrouter-{name}.min.json", url=BUSROUTER.format(name), licence=BUSROUTER_LICENCE,
                  attribution="busrouter.sg (Lim Chee Aun), from LTA DataMall")


BUS_STOPS, BUS_SERVICES, BUS_FIRSTLAST = busrouter("stops"), busrouter("services"), busrouter("firstlast")
#: the 2021 community feed: headways per bus service, MRT run times and headways
RUSHOWL = Source(
    key="transit/sg/mdb-1076-rushowl-2021.zip",
    url="https://files.mobilitydatabase.org/mdb-1076/latest.zip",
    licence="not stated (RushOwl, from LTA DataMall data)",
    attribution="RushOwl's GTFS feed of Singapore (2021, Mobility Database mdb-1076)",
)
#: the feed made here (bump the version when this module changes what it writes)
NETWORK = Source(
    key="transit/sg/sg-network-v1.zip",
    url=BUS_SERVICES.url,
    licence="made by homearea.info from busrouter.sg (MIT), OpenStreetMap (ODbL) and RushOwl's 2021 feed",
    attribution="homearea.info's Singapore timetable (estimated; see DATA-SOURCES.md)",
)

BUS_S_PER_M = 0.29
MIN_HOP_S = 30
DEFAULT_BUS_HEADWAY = 720
RAIL_S, RAIL_S_PER_M = 50.0, 0.052
DEFAULT_RAIL_HEADWAY = 300
#: a weekday service from the first to the last day the feed is meant for
SERVICE = ("WD", "20260101", "20271231")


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


# ---- buses ----------------------------------------------------------------------------------------
def first_last(firstlast: dict) -> dict[tuple[str, str], tuple[int, int]]:
    """``{(stop, service): (first, last)}`` on weekdays, in seconds (a last bus after midnight is
    on the next day: past 24:00). '-' (no weekday service) is left out."""
    out = {}
    for stop, entries in firstlast.items():
        for e in entries:
            parts = e.split()
            if len(parts) < 3:
                continue
            first, last = hhmm(parts[1]), hhmm(parts[2])
            if first is None or last is None:
                continue
            if last <= first:
                last += 24 * 3600
            # a stop a service both starts and ends at has two entries: the first is its departures
            out.setdefault((stop, parts[0]), (first, last))
    return out


def clip_bands(bands: Iterable[tuple[int, int, int]], first: int, last: int) -> list[tuple[int, int, int]]:
    out = []
    for s0, s1, h in bands:
        a, b = max(s0, first), min(s1, last + 1)
        if b > a and h > 0:
            out.append((a, b, h))
    return out


def bus_trips(stops: dict, services: dict, fl: dict, old: dict) -> tuple[list, list, list]:
    """(routes, trips with their stop times, frequencies) for every bus service and direction."""
    routes, trips, freqs = [], [], []
    for svc, info in sorted(services.items()):
        directions = [r for r in info.get("routes", []) if len(r) >= 2]
        if not directions:
            continue
        routes.append({"route_id": f"bus-{svc}", "agency_id": "SG", "route_short_name": svc,
                       "route_long_name": info.get("name", ""), "route_type": "3"})
        for d, seq in enumerate(directions):
            seq = [s for s in seq if s in stops]
            if len(seq) < 2:
                continue
            window = fl.get((seq[0], svc))
            if window is None:
                continue  # no weekday service from its first stop
            bands = old["bands"].get(f"{svc}:WD:{d}") or old["bands"].get(f"{svc}:WD:{1 - d}")
            bands = clip_bands(bands or [(window[0], window[1] + 1, DEFAULT_BUS_HEADWAY)], *window)
            if not bands:
                continue
            trip_id = f"bus-{svc}-{d}"
            t, times = 0, []
            for i, s in enumerate(seq):
                if i:
                    a, b = stops[seq[i - 1]], stops[s]
                    t += max(MIN_HOP_S, round(BUS_S_PER_M * metres((a[0], a[1]), (b[0], b[1]))))
                times.append((s, t))
            trips.append(({"route_id": f"bus-{svc}", "service_id": SERVICE[0], "trip_id": trip_id, "direction_id": str(d)}, times))
            freqs += [{"trip_id": trip_id, "start_time": hms(a), "end_time": hms(b), "headway_secs": str(h)} for a, b, h in bands]
    return routes, trips, freqs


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


def build_network(pbf: Path, dest: Path | None = None) -> Path:
    """Make (once) and return the feed: buses from busrouter.sg, MRT and LRT from ``pbf``."""
    dest = dest or cache_dir() / NETWORK.key
    if dest.exists() and dest.stat().st_size > 0:
        return dest
    old = read_2021(fetch(RUSHOWL))
    stops = json.loads(fetch(BUS_STOPS).read_text(encoding="utf-8"))
    services = json.loads(fetch(BUS_SERVICES).read_text(encoding="utf-8"))
    fl = first_last(json.loads(fetch(BUS_FIRSTLAST).read_text(encoding="utf-8")))
    routes, trips, freqs = bus_trips(stops, services, fl, old)
    # count services that got a timetabled trip, not those with a stop list: a changed first/last file
    # would otherwise leave every bus without a trip and still pass
    running = {t["route_id"] for t, _ in trips}
    if len(running) < 400 or not freqs:
        raise RuntimeError(f"only {len(running)} bus services with trips read from busrouter.sg (605 in December 2026)")
    rails = osm_rail(pbf)
    r_routes, r_trips, r_freqs, rail_stops = rail_trips(rails, old)
    if len(r_routes) < 12:
        raise RuntimeError(f"only {len(r_routes)} MRT/LRT routes in OpenStreetMap's relations")
    bus_stops = {code: (v[0], v[1], v[2]) for code, v in stops.items()}
    return write_feed(dest, bus_stops, routes + r_routes, trips + r_trips, freqs + r_freqs, rail_stops)
