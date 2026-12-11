"""Spain: the peninsula and the Balearic Islands as one region (2026-12-08).

Sources and why: ``docs/DATA-SOURCES.md``; the data: ``docs/DATA.md`` "Spain". Decisions marked
(lead) were made by the lead session on 2026-12-08 for the owner to check.

- Scope (lead): the peninsula and the Balearics. The Canaries (another time zone, a separate map
  extract) would be a second region later; Ceuta and Melilla are left out (a box reaching them
  takes in northern Morocco).
- Neighbourhoods (lead): homearea.info's own economic-hardship index per census section, from
  INE's open tables (``zones/es.py``; CC BY 4.0): income and poverty from the Atlas de
  distribución de renta de los hogares 2024, unemployment and education from the Censo anual
  2024. Spain has no current deprivation index (the only one is from the 2011 census: read to
  check ours, not shown). Overall, income, education and employment; nothing about nationality,
  country of birth, age, sex or household type.
- Area (lead): the country plus 25 km, as a ring (``scripts/make_country_area.py ESP
  --home=-9.5,35.9,4.5,43.9``), **with one corner moved by hand**: the script's ring reached 25 km
  south of Tarifa, which is Ceuta and the coast of Morocco, so its corner at [-5.51, 35.54] is
  [-5.2, 35.96] here: the line now runs through the Strait, 5 km south of Tarifa and 4 km north of
  Ceuta. Portugal's border strip, Andorra, Gibraltar and a strip of France are inside, as for
  every country's margin.
- Roads, places, walkability: Geofabrik's Spain extract (it has Ceuta and Melilla and no
  Canaries; the ring cuts the first two off). Drive profile ``es`` (``roads/profiles.py``;
  untuned): where no limit is tagged, motorways 120, trunk roads 100, primary to tertiary 80 to
  60, minor roads 50, residential streets 30. Spain's general limits: 50 in town (30 on streets with one lane each way, 20 on
  single-level streets, since 2021), 90 outside, 120 on motorways (autopistas and autovías).
- Places are written with their province ("Alcalá de Henares, Madrid"): OpenStreetMap level 6,
  with the comunidad autónoma (4) above and the municipality (8) below.
- Addresses (lead): CartoCiudad (IGN/CNIG, CC BY 4.0, "scne.es"), from the countrywide file an
  OpenAddresses contributor merged from CNIG's 52 provincial packages (CNIG's own download is
  behind a form a script can't send). It can't be read as published (the street is in two
  columns, in capitals with the article last, and road kilometre posts are mixed in), so
  ``scripts/make_cartociudad_csv.py`` streams it once into ``cartociudad-addresses.csv.gz``,
  which is what ``ADDRESS_POINTS`` reads. Valladolid (47186) and Tàrrega (25217) are held out
  for the search answer key.
- Postcodes: five digits before the town ("28013 Madrid"), each at the middle of its addresses
  in CartoCiudad (``cartociudad-postcodes.csv``, made by the same script); GeoNames where that
  file hasn't been made (most of its points are a municipality's centre: a fallback only).
- Timetables (lead): every feed that needs no key. Read from their publishers: Renfe (Cercanías;
  AVE, long and medium distance), Madrid (CRTM's interurban and urban buses and Metro Ligero, EMT
  without its ``frequencies.txt``: see ``emt_madrid``; and Metro de Madrid's last published file,
  which ended in May 2026: read on the same weekday inside its dates), FGC, Valencia (EMT, Metrovalencia, the Generalitat's
  intercity buses), Bizkaibus, Metro Bilbao, Málaga's EMT, Mallorca's TIB and Vigo. Everything
  else the Mobility Database's mirror holds for Spain, which includes its copies of the feeds
  that the national access point (nap.transportes.gob.es) gives out only with a key: those may
  be old, and a feed with no service on the day adds nothing. Catalonia comes from the ATM's
  integrated feed there (``CATALONIA_IN_ATM``). FlixBus publishes no
  Spanish feed (403); its Europe-wide one is read, as coaches.
- Homes: Fotocasa takes the drawn area in a link (``portals=["fotocasa"]``; the link is built in
  ``engine/src/portals.ts``), and on the map the listings service reads Fotocasa's own search
  pages for that area, to rent and to buy (``listings/hah_listings/adapters/fotocasa.py``: 150
  lookups a day, two pages each, 4 s apart; 2026-12-08).
"""

from __future__ import annotations

