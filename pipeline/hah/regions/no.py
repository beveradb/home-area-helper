"""Norway: the mainland and its coastal islands as one region (2026-12-08).

Sources and why: ``docs/DATA-SOURCES.md``; the data: ``docs/DATA.md`` "Norway". Decisions marked
(lead) were made by the lead session on 2026-12-08 for the owner to check.

- Neighbourhoods (lead): the income after tax of the middle household per delområde, from
  Statistics Norway's table 06944, ranked into tenths (``zones/no.py``; CC BY 4.0). Norway has no
  deprivation index, and nothing else that is open goes below the kommune. One indicator
  (``income``), no overall one. The split by household type (family status) is not read.
  Boundaries: Kartverket's grunnkretser joined into delområder (CC BY 4.0).
- Area (lead): the country plus 25 km, as a ring (``scripts/make_country_area.py NOR --home
  4,57.5,31.5,71.5``): Norway's rectangle holds half of Sweden and much of Finland. Svalbard and
  Jan Mayen are outside it.
- Roads, places, walkability: Geofabrik's Norway extract, with the ``no`` drive profile
  (``roads/profiles.py``; untuned): where no limit is tagged, motorways 110, trunk roads 85,
  primary to tertiary 75 to 55, minor roads 50, residential streets 40 (Norway's general limits:
  50 in town, 80 outside, motorways 90 to 110 as signed).
- Addresses (lead): Kartverket's Matrikkelen Adresse, the official register (CC BY 4.0), read
  as published: one semicolon-separated file in a zip, coordinates in ETRS89 degrees. Streets are
  written in their own case ("Henriks vei") and post towns in capitals ("OSLO"): the towns alone
  are title-cased (``title_city``). Ålesund (1508) and Lom (3434) are held out for the search answer key.
- Postcodes: four digits before the post town ("0150 Oslo"), each at the middle of its
  addresses in the register.
- Timetables (lead): Entur's national feed (every operator: trains, Oslo's metro, trams, buses,
  ferries, express coaches and FlixBus; NLOD). No other feed is read. The feed files the express
  coaches (NOR-WAY, Vy Buss, FlixBus) as buses, so they ride as buses and "Coach" is not offered.
- Homes (lead): FINN.no takes the drawn area in a link (``portals=["finn"]``; the link is built
  in ``engine/src/portals.ts``). No listings service for now.
"""

from __future__ import annotations

from ..address_points import AddressPoints
from ..sources import Source
from ..transit import Feed
from ..zones import no as zones_no
from .country import (OSM_ATTRIBUTION, PROTOMAPS_ATTRIBUTION, WALKABILITY_ATTRIBUTION, Country, PostcodeFormat, geofabrik,
                      register_postcodes)

# The country plus 25 km (47 corners; make_country_area.py NOR --home 4,57.5,31.5,71.5). Its
# bounds, [3.92, 57.63, 31.97, 71.59], are the region's box.
AREA = [
    [3.92, 61.01], [4.56, 62.54], [7.87, 64.1], [9.14, 64.25], [10.2, 65.27], [10.99, 65.48],
    [11.16, 66.0], [13.15, 67.37], [12.09, 67.52], [12.16, 68.23], [14.58, 69.43], [17.58, 70.09],
    [18.74, 70.7], [20.95, 70.71], [21.5, 71.09], [24.55, 71.59], [28.56, 71.54], [30.74, 71.1],
    [31.97, 70.49], [31.61, 69.23], [29.45, 68.6], [28.48, 68.62], [28.0, 68.92], [28.01, 69.36],
    [26.96, 69.43], [26.53, 68.7], [25.27, 68.12], [22.17, 68.25], [21.49, 68.61], [20.4, 67.92],
    [18.99, 68.01], [18.4, 67.56], [17.46, 67.55], [17.12, 66.77], [15.45, 65.73], [14.8, 64.68],
    [14.78, 63.88], [12.97, 63.4], [12.98, 61.96], [13.61, 61.29], [13.17, 59.93], [11.92, 58.45],
    [10.61, 58.61], [8.33, 57.64], [6.31, 57.63], [5.15, 58.2], [4.55, 58.94],
]
BBOX = [3.92, 57.63, 31.97, 71.59]

OSM_NO = geofabrik("europe/norway")

