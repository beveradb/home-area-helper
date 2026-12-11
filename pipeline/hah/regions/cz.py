"""Czechia: the whole country as one region (2026-12-08).

Sources and why: ``docs/DATA-SOURCES.md``; the data: ``docs/DATA.md`` "Czechia". Decisions marked
(lead) were made by the lead session on 2026-12-08 for the owner to check.

- Neighbourhoods (lead): homearea.info's own economic-hardship index from the Czech Statistical
  Office's Census 2021 open tables (``zones/cz.py``; CC BY 4.0), per municipality and, in the
  eight cities the census splits, per city borough: unemployment, basic schooling only, no
  degree, and routine work, weighted equally. Czechia publishes no deprivation index as a table.
  A city without boroughs is one area. Nothing about age, nationality, religion, language or
  families is read. Boundaries: RÚIAN (ČÚZK, CC BY 4.0).
- Area (lead): the country plus 25 km, as a ring (``scripts/make_country_area.py CZE --home
  12,48.4,19,51.2``): two thirds of its rectangle's 180,600 km² is Germany, Poland, Austria and
  Slovakia otherwise.
- Roads, places, walkability: Geofabrik's Czech Republic extract. Drive profile ``cz``
  (``roads/profiles.py``; untuned): where no limit is tagged, motorways 130, trunk roads 100,
  primary to tertiary 80 to 60, minor roads 50, residential streets 40. Czechia's general limits:
  50 in town, 90 outside, 130 on motorways (110 on a motorway or expressway inside a town; 20 in
  a living street).
- Admin areas: the country (2, so that places over the border rank after those at home),
  regions (kraje, 4), districts (okresy, 5) and municipalities (obce, 8); the district is shown,
  as Czechs write it ("Telč, okres Jihlava"): town names repeat a lot, and the district is the
  usual way to tell them apart.
- Addresses (lead): RÚIAN's address points (ČÚZK, CC BY 4.0), 6,258 files in S-JTSK made into
  one WGS84 file by ``scripts/make_ruian_csv.py``: the number is the one written after the
  street (the orientation number where there is one, else the building's), and a village with no
  street names uses the village as the street ("Lhota 12"). Two municipalities are held out of
  the index for the search corpus: Písek (549240, a town of 30,000) and Kunžak (546615, rural:
  a village and its hamlets in South Bohemia).
- Postcodes: five digits written "110 00", before the town, each at the middle of its
  addresses in the register.
- Language: none yet. Czech addresses put the number after the street ("Vinohradská 46"), and
  ``LANGUAGES`` (``app/src/geocode.ts``) has no ``cs`` entry: the report says what one needs.
- Timetables (lead): the Oběhy project's daily conversions of the national timetable register
  (CIS JŘ): every train (CZPTT) and the buses, trolleybuses and trams of the register (JDF),
  with the systems that publish their own feed taken out of the bus file; those are read from
  their publishers: Prague and Central Bohemia (PID), South Moravia and Brno (IDS JMK), the Zlín
  region (IDZK), and Olomouc and Plzeň from the Mobility Database's mirror. PID
  and IDS JMK carry their regions' trains too, which the national train feed also has: those are
  in twice, which costs connections and changes no journey. FlixBus publishes no Czech feed
  (``gtfs_generic_cz.zip`` answers 403): its Europe-wide one is read, as coaches.
- Homes (lead): Sreality.cz's search page takes a box in its address (``home_links``, four
  templates, each checked 2026-12-08). No portal takes the drawn area, and there is no listings
  adapter yet: Sreality's keyless JSON search takes the same box (see the report).
"""

from __future__ import annotations

from ..address_points import AddressPoints
from ..sources import ManualDownloadRequired, Source, cache_dir
from ..transit import Feed
from ..zones import cz as zones_cz
from .country import (OSM_ATTRIBUTION, PROTOMAPS_ATTRIBUTION, WALKABILITY_ATTRIBUTION, Country, PostcodeFormat, flix, geofabrik,
                      mobility_feeds, register_postcodes)

