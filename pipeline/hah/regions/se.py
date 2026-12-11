"""Sweden: the whole country as one region (2026-12-08).

Sources and why: ``docs/DATA-SOURCES.md``; the data: ``docs/DATA.md`` "Sweden". Decisions marked
(lead) were made by the lead session on 2026-12-08 for the owner to check.

- Neighbourhoods (lead): homearea.info's own score per DeSO, on the formula of Statistics
  Sweden's socio-economic index (low economic standard, pre-secondary education only, and
  long-term social assistance or unemployment; none a protected characteristic), which SCB
  publishes for 3,363 RegSO areas only; never call ours SCB's index. Worked out for the 6,160
  DeSO areas from SCB's DeSO tables (``zones/se.py``; CC0). Low income is SCB's ingredient
  exactly; education is read for ages 25 to 65, the band SCB publishes per DeSO (its index
  describes 20 to 64); the third has a stand-in (the unemployed as a share of people aged 20 to
  65), because nothing on long-term assistance or unemployment is published per DeSO. Added up
  to RegSO it correlates 0.997 with the published index.
- Area (lead): the country plus 25 km, as a ring (``scripts/make_country_area.py SWE --home
  10,55,25,69.5``): Sweden's rectangle holds much of Norway and Finland. Gotland and Öland are
  inside; so is the Danish shore of the Øresund (Copenhagen), without a neighbourhood figure.
- Roads, places, walkability, addresses: Geofabrik's Sweden extract. Drive profile ``se``
  (``roads/profiles.py``; untuned): where no limit is tagged, motorways 110, trunk roads 90,
  primary to tertiary 80 to 60, minor roads 50, residential streets 40 (Sweden's general limits:
  70 outside built-up areas unless signed, 50 inside, motorways 110).
- Addresses (lead): none besides OpenStreetMap, which has about 1.01 million of Sweden's roughly
  3.7 million addresses (27%). Lantmäteriet's register (Belägenhetsadress) is free but needs a
  Geotorget account and a legal review, so it is not read.
- Postcodes: five digits written "123 45", before the town. Points from GeoNames (18,887 codes
  but only 1,613 distinct points: a code sits at its town's point, so it finds the town, not the
  street). No open national file exists.
- Timetables (lead): Samtrafiken's GTFS Sverige 2, the national feed (75 operators: SJ, SL,
  Västtrafik, Skånetrafiken, every county's, FlixBus, ferries; CC0), from api.resrobot.se, which
  answers without a key although Trafiklab documents one. The Mobility Database keeps the same
  file (``GTFS_MIRROR``) should that change. Trafiklab's feeds that do need a key (GTFS Sweden
  3, GTFS Regional) are not read, and nothing else is taken from the catalogue: every other
  Swedish feed is one operator's part of this one. FlixBus has no feed of its own for Sweden.
- Homes (lead): a box link to HomeQ for rentals (the page reads ``min_lat``, ``max_lat``,
  ``min_lng`` and ``max_lng`` from its address, with or without ``zoom``; its search API
  answered a box without one on 2026-12-08). Nothing verified for buying: Hemnet and Booli
  refuse plain requests.
"""

from __future__ import annotations

from ..sources import Source, fetch
from ..transit import Feed
from ..zones import se as zones_se
from .country import (GEONAMES_ATTRIBUTION, OSM_ATTRIBUTION, PROTOMAPS_ATTRIBUTION, WALKABILITY_ATTRIBUTION, Country,
                      PostcodeFormat, geofabrik, geonames_postcodes, read_geonames_postcodes)

# The country plus 25 km (48 corners; make_country_area.py SWE --home 10,55,25,69.5). Its bounds,
# [10.58, 55.0, 24.88, 69.42], are the region's box.
AREA = [
    [10.68, 58.16], [10.58, 59.21], [11.84, 60.48], [11.51, 61.71], [11.63, 62.2], [11.21, 63.3],
    [11.62, 63.84], [12.82, 64.51], [13.66, 65.3], [13.9, 66.42], [15.42, 67.13], [15.34, 67.67],
    [17.66, 68.85], [20.03, 69.42], [21.35, 69.32], [23.57, 68.61], [24.39, 68.1], [24.51, 67.19],
    [24.85, 66.84], [24.56, 66.39], [24.88, 65.88], [24.73, 65.51], [22.36, 64.96], [22.16, 64.78],
    [22.37, 64.29], [21.69, 63.94], [21.38, 63.4], [19.22, 62.77], [18.13, 61.91], [18.26, 61.59],
    [17.94, 61.17], [18.9, 60.75], [19.79, 59.75], [19.35, 58.99], [19.93, 58.38], [19.91, 57.85],
    [19.53, 57.48], [19.52, 57.16], [18.55, 56.58], [17.38, 56.43], [16.72, 55.86], [15.12, 55.57],
    [14.42, 55.03], [12.68, 55.0], [12.21, 55.35], [12.32, 55.65], [11.89, 56.2], [11.94, 56.61],
]
BBOX = [10.58, 55.0, 24.88, 69.42]

