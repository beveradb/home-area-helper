"""New Hampshire. Its region is clipped to a ring (``area``): the state plus 30 miles, less any other
country's land, drawn by ``scripts/make_area.py 33``. Scaffolded by ``scripts/make_us_state.py nh``.
Everything shared by US states is in ``us_state.py``; sources and why: ``docs/DATA-SOURCES.md``.
"""

from __future__ import annotations

from ..address_points import AddressPoints
from ..sources import Source
from .us_state import UsState

STATE = UsState(
    id="us-nh",
    name="New Hampshire",
    fips="33",
    code="nh",
    # The state plus 30 miles (scripts/make_area.py 33). Its bounds are the region's bbox.
    area=[
        [-73.08, 43.17], [-72.97, 43.75], [-72.7, 44.18], [-72.7, 44.31], [-72.66, 44.44], [-72.5, 44.63],
        [-72.27, 44.75], [-72.18, 45.04], [-71.53, 45.04], [-71.44, 45.19], [-71.47, 45.24], [-71.45, 45.27],
        [-71.28, 45.34], [-71.15, 45.29], [-71.11, 45.34], [-70.99, 45.38], [-70.93, 45.35], [-70.89, 45.28],
        [-70.82, 45.45], [-70.76, 45.46], [-70.67, 45.42], [-70.74, 45.46], [-70.75, 45.52], [-70.64, 45.64],
        [-70.54, 45.56], [-70.46, 45.44], [-70.43, 45.29], [-70.32, 43.51], [-70.05, 43.18], [-69.99, 43.0],
        [-70.02, 42.82], [-70.13, 42.68], [-70.5, 42.47], [-71.17, 42.24], [-72.66, 42.29], [-72.82, 42.35],
        [-72.99, 42.47], [-73.11, 42.61], [-73.17, 42.75], [-73.17, 42.96],
    ],
    default_view={"center": [-71.6, 44.0], "zoom": 6.8},
    # the ring reaches these states (km² of each within the 30 miles: vermont 13,923, maine 11,642, massachusetts 8,811)
    extracts=['new-hampshire', 'vermont', 'maine', 'massachusetts'],
    # z13 for the box is 96 MB (dry run), under the 500 MB a file may be
    basemap_max_zoom=13,
    # OpenAddresses' sources for the state (525,859 points after repeats), downloaded with
    # Andrew's account and merged into one CSV by scripts/make_openaddresses_csv.py, each point
    # tagged with its Census county. Terms differ by source (docs/DATA-SOURCES.md, "OpenAddresses,
    # state by state"); Andrew's rule (2026-12-05) is to use every source we can reasonably reach.
    # Two counties are held out of the index for the search corpus (app/corpus/search/README.md):
    # Sullivan (19,867 points) and Coos (13,841, rural).
    address_points=AddressPoints(
        source=Source(
            key="us/oa-nh-addresses.csv",
            url="https://batch.openaddresses.io/data?source=us/nh",
            licence="per source (OpenAddresses' New Hampshire sources; see docs/DATA-SOURCES.md)",
            attribution="New Hampshire and its counties and cities, via OpenAddresses",
            manual="Made from OpenAddresses' New Hampshire sources with an account: "
                   "set -a; . ../.env; set +a; uv run python scripts/make_openaddresses_csv.py nh 33",
        ),
        schema="nena-csv",
        hold_out={"County": frozenset({"SULLIVAN", "COOS"})},
    ),
    address_points_credit={"text": "Address points: New Hampshire's state, county and city registers, via OpenAddresses",
                           "url": "https://openaddresses.io"},
)

REGION = STATE.region
ADDRESS_POINTS = STATE.address_points
build_zones, build_roads, build_walkability, build_geocode, build_basemap, build_manifest = STATE.steps()
build_transit = STATE.build_transit
