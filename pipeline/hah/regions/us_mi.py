"""Michigan. Its region is clipped to a ring (``area``): the state plus 30 miles, less any other
country's land, drawn by ``scripts/make_area.py 26``. Scaffolded by ``scripts/make_us_state.py mi``.
Everything shared by US states is in ``us_state.py``; sources and why: ``docs/DATA-SOURCES.md``.
"""

from __future__ import annotations

from ..address_points import AddressPoints
from ..sources import Source
from .us_state import UsState

STATE = UsState(
    timezone="America/Detroit",
    id="us-mi",
    name="Michigan",
    fips="26",
    code="mi",
    # The state plus 30 miles (scripts/make_area.py 26). Its bounds are the region's bbox.
    area=[
        [-91.16, 46.71], [-90.73, 47.1], [-89.7, 47.4], [-90.01, 47.71], [-89.98, 48.1], [-89.38, 48.11],
        [-88.37, 48.44], [-86.99, 47.78], [-86.83, 47.44], [-86.96, 47.1], [-85.48, 47.3], [-84.8, 47.01],
        [-84.53, 46.6], [-83.93, 46.6], [-83.95, 46.27], [-83.49, 46.21], [-83.32, 46.04], [-83.38, 45.87],
        [-82.57, 45.35], [-82.45, 45.03], [-82.55, 44.55], [-82.18, 44.36], [-82.03, 43.5], [-82.4, 42.53],
        [-82.99, 42.19], [-83.02, 42.0], [-82.56, 41.75], [-82.93, 41.33], [-83.36, 41.17], [-87.26, 41.31],
        [-87.54, 41.8], [-86.96, 42.63], [-87.28, 43.63], [-86.99, 44.77], [-87.48, 44.53], [-88.08, 44.63],
        [-88.68, 45.43], [-90.65, 45.93], [-91.11, 46.34],
    ],
    default_view={"center": [-86.4, 45.0], "zoom": 5.5},
    # the ring reaches these states (km² of each within the 30 miles: wisconsin 18,309, indiana 9,518, ohio 6,669, minnesota 211)
    extracts=['michigan', 'wisconsin', 'indiana', 'ohio', 'minnesota'],
    # z13 for the box is 329 MB (dry run), under the 500 MB a file may be
    basemap_max_zoom=13,
    # OpenAddresses' sources for the state (5,675,639 points after repeats), downloaded with
    # Andrew's account and merged into one CSV by scripts/make_openaddresses_csv.py, each point
    # tagged with its Census county. Terms differ by source (docs/DATA-SOURCES.md, "OpenAddresses,
    # state by state"); Andrew's rule (2026-12-05) is to use every source we can reasonably reach.
    # Two counties are held out of the index for the search corpus (app/corpus/search/README.md):
    # Saginaw (84,105 points) and Mason (17,783, rural).
    address_points=AddressPoints(
        source=Source(
            key="us/oa-mi-addresses.csv",
            url="https://batch.openaddresses.io/data?source=us/mi",
            licence="per source (OpenAddresses' Michigan sources; see docs/DATA-SOURCES.md)",
            attribution="Michigan and its counties and cities, via OpenAddresses",
            manual="Made from OpenAddresses' Michigan sources with an account: "
                   "set -a; . ../.env; set +a; uv run python scripts/make_openaddresses_csv.py mi 26",
        ),
        schema="nena-csv",
        hold_out={"County": frozenset({"SAGINAW", "MASON"})},
    ),
    address_points_credit={"text": "Address points: Michigan's state, county and city registers, via OpenAddresses",
                           "url": "https://openaddresses.io"},
)

REGION = STATE.region
ADDRESS_POINTS = STATE.address_points
build_zones, build_roads, build_walkability, build_geocode, build_basemap, build_manifest = STATE.steps()
build_transit = STATE.build_transit
