"""Maine. Its region is clipped to a ring (``area``): the state plus 30 miles, less any other
country's land, drawn by ``scripts/make_area.py 23``. Scaffolded by ``scripts/make_us_state.py me``.
Everything shared by US states is in ``us_state.py``; sources and why: ``docs/DATA-SOURCES.md``.
"""

from __future__ import annotations

from ..address_points import AddressPoints
from ..sources import Source
from .us_state import UsState

STATE = UsState(
    id="us-me",
    name="Maine",
    fips="23",
    code="me",
    # The state plus 30 miles (scripts/make_area.py 23). Its bounds are the region's bbox.
    area=[
        [-71.64, 43.27], [-71.75, 45.08], [-71.57, 45.08], [-71.51, 45.18], [-71.6, 45.22], [-71.36, 45.35],
        [-71.18, 45.32], [-71.04, 45.42], [-70.9, 45.4], [-70.74, 45.63], [-70.49, 45.78], [-70.38, 45.92],
        [-70.37, 46.23], [-70.13, 46.48], [-70.07, 46.74], [-69.23, 47.54], [-68.99, 47.49], [-68.97, 47.3],
        [-68.88, 47.27], [-68.22, 47.43], [-67.73, 47.13], [-67.71, 45.77], [-67.36, 45.63], [-67.34, 45.24],
        [-67.25, 45.33], [-67.07, 45.21], [-66.91, 45.26], [-66.68, 45.15], [-66.47, 45.24], [-66.28, 44.88],
        [-66.35, 44.57], [-66.78, 44.24], [-67.66, 43.89], [-68.62, 43.36], [-69.74, 43.2], [-69.95, 43.01],
        [-70.09, 42.66], [-70.48, 42.49], [-70.92, 42.53], [-71.39, 42.86],
    ],
    default_view={"center": [-69.0, 45.2], "zoom": 6.0},
    # the ring reaches these states (km² of each within the 30 miles: new-hampshire 12,351, massachusetts 830, vermont 409)
    extracts=['maine', 'new-hampshire', 'massachusetts', 'vermont'],
    # z13 for the box is 118 MB (dry run), under the 500 MB a file may be
    basemap_max_zoom=13,
    # OpenAddresses' sources for the state (722,306 points after repeats), downloaded with
    # Andrew's account and merged into one CSV by scripts/make_openaddresses_csv.py, each point
    # tagged with its Census county. Terms differ by source (docs/DATA-SOURCES.md, "OpenAddresses,
    # state by state"); Andrew's rule (2026-12-05) is to use every source we can reasonably reach.
    # Two counties are held out of the index for the search corpus (app/corpus/search/README.md):
    # Knox (24,670 points) and Piscataquis (11,756, rural).
    address_points=AddressPoints(
        source=Source(
            key="us/oa-me-addresses.csv",
            url="https://batch.openaddresses.io/data?source=us/me",
            licence="per source (OpenAddresses' Maine sources; see docs/DATA-SOURCES.md)",
            attribution="Maine and its counties and cities, via OpenAddresses",
            manual="Made from OpenAddresses' Maine sources with an account: "
                   "set -a; . ../.env; set +a; uv run python scripts/make_openaddresses_csv.py me 23",
        ),
        schema="nena-csv",
        hold_out={"County": frozenset({"KNOX", "PISCATAQUIS"})},
    ),
    address_points_credit={"text": "Address points: Maine's state, county and city registers, via OpenAddresses",
                           "url": "https://openaddresses.io"},
)

REGION = STATE.region
ADDRESS_POINTS = STATE.address_points
build_zones, build_roads, build_walkability, build_geocode, build_basemap, build_manifest = STATE.steps()
build_transit = STATE.build_transit
