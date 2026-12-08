"""Nebraska. Its region is clipped to a ring (``area``): the state plus 30 miles, less any other
country's land, drawn by ``scripts/make_area.py 31``. Scaffolded by ``scripts/make_us_state.py ne``.
Everything shared by US states is in ``us_state.py``; sources and why: ``docs/DATA-SOURCES.md``.
"""

from __future__ import annotations

from ..address_points import AddressPoints
from ..sources import Source
from .us_state import UsState

STATE = UsState(
    timezone="America/Chicago",
    id="us-ne",
    name="Nebraska",
    fips="31",
    code="ne",
    # The state plus 30 miles (scripts/make_area.py 31). Its bounds are the region's bbox.
    area=[
        [-104.65, 40.91], [-104.67, 43.09], [-104.54, 43.29], [-104.41, 43.38], [-104.25, 43.44], [-104.0, 43.46],
        [-98.5, 43.46], [-98.26, 43.43], [-98.03, 43.31], [-97.83, 43.33], [-97.17, 43.32], [-96.36, 43.05],
        [-96.17, 42.92], [-95.98, 42.83], [-95.85, 42.71], [-95.78, 42.58], [-95.71, 42.32], [-95.55, 42.13],
        [-95.46, 41.88], [-95.45, 41.76], [-95.33, 41.58], [-95.24, 41.25], [-95.21, 40.85], [-95.09, 40.71],
        [-95.05, 40.56], [-94.75, 40.16], [-94.71, 39.93], [-94.76, 39.81], [-94.89, 39.66], [-95.03, 39.59],
        [-95.25, 39.54], [-102.17, 39.55], [-102.43, 39.64], [-102.6, 39.82], [-102.65, 40.0], [-102.66, 40.54],
        [-104.11, 40.54], [-104.34, 40.59], [-104.48, 40.67], [-104.59, 40.78],
    ],
    default_view={"center": [-99.7, 41.5], "zoom": 5.9},
    # the ring reaches these states (km² of each within the 30 miles: south-dakota 30,332, kansas 28,707, colorado 14,826, iowa 14,192, wyoming 12,618, missouri 4,476)
    extracts=['nebraska', 'south-dakota', 'kansas', 'colorado', 'iowa', 'wyoming', 'missouri'],
    # z13 for the box is 83 MB (dry run), under the 500 MB a file may be
    basemap_max_zoom=13,
    # OpenAddresses' sources for the state (417,687 points after repeats), downloaded with
    # Andrew's account and merged into one CSV by scripts/make_openaddresses_csv.py, each point
    # tagged with its Census county. Terms differ by source (docs/DATA-SOURCES.md, "OpenAddresses,
    # state by state"); Andrew's rule (2026-12-05) is to use every source we can reasonably reach.
    # Two ZIP codes are held out of the index for the search corpus (app/corpus/search/README.md):
    # 68114 (5,973 points) and 68520 (1,692, rural).
    address_points=AddressPoints(
        source=Source(
            key="us/oa-ne-addresses.csv",
            url="https://batch.openaddresses.io/data?source=us/ne",
            licence="per source (OpenAddresses' Nebraska sources; see docs/DATA-SOURCES.md)",
            attribution="Nebraska and its counties and cities, via OpenAddresses",
            manual="Made from OpenAddresses' Nebraska sources with an account: "
                   "set -a; . ../.env; set +a; uv run python scripts/make_openaddresses_csv.py ne 31",
        ),
        schema="nena-csv",
        hold_out={"Post_Code": frozenset({"68114", "68520"})},
    ),
    address_points_credit={"text": "Address points: Nebraska's state, county and city registers, via OpenAddresses",
                           "url": "https://openaddresses.io"},
)

REGION = STATE.region
ADDRESS_POINTS = STATE.address_points
build_zones, build_roads, build_walkability, build_geocode, build_basemap, build_manifest = STATE.steps()
build_transit = STATE.build_transit
