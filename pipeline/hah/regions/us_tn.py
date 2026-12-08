"""Tennessee. Its region is clipped to a ring (``area``): the state plus 30 miles, less any other
country's land, drawn by ``scripts/make_area.py 47``. Scaffolded by ``scripts/make_us_state.py tn``.
Everything shared by US states is in ``us_state.py``; sources and why: ``docs/DATA-SOURCES.md``.
"""

from __future__ import annotations

from ..address_points import AddressPoints
from ..sources import Source
from .us_state import UsState

STATE = UsState(
    timezone="America/Chicago",
    id="us-tn",
    name="Tennessee",
    fips="47",
    code="tn",
    # The state plus 30 miles (scripts/make_area.py 47). Its bounds are the region's bbox.
    area=[
        [-90.86, 35.12], [-90.75, 35.32], [-90.7, 35.59], [-90.53, 35.79], [-90.44, 35.99], [-90.29, 36.11],
        [-90.26, 36.38], [-90.06, 36.72], [-89.91, 36.86], [-89.66, 36.96], [-88.53, 36.97], [-88.34, 37.09],
        [-88.07, 37.15], [-87.67, 37.11], [-86.5, 37.12], [-83.82, 37.05], [-81.64, 37.08], [-81.42, 37.04],
        [-81.23, 36.94], [-81.11, 36.79], [-81.07, 36.66], [-81.16, 36.19], [-81.35, 35.97], [-81.53, 35.9],
        [-81.79, 35.69], [-82.11, 35.64], [-82.35, 35.52], [-82.52, 35.49], [-82.69, 35.37], [-83.26, 35.13],
        [-83.51, 35.09], [-83.77, 34.86], [-83.92, 34.65], [-84.21, 34.53], [-90.37, 34.53], [-90.62, 34.6],
        [-90.77, 34.72], [-90.87, 34.93],
    ],
    default_view={"center": [-86.0, 35.8], "zoom": 5.9},
    # the ring reaches these states (km² of each within the 30 miles: kentucky 26,682, north-carolina 16,376, alabama 11,257, mississippi 10,059, arkansas 8,435, virginia 8,374, georgia 7,348, missouri 6,070)
    extracts=['tennessee', 'kentucky', 'north-carolina', 'alabama', 'mississippi', 'arkansas', 'virginia', 'georgia', 'missouri'],
    # z13 for the box is 137 MB (dry run), under the 500 MB a file may be
    basemap_max_zoom=13,
    # OpenAddresses' sources for the state (4,240,531 points after repeats), downloaded with
    # Andrew's account and merged into one CSV by scripts/make_openaddresses_csv.py, each point
    # tagged with its Census county. Terms differ by source (docs/DATA-SOURCES.md, "OpenAddresses,
    # state by state"); Andrew's rule (2026-12-05) is to use every source we can reasonably reach.
    # Two counties are held out of the index for the search corpus (app/corpus/search/README.md):
    # Maury (67,325 points) and Lauderdale (12,579, rural).
    address_points=AddressPoints(
        source=Source(
            key="us/oa-tn-addresses.csv",
            url="https://batch.openaddresses.io/data?source=us/tn",
            licence="per source (OpenAddresses' Tennessee sources; see docs/DATA-SOURCES.md)",
            attribution="Tennessee and its counties and cities, via OpenAddresses",
            manual="Made from OpenAddresses' Tennessee sources with an account: "
                   "set -a; . ../.env; set +a; uv run python scripts/make_openaddresses_csv.py tn 47",
        ),
        schema="nena-csv",
        hold_out={"County": frozenset({"MAURY", "LAUDERDALE"})},
    ),
    address_points_credit={"text": "Address points: Tennessee's state, county and city registers, via OpenAddresses",
                           "url": "https://openaddresses.io"},
)

REGION = STATE.region
ADDRESS_POINTS = STATE.address_points
build_zones, build_roads, build_walkability, build_geocode, build_basemap, build_manifest = STATE.steps()
build_transit = STATE.build_transit
