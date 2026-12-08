"""Florida. Its region is clipped to a ring (``area``): the state plus 30 miles, less any other
country's land, drawn by ``scripts/make_area.py 12``. Scaffolded by ``scripts/make_us_state.py fl``.
Everything shared by US states is in ``us_state.py``; sources and why: ``docs/DATA-SOURCES.md``.
"""

from __future__ import annotations

from ..address_points import AddressPoints
from ..sources import Source
from .us_state import UsState

STATE = UsState(
    id="us-fl",
    name="Florida",
    fips="12",
    code="fl",
    # The state plus 30 miles (scripts/make_area.py 12). Its bounds are the region's bbox.
    area=[
        [-88.24, 30.94], [-88.03, 31.38], [-87.55, 31.54], [-84.95, 31.53], [-84.46, 31.23], [-82.49, 31.12],
        [-81.86, 31.37], [-81.04, 31.12], [-80.84, 30.86], [-80.61, 29.76], [-79.97, 28.66], [-79.99, 28.22],
        [-79.46, 26.9], [-79.61, 25.39], [-79.88, 24.84], [-80.54, 24.32], [-81.55, 24.03], [-82.01, 23.98],
        [-82.56, 24.16], [-82.9, 24.08], [-83.27, 24.19], [-83.5, 24.6], [-83.27, 25.06], [-82.87, 25.17],
        [-82.48, 25.02], [-81.73, 25.29], [-82.08, 25.46], [-82.35, 25.94], [-82.64, 26.16], [-83.28, 27.31],
        [-83.44, 27.9], [-83.31, 28.61], [-84.06, 29.44], [-85.12, 29.06], [-85.68, 29.22], [-85.99, 29.63],
        [-86.43, 29.85], [-87.79, 29.81], [-88.09, 30.12],
    ],
    default_view={"center": [-83.8, 27.8], "zoom": 5.8},
    # the ring reaches these states (km² of each within the 30 miles: georgia 19,013, alabama 17,384)
    extracts=['florida', 'georgia', 'alabama'],
    # z13 for the box is 352 MB (dry run), under the 500 MB a file may be
    basemap_max_zoom=13,
    # OpenAddresses' sources for the state (24,021,604 points after repeats), downloaded with
    # Andrew's account and merged into one CSV by scripts/make_openaddresses_csv.py, each point
    # tagged with its Census county. Terms differ by source (docs/DATA-SOURCES.md, "OpenAddresses,
    # state by state"); Andrew's rule (2026-12-05) is to use every source we can reasonably reach.
    # Two counties are held out of the index for the search corpus (app/corpus/search/README.md):
    # Osceola (359,307 points) and Monroe (75,997, rural).
    address_points=AddressPoints(
        source=Source(
            key="us/oa-fl-addresses.csv",
            url="https://batch.openaddresses.io/data?source=us/fl",
            licence="per source (OpenAddresses' Florida sources; see docs/DATA-SOURCES.md)",
            attribution="Florida and its counties and cities, via OpenAddresses",
            manual="Made from OpenAddresses' Florida sources with an account: "
                   "set -a; . ../.env; set +a; uv run python scripts/make_openaddresses_csv.py fl 12",
        ),
        schema="nena-csv",
        hold_out={"County": frozenset({"OSCEOLA", "MONROE"})},
    ),
    address_points_credit={"text": "Address points: Florida's state, county and city registers, via OpenAddresses",
                           "url": "https://openaddresses.io"},
)

REGION = STATE.region
ADDRESS_POINTS = STATE.address_points
build_zones, build_roads, build_walkability, build_geocode, build_basemap, build_manifest = STATE.steps()
build_transit = STATE.build_transit
