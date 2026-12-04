"""South Carolina, the first US state.

Everything that is South Carolina's is in the ``STATE`` block; the rest is the same for any
state. A second state is this file with another block: its id and name, Census FIPS code,
zone code, bbox (the state plus a margin), default view and the Geofabrik extracts the bbox
touches, plus its address points if it publishes them (``ADDRESS_POINTS``, NENA schema). The
ACS tables, the ZIP gazetteer and the wording are national. ``us_nc.py`` is the second state, and
also shows a region clipped to a ring around the state rather than to its rectangle. Sources:
``docs/DATA-SOURCES.md``.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

from ..address_points import AddressPoints
from ..roads.extract import merge_and_clip
from ..sources import Source, cache_dir, fetch
from ..zones import acs
from ..zones.build import join_features, write_pmtiles

# ---- the state -------------------------------------------------------------------------
STATE = {
    "id": "us-sc",
    "name": "South Carolina",
    "fips": "45",  # Census state code: picks the ACS rows and the boundary file
    "code": "sc",  # the zones' "nation" code in the tileset and manifest
    # the state plus about 30 miles, so a commute to Charlotte, Augusta or Savannah works
    "bbox": [-83.9, 31.6, -78.0, 35.7],
    "defaultView": {"center": [-80.9, 33.9], "zoom": 6.6},
    # Geofabrik extracts that touch the bbox: the state first, then its neighbours
    "extracts": ["south-carolina", "north-carolina", "georgia"],
    "basemapMaxZoom": 13,
}
# The state's 911 address points (NENA schema), as OpenAddresses collects them (us/sc/statewide).
# Two counties are held out of the index: the search corpus's addresses come from them, so it's
# graded against points the index has never seen (app/corpus/search/README.md). Sumter has a
# city and an air base; Williamsburg is rural.
ADDRESS_POINTS = AddressPoints(
    source=Source(
        key="corpus/sc-statewide-ng911.zip",
        url="https://data.openaddresses.io/cache/uploads/jeffdefacto/2025-11-11-05ekg/SC.zip",
        licence="Public record; not for commercial solicitation (S.C. Code 30-2-50)",
        attribution="South Carolina statewide NG911 address points, via OpenAddresses (us/sc/statewide)",
    ),
    schema="nena",
    gdb="SC/StatewideAddresses.gdb",
    layer="StatewideAddresses",
    hold_out={"County": frozenset({"SUMTER COUNTY", "WILLIAMSBURG COUNTY"})},
    city_fields=("City", "Post_Comm", "Inc_Muni", "Uninc_Comm"),
)
PORTALS: list[str] = []  # no US portal takes a drawn area in a link; homes come from the listings service
LISTINGS = {"url": "https://listings.homearea.info", "channels": ["buy", "rent"]}
# ------------------------------------------------------------------------------------------

REGION = {
    "id": STATE["id"],
    "name": STATE["name"],
    "bbox": STATE["bbox"],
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
    {"text": "Address points: South Carolina NG911, via OpenAddresses", "url": "https://openaddresses.io"},
]


def osm_pbf() -> Path:
    """The state's extract merged with its neighbours' and clipped to the region bbox (roads,
    places and walkability all read it), or HAH_OSM_PBF for quick development builds."""
    override = os.environ.get("HAH_OSM_PBF")
    if override:
        return Path(override)
    dest = cache_dir() / f"us/{STATE['id']}-buffered.osm.pbf"
    if dest.exists() and dest.stat().st_size > 0:
        return dest  # like every cached source: delete it to rebuild from fresh extracts
    return merge_and_clip([fetch(s) for s in OSM_EXTRACTS], STATE["bbox"], dest)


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

    zips = build_zip_codes(fetch(ZCTA_GAZETTEER), out_dir, REGION["bbox"])
    # one pass for the gazetteer's places and the index of everything else (find.py)
    from ..tiger import read_ranges

    # Census address ranges place house numbers OSM doesn't map ("612 Joan St")
    # states (4) and counties (6); places outside the home state rank after those in it
    admin = AdminAreas((4, 6), show_level=6, home=STATE["name"])
    # HAH_NO_ADDRESS_POINTS=1: build without them (to compare)
    points, held = ([], 0) if os.environ.get("HAH_NO_ADDRESS_POINTS") else read_points(ADDRESS_POINTS, REGION["bbox"])
    entries, found = build_find(osm_pbf(), out_dir, cache_dir() / "find", ranges=read_ranges(REGION["bbox"]), admin=admin,
                                points=points)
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
