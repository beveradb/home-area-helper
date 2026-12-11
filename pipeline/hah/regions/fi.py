"""Finland: the mainland and Åland as one region (2026-12-08).

Sources and why: ``docs/DATA-SOURCES.md``; the data: ``docs/DATA.md`` "Finland". Decisions marked
(lead) were made by the lead session on 2026-12-08 for the owner to check.

- Neighbourhoods (lead): homearea.info's own economic-hardship index per postcode area, from
  Statistics Finland's Paavo postal code area statistics 2026 (``zones/fi.py``; CC BY 4.0).
  Finland has no deprivation index, and nothing finer is open (the 250 m grid is paid). Overall,
  income, education and employment; nothing about age, sex, household type, language or origin.
  Postcode areas are coarse in the cities (a Helsinki area has about 7,600 people).
- Area (lead): the country plus 25 km, as a ring. Natural Earth keeps Åland as its own country,
  so the ring is ``scripts/make_country_area.py``'s for Finland and Åland together (FIN and ALD
  joined, ``--home 19,59.5,32,70.2``): Finland's rectangle holds a lot of Sweden, Russia and
  Estonia.
- Roads, places, walkability: Geofabrik's Finland extract. Drive profile ``fi``
  (``roads/profiles.py``; untuned): where no limit is tagged, motorways 100 (the winter limit;
  120 in summer), trunk roads 90, primary to tertiary 80 to 60, minor roads 50, residential
  streets 40 (Finland's general limits: 50 in built-up areas, 80 outside them).
- Places are written with their municipality ("Kallio, Helsinki"): OpenStreetMap level 8, with
  the region (maakunta, level 4) above it. Level 2 is read as well because ``home`` has to name
  an area at one of the levels read: the country is "Suomi / Finland" there (checked on relation
  54224), and nothing else covers both the mainland and Åland (level 3 splits them).
- Addresses (lead): OpenStreetMap only for now. The open register is Syke's Ryhti building
  addresses (3.88 million points, CC BY 4.0), but it is a paged service in projected coordinates
  with no bulk file, so it needs a converter first (see the report, ``fi-impl.md``).
- Postcodes (lead): five digits before the post town ("00100 Helsinki"), one point inside each
  of Paavo's 3,018 postcode areas. PO-box and company codes (about 590 more, in GeoNames) are
  not in it.
- Timetables: Fintraffic's national feed, compiled daily from the national access point (184
  source feeds: VR's trains, HSL, Föli, Nysse, the Waltti cities, coaches, ferries; CC BY 4.0).
  No other feed is read: the operators the Mobility Database lists for Finland (HSL, Föli, Nysse,
  the Waltti cities) are in it already, and reading both would count them twice. FlixBus publishes no feed for Finland of its own.
- Homes (lead): no link template yet. Oikotie, Etuovi and Vuokraovi take a municipality or a
  postcode in a link, not a point, a box or a drawn area, so ``home_links`` is empty; a listings
  adapter (Oikotie's and Vuokraovi's searches carry coordinates) is a later job.
"""

from __future__ import annotations

from ..sources import Source
from ..transit import Feed
from ..zones import fi as zones_fi
from .country import OSM_ATTRIBUTION, PROTOMAPS_ATTRIBUTION, WALKABILITY_ATTRIBUTION, Country, PostcodeFormat, geofabrik

# Finland and Åland plus 25 km (46 corners; make_country_area.py for FIN and ALD joined, --home
# 19,59.5,32,70.2). Its bounds are the region's box.
AREA = [
    [18.93, 60.33], [19.59, 60.76], [20.57, 60.74], [20.82, 61.66], [20.4, 62.56], [20.52, 63.51],
    [22.75, 64.2], [23.73, 64.78], [24.14, 65.37], [23.01, 66.11], [22.91, 66.48], [23.14, 66.76],
    [22.7, 67.38], [22.71, 67.8], [20.03, 68.76], [19.83, 68.96], [19.92, 69.25], [21.36, 69.69],
    [22.16, 69.59], [22.99, 69.09], [24.62, 69.1], [24.93, 69.21], [25.26, 69.88], [25.9, 70.21],
    [27.56, 70.46], [29.64, 70.0], [30.1, 69.64], [30.11, 69.32], [29.37, 68.49], [30.76, 67.77],
    [30.59, 67.31], [29.94, 66.92], [30.79, 65.89], [30.79, 65.53], [30.51, 65.33], [31.22, 64.33],
    [31.07, 63.74], [32.23, 62.98], [31.77, 62.25], [28.08, 60.16], [26.01, 59.81], [23.12, 59.42],
    [22.2, 59.47], [21.83, 59.72], [20.82, 59.51], [19.18, 59.81],
]
BBOX = [18.93, 59.42, 32.23, 70.46]

