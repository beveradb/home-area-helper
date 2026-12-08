"""Washington. Its region is clipped to a ring (``area``): the state plus 30 miles, less any other
country's land, drawn by ``scripts/make_area.py 53`` and cut back by hand round Vancouver, British Columbia. Scaffolded by ``scripts/make_us_state.py wa``.
Everything shared by US states is in ``us_state.py``; sources and why: ``docs/DATA-SOURCES.md``.
"""

from __future__ import annotations

from ..address_points import AddressPoints
from ..sources import Source
from .us_state import UsState

STATE = UsState(
    timezone="America/Los_Angeles",
    id="us-wa",
    name="Washington",
    fips="53",
    code="wa",
    # The state plus 30 miles (scripts/make_area.py 53). Its bounds are the region's bbox.
    area=[
        [-125.47, 48.12], [-125.39, 48.62], [-125.11, 48.83], [-124.65, 48.64], [-123.58, 48.4], [-123.49, 48.49],
        [-123.58, 48.46], [-123.61, 48.67], [-123.72, 48.72], [-123.69, 48.82],
        # (make_area's ring ran up the Strait of Georgia and round Vancouver, which is sea on its
        # map of countries: cut straight across to the 49th parallel, Point Roberts still inside)
        [-123.33, 49.01],
        [-122.81, 49.08], [-116.31, 49.06], [-116.34, 46.48], [-116.23, 46.23], [-116.24, 45.9], [-116.42, 45.64],
        [-116.82, 45.5], [-118.77, 45.5], [-121.1, 45.11], [-121.59, 45.2], [-122.29, 45.04], [-122.88, 45.14],
        [-123.31, 45.35], [-123.46, 45.65], [-124.35, 45.81], [-124.66, 46.0], [-124.76, 46.19], [-124.88, 47.03],
        [-125.33, 47.76],
    ],
    default_view={"center": [-120.8, 47.3], "zoom": 6.1},
    # the ring reaches these states (km² of each within the 30 miles: oregon 30,382, idaho 17,134)
    extracts=['washington', 'oregon', 'idaho'],
    # z13 for the box is 195 MB (dry run), under the 500 MB a file may be
    basemap_max_zoom=13,
    # OpenAddresses' sources for the state (4,254,545 points after repeats), downloaded with
    # Andrew's account and merged into one CSV by scripts/make_openaddresses_csv.py, each point
    # tagged with its Census county. Terms differ by source (docs/DATA-SOURCES.md, "OpenAddresses,
    # state by state"); Andrew's rule (2026-12-05) is to use every source we can reasonably reach.
    # Two counties are held out of the index for the search corpus (app/corpus/search/README.md):
    # Skagit (63,774 points) and Ferry (12,278, rural).
    address_points=AddressPoints(
        source=Source(
            key="us/oa-wa-addresses.csv",
            url="https://batch.openaddresses.io/data?source=us/wa",
            licence="per source (OpenAddresses' Washington sources; see docs/DATA-SOURCES.md)",
            attribution="Washington and its counties and cities, via OpenAddresses",
            manual="Made from OpenAddresses' Washington sources with an account: "
                   "set -a; . ../.env; set +a; uv run python scripts/make_openaddresses_csv.py wa 53",
        ),
        schema="nena-csv",
        hold_out={"County": frozenset({"SKAGIT", "FERRY"})},
    ),
    address_points_credit={"text": "Address points: Washington's state, county and city registers, via OpenAddresses",
                           "url": "https://openaddresses.io"},
)

REGION = STATE.region
ADDRESS_POINTS = STATE.address_points
build_zones, build_roads, build_walkability, build_geocode, build_basemap, build_manifest = STATE.steps()
build_transit = STATE.build_transit
