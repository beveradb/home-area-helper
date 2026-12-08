"""Virginia. Its region is clipped to a ring (``area``): the state plus 30 miles, less any other
country's land, drawn by ``scripts/make_area.py 51``. Scaffolded by ``scripts/make_us_state.py va``.
Everything shared by US states is in ``us_state.py``; sources and why: ``docs/DATA-SOURCES.md``.
"""

from __future__ import annotations

from ..address_points import AddressPoints
from ..sources import Source
from .us_state import UsState

STATE = UsState(
    train_label="Train, Metro & light rail",
    id="us-va",
    name="Virginia",
    fips="51",
    code="va",
    # The state plus 30 miles (scripts/make_area.py 51). Its bounds are the region's bbox.
    area=[
        [-84.07, 36.95], [-83.54, 37.14], [-83.07, 37.51], [-82.17, 37.99], [-81.78, 37.99], [-81.46, 37.81],
        [-81.24, 37.8], [-80.84, 37.91], [-80.53, 38.26], [-80.11, 38.91], [-79.87, 39.04], [-79.55, 39.06],
        [-79.34, 39.24], [-79.03, 39.35], [-78.83, 39.76], [-78.66, 39.88], [-78.44, 39.94], [-78.16, 39.92],
        [-77.87, 39.78], [-77.39, 39.76], [-77.17, 39.67], [-76.52, 39.12], [-76.42, 38.89], [-76.45, 38.61],
        [-76.12, 38.43], [-75.05, 38.48], [-74.77, 38.33], [-74.64, 38.07], [-74.71, 37.81], [-75.01, 37.47],
        [-75.37, 36.87], [-75.28, 36.57], [-75.33, 36.35], [-75.5, 36.17], [-75.76, 36.08], [-80.13, 36.06],
        [-83.75, 36.13], [-84.07, 36.24], [-84.23, 36.43], [-84.25, 36.72],
    ],
    default_view={"center": [-79.5, 38.0], "zoom": 6.0},
    # the ring reaches these states (km² of each within the 30 miles: west-virginia 25,679, north-carolina 25,113, maryland 14,746, kentucky 9,905, tennessee 9,844, pennsylvania 1,164, district-of-columbia 177)
    extracts=['virginia', 'west-virginia', 'north-carolina', 'maryland', 'kentucky', 'tennessee', 'pennsylvania', 'district-of-columbia'],
    # z13 for the box is 327 MB (dry run), under the 500 MB a file may be
    basemap_max_zoom=13,
    # OpenAddresses' sources for the state (4,079,619 points after repeats), downloaded with
    # Andrew's account and merged into one CSV by scripts/make_openaddresses_csv.py, each point
    # tagged with its Census county. Terms differ by source (docs/DATA-SOURCES.md, "OpenAddresses,
    # state by state"); Andrew's rule (2026-12-05) is to use every source we can reasonably reach.
    # Two counties are held out of the index for the search corpus (app/corpus/search/README.md):
    # Stafford (61,889 points) and Middlesex (12,286, rural).
    address_points=AddressPoints(
        source=Source(
            key="us/oa-va-addresses.csv",
            url="https://batch.openaddresses.io/data?source=us/va",
            licence="per source (OpenAddresses' Virginia sources; see docs/DATA-SOURCES.md)",
            attribution="Virginia and its counties and cities, via OpenAddresses",
            manual="Made from OpenAddresses' Virginia sources with an account: "
                   "set -a; . ../.env; set +a; uv run python scripts/make_openaddresses_csv.py va 51",
        ),
        schema="nena-csv",
        hold_out={"County": frozenset({"STAFFORD", "MIDDLESEX"})},
    ),
    address_points_credit={"text": "Address points: Virginia's state, county and city registers, via OpenAddresses",
                           "url": "https://openaddresses.io"},
)

REGION = STATE.region
ADDRESS_POINTS = STATE.address_points
build_zones, build_roads, build_walkability, build_geocode, build_basemap, build_manifest = STATE.steps()
build_transit = STATE.build_transit
