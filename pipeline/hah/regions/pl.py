"""Poland: the whole country as one region (2026-12-10), built in the cloud (``hah cloud``).

Sources and why: ``docs/DATA-SOURCES.md`` ("Poland") and the research,
``docs/research/2026-12-08-countries/pl.md``; what was built: ``docs/DATA.md`` "Poland" and
``docs/research/2026-12-08-countries/pl-impl.md``. Decisions marked (session) were made by the
session that added it, for the owner to check.

- Neighbourhoods (session): homearea.info's own index (``zones/pl.py``): each gmina, town or
  Warsaw district's figures from GUS's Local Data Bank (BDL), and inside the bigger towns each
  1 km square of Eurostat's 2021 census grid with its own employment rate. Poland publishes no
  small-area index (looked for again on 2026-12-10: GUS's poverty maps stop at the powiat).
- Area: the country plus 15 km, as a ring (``scripts/make_country_area.py POL --home
  14.0,49.0,24.2,54.9 --km 15``).
- Roads, places, walkability: Geofabrik's Poland extract (2.1 GB). Drive profile ``pl``:
  motorways 140, expressways 120, open roads 90, built-up 50.
- Places are written with their voivodeship (OSM level 4); powiats (6) and gminas (7) are read
  for search; the country at level 2 for ``home``.
- Addresses: the national register of address points (PRG, GUGiK; free for any use), one
  shapefile for the country (8.6 million points, EPSG:2180, Deflate64 in its zip, so ``7z`` opens
  it), projected to WGS84 once, on the builder, into ``pl/pl-addresses.csv``
  (:func:`make_addresses`). A village with no streets writes its address on the village
  ("Wierzbiec 12"): the village is then the street, as people write it. Two gminy are held out of
  the index for the search corpus, both well numbered in OpenStreetMap (2026-12-10, Overpass:
  14,003 and 4,758 numbers): Piotrków Trybunalski (1062011) and Konstantynów Łódzki (1008011).
- Addresses are read the Polish way: ``language="pl"`` (LANGUAGES in ``app/src/geocode.ts``,
  LANGUAGE_GENERIC in ``find.py``): the kind of street first and often short ("ul.", "al.",
  "pl.", "os."), the number after, a flat after a slash or "m." ("Marszałkowska 10/12": building
  10, flat 12).
- Postcodes: ``NN-NNN`` before the town ("00-001 Warszawa"), each at the middle of its addresses
  in the register.
"""

from __future__ import annotations

import csv
import os
import re
import shutil
import subprocess
from collections.abc import Iterator
from pathlib import Path

from ..address_points import AddressPoints
from ..sources import Source, cache_dir, fetch
from ..transit import Feed
from ..zones import pl as zones_pl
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

# Poland plus 15 km (48 corners; make_country_area.py POL --home 14.0,49.0,24.2,54.9 --km 15). Its
# bounds, [13.83, 48.79, 24.43, 55.05], are the region's box.
AREA = [
    [13.83, 52.94], [14.09, 53.27], [13.86, 53.89], [13.99, 54.11], [15.98, 54.49], [16.34, 54.73],
    [17.26, 54.97], [18.41, 55.05], [18.96, 54.86], [19.14, 54.58], [19.61, 54.68], [23.08, 54.59],
    [23.72, 54.28], [23.89, 53.68], [24.2, 53.21], [24.19, 52.61], [23.65, 52.37], [23.98, 52.04],
    [23.86, 51.64], [24.0, 51.35], [24.43, 50.92], [24.4, 50.5], [24.2, 50.25], [23.63, 50.02],
    [22.98, 49.49], [23.16, 48.99], [22.98, 48.79], [22.12, 48.93], [21.55, 49.19], [20.93, 49.07],
    [20.46, 49.16], [20.15, 48.96], [19.7, 48.97], [19.4, 49.26], [18.81, 49.19], [18.31, 49.68],
    [17.71, 49.77], [17.33, 50.03], [16.56, 49.88], [15.64, 50.51], [14.61, 50.69], [14.51, 50.9],
    [14.69, 51.22], [14.45, 51.41], [14.29, 51.75], [14.4, 52.04], [14.25, 52.51], [13.88, 52.71],
]
BBOX = [13.83, 48.79, 24.43, 55.05]

OSM_PL = geofabrik("europe/poland")