import csv
import dataclasses
import os
from collections.abc import Iterator
from pathlib import Path

from ..address_points import AddressPoints
from ..sources import ManualDownloadRequired, Source, cache_dir, fetch
from ..transit import Feed
from ..zones import es as zones_es
from .country import (GEONAMES_ATTRIBUTION, OSM_ATTRIBUTION, PROTOMAPS_ATTRIBUTION, WALKABILITY_ATTRIBUTION, Country,
                      PostcodeFormat, flix, geofabrik, geonames_postcodes, mobility_feeds, read_geonames_postcodes)

# The country plus 25 km (44 corners; make_country_area.py ESP --home=-9.5,35.9,4.5,43.9), with the
# corner south of the Strait of Gibraltar moved north to [-5.2, 35.96] so that Ceuta and Morocco
# are outside. Its bounds are the region's box.
AREA = [
    [-9.18, 41.62], [-9.77, 43.1], [-9.34, 43.57], [-7.7, 44.17], [-4.54, 43.78], [-1.74, 43.77],
    [0.04, 43.14], [0.78, 43.22], [2.25, 42.81], [3.14, 42.83], [3.81, 42.31], [3.56, 41.63],
    [2.26, 40.93], [1.45, 40.74], [0.68, 40.02], [0.65, 39.68], [1.05, 39.44], [1.61, 39.5],
    [2.71, 40.25], [4.08, 40.46], [4.66, 40.18], [4.77, 39.79], [4.53, 39.5], [3.81, 39.35],
    [3.18, 38.78], [2.31, 38.78], [1.73, 38.3], [0.45, 38.39], [-0.2, 37.92], [-0.28, 37.42],
    [-1.29, 37.08], [-1.92, 36.4], [-4.15, 36.33], [-5.2, 35.96], [-6.33, 35.91], [-6.98, 36.72],
    [-7.81, 37.03], [-7.96, 37.61], [-7.73, 38.08], [-7.66, 39.01], [-8.0, 39.69], [-7.31, 40.55],
    [-7.4, 41.14], [-7.76, 41.42],
]
BBOX = [-9.77, 35.91, 4.77, 44.17]

OSM_ES = geofabrik("europe/spain")

# ---- addresses and postcodes ---------------------------------------------------------------------
#: municipalities kept out of the street index, for the search answer key, by INE code: Valladolid
#: (a provincial capital of 300,000) and Tàrrega (a Catalan market town of 17,000 in Lleida). Their
#: addresses must then be found from OpenStreetMap alone, so they are chosen where OSM numbers the
#: doors too: 85% and 93% of CartoCiudad's doors have the same number in OSM within 60 m, against
#: 15% for Spain as a whole (``scripts/es_osm_address_coverage.py``, 2026-12-08). The first choice,
#: Logroño (16%) and Cangas de Onís (2%), measured OSM's coverage rather than the search: most of
#: their answers could only be a street, hundreds of metres from the door, or a street renamed since
#: the cadastre's name (Logroño's "Calle Milicias"), which the register in the index still finds.
HELD_OUT_MUNICIPALITIES = frozenset({"47186", "25217"})

CARTOCIUDAD_URL = "https://centrodedescargas.cnig.es/CentroDescargas/cartociudad"
CARTOCIUDAD = Source(
    key="es/cartociudad-addresses.csv.gz",
    # the page about the data: the file is made by a script from OpenAddresses' countrywide copy
    url=CARTOCIUDAD_URL,
    licence="CC BY 4.0 (© Sistema Cartográfico Nacional, scne.es)",
    attribution="CartoCiudad (IGN/CNIG, Sistema Cartográfico Nacional: scne.es)",
    manual="run scripts/make_cartociudad_csv.py",
)
ADDRESS_POINTS = AddressPoints(
    source=CARTOCIUDAD,
    schema="csv",
    columns={"street": "street", "number": "number", "city": "city", "postcode": "postcode", "lon": "lon", "lat": "lat"},
    hold_out={"ine_mun": HELD_OUT_MUNICIPALITIES},
)
CARTOCIUDAD_POSTCODES = "es/cartociudad-postcodes.csv"
GEONAMES_ES = geonames_postcodes("ES")


