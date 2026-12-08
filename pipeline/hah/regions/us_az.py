"""Arizona. Its region is clipped to a ring (``area``): the state plus 30 miles, less any other
country's land, drawn by ``scripts/make_area.py 04``. Scaffolded by ``scripts/make_us_state.py az``.
Everything shared by US states is in ``us_state.py``; sources and why: ``docs/DATA-SOURCES.md``.
"""

from __future__ import annotations

from ..address_points import AddressPoints
from ..sources import Source
from .us_state import UsState

STATE = UsState(
    timezone="America/Phoenix",
    id="us-az",
    name="Arizona",
    fips="04",
    code="az",
    # The state plus 30 miles (scripts/make_area.py 04). Its bounds are the region's bbox.
    area=[
        [-115.23, 35.45], [-115.32, 36.11], [-115.3, 36.21], [-115.26, 36.3], [-115.16, 36.41], [-115.01, 36.5],
        [-114.87, 36.56], [-114.62, 36.6], [-114.62, 37.04], [-114.58, 37.17], [-114.46, 37.32], [-114.22, 37.44],
        [-114.05, 37.45], [-109.04, 37.45], [-108.82, 37.42], [-108.68, 37.35], [-108.52, 37.18], [-108.47, 37.0],
        [-108.52, 31.3], [-111.08, 31.3], [-114.83, 32.46], [-114.85, 32.5], [-114.84, 32.62], [-114.77, 32.69],
        [-115.35, 32.64], [-115.31, 32.78], [-115.21, 32.92], [-115.27, 33.25], [-115.26, 33.49], [-115.18, 33.65],
        [-115.07, 33.75], [-115.07, 34.03], [-114.91, 34.31], [-114.97, 34.46], [-115.11, 34.65], [-115.18, 34.79],
        [-115.2, 35.13], [-115.17, 35.26],
    ],
    default_view={"center": [-111.9, 34.2], "zoom": 5.9},
    # the ring reaches these states (km² of each within the 30 miles: new-mexico 30,570, utah 21,250, california 15,880, nevada 14,259, colorado 1,827)
    extracts=['arizona', 'new-mexico', 'utah', 'california', 'nevada', 'colorado'],
    # z13 for the box is 124 MB (dry run), under the 500 MB a file may be
    basemap_max_zoom=13,
    # OpenAddresses' sources for the state (6,521,819 points after repeats), downloaded with
    # Andrew's account and merged into one CSV by scripts/make_openaddresses_csv.py, each point
    # tagged with its Census county. Terms differ by source (docs/DATA-SOURCES.md, "OpenAddresses,
    # state by state"); Andrew's rule (2026-12-05) is to use every source we can reasonably reach.
    # Two counties are held out of the index for the search corpus (app/corpus/search/README.md):
    # Coconino (118,387 points) and Graham (19,322, rural).
    address_points=AddressPoints(
        source=Source(
            key="us/oa-az-addresses.csv",
            url="https://batch.openaddresses.io/data?source=us/az",
            licence="per source (OpenAddresses' Arizona sources; see docs/DATA-SOURCES.md)",
            attribution="Arizona and its counties and cities, via OpenAddresses",
            manual="Made from OpenAddresses' Arizona sources with an account: "
                   "set -a; . ../.env; set +a; uv run python scripts/make_openaddresses_csv.py az 04",
        ),
        schema="nena-csv",
        hold_out={"County": frozenset({"COCONINO", "GRAHAM"})},
    ),
    address_points_credit={"text": "Address points: Arizona's state, county and city registers, via OpenAddresses",
                           "url": "https://openaddresses.io"},
)

REGION = STATE.region
ADDRESS_POINTS = STATE.address_points
build_zones, build_roads, build_walkability, build_geocode, build_basemap, build_manifest = STATE.steps()
build_transit = STATE.build_transit
