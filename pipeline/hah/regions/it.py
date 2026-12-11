"""Italy: the whole country as one region (2026-12-10), built in the cloud (``hah cloud``).

Sources and why: ``docs/DATA-SOURCES.md`` ("Italy") and the research,
``docs/research/2026-12-08-countries/it.md``; what was built: ``docs/DATA.md`` "Italy" and
``docs/research/2026-12-08-countries/it-impl.md``. Decisions marked (session) were made by the
session that added it, for the owner to check.

- Neighbourhoods (session): homearea.info's own index of economic hardship per small area, from
  ISTAT's census sections of 2021 (education and employment, standardised for age), sections
  merged into areas of at least 1,500 people; and MEF's income per commune (``zones/it.py``).
  Italy publishes no national small-area index.
- Area: the country plus 15 km, one ring round the mainland, Sicily, Sardinia and the small
  islands (``scripts/make_country_area.py ITA --home 6.6,35.4,18.6,47.1 --km 15``: a hull, since
  the islands are many; the sea and Corsica in it hold no data). San Marino and the Vatican are in
  Geofabrik's extract and so in the region, without neighbourhood figures.
- Roads, places, walkability: Geofabrik's Italy extract. Drive profile ``it``: autostrade 130,
  main dual carriageways 110, open roads 90, built-up 50.
- Places are written with their province (OSM level 6: "Rho, Milano"); regions (4) and communes
  (8) are read for search; the country at level 2 for ``home``.
- Addresses: ANNCSU, the national archive of house numbers and streets (Agenzia delle Entrate and
  ISTAT, CC BY 4.0), the national file of the month: 27.4 million numbers, three quarters with
  coordinates (the rest are left out). Street names come in capitals without accents ("VIA SAN
  NICOLO'"): written in Italian title case with the accent put back ("Via San Nicolò"); OpenStreetMap's
  spelling wins wherever it has the street (``find.group_streets``). The commune's Italian name is
  the town (ISTAT's list of communes). Florence's and Genoa's red numbers keep their "r" ("12r").
  Two communes are held out of the index for the search corpus (``HOLD_OUT``).
- Addresses are read the Italian way: ``language="it"``: the number after the street ("Via Roma
  12"), the kinds of street first, "n."/"civico"/"snc" dropped, the province's two letters after the
  town ("20121 Milano MI") (``tidyItalian`` in ``app/src/geocode.ts``).
- Postcodes (CAP): five digits before the town. ANNCSU has none, and Poste Italiane's are not open:
  each code at the middle of OpenStreetMap's addresses that carry it, else GeoNames' point
  (``postcodes``).
- Timetables (session): no national feed is open (the NAP needs a login). Trenitalia's national
  file (every Trenitalia train, from the NAP's NeTEx, by BusOne), Italo, Trenord, the cities'
  own networks and regional buses from the Mobility Database's mirrors, BusOne's files for the
  networks the Mobility Database lacks (Bologna's TPER, Catania's AMTS, Verona, Brescia, Messina…),
  Palermo's AMAT from the city's open data, and FlixBus's European feed as coaches. Duplicates are
  left out (``SKIP_IDS``). The day is pinned to Thursday 2026-12-10 (``TRANSIT_DATE``): Trenitalia's
  file for the timetable from 13 December is provisional.
- Homes: Subito on the map (``listings/hah_listings/adapters/subito.py``), Idealista's search with
  the drawn area in links, Subito's radius search in links.
"""

from __future__ import annotations

import csv
import datetime as dt
import io
import os
import re
import zipfile
from collections import defaultdict
from collections.abc import Iterator
from pathlib import Path

from ..address_points import AddressPoints
from ..sources import Source, cache_dir, fetch
from ..transit import FEED_MAX_AGE_DAYS, Feed
from ..zones import it as zones_it
from .country import (
    OSM_ATTRIBUTION,
    PROTOMAPS_ATTRIBUTION,
    WALKABILITY_ATTRIBUTION,
    Country,
    PostcodeFormat,
    flix,
    geofabrik,
    geonames_postcodes,
    mobility_feeds,
    read_geonames_postcodes,
)

