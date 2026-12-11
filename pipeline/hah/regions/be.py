"""Belgium: the whole country as one region (2026-12-08).

Sources and why: ``docs/DATA-SOURCES.md``; the data: ``docs/DATA.md`` "Belgium". Decisions marked
(lead) were made by the lead session on 2026-12-08 for the owner to check.

- Neighbourhoods (lead): Statbel's median net taxable income per tax declaration, per
  statistical sector, ranked into tenths (``zones/be.py``; CC BY 4.0). One indicator, ``income``,
  and no overall one: Belgium publishes no current index of deprivation. The Belgian Indices of
  Multiple Deprivation 2011 are not used (2011, the sector codes from before the 2025 reform, and
  an employment domain that counts disability benefits).
- Box: the country and a few kilometres round it.
- Roads, places, walkability: Geofabrik's Belgium extract. Drive profile ``be``
  (``roads/profiles.py``; untuned): where no limit is tagged, motorways 120, trunk roads 90,
  primary to tertiary 75 to 55, minor roads 50, residential streets 30. Belgium's general limits differ by region (see the report and
  ``docs/DATA-SOURCES.md``): motorways 120; open roads 70 in Flanders and Brussels, 90 in
  Wallonia; built-up 50, and 30 in the whole Brussels region.
- Admin areas: the country (2, so that places over the border rank after those at home),
  regions (4), provinces (6) and municipalities (8); the province is shown. The Brussels region
  has no province, so a place in Brussels is shown with none.
- Addresses (lead): BeST Address (BOSA, the federal merge of the three regions' registers,
  CC BY 4.0), one zip per region. ``scripts/make_best_csv.py`` makes the one file read here:
  current addresses, one row per house number (boxes dropped), the street in the municipality's
  language, and in Brussels a row for each of French and Dutch. Two municipalities are held out
  of the index for the search corpus: Mechelen (12025, a Flemish city of about 90,000) and
  Vielsalm (82032, rural, in the Ardennes: French-speaking villages).
- Postcodes: four digits, written before the town ("9000 Gent"), each at the middle of its
  addresses in the register.
- Language (lead): "nl" for now. The number follows the street in Dutch, French and German
  alike; the Dutch street endings cover Flanders. French streets ("Rue de la Loi") start with
  the kind of street, which is the "fr" entry's, and a region has one language code: the report
  counts BeST's street names of each style, for a combined entry.
- Timetables (lead): GTFS.be's national feed (SNCB/NMBS, De Lijn, TEC, STIB/MIVB, Eurostar and
  others in one file, rebuilt daily). Its licence (``data.gtfs.be/LICENSE.txt``, read 2026-12-08)
  allows "passenger information, journey planning … and other derived services" and forbids
  building a database that competes with the publisher's. FlixBus publishes no Belgian feed
  (``gtfs_generic_be.zip`` answers 403), so there is no coach feed.
- Homes (lead): Immoweb takes the drawn area in a link (``geoSearchAreas``, an encoded polyline,
  latitude first): the app's builder is ``immowebUrl`` in ``engine/src/portals.ts``. No listings
  on the map yet.
"""

from __future__ import annotations

from ..address_points import AddressPoints
from ..sources import ManualDownloadRequired, Source, cache_dir
from ..transit import Feed
from ..zones import be as zones_be
from .country import (OSM_ATTRIBUTION, PROTOMAPS_ATTRIBUTION, WALKABILITY_ATTRIBUTION, Country, PostcodeFormat, geofabrik,
                      register_postcodes)

# De Panne 2.55° E, Ouren 6.41° E, Torgny 49.50° N, Meersel-Dreef 51.51° N, and about 8 km more
BBOX = [2.4, 49.4, 6.5, 51.6]

OSM_BE = geofabrik("europe/belgium")

GTFS_BE = Source(
    key="transit/be/be-gtfs.zip",
    url="https://data.gtfs.be/belgium/gtfs/be-gtfs.zip",
    licence="GTFS.be licence (data.gtfs.be/LICENSE.txt): any use, journey planning included, but not to build a "
            "database competing with the publisher's",
    attribution="GTFS.be, from the timetables of SNCB/NMBS, De Lijn, TEC and STIB/MIVB",
)

