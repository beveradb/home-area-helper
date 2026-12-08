"""Oregon. Its region is clipped to a ring (``area``): the state plus 30 miles, less any other
country's land, drawn by ``scripts/make_area.py 41``. Scaffolded by ``scripts/make_us_state.py or``.
Everything shared by US states is in ``us_state.py``; sources and why: ``docs/DATA-SOURCES.md``.
"""

from __future__ import annotations

from ..address_points import AddressPoints
from ..sources import Source
from .us_state import UsState

STATE = UsState(
    timezone="America/Los_Angeles",
    id="us-or",
    name="Oregon",
    fips="41",
    code="or",
    # The state plus 30 miles (scripts/make_area.py 41). Its bounds are the region's bbox.
    area=[
        [-125.21, 42.81], [-125.03, 43.43], [-124.87, 43.64], [-124.81, 43.87], [-124.73, 44.85], [-124.65, 45.22],
        [-124.62, 45.63], [-124.7, 46.37], [-124.56, 46.59], [-124.3, 46.73], [-123.43, 46.75], [-122.87, 46.63],
        [-122.41, 46.41], [-122.19, 46.12], [-121.56, 46.21], [-121.04, 46.14], [-119.06, 46.48], [-116.82, 46.47],
        [-116.52, 46.39], [-116.07, 46.09], [-115.81, 45.71], [-115.85, 45.43], [-116.41, 44.5], [-116.3, 44.37],
        [-116.24, 44.17], [-116.38, 43.69], [-116.4, 41.95], [-116.5, 41.73], [-116.79, 41.56], [-118.7, 41.51],
        [-124.34, 41.53], [-124.74, 41.7], [-124.96, 41.96], [-125.06, 42.25], [-125.07, 42.48],
    ],
    default_view={"center": [-120.5, 44.1], "zoom": 6.0},
    # the ring reaches these states (km² of each within the 30 miles: washington 29,220, idaho 25,728, california 16,669, nevada 13,666)
    extracts=['oregon', 'washington', 'idaho', 'california', 'nevada'],
    # z13 for the box is 141 MB (dry run), under the 500 MB a file may be
    basemap_max_zoom=13,
    # OpenAddresses' sources for the state (4,014,346 points after repeats), downloaded with
    # Andrew's account and merged into one CSV by scripts/make_openaddresses_csv.py, each point
    # tagged with its Census county. Terms differ by source (docs/DATA-SOURCES.md, "OpenAddresses,
    # state by state"); Andrew's rule (2026-12-05) is to use every source we can reasonably reach.
    # Two counties are held out of the index for the search corpus (app/corpus/search/README.md):
    # Klamath (60,115 points) and Wallowa (8,948, rural).
    address_points=AddressPoints(
        source=Source(
            key="us/oa-or-addresses.csv",
            url="https://batch.openaddresses.io/data?source=us/or",
            licence="per source (OpenAddresses' Oregon sources; see docs/DATA-SOURCES.md)",
            attribution="Oregon and its counties and cities, via OpenAddresses",
            manual="Made from OpenAddresses' Oregon sources with an account: "
                   "set -a; . ../.env; set +a; uv run python scripts/make_openaddresses_csv.py or 41",
        ),
        schema="nena-csv",
        hold_out={"County": frozenset({"KLAMATH", "WALLOWA"})},
    ),
    address_points_credit={"text": "Address points: Oregon's state, county and city registers, via OpenAddresses",
                           "url": "https://openaddresses.io"},
)

REGION = STATE.region
ADDRESS_POINTS = STATE.address_points
build_zones, build_roads, build_walkability, build_geocode, build_basemap, build_manifest = STATE.steps()
build_transit = STATE.build_transit
