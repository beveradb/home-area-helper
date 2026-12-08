"""Nevada. Its region is clipped to a ring (``area``): the state plus 30 miles, less any other
country's land, drawn by ``scripts/make_area.py 32``. Scaffolded by ``scripts/make_us_state.py nv``.
Everything shared by US states is in ``us_state.py``; sources and why: ``docs/DATA-SOURCES.md``.
"""

from __future__ import annotations

from ..address_points import AddressPoints
from ..sources import Source
from .us_state import UsState

STATE = UsState(
    timezone="America/Los_Angeles",
    id="us-nv",
    name="Nevada",
    fips="32",
    code="nv",
    # The state plus 30 miles (scripts/make_area.py 32). Its bounds are the region's bbox.
    area=[
        [-120.59, 39.32], [-120.6, 42.04], [-120.58, 42.13], [-120.5, 42.25], [-120.42, 42.32], [-120.28, 42.39],
        [-120.11, 42.44], [-119.89, 42.45], [-114.04, 42.44], [-113.81, 42.41], [-113.62, 42.32], [-113.54, 42.25],
        [-113.49, 42.17], [-113.45, 42.09], [-113.44, 42.0], [-113.49, 36.14], [-113.53, 36.02], [-113.65, 35.82],
        [-113.73, 35.73], [-113.91, 35.62], [-114.1, 35.58], [-114.05, 35.38], [-114.02, 35.15], [-114.05, 35.0],
        [-114.16, 34.78], [-114.29, 34.65], [-114.38, 34.6], [-114.53, 34.56], [-114.69, 34.56], [-114.79, 34.57],
        [-114.97, 34.65], [-116.23, 35.64], [-117.63, 36.7], [-119.1, 37.77], [-120.43, 38.69], [-120.53, 38.81],
        [-120.57, 38.89],
    ],
    default_view={"center": [-117.0, 38.5], "zoom": 5.5},
    # the ring reaches these states (km² of each within the 30 miles: california 49,904, utah 26,997, arizona 14,878, idaho 13,662, oregon 13,606)
    extracts=['nevada', 'california', 'utah', 'arizona', 'idaho', 'oregon'],
    # z13 for the box is 121 MB (dry run), under the 500 MB a file may be
    basemap_max_zoom=13,
    # OpenAddresses' sources for the state (1,273,263 points after repeats), downloaded with
    # Andrew's account and merged into one CSV by scripts/make_openaddresses_csv.py, each point
    # tagged with its Census county. Terms differ by source (docs/DATA-SOURCES.md, "OpenAddresses,
    # state by state"); Andrew's rule (2026-12-05) is to use every source we can reasonably reach.
    # Two ZIP codes are held out of the index for the search corpus (app/corpus/search/README.md):
    # 89508 (5,998 points) and 89510 (1,716, rural).
    address_points=AddressPoints(
        source=Source(
            key="us/oa-nv-addresses.csv",
            url="https://batch.openaddresses.io/data?source=us/nv",
            licence="per source (OpenAddresses' Nevada sources; see docs/DATA-SOURCES.md)",
            attribution="Nevada and its counties and cities, via OpenAddresses",
            manual="Made from OpenAddresses' Nevada sources with an account: "
                   "set -a; . ../.env; set +a; uv run python scripts/make_openaddresses_csv.py nv 32",
        ),
        schema="nena-csv",
        hold_out={"Post_Code": frozenset({"89508", "89510"})},
    ),
    address_points_credit={"text": "Address points: Nevada's state, county and city registers, via OpenAddresses",
                           "url": "https://openaddresses.io"},
)

REGION = STATE.region
ADDRESS_POINTS = STATE.address_points
build_zones, build_roads, build_walkability, build_geocode, build_basemap, build_manifest = STATE.steps()
build_transit = STATE.build_transit
