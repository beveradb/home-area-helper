"""Missouri. Its region is clipped to a ring (``area``): the state plus 30 miles, less any other
country's land, drawn by ``scripts/make_area.py 29``. Scaffolded by ``scripts/make_us_state.py mo``.
Everything shared by US states is in ``us_state.py``; sources and why: ``docs/DATA-SOURCES.md``.
"""

from __future__ import annotations

from ..address_points import AddressPoints
from ..sources import Source
from .us_state import UsState

STATE = UsState(
    timezone="America/Chicago",
    id="us-mo",
    name="Missouri",
    fips="29",
    code="mo",
    # The state plus 30 miles (scripts/make_area.py 29). Its bounds are the region's bbox.
    area=[
        [-96.4, 40.57], [-96.36, 40.76], [-96.23, 40.92], [-95.82, 41.07], [-91.7, 41.1], [-91.36, 41.01],
        [-90.84, 40.57], [-90.79, 40.37], [-90.87, 40.16], [-90.79, 39.98], [-90.28, 39.6], [-90.14, 39.4],
        [-89.75, 39.24], [-89.56, 39.07], [-89.5, 38.8], [-89.64, 38.39], [-89.01, 37.96], [-88.82, 37.4],
        [-88.54, 37.13], [-88.52, 36.72], [-88.61, 36.46], [-88.75, 36.27], [-88.96, 36.14], [-89.08, 35.88],
        [-89.28, 35.66], [-89.68, 35.52], [-90.63, 35.56], [-90.88, 35.74], [-90.96, 36.01], [-94.62, 36.01],
        [-94.95, 36.09], [-95.14, 36.26], [-95.21, 36.44], [-95.22, 38.85], [-95.67, 39.34], [-95.73, 39.63],
        [-96.21, 40.09],
    ],
    default_view={"center": [-92.4, 38.3], "zoom": 6.1},
    # the ring reaches these states (km² of each within the 30 miles: illinois 24,513, arkansas 23,698, iowa 18,951, kansas 18,080, tennessee 5,991, nebraska 5,371, oklahoma 4,684, kentucky 4,101)
    extracts=['missouri', 'illinois', 'arkansas', 'iowa', 'kansas', 'tennessee', 'nebraska', 'oklahoma', 'kentucky'],
    # z13 for the box is 182 MB (dry run), under the 500 MB a file may be
    basemap_max_zoom=13,
    # OpenAddresses' sources for the state (3,593,114 points after repeats), downloaded with
    # Andrew's account and merged into one CSV by scripts/make_openaddresses_csv.py, each point
    # tagged with its Census county. Terms differ by source (docs/DATA-SOURCES.md, "OpenAddresses,
    # state by state"); Andrew's rule (2026-12-05) is to use every source we can reasonably reach.
    # Two counties are held out of the index for the search corpus (app/corpus/search/README.md):
    # Jasper (55,867 points) and Nodaway (10,785, rural).
    address_points=AddressPoints(
        source=Source(
            key="us/oa-mo-addresses.csv",
            url="https://batch.openaddresses.io/data?source=us/mo",
            licence="per source (OpenAddresses' Missouri sources; see docs/DATA-SOURCES.md)",
            attribution="Missouri and its counties and cities, via OpenAddresses",
            manual="Made from OpenAddresses' Missouri sources with an account: "
                   "set -a; . ../.env; set +a; uv run python scripts/make_openaddresses_csv.py mo 29",
        ),
        schema="nena-csv",
        hold_out={"County": frozenset({"JASPER", "NODAWAY"})},
    ),
    address_points_credit={"text": "Address points: Missouri's state, county and city registers, via OpenAddresses",
                           "url": "https://openaddresses.io"},
)

REGION = STATE.region
ADDRESS_POINTS = STATE.address_points
build_zones, build_roads, build_walkability, build_geocode, build_basemap, build_manifest = STATE.steps()
build_transit = STATE.build_transit
