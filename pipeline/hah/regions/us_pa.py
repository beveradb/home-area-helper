"""Pennsylvania. Its region is clipped to a ring (``area``): the state plus 30 miles, less any other
country's land, drawn by ``scripts/make_area.py 42``. Scaffolded by ``scripts/make_us_state.py pa``.
Everything shared by US states is in ``us_state.py``; sources and why: ``docs/DATA-SOURCES.md``.
"""

from __future__ import annotations

from ..address_points import AddressPoints
from ..sources import Source
from .us_state import UsState

STATE = UsState(
    train_label="Train, subway & light rail",
    id="us-pa",
    name="Pennsylvania",
    fips="42",
    code="pa",
    # The state plus 30 miles (scripts/make_area.py 42). Its bounds are the region's bbox.
    area=[
        [-81.11, 39.67], [-81.12, 42.07], [-81.06, 42.2], [-80.98, 42.28], [-80.26, 42.39], [-79.47, 42.67],
        [-79.33, 42.59], [-79.21, 42.45], [-75.35, 42.45], [-75.18, 42.44], [-74.96, 42.35], [-74.6, 42.1],
        [-74.5, 41.98], [-74.45, 41.83], [-74.25, 41.71], [-74.12, 41.51], [-74.08, 41.38], [-74.13, 41.2],
        [-74.45, 40.85], [-74.5, 40.68], [-74.3, 40.48], [-74.17, 40.32], [-74.13, 40.19], [-74.14, 40.04],
        [-74.19, 39.95], [-74.27, 39.85], [-74.43, 39.75], [-74.62, 39.67], [-74.81, 39.51], [-75.2, 39.38],
        [-75.43, 39.35], [-75.65, 39.28], [-80.43, 39.27], [-80.69, 39.29], [-80.85, 39.34], [-80.97, 39.43],
        [-81.06, 39.54],
    ],
    default_view={"center": [-77.6, 41.0], "zoom": 6.5},
    # the ring reaches these states (km² of each within the 30 miles: new-york 24,540, new-jersey 12,959, maryland 11,066, west-virginia 10,913, ohio 10,478, delaware 1,138, virginia 278)
    extracts=['pennsylvania', 'new-york', 'new-jersey', 'maryland', 'west-virginia', 'ohio', 'delaware', 'virginia'],
    # z13 for the box is 242 MB (dry run), under the 500 MB a file may be
    basemap_max_zoom=13,
    # OpenAddresses' sources for the state (5,486,314 points after repeats), downloaded with
    # Andrew's account and merged into one CSV by scripts/make_openaddresses_csv.py, each point
    # tagged with its Census county. Terms differ by source (docs/DATA-SOURCES.md, "OpenAddresses,
    # state by state"); Andrew's rule (2026-12-05) is to use every source we can reasonably reach.
    # Two counties are held out of the index for the search corpus (app/corpus/search/README.md):
    # Beaver (81,940 points) and Wyoming (15,619, rural).
    address_points=AddressPoints(
        source=Source(
            key="us/oa-pa-addresses.csv",
            url="https://batch.openaddresses.io/data?source=us/pa",
            licence="per source (OpenAddresses' Pennsylvania sources; see docs/DATA-SOURCES.md)",
            attribution="Pennsylvania and its counties and cities, via OpenAddresses",
            manual="Made from OpenAddresses' Pennsylvania sources with an account: "
                   "set -a; . ../.env; set +a; uv run python scripts/make_openaddresses_csv.py pa 42",
        ),
        schema="nena-csv",
        hold_out={"County": frozenset({"BEAVER", "WYOMING"})},
    ),
    address_points_credit={"text": "Address points: Pennsylvania's state, county and city registers, via OpenAddresses",
                           "url": "https://openaddresses.io"},
)

REGION = STATE.region
ADDRESS_POINTS = STATE.address_points
build_zones, build_roads, build_walkability, build_geocode, build_basemap, build_manifest = STATE.steps()
build_transit = STATE.build_transit
