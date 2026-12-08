"""Kansas. Its region is clipped to a ring (``area``): the state plus 30 miles, less any other
country's land, drawn by ``scripts/make_area.py 20``. Scaffolded by ``scripts/make_us_state.py ks``.
Everything shared by US states is in ``us_state.py``; sources and why: ``docs/DATA-SOURCES.md``.
"""

from __future__ import annotations

from ..address_points import AddressPoints
from ..sources import Source
from .us_state import UsState

STATE = UsState(
    timezone="America/Chicago",
    id="us-ks",
    name="Kansas",
    fips="20",
    code="ks",
    # The state plus 30 miles (scripts/make_area.py 20). Its bounds are the region's bbox.
    area=[
        [-102.6, 36.9], [-102.64, 40.05], [-102.6, 40.18], [-102.51, 40.29], [-102.38, 40.38], [-102.23, 40.43],
        [-102.06, 40.45], [-95.19, 40.44], [-95.08, 40.41], [-94.94, 40.35], [-94.78, 40.33], [-94.66, 40.29],
        [-94.56, 40.24], [-94.47, 40.17], [-94.34, 40.01], [-94.29, 39.86], [-94.28, 39.72], [-94.33, 39.56],
        [-94.2, 39.49], [-94.12, 39.43], [-94.06, 39.35], [-94.02, 39.25], [-94.01, 39.16], [-94.03, 39.04],
        [-94.06, 36.95], [-94.09, 36.83], [-94.18, 36.72], [-94.29, 36.63], [-94.43, 36.57], [-94.62, 36.55],
        [-102.1, 36.55], [-102.26, 36.58], [-102.35, 36.62], [-102.51, 36.74], [-102.56, 36.82],
    ],
    default_view={"center": [-98.3, 38.5], "zoom": 6.1},
    # the ring reaches these states (km² of each within the 30 miles: oklahoma 33,528, nebraska 26,668, missouri 23,110, colorado 18,107)
    extracts=['kansas', 'oklahoma', 'nebraska', 'missouri', 'colorado'],
    # z13 for the box is 97 MB (dry run), under the 500 MB a file may be
    basemap_max_zoom=13,
    # OpenAddresses' sources for the state (1,638,366 points after repeats), downloaded with
    # Andrew's account and merged into one CSV by scripts/make_openaddresses_csv.py, each point
    # tagged with its Census county. Terms differ by source (docs/DATA-SOURCES.md, "OpenAddresses,
    # state by state"); Andrew's rule (2026-12-05) is to use every source we can reasonably reach.
    # Two counties are held out of the index for the search corpus (app/corpus/search/README.md):
    # Geary (23,937 points) and Brown (5,023, rural).
    address_points=AddressPoints(
        source=Source(
            key="us/oa-ks-addresses.csv",
            url="https://batch.openaddresses.io/data?source=us/ks",
            licence="per source (OpenAddresses' Kansas sources; see docs/DATA-SOURCES.md)",
            attribution="Kansas and its counties and cities, via OpenAddresses",
            manual="Made from OpenAddresses' Kansas sources with an account: "
                   "set -a; . ../.env; set +a; uv run python scripts/make_openaddresses_csv.py ks 20",
        ),
        schema="nena-csv",
        hold_out={"County": frozenset({"GEARY", "BROWN"})},
    ),
    address_points_credit={"text": "Address points: Kansas' state, county and city registers, via OpenAddresses",
                           "url": "https://openaddresses.io"},
)

REGION = STATE.region
ADDRESS_POINTS = STATE.address_points
build_zones, build_roads, build_walkability, build_geocode, build_basemap, build_manifest = STATE.steps()
build_transit = STATE.build_transit
