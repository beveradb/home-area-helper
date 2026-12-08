"""Arkansas. Its region is clipped to a ring (``area``): the state plus 30 miles, less any other
country's land, drawn by ``scripts/make_area.py 05``. Scaffolded by ``scripts/make_us_state.py ar``.
Everything shared by US states is in ``us_state.py``; sources and why: ``docs/DATA-SOURCES.md``.
"""

from __future__ import annotations

from ..address_points import AddressPoints
from ..sources import Source
from .us_state import UsState

STATE = UsState(
    timezone="America/Chicago",
    id="us-ar",
    name="Arkansas",
    fips="05",
    code="ar",
    # The state plus 30 miles (scripts/make_area.py 05). Its bounds are the region's bbox.
    area=[
        [-95.0, 35.35], [-95.18, 36.58], [-95.1, 36.75], [-94.95, 36.88], [-94.68, 36.96], [-90.09, 36.96],
        [-89.88, 36.91], [-89.71, 36.79], [-89.53, 36.56], [-89.49, 36.42], [-89.32, 36.32], [-89.15, 36.16],
        [-89.09, 36.04], [-89.07, 35.88], [-89.15, 35.67], [-89.32, 35.48], [-89.41, 35.3], [-89.5, 35.2],
        [-89.51, 35.06], [-89.58, 34.92], [-89.7, 34.78], [-89.79, 34.64], [-89.95, 34.49], [-90.09, 34.19],
        [-90.31, 33.96], [-90.44, 33.76], [-90.51, 33.51], [-90.49, 33.23], [-90.56, 32.99], [-90.65, 32.81],
        [-90.82, 32.65], [-90.96, 32.58], [-91.17, 32.54], [-94.11, 32.56], [-94.31, 32.61], [-94.47, 32.73],
        [-94.57, 32.88], [-94.59, 33.12], [-94.91, 33.31], [-95.03, 33.55],
    ],
    default_view={"center": [-92.1, 34.8], "zoom": 6.6},
    # the ring reaches these states (km² of each within the 30 miles: missouri 23,862, oklahoma 16,884, mississippi 15,031, louisiana 13,132, tennessee 8,179, texas 6,951)
    extracts=['arkansas', 'missouri', 'oklahoma', 'mississippi', 'louisiana', 'tennessee', 'texas'],
    # z13 for the box is 82 MB (dry run), under the 500 MB a file may be
    basemap_max_zoom=13,
    # OpenAddresses' sources for the state (1,770,991 points after repeats), downloaded with
    # Andrew's account and merged into one CSV by scripts/make_openaddresses_csv.py, each point
    # tagged with its Census county. Terms differ by source (docs/DATA-SOURCES.md, "OpenAddresses,
    # state by state"); Andrew's rule (2026-12-05) is to use every source we can reasonably reach.
    # Two counties are held out of the index for the search corpus (app/corpus/search/README.md):
    # Baxter (26,072 points) and Lee (5,645, rural).
    address_points=AddressPoints(
        source=Source(
            key="us/oa-ar-addresses.csv",
            url="https://batch.openaddresses.io/data?source=us/ar",
            licence="per source (OpenAddresses' Arkansas sources; see docs/DATA-SOURCES.md)",
            attribution="Arkansas and its counties and cities, via OpenAddresses",
            manual="Made from OpenAddresses' Arkansas sources with an account: "
                   "set -a; . ../.env; set +a; uv run python scripts/make_openaddresses_csv.py ar 05",
        ),
        schema="nena-csv",
        hold_out={"County": frozenset({"BAXTER", "LEE"})},
    ),
    address_points_credit={"text": "Address points: Arkansas' state, county and city registers, via OpenAddresses",
                           "url": "https://openaddresses.io"},
)

REGION = STATE.region
ADDRESS_POINTS = STATE.address_points
build_zones, build_roads, build_walkability, build_geocode, build_basemap, build_manifest = STATE.steps()
build_transit = STATE.build_transit