# ---- addresses and postcodes ---------------------------------------------------------------------
PRG_PAGE = "https://www.geoportal.gov.pl/pl/dane/panstwowy-rejestr-granic-prg/"
PRG_LICENCE = "Free for any use (Państwowy Rejestr Granic, GUGiK open data: \"dostępne bezpłatnie i do dowolnego wykorzystania\")"
#: the whole country's address points (rebuilt often; this name always holds the latest)
PRG_ADDRESSES = Source(
    key="pl/PRG_PunktyAdresowe_POLSKA.zip",
    url="https://opendata.geoportal.gov.pl/prg/adresy/PunktyAdresowe/POLSKA.zip",
    licence=PRG_LICENCE,
    attribution="Główny Urząd Geodezji i Kartografii, Państwowy Rejestr Granic: punkty adresowe",
)
PRG_LAYER = "PRG_PunktyAdresowe_POLSKA"
# Made by make_addresses() from PRG_ADDRESSES, on the builder. Columns: NUMBER, STREET, CITY,
# POSTCODE, LON, LAT, GMINA (TERYT, seven digits with the kind).
ADDRESSES = Source(
    key="pl/pl-addresses.csv",
    url=PRG_PAGE,
    licence=PRG_LICENCE,
    attribution=PRG_ADDRESSES.attribution,
    manual="Made by the build from GUGiK's file (hah.regions.pl.make_addresses): run `hah build pl --only geocode`",
)
COLUMNS = ["NUMBER", "STREET", "CITY", "POSTCODE", "LON", "LAT", "GMINA"]
#: held out of the index for the search corpus, by TERYT: Piotrków Trybunalski and Konstantynów Łódzki
HOLD_OUT = {"GMINA": frozenset({"1062011", "1008011"})}
ADDRESS_POINTS = AddressPoints(
    source=ADDRESSES, schema="csv", hold_out=HOLD_OUT,
    columns={"street": "STREET", "number": "NUMBER", "city": "CITY", "postcode": "POSTCODE", "lon": "LON", "lat": "LAT"})

_NUMBER = re.compile(r"^\s*0*(\d{1,4})\s*([a-zA-Z])?(?![a-zA-Z])")
_POSTCODE = re.compile(r"^\d{2}-\d{3}$")


def house_number(text: str) -> str | None:
    """"12", "12a": the register's building number and its letter. A number given as two
    ("10/12", "10-12": a building on two plots) is filed under its first, as people's "10/12"
    reads as building 10 (``tidyPolish``). None for no number or 0."""
    m = _NUMBER.match(text or "")
    if not m or int(m.group(1)) == 0:
        return None
    return str(int(m.group(1))) + (m.group(2) or "").lower()


def address_row(r: dict) -> list | None:
    """One register row (as ``ogr2ogr`` writes it, with ``X``/``Y`` in WGS84) as ``COLUMNS``; the
    village is the street where the address has none."""
    number = house_number(r.get("NUMER_PORZ", ""))
    town = " ".join((r.get("NAZWA_MSC") or "").split())
    street = " ".join((r.get("NAZWA_ULC") or "").split()) or town
    if number is None or not street:
        return None
    try:
        lon, lat = float(r["X"]), float(r["Y"])
    except (KeyError, TypeError, ValueError):
        return None
    code = (r.get("KOD_POCZT") or "").strip()
    return [number, street, town, code if _POSTCODE.match(code) else "", round(lon, 6), round(lat, 6),
            (r.get("TERYT_GMI") or "").strip()]


def make_addresses(force: bool = False) -> Path:
    """``pl/pl-addresses.csv`` from the register, once: the shapefile out of its zip (Deflate64:
    ``7z``, not Python's zipfile), into WGS84 with ``ogr2ogr``, then one row per numbered point."""
    dest = cache_dir() / ADDRESSES.key
    if dest.exists() and dest.stat().st_size > 0 and not force:
        return dest
    zipped = fetch(PRG_ADDRESSES)
    work = dest.parent / "prg-work"
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True)
    try:
        subprocess.run(["7z", "e", "-y", f"-o{work}", str(zipped), f"{PRG_LAYER}.*"], check=True, stdout=subprocess.DEVNULL)
        raw = work / "points.csv"
        subprocess.run(["ogr2ogr", "-f", "CSV", str(raw), str(work / f"{PRG_LAYER}.shp"), "-s_srs", "EPSG:2180",
                        "-t_srs", "EPSG:4326", "-lco", "GEOMETRY=AS_XY",
                        "-select", "NUMER_PORZ,KOD_POCZT,NAZWA_ULC,NAZWA_MSC,TERYT_GMI"], check=True)
        tmp = dest.with_name(dest.name + ".partial")
        kept = 0
        with open(raw, encoding="utf-8", newline="") as f, open(tmp, "w", encoding="utf-8", newline="") as out:
            w = csv.writer(out)
            w.writerow(COLUMNS)
            for r in csv.DictReader(f):
                row = address_row(r)
                if row:
                    w.writerow(row)
                    kept += 1
        if kept < 1_000_000:
            raise RuntimeError(f"PRG: only {kept} numbered addresses read")
        tmp.replace(dest)
    finally:
        shutil.rmtree(work, ignore_errors=True)
    return dest


