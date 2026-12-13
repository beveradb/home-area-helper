"""Austria: the whole country as one region (2026-12-09), built in the cloud (``hah cloud``).

Sources and why: ``docs/DATA-SOURCES.md`` ("Austria") and the research,
``docs/research/2026-12-08-countries/at.md``; what was built: ``docs/DATA.md`` "Austria" and
``docs/research/2026-12-08-countries/at-impl.md``. Decisions marked (session) were made by the
session that added it, for the owner to check.

- Neighbourhoods (session): homearea.info's own index of economic hardship per commune, Vienna by
  district, from Statistik Austria's commune table for 2024 (unemployment and education; CC BY
  4.0; ``zones/at.py``). Austria publishes no small-area index, and nothing finer is open.
- Area: the country plus 15 km, as a ring (``scripts/make_country_area.py AUT --home
  9.4,46.3,17.2,49.1 --km 15``). Geofabrik's Austria extract has little beyond the border.
- Roads, places, walkability: Geofabrik's Austria extract. Drive profile ``at``: motorways 130,
  open roads 100, built-up 50 (``AT:urban``, ``AT:rural``, ``AT:motorway``, ``AT:zone:30``).
- Places are written with their Land (OSM level 4: "St. Johann in Tirol, Tirol"); political
  districts (6) and communes (8) are read for search; the country at level 2 for ``home``.
- Addresses: the Austrian address register (BEV, "Adresse Relationale Tabellen", the extract of
  October 2026; 2.5 million addresses, free with the credit "© Österreichisches Adressregister").
  Its coordinates are in three Gauss-Krüger zones, named on each row (EPSG 31254, 31255, 31256):
  projected to WGS84 once, on the builder, into ``at/at-addresses.csv`` (:func:`make_addresses`).
  The register writes a rural address on its locality ("Obertiefenbach 9"): the locality is then
  the street, as people write it. Addresses given only by their plot number ("GNR 1512") are left
  out. Two communes are held out of the index for the search corpus, both well numbered in
  OpenStreetMap (2026-12-09: Dornbirn 11,791 OSM numbers against 11,904 in the register): Dornbirn
  (80301, Vorarlberg) and Baden (30604, Lower Austria).
- Addresses are read the Austrian way: ``language="at"`` (LANGUAGES in ``app/src/geocode.ts``,
  LANGUAGE_GENERIC in ``find.py``): the number after the street, streets as one word ("Gasse",
  "Straße", "Zeile", "Kai", "Lände", "Gürtel"), and a flat's parts after the number left out
  ("Neubaugasse 12/3/14", "Top 5", "Stiege 2").
- Postcodes: four digits before the town ("1070 Wien"), each at the middle of its addresses in the
  register.
- Timetables (since 2026-12-10): the Mobilitätsverbünde Österreich's data platform
  (data.mobilitaetsverbuende.at): every Verbund's GTFS (data sets 52 to 58, 66 and 69: every bus,
  tram and train in the country), read with Andrew's account (``MOBILITAETSVERBUENDE_EMAIL``,
  ``MOBILITAETSVERBUENDE_PASSWORD``) on Tuesday 2027-01-12 (``MVO_TRANSIT_DATE``), plus FlixBus's
  European feed as coaches. Without the account the build falls back to what is open without a
  login: Wiener Linien and Wiener Lokalbahnen (daily file, CC BY 4.0) and ÖBB's timetable of 2026
  (every train), both ending on 12 December 2026, so that fallback is pinned to Thursday
  2026-12-10 (``TRANSIT_DATE``; after 13 December, change ``OEBB_YEAR`` and the date).
- Homes: willhaben on the map (its search page, sorted by distance from the drawn area's middle,
  cut to the area: ``listings/hah_listings/adapters/willhaben.py``), and willhaben's own search,
  nearest the area's middle first, in links.
"""

from __future__ import annotations

import csv
import io
import os
import zipfile
from collections.abc import Iterator
from pathlib import Path

from ..address_points import AddressPoints
from ..sources import Source, cache_dir, fetch
from ..transit import Feed, timetable_year
from ..zones import at as zones_at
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

