"""New Jersey. Its region is clipped to a ring (``area``): the state plus 30 miles, less any other
country's land, drawn by ``scripts/make_area.py 34``. Scaffolded by ``scripts/make_us_state.py nj``.
Everything shared by US states is in ``us_state.py``; sources and why: ``docs/DATA-SOURCES.md``.
"""

from __future__ import annotations

from ..address_points import AddressPoints
from ..sources import Source
from .us_state import UsState

STATE = UsState(
    train_label="Train, subway & light rail",
    id="us-nj",
    name="New Jersey",
    fips="34",
    code="nj",
    # The state plus 30 miles (scripts/make_area.py 34). Its bounds are the region's bbox.
    area=[
        [-76.15, 39.68], [-76.09, 39.82], [-75.94, 40.02], [-75.79, 40.15], [-75.61, 40.25], [-75.75, 40.42],
        [-75.8, 40.6], [-75.79, 40.82], [-75.74, 40.96], [-75.7, 41.15], [-75.62, 41.26], [-75.41, 41.43],
        [-75.31, 41.56], [-75.12, 41.71], [-74.95, 41.78], [-74.77, 41.81], [-74.48, 41.78], [-73.55, 41.37],
        [-73.42, 41.28], [-73.33, 41.17], [-73.29, 41.03], [-73.3, 40.93], [-73.43, 40.63], [-73.38, 40.44],
        [-73.38, 40.27], [-73.53, 39.62], [-73.87, 39.15], [-74.0, 39.04], [-74.15, 38.95], [-74.32, 38.72],
        [-74.52, 38.57], [-74.73, 38.5], [-74.96, 38.47], [-75.15, 38.5], [-75.37, 38.6], [-75.48, 38.72],
        [-75.55, 38.85], [-75.97, 39.15], [-76.06, 39.25], [-76.13, 39.41],
    ],
    default_view={"center": [-74.7, 40.1], "zoom": 7.0},
    # the ring reaches these states (km² of each within the 30 miles: pennsylvania 12,093, new-york 7,965, delaware 3,604, maryland 1,624, connecticut 542)
    extracts=['new-jersey', 'pennsylvania', 'new-york', 'delaware', 'maryland', 'connecticut'],
    # z13 for the box is 119 MB (dry run), under the 500 MB a file may be
    basemap_max_zoom=13,
    # OpenAddresses' sources for the state (3,591,242 points after repeats), downloaded with
    # Andrew's account and merged into one CSV by scripts/make_openaddresses_csv.py, each point
    # tagged with its Census county. Terms differ by source (docs/DATA-SOURCES.md, "OpenAddresses,
    # state by state"); Andrew's rule (2026-12-05) is to use every source we can reasonably reach.
    # Two counties are held out of the index for the search corpus (app/corpus/search/README.md):
    # Hunterdon (51,157 points) and Salem (26,332, rural).
    address_points=AddressPoints(
        source=Source(
            key="us/oa-nj-addresses.csv",
            url="https://batch.openaddresses.io/data?source=us/nj",
            licence="per source (OpenAddresses' New Jersey sources; see docs/DATA-SOURCES.md)",
            attribution="New Jersey and its counties and cities, via OpenAddresses",
            manual="Made from OpenAddresses' New Jersey sources with an account: "
                   "set -a; . ../.env; set +a; uv run python scripts/make_openaddresses_csv.py nj 34",
        ),
        schema="nena-csv",
        hold_out={"County": frozenset({"HUNTERDON", "SALEM"})},
    ),
    address_points_credit={"text": "Address points: New Jersey's state, county and city registers, via OpenAddresses",
                           "url": "https://openaddresses.io"},
)

REGION = STATE.region
ADDRESS_POINTS = STATE.address_points
build_zones, build_roads, build_walkability, build_geocode, build_basemap, build_manifest = STATE.steps()
build_transit = STATE.build_transit
