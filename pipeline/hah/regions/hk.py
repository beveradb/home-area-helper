"""Hong Kong: the whole territory as one region (2026-12-09), built in the cloud (``hah cloud``).

Sources and why: ``docs/DATA-SOURCES.md`` ("Hong Kong") and the research,
``docs/research/2026-12-08-countries/hk.md``; the build: ``hk-impl.md`` beside it.

- Neighbourhoods (Andrew, 2026-12-08: use the published index): the Health Bureau's General
  Household Economic Status Index (GHESI) 2021 per Small Subunit Group, ranked into tenths
  (``zones/hk.py``), on C&SD's census boundaries; the 72 merged areas dissolved from their parts.
- Area: Hong Kong plus about 3 km (``scripts/make_country_area.py HKG --home 113.8,22.1,114.55,22.6
  --km 3``, widened by hand in the east for Tung Ping Chau and the south-east for Waglan): a strip
  of Shenzhen is inside it, as far as Geofabrik's extract reaches.
- Roads, places, walkability: Geofabrik's Hong Kong extract. OSM writes names in Chinese and
  English in one tag ("黃竹坑道 Wong Chuk Hang Road"): the extract is read with English names
  (``english_names``, ``hah/osm_names.py``). Drive profile ``hk``: 50 wherever unsigned,
  expressways 80 unless signed.
- Places are written with their district (OSM level 6: "Tai Wai, Sha Tin District"); the territory
  is level 3 ("Hong Kong", the home area), Hong Kong Island, Kowloon and the New Territories level 5.
- Addresses: the Address Lookup Service's bulk file (Digital Policy Office; 182,274 buildings,
  monthly): number and street, or number and village (more than half of all records are village
  houses). Its housing estates, named buildings and villages are named things in search too
  (``named``): people give an estate's name where others give a postcode. Two areas are held out
  for the search corpus: Tseung Kwan O and Tsing Yi (OpenStreetMap has 76% and 71% of their
  numbers, so the corpus measures search, not OSM).
- No postcodes: Hong Kong has none (Hongkong Post).
- Timetables: the Hong Kong Community GTFS ("Just Use Wheels", ODbL, rebuilt daily from
  data.gov.hk and OSM): MTR (ten lines), Light Rail, KMB, Citybus, green minibuses (about half the
  routes), New Lantao Bus, MTR Bus and ferries, every stop timed. The Transport Department's own
  feed has no MTR and times only each trip's first and last stop: its trams and the Peak Tram are
  read from it, with the stops between given times by distance (``td_trams``). Red minibuses
  (no timetable anywhere) and the other half of the green minibuses are missing.
- Homes: Centaline (hk.centanet.com), on the map through the listings service (its map search
  takes a box; the drawn area is clipped there) and a link to its own map list of the same box.
"""

from __future__ import annotations

import functools
import json
import zipfile
from collections import defaultdict
from collections.abc import Iterator
from pathlib import Path

from ..address_points import AddressPoints, title
from ..sources import Source, cache_dir, fetch
from ..transit import Feed
from ..zones import hk as zones_hk
from .country import OSM_ATTRIBUTION, PROTOMAPS_ATTRIBUTION, WALKABILITY_ATTRIBUTION, Country, geofabrik

# Hong Kong plus about 3 km (see above); its bounds are the region's box.
AREA = [
    [113.78, 22.21], [113.8, 22.28], [113.87, 22.34], [113.85, 22.45], [113.96, 22.54], [114.15, 22.61],
    [114.25, 22.61], [114.36, 22.58], [114.47, 22.57], [114.45, 22.46], [114.44, 22.34], [114.33, 22.15],
    [114.09, 22.12], [114.05, 22.19], [113.99, 22.15], [113.83, 22.14],
]
BBOX = [113.78, 22.12, 114.47, 22.61]

OSM_HK = geofabrik("asia/china/hong-kong")

ALS = Source(
    key="hk/ALS-GeoJSON.zip",
    url="https://www.als.gov.hk/data/ALS-GeoJSON.zip",
    licence="data.gov.hk Terms of Use (free, commercial use allowed, attribution)",
    attribution="Address Lookup Service, Digital Policy Office, HKSAR Government",
)
#: held out of the index for the search corpus, by the register's location name
HOLD_OUT = {"LOCATION": frozenset({"TSEUNG KWAN O", "TSING YI"})}


def _location(part: dict) -> str:
    return (part.get("LocationName") or "").strip().upper()


