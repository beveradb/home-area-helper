"""Northern Ireland, with the border counties people commute across (2026-12-08).

Sources and why: ``docs/DATA-SOURCES.md``; the data: ``docs/DATA.md`` "Northern Ireland".
Decisions marked (lead) were made by the lead session on 2026-12-08 for the owner to check.

- Neighbourhoods (lead): the Northern Ireland Multiple Deprivation Measure 2017 per Small Area
  (4,537), overall and its seven domains (``zones/nir.py``; NISRA, OGL). The Health and
  Employment domains have disability-related ingredients, as England's do: kept, as in the Great
  Britain region, for consistency.
- Box: Northern Ireland and the country just over the border (Letterkenny, Donegal town,
  Monaghan, Cavan, Dundalk), so that Derry, Strabane, Enniskillen and Newry see both sides.
  Rathlin Island is inside. The measure stops at the border. (The box's north-east corner also
  holds the tip of Kintyre, which the island's OpenStreetMap extract doesn't cover: it is blank.)
- Roads, places, walkability, addresses: Geofabrik's "Ireland and Northern Ireland" extract (the
  Great Britain one leaves Northern Ireland out), clipped to the box. Miles and the UK's national
  limits: the "gb" road profile. No open address register exists (Pointer is licensed).
- Admin areas, read from the extract: Northern Ireland itself is level 4 ("Northern Ireland /
  Tuaisceart Éireann"), its 11 districts level 7. **The six counties people write ("Lisburn,
  County Antrim") are mapped as ``boundary=historic``**, which ``AdminAreas`` doesn't read (it
  takes ``boundary=administrative`` only), so a place is shown with its district for now
  ("Lisburn and Castlereagh District"). Level 6 is kept for the Republic's counties over the
  border ("County Donegal"), which are administrative.
- Postcodes (lead): BT postcodes in the UK layout, their points from GeoNames' ``GB_full``
  (CC BY 4.0 as GeoNames states it; about 49,000 BT codes). Code-Point Open stops at Great
  Britain. The ONS Postcode Directory has more (50,148) and better points, but its BT rows carry
  Land & Property Services' licence for internal business use only: not used, for the owner to
  decide.
- Timetables (lead): none yet. Translink publishes TransXChange, not GTFS, and nothing in the build
  reads that. The Republic's national feed (the National Transport Authority's ``GTFS_All``, the
  same cached file as the Ireland region) reaches the box almost only with the border counties'
  own buses, which would switch "Bus" on with nothing behind it in Belfast: it is kept in
  ``FEEDS`` for a converter to join, and not used.
- Homes: on our map from PropertyPal (the API behind its map, the cell's box;
  ``listings/hah_listings/adapters/propertypal.py``; limits in docs/DATA-SOURCES.md). Rightmove
  and OnTheMarket take the drawn-area link but list almost nothing here (5 and 2 homes for sale
  in Greater Belfast), so they aren't offered.
"""

from __future__ import annotations

from collections.abc import Iterator

from ..sources import Source, fetch
from ..transit import Feed
from ..zones import nir as zones_nir
from .country import (GEONAMES_ATTRIBUTION, OSM_ATTRIBUTION, PROTOMAPS_ATTRIBUTION, WALKABILITY_ATTRIBUTION, Country,
                      geofabrik, geonames_postcodes, read_geonames_postcodes)

BBOX = [-8.3, 53.9, -5.3, 55.4]

OSM_IRELAND = geofabrik("europe/ireland-and-northern-ireland")
#: every UK postcode (1.8 million rows, 15 MB zipped); only the BT ones are kept
POSTCODES = geonames_postcodes("GB", full=True)

# The Republic's national feed: the same cache file the Ireland region reads (``regions/ie.py``).
NTA = Source(key="transit/ie/nta-all.zip", url="https://www.transportforireland.ie/transitData/Data/GTFS_All.zip",
             licence="CC BY 4.0", attribution="National Transport Authority (Transport for Ireland)")
FEEDS = [Feed("nta", NTA)]


def postcodes() -> Iterator[tuple[str, float, float]]:
    """``(code, lon, lat)`` for the BT postcodes in GeoNames' UK file, read as it streams."""
    return (row for row in read_geonames_postcodes(fetch(POSTCODES), BBOX) if row[0].upper().startswith("BT"))


ATTRIBUTION = [
    OSM_ATTRIBUTION,
    PROTOMAPS_ATTRIBUTION,
    {"text": "Northern Ireland Multiple Deprivation Measure 2017 (NISRA, OGL v3). homearea.info ranks its Small Areas "
             "into tenths; NISRA doesn't endorse this site.", "url": zones_nir.INDEX_URL},
    {"text": "Neighbourhood boundaries: NISRA Small Areas, © Crown copyright and database right (OGL v3)",
     "url": "https://www.nisra.gov.uk/support/geography/northern-ireland-small-areas"},
    GEONAMES_ATTRIBUTION,
    WALKABILITY_ATTRIBUTION,
]

COUNTRY = Country(
    id="nir",
    name="Northern Ireland",
    bbox=BBOX,
    default_view={"center": [-6.7, 54.65], "zoom": 7.3},
    osm=[OSM_IRELAND],
    profile="gb",
    # 4: Northern Ireland; 6: the Republic's counties over the border; 7: Northern Ireland's 11 districts
    admin_levels=(4, 6, 7),
    show_level=7,
    home="Northern Ireland / Tuaisceart Éireann",
    zones=zones_nir.build_zones,
    attribution=ATTRIBUTION,
    units="imperial",
    locale="en-GB",
    postcode="uk",
    postcodes=postcodes,
    country_names=("Northern Ireland", "N. Ireland", "NI", "UK", "United Kingdom"),
    # No timetables yet. Translink publishes TransXChange, not GTFS, and the Republic's national feed
    # (FEEDS) reaches the box almost only with local buses in its border counties (1,370 of 1,442
    # connections on 2026-12-08), which would switch "Bus" on with nothing behind it in Belfast.
    # Next: a TransXChange converter (docs/DATA-SOURCES.md, Northern Ireland).
    feeds=None,
    holidays="GB",
    holidays_subdiv="NIR",
    timezone="Europe/London",
    mode_labels={"train": "Train"},
    portals=[],
    home_links=[],
    listings={"url": "https://listings.homearea.info", "channels": ["rent", "buy"], "source": "propertypal"},
    basemap_max_zoom=14,
)
REGION = COUNTRY.region
build_zones, build_roads, build_walkability, build_geocode, build_basemap, build_transit, build_manifest = COUNTRY.steps()
