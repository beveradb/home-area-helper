"""Ireland (the Republic): one region whose box is the whole island (2026-12-08).

Sources and why: ``docs/DATA-SOURCES.md``; the data: ``docs/DATA.md`` "Ireland". Decisions marked
(lead) were made by the lead session on 2026-12-08 for the owner to check.

- Box (lead): the whole island, because people commute across the border. Roads, places,
  walkability and the map cover Northern Ireland too; the neighbourhood measure covers the
  Republic only (Northern Ireland is its own region on this site, ``nir``).
- Neighbourhoods: the Pobal HP Deprivation Index 2022 per Small Area (Andrew, 2026-12-08: use
  the published index), with a short caution beside it (it counts lone parents and age
  dependency), and education and employment from the CSO's Census 2022 Small Area Population
  Statistics (CC BY 4.0) beside it (``zones/ie.py``). Pobal serves the Small Area scores in a
  public layer that states no licence (its Electoral Division files are CC BY 4.0): credited to
  Pobal and the authors; Andrew to confirm. It replaced the own economic-hardship index the
  region first shipped with (rank correlation 0.916).
- Roads, places, walkability, addresses: Geofabrik's "Ireland and Northern Ireland" extract
  (it has no separate file for either). In it the country is ``Éire / Ireland`` at admin level
  2, Northern Ireland is at 4, the provinces at 5 (not kept: nobody writes them in an address,
  and Ulster crosses the border), the 26 counties at 6 ("County Meath": what is shown after a
  place name). Level 7 mixes the Republic's city and county councils with Northern Ireland's
  eleven districts, so it is not kept: a place in the north has "Northern Ireland / Tuaisceart
  Éireann" from level 4 among its names, shows no county, and ranks after one at home.
- Addresses (lead): none beyond OpenStreetMap. Eircode's and GeoDirectory's databases are sold;
  OSM has a house number for about one dwelling in six, and rural addresses often have neither
  number nor street (townlands).
- Postcodes (lead): Eircode routing keys only (the first three characters: "D02", "F12", and
  "D6W"), 139 points from GeoNames. No open file has whole Eircodes; the app falls back to a
  code's routing key, so "D02 X285" finds D02's point.
- Timetables (lead): the National Transport Authority's ``GTFS_All.zip`` (CC BY 4.0): every
  operator it licenses (Dublin Bus, Bus Éireann, Go-Ahead, Irish Rail with the DART, Luas, TFI
  Local Link, private coaches) and the cross-border services to Belfast and Derry. FlixBus
  publishes no feed for Ireland (``gtfs_generic_ie.zip`` answers 403, 2026-12-08). Translink's
  services inside Northern Ireland are not here (see the ``nir`` region).
- Homes: on our map from Daft.ie (its app gateway, a circle round each cell), PropertyPal when
  Daft is paused or out of budget (``listings/hah_listings/adapters/daft.py``, ``chained.py``;
  limits in docs/DATA-SOURCES.md). Daft's web pages refuse plain requests; going round a block
  is Andrew's standing yes with strict limits of our own (2026-12-08). No site takes a drawn area
  in a link.
"""

from __future__ import annotations

from ..sources import Source, fetch
from ..transit import Feed
from ..zones import ie as zones_ie
from .country import (GEONAMES_ATTRIBUTION, OSM_ATTRIBUTION, PROTOMAPS_ATTRIBUTION, WALKABILITY_ATTRIBUTION, Country,
                      PostcodeFormat, geofabrik, geonames_postcodes, read_geonames_postcodes)

BBOX = [-10.7, 51.3, -5.3, 55.5]

OSM_IE = geofabrik("europe/ireland-and-northern-ireland")
POSTCODES = geonames_postcodes("IE")
NTA_GTFS = Source(
    key="transit/ie/nta-all.zip",
    url="https://www.transportforireland.ie/transitData/Data/GTFS_All.zip",
    licence="CC BY 4.0",
    attribution="National Transport Authority (Transport for Ireland) timetables",
)


def feeds() -> list[Feed]:
    """The NTA's national feed: one file for every operator."""
    return [Feed("nta", NTA_GTFS)]


def postcodes():
    """Eircode routing keys (``D02``), one point each, from GeoNames."""
    return read_geonames_postcodes(fetch(POSTCODES), BBOX)


ATTRIBUTION = [
    OSM_ATTRIBUTION,
    PROTOMAPS_ATTRIBUTION,
    {"text": "Deprivation: Pobal HP Deprivation Index 2022 (Small Areas), by Trutz Haase and Jonathan Pratschke for "
             "Pobal. homearea.info ranks the Small Areas on its scores; Pobal doesn't endorse this site.",
     "url": zones_ie.POBAL_PAGE},
    {"text": "Education and employment: homearea.info's ranking of the Central Statistics Office's Census 2022 Small "
             "Area Population Statistics (CC BY 4.0); the CSO doesn't endorse this site.",
     "url": "https://www.cso.ie/en/census/census2022/census2022smallareapopulationstatistics/"},
    {"text": "Neighbourhood boundaries: Tailte Éireann, CSO Small Areas 2022 (CC BY 4.0)",
     "url": "https://data-osi.opendata.arcgis.com/datasets/9472cff586d74f2ba3c240d4344c5720"},
    {**GEONAMES_ATTRIBUTION, "text": "Eircode area points: GeoNames (CC BY 4.0)"},
    WALKABILITY_ATTRIBUTION,
]

COUNTRY = Country(
    id="ie",
    name="Ireland",
    bbox=BBOX,
    default_view={"center": [-8.0, 53.4], "zoom": 6},
    osm=[OSM_IE],
    profile="ie",
    # 2: Éire / Ireland (and the United Kingdom); 4: Northern Ireland; 6: the 26 counties
    admin_levels=(2, 4, 6),
    show_level=6,
    home="Éire / Ireland",
    zones=zones_ie.build_zones,
    attribution=ATTRIBUTION,
    units="metric",
    locale="en-GB",
    postcode=PostcodeFormat(pattern=r"(?:[AC-FHKNPRTV-Y]\d{2}|D6W)(?:\s?[0-9AC-FHKNPRTV-Y]{4})?", shard=3, areas=(3,),
                            position="end", label="Eircode", area_label="Eircode area"),
    postcodes=postcodes,
    country_names=("Ireland", "Éire", "Eire", "Republic of Ireland", "IE", "IRL", "Northern Ireland"),
    feeds=feeds,
    holidays="IE",
    timezone="Europe/Dublin",
    mode_labels={"train": "Train, DART & Luas"},
    portals=[],
    home_links=[],
    listings={"url": "https://listings.homearea.info", "channels": ["rent", "buy"], "source": "daft"},
    basemap_max_zoom=13,
)
REGION = COUNTRY.region
build_zones, build_roads, build_walkability, build_geocode, build_basemap, build_transit, build_manifest = COUNTRY.steps()