def read_postcode_file(path: Path) -> Iterator[tuple[str, float, float]]:
    """``(code, lon, lat)`` from ``cartociudad-postcodes.csv`` (``POSTCODE, LON, LAT, N``)."""
    with open(path, encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            try:
                yield r["POSTCODE"], float(r["LON"]), float(r["LAT"])
            except (KeyError, ValueError):
                continue


def postcodes() -> Iterator[tuple[str, float, float]]:
    """Every postcode at the middle of its CartoCiudad addresses (held-out municipalities too:
    postcodes are their own search); GeoNames' points where that file hasn't been made. The build
    keeps the ones inside the area, so the Canaries', Ceuta's and Melilla's fall away."""
    path = cache_dir() / CARTOCIUDAD_POSTCODES
    if path.exists() and path.stat().st_size > 0:
        return read_postcode_file(path)
    return read_geonames_postcodes(fetch(GEONAMES_ES), BBOX)


# ---- timetables ------------------------------------------------------------------------------------
def _feed(name: str, url: str, licence: str, attribution: str, *, same_weekday: bool = False) -> Feed:
    return Feed(name, Source(key=f"transit/es/{name}.zip", url=url, licence=licence, attribution=attribution), same_weekday=same_weekday)


CRTM = "https://crtm.maps.arcgis.com/sharing/rest/content/items/{}/data"
CRTM_TERMS = "CRTM's terms of use (crtm.es/licencia-de-uso; not read)"
RENFE_LICENCE = "CC BY 4.0 (data.renfe.com)"

#: read from their publishers (each checked to answer without a key on 2026-12-08)
PUBLISHERS: list[Feed] = [
    _feed("renfe-cercanias", "https://ssl.renfe.com/ftransit/Fichero_CER_FOMENTO/fomento_transit.zip", RENFE_LICENCE,
          "Renfe Cercanías timetables"),
    _feed("renfe", "https://ssl.renfe.com/gtransit/Fichero_AV_LD/google_transit.zip", RENFE_LICENCE,
          "Renfe AVE, long-distance and medium-distance timetables"),
    _feed("crtm-interurbanos", CRTM.format("885399f83408473c8d815e40c5e702b7"), CRTM_TERMS, "CRTM Madrid, interurban buses"),
    _feed("crtm-urbanos", CRTM.format("357e63c2904f43aeb5d8a267a64346d8"), CRTM_TERMS, "CRTM Madrid, urban buses of other towns"),
    _feed("crtm-metro-ligero", CRTM.format("aaed26cc0ff64b0c947ac0bc3e033196"), CRTM_TERMS, "CRTM Madrid, Metro Ligero"),
    # CRTM's last file (published 2025-05-30) runs to 2026-05-27 and no newer one is public: Metro de
    # Madrid's timetable (a headway per line and hour) hardly changes, so it is read on the same
    # weekday inside its dates rather than left out (2026-12-08)
    _feed("crtm-metro", CRTM.format("5c7f2951962540d69ffe8f640d94c246"), CRTM_TERMS, "CRTM Madrid, Metro de Madrid", same_weekday=True),
    _feed("fgc", "https://www.fgc.cat/google/google_transit.zip", "FGC open data terms (dadesobertes.fgc.cat; not read)",
          "Ferrocarrils de la Generalitat de Catalunya"),
    _feed("emt-valencia",
          "https://opendata.vlci.valencia.es/dataset/ab058cf8-ad3e-4d9c-ac89-0c6367ecf351/resource/c81b69e6-c082-44dc-acc6-66fc417b4e66/download/google_transit.zip",
          "Ajuntament de València open data terms (not read)", "EMT València"),
    _feed("metrovalencia", "http://www.metrovalencia.es/google_transit_feed/google_transit.zip", "not stated", "Metrovalencia (FGV)"),
    _feed("gva-interbus", "https://gvinterbus.gva.es/estatico/gtfs.zip", "Generalitat Valenciana open data terms (not read)",
          "Generalitat Valenciana, intercity buses"),
    _feed("bizkaibus", "https://baliabideak.bizkaia.eus/Bizkaibus/GTFS/Bizkaibus.zip", "not stated", "Bizkaibus"),
    _feed("metro-bilbao", "https://ctb-gtfs.s3.eu-south-2.amazonaws.com/metrobilbao.zip",
          "Consorcio de Transportes de Bizkaia legal notice (data.ctb.eus; not read)", "Metro Bilbao"),
    _feed("emt-malaga", "https://gtfs.emtmalaga.es/GTFS/google_transit.zip", "not stated", "EMT Málaga"),
    _feed("tib-mallorca", "https://www.tib.org/documents/20124/478141/ctm-mallorca-es.zip", "TIB open data terms (not read)",
          "Consorci de Transports de Mallorca (TIB)"),
    # Vigo publishes one rolling week: read on the same weekday inside it
    _feed("vitrasa-vigo", "https://datos.vigo.org/data/transporte/gtfs_vigo.zip", "not stated", "Vitrasa (Vigo)", same_weekday=True),
]
EMT_MADRID_PUBLISHED = Source(key="transit/es/emt-madrid-published.zip", url="https://servicios.emtmadrid.es:8443/gtfs/transitemt.zip",
                              licence="not stated", attribution="EMT Madrid")
EMT_MADRID = Source(key="transit/es/emt-madrid.zip", url=EMT_MADRID_PUBLISHED.url, licence="not stated",
                    attribution="EMT Madrid (its timetable without frequencies.txt)")


def emt_madrid() -> Feed:
    """EMT Madrid's city buses, read by their stop times alone. The published file lists every
    run of every bus with its real times (36,000 trips on a weekday) and *also* gives each trip a
    row in ``frequencies.txt`` with the line's headway in that hour. Read to the letter, that
    repeats every run several times an hour from the top of the hour: 1.6 million connections in
    the morning window where there are 111,000, and one 20 MB tile over the city. So the
    feed the build reads is a copy of the published zip without that one file (made once, beside
    it in the cache)."""
    import shutil
    import zipfile

    dest = cache_dir() / EMT_MADRID.key
    if not (dest.exists() and dest.stat().st_size > 0):
        published = fetch(EMT_MADRID_PUBLISHED)
        tmp = dest.with_name(dest.name + ".partial")
        with zipfile.ZipFile(published) as src, zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as out:
            for info in src.infolist():
                if info.is_dir() or info.filename.rsplit("/", 1)[-1].lower() == "frequencies.txt":
                    continue
                with src.open(info) as member, out.open(info.filename, "w", force_zip64=True) as copy:
                    shutil.copyfileobj(member, copy, 1 << 20)
        tmp.replace(dest)
    return Feed("emt-madrid", EMT_MADRID)


#: the catalogue's entries for the feeds above (and for Renfe's AVE as France republishes it, and
#: CRTM's copy of Renfe's Madrid Cercanías): read once, from the publisher
CATALOGUE_DUPLICATES = ("mdb-2653", "tdg-82386", "mdb-791", "mdb-2820", "mdb-2802", "mdb-2720", "mdb-793", "mdb-1856", "mdb-795",
                        "mdb-1054", "mdb-1870", "mdb-1135", "mdb-3052", "mdb-2212", "mdb-2141", "mdb-3641")
#: the catalogue's second copies of a network it already has (the national access point's file
#: beside the operator's own): Metrovalencia and TRAM Alicante (FGV), Mallorca's TIB, Palma's EMT,
#: Granada's buses
CATALOGUE_SECOND_COPIES = ("mdb-2830", "mdb-2829", "mdb-2766", "tld-4324", "tld-4890",
                           # Zaragoza's tram alone: it is also in mdb-2773, the city's file
                           "mdb-2801")
#: Zaragoza's buses and tram (mdb-2773: the national access point's file 1176, byte for byte, checked
#: 2026-12-11 with a NAP key). Avanza's buses are in calendar.txt only to 2026-10-05, the tram to
#: 2026-12-31: read on a Tuesday inside the buses' dates, until Avanza publishes the next timetable
WEEKDAY_BY_CALENDAR = ("mdb-2773",)
#: Catalonia is read from the ATM's integrated feed (mdb-2826: 198 operators, among them TMB's
#: metro and buses, the AMB's buses, both trams, FGC, Rodalies and the Generalitat's intercity
#: buses). Left out because that feed holds them whole: its own smaller twin (mdb-2832), TMB
#: (mdb-2359), AMB (mdb-892), TRAM (mdb-1003, mdb-1004), the Generalitat's intercity buses
#: (mdb-2796, mdb-2926). FGC's own file and Renfe's are still read (the publishers'): their
#: Catalan trains are in twice, which costs a few thousand connections and changes no journey.
CATALONIA_IN_ATM = ("mdb-2832", "mdb-2359", "mdb-892", "mdb-1003", "mdb-1004", "mdb-2796", "mdb-2926")
FLIX_EU = flix("eu")


def feeds() -> list[Feed]:
    """Spain's timetables: the publishers' own files, whatever else the Mobility Database's
    mirror holds for the country (its copies of the national access point's feeds among them),
    and FlixBus's Europe-wide feed as coaches."""
    rest = mobility_feeds(BBOX, ("ES",), prefix="es", skip_ids=CATALOGUE_DUPLICATES + CATALOGUE_SECOND_COPIES + CATALONIA_IN_ATM)
    rest = [dataclasses.replace(f, same_weekday=True, weekday_by_calendar=True) if f.id in WEEKDAY_BY_CALENDAR else f for f in rest]
    return [*PUBLISHERS, emt_madrid(), *rest, Feed("flix-eu", FLIX_EU, coach=True)]


# ---- homes -----------------------------------------------------------------------------------------
ATTRIBUTION = [
    OSM_ATTRIBUTION,
    PROTOMAPS_ATTRIBUTION,
    {"text": "Economic hardship, income, education and employment: homearea.info's own figures from the Instituto Nacional "
             "de Estadística's Atlas de distribución de renta de los hogares 2024 and Censo anual de población 2024 "
             "(source: INE, www.ine.es; CC BY 4.0). homearea.info combines and ranks them; INE doesn't endorse this site.",
     "url": zones_es.ADRH_URL},
    {"text": "Neighbourhood boundaries: INE, census sections at 1 January 2025 (CC BY 4.0)", "url": "https://www.ine.es"},
    {"text": "Addresses and postcode points: CartoCiudad, © Sistema Cartográfico Nacional (scne.es), CC BY 4.0, from the "
             "countrywide file prepared for OpenAddresses", "url": CARTOCIUDAD_URL},
    GEONAMES_ATTRIBUTION,
    {"text": "Timetables: Renfe (CC BY 4.0), Consorcio Regional de Transportes de Madrid, EMT Madrid, FGC, EMT València, "
             "Metrovalencia, Generalitat Valenciana, Bizkaibus, Metro Bilbao, EMT Málaga, TIB Mallorca, Vitrasa, and the "
             "operators in the Mobility Database", "url": "https://data.renfe.com"},
    {"text": "Coach timetables: FlixBus (Flix)", "url": "https://gtfs.gis.flix.tech", "feeds": ["flix-eu"]},
    WALKABILITY_ATTRIBUTION,
]

COUNTRY = Country(
    id="es",
    name="Spain",
    bbox=BBOX,
    area=AREA,
    default_view={"center": [-3.2, 40.1], "zoom": 5.2},
    osm=[OSM_ES],
    profile="es",  # Spain's own defaults (roads/profiles.py)
    # 4: comunidad autónoma; 6: provincia; 8: municipio
    admin_levels=(4, 6, 8),
    show_level=6,
    home="España",
    zones=zones_es.build_zones,
    attribution=ATTRIBUTION,
    units="metric",
    locale="en-GB",
    postcode=PostcodeFormat(pattern=r"\d{5}", shard=2, position="before-town"),
    postcodes=postcodes,
    language="es",
    country_names=("Spain", "España", "Espana", "ES"),
    address_points=ADDRESS_POINTS,
    feeds=feeds,
    holidays="ES",
    timezone="Europe/Madrid",
    mode_labels={"train": "Train, metro & tram"},
    portals=["fotocasa"],
    home_links=[],
    listings={"url": "https://listings.homearea.info", "channels": ["rent", "buy"], "source": "fotocasa"},
    # cut to Spain's own land, in two files by zoom: to z12 293 MB, z13 313 MB (dry runs, 2026-12-08)
    basemap_max_zoom=13,
    basemap_outline=("ESP", (-9.5, 35.9, 4.5, 43.9)),
    basemap_bands=(13,),
)
REGION = COUNTRY.region
build_zones, build_roads, build_walkability, _build_geocode, build_basemap, build_transit, build_manifest = COUNTRY.steps()


def build_geocode(out_dir: Path) -> dict:
    """The shared step, once the CartoCiudad CSV is known to be there: ``fetch`` would otherwise
    save CNIG's web page under the CSV's name (its ``url`` is a page, the file is made by a script)."""
    path = cache_dir() / CARTOCIUDAD.key
    if not os.environ.get("HAH_NO_ADDRESS_POINTS") and not (path.exists() and path.stat().st_size > 0):
        raise ManualDownloadRequired(f"{path} is missing: {CARTOCIUDAD.manual} (in pipeline/), or set HAH_NO_ADDRESS_POINTS=1")
    return _build_geocode(out_dir)