# Italy plus 15 km (18 corners; make_country_area.py ITA --home 6.6,35.4,18.6,47.1 --km 15). Its
# bounds, [6.39, 35.33, 18.71, 47.25], are the region's box.
AREA = [
    [12.61, 35.33], [12.4, 35.39], [8.26, 38.85], [8.04, 39.08], [6.39, 45.08], [6.57, 45.84],
    [6.67, 45.96], [8.27, 46.6], [10.41, 47.03], [12.14, 47.25], [12.3, 47.23], [13.82, 46.66],
    [13.9, 46.6], [18.71, 40.2], [18.71, 40.05], [18.54, 39.7], [15.27, 36.55], [12.72, 35.35],
]
BBOX = [6.39, 35.33, 18.71, 47.25]

OSM_IT = geofabrik("europe/italy")

# ---- addresses -------------------------------------------------------------------------------------
ANNCSU_PAGE = "https://www.anncsu.gov.it/it/consultazione-dellarchivio/open-data/"
ANNCSU = Source(
    key="it/anncsu/INDIR_ITA.zip",
    url="https://anncsu.open.agenziaentrate.gov.it/age-inspire/opendata/anncsu/getds.php?INDIR_ITA",
    licence="CC BY 4.0 (Agenzia delle Entrate and ISTAT, as listed on dati.gov.it)",
    attribution="ANNCSU, Archivio Nazionale dei Numeri Civici delle Strade Urbane (Agenzia delle Entrate, ISTAT)",
)
COMUNI = Source(
    key="it/istat/Elenco-comuni-italiani.csv",
    url="https://www.istat.it/storage/codici-unita-amministrative/Elenco-comuni-italiani.csv",
    licence="CC BY 4.0 (ISTAT)",
    attribution="ISTAT, Elenco dei comuni italiani",
)
# Made by make_addresses() from ANNCSU, on the builder. Columns: NUMBER, STREET, CITY, LON, LAT, COMMUNE.
ADDRESSES = Source(
    key="it/it-addresses.csv",
    url=ANNCSU_PAGE,
    licence=ANNCSU.licence,
    attribution=ANNCSU.attribution,
    manual="Made by the build from ANNCSU's file (hah.regions.it.make_addresses): run `hah build it --only geocode`",
)
COLUMNS = ["NUMBER", "STREET", "CITY", "LON", "LAT", "COMMUNE"]
#: held out of the index for the search corpus, by ISTAT commune code (six digits): Verona and Bergamo,
#: two of the best-numbered cities in OpenStreetMap (2026-12-10, scripts/it_osm_address_coverage.py:
#: 97% and 93% of ANNCSU's numbers found within 60 m in OSM; Rome 13%, Naples 4%, Milan 62%)
HOLD_OUT = {"COMMUNE": frozenset({"023091", "016024"})}
ADDRESS_POINTS = AddressPoints(
    source=ADDRESSES, schema="csv", hold_out=HOLD_OUT,
    columns={"street": "STREET", "number": "NUMBER", "city": "CITY", "lon": "LON", "lat": "LAT"})

#: words written small inside a name (articles and prepositions, and their elided forms before an apostrophe)
SMALL = frozenset("di da del dello della dei degli delle dal dallo dalla dai dagli dalle in nel nello nella nei negli nelle "
                  "e ed al allo alla ai agli alle a ad su sul sullo sulla sui sugli sulle per tra fra con lo la il le gli".split())
ELIDED = frozenset("d dell all dall nell sull l un"
                   .split())
ROMAN = re.compile(r"^(?=[IVXLC])M{0,3}(C[MD]|D?C{0,3})(X[CL]|L?X{0,3})(I[XV]|V?I{0,3})$")
ACCENT = {"A": "à", "E": "è", "I": "ì", "O": "ò", "U": "ù"}


def _cap(w: str) -> str:
    return "-".join(p[:1].upper() + p[1:].lower() for p in w.split("-"))