# The country plus 25 km (48 corners; make_country_area.py CZE --home 12,48.4,19,51.2). Its
# bounds are the region's box. Ring 121,782 km²; the country 78,764.
AREA = [
    [11.72, 50.13], [11.71, 50.43], [11.85, 50.54], [12.77, 50.71], [13.38, 50.95], [13.62, 50.98],
    [13.85, 51.06], [13.95, 51.2], [14.11, 51.28], [14.51, 51.31], [14.75, 51.24], [14.94, 51.29],
    [15.21, 51.28], [15.52, 51.18], [15.65, 51.04], [16.53, 50.88], [16.79, 50.69], [17.05, 50.69],
    [17.52, 50.56], [17.91, 50.55], [18.08, 50.43], [18.13, 50.31], [18.85, 50.09], [19.14, 49.79],
    [19.23, 49.5], [19.11, 49.32], [18.73, 49.21], [18.49, 49.06], [18.36, 48.86], [18.1, 48.7],
    [17.64, 48.55], [17.34, 48.55], [17.22, 48.41], [17.06, 48.34], [16.82, 48.35], [16.54, 48.48],
    [15.98, 48.48], [15.3, 48.68], [14.85, 48.33], [14.25, 48.29], [13.82, 48.37], [13.46, 48.65],
    [13.17, 48.75], [12.75, 49.06], [12.56, 49.11], [12.34, 49.25], [12.03, 49.62], [12.01, 49.83],
]
BBOX = [11.71, 48.29, 19.23, 51.31]

OSM_CZ = geofabrik("europe/czech-republic")

# Made by scripts/make_ruian_csv.py from ČÚZK's monthly zip (never downloaded as it is: the URL
# is the page about it). Columns: NUMBER, STREET, CITY, POSTCODE, LON, LAT, OBEC, CP.
RUIAN = Source(
    key="cz/ruian-addresses.csv",
    url="https://vdp.cuzk.gov.cz/vdp/ruian/vymennyformat",
    licence="CC BY 4.0",
    attribution="ČÚZK (Czech Office for Surveying, Mapping and Cadastre), RÚIAN address points",
    manual="Run from pipeline/: uv run python scripts/make_ruian_csv.py",
)
#: held out of the index for the search corpus, by RÚIAN municipality code: Písek and Kunžak
HOLD_OUT = frozenset({"549240", "546615"})
# the "csv" schema, not "openaddresses": that one title-cases every street ("Na Příkopě" -> "Na PříKopě")
ADDRESS_POINTS = AddressPoints(
    source=RUIAN, schema="csv", hold_out={"OBEC": HOLD_OUT},
    columns={"street": "STREET", "number": "NUMBER", "city": "CITY", "postcode": "POSTCODE", "lon": "LON", "lat": "LAT"})


def postcodes():
    """``(postcode, lon, lat)`` for every address in the register, the held-out municipalities' too."""
    path = cache_dir() / RUIAN.key
    if not path.exists() or path.stat().st_size == 0:
        raise ManualDownloadRequired(f"{path} is missing.\n{RUIAN.manual}")
    return register_postcodes(ADDRESS_POINTS, BBOX)


# ---- timetables ------------------------------------------------------------------------------
_OBEHY_LICENCE = ("CC0-1.0 as catalogued by Transitous (feeds/cz.json, read 2026-12-08); obehy.cz states no licence of its "
                  "own. Converted daily from the Ministry of Transport's open national timetable register (CIS JŘ)")
CZPTT = Source(
    key="transit/cz/czptt.zip",
    url="https://motis.obehy.cz/get-feeds/cz-czptt-gtfs.zip",
    licence=_OBEHY_LICENCE,
    attribution="Oběhy project, from the national rail timetable (CIS JŘ): České dráhy, RegioJet, Leo Express, Arriva and others",
)
JDF = Source(
    key="transit/cz/jdf.zip",
    url="https://motis.obehy.cz/get-feeds/cz-jdf-filtered-gtfs.zip",
    licence=_OBEHY_LICENCE,
    attribution="Oběhy project, from the national bus timetable register (CIS JŘ, JDF): 215 operators",
)
PID = Source(
    key="transit/cz/pid.zip",
    url="https://data.pid.cz/PID_GTFS.zip",
    licence="CC BY (pid.cz/o-systemu/opendata, read 2026-12-08: no version given)",
    attribution="Pražská integrovaná doprava (ROPID)",
)
IDS_JMK = Source(
    key="transit/cz/idsjmk.zip",
    url="https://www.arcgis.com/sharing/rest/content/items/379d2e9a7907460c8ca7fda1f3e84328/data",
    licence="CC BY (data.brno.cz, the item's licence field, read 2026-12-08)",
    attribution="IDS JMK (KORDIS JMK and DPMB), from data.brno.cz",
)
IDZK = Source(
    key="transit/cz/idzk.zip",
    # the publisher's own file (a year of dates). The community copy Transitous reads
    # (hoermalmeister.github.io/gtfs-rehost/idzk) is cut to the coming week: no use for a date a week ahead.
    url="https://dataportal-files.bileto.net/id-zk-all.zip",
    licence="not stated (IDZK's open data file; its attributions.txt names IDZK as the producer)",
    attribution="Integrovaná doprava Zlínského kraje (IDZK)",
)
#: read from their publishers above (PID, IDS JMK); a dead link's old copy of the bus register
#: (mdb-2904); and Entur's feed of all Norway (mdb-1078, 570 MB), which the catalogue files
#: under CZ with a box that reaches Czechia
CATALOGUE_SKIP = ("mdb-767", "mdb-860", "mdb-2155", "mdb-2904", "mdb-1078")


