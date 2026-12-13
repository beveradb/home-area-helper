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

_NUMBER = re.compile(r"^\s*0*(\d{1,4})(?!\d)\s*([a-zA-Z])?(?![a-zA-Z])")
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
#: the day read: a Tuesday after the national rail timetable's change (Sunday 2026-12-13), inside
#: every feed below but WKD's (which ends on 12-12: read on its last Tuesday). The rail and Warsaw
#: files end in early January, so after that rebuild with a new date.
TRANSIT_DATE = "2026-12-15"
MKURAN = "https://mkuran.pl/gtfs/"
MKURAN_PAGE = "https://mkuran.pl/gtfs/"
CC0 = "CC0 1.0"
#: id -> (url, licence as stated (where read), credit, refresh): checked 2026-12-10, each feed's
#: service on 2026-12-15 counted (docs/research/2026-12-08-countries/pl-impl.md). A rolling file
#: (a week or two ahead) is downloaded again when its copy is over a week old.
FEEDS: dict[str, tuple[str, str, str, bool]] = {
    # every train: PolRegio, PKP Intercity, Koleje Mazowieckie, SKM Trójmiasto and Warszawa, Koleje
    # Śląskie, Dolnośląskie, Wielkopolskie, Małopolskie, ŁKA, Arriva, RegioJet, Leo Express (from PKP PLK)
    "rail": (MKURAN + "polish_trains.zip", "PKP PLK and Koleje Mazowieckie public-sector data terms (mkuran.pl)",
             "Trains: PKP PLK, Koleje Mazowieckie, via mkuran.pl", True),
    "wkd": (MKURAN + "wkd.zip", "CC0 (mkuran.pl)", "WKD, via mkuran.pl", True),
    # Warsaw's buses, trams, metro (as frequencies) and SKM
    "warsaw": (MKURAN + "warsaw.zip", "ZTM Warszawa public-sector data terms; shapes ODbL (mkuran.pl)",
               "Warsaw: ZTM Warszawa, via mkuran.pl", True),
    # the Upper Silesian metropolis: Katowice, Chorzów, Bytom, Sosnowiec, Gliwice...
    "gzm": (MKURAN + "gzm.zip", "CC BY 4.0, credit ZTM (GZM) and M. Kuranowski (mkuran.pl)", "GZM: ZTM, M. Kuranowski", True),
    "krakow-bus": ("https://gtfs.ztp.krakow.pl/GTFS_KRK_A.zip", "CC BY 4.0 (ZTP w Krakowie, its page)", "Kraków: ZTP w Krakowie", True),
    "krakow-tram": ("https://gtfs.ztp.krakow.pl/GTFS_KRK_T.zip", "CC BY 4.0 (ZTP w Krakowie, its page)", "Kraków: ZTP w Krakowie", True),
    "krakow-mobilis": ("https://gtfs.ztp.krakow.pl/GTFS_KRK_M.zip", "CC BY 4.0 (ZTP w Krakowie, its page)", "Kraków: ZTP w Krakowie", True),
    "lodz": ("https://otwarte.miasto.lodz.pl/wp-content/uploads/2025/06/GTFS.zip", "No licence named (ZDiT Łódź open data portal)",
             "Łódź: ZDiT Łódź", True),
    # Wrocław's own portal (open-data.cui.wroclaw.pl) gives each weekly file a new address: ODT's mirror of it
    "wroclaw": ("https://data.odt.org.pl/gtfs/wroclaw-gtfs.zip", "CC0 1.0 (Wrocław CUI's metadata), mirrored by ODT",
                "Wrocław: MPK Wrocław (CUI), via ODT", True),
    "poznan": ("https://www.ztm.poznan.pl/pl/dla-deweloperow/getGTFSFile", "No licence named (ZTM Poznań, its developers' page)",
               "Poznań: ZTM Poznań", True),
    "gdansk": ("https://ckan.multimediagdansk.pl/dataset/c24aa637-3619-4dc2-a171-a23eec8f2172/resource/30e783e4-2bec-4a7d-bb22-ee3e3b26ca96/download/gtfsgoogle.zip",
               "CC BY (Gdańsk open data, CKAN)", "Gdańsk: ZTM w Gdańsku", True),
    "gdynia": ("http://api.zdiz.gdynia.pl/pt/gtfs.zip", "CC BY (otwartedane.gdynia.pl)", "Gdynia: ZKM w Gdyni", True),
    "szczecin": ("https://www.zditm.szczecin.pl/storage/gtfs/gtfs.zip", "CC0 1.0 (ZDiTM Szczecin, its page)", "Szczecin: ZDiTM", True),
    "bialystok": ("https://komunikacja.bialystok.pl/cms/File/download/gtfs/google_transit.zip", "No licence found (BKM Białystok)",
                  "Białystok: BKM", True),
    **{c: (MKURAN + f"{f}.zip", CC0 + " (mkuran.pl)", f"{n}, via mkuran.pl", True) for c, f, n in [
        ("lublin", "lublin", "Lublin: ZTM Lublin"), ("bydgoszcz", "bydgoszcz", "Bydgoszcz: ZDMiKP"), ("radom", "radom", "Radom: MZDiK"),
        ("torun", "torun", "Toruń: MZK"), ("elblag", "elblag", "Elbląg: ZKM"), ("elk", "elk", "Ełk: MZK"),
        ("wejherowo", "wejherowo", "Wejherowo: MZK"), ("gorzow", "gorzow_wlkp", "Gorzów Wielkopolski: MZK")]},
    "kielce": (MKURAN + "kielce.zip", "Kielce city's public-sector data terms (mkuran.pl)", "Kielce: ZTM Kielce, via mkuran.pl", True),
    "rzeszow": (MKURAN + "rzeszow.zip", "Rzeszów city's terms, with its attribution (mkuran.pl)", "Rzeszów: ZTM w Rzeszowie, via mkuran.pl", True),
    "czestochowa": ("https://data.odt.org.pl/gtfs/czestochowa-gtfs.zip", "No licence found (MPK Częstochowa), mirrored by ODT",
                    "Częstochowa: MPK, via ODT", True),
    "zielona-gora": ("https://data.odt.org.pl/gtfs/zielona-gora-gtfs.zip", "No licence found (MZK Zielona Góra), mirrored by ODT",
                     "Zielona Góra: MZK, via ODT", True),
    "rybnik": ("https://km.rybnik.pl/download/attachment/643/gtfs-kmr.zip", "No licence found (Komunikacja Miejska Rybnik)",
               "Rybnik: KM Rybnik", True),
    "walbrzych": ("https://gtfs.walbrzych.eu/GTFS/ST/GTFS.zip", "No licence found (Wałbrzych)", "Wałbrzych: Gmina Wałbrzych", True),
    "kalisz": ("https://gtfs.kasznia.net/static/kalisz.zip", "CC BY 4.0 (kasznia.net, a cleaned copy of Kalisz's file)",
               "Kalisz: KLA, via kasznia.net", True),
    # zbiorkom.live's open copies of cities that publish none of their own (its terms need JavaScript to read: not found)
    **{f"zb-{c}": (f"https://api.zbiorkom.live/api6-open/{c}/gtfs/default", "No licence found (zbiorkom.live, community)",
                   f"{n}, via zbiorkom.live", True) for c, n in [
        ("olsztyn", "Olsztyn"), ("opole", "Opole"), ("tarnow", "Tarnów"), ("plock", "Płock"), ("legnica", "Legnica"),
        ("koszalin", "Koszalin")]},
}
#: read on the nearest same weekday inside their own dates (WKD's file ends on 12-12, before the new timetable)
SAME_WEEKDAY = frozenset({"wkd"})
FLIX_EU = flix("eu")


def feed_source(fid: str) -> Source:
    url, licence, credit, _ = FEEDS[fid]
    return Source(key=f"transit/pl/{fid}.zip", url=url, licence=licence, attribution=credit)


def feeds() -> list[Feed]:
    """Every train (one community file), the city networks that publish a timetable, and FlixBus."""
    return [*(Feed(fid, feed_source(fid), same_weekday=fid in SAME_WEEKDAY, max_age_days=7 if FEEDS[fid][3] else None)
              for fid in FEEDS),
            Feed("flix-eu", FLIX_EU, coach=True)]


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
    {"text": "Timetables: PKP PLK and the cities' transport authorities (ZTM Warszawa, ZTM GZM, ZTP Kraków, ZDiT Łódź, "
             "MPK Wrocław, ZTM Poznań, ZTM Gdańsk, ZKM Gdynia, ZDiTM Szczecin and more), many via mkuran.pl, ODT, "
             "kasznia.net and zbiorkom.live; FlixBus", "url": MKURAN_PAGE},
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
    from ..transit import pin_service_date

    pin_service_date(TRANSIT_DATE)  # until three weeks after it; then the step chooses
    return _build_transit(out_dir)
