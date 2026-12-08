"""Louisiana. Its region is clipped to a ring (``area``): the state plus 30 miles, less any other
country's land, drawn by ``scripts/make_area.py 22``. Scaffolded by ``scripts/make_us_state.py la``.
Everything shared by US states is in ``us_state.py``; sources and why: ``docs/DATA-SOURCES.md``.
"""

from __future__ import annotations

from ..address_points import AddressPoints
from ..sources import Source
from .us_state import UsState

STATE = UsState(
    timezone="America/Chicago",
    id="us-la",
    name="Louisiana",
    fips="22",
    code="la",
    # The state plus 30 miles (scripts/make_area.py 22). Its bounds are the region's bbox.
    area=[
        [-94.63, 32.91], [-94.53, 33.31], [-94.11, 33.52], [-91.15, 33.51], [-90.75, 33.39], [-90.53, 33.15],
        [-90.29, 32.39], [-90.35, 32.15], [-90.77, 31.5], [-89.71, 31.51], [-89.42, 31.43], [-89.18, 31.16],
        [-89.16, 30.65], [-88.6, 30.49], [-88.39, 30.32], [-88.25, 29.83], [-88.49, 29.38], [-88.44, 29.18],
        [-88.5, 28.94], [-88.82, 28.57], [-89.44, 28.42], [-89.71, 28.5], [-89.89, 28.67], [-90.26, 28.56],
        [-90.99, 28.55], [-91.76, 28.97], [-92.71, 29.09], [-93.25, 29.27], [-93.85, 29.19], [-94.16, 29.27],
        [-94.4, 29.51], [-94.5, 29.76], [-94.46, 29.98], [-94.31, 30.18], [-94.29, 30.67], [-94.15, 30.94],
        [-94.61, 31.89],
    ],
    default_view={"center": [-91.4, 31.0], "zoom": 6.4},
    # the ring reaches these states (km² of each within the 30 miles: mississippi 27,830, texas 21,559, arkansas 13,038)
    extracts=['louisiana', 'mississippi', 'texas', 'arkansas'],
    # z13 for the box is 90 MB (dry run), under the 500 MB a file may be
    basemap_max_zoom=13,
    # OpenAddresses' sources for the state (1,619,364 points after repeats), downloaded with
    # Andrew's account and merged into one CSV by scripts/make_openaddresses_csv.py, each point
    # tagged with its Census county. Terms differ by source (docs/DATA-SOURCES.md, "OpenAddresses,
    # state by state"); Andrew's rule (2026-12-05) is to use every source we can reasonably reach.
    # Two counties are held out of the index for the search corpus (app/corpus/search/README.md):
    # St. Charles (24,973 points) and Lafourche (4,370, rural).
    address_points=AddressPoints(
        source=Source(
            key="us/oa-la-addresses.csv",
            url="https://batch.openaddresses.io/data?source=us/la",
            licence="per source (OpenAddresses' Louisiana sources; see docs/DATA-SOURCES.md)",
            attribution="Louisiana and its counties and cities, via OpenAddresses",
            manual="Made from OpenAddresses' Louisiana sources with an account: "
                   "set -a; . ../.env; set +a; uv run python scripts/make_openaddresses_csv.py la 22",
        ),
        schema="nena-csv",
        hold_out={"County": frozenset({"ST. CHARLES", "LAFOURCHE"})},
    ),
    address_points_credit={"text": "Address points: Louisiana's state, county and city registers, via OpenAddresses",
                           "url": "https://openaddresses.io"},
)

REGION = STATE.region
ADDRESS_POINTS = STATE.address_points
build_zones, build_roads, build_walkability, build_geocode, build_basemap, build_manifest = STATE.steps()
build_transit = STATE.build_transit