def _word(w: str, first: bool) -> str:
    # a vowel then an apostrophe at the end is the accent written in capitals ("NICOLO'", "CITTA'")
    if len(w) > 2 and w[-1] in "'’" and w[-2] in ACCENT:
        w = w[:-2] + ACCENT[w[-2]].upper()
    if ROMAN.match(w) and (len(w) > 1 or not first):
        return w  # "XX SETTEMBRE", "PIO XII", "VIA I MAGGIO"
    if "'" in w[:-1] or "’" in w[:-1]:
        # "DELL'INDIPENDENZA" -> "dell'Indipendenza", "SANT'ANNA" -> "Sant'Anna", "D'AZEGLIO" -> "d'Azeglio"
        head, _, tail = w.replace("’", "'").partition("'")
        h = head.lower() if head.lower() in ELIDED and not first else _cap(head)
        return f"{h}'{_cap(tail)}"
    low = w.lower()
    if low in SMALL and not first:
        return low
    return _cap(w)


def title_it(text: str) -> str:
    """ "VIA SAN NICOLO'" -> "Via San Nicolò"; "PIAZZA DELL'INDIPENDENZA" -> "Piazza dell'Indipendenza";
    "VIA XX SETTEMBRE" stays with its numeral; "LOCALITA' ALBARD DI BARD" -> "Località Albard di Bard"."""
    # "DELL' ARTIGIANATO": an elided article written apart from its word
    text = re.sub(r"(?i)\b(dell|dall|nell|sull|all|d|l|sant|un|quell|cent)['’]\s+(?=\w)", r"\1'", text)
    words = text.split()
    return " ".join(_word(w, i == 0) for i, w in enumerate(words))


def house_number(civico: str, esponente: str, specificita: str) -> str | None:
    """ "12", "12a", "12bis", "12r" (Florence's and Genoa's red numbers); None without a number."""
    n = (civico or "").strip()
    if not n.isdigit() or int(n) == 0:
        return None
    out = str(int(n))
    e = re.sub(r"[^0-9A-Za-z]", "", esponente or "").lower()
    if e and len(e) <= 4:
        out += e if e.isalpha() else f"/{e}"
    if (specificita or "").strip().upper().startswith("ROSS"):
        out += "r"
    return out


def comuni(path: Path) -> dict[str, str]:
    """``{six-digit ISTAT code: Italian name}`` from ISTAT's list of communes (``;``, Latin-1)."""
    text = path.read_bytes().decode("latin-1")
    rows = csv.reader(io.StringIO(text), delimiter=";")
    header = [h.replace("\n", " ").strip() for h in next(rows)]
    code_i = next(i for i, h in enumerate(header) if h.startswith("Codice Comune formato alfanumerico"))
    name_i = next(i for i, h in enumerate(header) if h.startswith("Denominazione in italiano"))
    return {r[code_i].strip().zfill(6): r[name_i].strip() for r in rows if len(r) > max(code_i, name_i) and r[code_i].strip()}


def _coord(v: str) -> float | None:
    try:
        return float((v or "").strip().replace(",", "."))
    except ValueError:
        return None


def address_rows(rows: Iterator[dict], names: dict[str, str]) -> Iterator[list]:
    """ANNCSU's numbered addresses with coordinates, as ``COLUMNS``."""
    for r in rows:
        lon, lat = _coord(r.get("COORD_X_COMUNE", "")), _coord(r.get("COORD_Y_COMUNE", ""))
        if lon is None or lat is None or not (6.0 < lon < 19.0 and 35.0 < lat < 47.5):
            continue
        number = house_number(r.get("CIVICO", ""), r.get("ESPONENTE", ""), r.get("SPECIFICITA", ""))
        street = (r.get("ODONIMO") or "").strip()
        if number is None or not street:
            continue
        code = (r.get("CODICE_ISTAT") or "").strip().zfill(6)
        yield [number, title_it(street), names.get(code, ""), round(lon, 6), round(lat, 6), code]


def make_addresses(force: bool = False) -> Path:
    """``it/it-addresses.csv`` from ANNCSU's national file, once."""
    dest = cache_dir() / ADDRESSES.key
    if dest.exists() and dest.stat().st_size > 0 and not force:
        return dest
    names = comuni(fetch(COMUNI))
    tmp = dest.with_name(dest.name + ".partial")
    dest.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(fetch(ANNCSU)) as z, open(tmp, "w", encoding="utf-8", newline="") as out:
        member = next(n for n in z.namelist() if n.lower().endswith(".csv"))
        w = csv.writer(out)
        w.writerow(COLUMNS)
        with z.open(member) as f:
            reader = csv.DictReader(io.TextIOWrapper(f, encoding="utf-8-sig", newline=""), delimiter=";")
            w.writerows(address_rows(reader, names))
    tmp.replace(dest)
    return dest


