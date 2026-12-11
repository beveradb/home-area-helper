"""Estonia: the whole country as one region (2026-12-09), built in the cloud (``hah cloud``).

Sources and why: ``docs/DATA-SOURCES.md`` ("Estonia") and the research,
``docs/research/2026-12-08-countries/ee.md``; what was built: ``docs/DATA.md`` "Estonia" and
``docs/research/2026-12-08-countries/ee-impl.md``. Decisions marked (session) were made by the
session that added it, for the owner to check.

- Neighbourhoods (session): homearea.info's own index of hardship per settlement unit (and per
  asum in Tallinn, Tartu and the towns divided into them): half the employment rate on Eurostat's
  2021 census grid, shared out by where homes are; half the census unit's unemployment and
  education (Statistics Estonia). Estonia publishes no index (``zones/ee.py``).
- Area: the country plus 15 km, as a ring (``scripts/make_country_area.py EST --home
  21.6,57.4,28.3,59.9 --km 15``): Ruhnu and the western islands inside, Valka and Ivangorod over
  the border too. Geofabrik's Estonia extract has little beyond the border.
- Roads, places, walkability: Geofabrik's Estonia extract. Drive profile ``ee``
  (``roads/profiles.py``; untuned): where no limit is tagged, motorways 100, trunk roads 90,
  primary to tertiary 80 to 60, minor roads 50, residential streets 40 (open roads 90, built-up
  50; the dual carriageways as tagged).
- Places are written with their county (maakond, OSM level 6: "Otepää, Valga maakond");
  municipalities (7) and settlement units and city districts (9) are read for search.
- Addresses: the national address system (ADS) of the Land and Spatial Development Board, its
  extract of valid addresses with postcodes (1.38 million rows, one per building and one per
  flat), made into one row per building with a door number (``make_addresses``), in WGS84. Its
  ``viitepunkt_x`` is the northing and ``viitepunkt_y`` the easting (the file's description has
  them the other way round). Streets are written as OpenStreetMap writes them: "Uus tn 15" is
  "Uus 15" (``tn``, tänav, is left off), "Narva mnt" and "Kadaka tee" as they are. Two
  municipalities are held out for the search corpus: Viljandi (a town) and Saue vald.
- Addresses are read the Estonian way: ``language="et"`` (LANGUAGES in ``app/src/geocode.ts``,
  LANGUAGE_GENERIC in ``find.py``): the number after the street, "tänav" and "tn" dropped,
  "maantee" and "puiestee" written short (mnt, pst), as the index has them.
- Postcodes: five digits before the town ("10117 Tallinn"), each at the middle of its addresses
  in the same extract (5,400 codes).
- Timetables (``TRANSIT_DATE``: read for Tuesday 2026-12-15 while the feed's trains and trams end
  on 2026-12-31): the ministry's national feed (``estonia_unified_gtfs.zip``, rebuilt daily: every
  bus, Elron's and Tallinn's trains, Tallinn's trams, the island ferries; free, no key). FlixBus's
  European feed as coaches.
- Homes: City24 on the map (its own search API, which takes a box, fetched through Firecrawl:
  ``listings/hah_listings/adapters/city24.py``). kv.ee and kinnisvara24.ee answered through an
  Estonian IP, but their map searches need a browser token (kv.ee) or a Turnstile check
  (kinnisvara24.ee); neither has a link format we could confirm.
"""

from __future__ import annotations

import csv
import io
import re
import zipfile
from collections import Counter
from collections.abc import Iterator
from pathlib import Path

from ..address_points import AddressPoints
from ..sources import Source, cache_dir, fetch
from ..transit import Feed
from ..zones import ee as zones_ee
from .country import OSM_ATTRIBUTION, PROTOMAPS_ATTRIBUTION, WALKABILITY_ATTRIBUTION, Country, PostcodeFormat, flix, geofabrik

# Estonia plus 15 km (44 corners; make_country_area.py EST --home 21.6,57.4,28.3,59.9 --km 15).
# Its bounds, [21.55, 57.36, 28.48, 59.83], are the region's box.
AREA = [
    [21.56, 58.31], [21.55, 58.54], [21.72, 58.74], [21.76, 58.97], [21.85, 59.07], [22.51, 59.25],
    [22.92, 59.26], [23.21, 59.32], [23.68, 59.45], [24.43, 59.76], [24.91, 59.75], [25.42, 59.83],
    [25.72, 59.83], [26.71, 59.72], [27.2, 59.62], [27.63, 59.61], [28.06, 59.64], [28.32, 59.55],
    [28.48, 59.4], [28.44, 59.28], [28.1, 59.07], [27.85, 58.8], [27.78, 58.66], [27.85, 58.22],
    [28.06, 57.92], [28.06, 57.8], [28.0, 57.74], [27.74, 57.6], [27.57, 57.42], [27.41, 57.36],
    [26.95, 57.38], [26.4, 57.36], [26.12, 57.47], [25.75, 57.69], [25.23, 57.8], [24.82, 57.79],
    [24.39, 57.7], [23.75, 57.72], [23.27, 57.62], [22.59, 57.78], [21.93, 57.76], [21.79, 57.81],
    [21.7, 57.91], [21.67, 58.07],
]
BBOX = [21.55, 57.36, 28.48, 59.83]

