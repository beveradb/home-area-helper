"""Singapore: the whole country as one region (2026-12-10), built in the cloud (``hah cloud``).

Sources and why: ``docs/DATA-SOURCES.md`` ("Singapore") and the research,
``docs/research/2026-12-08-countries/sg.md``; the build: ``sg-impl.md`` beside it.

- Neighbourhoods: homearea.info's own score per URA subzone from the type of dwelling its residents
  live in (GHS 2025): no small-area index is published (``zones/sg.py``).
- Area: Singapore's subzones widened by about 400 m (the middle of the Johor Strait at the
  Causeway; Johor Bahru stays out), cut from Geofabrik's Malaysia, Singapore and Brunei extract.
  The southern islands of Sudong and Semakau (no residents) are outside.
- Places are written with their planning area (OSM level 6: "Tampines West, Tampines"); level 7 is
  the subzones, level 2 the country ("Singapore", the home area). OSM's names are English.
- Addresses: OneMap's register: the 2020 community copy (``ONEMAP``) topped up with OneMap's
  current answers (December 2026, ``sg_onemap``: read one postal code at a time, for a third of
  the copy's codes and every code HDB, GeoNames and OSM have that the copy lacks; kept in the S3
  cache), and HDB's own blocks for any it lacks (block
  number, postal code, footprint; the street from the code's other buildings or GeoNames). Every address is written as
  block (or house) number and street, with its planning area as the town. The register's building
  and estate names are named things in search (``named_rows``): people give a condominium's name
  where others give a street. Two planning areas are held out for the search corpus (``HOLD_OUT``).
- Postal codes: six digits, one per building; from the register, HDB's blocks and GeoNames.
- Timetables: a feed made here (``sg_transit.py``): buses from LTA DataMall's BusRoutes (stops in
  order, road distances, first and last buses), headways from DataMall's BusServices with an
  AccountKey, else the 2021 community feed; MRT and LRT from OpenStreetMap, run times estimated.
  LTA publishes no GTFS.
- Homes: 99.co on the map (the listings service) and 99.co links round the area (``HOME_LINKS``).
"""

from __future__ import annotations

import functools
import json
from collections import defaultdict
from collections.abc import Iterator

from ..address_points import AddressPoints, title
from ..datagov_sg import dataset, fetch_dataset
from ..sources import ManualDownloadRequired, Source, cache_dir, fetch
from ..transit import Feed
from ..zones import sg as zones_sg
from . import sg_onemap, sg_transit
from .country import (GEONAMES_ATTRIBUTION, OSM_ATTRIBUTION, PROTOMAPS_ATTRIBUTION, WALKABILITY_ATTRIBUTION, Country,
                      PostcodeFormat, geofabrik, geonames_postcodes, read_geonames_postcodes)

# Singapore's subzones (URA, no sea) merged, widened by about 400 m and simplified: it follows the
# middle of the Johor Strait, so Johor Bahru is outside (made in this session from the boundary file).
AREA = [
    [103.599, 1.261], [103.611, 1.287], [103.615, 1.321], [103.627, 1.342], [103.627, 1.353], [103.653, 1.39],
    [103.656, 1.409], [103.674, 1.434], [103.711, 1.456], [103.729, 1.458], [103.758, 1.451], [103.799, 1.475],
    [103.818, 1.478], [103.858, 1.463], [103.881, 1.439], [103.9, 1.427], [103.918, 1.427], [103.934, 1.435],
    [103.96, 1.425], [103.999, 1.425], [104.019, 1.442], [104.04, 1.448], [104.053, 1.441], [104.069, 1.441],
    [104.095, 1.406], [104.082, 1.363], [104.091, 1.341], [104.088, 1.317], [104.078, 1.318], [104.075, 1.333],
    [104.053, 1.349], [104.033, 1.339], [104.04, 1.325], [104.035, 1.31], [104.012, 1.302], [103.973, 1.309],
    [103.901, 1.289], [103.859, 1.256], [103.87, 1.222], [103.854, 1.207], [103.829, 1.208], [103.825, 1.216],
    [103.828, 1.231], [103.801, 1.255], [103.783, 1.248], [103.75, 1.271], [103.732, 1.256], [103.7, 1.244],
    [103.678, 1.217], [103.641, 1.203], [103.601, 1.216],
]
BBOX = [103.598, 1.203, 104.095, 1.478]

OSM_MSB = geofabrik("asia/malaysia-singapore-brunei")

