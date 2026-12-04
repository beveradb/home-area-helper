"""North Carolina, the second US state (see ``us_sc.py``, the template).

Everything that is North Carolina's is in the ``STATE`` block and ``ADDRESS_POINTS``; the rest is
the same for any state. Unlike South Carolina, the region is clipped to a ring drawn around the
state (``area``) rather than to its rectangle: North Carolina is long and slanted, and its
rectangle takes in Atlanta, Athens and Columbia, none of them within 60 miles of the state line. Sources and why: ``docs/DATA-SOURCES.md``.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

from ..address_points import AddressPoints
from ..area import Area
from ..roads.extract import merge_and_clip
from ..sources import Source, cache_dir, fetch
from ..zones import acs
from ..zones.build import join_features, write_pmtiles

# ---- the state -------------------------------------------------------------------------
STATE = {
    "id": "us-nc",
    "name": "North Carolina",
    "fips": "37",  # Census state code: picks the ACS rows and the boundary file
    "code": "nc",  # the zones' "nation" code in the tileset and manifest
    # The state plus about 30 miles, so a commute to Rock Hill, Greenville SC, the Tri-Cities,
    # Danville, Norfolk or Myrtle Beach works: a ring around the state line, clockwise from the
    # north-west. Its bounds are the region's bbox.
    "area": [
        [-82.2, 37.05], [-75.2, 37.05], [-75.2, 35.0], [-76.2, 34.2], [-77.6, 33.4], [-79.0, 33.4],
        [-80.0, 34.3], [-81.3, 34.35], [-82.6, 34.6], [-83.3, 34.5], [-84.9, 34.5], [-84.9, 35.5],
        [-84.2, 36.0], [-83.2, 36.6],
    ],
    "defaultView": {"center": [-79.8, 35.4], "zoom": 6},
    # Geofabrik extracts the area touches: the state first, then its neighbours
    "extracts": ["north-carolina", "south-carolina", "georgia", "tennessee", "virginia"],
    "basemapMaxZoom": 13,
}
AREA = Area(STATE["area"])
STATE["bbox"] = AREA.bbox
# The state's address points: AddressNC, which NC OneMap (the state's Center for Geographic
# Information and Analysis) derives monthly from the counties' NG911 submissions and publishes as
# one file geodatabase (NENA field names, without ``AddNum_Pre``). "Free and unrestricted use"
# (nconemap.gov/pages/terms). Two counties are held out of the index: the search corpus's
# addresses come from them, so it's graded against points the index has never seen
# (app/corpus/search/README.md). Wayne has a city (Goldsboro) and an air base; Ashe is rural and
# in the mountains.
ADDRESS_POINTS = AddressPoints(
    source=Source(
        key="us/addressnc-addresses-11-24-2026.zip",
        url="https://s3.amazonaws.com/dit-cgia-gis-data/NCOM-data/addresses/AddressNC-addresses-11-24-2026.zip",
        licence="Free and unrestricted use (NC OneMap terms, nconemap.gov/pages/terms)",
        attribution="AddressNC address points, NC OneMap (NC Center for Geographic Information and Analysis; "
                    "NC 911 Board NG911 Program; county and local governments)",
    ),
    schema="nena",
    gdb="AddressNC.gdb",
    layer="AddressNC",
    hold_out={"County": frozenset({"WAYNE", "ASHE"})},
)
PORTALS: list[str] = []  # no US portal takes a drawn area in a link; homes come from the listings service
LISTINGS = {"url": "https://listings.homearea.info", "channels": ["buy", "rent"]}
# ------------------------------------------------------------------------------------------

REGION = {
    "id": STATE["id"],
    "name": STATE["name"],
    "bbox": STATE["bbox"],
    "area": STATE["area"],  # published in the manifest: the app takes a place only inside it
    "defaultView": STATE["defaultView"],
    "units": "imperial",
}
LOCALE = "en-US"
ROADS_PROFILE = "us"

OSM_EXTRACTS = [
    Source(
        key=f"us/{name}-latest.osm.pbf",
        url=f"https://download.geofabrik.de/north-america/us/{name}-latest.osm.pbf",
        licence="ODbL 1.0",
        attribution="© OpenStreetMap contributors",
    )
    for name in STATE["extracts"]
]
ZCTA_GAZETTEER = Source(
    key="us/2026_Gaz_zcta_national.zip",
    url="https://www2.census.gov/geo/docs/maps-data/data/gazetteer/2026_Gazetteer/2026_Gaz_zcta_national.zip",
    licence=acs.CENSUS_LICENCE,
    attribution="U.S. Census Bureau, 2026 Gazetteer Files (ZIP Code Tabulation Areas)",
)

ATTRIBUTION = [
    {"text": "© OpenStreetMap contributors", "url": "https://www.openstreetmap.org/copyright"},
    {"text": "Protomaps", "url": "https://protomaps.com"},
    {"text": f"U.S. Census Bureau, {acs.PERIOD} American Community Survey 5-Year Estimates and {acs.VINTAGE} "
     "Cartographic Boundary Files. Index calculated by homearea.info; not endorsed by the Census Bureau.",
     "url": "https://www.census.gov/programs-surveys/acs"},
    {"text": "Walkability: homearea.info's own score from OpenStreetMap (ODbL), calibrated against Walk Score® in Austin, TX"},
    {"text": "Address ranges: U.S. Census Bureau, TIGER/Line Shapefiles", "url": "https://www.census.gov/geographies/mapping-files/time-series/geo/tiger-line-file.html"},
    {"text": "Address points: AddressNC, NC OneMap (North Carolina's counties and the NC 911 Board)", "url": "https://www.nconemap.gov/pages/addresses"},
]


def osm_pbf() -> Path:
    """The state's extract merged with its neighbours' and clipped to the region's area (roads,
    places and walkability all read it), or HAH_OSM_PBF for quick development builds."""
    override = os.environ.get("HAH_OSM_PBF")
    if override:
        return Path(override)
    dest = cache_dir() / f"us/{STATE['id']}-buffered.osm.pbf"
    if dest.exists() and dest.stat().st_size > 0:
        return dest  # like every cached source: delete it to rebuild from fresh extracts
    ring = AREA.write(cache_dir() / f"us/{STATE['id']}-area.geojson")
    return merge_and_clip([fetch(s) for s in OSM_EXTRACTS], STATE["bbox"], dest, polygon=ring)


def build_zones(out_dir: Path) -> dict:
    data = acs.acs_index(STATE["fips"], STATE["code"])
    out_dir.mkdir(parents=True, exist_ok=True)
    counts = write_pmtiles(join_features(acs.iter_block_groups(STATE["fips"]), data, "GEOID"), out_dir / "zones.pmtiles")
    if counts[STATE["code"]] != len(data):
        raise RuntimeError(f"zones missing boundaries: wrote {counts[STATE['code']]} of {len(data)} scored block groups")
    sources = [
        {"name": f"U.S. Census Bureau, {acs.PERIOD} American Community Survey 5-Year Estimates (tables "
         + ", ".join(t.upper() for t in acs.TABLES) + ")", "licence": acs.CENSUS_LICENCE,
         "url": acs.ACS_URL.format(vintage=acs.VINTAGE, table="<table>")},
        {"name": acs.boundary_source(STATE["fips"]).attribution, "licence": acs.CENSUS_LICENCE,
         "url": acs.boundary_source(STATE["fips"]).url},
    ]
    meta = acs.hardship_meta(STATE["code"], STATE["name"], counts[STATE["code"]], sources)
    (out_dir / "zones-meta.json").write_text(json.dumps(meta, indent=1))
    return meta


def build_roads(out_dir: Path) -> dict:
    from ..roads.build import build_roads as _build

    return _build(osm_pbf(), out_dir, profile=ROADS_PROFILE)


def build_walkability(out_dir: Path) -> dict:
    from ..walkability.build import build_walkability as _build

    return _build(osm_pbf(), out_dir, tuple(REGION["bbox"]))


def build_geocode(out_dir: Path) -> dict:
    from ..address_points import read_points
    from ..admin import AdminAreas
    from ..find import build_find
    from ..geocode import build_zip_codes, write_gazetteer, write_near

    zips = build_zip_codes(fetch(ZCTA_GAZETTEER), out_dir, REGION["bbox"], within=AREA.contains)
    # one pass for the gazetteer's places and the index of everything else (find.py)
    from ..tiger import read_ranges

    # Census address ranges place house numbers OSM doesn't map ("612 Joan St")
    # states (4) and counties (6); places outside the home state rank after those in it
    admin = AdminAreas((4, 6), show_level=6, home=STATE["name"])
    # HAH_NO_ADDRESS_POINTS=1: build without them (to compare)
    points, held = ([], 0) if os.environ.get("HAH_NO_ADDRESS_POINTS") else read_points(ADDRESS_POINTS, REGION["bbox"])
    entries, found = build_find(osm_pbf(), out_dir, cache_dir() / "find", ranges=read_ranges(REGION["bbox"], within=AREA.contains),
                                admin=admin, points=points, within=AREA.contains)
    found["addressPointsHeldOut"] = held
    names = write_gazetteer(entries, out_dir)
    meta = {**zips, **names, **found, **write_near(entries, out_dir)}
    (out_dir / "geocode" / "geocode-meta.json").write_text(json.dumps(meta, indent=1))
    return meta


def build_basemap(out_dir: Path) -> dict:
    from ..basemap import build_basemap as _build

    return _build(out_dir, REGION["bbox"], STATE["id"], maxzoom=STATE["basemapMaxZoom"])


def build_manifest(out_dir: Path) -> dict:
    from ..manifest import build_manifest as _build

    # no tuning file: engine defaults. US driving speeds are unmeasured (docs/ACCURACY.md).
    return _build(out_dir, REGION, tuning={}, portals=PORTALS, attribution=ATTRIBUTION, locale=LOCALE,
                  postcode="us-zip", listings=LISTINGS, state={"name": STATE["name"], "abbr": STATE["code"].upper()})