OSM_EE = geofabrik("europe/estonia")

ADS_PAGE = "https://geoportaal.maaruum.ee/eng/Services/Address-data-system-ADS-p1170.html"
#: the address system's extract 17, "valid addresses with postal code", as built on 2026-11-20.
#: The extracts are rebuilt every 30 days under a new name (``vv17_<date>_<time>.zip``); the list,
#: ``…/public/valjav6te``, answered HTTP 500 on 2026-12-09, so the file is named here. Once in
#: the cache (and S3) it stays: bump the name to refresh.
ADS = Source(
    key="ee/vv17_20261120_004740.zip",
    url="https://aks.geoportaal.ee/aks-open-api/public/valjav6te/vv17_20261120_004740.zip",
    licence="ADS open data: no licence agreement; name Maa- ja Ruumiamet as the provider",
    attribution="Maa- ja Ruumiamet, Aadressiandmete süsteem (ADS), extract 17 of 2026-11-20",
)
# Made by make_addresses() from ADS, on the builder ("-2": allotment societies spelled out, 2026-12-09): the doors (a street and a number) in one file,
# the other addresses (a farm's name) in another. Columns: NUMBER, STREET, CITY, POSTCODE, LON,
# LAT, MUNI, UNITS (the building's addresses with its flats: the homes there).
ADDRESSES = Source(
    key="ee/ee-addresses-2.csv",
    url=ADS_PAGE,
    licence=ADS.licence,
    attribution=ADS.attribution,
    manual="Made by the build from the ADS extract (hah.regions.ee.make_addresses): run `hah build ee --only geocode`",
)
OTHER_ADDRESSES_KEY = "ee/ee-addresses-other-2.csv"
COLUMNS = ["NUMBER", "STREET", "CITY", "POSTCODE", "LON", "LAT", "MUNI", "UNITS"]
#: held out of the index for the search corpus: a town and a rural municipality near Tallinn
HOLD_OUT = {"MUNI": frozenset({"VILJANDI LINN", "SAUE VALD"})}
ADDRESS_POINTS = AddressPoints(
    source=ADDRESSES, schema="csv", hold_out=HOLD_OUT,
    columns={"street": "STREET", "number": "NUMBER", "city": "CITY", "postcode": "POSTCODE", "lon": "LON", "lat": "LAT"})

# "Uus tn 15", "Lille tn 2/3", "Side tn 8a", "Nurga tn 6-65" (flat 65), "Tõikvere keskus 3-9"
_SHORT = re.compile(r"^(?P<street>.*?\S)\s+(?P<number>\d{1,4}[A-Za-zÕÄÖÜõäöü]?(?:/\d{1,4}[A-Za-z]?)?)(?:-(?P<flat>[\w]+))?$")
#: a road's own land parcel ("Tähtvere tänav T27", "25 Mäeküla-Koeru-Kapu tee L9") or a forest
#: district's ("Rava metskond 146"): not a door
_NOT_A_DOOR = re.compile(r"(?:\s[LT]\d+$|\bmetskond\b|\bmetskonna\b|\bkvartal\b)", re.I)
#: the kinds of street left off as OpenStreetMap does ("tn", tänav); the others stay ("mnt", "pst", "tee")
_DROP_KIND = re.compile(r"\s+(?:tn|tänav)$")
#: an allotment society, as OpenStreetMap writes it: "Lagle AÜ" is "Lagle aiandusühistu"
_SOCIETY = re.compile(r"\s+AÜ$")
_TOWN_KIND = re.compile(r"\s+(?:linn|alev|alevik|küla|linnaosa)$")


