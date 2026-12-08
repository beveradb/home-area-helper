"""Georgia. Its region is clipped to a ring (``area``): the state plus 30 miles, less any other
country's land, drawn by ``scripts/make_area.py 13``. Scaffolded by ``scripts/make_us_state.py ga``.
Everything shared by US states is in ``us_state.py``; sources and why: ``docs/DATA-SOURCES.md``.
"""

from __future__ import annotations

from ..address_points import AddressPoints
from ..sources import Source
from .us_state import UsState

STATE = UsState(
    train_label="Train, MARTA rail & streetcar",
    id="us-ga",
    name="Georgia",
    fips="13",
    code="ga",
    # The state plus 30 miles (scripts/make_area.py 13). Its bounds are the region's bbox.
    area=[
        [-86.18, 34.97], [-86.15, 35.15], [-86.04, 35.31], [-85.87, 35.41], [-85.66, 35.46], [-83.09, 35.48],
        [-82.87, 35.44], [-82.67, 35.32], [-82.53, 35.1], [-82.54, 34.87], [-82.35, 34.69], [-82.19, 34.39],
        [-81.5, 33.78], [-81.31, 33.5], [-81.03, 33.29], [-80.86, 32.88], [-80.69, 32.69], [-80.58, 32.44],
        [-80.41, 32.32], [-80.3, 32.15], [-80.31, 31.84], [-80.58, 31.52], [-80.85, 30.92], [-80.91, 30.59],
        [-80.99, 30.43], [-81.24, 30.26], [-81.51, 30.23], [-81.76, 29.95], [-82.14, 29.88], [-82.44, 29.94],
        [-82.64, 30.11], [-84.94, 30.23], [-85.3, 30.41], [-85.43, 30.57], [-85.66, 31.11], [-85.63, 31.48],
        [-85.7, 31.9], [-85.57, 32.36], [-85.74, 32.77],
    ],
    default_view={"center": [-83.2, 32.7], "zoom": 6.2},
    # the ring reaches these states (km² of each within the 30 miles: alabama 22,368, florida 21,838, south-carolina 20,214, tennessee 7,948, north-carolina 6,221)
    extracts=['georgia', 'alabama', 'florida', 'south-carolina', 'tennessee', 'north-carolina'],
    # z13 for the box is 270 MB (dry run), under the 500 MB a file may be
    basemap_max_zoom=13,
    # OpenAddresses' sources for the state (4,453,283 points after repeats), downloaded with
    # Andrew's account and merged into one CSV by scripts/make_openaddresses_csv.py, each point
    # tagged with its Census county. Terms differ by source (docs/DATA-SOURCES.md, "OpenAddresses,
    # state by state"); Andrew's rule (2026-12-05) is to use every source we can reasonably reach.
    # Two counties are held out of the index for the search corpus (app/corpus/search/README.md):
    # Coweta (66,520 points) and Berrien (13,454, rural).
    address_points=AddressPoints(
        source=Source(
            key="us/oa-ga-addresses.csv",
            url="https://batch.openaddresses.io/data?source=us/ga",
            licence="per source (OpenAddresses' Georgia sources; see docs/DATA-SOURCES.md)",
            attribution="Georgia and its counties and cities, via OpenAddresses",
            manual="Made from OpenAddresses' Georgia sources with an account: "
                   "set -a; . ../.env; set +a; uv run python scripts/make_openaddresses_csv.py ga 13",
        ),
        schema="nena-csv",
        hold_out={"County": frozenset({"COWETA", "BERRIEN"})},
    ),
    address_points_credit={"text": "Address points: Georgia's state, county and city registers, via OpenAddresses",
                           "url": "https://openaddresses.io"},
)

REGION = STATE.region
ADDRESS_POINTS = STATE.address_points
build_zones, build_roads, build_walkability, build_geocode, build_basemap, build_manifest = STATE.steps()
build_transit = STATE.build_transit
