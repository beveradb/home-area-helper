"""Illinois. Its region is clipped to a ring (``area``): the state plus 30 miles, less any other
country's land, drawn by ``scripts/make_area.py 17``. Scaffolded by ``scripts/make_us_state.py il``.
Everything shared by US states is in ``us_state.py``; sources and why: ``docs/DATA-SOURCES.md``.
"""

from __future__ import annotations

from ..address_points import AddressPoints
from ..sources import Source
from .us_state import UsState

STATE = UsState(
    timezone="America/Chicago",
    train_label="Train, 'L' & light rail",
    id="us-il",
    name="Illinois",
    fips="17",
    code="il",
    # The state plus 30 miles (scripts/make_area.py 17). Its bounds are the region's bbox.
    area=[
        [-92.12, 40.33], [-91.98, 40.76], [-91.68, 41.03], [-91.74, 41.33], [-91.59, 41.67], [-91.33, 41.85],
        [-90.9, 41.94], [-91.22, 42.25], [-91.3, 42.43], [-91.25, 42.69], [-91.03, 42.9], [-90.69, 42.99],
        [-87.79, 42.98], [-87.35, 42.85], [-87.19, 42.65], [-87.16, 42.37], [-86.89, 41.8], [-86.91, 39.34],
        [-86.96, 39.16], [-86.88, 38.72], [-86.97, 38.47], [-87.41, 37.87], [-87.54, 37.24], [-87.84, 37.03],
        [-88.04, 36.73], [-88.31, 36.6], [-88.74, 36.61], [-89.22, 36.49], [-89.53, 36.55], [-89.78, 36.67],
        [-90.08, 37.09], [-90.1, 37.41], [-90.37, 37.53], [-90.84, 37.92], [-90.97, 38.16], [-90.95, 38.48],
        [-91.2, 38.69], [-91.33, 39.01], [-91.93, 39.51], [-92.11, 39.93],
    ],
    default_view={"center": [-89.5, 39.7], "zoom": 5.8},
    # the ring reaches these states (km² of each within the 30 miles: missouri 26,782, indiana 21,499, iowa 15,597, wisconsin 12,049, kentucky 11,293)
    extracts=['illinois', 'missouri', 'indiana', 'iowa', 'wisconsin', 'kentucky'],
    # z13 for the box is 191 MB (dry run), under the 500 MB a file may be
    basemap_max_zoom=13,
    # OpenAddresses' sources for the state (4,505,137 points after repeats), downloaded with
    # Andrew's account and merged into one CSV by scripts/make_openaddresses_csv.py, each point
    # tagged with its Census county. Terms differ by source (docs/DATA-SOURCES.md, "OpenAddresses,
    # state by state"); Andrew's rule (2026-12-05) is to use every source we can reasonably reach.
    # Two counties are held out of the index for the search corpus (app/corpus/search/README.md):
    # Kendall (57,838 points) and Randolph (13,359, rural).
    address_points=AddressPoints(
        source=Source(
            key="us/oa-il-addresses.csv",
            url="https://batch.openaddresses.io/data?source=us/il",
            licence="per source (OpenAddresses' Illinois sources; see docs/DATA-SOURCES.md)",
            attribution="Illinois and its counties and cities, via OpenAddresses",
            manual="Made from OpenAddresses' Illinois sources with an account: "
                   "set -a; . ../.env; set +a; uv run python scripts/make_openaddresses_csv.py il 17",
        ),
        schema="nena-csv",
        hold_out={"County": frozenset({"KENDALL", "RANDOLPH"})},
    ),
    address_points_credit={"text": "Address points: Illinois' state, county and city registers, via OpenAddresses",
                           "url": "https://openaddresses.io"},
)

REGION = STATE.region
ADDRESS_POINTS = STATE.address_points
build_zones, build_roads, build_walkability, build_geocode, build_basemap, build_manifest = STATE.steps()
build_transit = STATE.build_transit
