"""Oklahoma. Its region is clipped to a ring (``area``): the state plus 30 miles, less any other
country's land, drawn by ``scripts/make_area.py 40``. Scaffolded by ``scripts/make_us_state.py ok``.
Everything shared by US states is in ``us_state.py``; sources and why: ``docs/DATA-SOURCES.md``.
"""

from __future__ import annotations

from ..address_points import AddressPoints
from ..sources import Source
from .us_state import UsState

STATE = UsState(
    timezone="America/Chicago",
    id="us-ok",
    name="Oklahoma",
    fips="40",
    code="ok",
    # The state plus 30 miles (scripts/make_area.py 40). Its bounds are the region's bbox.
    area=[
        [-103.57, 36.41], [-103.58, 37.05], [-103.51, 37.23], [-103.32, 37.39], [-103.05, 37.46], [-94.62, 37.46],
        [-94.37, 37.42], [-94.16, 37.29], [-94.05, 37.09], [-94.04, 36.54], [-93.86, 35.41], [-93.96, 33.49],
        [-94.03, 33.36], [-94.15, 33.26], [-94.48, 33.15], [-94.79, 33.2], [-95.25, 33.41], [-95.87, 33.37],
        [-96.27, 33.22], [-96.53, 33.25], [-96.75, 33.36], [-96.94, 33.28], [-97.16, 33.25], [-97.69, 33.41],
        [-97.89, 33.38], [-98.06, 33.41], [-98.27, 33.49], [-98.42, 33.6], [-98.59, 33.61], [-99.37, 33.77],
        [-99.61, 33.91], [-99.88, 33.94], [-100.36, 34.2], [-100.54, 34.42], [-100.57, 36.05], [-103.12, 36.06],
        [-103.32, 36.12], [-103.48, 36.25],
    ],
    default_view={"center": [-98.7, 35.3], "zoom": 5.9},
    # the ring reaches these states (km² of each within the 30 miles: texas 53,406, kansas 31,510, arkansas 15,943, colorado 5,905, missouri 4,529, new-mexico 4,363)
    extracts=['oklahoma', 'texas', 'kansas', 'arkansas', 'colorado', 'missouri', 'new-mexico'],
    # z13 for the box is 100 MB (dry run), under the 500 MB a file may be
    basemap_max_zoom=13,
    # OpenAddresses' sources for the state (950,423 points after repeats), downloaded with
    # Andrew's account and merged into one CSV by scripts/make_openaddresses_csv.py, each point
    # tagged with its Census county. Terms differ by source (docs/DATA-SOURCES.md, "OpenAddresses,
    # state by state"); Andrew's rule (2026-12-05) is to use every source we can reasonably reach.
    # Two counties are held out of the index for the search corpus (app/corpus/search/README.md):
    # Wagoner (18,386 points) and Osage (5,935, rural).
    address_points=AddressPoints(
        source=Source(
            key="us/oa-ok-addresses.csv",
            url="https://batch.openaddresses.io/data?source=us/ok",
            licence="per source (OpenAddresses' Oklahoma sources; see docs/DATA-SOURCES.md)",
            attribution="Oklahoma and its counties and cities, via OpenAddresses",
            manual="Made from OpenAddresses' Oklahoma sources with an account: "
                   "set -a; . ../.env; set +a; uv run python scripts/make_openaddresses_csv.py ok 40",
        ),
        schema="nena-csv",
        hold_out={"County": frozenset({"WAGONER", "OSAGE"})},
    ),
    address_points_credit={"text": "Address points: Oklahoma's state, county and city registers, via OpenAddresses",
                           "url": "https://openaddresses.io"},
)

REGION = STATE.region
ADDRESS_POINTS = STATE.address_points
build_zones, build_roads, build_walkability, build_geocode, build_basemap, build_manifest = STATE.steps()
build_transit = STATE.build_transit