def als_record(feature: dict) -> dict | None:
    """One ALS building as a flat row: ``NUMBER``, ``STREET`` (a street, else the village, also in ``VILLAGE``),
    ``CITY`` (the place before the district in its location: "SHAP PAT HEUNG, YUEN LONG" is Shap Pat
    Heung), ``LOCATION`` (in full), ``DISTRICT``, ``ESTATE``, ``BUILDING``, ``LON``, ``LAT``."""
    coords = (feature.get("geometry") or {}).get("coordinates")
    if not coords:
        return None
    addr = ((feature.get("properties") or {}).get("Address") or {}).get("PremisesAddress") or {}
    e = addr.get("EngPremisesAddress") or {}
    street, village = e.get("EngStreet") or {}, e.get("EngVillage") or {}
    part = street if street.get("StreetName") else village
    name = part.get("StreetName") or part.get("VillageName") or ""
    location = _location(street) or _location(village)
    return {
        "NUMBER": (part.get("BuildingNoFrom") or "").strip(),
        "STREET": name.strip(),
        "CITY": title(location.split(",")[0].strip()) if location else "",
        "LOCATION": location,
        "DISTRICT": (e.get("EngDistrict") or "").strip(),
        "ESTATE": ((e.get("EngEstate") or {}).get("EstateName") or "").strip(),
        "BUILDING": (e.get("BuildingName") or "").strip(),
        "VILLAGE": name.strip() if part is village else "",
        "LON": str(coords[0]),  # text, as a register's file gives it (parse_csv_rows)
        "LAT": str(coords[1]),
    }


@functools.lru_cache(maxsize=1)
def als_rows() -> tuple[dict, ...]:
    """Every building in the 18 district files (not the public rental flats' 3D file)."""
    out = []
    with zipfile.ZipFile(fetch(ALS)) as z:
        for name in sorted(z.namelist()):
            if not name.endswith(".geojson") or "_3d_" in name:
                continue
            with z.open(name) as f:
                for feat in json.load(f).get("features", []):
                    r = als_record(feat)
                    if r is not None:
                        out.append(r)
    if len(out) < 150_000:
        raise RuntimeError(f"{ALS.key}: only {len(out)} addresses read (182,274 in November 2026)")
    return tuple(out)


ADDRESS_POINTS = AddressPoints(
    source=ALS, schema="rows", rows=als_rows, hold_out=HOLD_OUT, title_case=True,
    columns={"street": "STREET", "number": "NUMBER", "city": "CITY", "lon": "LON", "lat": "LAT"})

#: what an ALS name is, as shown beside it in search, and how it ranks
ESTATE_RANK, BUILDING_RANK, VILLAGE_RANK = 2_000, 300, 300


def _held(r: dict) -> bool:
    return r["LOCATION"] in HOLD_OUT["LOCATION"]


def named_rows(rows: tuple[dict, ...] | None = None) -> Iterator[list]:
    """Housing estates and villages (each at the middle of its buildings) and named buildings (with
    their number and street), as find rows. The held-out areas are left out: a building's street
    would give their addresses away."""
    rows = als_rows() if rows is None else rows
    groups: dict[tuple[str, str, str], list[tuple[float, float]]] = defaultdict(list)
    for r in rows:
        if _held(r):
            continue
        if r["ESTATE"]:
            groups[("Estate", r["ESTATE"], r["DISTRICT"])].append((float(r["LON"]), float(r["LAT"])))
        if r["VILLAGE"]:
            groups[("Village", r["VILLAGE"], r["LOCATION"] or r["DISTRICT"])].append((float(r["LON"]), float(r["LAT"])))
        if r["BUILDING"]:
            context = f"{r['NUMBER']} {title(r['STREET'])}".strip() if r["STREET"] and not r["VILLAGE"] else ""
            yield [title(r["BUILDING"]), "Building", round(float(r["LON"]), 5), round(float(r["LAT"]), 5), BUILDING_RANK, context, ""]
    for (kind, name, _), pts in groups.items():
        lon, lat = sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)
        yield [title(name), kind, round(lon, 5), round(lat, 5), ESTATE_RANK if kind == "Estate" else VILLAGE_RANK, "", ""]


GTFS_HK = Source(
    key="transit/hk/hk-community-gtfs.zip",
    url="https://files.mobilitydatabase.org/mdb-2933/latest.zip",
    licence="ODbL 1.0 (data); built from data.gov.hk and OpenStreetMap",
    attribution="Hong Kong Community GTFS (Just Use Wheels)",
)


