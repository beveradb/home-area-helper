"""Kentucky. Its region is clipped to a ring (``area``): the state plus 30 miles, less any other
country's land, drawn by ``scripts/make_area.py 21``. Scaffolded by ``scripts/make_us_state.py ky``.
Everything shared by US states is in ``us_state.py``; sources and why: ``docs/DATA-SOURCES.md``.
"""

from __future__ import annotations

from ..address_points import AddressPoints
from ..sources import Source
from .us_state import UsState

STATE = UsState(
    id="us-ky",
    name="Kentucky",
    fips="21",
    code="ky",
    # The state plus 30 miles (scripts/make_area.py 21). Its bounds are the region's bbox.
    area=[
        [-90.13, 36.74], [-89.79, 37.02], [-89.74, 37.24], [-89.54, 37.49], [-89.28, 37.66], [-88.93, 37.72],
        [-88.73, 37.85], [-88.27, 38.32], [-87.67, 38.46], [-87.19, 38.4], [-86.55, 38.67], [-86.2, 38.67],
        [-85.83, 39.11], [-85.48, 39.23], [-85.28, 39.45], [-84.83, 39.64], [-84.18, 39.56], [-83.76, 39.26],
        [-83.57, 39.19], [-83.3, 39.17], [-82.87, 39.25], [-82.51, 39.15], [-82.06, 38.7], [-81.87, 38.11],
        [-81.49, 37.85], [-81.36, 37.6], [-81.49, 37.23], [-82.2, 36.79], [-82.49, 36.51], [-82.87, 36.3],
        [-83.64, 36.09], [-87.56, 36.15], [-88.02, 36.0], [-89.6, 36.01], [-89.87, 36.08], [-90.07, 36.25],
        [-90.17, 36.48],
    ],
    default_view={"center": [-85.8, 37.8], "zoom": 6.1},
    # the ring reaches these states (km² of each within the 30 miles: tennessee 29,019, indiana 18,676, ohio 13,087, illinois 9,173, west-virginia 7,918, missouri 6,680, virginia 6,660)
    extracts=['kentucky', 'tennessee', 'indiana', 'ohio', 'illinois', 'west-virginia', 'missouri', 'virginia'],
    # z13 for the box is 191 MB (dry run), under the 500 MB a file may be
    basemap_max_zoom=13,
    # OpenAddresses' sources for the state (3,364,796 points after repeats), downloaded with
    # Andrew's account and merged into one CSV by scripts/make_openaddresses_csv.py, each point
    # tagged with its Census county. Terms differ by source (docs/DATA-SOURCES.md, "OpenAddresses,
    # state by state"); Andrew's rule (2026-12-05) is to use every source we can reasonably reach.
    # Two counties are held out of the index for the search corpus (app/corpus/search/README.md):
    # Scott (50,984 points) and Bourbon (10,193, rural).
    address_points=AddressPoints(
        source=Source(
            key="us/oa-ky-addresses.csv",
            url="https://batch.openaddresses.io/data?source=us/ky",
            licence="per source (OpenAddresses' Kentucky sources; see docs/DATA-SOURCES.md)",
            attribution="Kentucky and its counties and cities, via OpenAddresses",
            manual="Made from OpenAddresses' Kentucky sources with an account: "
                   "set -a; . ../.env; set +a; uv run python scripts/make_openaddresses_csv.py ky 21",
        ),
        schema="nena-csv",
        hold_out={"County": frozenset({"SCOTT", "BOURBON"})},
    ),
    address_points_credit={"text": "Address points: Kentucky's state, county and city registers, via OpenAddresses",
                           "url": "https://openaddresses.io"},
)

REGION = STATE.region
ADDRESS_POINTS = STATE.address_points
build_zones, build_roads, build_walkability, build_geocode, build_basemap, build_manifest = STATE.steps()
build_transit = STATE.build_transit