def parse_short(short: str) -> tuple[str, str] | None:
    """ADS's short address as (street, number) for a door: "Uus tn 15-3" -> ("Uus", "15"); None
    for a farm's name alone ("Mastialuse"), a road's or forest's parcel."""
    s = (short or "").strip()
    if not s or _NOT_A_DOOR.search(s):
        return None
    m = _SHORT.match(s)
    if not m:
        return None
    street = _SOCIETY.sub(" aiandusühistu", _DROP_KIND.sub("", m.group("street"))).strip()
    if not street or not any(ch.isalpha() for ch in street):
        return None
    return street, m.group("number").lower()


def town_of(full: str) -> tuple[str, str]:
    """(the town written after the street, the municipality) from ADS's full address: "Harju
    maakond, Tallinn, Kesklinna linnaosa, Uus tn 15" -> ("Tallinn", "Tallinn"); "Tartu maakond,
    Tartu linn, Tartu linn, Riia tn 5" -> ("Tartu", "Tartu linn"); "Järva maakond, Järva vald,
    Kapu küla, Mastialuse" -> ("Kapu", "Järva vald")."""
    parts = [p.strip() for p in (full or "").split(",")]
    if len(parts) < 3:
        return "", parts[1] if len(parts) > 1 else ""
    muni = parts[1]
    place = parts[2] if len(parts) >= 4 else muni
    if place.endswith("linnaosa"):  # a district of Tallinn or Kohtla-Järve: the town is the municipality
        place = muni
    return _TOWN_KIND.sub("", place).strip(), muni


def address_rows(rows: Iterator[list[str]]) -> Iterator[tuple]:
    """``(street, number, town, postcode, easting, northing, municipality)`` per ADS row; street
    and number empty for an address that isn't a door (kept: it is a home's postcode and place)."""
    for r in rows:
        if len(r) < 6:
            continue
        try:
            northing, easting = float(r[4]), float(r[5])  # x is the northing, y the easting
        except ValueError:
            continue
        door = parse_short(r[2])
        town, muni = town_of(r[3])
        street, number = door if door else ("", "")
        yield street, number, town, (r[1] or "").strip(), easting, northing, muni


def make_addresses(force: bool = False) -> Path:
    """``ee/ee-addresses.csv`` from the ADS extract: one row per door (its flats counted in
    ``UNITS``); and ``ee/ee-addresses-other.csv``, one per other address (a farm's name: no
    street or number); in WGS84."""
    from pyproj import Transformer

    dest = cache_dir() / ADDRESSES.key
    other = cache_dir() / OTHER_ADDRESSES_KEY
    if dest.exists() and dest.stat().st_size > 0 and other.exists() and not force:
        return dest
    to_wgs = Transformer.from_crs("EPSG:3301", "EPSG:4326", always_xy=True)
    doors: dict[tuple, list] = {}
    units: Counter = Counter()
    others: list[list] = []
    with zipfile.ZipFile(fetch(ADS)) as z:
        member = next(n for n in z.namelist() if n.lower().endswith(".csv"))
        with z.open(member) as f:
            reader = csv.reader(io.TextIOWrapper(f, encoding="utf-8-sig", newline=""), delimiter=";")
            next(reader)
            for street, number, town, code, e, n, muni in address_rows(reader):
                if not street:
                    others.append(["", "", town, code, e, n, muni, 1])
                    continue
                key = (street, number, town)
                units[key] += 1
                doors.setdefault(key, [number, street, town, code, e, n, muni])
    dest.parent.mkdir(parents=True, exist_ok=True)
    for path, rows in ((other, others), (dest, [[*v, units[k]] for k, v in doors.items()])):
        lons, lats = to_wgs.transform([r[4] for r in rows], [r[5] for r in rows])
        tmp = path.with_name(path.name + ".partial")
        with open(tmp, "w", encoding="utf-8", newline="") as out:
            w = csv.writer(out)
            w.writerow(COLUMNS)
            for r, lon, lat in zip(rows, lons, lats, strict=True):
                w.writerow([r[0], r[1], r[2], r[3], round(lon, 6), round(lat, 6), r[6].upper(), r[7]])
        tmp.replace(path)
    return dest


def address_csv() -> Iterator[dict]:
    """Every address: the doors, then the others."""
    make_addresses()
    for path in (cache_dir() / ADDRESSES.key, cache_dir() / OTHER_ADDRESSES_KEY):
        with open(path, encoding="utf-8", newline="") as f:
            yield from csv.DictReader(f)


def postcodes() -> Iterator[tuple[str, float, float]]:
    """``(postcode, lon, lat)`` for every address (doors and farms, the held-out ones too):
    ``build_pattern_postcodes`` puts each code at the middle of its addresses."""
    for r in address_csv():
        code = r["POSTCODE"]
        if re.fullmatch(r"\d{5}", code or ""):
            yield code, float(r["LON"]), float(r["LAT"])


