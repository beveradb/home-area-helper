"""New Zealand: the North, South and Stewart Islands as one region (2026-12-08).

Sources and why: ``docs/DATA-SOURCES.md``; the data: ``docs/DATA.md`` "New Zealand". Decisions
marked (lead) were made by the lead session on 2026-12-08 for the owner to check.

- Neighbourhoods (lead): the University of Auckland's Index of Multiple Deprivation 2023 per
  SA2 area, overall and its seven domains (``zones/nz.py``; CC BY 4.0 NZ). NZDep2023 is not
  used: one of its nine ingredients is sole-parent families and only the combined figure is
  published. IMD23's Income domain counts the state's income-tested benefits per
  person (MSD's payments; not tax credits): a measure of income, kept.
- Box: the three main islands and the islands close to them (Great Barrier, Waiheke). The
  Chatham Islands (176.5° W, their own time zone), the Kermadecs and the subantarctic islands
  are outside it.
- Roads, places, walkability, addresses: Geofabrik's New Zealand extract. No address register
  for now (lead): OpenStreetMap has about 96% of LINZ's 2.44 million addresses (LINZ's were
  imported into it). A reader for LINZ's keyless ArcGIS service would be a paged fetch of
  about 1,220 requests into one cache file (see the report, ``nz-impl.md``).
- Postcodes: four digits, one point each from GeoNames (1,737 codes). NZ Post's own file isn't
  open, and LINZ's addresses carry no postcode.
- Timetables: no national feed. Nine regional councils' feeds from their own publishers, and
  through the Mobility Database's mirror whatever else it lists for the country: today
  Christchurch (the publisher's own URL needs a key), Horizons (Manawatū-Whanganui; the
  publisher's URL is gone) and the Mahu City Express coach. Suburban trains are in Auckland's
  and Wellington's feeds, the Te Huia train in Waikato's. InterCity coaches, KiwiRail's
  long-distance trains and the Cook Strait ferries publish no timetable feed.
- Homes: on our own map from homes.co.nz's gateway through the listings service (``listings``). No
  link template was verified in a browser, so ``home_links`` is empty.
"""

from __future__ import annotations

from ..sources import Source, fetch
from ..transit import Feed
from ..zones import nz as zones_nz
from .country import (GEONAMES_ATTRIBUTION, OSM_ATTRIBUTION, PROTOMAPS_ATTRIBUTION, WALKABILITY_ATTRIBUTION, Country,
                      PostcodeFormat, geofabrik, geonames_postcodes, mobility_feeds, read_geonames_postcodes)

BBOX = [166.3, -47.4, 178.7, -34.3]

OSM_NZ = geofabrik("australia-oceania/new-zealand")
POSTCODES = geonames_postcodes("NZ")


def _gtfs(feed_id: str, url: str, licence: str, attribution: str) -> Feed:
    return Feed(feed_id, Source(key=f"transit/nz/{feed_id}.zip", url=url, licence=licence, attribution=attribution))


# Read from their publishers (each answered without a key on 2026-12-08). Licences as the
# Mobility Database or Transitland records them; "not stated" where neither does.
PUBLISHERS = [
    _gtfs("at", "https://gtfs.at.govt.nz/gtfs.zip", "CC BY 4.0", "Auckland Transport"),
    _gtfs("metlink", "https://static.opendata.metlink.org.nz/v1/gtfs/full.zip",
          "Metlink's GTFS terms (metlink.org.nz/customer-services/general-transit-feed-specification)",
          "Metlink (Greater Wellington Regional Council)"),
    _gtfs("orc", "https://www.orc.govt.nz/transit/google_transit.zip", "CC BY 4.0", "Otago Regional Council (Orbus)"),
    _gtfs("busit", "https://wrcscheduledata.blob.core.windows.net/wrcgtfs/busit-nz-public.zip", "not stated",
          "Waikato Regional Council (BUSIT, Te Huia)"),
    _gtfs("baybus", "https://au-gtfs.remix.com/boprc-nz-public.zip", "CC BY 4.0", "Bay of Plenty Regional Council (Baybus)"),
    _gtfs("gobay", "https://data.trilliumtransit.com/gtfs/hbrc-nz/hbrc-nz.zip", "not stated", "Hawke's Bay Regional Council (goBay)"),
    _gtfs("citylink", "https://au-gtfs.remix.com/nrc-nz-public.zip", "not stated", "Northland Regional Council (CityLink Whangārei)"),
    _gtfs("ebus", "https://data.trilliumtransit.com/gtfs/nsn-nz/nsn-nz.zip", "not stated", "Nelson City Council (eBus)"),
    _gtfs("taranaki", "https://data.trilliumtransit.com/gtfs/trc-nz/trc-nz.zip", "not stated", "Taranaki Regional Council"),
]
#: the catalogue's entries for the feeds above (their mirrors are older copies of the same files)
FROM_PUBLISHER = ("mdb-1029", "mdb-1132", "mdb-983", "tld-6738", "mdb-1071", "mdb-2329", "tld-7899")


def feeds() -> list[Feed]:
    """The publishers' feeds, then every other active New Zealand feed in the Mobility Database
    (its mirror: no keys)."""
    return [*PUBLISHERS, *mobility_feeds(BBOX, ("NZ",), prefix="nz", skip_ids=FROM_PUBLISHER)]


def postcodes():
    return read_geonames_postcodes(fetch(POSTCODES), BBOX)


ATTRIBUTION = [
    OSM_ATTRIBUTION,
    PROTOMAPS_ATTRIBUTION,
    {"text": "New Zealand Index of Multiple Deprivation 2023 (IMD23): The University of Auckland, developed by Exeter et al. "
             "2017 (CC BY 4.0 NZ). homearea.info turns its deciles round so that 10 is the least deprived; the university "
             "doesn't endorse this site.", "url": "https://hgd.auckland.ac.nz/data/"},
    {"text": "Neighbourhood boundaries: Stats NZ, Statistical Area 2 2023 (CC BY 4.0), via the index's own file",
     "url": "https://www.stats.govt.nz"},
    GEONAMES_ATTRIBUTION,
    WALKABILITY_ATTRIBUTION,
]

COUNTRY = Country(
    id="nz",
    name="New Zealand",
    bbox=BBOX,
    default_view={"center": [173.0, -41.0], "zoom": 5},
    osm=[OSM_NZ],
    profile="nz",
    # 4: regions (regional councils and unitary authorities); 6: districts and cities
    admin_levels=(2, 4, 6),
    show_level=4,
    home="New Zealand / Aotearoa",
    zones=lambda out_dir: zones_nz.build_zones(out_dir, BBOX),
    attribution=ATTRIBUTION,
    units="metric",
    locale="en-GB",
    postcode=PostcodeFormat(pattern=r"\d{4}", shard=2, position="end"),
    postcodes=postcodes,
    country_names=("New Zealand", "NZ", "Aotearoa"),
    feeds=feeds,
    holidays="NZ",
    timezone="Pacific/Auckland",
    mode_labels={"train": "Train"},
    portals=[],
    home_links=[],
    # homes on the map: the listings service asks homes.co.nz's gateway for the drawn area
    # (listings/hah_listings/adapters/homesnz.py; docs/DATA-SOURCES.md)
    listings={"url": "https://listings.homearea.info", "channels": ["rent", "buy"], "source": "homesnz"},
    basemap_max_zoom=13,
)
REGION = COUNTRY.region
build_zones, build_roads, build_walkability, build_geocode, build_basemap, build_transit, build_manifest = COUNTRY.steps()
