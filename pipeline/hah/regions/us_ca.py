"""California, the fifth US state. Its rectangle takes in western Nevada and Arizona and much of
Baja California, so the region is clipped to a ring (``area``): the state plus 30 miles, less
Mexico, drawn by ``scripts/make_area.py 06``. Everything shared by US states is in
``us_state.py``; sources and why: ``docs/DATA-SOURCES.md``.
"""

from __future__ import annotations

from ..address_points import AddressPoints
from ..sources import Source
from .us_state import UsState

STATE = UsState(
    timezone="America/Los_Angeles",
    id="us-ca",
    name="California",
    fips="06",
    code="ca",
    # The state plus 30 miles, so a commute from Reno, Carson City, Lake Tahoe's Nevada shore,
    # Yuma, Lake Havasu or southern Oregon works (scripts/make_area.py 06, redrawn along
    # the Mexican border). Its bounds are the bbox.
    area=[
        [-125.1, 40.47], [-124.77, 41.41], [-124.95, 41.7], [-124.9, 42.11], [-124.53, 42.49], [-120.0, 42.54],
        [-119.51, 42.39], [-119.3, 42.05], [-119.32, 39.26], [-114.18, 35.39], [-113.56, 34.55], [-113.5, 34.15],
        [-113.85, 33.74], [-113.96, 33.29], [-113.83, 32.82], [-114.0, 32.45], [-114.33, 32.23],
        # along the Mexican border, just south of it (make_area's ring reached 50 km into Baja
        # California, taking in Tijuana and Mexicali): San Luis, Calexico and San Ysidro are in
        [-114.81, 32.48], [-114.72, 32.71], [-115.5, 32.655], [-116.1, 32.6], [-117.12, 32.52], [-117.3, 32.45],
        [-117.84, 32.5],
        [-118.51, 32.26], [-118.91, 32.43], [-119.15, 32.73], [-119.55, 32.67], [-119.97, 32.82], [-120.21, 33.35],
        [-120.99, 33.72], [-121.54, 35.13], [-122.45, 35.99], [-122.64, 36.59], [-123.08, 37.15], [-123.61, 37.46],
        [-123.69, 38.09], [-124.34, 38.69], [-124.49, 39.58], [-124.96, 39.99],
    ],
    default_view={"center": [-119.4, 37.2], "zoom": 5.2},
    # the ring reaches these states (km² of each within the 30 miles: NV 45,520, OR 19,111, AZ 18,938)
    extracts=["california", "nevada", "oregon", "arizona"],
    # z13 for the box is 288 MB (dry run, 2026-12-05: much of the rectangle is sea and desert)
    basemap_max_zoom=13,
    # California has no statewide register. OpenAddresses gathers its counties' and cities' (112
    # sources, 18.9M points with overlaps), downloaded with Andrew's account and merged into one
    # CSV by scripts/make_openaddresses_csv.py, each point tagged with its Census county. Terms
    # differ by source (docs/DATA-SOURCES.md, "California address points"); Andrew's rule
    # (2026-12-05) is to use every source we can reasonably reach. Two counties are held out of
    # the index for the search corpus (app/corpus/search/README.md): Solano (Vallejo, Fairfield)
    # and Shasta (Redding, and rural).
    address_points=AddressPoints(
        source=Source(
            key="us/oa-ca-addresses.csv",
            url="https://batch.openaddresses.io/data?source=us/ca",
            licence="per source (OpenAddresses' California sources; see docs/DATA-SOURCES.md)",
            attribution="California counties and cities, via OpenAddresses",
            manual="Made from OpenAddresses' California sources with an account: "
                   "set -a; . ../.env; set +a; uv run python scripts/make_openaddresses_csv.py ca 06",
        ),
        schema="nena-csv",
        hold_out={"County": frozenset({"SOLANO", "SHASTA"})},
    ),
    address_points_credit={"text": "Address points: California's counties and cities (incl. SanGIS, LA County), via OpenAddresses",
                           "url": "https://openaddresses.io"},
)

REGION = STATE.region
ADDRESS_POINTS = STATE.address_points
build_zones, build_roads, build_walkability, build_geocode, build_basemap, build_manifest = STATE.steps()
build_transit = STATE.build_transit