ONEMAP = Source(
    key="sg/onemap-buildings-2020.json",
    url="https://raw.githubusercontent.com/xkjyeah/singapore-postal-codes/master/buildings.json",
    licence="OneMap's Open Data Licence, as the copy states (gathered 2017-2020 from OneMap's search; the copy has no licence of its own)",
    attribution="OneMap (Singapore Land Authority), buildings and postal codes as of 2020, via github.com/xkjyeah/singapore-postal-codes",
)
HDB_BUILDINGS = dataset("d_16b157c52ed637edd6ba1232e026258d", "sg/hdb-existing-building.geojson",
                        "Housing & Development Board: HDB Existing Building (blocks, postal codes)")
GEONAMES_SG = geonames_postcodes("SG")

#: held out of the index for the search corpus, by planning area (upper case)
HOLD_OUT = {"PLANNING_AREA": frozenset({"CLEMENTI", "SERANGOON"})}


@functools.lru_cache(maxsize=1)
def planning_area_of():
    """A function giving a point's planning area (upper case) from URA's subzones, or ''."""
    from shapely import STRtree
    from shapely.geometry import Point, shape

    data = json.loads(fetch_dataset(zones_sg.BOUNDARIES).read_text(encoding="utf-8"))
    geoms = [shape(f["geometry"]).buffer(0) for f in data["features"]]
    areas = [str(f["properties"].get("PLN_AREA_N") or "").strip() for f in data["features"]]
    tree = STRtree(geoms)

    def find(lon: float, lat: float) -> str:
        p = Point(lon, lat)
        for i in tree.query(p):
            if geoms[i].contains(p):
                return areas[i]
        near = tree.nearest(p)  # on the coast, a point just outside every subzone
        return areas[near] if near is not None and geoms[near].distance(p) < 0.005 else ""

    return find


def onemap_records() -> list[dict]:
    """The 2020 copy of OneMap's register (the codes the harvest asks for; no longer the addresses)."""
    return json.loads(fetch(ONEMAP).read_text(encoding="utf-8"))


@functools.lru_cache(maxsize=1)
def register_records() -> tuple[dict, ...]:
    """OneMap's register: its current answers (December 2026, ``sg_onemap``) for every postal code
    asked, and the 2020 copy for the codes not asked. A code asked that OneMap no longer answers
    (a building gone) is left out. The harvest is made on a machine with a OneMap account and kept
    in the S3 cache: a build never calls OneMap."""
    path = cache_dir() / sg_onemap.HARVEST.key
    if not (path.exists() and path.stat().st_size > 0):
        raise ManualDownloadRequired(f"{sg_onemap.HARVEST.key} is not in the cache. {sg_onemap.HARVEST.manual}")
    current = list(sg_onemap.records(path))
    asked = sg_onemap.asked(path)
    return tuple(current + [r for r in onemap_records() if str(r.get("POSTAL") or "").strip() not in asked])


def hdb_blocks() -> Iterator[tuple[str, str, str, float, float]]:
    """``(block, postal code, street code, lon, lat)`` for every HDB block (the middle of its footprint)."""
    from shapely.geometry import shape

    data = json.loads(fetch_dataset(HDB_BUILDINGS).read_text(encoding="utf-8"))
    for f in data["features"]:
        p = f["properties"]
        code = str(p.get("POSTAL_COD") or "").strip()
        if len(code) != 6 or not code.isdigit() or not f.get("geometry"):
            continue
        pt = shape(f["geometry"]).representative_point()
        yield str(p.get("BLK_NO") or "").strip(), code, str(p.get("ST_COD") or "").strip(), pt.x, pt.y


def _row(number: str, street: str, code: str, lon: float, lat: float, building: str = "") -> dict:
    area = planning_area_of()(lon, lat)
    return {"NUMBER": number, "STREET": title(street), "CITY": title(area), "PLANNING_AREA": area, "POSTCODE": code,
            "BUILDING": building, "LON": f"{lon:.6f}", "LAT": f"{lat:.6f}"}


#: fewer addresses than this from the register is a broken download (141,701 in the 2020 copy)
MIN_REGISTER_ROWS = 130_000


