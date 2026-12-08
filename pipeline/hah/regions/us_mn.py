"""Minnesota. Its region is clipped to a ring (``area``): the state plus 30 miles, less any other
country's land, drawn by ``scripts/make_area.py 27``. Scaffolded by ``scripts/make_us_state.py mn``.
Everything shared by US states is in ``us_state.py``; sources and why: ``docs/DATA-SOURCES.md``.
"""

from __future__ import annotations

from ..address_points import AddressPoints
from ..sources import Source
from .us_state import UsState

STATE = UsState(
    timezone="America/Chicago",
    id="us-mn",
    name="Minnesota",
    fips="27",
    code="mn",
    # The state plus 30 miles (scripts/make_area.py 27). Its bounds are the region's bbox.
    area=[
        [-97.88, 48.07], [-97.99, 49.1], [-95.27, 49.11], [-95.24, 49.46], [-94.96, 49.48], [-94.73, 49.38],
        [-94.56, 48.83], [-93.68, 48.63], [-92.93, 48.74], [-91.47, 48.18], [-90.84, 48.36], [-90.67, 48.21],
        [-89.37, 48.08], [-88.84, 48.29], [-88.75, 47.99], [-88.9, 47.68], [-90.35, 47.17], [-91.33, 46.53],
        [-91.57, 46.29], [-91.63, 45.85], [-91.95, 45.57], [-92.03, 45.03], [-90.97, 44.39], [-90.62, 44.04],
        [-90.51, 43.52], [-90.6, 43.24], [-91.21, 42.97], [-96.46, 42.97], [-96.94, 43.11], [-97.15, 43.44],
        [-97.17, 45.01], [-97.57, 45.51], [-97.52, 45.82], [-97.3, 46.06], [-97.52, 46.54], [-97.61, 47.5],
    ],
    default_view={"center": [-93.4, 46.4], "zoom": 5.6},
    # the ring reaches these states (km² of each within the 30 miles: wisconsin 24,365, iowa 20,925, north-dakota 17,096, south-dakota 15,637, michigan 332)
    extracts=['minnesota', 'wisconsin', 'iowa', 'north-dakota', 'south-dakota', 'michigan'],
    # z13 for the box is 246 MB (dry run), under the 500 MB a file may be
    basemap_max_zoom=13,
    # OpenAddresses' sources for the state (3,162,455 points after repeats), downloaded with
    # Andrew's account and merged into one CSV by scripts/make_openaddresses_csv.py, each point
    # tagged with its Census county. Terms differ by source (docs/DATA-SOURCES.md, "OpenAddresses,
    # state by state"); Andrew's rule (2026-12-05) is to use every source we can reasonably reach.
    # Two counties are held out of the index for the search corpus (app/corpus/search/README.md):
    # Isanti (46,388 points) and Marshall (9,362, rural).
    address_points=AddressPoints(
        source=Source(
            key="us/oa-mn-addresses.csv",
            url="https://batch.openaddresses.io/data?source=us/mn",
            licence="per source (OpenAddresses' Minnesota sources; see docs/DATA-SOURCES.md)",
            attribution="Minnesota and its counties and cities, via OpenAddresses",
            manual="Made from OpenAddresses' Minnesota sources with an account: "
                   "set -a; . ../.env; set +a; uv run python scripts/make_openaddresses_csv.py mn 27",
        ),
        schema="nena-csv",
        hold_out={"County": frozenset({"ISANTI", "MARSHALL"})},
    ),
    address_points_credit={"text": "Address points: Minnesota's state, county and city registers, via OpenAddresses",
                           "url": "https://openaddresses.io"},
)

REGION = STATE.region
ADDRESS_POINTS = STATE.address_points
build_zones, build_roads, build_walkability, build_geocode, build_basemap, build_manifest = STATE.steps()
build_transit = STATE.build_transit
