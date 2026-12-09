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
  feed has no MTR and times only each trip's first and last stop, so it isn't used: trams, the
  Peak Tram, red minibuses and the other half of the green minibuses are missing.
- Homes: Centaline (hk.centanet.com), on the map through the listings service (its map search
  takes a box; the drawn area is clipped there) and a link to its own map list of the same box.
"""

from __future__ import annotations

import functools
import json
import zipfile
from collections import defaultdict
from collections.abc import Iterator

from ..address_points import AddressPoints, title
from ..sources import Source, fetch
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
            groups[("Housing estate", r["ESTATE"], r["DISTRICT"])].append((float(r["LON"]), float(r["LAT"])))
        if r["VILLAGE"]:
            groups[("Village", r["VILLAGE"], r["LOCATION"] or r["DISTRICT"])].append((float(r["LON"]), float(r["LAT"])))
        if r["BUILDING"]:
            context = f"{r['NUMBER']} {title(r['STREET'])}".strip() if r["STREET"] and not r["VILLAGE"] else ""
            yield [title(r["BUILDING"]), "Building", round(float(r["LON"]), 5), round(float(r["LAT"]), 5), BUILDING_RANK, context, ""]
    for (kind, name, _), pts in groups.items():
        lon, lat = sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)
        yield [title(name), kind, round(lon, 5), round(lat, 5), ESTATE_RANK if kind == "Housing estate" else VILLAGE_RANK, "", ""]


GTFS_HK = Source(
    key="transit/hk/hk-community-gtfs.zip",
    url="https://files.mobilitydatabase.org/mdb-2933/latest.zip",
    licence="ODbL 1.0 (data); built from data.gov.hk and OpenStreetMap",
    attribution="Hong Kong Community GTFS (Just Use Wheels)",
)


def feeds() -> list[Feed]:
    """The community feed: MTR, Light Rail, buses, green minibuses and ferries."""
    return [Feed("hk-community", GTFS_HK)]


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
    {"text": "Timetables: Hong Kong Community GTFS (ODbL), from DATA.GOV.HK and OpenStreetMap",
     "url": "https://github.com/wheelstransit/hongkong-community-gtfs"},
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
    country_names=("Hong Kong", "Hong Kong SAR", "HKSAR", "HK", "Kowloon", "KLN", "New Territories", "NT"),
    address_points=ADDRESS_POINTS,
    feeds=feeds,
    holidays="HK",
    timezone="Asia/Hong_Kong",
    mode_labels={"train": "MTR & light rail"},
    portals=PORTALS,
    listings=LISTINGS,
    english_names=True,
    named=named_rows,
    # one city: a street or a name is written with its suburb or new town ("King's Road, North Point")
    context_kinds=("town", "suburb"),
)
REGION = COUNTRY.region
build_zones, build_roads, build_walkability, build_geocode, build_basemap, build_transit, build_manifest = COUNTRY.steps()