@functools.lru_cache(maxsize=1)
def address_rows() -> tuple[dict, ...]:
    """The register's buildings with a number and a road, then HDB's blocks it lacks (built since
    2020). HDB names a block's street by a code ("YIA06H"): its name is the register's road for the
    other blocks with that code, else GeoNames' street for the block's postal code."""
    out, codes, roads = [], set(), {}
    for r in register_records():
        number, street = (r.get("BLK_NO") or "").strip(), (r.get("ROAD_NAME") or "").strip()
        code = (r.get("POSTAL") or "").strip()
        try:
            lon, lat = float(r["LONGITUDE"]), float(r["LATITUDE"])
        except (KeyError, TypeError, ValueError):
            continue
        codes.add(code)
        roads[code] = (r.get("ROAD_NAME") or "").strip()
        if not number or number == "NIL" or not street or street == "NIL":
            continue
        building = (r.get("BUILDING") or "").strip()
        out.append(_row(number, street, code, lon, lat, "" if building == "NIL" else building))
    if len(out) < MIN_REGISTER_ROWS:
        raise RuntimeError(f"{sg_onemap.HARVEST.key}: only {len(out)} addresses read (141,701 in the 2020 copy)")
    blocks = list(hdb_blocks())
    by_street_code = {st: roads[code] for _b, code, st, _x, _y in blocks if st and roads.get(code) not in (None, "", "NIL")}
    streets = dict(geonames_streets())
    for block, code, st, lon, lat in blocks:
        if code in codes or not block:
            continue
        street = by_street_code.get(st) or streets.get(code, "")
        if street:
            out.append(_row(block, street, code, lon, lat))
    return tuple(out)


def geonames_streets() -> Iterator[tuple[str, str]]:
    """``(postal code, street)`` from GeoNames' Singapore file (its place column is the street)."""
    import csv
    import io
    import zipfile

    with zipfile.ZipFile(fetch(GEONAMES_SG)) as z:
        for name in z.namelist():
            if name.lower().endswith(".txt") and "readme" not in name.lower():
                for row in csv.reader(io.TextIOWrapper(z.open(name), encoding="utf-8"), delimiter="\t", quoting=csv.QUOTE_NONE):
                    if len(row) > 2 and row[1].strip():
                        yield row[1].strip(), row[2].strip()


ADDRESS_POINTS = AddressPoints(
    source=sg_onemap.HARVEST, schema="rows", rows=address_rows, hold_out=HOLD_OUT,
    columns={"street": "STREET", "number": "NUMBER", "city": "CITY", "postcode": "POSTCODE", "lon": "LON", "lat": "LAT"})


def postcode_rows() -> Iterator[tuple[str, float, float]]:
    """Every building's postal code: the register's (held-out areas too), HDB's blocks and GeoNames
    for codes neither has (build_pattern_postcodes puts a code at the middle of its rows)."""
    seen = set()
    for r in register_records():
        code = (r.get("POSTAL") or "").strip()
        try:
            lon, lat = float(r["LONGITUDE"]), float(r["LATITUDE"])
        except (KeyError, TypeError, ValueError):
            continue
        if len(code) == 6 and code.isdigit():
            seen.add(code)
            yield code, lon, lat
    for _block, code, _st, lon, lat in hdb_blocks():
        if code not in seen:
            seen.add(code)
            yield code, lon, lat
    for code, lon, lat in read_geonames_postcodes(fetch(GEONAMES_SG), BBOX):
        if len(code) == 6 and code.isdigit() and code not in seen:
            yield code, lon, lat


#: how a named thing from the register ranks in search
ESTATE_RANK, BUILDING_RANK = 1_500, 300
#: building names that are no one's name for a place
NOT_NAMES = ("HDB-", "TEMPORARY", "MULTI STOREY CAR PARK", "MULTI-STOREY CAR PARK", "ELECTRIC SUB-STATION", "SUBSTATION", "NIL")


def named_rows(rows: tuple[dict, ...] | None = None) -> Iterator[list]:
    """The register's building names as find rows: a name on several buildings (a landed estate,
    a condominium's towers) once, at their middle, as an Estate; a name on one building as a
    Building, with its number and street. The held-out areas are left out (their streets would
    give their addresses away)."""
    rows = address_rows() if rows is None else rows
    groups: dict[str, list[dict]] = defaultdict(list)
    for r in rows:
        name = r["BUILDING"]
        if not name or r["PLANNING_AREA"] in HOLD_OUT["PLANNING_AREA"] or name.startswith(NOT_NAMES):
            continue
        groups[name].append(r)
    for name, rs in groups.items():
        lon = sum(float(r["LON"]) for r in rs) / len(rs)
        lat = sum(float(r["LAT"]) for r in rs) / len(rs)
        if len(rs) >= 3 or name.endswith(("ESTATE", "CONSERVATION AREA")):
            yield [title(name), "Estate", round(lon, 5), round(lat, 5), ESTATE_RANK, "", ""]
        else:
            r = rs[0]
            yield [title(name), "Building", round(lon, 5), round(lat, 5), BUILDING_RANK, f"{r['NUMBER']} {r['STREET']}", ""]