def address_csv() -> Iterator[dict]:
    make_addresses()
    with open(cache_dir() / ADDRESSES.key, encoding="utf-8", newline="") as f:
        yield from csv.DictReader(f)


def postcodes() -> Iterator[tuple[str, float, float]]:
    """``(postcode, lon, lat)`` for every address in the register (the held-out ones too)."""
    make_addresses()
    return register_postcodes(ADDRESS_POINTS, BBOX)


def homes() -> Iterator[tuple[float, float, float]]:
    """Every address point as ``(lon, lat, 1)``: where the census grid's people are shared out."""
    for r in address_csv():
        yield float(r["LON"]), float(r["LAT"]), 1.0


def build_zones_pl(out_dir: Path) -> dict:
    return zones_pl.build_zones(out_dir, homes())


# ---- timetables ------------------------------------------------------------------------------------
TRANSIT_DATE = "2026-12-15"
FLIX_EU = flix("eu")


def feeds() -> list[Feed]:
    return [Feed("flix-eu", FLIX_EU, coach=True)]


# ---- homes ---------------------------------------------------------------------------------------
# Otodom, Poland's biggest portal, on our map (its own search API with each advert's point, for the
# drawn area as a polygon: ``listings/hah_listings/adapters/otodom.py``) and in links that carry the
# drawn area (``?geometry=``, an encoded polyline, as Imovirtual's: ``engine/src/portals.ts``).
PORTALS = ["otodom"]
HOME_LINKS: list[dict] = []
LISTINGS = {"url": "https://listings.homearea.info", "channels": ["rent", "buy"], "source": "otodom"}

ATTRIBUTION = [
    OSM_ATTRIBUTION,
    PROTOMAPS_ATTRIBUTION,
    {"text": "Neighbourhoods: homearea.info's own index from GUS's Local Data Bank and Eurostat's 2021 census grid "
             "(© European Union); boundaries: GUGiK (PRG)", "url": zones_pl.BDL_PAGE},
    {"text": "Addresses and postcodes: GUGiK, Państwowy Rejestr Granic (address points)", "url": PRG_PAGE},
    {"text": "Timetables: FlixBus", "url": "https://mkuran.pl/gtfs/"},
    WALKABILITY_ATTRIBUTION,
]

COUNTRY = Country(
    id="pl",
    name="Poland",
    bbox=BBOX,
    area=AREA,
    default_view={"center": [19.4, 52.0], "zoom": 6.3},
    osm=[OSM_PL],
    profile="pl",
    # 2: the country (the home area); 4: voivodeships, written after a place; 6: powiats; 7: gminas
    admin_levels=(2, 4, 6, 7),
    show_level=4,
    home="Polska",
    zones=build_zones_pl,
    attribution=ATTRIBUTION,
    units="metric",
    locale="en-GB",
    postcode=PostcodeFormat(pattern=r"\d{2}[-\s]?\d{3}", shard=2, position="before-town"),
    postcodes=postcodes,
    language="pl",
    country_names=("Poland", "Polska", "PL"),
    address_points=ADDRESS_POINTS,
    feeds=feeds,
    holidays="PL",
    timezone="Europe/Warsaw",
    mode_labels={"train": "Train, metro & tram"},
    portals=PORTALS,
    home_links=HOME_LINKS,
    listings=LISTINGS,
    # cut to Poland's own land: the ring holds strips of its neighbours with no data
    basemap_outline=("POL", (14.0, 49.0, 24.2, 54.9)),
)
REGION = COUNTRY.region
build_zones, build_roads, build_walkability, _build_geocode, build_basemap, _build_transit, build_manifest = COUNTRY.steps()


def build_geocode(out_dir: Path) -> dict:
    """The country's geocode step, with the addresses projected first (once, into the cache)."""
    make_addresses()
    return _build_geocode(out_dir)


def build_transit(out_dir: Path) -> dict | None:
    """The country's transit step, read on ``TRANSIT_DATE`` (``HAH_TRANSIT_DATE`` overrides)."""
    os.environ.setdefault("HAH_TRANSIT_DATE", TRANSIT_DATE)
    return _build_transit(out_dir)
