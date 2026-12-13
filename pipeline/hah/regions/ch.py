"""Switzerland: the whole country as one region (2026-12-09), built in the cloud (``hah cloud``).

Sources and why: ``docs/DATA-SOURCES.md`` ("Switzerland") and the research,
``docs/research/2026-12-08-countries/ch.md``; what was built: ``docs/DATA.md`` "Switzerland" and
``docs/research/2026-12-08-countries/ch-impl.md``.

- Neighbourhoods: Switzerland publishes no open deprivation index (Swiss-SEP needs a signed
  research contract). The Federal Tax Administration's median equivalised net income per commune
  (tax year 2022), ranked into tenths, on swisstopo's 2022 commune boundaries (``zones/ch.py``).
  One value per commune: Zürich and Geneva are each one area, and the help text says so.
- Area: the country plus 15 km, as a ring (``scripts/make_country_area.py CHE --home
  5.9,45.8,10.5,47.9 --km 15``): the rectangle holds Lake Como, Annecy and half of the Black
  Forest. Geofabrik's Switzerland extract has little beyond the border; Liechtenstein is its own
  extract and is not read.
- Roads, places, walkability: Geofabrik's Switzerland extract. Drive profile ``ch``: motorways
  120, open roads 80, built-up 50 (``CH:urban``, ``CH:rural``, ``CH:motorway``, ``CH:trunk``).
- Places are written with their canton (OSM level 4; its two letters, "SG", are another name for
  it, from ``ISO3166-2``, so "Buchs SG" finds Buchs in St. Gallen); districts (6) and communes (8)
  are read for search; the country at level 2 for ``home``. Places' German, French, Italian and
  Romansh names are all searchable ("Genf", "Sitten", "Coira": ``geocode.LANGUAGE_ALT_TAGS``).
- Addresses: swisstopo's official directory of building addresses (3.3 million, ©swisstopo),
  published in Swiss coordinates (LV95) only: projected to WGS84 once, on the builder, into
  ``ch/ch-addresses.csv`` (:func:`make_addresses`). A street with names in two languages
  ("Bahnhofstrasse/Rue de la Gare" in Biel/Bienne) is filed under each. Three communes are held out
  of the index for the search corpus, one per language: Langnau im Emmental (902, German),
  Delémont (6711, French) and Biasca (5281, Italian).
- Addresses are read in German, French and Italian at once: ``language="ch"`` (LANGUAGES in
  ``app/src/geocode.ts``, LANGUAGE_GENERIC in ``find.py``): the number after the street in all
  three, German streets as one word, French and Italian kinds of street first; "Str.", "Av.",
  "Ch." and "Rte" written out. One entry for the country, as Belgium's, because a region has one
  language code.
- Postcodes: four digits before the town ("8001 Zürich"), each at the middle of its addresses;
  swisstopo's official directory of localities (``Amtliches Ortschaftenverzeichnis``) for codes no
  address has.
- Timetables: the national GTFS from opentransportdata.swiss (every operator: SBB, BLS, PostBus,
  the city networks, boats and cable cars; free, no key). **The file is per timetable year**: the
  2027 timetable starts on 13 December 2026, and its file is read from this build on (the 2026 one
  ends then). Change ``GTFS_YEAR`` each December. FlixBus's European feed as coaches.
- Homes: Flatfox on the map (its public API: pins in a box, then details; mostly to rent:
  ``listings/hah_listings/adapters/flatfox.py``), and Flatfox's own search in a link that carries
  the box round the drawn area. Homegate, ImmoScout24, Newhome and Comparis refused a plain fetch.
"""

from __future__ import annotations

import csv
import io
import re
import zipfile
from collections.abc import Iterator
from pathlib import Path

from ..address_points import AddressPoints
from ..sources import Source, cache_dir, fetch
from ..transit import Feed, timetable_year
from ..zones import ch as zones_ch
from .country import (
    OSM_ATTRIBUTION,
    PROTOMAPS_ATTRIBUTION,
    WALKABILITY_ATTRIBUTION,
    Country,
    PostcodeFormat,
    flix,
    geofabrik,
    register_postcodes,
)