#: the Transport Department's feed: read only for what the community feed lacks (the trams)
GTFS_TD = Source(
    key="transit/hk/td-pt-headway-en.zip",
    url="https://static.data.gov.hk/td/pt-headway-en/gtfs.zip",
    licence="data.gov.hk Terms of Use (free, commercial use allowed, attribution)",
    attribution="Transport Department, Headway information of public transport services (DATA.GOV.HK)",
)
#: made from GTFS_TD by td_trams(): Hong Kong Tramways and the Peak Tram, every stop timed
TD_TRAMS = Source(
    key="transit/hk/td-trams.zip",
    url=GTFS_TD.url,
    licence=GTFS_TD.licence,
    attribution="Transport Department: Hong Kong Tramways and the Peak Tram (DATA.GOV.HK)",
)
TRAM_AGENCIES = ("TRAM", "PTRAM")


def _secs(t: str) -> int | None:
    try:
        h, m, s = (int(x) for x in t.strip().split(":"))
    except ValueError:
        return None
    return h * 3600 + m * 60 + s


def _hms(v: float) -> str:
    v = int(round(v))
    return f"{v // 3600:02d}:{v % 3600 // 60:02d}:{v % 60:02d}"


def interpolate(rows: list[dict], at: dict[str, tuple[float, float]]) -> list[dict]:
    """One trip's stop times with the untimed stops given times between the timed ones before and
    after them, in proportion to the distance along the stops (the Transport Department times only
    a trip's first and last stop)."""
    import math

    rows = sorted(rows, key=lambda r: int(r["stop_sequence"]))
    dist = [0.0]
    for a, b in zip(rows, rows[1:]):
        (x1, y1), (x2, y2) = at.get(a["stop_id"], (0.0, 0.0)), at.get(b["stop_id"], (0.0, 0.0))
        dist.append(dist[-1] + math.hypot((x2 - x1) * math.cos(math.radians(y1)), y2 - y1))
    timed = [i for i, r in enumerate(rows) if _secs(r["arrival_time"] or "") is not None]
    if len(timed) < 2:
        return []
    out = []
    for i, r in enumerate(rows):
        if i < timed[0] or i > timed[-1]:
            continue
        t = _secs(r["arrival_time"] or "")
        if t is None:
            lo = max(j for j in timed if j < i)
            hi = min(j for j in timed if j > i)
            t0, t1 = _secs(rows[lo]["departure_time"] or rows[lo]["arrival_time"]), _secs(rows[hi]["arrival_time"])
            span = dist[hi] - dist[lo]
            share = (dist[i] - dist[lo]) / span if span > 0 else (i - lo) / (hi - lo)
            t = t0 + (t1 - t0) * share
            r = {**r, "arrival_time": _hms(t), "departure_time": _hms(t), **({"timepoint": "0"} if "timepoint" in r else {})}
        out.append(r)
    return out


def td_trams(src: Path, dest: Path, agencies: tuple[str, ...] = TRAM_AGENCIES) -> Path:
    """A feed of the Transport Department's ``agencies`` alone, every stop timed (``interpolate``)."""
    import csv
    import io

    def read(z: zipfile.ZipFile, name: str) -> list[dict]:
        if name not in z.namelist():
            return []
        return list(csv.DictReader(io.TextIOWrapper(z.open(name), encoding="utf-8-sig", newline="")))

    with zipfile.ZipFile(src) as z:
        agency = [r for r in read(z, "agency.txt") if r["agency_id"] in agencies]
        routes = [r for r in read(z, "routes.txt") if r["agency_id"] in agencies]
        route_ids = {r["route_id"] for r in routes}
        trips = [r for r in read(z, "trips.txt") if r["route_id"] in route_ids]
        trip_ids = {r["trip_id"] for r in trips}
        services = {r["service_id"] for r in trips}
        by_trip: dict[str, list[dict]] = defaultdict(list)
        with z.open("stop_times.txt") as f:
            for r in csv.DictReader(io.TextIOWrapper(f, encoding="utf-8-sig", newline="")):
                if r["trip_id"] in trip_ids:
                    by_trip[r["trip_id"]].append(r)
        stop_ids = {r["stop_id"] for rows in by_trip.values() for r in rows}
        stops = [r for r in read(z, "stops.txt") if r["stop_id"] in stop_ids]
        at = {r["stop_id"]: (float(r["stop_lon"]), float(r["stop_lat"])) for r in stops}
        files = {
            "agency.txt": agency, "routes.txt": routes, "trips.txt": trips, "stops.txt": stops,
            "calendar.txt": [r for r in read(z, "calendar.txt") if r["service_id"] in services],
            "calendar_dates.txt": [r for r in read(z, "calendar_dates.txt") if r["service_id"] in services],
            "frequencies.txt": [r for r in read(z, "frequencies.txt") if r["trip_id"] in trip_ids],
            "stop_times.txt": [r for rows in by_trip.values() for r in interpolate(rows, at)],
        }
    if not routes or not files["stop_times.txt"]:
        raise RuntimeError(f"{src}: no {', '.join(agencies)} services")
    tmp = dest.with_name(dest.name + ".partial")
    dest.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as out:
        for name, rows in files.items():
            if not rows:
                continue
            buf = io.StringIO()
            w = csv.DictWriter(buf, fieldnames=list(dict.fromkeys(k for r in rows for k in r)), lineterminator="\n")
            w.writeheader()
            w.writerows(rows)
            out.writestr(name, buf.getvalue())
    tmp.replace(dest)
    return dest


