"""Wisconsin. Its region is clipped to a ring (``area``): the state plus 30 miles, less any other
country's land, drawn by ``scripts/make_area.py 55``. Scaffolded by ``scripts/make_us_state.py wi``.
Everything shared by US states is in ``us_state.py``; sources and why: ``docs/DATA-SOURCES.md``.
"""

from __future__ import annotations

from ..address_points import AddressPoints
from ..sources import Source
from .us_state import UsState

STATE = UsState(
    timezone="America/Chicago",
    id="us-wi",
    name="Wisconsin",
    fips="55",
    code="wi",
    # The state plus 30 miles (scripts/make_area.py 55). Its bounds are the region's bbox.
    area=[
        [-93.57, 45.6], [-93.48, 45.95], [-92.99, 46.37], [-92.96, 46.82], [-92.73, 47.06], [-92.3, 47.24],
        [-91.7, 47.25], [-90.93, 47.57], [-90.36, 47.58], [-90.05, 47.52], [-89.8, 47.35], [-89.69, 47.08],
        [-89.74, 46.87], [-89.62, 46.76], [-87.78, 46.37], [-87.16, 45.9], [-86.49, 45.87], [-86.2, 45.66],
        [-86.12, 45.39], [-86.19, 45.19], [-86.83, 44.36], [-86.86, 44.07], [-87.03, 43.83], [-87.05, 43.57],
        [-87.22, 43.22], [-87.1, 42.79], [-87.15, 42.4], [-87.33, 42.14], [-87.73, 41.99], [-90.66, 42.01],
        [-91.02, 42.1], [-91.63, 42.49], [-91.79, 42.78], [-91.94, 43.6], [-93.39, 44.49], [-93.49, 44.74],
        [-93.45, 45.29],
    ],
    default_view={"center": [-89.8, 44.8], "zoom": 6.0},
    # the ring reaches these states (km² of each within the 30 miles: minnesota 25,776, michigan 14,484, illinois 10,356, iowa 9,305)
    extracts=['wisconsin', 'minnesota', 'michigan', 'illinois', 'iowa'],
    # z13 for the box is 210 MB (dry run), under the 500 MB a file may be
    basemap_max_zoom=13,
    # OpenAddresses' sources for the state (4,993,581 points after repeats), downloaded with
    # Andrew's account and merged into one CSV by scripts/make_openaddresses_csv.py, each point
    # tagged with its Census county. Terms differ by source (docs/DATA-SOURCES.md, "OpenAddresses,
    # state by state"); Andrew's rule (2026-12-05) is to use every source we can reasonably reach.
    # Two counties are held out of the index for the search corpus (app/corpus/search/README.md):
    # Jefferson (75,287 points) and Buffalo (14,683, rural).
    address_points=AddressPoints(
        source=Source(
            key="us/oa-wi-addresses.csv",
            url="https://batch.openaddresses.io/data?source=us/wi",
            licence="per source (OpenAddresses' Wisconsin sources; see docs/DATA-SOURCES.md)",
            attribution="Wisconsin and its counties and cities, via OpenAddresses",
            manual="Made from OpenAddresses' Wisconsin sources with an account: "
                   "set -a; . ../.env; set +a; uv run python scripts/make_openaddresses_csv.py wi 55",
        ),
        schema="nena-csv",
        hold_out={"County": frozenset({"JEFFERSON", "BUFFALO"})},
    ),
    address_points_credit={"text": "Address points: Wisconsin's state, county and city registers, via OpenAddresses",
                           "url": "https://openaddresses.io"},
)

REGION = STATE.region
ADDRESS_POINTS = STATE.address_points
build_zones, build_roads, build_walkability, build_geocode, build_basemap, build_manifest = STATE.steps()
build_transit = STATE.build_transit