# Switzerland plus 15 km (48 corners; make_country_area.py CHE --home 5.9,45.8,10.5,47.9 --km 15).
# Its bounds, [5.71, 45.64, 10.71, 47.99], are the region's box.
AREA = [
    [5.71, 46.15], [5.9, 46.66], [6.18, 46.86], [6.25, 47.07], [6.63, 47.29], [6.64, 47.45],
    [6.8, 47.63], [6.99, 47.69], [7.28, 47.66], [7.59, 47.78], [8.0, 47.76], [8.51, 47.99],
    [9.36, 47.83], [9.68, 47.7], [9.9, 47.49], [9.89, 47.37], [9.79, 47.23], [9.99, 47.18],
    [10.1, 47.08], [10.3, 47.18], [10.47, 47.17], [10.66, 47.05], [10.71, 46.95], [10.69, 46.48],
    [10.57, 46.37], [10.38, 46.35], [10.4, 46.23], [10.33, 46.11], [10.04, 46.03], [9.83, 46.14],
    [9.44, 46.13], [9.28, 45.98], [9.25, 45.75], [9.05, 45.64], [8.76, 45.67], [8.54, 45.94],
    [8.35, 46.06], [8.15, 45.86], [7.92, 45.74], [7.55, 45.77], [7.1, 45.69], [6.92, 45.73],
    [6.66, 45.93], [6.53, 46.1], [6.53, 46.25], [6.45, 46.1], [6.14, 45.95], [5.82, 45.97],
]
BBOX = [5.71, 45.64, 10.71, 47.99]

OSM_CH = geofabrik("europe/switzerland")

SWISSTOPO_TERMS = "https://www.swisstopo.admin.ch/en/terms-of-use-free-geodata-and-geoservices"
#: the official directory of building addresses, as published: one CSV in a zip, ";", LV95 only
GEBAEUDEADRESSEN = Source(
    key="ch/amtliches-gebaeudeadressverzeichnis_ch_2056.csv.zip",
    url="https://data.geo.admin.ch/ch.swisstopo.amtliches-gebaeudeadressverzeichnis/amtliches-gebaeudeadressverzeichnis_ch/"
        "amtliches-gebaeudeadressverzeichnis_ch_2056.csv.zip",
    licence="swisstopo free geodata terms (free use, attribution ©swisstopo)",
    attribution="©swisstopo, Amtliches Verzeichnis der Gebäudeadressen",
)
# Made by make_addresses() from GEBAEUDEADRESSEN, on the builder (never downloaded as it is: the
# URL is the directory's page). Columns: NUMBER, STREET, CITY, POSTCODE, LON, LAT, COMMUNE.
ADDRESSES = Source(
    key="ch/ch-addresses.csv",
    url="https://www.swisstopo.admin.ch/en/official-directory-of-building-addresses",
    licence=GEBAEUDEADRESSEN.licence,
    attribution=GEBAEUDEADRESSEN.attribution,
    manual="Made by the build from swisstopo's file (hah.regions.ch.make_addresses): run `hah build ch --only geocode`",
)
COLUMNS = ["NUMBER", "STREET", "CITY", "POSTCODE", "LON", "LAT", "COMMUNE"]
#: held out of the index for the search corpus, by FSO commune number, one in each language:
#: Langnau im Emmental (BE, German), Delémont (JU, French), Biasca (TI, Italian)
HOLD_OUT = {"COMMUNE": frozenset({"902", "6711", "5281"})}
ADDRESS_POINTS = AddressPoints(
    source=ADDRESSES, schema="csv", hold_out=HOLD_OUT,
    columns={"street": "STREET", "number": "NUMBER", "city": "CITY", "postcode": "POSTCODE", "lon": "LON", "lat": "LAT"})

#: the official directory of localities and their postcodes, as points in WGS84
ORTSCHAFTEN = Source(
    key="ch/ortschaftenverzeichnis_plz_4326.csv.zip",
    url="https://data.geo.admin.ch/ch.swisstopo-vd.ortschaftenverzeichnis_plz/ortschaftenverzeichnis_plz/"
        "ortschaftenverzeichnis_plz_4326.csv.zip",
    licence="swisstopo free geodata terms (free use, attribution ©swisstopo)",
    attribution="©swisstopo, Amtliches Ortschaftenverzeichnis mit Postleitzahl und Perimeter",
)

_NUMBER = re.compile(r"^\d{1,5}[a-z]?$")