# Austria plus 15 km (43 corners; make_country_area.py AUT --home 9.4,46.3,17.2,49.1 --km 15). Its
# bounds, [9.29, 46.18, 17.42, 49.21], are the region's box.
AREA = [
    [9.29, 47.16], [9.31, 47.64], [9.69, 47.78], [10.17, 47.66], [10.49, 47.78], [10.93, 47.73],
    [11.11, 47.62], [12.19, 47.93], [12.62, 47.88], [12.47, 48.07], [12.51, 48.22], [12.72, 48.37],
    [13.17, 48.5], [13.28, 48.73], [13.52, 48.79], [13.78, 48.97], [14.26, 48.78], [14.54, 48.84],
    [14.77, 49.13], [14.95, 49.21], [15.89, 49.07], [16.14, 48.95], [16.56, 49.01], [17.03, 48.89],
    [17.21, 48.64], [17.16, 48.42], [17.42, 48.02], [17.3, 47.6], [16.95, 47.48], [16.74, 47.25],
    [16.71, 46.88], [16.34, 46.76], [16.19, 46.51], [15.13, 46.44], [14.57, 46.18], [12.46, 46.46],
    [12.2, 46.55], [11.9, 46.8], [11.3, 46.78], [11.01, 46.57], [10.32, 46.69], [10.03, 46.65],
    [9.41, 46.9],
]
BBOX = [9.29, 46.18, 17.42, 49.21]

OSM_AT = geofabrik("europe/austria")

# ---- addresses and postcodes ---------------------------------------------------------------------
BEV_PAGE = "https://www.bev.gv.at/Services/Downloads/Produktbezogene-Downloads/Unentgeltliche-Produkte/Adressregister.html"
#: the register's current extract (April and October each year; this name always holds the latest)
ADRESSREGISTER = Source(
    key="at/Adresse_Relationale_Tabellen_Stichtagsdaten.zip",
    url="https://data.bev.gv.at/download/Adressregister/Adresse_Relationale_Tabellen_Stichtagsdaten.zip",
    licence="Free use, every release must credit \"© Österreichisches Adressregister\" with the record date (CC BY 4.0 on data.gv.at)",
    attribution="© Österreichisches Adressregister, data of the record date 01.10.2026",
)
# Made by make_addresses() from ADRESSREGISTER, on the builder. Columns: NUMBER, STREET, CITY,
# POSTCODE, LON, LAT, COMMUNE.
ADDRESSES = Source(
    key="at/at-addresses.csv",
    url=BEV_PAGE,
    licence=ADRESSREGISTER.licence,
    attribution=ADRESSREGISTER.attribution,
    manual="Made by the build from BEV's file (hah.regions.at.make_addresses): run `hah build at --only geocode`",
)
COLUMNS = ["NUMBER", "STREET", "CITY", "POSTCODE", "LON", "LAT", "COMMUNE"]
#: held out of the index for the search corpus, by commune code: Dornbirn (Vorarlberg) and Baden (Lower Austria)
HOLD_OUT = {"COMMUNE": frozenset({"80301", "30604"})}
ADDRESS_POINTS = AddressPoints(
    source=ADDRESSES, schema="csv", hold_out=HOLD_OUT,
    columns={"street": "STREET", "number": "NUMBER", "city": "CITY", "postcode": "POSTCODE", "lon": "LON", "lat": "LAT"})
#: the register's coordinate systems, named on each row: MGI / Austria GK West, Central, East
ZONES_EPSG = ("31254", "31255", "31256")


def house_number(r: dict) -> str | None:
    """"12", "12a": the register's first number and its letter. None for a plot-number address
    ("GNR 1512") or a row with no number. A range ("16-18") is filed under its first number."""
    if (r.get("GNRADRESSE") or "").strip() == "1":
        return None
    n = (r.get("HAUSNRZAHL1") or "").strip()
    if not n.isdigit() or int(n) == 0:
        return None
    letter = (r.get("HAUSNRBUCHSTABE1") or "").strip().lower()
    return str(int(n)) + (letter if len(letter) == 1 and letter.isalpha() else "")


def _table(z: zipfile.ZipFile, name: str) -> Iterator[dict]:
    member = next(n for n in z.namelist() if Path(n).name.upper() == name.upper())
    with z.open(member) as f:
        yield from csv.DictReader(io.TextIOWrapper(f, encoding="utf-8-sig", newline=""), delimiter=";")


def address_rows(addresses: Iterator[dict], streets: dict[tuple[str, str], str],
                 communes: dict[str, str]) -> Iterator[list]:
    """The register's numbered addresses as ``COLUMNS``, the coordinates still in their own zone
    (the row's EPSG last, for the caller to project)."""
    for r in addresses:
        number = house_number(r)
        if number is None:
            continue
        gkz = (r.get("GKZ") or "").strip()
        street = streets.get((gkz, (r.get("SKZ") or "").strip()))
        epsg = (r.get("EPSG") or "").strip()
        if not street or epsg not in ZONES_EPSG:
            continue
        try:
            e, n = float(r["RW"]), float(r["HW"])
        except (KeyError, TypeError, ValueError):
            continue
        yield [number, street, communes.get(gkz, ""), (r.get("PLZ") or "").strip(), e, n, gkz, epsg]