# ---- postcodes -------------------------------------------------------------------------------------
GEONAMES_IT = geonames_postcodes("IT")
#: made by osm_postcodes() from the region's extract: postcode, lon, lat (the middle of OSM's addresses with it)
OSM_POSTCODES = "it/it-osm-postcodes.csv"
CAP = re.compile(r"^\d{5}$")


def osm_postcodes(pbf: Path, dest: Path) -> Path:
    """Each CAP at the median of OpenStreetMap's addresses that carry it (nodes, and ways at the
    middle of their nodes), once."""
    import osmium

    pts: dict[str, list[tuple[float, float]]] = defaultdict(list)

    class H(osmium.SimpleHandler):
        def node(self, n) -> None:
            pc = n.tags.get("addr:postcode")
            if pc and n.location.valid():
                pts[pc.strip()].append((n.location.lon, n.location.lat))

        def way(self, w) -> None:
            pc = w.tags.get("addr:postcode")
            if pc:
                xs = [(x.lon, x.lat) for x in w.nodes if x.location.valid()]
                if xs:
                    pts[pc.strip()].append((sum(p[0] for p in xs) / len(xs), sum(p[1] for p in xs) / len(xs)))

    H().apply_file(str(pbf), locations=True, idx="flex_mem")
    tmp = dest.with_name(dest.name + ".partial")
    dest.parent.mkdir(parents=True, exist_ok=True)
    with open(tmp, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        for pc, xs in sorted(pts.items()):
            if not CAP.match(pc) or len(xs) < 3:
                continue
            lons, lats = sorted(p[0] for p in xs), sorted(p[1] for p in xs)
            w.writerow([pc, lons[len(xs) // 2], lats[len(xs) // 2]])
    tmp.replace(dest)
    return dest


def postcodes() -> Iterator[tuple[str, float, float]]:
    """Every CAP: OpenStreetMap's middle where at least three addresses carry it, else GeoNames'."""
    dest = cache_dir() / OSM_POSTCODES
    if not (dest.exists() and dest.stat().st_size > 0):
        osm_postcodes(COUNTRY.osm_pbf(), dest)
    seen: set[str] = set()
    with open(dest, encoding="utf-8", newline="") as f:
        for pc, lon, lat in csv.reader(f):
            seen.add(pc)
            yield pc, float(lon), float(lat)
    for pc, lon, lat in read_geonames_postcodes(fetch(GEONAMES_IT), BBOX):
        if pc not in seen and CAP.match(pc):
            seen.add(pc)
            yield pc, lon, lat


# ---- timetables ------------------------------------------------------------------------------------
#: a Thursday before the timetable change of 13 December 2026: Trenitalia's file for the new
#: timetable is provisional (BusOne's "busone-provisional-20261211": 2,180 trips on Tuesday 15 December
#: against 8,472 on Thursday 10 December), and Palermo's file ends on 2026-12-31. Rebuild in January.
TRANSIT_DATE = "2026-12-10"
#: the Mobility Database's Italian feeds left out: duplicates of a feed that is read
SKIP_IDS = (
    "mdb-1052", "mdb-1319", "mdb-3718", "tld-47",  # Trenitalia in parts: the national file (mdb-3569) is read
    "mdb-3719",  # Italo a second time (mdb-3571)
    "mdb-3548", "mdb-3590",  # ACTV a second time (mdb-1062, mdb-1063)
    "mdb-3582",  # Trentino Trasporti a second time (mdb-978)
    "mdb-3587",  # GTT a second time (mdb-2687)
    "tld-322",  # Tuscany's regional trains a second time (tld-7005)
    "mdb-3124",  # Catania's metro and Circumetnea: its file ended in February 2025
    "tld-4833",  # EAV's test file ("Prova": 321 connections): read from EAV's own site instead
)
#: Autolinee Toscane's networks one by one (Transitland's copies): the whole region is read at once (mdb-3563)
SKIP_PROVIDERS = ("Autolinee Toscane -",)
BUSONE_TERMS = "https://proxy.busone.app/#data-terms"
BUSONE_LICENCE = ("BusOne terms: free for individuals and non-profits, credit \"BusOne (https://busone.app) e fonte originale\", "
                  "redistribution and derivatives allowed; the operators' own licences apply too")
#: BusOne asks clients to say who they are and what for (its terms, read 2026-12-10)
BUSONE_HEADERS = (("X-BusOne-Client", "homearea.info (https://homearea.info, feedback@homearea.info)"), ("X-BusOne-Use", "personal"))
#: BusOne's files for networks the Mobility Database doesn't carry: slug -> who runs it
BUSONE = {
    "tper": "TPER (Bologna, Ferrara)",
    "amts": "AMTS (Catania)",
    "atv": "ATV (Verona)",
    "brescia": "Brescia Trasporti",
    "messina": "ATM Messina",
    "asf": "ASF Autolinee (Como)",
    "autoguidovie": "Autoguidovie (Lombardy)",
    "arriva": "Arriva Italia (Lombardy)",
    "aosta": "SVAP, Arriva and VITA (Valle d'Aosta)",
    "dolomitibus": "Dolomiti Bus (Belluno)",
    "cosmo": "CO.S.MO. (Sicily)",
    "foggia": "ATAF (Foggia)",
    "contram": "Contram (Marche)",
    "giachino": "Autolinee Giachino (Piedmont)",
    "grandabus": "GrandaBus (Cuneo)",
}
AMAT_PALERMO = Source(
    key="transit/it/amat-palermo.zip",
    url="https://opendata.comune.palermo.it/js/server/uploads/dataset/gtfs/amat_gtfs.zip",
    licence="Comune di Palermo open data (licence not stated on the file)",
    attribution="AMAT Palermo timetables (Comune di Palermo open data)",
)
#: FlixBus has no Italian feed of its own (gtfs_generic_it.zip: HTTP 403 on 2026-12-10): its European one
FLIX_EU = flix("eu")
EAV_TRAINS = (dt.date(2025, 9, 15), dt.date(2025, 10, 31))
#: EAV (Campania): the Circumvesuviana, Cumana, Circumflegrea and Benevento lines, and its buses,
#: from its own site (current to 2030; the Mobility Database's copy is a test file)
EAV = Source(
    key="transit/it/eav.zip",
    url="https://www.wimob.it/cfile/download.php?file=google-transit.zip",
    licence="EAV srl open data (licence not stated on the file)",
    attribution="EAV timetables (Ente Autonomo Volturno)",
)


def busone(slug: str, name: str) -> Feed:
    return Feed(f"busone-{slug}", Source(key=f"transit/it/busone-{slug}.zip", url=f"https://proxy.busone.app/{slug}/gtfs.zip",
                                         licence=BUSONE_LICENCE, attribution=f"{name} timetables (BusOne)", headers=BUSONE_HEADERS),
                max_age_days=FEED_MAX_AGE_DAYS)


#: feeds whose service starts after the day read (2026-12-10: Cagliari's CTM and Valle d'Aosta's buses
#: have nothing on it): read on the nearest same weekday inside their dates (``Feed.same_weekday``)
SAME_WEEKDAY = frozenset({"tld-576", "busone-aosta"})


def feeds() -> list[Feed]:
    from dataclasses import replace

    return [replace(f, same_weekday=True) if f.id in SAME_WEEKDAY else f for f in _feeds()]


def _feeds() -> list[Feed]:
    return [
        *mobility_feeds(BBOX, ("IT",), prefix="it", skip=SKIP_PROVIDERS, skip_ids=SKIP_IDS),
        *(busone(slug, name) for slug, name in BUSONE.items()),
        Feed("amat-palermo", AMAT_PALERMO, max_age_days=FEED_MAX_AGE_DAYS),
        # its trains' timetable (6,698 of its 7,540 trips) runs from 2025-09-15 to 2025-10-31 only: read on the
        # same weekday inside it, as the lines' timetable hardly changes (its few buses fall away that day)
        Feed("eav", EAV, max_age_days=FEED_MAX_AGE_DAYS, same_weekday=True, within=EAV_TRAINS),
        Feed("flix-eu", FLIX_EU, coach=True, max_age_days=FEED_MAX_AGE_DAYS),
    ]


# ---- homes ---------------------------------------------------------------------------------------
# Subito (classifieds, many private landlords) on our map (the listings service: its own search by
# point and radius, cut to the area); Idealista's search in links, with the drawn area itself
# (``shape=``, checked 2026-12-10); and Subito's radius search round the area's middle.
SUBITO = "https://www.subito.it/annunci-locali/"
HOME_LINKS = [
    {"name": "Subito: flats to rent, near the area's middle",
     "url": SUBITO + "affitto/appartamenti/?rad={km:1,2,3,5,10,20,50}000&lat={lat}&lon={lon}", "shape": "circle"},
    {"name": "Subito: flats for sale, near the area's middle",
     "url": SUBITO + "vendita/appartamenti/?rad={km:1,2,3,5,10,20,50}000&lat={lat}&lon={lon}", "shape": "circle"},
    {"name": "Subito: houses for sale, near the area's middle",
     "url": SUBITO + "vendita/ville-singole-e-a-schiera/?rad={km:1,2,3,5,10,20,50}000&lat={lat}&lon={lon}", "shape": "circle"},
]
PORTALS = ["idealista"]
LISTINGS = {"url": "https://listings.homearea.info", "channels": ["rent", "buy"], "source": "subito"}

ATTRIBUTION = [
    OSM_ATTRIBUTION,
    PROTOMAPS_ATTRIBUTION,
    {"text": "Census figures and boundaries: ISTAT (CC BY 4.0); income: MEF Dipartimento delle Finanze", "url": zones_it.CENSUS_PAGE},
    {"text": "Addresses: ANNCSU (Agenzia delle Entrate, ISTAT; CC BY 4.0)", "url": ANNCSU_PAGE},
    {"text": "Postcodes: OpenStreetMap, GeoNames (CC BY 4.0)", "url": "https://www.geonames.org"},
    {"text": "Timetables: the operators' open data, the Mobility Database, BusOne (https://busone.app) e fonte originale; FlixBus",
     "url": BUSONE_TERMS},
    WALKABILITY_ATTRIBUTION,
]

COUNTRY = Country(
    id="it",
    name="Italy",
    bbox=BBOX,
    area=AREA,
    default_view={"center": [12.5, 42.5], "zoom": 5.5},
    osm=[OSM_IT],
    profile="it",
    # 2: the country (the home area); 4: regions; 6: provinces, written after a place; 8: communes
    admin_levels=(2, 4, 6, 8),
    show_level=6,
    home="Italia",
    zones=zones_it.build_zones,
    attribution=ATTRIBUTION,
    units="metric",
    locale="en-GB",
    postcode=PostcodeFormat(pattern=r"\d{5}", shard=2, position="before-town"),
    postcodes=postcodes,
    language="it",
    country_names=("Italy", "Italia", "IT"),
    address_points=ADDRESS_POINTS,
    feeds=feeds,
    holidays="IT",
    timezone="Europe/Rome",
    mode_labels={"train": "Train, metro & tram"},
    portals=PORTALS,
    home_links=HOME_LINKS,
    listings=LISTINGS,
    # cut to Italy's own land: the ring holds Corsica, bits of its neighbours and much sea
    basemap_outline=("ITA", (6.6, 35.4, 18.6, 47.1)),
)
REGION = COUNTRY.region
build_zones, build_roads, build_walkability, _build_geocode, build_basemap, _build_transit, build_manifest = COUNTRY.steps()


def build_geocode(out_dir: Path) -> dict:
    """The country's geocode step, with ANNCSU's addresses converted first (once, into the cache)."""
    make_addresses()
    return _build_geocode(out_dir)


def build_transit(out_dir: Path) -> dict:
    """The country's transit step on ``TRANSIT_DATE`` (``HAH_TRANSIT_DATE`` overrides it)."""
    os.environ.setdefault("HAH_TRANSIT_DATE", TRANSIT_DATE)
    return _build_transit(out_dir)