def feeds() -> list[Feed]:
    """The community feed (MTR, Light Rail, buses, green minibuses, ferries) and the Transport
    Department's trams, which it lacks."""
    trams = cache_dir() / TD_TRAMS.key
    if not (trams.exists() and trams.stat().st_size > 0):
        td_trams(fetch(GTFS_TD), trams)
    return [Feed("hk-community", GTFS_HK), Feed("td-trams", TD_TRAMS)]


# Homes (docs/DATA-SOURCES.md, "Hong Kong"): Centaline's map search takes a box; the listings
# service sends the drawn area's box and keeps what is inside the area (rent and buy).
PORTALS: list[str] = []
LISTINGS = {"url": "https://listings.homearea.info", "channels": ["rent", "buy"], "source": "centaline"}

ATTRIBUTION = [
    OSM_ATTRIBUTION,
    PROTOMAPS_ATTRIBUTION,
    {"text": "Household economic status: GHESI 2021, Health Bureau, HKSAR Government", "url": zones_hk.GHESI_URL},
    {"text": "Small area boundaries: Census and Statistics Department (2021 Population Census), via CSDI",
     "url": "https://portal.csdi.gov.hk"},
    {"text": "Addresses: Address Lookup Service, Digital Policy Office (DATA.GOV.HK)", "url": "https://www.als.gov.hk"},
    {"text": "Timetables: Hong Kong Community GTFS (ODbL), from DATA.GOV.HK and OpenStreetMap; trams: Transport Department (DATA.GOV.HK)",
     "url": "https://github.com/wheelstransit/hongkong-community-gtfs",
     "feeds": ["hk-community", "td-trams"]},
    WALKABILITY_ATTRIBUTION,
]


def place_names():
    """The OSM places zones are named after, from the extract with English names."""
    return zones_hk.osm_places(COUNTRY.osm_pbf())


COUNTRY = Country(
    id="hk",
    name="Hong Kong",
    bbox=BBOX,
    area=AREA,
    default_view={"center": [114.17, 22.32], "zoom": 10.5},
    osm=[OSM_HK],
    profile="hk",
    # 3: Hong Kong (the home area); 5: Hong Kong Island, Kowloon, New Territories; 6: the 18
    # districts, written after a place
    admin_levels=(3, 5, 6),
    show_level=6,
    home="Hong Kong",
    zones=lambda out_dir: zones_hk.build_zones(out_dir, places=place_names),
    attribution=ATTRIBUTION,
    units="metric",
    locale="en-GB",
    postcode=None,
    # (not "Kowloon" or "New Territories": the app drops one name from the end, and "West Kowloon"
    # is a place)
    country_names=("Hong Kong", "Hong Kong SAR", "HKSAR", "HK"),
    address_points=ADDRESS_POINTS,
    feeds=feeds,
    holidays="HK",
    timezone="Asia/Hong_Kong",
    mode_labels={"train": "MTR, light rail & tram"},
    portals=PORTALS,
    listings=LISTINGS,
    english_names=True,
    named=named_rows,
    # one city: a street or a name is written with its suburb or new town ("King's Road, North Point")
    context_kinds=("town", "suburb"),
)
REGION = COUNTRY.region
build_zones, build_roads, build_walkability, build_geocode, build_basemap, build_transit, build_manifest = COUNTRY.steps()