def make_addresses(force: bool = False) -> Path:
    """``at/at-addresses.csv`` from the register: numbered addresses in WGS84 (pyproj, each row
    from its own zone), once."""
    from pyproj import Transformer

    dest = cache_dir() / ADDRESSES.key
    if dest.exists() and dest.stat().st_size > 0 and not force:
        return dest
    to_wgs = {epsg: Transformer.from_crs(f"EPSG:{epsg}", "EPSG:4326", always_xy=True) for epsg in ZONES_EPSG}
    tmp = dest.with_name(dest.name + ".partial")
    dest.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(fetch(ADRESSREGISTER)) as z, open(tmp, "w", encoding="utf-8", newline="") as out:
        streets = {((s.get("GKZ") or "").strip(), (s.get("SKZ") or "").strip()): (s.get("STRASSENNAME") or "").strip()
                   for s in _table(z, "STRASSE.csv")}
        communes = {(g.get("GKZ") or "").strip(): (g.get("GEMEINDENAME") or "").strip() for g in _table(z, "GEMEINDE.csv")}
        w = csv.writer(out)
        w.writerow(COLUMNS)
        batches: dict[str, list[list]] = {epsg: [] for epsg in ZONES_EPSG}

        def flush(epsg: str) -> None:
            batch = batches[epsg]
            if not batch:
                return
            lons, lats = to_wgs[epsg].transform([b[4] for b in batch], [b[5] for b in batch])
            for b, lon, lat in zip(batch, lons, lats, strict=True):
                w.writerow([b[0], b[1], b[2], b[3], round(lon, 6), round(lat, 6), b[6]])
            batch.clear()

        for row in address_rows(_table(z, "ADRESSE.csv"), streets, communes):
            batches[row[7]].append(row)
            if len(batches[row[7]]) >= 100_000:
                flush(row[7])
        for epsg in ZONES_EPSG:
            flush(epsg)
    tmp.replace(dest)
    return dest


def postcodes() -> Iterator[tuple[str, float, float]]:
    """``(postcode, lon, lat)`` for every address in the register (the held-out ones too)."""
    make_addresses()
    return register_postcodes(ADDRESS_POINTS, BBOX)


# ---- timetables ------------------------------------------------------------------------------------
#: ÖBB publishes one file a timetable year; 2026's ends on 12 December 2026 (2027's was not out on 2026-12-09)
OEBB_YEAR = timetable_year()  # ÖBB names each December's file for the coming year
#: the day read, inside every feed (ÖBB's ends two days later): a Thursday, not a holiday
TRANSIT_DATE = "2026-12-10"
WIENER_LINIEN = Source(
    key="transit/at/wienerlinien.zip",
    url="https://www.wienerlinien.at/ogd_realtime/doku/ogd/gtfs/gtfs.zip",
    licence="CC BY 4.0 (Stadt Wien open government data)",
    attribution="Wiener Linien and Wiener Lokalbahnen timetables (Stadt Wien, data.gv.at)",
)
OEBB = Source(
    key=f"transit/at/oebb-{OEBB_YEAR}.zip",
    url=f"https://static.oebb.at/open-data/soll-fahrplan-gtfs/GTFS_Fahrplan_{OEBB_YEAR}.zip",
    licence="CC BY 4.0 (ÖBB-Personenverkehr AG, data.oebb.at)",
    attribution=f"ÖBB timetable {OEBB_YEAR} (GTFS, data.oebb.at)",
)
FLIX_EU = flix("eu")


