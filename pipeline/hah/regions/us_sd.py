"""South Dakota. Its region is clipped to a ring (``area``): the state plus 30 miles, less any other
country's land, drawn by ``scripts/make_area.py 46``. Scaffolded by ``scripts/make_us_state.py sd``.
Everything shared by US states is in ``us_state.py``; sources and why: ``docs/DATA-SOURCES.md``.
"""

from __future__ import annotations

from ..address_points import AddressPoints
from ..sources import Source
from .us_state import UsState

STATE = UsState(
    timezone="America/Chicago",
    id="us-sd",
    name="South Dakota",
    fips="46",
    code="sd",
    # The state plus 30 miles (scripts/make_area.py 46). Its bounds are the region's bbox.
    area=[
        [-104.67, 42.95], [-104.69, 45.99], [-104.62, 46.16], [-104.55, 46.24], [-104.41, 46.33], [-104.11, 46.4],
        [-96.56, 46.39], [-96.26, 46.34], [-96.07, 46.23], [-95.95, 46.08], [-95.92, 46.0], [-95.92, 45.87],
        [-95.99, 45.65], [-95.87, 45.49], [-95.82, 45.35], [-95.83, 43.49], [-95.87, 43.33], [-95.82, 43.12],
        [-95.83, 43.03], [-95.93, 42.77], [-95.84, 42.56], [-95.85, 42.38], [-95.92, 42.25], [-96.08, 42.12],
        [-96.31, 42.04], [-96.51, 42.03], [-96.91, 42.11], [-97.06, 42.2], [-97.15, 42.29], [-97.46, 42.39],
        [-97.61, 42.39], [-97.86, 42.32], [-98.11, 42.31], [-98.28, 42.35], [-98.76, 42.54], [-104.04, 42.55],
        [-104.33, 42.59], [-104.56, 42.74], [-104.64, 42.86],
    ],
    default_view={"center": [-100.2, 44.2], "zoom": 6.1},
    # the ring reaches these states (km² of each within the 30 miles: nebraska 31,583, north-dakota 27,881, minnesota 15,667, wyoming 12,586, iowa 7,437, montana 6,917)
    extracts=['south-dakota', 'nebraska', 'north-dakota', 'minnesota', 'wyoming', 'iowa', 'montana'],
    # z13 for the box is 60 MB (dry run), under the 500 MB a file may be
    basemap_max_zoom=13,
    # OpenAddresses' sources for the state (248,896 points after repeats), downloaded with
    # Andrew's account and merged into one CSV by scripts/make_openaddresses_csv.py, each point
    # tagged with its Census county. Terms differ by source (docs/DATA-SOURCES.md, "OpenAddresses,
    # state by state"); Andrew's rule (2026-12-05) is to use every source we can reasonably reach.
    # Two counties are held out of the index for the search corpus (app/corpus/search/README.md):
    # Davison (8,289 points) and Butte (5,834, rural).
    address_points=AddressPoints(
        source=Source(
            key="us/oa-sd-addresses.csv",
            url="https://batch.openaddresses.io/data?source=us/sd",
            licence="per source (OpenAddresses' South Dakota sources; see docs/DATA-SOURCES.md)",
            attribution="South Dakota and its counties and cities, via OpenAddresses",
            manual="Made from OpenAddresses' South Dakota sources with an account: "
                   "set -a; . ../.env; set +a; uv run python scripts/make_openaddresses_csv.py sd 46",
        ),
        schema="nena-csv",
        hold_out={"County": frozenset({"DAVISON", "BUTTE"})},
    ),
    address_points_credit={"text": "Address points: South Dakota's state, county and city registers, via OpenAddresses",
                           "url": "https://openaddresses.io"},
)

REGION = STATE.region
ADDRESS_POINTS = STATE.address_points
build_zones, build_roads, build_walkability, build_geocode, build_basemap, build_manifest = STATE.steps()
build_transit = STATE.build_transit
