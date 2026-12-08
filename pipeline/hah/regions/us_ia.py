"""Iowa. Its region is clipped to a ring (``area``): the state plus 30 miles, less any other
country's land, drawn by ``scripts/make_area.py 19``. Scaffolded by ``scripts/make_us_state.py ia``.
Everything shared by US states is in ``us_state.py``; sources and why: ``docs/DATA-SOURCES.md``.
"""

from __future__ import annotations

from ..address_points import AddressPoints
from ..sources import Source
from .us_state import UsState

STATE = UsState(
    timezone="America/Chicago",
    id="us-ia",
    name="Iowa",
    fips="19",
    code="ia",
    # The state plus 30 miles (scripts/make_area.py 19). Its bounds are the region's bbox.
    area=[
        [-97.26, 42.84], [-97.15, 43.05], [-97.24, 43.42], [-97.2, 43.66], [-97.04, 43.84], [-96.78, 43.95],
        [-91.09, 43.96], [-90.82, 43.87], [-90.66, 43.73], [-90.44, 43.36], [-90.43, 43.2], [-90.47, 43.07],
        [-90.25, 42.96], [-90.08, 42.75], [-89.63, 42.37], [-89.56, 42.23], [-89.52, 41.96], [-89.59, 41.65],
        [-89.81, 41.35], [-89.96, 41.22], [-90.33, 41.06], [-90.37, 40.79], [-90.59, 40.43], [-90.78, 40.28],
        [-90.93, 40.07], [-91.16, 39.95], [-91.61, 39.92], [-91.84, 40.01], [-92.01, 40.14], [-95.84, 40.12],
        [-96.16, 40.23], [-96.46, 40.56], [-96.5, 40.74], [-96.47, 40.89], [-96.54, 41.2], [-96.69, 41.41],
        [-96.74, 41.72], [-96.93, 41.99], [-97.1, 42.4], [-97.23, 42.58],
    ],
    default_view={"center": [-93.4, 41.9], "zoom": 6.3},
    # the ring reaches these states (km² of each within the 30 miles: minnesota 20,082, missouri 17,319, illinois 17,164, nebraska 15,095, wisconsin 8,847, south-dakota 7,166)
    extracts=['iowa', 'minnesota', 'missouri', 'illinois', 'nebraska', 'wisconsin', 'south-dakota'],
    # z13 for the box is 120 MB (dry run), under the 500 MB a file may be
    basemap_max_zoom=13,
    # OpenAddresses' sources for the state (1,677,230 points after repeats), downloaded with
    # Andrew's account and merged into one CSV by scripts/make_openaddresses_csv.py, each point
    # tagged with its Census county. Terms differ by source (docs/DATA-SOURCES.md, "OpenAddresses,
    # state by state"); Andrew's rule (2026-12-05) is to use every source we can reasonably reach.
    # Two counties are held out of the index for the search corpus (app/corpus/search/README.md):
    # Des Moines (27,597 points) and Clarke (5,068, rural).
    address_points=AddressPoints(
        source=Source(
            key="us/oa-ia-addresses.csv",
            url="https://batch.openaddresses.io/data?source=us/ia",
            licence="per source (OpenAddresses' Iowa sources; see docs/DATA-SOURCES.md)",
            attribution="Iowa and its counties and cities, via OpenAddresses",
            manual="Made from OpenAddresses' Iowa sources with an account: "
                   "set -a; . ../.env; set +a; uv run python scripts/make_openaddresses_csv.py ia 19",
        ),
        schema="nena-csv",
        hold_out={"County": frozenset({"DES MOINES", "CLARKE"})},
    ),
    address_points_credit={"text": "Address points: Iowa's state, county and city registers, via OpenAddresses",
                           "url": "https://openaddresses.io"},
)

REGION = STATE.region
ADDRESS_POINTS = STATE.address_points
build_zones, build_roads, build_walkability, build_geocode, build_basemap, build_manifest = STATE.steps()
build_transit = STATE.build_transit