def house_number(raw: str) -> str | None:
    """"12" and "12a" (also "12 A") as the index writes them; None for what isn't a door number:
    "31.1" (a second building given its neighbour's number by the register, not the post), blanks."""
    n = (raw or "").strip().lower().replace(" ", "")
    return n if _NUMBER.match(n) else None


def street_names(label: str) -> list[str]:
    """A street's names: "Bahnhofstrasse/Rue de la Gare" (Biel/Bienne writes both) is two."""
    parts = [p.strip() for p in (label or "").split("/")]
    parts = [p for p in parts if len(p) > 2 and any(ch.isalpha() for ch in p)]
    return parts if len(parts) > 1 else ([label.strip()] if (label or "").strip() else [])


def zip_label(label: str) -> tuple[str, str]:
    """"4052 Basel" -> ("4052", "Basel")."""
    m = re.match(r"^\s*(\d{4})\s+(.+?)\s*$", label or "")
    return (m.group(1), m.group(2)) if m else ("", (label or "").strip())


def address_rows(rows: Iterator[dict]) -> Iterator[list]:
    """The directory's real addresses as ``COLUMNS`` (coordinates still LV95: projected by the caller)."""
    for r in rows:
        if (r.get("ADR_STATUS") or "").strip() != "real":
            continue  # planned addresses (51,169 on 2026-12-08): no one lives there yet
        number = house_number(r.get("ADR_NUMBER", ""))
        if number is None:
            continue
        try:
            e, n = float(r["ADR_EASTING"]), float(r["ADR_NORTHING"])
        except (KeyError, TypeError, ValueError):
            continue
        code, town = zip_label(r.get("ZIP_LABEL", ""))
        for street in street_names(r.get("STN_LABEL", "")):
            yield [number, street, town, code, e, n, (r.get("COM_FOSNR") or "").strip()]


def make_addresses(force: bool = False) -> Path:
    """``ch/ch-addresses.csv`` from swisstopo's directory: real addresses with a door number, in
    WGS84 (pyproj, exact), once."""
    from pyproj import Transformer

    dest = cache_dir() / ADDRESSES.key
    if dest.exists() and dest.stat().st_size > 0 and not force:
        return dest
    to_wgs = Transformer.from_crs("EPSG:2056", "EPSG:4326", always_xy=True)
    tmp = dest.with_name(dest.name + ".partial")
    dest.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(fetch(GEBAEUDEADRESSEN)) as z, open(tmp, "w", encoding="utf-8", newline="") as out:
        member = next(n for n in z.namelist() if n.lower().endswith(".csv"))
        w = csv.writer(out)
        w.writerow(COLUMNS)
        with z.open(member) as f:
            rows = csv.DictReader(io.TextIOWrapper(f, encoding="utf-8-sig", newline=""), delimiter=";")
            batch: list[list] = []

            def flush() -> None:
                if not batch:
                    return
                lons, lats = to_wgs.transform([b[4] for b in batch], [b[5] for b in batch])
                for b, lon, lat in zip(batch, lons, lats, strict=True):
                    w.writerow([b[0], b[1], b[2], b[3], round(lon, 6), round(lat, 6), b[6]])
                batch.clear()

            for row in address_rows(rows):
                batch.append(row)
                if len(batch) >= 100_000:
                    flush()
            flush()
    tmp.replace(dest)
    return dest


def locality_postcodes(path: Path) -> Iterator[tuple[str, float, float]]:
    """``(postcode, lon, lat)`` for each locality in the official directory (WGS84 file)."""
    with zipfile.ZipFile(path) as z:
        member = next(n for n in z.namelist() if n.lower().endswith(".csv"))
        with z.open(member) as f:
            for r in csv.DictReader(io.TextIOWrapper(f, encoding="utf-8-sig", newline=""), delimiter=";"):
                try:
                    code, lon, lat = r["PLZ4"].strip(), float(r["E"]), float(r["N"])
                except (KeyError, TypeError, ValueError, AttributeError):
                    continue
                if re.fullmatch(r"\d{4}", code):
                    yield code, lon, lat


