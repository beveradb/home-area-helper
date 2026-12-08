"""West Virginia. Its region is clipped to a ring (``area``): the state plus 30 miles, less any other
country's land, drawn by ``scripts/make_area.py 54``. Scaffolded by ``scripts/make_us_state.py wv``.
Everything shared by US states is in ``us_state.py``; sources and why: ``docs/DATA-SOURCES.md``.
"""

from __future__ import annotations

from ..address_points import AddressPoints
from ..sources import Source
from .us_state import UsState

STATE = UsState(
    id="us-wv",
    name="West Virginia",
    fips="54",
    code="wv",
    # The state plus 30 miles (scripts/make_area.py 54). Its bounds are the region's bbox.
    area=[
        [-83.25, 38.12], [-83.13, 38.64], [-82.82, 38.87], [-82.51, 39.33], [-81.83, 39.79], [-81.47, 39.89],
        [-81.25, 40.38], [-81.29, 40.62], [-81.24, 40.77], [-81.04, 40.98], [-80.76, 41.09], [-80.34, 41.1],
        [-80.0, 40.91], [-79.9, 40.69], [-79.9, 40.2], [-79.36, 40.19], [-79.05, 40.07], [-78.12, 40.17],
        [-77.6, 40.05], [-77.3, 39.85], [-77.18, 39.65], [-77.11, 39.38], [-77.16, 39.13], [-77.42, 38.78],
        [-77.73, 38.66], [-78.09, 38.7], [-78.65, 38.32], [-78.9, 38.04], [-79.35, 37.94], [-79.62, 37.62],
        [-79.7, 37.39], [-79.91, 37.14], [-80.25, 36.98], [-81.13, 36.76], [-81.82, 36.74], [-82.28, 36.95],
        [-82.8, 37.4], [-83.16, 37.9],
    ],
    default_view={"center": [-80.2, 38.9], "zoom": 6.5},
    # the ring reaches these states (km² of each within the 30 miles: virginia 28,614, ohio 17,856, pennsylvania 15,681, kentucky 8,021, maryland 6,332)
    extracts=['west-virginia', 'virginia', 'ohio', 'pennsylvania', 'kentucky', 'maryland'],
    # z13 for the box is 254 MB (dry run), under the 500 MB a file may be
    basemap_max_zoom=13,
    # OpenAddresses' sources for the state (1,178,291 points after repeats), downloaded with
    # Andrew's account and merged into one CSV by scripts/make_openaddresses_csv.py, each point
    # tagged with its Census county. Terms differ by source (docs/DATA-SOURCES.md, "OpenAddresses,
    # state by state"); Andrew's rule (2026-12-05) is to use every source we can reasonably reach.
    # Two counties are held out of the index for the search corpus (app/corpus/search/README.md):
    # Greenbrier (23,644 points) and Wirt (4,776, rural).
    address_points=AddressPoints(
        source=Source(
            key="us/oa-wv-addresses.csv",
            url="https://batch.openaddresses.io/data?source=us/wv",
            licence="per source (OpenAddresses' West Virginia sources; see docs/DATA-SOURCES.md)",
            attribution="West Virginia and its counties and cities, via OpenAddresses",
            manual="Made from OpenAddresses' West Virginia sources with an account: "
                   "set -a; . ../.env; set +a; uv run python scripts/make_openaddresses_csv.py wv 54",
        ),
        schema="nena-csv",
        hold_out={"County": frozenset({"GREENBRIER", "WIRT"})},
    ),
    address_points_credit={"text": "Address points: West Virginia's state, county and city registers, via OpenAddresses",
                           "url": "https://openaddresses.io"},
)

REGION = STATE.region
ADDRESS_POINTS = STATE.address_points
build_zones, build_roads, build_walkability, build_geocode, build_basemap, build_manifest = STATE.steps()
build_transit = STATE.build_transit
