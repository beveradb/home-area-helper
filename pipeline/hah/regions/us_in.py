"""Indiana. Its region is clipped to a ring (``area``): the state plus 30 miles, less any other
country's land, drawn by ``scripts/make_area.py 18``. Scaffolded by ``scripts/make_us_state.py in``.
Everything shared by US states is in ``us_state.py``; sources and why: ``docs/DATA-SOURCES.md``.
"""

from __future__ import annotations

from ..address_points import AddressPoints
from ..sources import Source
from .us_state import UsState

STATE = UsState(
    timezone="America/Indiana/Indianapolis",
    id="us-in",
    name="Indiana",
    fips="18",
    code="in",
    # The state plus 30 miles (scripts/make_area.py 18). Its bounds are the region's bbox.
    area=[
        [-88.68, 37.91], [-88.52, 38.46], [-88.29, 38.66], [-88.15, 38.85], [-88.22, 38.97], [-88.25, 39.12],
        [-88.21, 39.38], [-88.13, 39.54], [-88.14, 41.73], [-88.11, 41.86], [-88.0, 42.01], [-87.86, 42.1],
        [-87.65, 42.17], [-87.22, 42.13], [-87.02, 42.2], [-86.83, 42.22], [-84.75, 42.22], [-84.46, 42.15],
        [-84.29, 42.02], [-84.19, 41.79], [-84.23, 39.04], [-84.19, 38.87], [-84.24, 38.65], [-84.36, 38.48],
        [-84.55, 38.37], [-84.94, 38.26], [-85.35, 37.91], [-85.46, 37.74], [-85.61, 37.63], [-85.91, 37.51],
        [-86.21, 37.52], [-86.56, 37.38], [-86.79, 37.39], [-87.1, 37.32], [-87.44, 37.39], [-87.91, 37.31],
        [-88.16, 37.34], [-88.38, 37.41], [-88.56, 37.54], [-88.66, 37.7],
    ],
    default_view={"center": [-86.4, 39.8], "zoom": 6.3},
    # the ring reaches these states (km² of each within the 30 miles: illinois 25,485, kentucky 21,779, ohio 14,228, michigan 9,192)
    extracts=['indiana', 'illinois', 'kentucky', 'ohio', 'michigan'],
    # z13 for the box is 157 MB (dry run), under the 500 MB a file may be
    basemap_max_zoom=13,
    # OpenAddresses' sources for the state (4,024,850 points after repeats), downloaded with
    # Andrew's account and merged into one CSV by scripts/make_openaddresses_csv.py, each point
    # tagged with its Census county. Terms differ by source (docs/DATA-SOURCES.md, "OpenAddresses,
    # state by state"); Andrew's rule (2026-12-05) is to use every source we can reasonably reach.
    # Two counties are held out of the index for the search corpus (app/corpus/search/README.md):
    # Clark (62,142 points) and Orange (12,116, rural).
    address_points=AddressPoints(
        source=Source(
            key="us/oa-in-addresses.csv",
            url="https://batch.openaddresses.io/data?source=us/in",
            licence="per source (OpenAddresses' Indiana sources; see docs/DATA-SOURCES.md)",
            attribution="Indiana and its counties and cities, via OpenAddresses",
            manual="Made from OpenAddresses' Indiana sources with an account: "
                   "set -a; . ../.env; set +a; uv run python scripts/make_openaddresses_csv.py in 18",
        ),
        schema="nena-csv",
        hold_out={"County": frozenset({"CLARK", "ORANGE"})},
    ),
    address_points_credit={"text": "Address points: Indiana's state, county and city registers, via OpenAddresses",
                           "url": "https://openaddresses.io"},
)

REGION = STATE.region
ADDRESS_POINTS = STATE.address_points
build_zones, build_roads, build_walkability, build_geocode, build_basemap, build_manifest = STATE.steps()
build_transit = STATE.build_transit