def feeds() -> list[Feed]:
    """The feed made here (``sg_transit``): buses from DataMall's rows; the MRT and LRT from
    DataMall's own train GTFS when the AccountKey works, else from the region's OSM extract."""
    train = sg_transit.train_feed()
    if train is not None:
        sg_transit.build_network(COUNTRY.osm_pbf(), rail=False)
        return [Feed("sg-network", sg_transit.NETWORK_BUSES), Feed("sg-train", train)]
    sg_transit.build_network(COUNTRY.osm_pbf())
    return [Feed("sg-network", sg_transit.NETWORK)]


# Homes (docs/DATA-SOURCES.md, "Singapore"): 99.co on the map through the listings service (the
# search API its website calls takes a point and a radius, "near my location"; the homes are cut to
# the drawn area there), and links to the same search on 99.co: a circle round the area's middle,
# the radius rounded up to a whole kilometre, at most the 4 km its search offers (the radius is in
# metres: "{km:1,2,3,4}000"). Checked 2026-12-10: the rent link round Ang Mo Kio showed "322
# properties for rent near my location", the API's own count. PropertyGuru (the largest portal)
# refuses every route (Cloudflare); HDB's flat portal API answered 403.
NINETYNINE = ("https://www.99.co/singapore/{channel}?query_coords={{lat}}%2C{{lon}}&query_type=user_location"
              "&query_limit=radius&radius_max={{km:1,2,3,4}}000&query_name=Map+area&sort_field=distance&sort_order=asc")
HOME_LINKS = [
    {"name": "99.co: homes to rent", "url": NINETYNINE.format(channel="rent"), "shape": "circle"},
    {"name": "99.co: homes for sale", "url": NINETYNINE.format(channel="sale"), "shape": "circle"},
]
PORTALS: list[str] = []
LISTINGS = {"url": "https://listings.homearea.info", "channels": ["rent", "buy"], "source": "ninetynine"}

ATTRIBUTION = [
    OSM_ATTRIBUTION,
    PROTOMAPS_ATTRIBUTION,
    {"text": "Type of home: Department of Statistics, General Household Survey 2025 (Singapore Open Data Licence)",
     "url": zones_sg.DATASET_PAGE},
    {"text": "Subzones: Urban Redevelopment Authority, Master Plan 2019 (Singapore Open Data Licence)", "url": zones_sg.BOUNDARIES_PAGE},
    {"text": "Addresses and postal codes: OneMap, Singapore Land Authority (2020, part December 2026); HDB blocks: Housing & Development Board",
     "url": "https://www.onemap.gov.sg"},
    GEONAMES_ATTRIBUTION,
    {"text": "Bus routes and first and last buses: LTA DataMall, via busrouter.sg; bus headways: RushOwl's 2021 feed; "
             "MRT and LRT: OpenStreetMap; run times estimated by homearea.info",
     "url": "https://datamall.lta.gov.sg", "feeds": ["sg-network"]},
    WALKABILITY_ATTRIBUTION,
]

COUNTRY = Country(
    id="sg",
    name="Singapore",
    bbox=BBOX,
    area=AREA,
    default_view={"center": [103.82, 1.35], "zoom": 11},
    osm=[OSM_MSB],
    profile="sg",
    # 2: Singapore (the home area); 6: the 55 planning areas, written after a place; 7: subzones
    admin_levels=(2, 6, 7),
    show_level=6,
    home="Singapore",
    zones=zones_sg.build_zones,
    attribution=ATTRIBUTION,
    units="metric",
    locale="en-GB",
    postcode=PostcodeFormat(pattern=r"\d{6}", shard=2, label="Postal code", area_label="Postal sector"),
    postcodes=postcode_rows,
    # English, the number first; Malay kinds of street first ("Jalan …"), "Blk", units and postal
    # codes as Singapore writes them (LANGUAGES.sg in app/src/geocode.ts; LANGUAGE_GENERIC in find.py)
    language="sg",
    country_names=("Singapore", "Republic of Singapore", "SG"),
    address_points=ADDRESS_POINTS,
    feeds=feeds,
    holidays="SG",
    timezone="Asia/Singapore",
    mode_labels={"train": "MRT & LRT"},
    portals=PORTALS,
    home_links=HOME_LINKS,
    listings=LISTINGS,
    named=named_rows,
    # one city: a street or a name is written with its estate or town ("Tampines Street 81, Tampines")
    context_kinds=("town", "suburb", "city"),
)
REGION = COUNTRY.region
build_zones, build_roads, build_walkability, build_geocode, build_basemap, build_transit, build_manifest = COUNTRY.steps()