def homes() -> Iterator[tuple[float, float, float]]:
    """Every address as ``(lon, lat, homes)``: where the census grid's people are shared out."""
    for r in address_csv():
        yield float(r["LON"]), float(r["LAT"]), float(r["UNITS"] or 1)


def build_zones_ee(out_dir: Path) -> dict:
    return zones_ee.build_zones(out_dir, homes())


GTFS_EE = Source(
    key="transit/ee/estonia_unified_gtfs.zip",
    url="https://eu-gtfs.remix.com/estonia_unified_gtfs.zip",
    licence="Open data, free to use (Regionaal- ja Põllumajandusministeerium; no licence named)",
    attribution="Regionaal- ja Põllumajandusministeerium, Estonia's public transport register (peatus.ee)",
)
FLIX_EU = flix("eu")


def feeds() -> list[Feed]:
    """The national feed (every bus, Elron's trains, Tallinn's trams and buses, the island
    ferries) and FlixBus."""
    return [Feed("ee-national", GTFS_EE), Feed("flix-eu", FLIX_EU, coach=True)]


# Homes (docs/DATA-SOURCES.md, "Estonia"): City24's own search API on our map, in the box round the
# drawn area. No portal link that carries the area could be confirmed.
PORTALS: list[str] = []
HOME_LINKS: list[dict] = []
LISTINGS = {"url": "https://listings.homearea.info", "channels": ["rent", "buy"], "source": "city24"}

ATTRIBUTION = [
    OSM_ATTRIBUTION,
    PROTOMAPS_ATTRIBUTION,
    {"text": "Neighbourhoods: homearea.info's own index from Eurostat's 2021 census grid (© European Union) and "
             "Statistics Estonia's 2021 census (CC BY-SA 4.0)", "url": zones_ee.STAT_PAGE},
    {"text": "Addresses and postcodes: Maa- ja Ruumiamet, address data system (ADS); unofficial areas", "url": ADS_PAGE},
    {"text": "Timetables: Regionaal- ja Põllumajandusministeerium (peatus.ee); FlixBus", "url": "https://www.peatus.ee",
     "feeds": ["ee-national", "flix-eu"]},
    WALKABILITY_ATTRIBUTION,
]

COUNTRY = Country(
    id="ee",
    name="Estonia",
    bbox=BBOX,
    area=AREA,
    default_view={"center": [25.0, 58.6], "zoom": 7},
    osm=[OSM_EE],
    profile="ee",
    # 2: the country (the home area); 6: counties, written after a place; 7: municipalities;
    # 9: settlement units and city districts
    admin_levels=(2, 6, 7, 9),
    show_level=6,
    home="Eesti",
    zones=build_zones_ee,
    attribution=ATTRIBUTION,
    units="metric",
    locale="en-GB",
    postcode=PostcodeFormat(pattern=r"\d{5}", shard=2, position="before-town"),
    postcodes=postcodes,
    language="et",
    country_names=("Estonia", "Eesti", "EE"),
    address_points=ADDRESS_POINTS,
    feeds=feeds,
    holidays="EE",
    timezone="Europe/Tallinn",
    mode_labels={"train": "Train & tram"},
    portals=PORTALS,
    home_links=HOME_LINKS,
    listings=LISTINGS,
    # cut to Estonia's own land: the ring holds strips of Latvia and Russia with no data
    basemap_outline=("EST", (21.6, 57.4, 28.3, 59.9)),
)
REGION = COUNTRY.region
build_zones, build_roads, build_walkability, _build_geocode, build_basemap, _build_transit, build_manifest = COUNTRY.steps()


#: the day the timetables are read for, until the new year's are in the feed: Elron's trains and
#: Tallinn's trams run to 2026-12-31 (or to the 13 December timetable change) and the step's own
#: choice, a Tuesday clear of Christmas, is 2027-01-12, when they have no service (run
#: 20261209-213223-1a65: 0 rail, 0 tram). ``HAH_TRANSIT_DATE`` still wins; past this date's month the
#: step chooses again.
TRANSIT_DATE = "2026-12-15"


def build_transit(out_dir: Path) -> dict | None:
    import datetime as dt
    import os

    if not os.environ.get("HAH_TRANSIT_DATE") and dt.date.today() < dt.date(2026, 12, 31):
        os.environ["HAH_TRANSIT_DATE"] = TRANSIT_DATE
    return _build_transit(out_dir)


def build_geocode(out_dir: Path) -> dict:
    """The country's geocode step, with the addresses made first (once, into the cache)."""
    make_addresses()
    return _build_geocode(out_dir)
