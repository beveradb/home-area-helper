"""Vermont. Its region is clipped to a ring (``area``): the state plus 30 miles, less any other
country's land, drawn by ``scripts/make_area.py 50``. Scaffolded by ``scripts/make_us_state.py vt``.
Everything shared by US states is in ``us_state.py``; sources and why: ``docs/DATA-SOURCES.md``.
"""

from __future__ import annotations

from ..address_points import AddressPoints
from ..sources import Source
from .us_state import UsState

STATE = UsState(
    id="us-vt",
    name="Vermont",
    fips="50",
    code="vt",
    # The state plus 30 miles (scripts/make_area.py 50). Its bounds are the region's bbox.
    area=[
        [-74.04, 44.19], [-73.97, 44.41], [-74.02, 44.6], [-73.99, 45.03], [-71.52, 45.05], [-71.43, 45.2],
        [-71.49, 45.23], [-71.44, 45.26], [-71.31, 45.32], [-71.16, 45.27], [-71.04, 45.36], [-70.9, 45.23],
        [-70.83, 45.1], [-70.83, 44.96], [-70.92, 44.71], [-70.9, 44.57], [-70.94, 44.43], [-71.09, 44.22],
        [-71.41, 44.01], [-71.61, 43.62], [-71.77, 43.4], [-71.86, 42.84], [-71.84, 42.71], [-71.87, 42.58],
        [-71.99, 42.42], [-72.24, 42.3], [-72.48, 42.27], [-73.41, 42.3], [-73.62, 42.36], [-73.79, 42.49],
        [-73.87, 42.61], [-73.91, 42.75], [-73.88, 43.26], [-74.01, 43.41], [-74.06, 43.55], [-74.02, 43.79],
        [-74.07, 44.02],
    ],
    default_view={"center": [-72.5, 43.9], "zoom": 7.0},
    # the ring reaches these states (km² of each within the 30 miles: new-york 14,395, new-hampshire 14,216, massachusetts 5,275, maine 1,098)
    extracts=['vermont', 'new-york', 'new-hampshire', 'massachusetts', 'maine'],
    # z13 for the box is 92 MB (dry run), under the 500 MB a file may be
    basemap_max_zoom=13,
    # OpenAddresses' sources for the state (360,415 points after repeats), downloaded with
    # Andrew's account and merged into one CSV by scripts/make_openaddresses_csv.py, each point
    # tagged with its Census county. Terms differ by source (docs/DATA-SOURCES.md, "OpenAddresses,
    # state by state"); Andrew's rule (2026-12-05) is to use every source we can reasonably reach.
    # Two counties are held out of the index for the search corpus (app/corpus/search/README.md):
    # Franklin (26,568 points) and Essex (7,091, rural).
    address_points=AddressPoints(
        source=Source(
            key="us/oa-vt-addresses.csv",
            url="https://batch.openaddresses.io/data?source=us/vt",
            licence="per source (OpenAddresses' Vermont sources; see docs/DATA-SOURCES.md)",
            attribution="Vermont and its counties and cities, via OpenAddresses",
            manual="Made from OpenAddresses' Vermont sources with an account: "
                   "set -a; . ../.env; set +a; uv run python scripts/make_openaddresses_csv.py vt 50",
        ),
        schema="nena-csv",
        hold_out={"County": frozenset({"FRANKLIN", "ESSEX"})},
    ),
    address_points_credit={"text": "Address points: Vermont's state, county and city registers, via OpenAddresses",
                           "url": "https://openaddresses.io"},
)

REGION = STATE.region
ADDRESS_POINTS = STATE.address_points
build_zones, build_roads, build_walkability, build_geocode, build_basemap, build_manifest = STATE.steps()
build_transit = STATE.build_transit