#: kommuner kept out of the street index, for the search answer key: Ålesund (a town of 67,000;
#: 22,133 addresses) and Lom (a mountain kommune of 2,200 people; 2,020 addresses)
HELD_OUT_KOMMUNER = frozenset({"1508", "3434"})

ADDRESS_POINTS = AddressPoints(
    source=Source(
        key="no/Basisdata_0000_Norge_4258_MatrikkelenAdresse_CSV.zip",
        url="https://nedlasting.geonorge.no/geonorge/Basisdata/MatrikkelenAdresse/CSV/Basisdata_0000_Norge_4258_MatrikkelenAdresse_CSV.zip",
        licence="CC BY 4.0",
        attribution="Kartverket, Matrikkelen - Adresse",
    ),
    schema="csv",
    delimiter=";",
    member=".csv",
    # post towns are in capitals ("OSLO"); streets are not, and title-casing them is the price
    title_city=True,
    # in the 4258 file "Øst" is the longitude and "Nord" the latitude, in degrees
    columns={"street": "adressenavn", "number": "nummer", "letter": "bokstav", "lon": "Øst", "lat": "Nord",
             "city": "poststed", "postcode": "postnummer"},
    hold_out={"kommunenummer": HELD_OUT_KOMMUNER},
)

ENTUR = Source(
    key="transit/no/entur.zip",
    url="https://storage.googleapis.com/marduk-production/outbound/gtfs/rb_norway-aggregated-gtfs-basic.zip",
    licence="NLOD (Norsk lisens for offentlige data)",
    attribution="Entur (timetables of every Norwegian operator)",
)


def feeds() -> list[Feed]:
    """Entur's national feed: every operator in one file, FlixBus and the express coaches too."""
    return [Feed("entur", ENTUR)]


def postcodes():
    """Every postcode of the register, held-out kommuner too (the build puts each at the middle of
    its addresses)."""
    return register_postcodes(ADDRESS_POINTS, BBOX)


ATTRIBUTION = [
    OSM_ATTRIBUTION,
    PROTOMAPS_ATTRIBUTION,
    {"text": "Household income: Statistisk sentralbyrå (Statistics Norway), table 06944, median income after tax by "
             "delområde (CC BY 4.0). homearea.info ranks the areas into tenths; Statistics Norway doesn't endorse this site.",
     "url": "https://www.ssb.no/statbank/table/06944"},
    {"text": "Neighbourhood boundaries: © Kartverket, Statistiske enheter grunnkretser (CC BY 4.0), joined into delområder "
             "by homearea.info", "url": "https://www.kartverket.no"},
    {"text": "Addresses and postcode points: © Kartverket, Matrikkelen - Adresse (CC BY 4.0)", "url": "https://www.kartverket.no"},
    WALKABILITY_ATTRIBUTION,
]

COUNTRY = Country(
    id="no",
    name="Norway",
    bbox=BBOX,
    area=AREA,
    default_view={"center": [13.0, 64.5], "zoom": 4.2},
    osm=[OSM_NO],
    profile="no",
    # 2: the country (``home`` must be an area at a level that is read, or every place counts as
    # abroad); 4: fylke (county); 7: kommune. Norway has no level 8.
    admin_levels=(2, 4, 7),
    show_level=4,
    home="Norge",
    zones=zones_no.build_zones,
    attribution=ATTRIBUTION,
    units="metric",
    locale="en-GB",
    postcode=PostcodeFormat(pattern=r"\d{4}", shard=2, position="before-town"),
    postcodes=postcodes,
    language="nb",
    country_names=("Norway", "Norge", "Noreg", "NO"),
    address_points=ADDRESS_POINTS,
    feeds=feeds,
    holidays="NO",
    timezone="Europe/Oslo",
    mode_labels={"train": "Train, metro & tram"},
    portals=["finn"],
    home_links=[],
    listings=None,
    # cut to Norway's own land (the box's basemap is 1.4 GB at z12), in three files by zoom: to
    # z11, z12 and z13 are about 250, 240 and 460 MB (dry runs, 2026-12-08; one file may be 500 MB)
    basemap_max_zoom=13,
    basemap_outline=("NOR", (4.0, 57.5, 31.5, 71.5)),
    basemap_bands=(12, 13),
)
REGION = COUNTRY.region
build_zones, build_roads, build_walkability, build_geocode, build_basemap, build_transit, build_manifest = COUNTRY.steps()