# The Mobilitätsverbünde Österreich's data platform: every Verbund's GTFS, free under its licence,
# but only with an account (its sign-up has a reCAPTCHA, so a person makes it once) and the licence
# accepted in its web page. With ``MOBILITAETSVERBUENDE_EMAIL`` and ``MOBILITAETSVERBUENDE_PASSWORD`` in the environment (``hah cloud
# secrets push MOBILITAETSVERBUENDE_EMAIL MOBILITAETSVERBUENDE_PASSWORD``), the build logs in (Keycloak's password grant) and reads
# these instead of the keyless files: every bus, tram and train in the country.
MVO_API = "https://data.mobilitaetsverbuende.at/api/public/v1"
MVO_TOKEN = "https://user.mobilitaetsverbuende.at/auth/realms/dbp-public/protocol/openid-connect/token"
MVO_CLIENT = "dbp-public-ui"
MVO_TERMS = "https://mobilitaetsverbuende.atlassian.net/wiki/spaces/DBP/pages/185237505/Terms+of+Use"
#: the platform's timetable year read (from the second Sunday of December), and a Tuesday in it
MVO_YEAR = timetable_year()
MVO_TRANSIT_DATE = "2027-01-12"
#: data set id -> our feed id (the platform's list: /data-sets?tagFilterModeInclusive=true, 2026-12-09)
MVO_DATASETS = {
    "52": "vor",  # Verkehrsverbund Ost-Region: Vienna (Wiener Linien), Lower Austria, Burgenland
    "53": "steiermark",  # Verbund Linie: Graz
    "54": "salzburg",
    "55": "kaernten",
    "56": "ooevv",  # Upper Austria
    "57": "vvt",  # Tirol: Innsbruck
    "58": "vmobil",  # Vorarlberg
    "69": "linzag",  # Linz AG's buses and trams
    "66": "rail",  # every train in Austria, current
}


def mvo_account() -> tuple[str, str] | None:
    email, password = os.environ.get("MOBILITAETSVERBUENDE_EMAIL", "").strip(), os.environ.get("MOBILITAETSVERBUENDE_PASSWORD", "")
    return (email, password) if email and password else None


def mvo_source(dataset: str, year: int = MVO_YEAR) -> Source:
    return Source(key=f"transit/at/mvo-{dataset}-{year}.zip", url=f"{MVO_API}/data-sets/{dataset}/{year}/file",
                  licence="Datenlizenz Mobilitätsverbünde Österreich (free use; credit the source)",
                  attribution="Data source: Mobilitätsverbünde Österreich OG - data.mobilitaetsverbuende.at")


def mvo_download(account: tuple[str, str], *, post=None, get=None, year: int = MVO_YEAR) -> list[Path]:
    """Each Verbund's file for ``year`` into the cache (once), logged in with ``account``."""
    import requests

    from ..sources import USER_AGENT

    post = post or (lambda url, data: requests.post(url, data=data, timeout=60, headers={"User-Agent": USER_AGENT}))
    get = get or (lambda url, headers: requests.get(url, headers=headers, timeout=900, stream=True))
    wanted = [(ds, cache_dir() / mvo_source(ds, year).key) for ds in MVO_DATASETS]
    if all(p.exists() and p.stat().st_size > 0 for _, p in wanted):
        return [p for _, p in wanted]
    def login() -> dict:
        # a token lasts five minutes (expires_in 300): one login per file, or a big file runs the next one out
        r = post(MVO_TOKEN, {"client_id": MVO_CLIENT, "grant_type": "password", "username": account[0], "password": account[1]})
        if getattr(r, "status_code", 200) != 200:
            raise RuntimeError(f"data.mobilitaetsverbuende.at refused the login (HTTP {r.status_code}): check MOBILITAETSVERBUENDE_EMAIL and MOBILITAETSVERBUENDE_PASSWORD")
        return {"Authorization": f"Bearer {r.json()['access_token']}", "Accept": "application/zip", "User-Agent": USER_AGENT}

    for ds, dest in wanted:
        if dest.exists() and dest.stat().st_size > 0:
            continue
        resp = get(mvo_source(ds, year).url, login())
        if resp.status_code in (401, 403, 451):
            raise RuntimeError(f"data set {ds}: HTTP {resp.status_code}: accept the data licence once in the platform's web page "
                               "(data.mobilitaetsverbuende.at, signed in)")
        if resp.status_code != 200:
            raise RuntimeError(f"data set {ds}: HTTP {resp.status_code}")
        dest.parent.mkdir(parents=True, exist_ok=True)
        tmp = dest.with_name(dest.name + ".partial")
        with open(tmp, "wb") as f:
            for chunk in resp.iter_content(1 << 20):
                f.write(chunk)
        if tmp.read_bytes()[:2] != b"PK":
            tmp.unlink()
            raise RuntimeError(f"data set {ds}: the answer is not a zip")
        tmp.replace(dest)
    return [p for _, p in wanted]


