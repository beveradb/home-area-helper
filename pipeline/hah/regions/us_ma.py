"""Massachusetts. Its region is clipped to a ring (``area``): the state plus 30 miles, less any other
country's land, drawn by ``scripts/make_area.py 25``. Scaffolded by ``scripts/make_us_state.py ma``.
Everything shared by US states is in ``us_state.py``; sources and why: ``docs/DATA-SOURCES.md``.
"""

from __future__ import annotations

from ..address_points import AddressPoints
from ..sources import Source
from .us_state import UsState

STATE = UsState(
    train_label="Train, subway & light rail",
    id="us-ma",
    name="Massachusetts",
    fips="25",
    code="ma",
    # The state plus 30 miles (scripts/make_area.py 25). Its bounds are the region's bbox.
    area=[
        [-74.13, 42.11], [-73.83, 42.95], [-73.69, 43.09], [-73.48, 43.18], [-73.25, 43.21], [-71.57, 43.17],
        [-71.06, 43.34], [-70.83, 43.35], [-70.58, 43.31], [-70.38, 43.21], [-70.04, 42.89], [-69.96, 42.72],
        [-69.97, 42.52], [-69.62, 42.37], [-69.43, 42.15], [-69.31, 41.78], [-69.32, 41.6], [-69.39, 41.44],
        [-69.35, 41.32], [-69.36, 41.16], [-69.43, 41.03], [-69.53, 40.92], [-69.81, 40.8], [-70.17, 40.78],
        [-70.48, 40.86], [-70.71, 40.79], [-71.0, 40.81], [-71.21, 40.89], [-71.39, 41.08], [-71.57, 41.18],
        [-71.67, 41.29], [-71.73, 41.43], [-71.86, 41.55], [-72.47, 41.57], [-72.85, 41.53], [-73.08, 41.58],
        [-73.62, 41.59], [-73.83, 41.66], [-74.0, 41.78], [-74.1, 41.94],
    ],
    default_view={"center": [-71.7, 42.1], "zoom": 7.2},
    # the ring reaches these states (km² of each within the 30 miles: new-york 7,482, new-hampshire 6,961, connecticut 6,954, vermont 3,061, rhode-island 2,626, maine 451)
    extracts=['massachusetts', 'new-york', 'new-hampshire', 'connecticut', 'vermont', 'rhode-island', 'maine'],
    # z13 for the box is 143 MB (dry run), under the 500 MB a file may be
    basemap_max_zoom=13,
    # OpenAddresses' sources for the state (2,592,919 points after repeats), downloaded with
    # Andrew's account and merged into one CSV by scripts/make_openaddresses_csv.py, each point
    # tagged with its Census county. Terms differ by source (docs/DATA-SOURCES.md, "OpenAddresses,
    # state by state"); Andrew's rule (2026-12-05) is to use every source we can reasonably reach.
    # Two counties are held out of the index for the search corpus (app/corpus/search/README.md):
    # Franklin (32,770 points) and Nantucket (12,425, rural).
    address_points=AddressPoints(
        source=Source(
            key="us/oa-ma-addresses.csv",
            url="https://batch.openaddresses.io/data?source=us/ma",
            licence="per source (OpenAddresses' Massachusetts sources; see docs/DATA-SOURCES.md)",
            attribution="Massachusetts and its counties and cities, via OpenAddresses",
            manual="Made from OpenAddresses' Massachusetts sources with an account: "
                   "set -a; . ../.env; set +a; uv run python scripts/make_openaddresses_csv.py ma 25",
        ),
        schema="nena-csv",
        hold_out={"County": frozenset({"FRANKLIN", "NANTUCKET"})},
    ),
    address_points_credit={"text": "Address points: Massachusetts' state, county and city registers, via OpenAddresses",
                           "url": "https://openaddresses.io"},
)

REGION = STATE.region
ADDRESS_POINTS = STATE.address_points
build_zones, build_roads, build_walkability, build_geocode, build_basemap, build_manifest = STATE.steps()
build_transit = STATE.build_transit
