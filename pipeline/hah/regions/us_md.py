"""Maryland. Its region is clipped to a ring (``area``): the state plus 30 miles, less any other
country's land, drawn by ``scripts/make_area.py 24``. Scaffolded by ``scripts/make_us_state.py md``.
Everything shared by US states is in ``us_state.py``; sources and why: ``docs/DATA-SOURCES.md``.
"""

from __future__ import annotations

from ..address_points import AddressPoints
from ..sources import Source
from .us_state import UsState

STATE = UsState(
    train_label="Train, Metro & light rail",
    id="us-md",
    name="Maryland",
    fips="24",
    code="md",
    # The state plus 30 miles (scripts/make_area.py 24). Its bounds are the region's bbox.
    area=[
        [-80.07, 39.77], [-80.03, 39.9], [-79.9, 40.05], [-79.76, 40.12], [-79.54, 40.18], [-75.79, 40.18],
        [-75.58, 40.15], [-75.34, 40.02], [-75.22, 39.86], [-75.14, 38.9], [-74.82, 38.86], [-74.59, 38.73],
        [-74.47, 38.53], [-74.48, 38.32], [-74.7, 37.85], [-74.81, 37.72], [-74.94, 37.64], [-75.09, 37.59],
        [-75.37, 37.56], [-75.8, 37.46], [-76.06, 37.48], [-76.58, 37.63], [-77.24, 37.9], [-77.46, 37.95],
        [-77.66, 38.06], [-77.76, 38.16], [-77.84, 38.34], [-77.86, 38.51], [-77.8, 38.7], [-78.26, 39.1],
        [-78.39, 39.07], [-78.63, 39.07], [-78.86, 38.99], [-79.22, 38.79], [-79.39, 38.75], [-79.62, 38.76],
        [-79.85, 38.84], [-80.0, 38.98], [-80.06, 39.12],
    ],
    default_view={"center": [-77.3, 38.8], "zoom": 6.9},
    # the ring reaches these states (km² of each within the 30 miles: pennsylvania 18,205, virginia 13,754, west-virginia 11,878, delaware 5,207, new-jersey 1,348, district-of-columbia 177)
    extracts=['maryland', 'pennsylvania', 'virginia', 'west-virginia', 'delaware', 'new-jersey', 'district-of-columbia'],
    # z13 for the box is 170 MB (dry run), under the 500 MB a file may be
    basemap_max_zoom=13,
    # OpenAddresses' sources for the state (3,837,130 points after repeats), downloaded with
    # Andrew's account and merged into one CSV by scripts/make_openaddresses_csv.py, each point
    # tagged with its Census county. Terms differ by source (docs/DATA-SOURCES.md, "OpenAddresses,
    # state by state"); Andrew's rule (2026-12-05) is to use every source we can reasonably reach.
    # Two counties are held out of the index for the search corpus (app/corpus/search/README.md):
    # Allegany (58,216 points) and Garrett (19,202, rural).
    address_points=AddressPoints(
        source=Source(
            key="us/oa-md-addresses.csv",
            url="https://batch.openaddresses.io/data?source=us/md",
            licence="per source (OpenAddresses' Maryland sources; see docs/DATA-SOURCES.md)",
            attribution="Maryland and its counties and cities, via OpenAddresses",
            manual="Made from OpenAddresses' Maryland sources with an account: "
                   "set -a; . ../.env; set +a; uv run python scripts/make_openaddresses_csv.py md 24",
        ),
        schema="nena-csv",
        hold_out={"County": frozenset({"ALLEGANY", "GARRETT"})},
    ),
    address_points_credit={"text": "Address points: Maryland's state, county and city registers, via OpenAddresses",
                           "url": "https://openaddresses.io"},
)

REGION = STATE.region
ADDRESS_POINTS = STATE.address_points
build_zones, build_roads, build_walkability, build_geocode, build_basemap, build_manifest = STATE.steps()
build_transit = STATE.build_transit