OSM_SE = geofabrik("europe/sweden")
POSTCODES = geonames_postcodes("SE")

GTFS_SVERIGE_2 = Source(
    key="transit/se/gtfs-sverige-2.zip",
    url="https://api.resrobot.se/gtfs/sweden.zip",
    licence="CC0 1.0",
    attribution="Samtrafiken, GTFS Sverige 2 (timetables of every Swedish operator), via Trafiklab",
)
#: the Mobility Database's copy of the same file (the same size on 2026-12-08), keyless: point
#: ``GTFS_SVERIGE_2`` here if api.resrobot.se starts asking for the key Trafiklab documents
GTFS_MIRROR = "https://files.mobilitydatabase.org/mdb-2661/latest.zip"

# HomeQ (rental flats let by landlords themselves) takes a box in its search page's address.
HOME_LINKS = [
    {"name": "HomeQ: homes to rent",
     "url": "https://www.homeq.se/search?min_lat={south}&max_lat={north}&min_lng={west}&max_lng={east}", "shape": "box"},
]


def feeds() -> list[Feed]:
    """The national feed: every operator in one file, FlixBus and the long-distance coaches too."""
    return [Feed("sverige", GTFS_SVERIGE_2)]


def postcodes():
    """GeoNames' points ("111 22": the build keeps the digits)."""
    return read_geonames_postcodes(fetch(POSTCODES), BBOX)


ATTRIBUTION = [
    OSM_ATTRIBUTION,
    PROTOMAPS_ATTRIBUTION,
    {"text": "Socio-economic conditions: Statistics Sweden (SCB), tables TAB6685, TAB6534 and TAB6680 for 2024 (CC0). "
             "homearea.info's own score for each DeSO area, on the formula of SCB's socio-economic index, ranked into "
             "tenths; SCB publishes its index for larger areas only and doesn't endorse this site.",
     "url": "https://www.statistikdatabasen.scb.se/"},
    {"text": "Neighbourhood boundaries: Statistics Sweden (SCB), DeSO 2025 (CC0)",
     "url": "https://www.scb.se/vara-tjanster/oppna-data/oppna-geodata/demografiska-statistikomraden-deso/"},
    GEONAMES_ATTRIBUTION,
    {"text": "Timetables: Samtrafiken, GTFS Sverige 2 (CC0), via Trafiklab", "url": "https://www.trafiklab.se/api/gtfs-datasets/gtfs-sverige-2/",
     "feeds": ["sverige"]},
    WALKABILITY_ATTRIBUTION,
]

COUNTRY = Country(
    id="se",
    name="Sweden",
    bbox=BBOX,
    area=AREA,
    default_view={"center": [16.0, 62.0], "zoom": 4.2},
    osm=[OSM_SE],
    profile="se",  # Sweden's own defaults (roads/profiles.py)
    # 2: Sverige (the home area); 4: län (county, 21); 7: kommun (290). 6 is sameby, not for search.
    admin_levels=(2, 4, 7),
    show_level=4,
    home="Sverige",
    zones=zones_se.build_zones,
    attribution=ATTRIBUTION,
    units="metric",
    locale="en-GB",
    postcode=PostcodeFormat(pattern=r"\d{3}\s?\d{2}", shard=2, position="before-town"),
    postcodes=postcodes,
    language="sv",
    country_names=("Sweden", "Sverige", "SE"),
    address_points=None,
    feeds=feeds,
    holidays="SE",
    timezone="Europe/Stockholm",
    mode_labels={"train": "Train, metro & tram"},
    portals=[],
    home_links=HOME_LINKS,
    # rentals on the map: the listings service asks HomeQ for the drawn area's box
    # (listings/hah_listings/adapters/homeq.py). Nothing for sale: Hemnet and Booli refuse plain requests
    listings={"url": "https://listings.homearea.info", "channels": ["rent"], "source": "homeq"},
    # cut to Sweden's own land, in three files by zoom: to z11 310 MB, z12 270 MB, z13 412 MB
    # (dry runs, 2026-12-08; one file may be 500 MB)
    basemap_max_zoom=13,
    basemap_outline=("SWE", (10.0, 55.0, 25.0, 69.5)),
    basemap_bands=(12, 13),
)
REGION = COUNTRY.region
build_zones, build_roads, build_walkability, build_geocode, build_basemap, build_transit, build_manifest = COUNTRY.steps()
