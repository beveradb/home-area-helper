"""Idaho. Its region is clipped to a ring (``area``): the state plus 30 miles, less any other
country's land, drawn by ``scripts/make_area.py 16``. Scaffolded by ``scripts/make_us_state.py id``.
Everything shared by US states is in ``us_state.py``; sources and why: ``docs/DATA-SOURCES.md``.
"""

from __future__ import annotations

from ..address_points import AddressPoints
from ..sources import Source
from .us_state import UsState

STATE = UsState(
    timezone="America/Boise",
    id="us-id",
    name="Idaho",
    fips="16",
    code="id",
    # The state plus 30 miles (scripts/make_area.py 16). Its bounds are the region's bbox.
    area=[
        [-117.85, 44.62], [-117.5, 45.09], [-117.28, 45.52], [-117.59, 45.9], [-117.73, 46.32], [-117.73, 49.03],
        [-115.37, 49.03], [-115.37, 48.17], [-115.13, 47.92], [-115.02, 47.69], [-114.81, 47.57], [-114.34, 47.16],
        [-113.99, 47.07], [-113.74, 46.9], [-113.65, 46.62], [-113.78, 46.16], [-113.52, 46.07], [-113.26, 45.88],
        [-113.09, 45.49], [-112.82, 45.2], [-112.56, 45.0], [-111.95, 45.04], [-111.49, 45.22], [-111.19, 45.21],
        [-110.85, 45.06], [-110.45, 44.67], [-110.4, 44.47], [-110.45, 41.86], [-110.65, 41.63], [-110.98, 41.53],
        [-117.0, 41.53], [-117.32, 41.58], [-117.54, 41.73], [-117.65, 41.95], [-117.66, 43.94], [-117.81, 44.1],
        [-117.89, 44.36],
    ],
    default_view={"center": [-114.1, 45.5], "zoom": 5.3},
    # the ring reaches these states (km² of each within the 30 miles: montana 37,802, oregon 23,527, wyoming 17,276, washington 16,138, nevada 13,728, utah 11,932)
    extracts=['idaho', 'montana', 'oregon', 'wyoming', 'washington', 'nevada', 'utah'],
    # z13 for the box is 141 MB (dry run), under the 500 MB a file may be
    basemap_max_zoom=13,
    # OpenAddresses' sources for the state (1,255,035 points after repeats), downloaded with
    # Andrew's account and merged into one CSV by scripts/make_openaddresses_csv.py, each point
    # tagged with its Census county. Terms differ by source (docs/DATA-SOURCES.md, "OpenAddresses,
    # state by state"); Andrew's rule (2026-12-05) is to use every source we can reasonably reach.
    # Two counties are held out of the index for the search corpus (app/corpus/search/README.md):
    # Latah (24,578 points) and Washington (4,948, rural).
    address_points=AddressPoints(
        source=Source(
            key="us/oa-id-addresses.csv",
            url="https://batch.openaddresses.io/data?source=us/id",
            licence="per source (OpenAddresses' Idaho sources; see docs/DATA-SOURCES.md)",
            attribution="Idaho and its counties and cities, via OpenAddresses",
            manual="Made from OpenAddresses' Idaho sources with an account: "
                   "set -a; . ../.env; set +a; uv run python scripts/make_openaddresses_csv.py id 16",
        ),
        schema="nena-csv",
        hold_out={"County": frozenset({"LATAH", "WASHINGTON"})},
    ),
    address_points_credit={"text": "Address points: Idaho's state, county and city registers, via OpenAddresses",
                           "url": "https://openaddresses.io"},
)

REGION = STATE.region
ADDRESS_POINTS = STATE.address_points
build_zones, build_roads, build_walkability, build_geocode, build_basemap, build_manifest = STATE.steps()
build_transit = STATE.build_transit