OSM_FI = geofabrik("europe/finland")

FINTRAFFIC = Source(
    key="transit/fi/fintraffic.zip",
    url="https://mobility.mobility-database.fintraffic.fi/static/finland_gtfs.zip",
    licence="CC BY 4.0",
    attribution="Fintraffic, national GTFS database dump (timetables of every Finnish operator)",
)


def feeds() -> list[Feed]:
    """Fintraffic's national feed: every operator in one file (516 MB; its stop times are 2.6 GB
    unpacked while the step reads them)."""
    return [Feed("fintraffic", FINTRAFFIC)]


def postcodes():
    """One point inside each of Paavo's postcode areas (``zones/fi.py``)."""
    return zones_fi.postcode_points()


ATTRIBUTION = [
    OSM_ATTRIBUTION,
    PROTOMAPS_ATTRIBUTION,
    {"text": "Economic hardship, income, education and employment: homearea.info's own figures from Statistics Finland's "
             "Paavo postal code area statistics 2026 (CC BY 4.0). homearea.info combines and ranks them; Statistics "
             "Finland doesn't endorse this site.", "url": zones_fi.PAAVO_URL},
    {"text": "Postcode areas and postcode points: Statistics Finland, postal code area boundaries 2026 (CC BY 4.0)",
     "url": zones_fi.PAAVO_URL},
    {"text": "Timetables: Fintraffic, national GTFS database (CC BY 4.0)", "url": "https://www.fintraffic.fi", "feeds": ["fintraffic"]},
    WALKABILITY_ATTRIBUTION,
]

COUNTRY = Country(
    id="fi",
    name="Finland",
    bbox=BBOX,
    area=AREA,
    default_view={"center": [25.5, 62.5], "zoom": 4.5},
    osm=[OSM_FI],
    profile="fi",  # Finland's own defaults (roads/profiles.py)
    # 2: the country (for ``home``); 4: maakunta (region); 8: kunta (municipality)
    admin_levels=(2, 4, 8),
    show_level=8,
    home="Suomi / Finland",
    zones=zones_fi.build_zones,
    attribution=ATTRIBUTION,
    units="metric",
    locale="en-GB",
    postcode=PostcodeFormat(pattern=r"\d{5}", shard=2, position="before-town"),
    postcodes=postcodes,
    language="fi",
    country_names=("Finland", "Suomi", "FI"),
    address_points=None,
    feeds=feeds,
    holidays="FI",
    timezone="Europe/Helsinki",
    mode_labels={"train": "Train, metro & tram"},
    portals=[],
    home_links=[],
    # homes on the map: the listings service asks Oikotie by the postcodes the area touches
    # (listings/hah_listings/adapters/oikotie.py; it places nothing itself: Oikotie gives coordinates)
    listings={"url": "https://listings.homearea.info", "channels": ["rent", "buy"], "source": "oikotie"},
    # cut to Finland's own land (with Åland), in two files by zoom: to z12 310 MB, z13 252 MB
    # (dry runs, 2026-12-08; one file may be 500 MB)
    basemap_max_zoom=13,
    basemap_outline=("FIN+ALD", (19.0, 59.5, 32.0, 70.2)),
    basemap_bands=(13,),
)
REGION = COUNTRY.region
build_zones, build_roads, build_walkability, build_geocode, build_basemap, build_transit, build_manifest = COUNTRY.steps()