def feeds() -> list[Feed]:
    """Czechia's timetables: the national train and bus registers, the integrated systems that
    are left out of the bus register's file, what else the Mobility Database's mirror holds for
    the country (Olomouc's and Plzeň's city transport), and FlixBus's Europe-wide feed as coaches."""
    rest = mobility_feeds(BBOX, ("CZ",), prefix="cz", skip_ids=CATALOGUE_SKIP)
    return [Feed("czptt", CZPTT), Feed("jdf", JDF), Feed("pid", PID), Feed("idsjmk", IDS_JMK), Feed("idzk", IDZK), *rest,
            Feed("flix-eu", flix("eu"), coach=True)]


# ---- homes -----------------------------------------------------------------------------------
_SREALITY = "https://www.sreality.cz/hledani/{}?lat-min={{south}}&lat-max={{north}}&lon-min={{west}}&lon-max={{east}}"
#: Sreality's search page with the box in its address. Each checked 2026-12-08 with one request
#: for a box over central Brno: 278 flats to rent, 605 flats and 7 houses for sale, 1 house to
#: rent, every listing in the page inside the box. (With underscores, ``lat_min``, the page
#: ignores the box.)
HOME_LINKS = [
    {"name": "Sreality: flats to rent", "url": _SREALITY.format("pronajem/byty"), "shape": "box"},
    {"name": "Sreality: houses to rent", "url": _SREALITY.format("pronajem/domy"), "shape": "box"},
    {"name": "Sreality: flats for sale", "url": _SREALITY.format("prodej/byty"), "shape": "box"},
    {"name": "Sreality: houses for sale", "url": _SREALITY.format("prodej/domy"), "shape": "box"},
]

ATTRIBUTION = [
    OSM_ATTRIBUTION,
    PROTOMAPS_ATTRIBUTION,
    {"text": "Economic hardship, education and employment: homearea.info's own figures from the Czech Statistical "
             "Office's Census 2021 open data (Český statistický úřad, CC BY 4.0). homearea.info combines and ranks them; "
             "the Czech Statistical Office doesn't endorse this site.",
     "url": zones_cz.CENSUS_PAGE},
    {"text": "Municipality and city borough boundaries, addresses and postcode points: RÚIAN, © ČÚZK (Czech Office for "
             "Surveying, Mapping and Cadastre), CC BY 4.0", "url": "https://cuzk.gov.cz/ruian/RUIAN.aspx"},
    {"text": "Timetables: the national timetable register (CIS JŘ) as converted by the Oběhy project, Pražská "
             "integrovaná doprava (CC BY), IDS JMK (CC BY), IDZK, and the operators in the Mobility Database",
     "url": "https://obehy.cz"},
    {"text": "Coach timetables: FlixBus (Flix)", "url": "https://gtfs.gis.flix.tech", "feeds": ["flix-eu"]},
    WALKABILITY_ATTRIBUTION,
]

COUNTRY = Country(
    id="cz",
    name="Czechia",
    bbox=BBOX,
    area=AREA,
    default_view={"center": [15.4, 49.8], "zoom": 7},
    osm=[OSM_CZ],
    profile="cz",
    # 2: the country; 4: regions (kraje); 5: districts (okresy); 8: municipalities (obce). (6 and 7 are the
    # administrative catchments of bigger towns, ORP and POÚ, which nobody writes in an address.)
    admin_levels=(2, 4, 5, 8),
    show_level=5,
    home="Česko",
    zones=zones_cz.build_zones,
    attribution=ATTRIBUTION,
    units="metric",
    locale="en-GB",
    postcode=PostcodeFormat(pattern=r"\d{3}\s?\d{2}", shard=2, position="before-town"),
    postcodes=postcodes,
    language="cs",
    country_names=("Czechia", "Czech Republic", "Česko", "Cesko", "Česká republika", "CZ"),
    address_points=ADDRESS_POINTS,
    feeds=feeds,
    holidays="CZ",
    timezone="Europe/Prague",
    mode_labels={"train": "Train, metro & tram"},
    portals=[],
    home_links=HOME_LINKS,
    # homes on the map: the listings service (listings/hah_listings/adapters/sreality.py)
    listings={"url": "https://listings.homearea.info", "channels": ["rent", "buy"], "source": "sreality"},
    basemap_max_zoom=13,
    basemap_outline=("CZE", (12.0, 48.4, 19.0, 51.2)),
)
REGION = COUNTRY.region
build_zones, build_roads, build_walkability, build_geocode, build_basemap, build_transit, build_manifest = COUNTRY.steps()