def postcodes() -> Iterator[tuple[str, float, float]]:
    """``(postcode, lon, lat)``: every address in the directory (the held-out ones too), then the
    localities' points for codes no address has (post office boxes, big firms)."""
    make_addresses()
    seen: set[str] = set()
    for code, lon, lat in register_postcodes(ADDRESS_POINTS, BBOX):
        seen.add(code)
        yield code, lon, lat
    for code, lon, lat in locality_postcodes(fetch(ORTSCHAFTEN)):
        if code not in seen:
            yield code, lon, lat


#: the timetable year read: the file for 2027 runs from 13 December 2026 (change it each December)
GTFS_YEAR = timetable_year()  # the timetable year the step's day is in (changes mid-December)
GTFS_CH = Source(
    key=f"transit/ch/gtfs-fp{GTFS_YEAR}.zip",
    url=f"https://data.opentransportdata.swiss/dataset/timetable-{GTFS_YEAR}-gtfs2020/permalink",
    licence="opentransportdata.swiss terms of use (free, no registration; cite opentransportdata.swiss)",
    attribution="opentransportdata.swiss, Switzerland's national timetable (GTFS)",
)
FLIX_EU = flix("eu")


def feeds() -> list[Feed]:
    """The national feed (every Swiss operator: trains, trams, buses, PostBus, boats, cable cars)
    and FlixBus."""
    return [Feed("ch-national", GTFS_CH), Feed("flix-eu", FLIX_EU, coach=True)]


# Homes (docs/DATA-SOURCES.md, "Switzerland"). Flatfox's public API on our map (rent, and the few
# homes it has for sale), and its search page in a link: it takes a box, not a polygon.
FLATFOX_SEARCH = "https://flatfox.ch/en/search/?east={east}&north={north}&south={south}&west={west}"
PORTALS: list[str] = []
HOME_LINKS = [
    {"name": "Flatfox: homes to rent", "url": FLATFOX_SEARCH + "&offerType=RENT", "shape": "box"},
    {"name": "Flatfox: homes for sale", "url": FLATFOX_SEARCH + "&offerType=SALE", "shape": "box"},
]
LISTINGS = {"url": "https://listings.homearea.info", "channels": ["rent", "buy"], "source": "flatfox"}

ATTRIBUTION = [
    OSM_ATTRIBUTION,
    PROTOMAPS_ATTRIBUTION,
    {"text": "Income: Federal Tax Administration (ESTV), direct federal tax statistics, tax year 2022",
     "url": zones_ch.ESTV_PAGE},
    {"text": "Commune boundaries, addresses and postcodes: ©swisstopo", "url": SWISSTOPO_TERMS},
    {"text": "Timetables: opentransportdata.swiss; FlixBus", "url": "https://opentransportdata.swiss",
     "feeds": ["ch-national", "flix-eu"]},
    WALKABILITY_ATTRIBUTION,
]

COUNTRY = Country(
    id="ch",
    name="Switzerland",
    bbox=BBOX,
    area=AREA,
    default_view={"center": [8.23, 46.8], "zoom": 7.2},
    osm=[OSM_CH],
    profile="ch",
    # 2: the country (the home area); 4: cantons, written after a place; 6: districts; 8: communes
    admin_levels=(2, 4, 6, 8),
    show_level=4,
    home="Schweiz / Suisse / Svizzera / Svizra",  # OSM's name as written
    zones=zones_ch.build_zones,
    attribution=ATTRIBUTION,
    units="metric",
    locale="en-GB",
    postcode=PostcodeFormat(pattern=r"\d{4}", shard=2, position="before-town"),
    postcodes=postcodes,
    language="ch",
    country_names=("Switzerland", "Schweiz", "Suisse", "Svizzera", "Svizra", "CH"),
    address_points=ADDRESS_POINTS,
    feeds=feeds,
    holidays="CH",
    timezone="Europe/Zurich",
    mode_labels={"train": "Train, metro & tram"},
    portals=PORTALS,
    home_links=HOME_LINKS,
    listings=LISTINGS,
    # cut to Switzerland's own land: the ring holds bits of four neighbours with no data
    basemap_outline=("CHE", (5.9, 45.8, 10.5, 47.9)),
)
REGION = COUNTRY.region
build_zones, build_roads, build_walkability, _build_geocode, build_basemap, build_transit, build_manifest = COUNTRY.steps()


def build_geocode(out_dir: Path) -> dict:
    """The country's geocode step, with the addresses projected first (once, into the cache)."""
    make_addresses()
    return _build_geocode(out_dir)