# Made by scripts/make_best_csv.py from BOSA's three regional zips (never downloaded as it is:
# the URL is the page about it). Columns: NUMBER, STREET, CITY, POSTCODE, LON, LAT, NIS, REGION.
BEST = Source(
    key="be/best-addresses.csv",
    url="https://opendata.bosa.be/index.nl.html",
    licence="CC BY 4.0",
    attribution="BeST Address (BOSA, from the address registers of Flanders, Brussels and Wallonia)",
    manual="Run from pipeline/: uv run python scripts/make_best_csv.py",
)
#: held out of the index for the search corpus, by NIS code: Mechelen and Vielsalm
HOLD_OUT = frozenset({"12025", "82032"})
# the "csv" schema, not "openaddresses": that one title-cases every street ("Rue De La Loi")
ADDRESS_POINTS = AddressPoints(
    source=BEST, schema="csv", hold_out={"NIS": HOLD_OUT},
    columns={"street": "STREET", "number": "NUMBER", "city": "CITY", "postcode": "POSTCODE", "lon": "LON", "lat": "LAT"})


def postcodes():
    """``(postcode, lon, lat)`` for every address in the register, the held-out municipalities' too."""
    path = cache_dir() / BEST.key
    if not path.exists() or path.stat().st_size == 0:
        raise ManualDownloadRequired(f"{path} is missing.\n{BEST.manual}")
    return register_postcodes(ADDRESS_POINTS, BBOX)


def feeds() -> list[Feed]:
    """One national feed. The Mobility Database's other Belgian entries are the same four
    operators' own feeds (and two French border networks), so its catalogue isn't read."""
    return [Feed("gtfs-be", GTFS_BE)]


ATTRIBUTION = [
    OSM_ATTRIBUTION,
    PROTOMAPS_ATTRIBUTION,
    {"text": "Income: Statbel (Directorate-general Statistics - Statistics Belgium), fiscal statistics on income by "
             "statistical sector (CC BY 4.0). homearea.info ranks the median net taxable income per declaration into "
             "tenths; Statbel doesn't endorse this site.",
     "url": "https://statbel.fgov.be/en/open-data/fiscal-statistics-income-statistical-sector"},
    {"text": "Neighbourhood boundaries: Statbel, statistical sectors 2026 (CC BY 4.0)",
     "url": "https://statbel.fgov.be/en/open-data/statistical-sectors-2026"},
    {"text": "Addresses and postcodes: BeST Address, BOSA and the Flemish, Brussels and Walloon regions (CC BY 4.0)",
     "url": "https://opendata.bosa.be"},
    {"text": "Timetables: GTFS.be, from SNCB/NMBS, De Lijn, TEC and STIB/MIVB", "url": "https://gtfs.be", "feeds": ["gtfs-be"]},
    WALKABILITY_ATTRIBUTION,
]

COUNTRY = Country(
    id="be",
    name="Belgium",
    bbox=BBOX,
    default_view={"center": [4.5, 50.55], "zoom": 7},
    osm=[OSM_BE],
    profile="be",
    # 2: the country; 4: the three regions; 6: provinces; 8: municipalities
    admin_levels=(2, 4, 6, 8),
    show_level=6,
    home="België / Belgique / Belgien",
    zones=zones_be.build_zones,
    attribution=ATTRIBUTION,
    units="metric",
    locale="en-GB",
    postcode=PostcodeFormat(pattern=r"\d{4}", shard=2, position="before-town"),
    postcodes=postcodes,
    language="be",  # Dutch, French and German street names in one country (LANGUAGES in app/src/geocode.ts)
    country_names=("Belgium", "België", "Belgie", "Belgique", "Belgien", "BE"),
    address_points=ADDRESS_POINTS,
    feeds=feeds,
    holidays="BE",
    timezone="Europe/Brussels",
    mode_labels={"train": "Train, metro & tram"},
    portals=["immoweb"],
    home_links=[],
    listings=None,
    basemap_max_zoom=13,
)
REGION = COUNTRY.region
build_zones, build_roads, build_walkability, build_geocode, build_basemap, build_transit, build_manifest = COUNTRY.steps()
