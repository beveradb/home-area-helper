"""Mississippi. Its region is clipped to a ring (``area``): the state plus 30 miles, less any other
country's land, drawn by ``scripts/make_area.py 28``. Scaffolded by ``scripts/make_us_state.py ms``.
Everything shared by US states is in ``us_state.py``; sources and why: ``docs/DATA-SOURCES.md``.
"""

from __future__ import annotations

from ..address_points import AddressPoints
from ..sources import Source
from .us_state import UsState

STATE = UsState(
    timezone="America/Chicago",
    id="us-ms",
    name="Mississippi",
    fips="28",
    code="ms",
    # The state plus 30 miles (scripts/make_area.py 28). Its bounds are the region's bbox.
    area=[
        [-92.17, 30.92], [-92.19, 31.34], [-92.06, 31.61], [-92.03, 31.77], [-91.72, 32.18], [-91.66, 32.39],
        [-91.76, 32.88], [-91.74, 33.25], [-91.79, 33.42], [-91.77, 33.8], [-91.65, 34.0], [-91.59, 34.21],
        [-91.38, 34.53], [-91.15, 34.71], [-91.08, 34.95], [-90.9, 35.2], [-90.58, 35.41], [-90.37, 35.46],
        [-88.19, 35.46], [-87.89, 35.39], [-87.64, 35.17], [-87.56, 35.04], [-87.54, 34.85], [-87.93, 31.87],
        [-87.86, 30.31], [-87.9, 30.06], [-88.04, 29.87], [-88.21, 29.77], [-88.39, 29.73], [-88.77, 29.77],
        [-88.95, 29.74], [-89.22, 29.76], [-89.42, 29.71], [-89.76, 29.74], [-89.92, 29.82], [-90.07, 29.97],
        [-90.37, 30.53], [-91.81, 30.56], [-91.99, 30.65], [-92.1, 30.75],
    ],
    default_view={"center": [-89.9, 32.6], "zoom": 6.1},
    # the ring reaches these states (km² of each within the 30 miles: louisiana 27,770, alabama 24,638, arkansas 16,211, tennessee 10,326)
    extracts=['mississippi', 'louisiana', 'alabama', 'arkansas', 'tennessee'],
    # z13 for the box is 92 MB (dry run), under the 500 MB a file may be
    basemap_max_zoom=13,
    # OpenAddresses' sources for the state (1,964,611 points after repeats), downloaded with
    # Andrew's account and merged into one CSV by scripts/make_openaddresses_csv.py, each point
    # tagged with its Census county. Terms differ by source (docs/DATA-SOURCES.md, "OpenAddresses,
    # state by state"); Andrew's rule (2026-12-05) is to use every source we can reasonably reach.
    # Two counties are held out of the index for the search corpus (app/corpus/search/README.md):
    # Winston (29,263 points) and Yalobusha (6,108, rural).
    address_points=AddressPoints(
        source=Source(
            key="us/oa-ms-addresses.csv",
            url="https://batch.openaddresses.io/data?source=us/ms",
            licence="per source (OpenAddresses' Mississippi sources; see docs/DATA-SOURCES.md)",
            attribution="Mississippi and its counties and cities, via OpenAddresses",
            manual="Made from OpenAddresses' Mississippi sources with an account: "
                   "set -a; . ../.env; set +a; uv run python scripts/make_openaddresses_csv.py ms 28",
        ),
        schema="nena-csv",
        hold_out={"County": frozenset({"WINSTON", "YALOBUSHA"})},
    ),
    address_points_credit={"text": "Address points: Mississippi's state, county and city registers, via OpenAddresses",
                           "url": "https://openaddresses.io"},
)

REGION = STATE.region
ADDRESS_POINTS = STATE.address_points
build_zones, build_roads, build_walkability, build_geocode, build_basemap, build_manifest = STATE.steps()
build_transit = STATE.build_transit
