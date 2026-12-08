"""Montana. Its region is clipped to a ring (``area``): the state plus 30 miles, less any other
country's land, drawn by ``scripts/make_area.py 30``. Scaffolded by ``scripts/make_us_state.py mt``.
Everything shared by US states is in ``us_state.py``; sources and why: ``docs/DATA-SOURCES.md``.
"""

from __future__ import annotations

from ..address_points import AddressPoints
from ..sources import Source
from .us_state import UsState

STATE = UsState(
    timezone="America/Denver",
    id="us-mt",
    name="Montana",
    fips="30",
    code="mt",
    # The state plus 30 miles (scripts/make_area.py 30). Its bounds are the region's bbox.
    area=[
        [-116.44, 47.56], [-116.65, 47.76], [-116.72, 47.93], [-116.74, 49.03], [-103.36, 49.03], [-103.39, 44.95],
        [-103.44, 44.82], [-103.57, 44.67], [-103.95, 44.53], [-110.35, 44.53], [-110.42, 44.52], [-110.45, 44.34],
        [-110.57, 44.18], [-110.87, 44.03], [-111.12, 44.01], [-111.41, 44.07], [-112.0, 44.06], [-112.72, 43.9],
        [-113.02, 43.9], [-113.21, 43.97], [-113.49, 44.14], [-113.66, 44.37], [-114.02, 44.63], [-114.14, 44.9],
        [-114.23, 44.99], [-114.65, 45.04], [-114.98, 45.19], [-115.11, 45.29], [-115.19, 45.42], [-115.22, 45.57],
        [-115.22, 45.8], [-115.16, 45.97], [-115.19, 46.16], [-115.15, 46.31], [-115.42, 46.5], [-115.67, 46.78],
        [-116.31, 47.15], [-116.41, 47.32],
    ],
    default_view={"center": [-110.0, 46.7], "zoom": 5.5},
    # the ring reaches these states (km² of each within the 30 miles: idaho 42,607, wyoming 28,978, north-dakota 16,254, south-dakota 6,977)
    extracts=['montana', 'idaho', 'wyoming', 'north-dakota', 'south-dakota'],
    # z13 for the box is 126 MB (dry run), under the 500 MB a file may be
    basemap_max_zoom=13,
    # OpenAddresses' sources for the state (660,366 points after repeats), downloaded with
    # Andrew's account and merged into one CSV by scripts/make_openaddresses_csv.py, each point
    # tagged with its Census county. Terms differ by source (docs/DATA-SOURCES.md, "OpenAddresses,
    # state by state"); Andrew's rule (2026-12-05) is to use every source we can reasonably reach.
    # Two counties are held out of the index for the search corpus (app/corpus/search/README.md):
    # Ravalli (26,218 points) and Rosebud (4,803, rural).
    address_points=AddressPoints(
        source=Source(
            key="us/oa-mt-addresses.csv",
            url="https://batch.openaddresses.io/data?source=us/mt",
            licence="per source (OpenAddresses' Montana sources; see docs/DATA-SOURCES.md)",
            attribution="Montana and its counties and cities, via OpenAddresses",
            manual="Made from OpenAddresses' Montana sources with an account: "
                   "set -a; . ../.env; set +a; uv run python scripts/make_openaddresses_csv.py mt 30",
        ),
        schema="nena-csv",
        hold_out={"County": frozenset({"RAVALLI", "ROSEBUD"})},
    ),
    address_points_credit={"text": "Address points: Montana's state, county and city registers, via OpenAddresses",
                           "url": "https://openaddresses.io"},
)

REGION = STATE.region
ADDRESS_POINTS = STATE.address_points
build_zones, build_roads, build_walkability, build_geocode, build_basemap, build_manifest = STATE.steps()
build_transit = STATE.build_transit