def feeds() -> list[Feed]:
    """With an account on the Verbünde's platform, every Verbund's file and Austria's trains;
    without, Vienna's city network and ÖBB's trains (keyless). FlixBus either way."""
    if mvo_account():
        return [*(Feed(f"mvo-{name}", mvo_source(ds)) for ds, name in MVO_DATASETS.items()), Feed("flix-eu", FLIX_EU, coach=True)]
    return [Feed("wienerlinien", WIENER_LINIEN), Feed("oebb", OEBB), Feed("flix-eu", FLIX_EU, coach=True)]


# ---- homes ---------------------------------------------------------------------------------------
# willhaben, Austria's biggest marketplace, on our map (the listings service) and in links: its
# search takes no area, but sorts the whole country by distance from a point ("in der Nähe"), so the
# link opens with the homes nearest the drawn area's middle first.
WILLHABEN = "https://www.willhaben.at/iad/immobilien/"
HOME_LINKS = [
    {"name": "willhaben: flats to rent, nearest first",
     "url": WILLHABEN + "mietwohnungen/mietwohnung-angebote?sort=2&lat={lat}&lon={lon}", "shape": "circle"},
    {"name": "willhaben: flats for sale, nearest first",
     "url": WILLHABEN + "eigentumswohnung/eigentumswohnung-angebote?sort=2&lat={lat}&lon={lon}", "shape": "circle"},
    {"name": "willhaben: houses for sale, nearest first",
     "url": WILLHABEN + "haus-kaufen/haus-angebote?sort=2&lat={lat}&lon={lon}", "shape": "circle"},
]
PORTALS: list[str] = []
LISTINGS = {"url": "https://listings.homearea.info", "channels": ["rent", "buy"], "source": "willhaben"}

ATTRIBUTION = [
    OSM_ATTRIBUTION,
    PROTOMAPS_ATTRIBUTION,
    {"text": "Unemployment, education and commune boundaries: Statistik Austria (CC BY 4.0)", "url": zones_at.OGD_PAGE},
    {"text": "Addresses and postcodes: © Österreichisches Adressregister, record date 01.10.2026", "url": BEV_PAGE},
    {"text": "Timetables: Mobilitätsverbünde Österreich OG (data.mobilitaetsverbuende.at); FlixBus", "url": MVO_TERMS}
    if mvo_account() else {"text": "Timetables: Wiener Linien (Stadt Wien), ÖBB; FlixBus", "url": "https://data.oebb.at"},
    WALKABILITY_ATTRIBUTION,
]

COUNTRY = Country(
    id="at",
    name="Austria",
    bbox=BBOX,
    area=AREA,
    default_view={"center": [13.33, 47.6], "zoom": 7.0},
    osm=[OSM_AT],
    profile="at",
    # 2: the country (the home area); 4: Länder, written after a place; 6: districts; 8: communes
    admin_levels=(2, 4, 6, 8),
    show_level=4,
    home="Österreich",
    zones=zones_at.build_zones,
    attribution=ATTRIBUTION,
    units="metric",
    locale="en-GB",
    postcode=PostcodeFormat(pattern=r"\d{4}", shard=2, position="before-town"),
    postcodes=postcodes,
    language="at",
    country_names=("Austria", "Österreich", "Oesterreich", "AT"),
    address_points=ADDRESS_POINTS,
    feeds=feeds,
    holidays="AT",
    timezone="Europe/Vienna",
    mode_labels={"train": "Train, metro & tram"},
    portals=PORTALS,
    home_links=HOME_LINKS,
    listings=LISTINGS,
    # cut to Austria's own land: the ring holds bits of its neighbours with no data
    basemap_outline=("AUT", (9.4, 46.3, 17.2, 49.1)),
)
REGION = COUNTRY.region
build_zones, build_roads, build_walkability, _build_geocode, build_basemap, _build_transit, build_manifest = COUNTRY.steps()


def build_geocode(out_dir: Path) -> dict:
    """The country's geocode step, with the addresses projected first (once, into the cache)."""
    make_addresses()
    return _build_geocode(out_dir)


def build_transit(out_dir: Path) -> dict:
    """The country's transit step: the Verbünde's files on ``MVO_TRANSIT_DATE`` with an account,
    else the keyless ones on ``TRANSIT_DATE``; ``HAH_TRANSIT_DATE`` overrides either."""
    account = mvo_account()
    if account:
        mvo_download(account)
    from ..transit import pin_service_date

    pin_service_date(MVO_TRANSIT_DATE if account else TRANSIT_DATE)  # until three weeks after; then the step chooses
    return _build_transit(out_dir)
