"""Delaware. Its region is clipped to a ring (``area``): the state plus 30 miles, less any other
country's land, drawn by ``scripts/make_area.py 10``. Scaffolded by ``scripts/make_us_state.py de``.
Everything shared by US states is in ``us_state.py``; sources and why: ``docs/DATA-SOURCES.md``.
"""

from __future__ import annotations

from ..address_points import AddressPoints
from ..sources import Source
from .us_state import UsState

STATE = UsState(
    id="us-de",
    name="Delaware",
    fips="10",
    code="de",
    # The state plus 30 miles (scripts/make_area.py 10). Its bounds are the region's bbox.
    area=[
        [-76.37, 39.68], [-76.35, 39.85], [-76.28, 39.97], [-76.09, 40.14], [-75.88, 40.24], [-75.66, 40.28],
        [-75.4, 40.28], [-75.16, 40.21], [-74.99, 40.11], [-74.92, 40.04], [-74.87, 39.96], [-74.84, 39.83],
        [-74.86, 39.7], [-74.95, 39.56], [-74.84, 39.37], [-74.82, 39.22], [-74.8, 39.19], [-74.67, 39.11],
        [-74.6, 39.03], [-74.55, 38.96], [-74.51, 38.83], [-74.48, 38.41], [-74.5, 38.32], [-74.57, 38.2],
        [-74.64, 38.13], [-74.77, 38.06], [-74.88, 38.02], [-75.04, 38.0], [-75.78, 38.02], [-75.99, 38.07],
        [-76.12, 38.15], [-76.21, 38.26], [-76.26, 38.38],
    ],
    default_view={"center": [-75.4, 39.1], "zoom": 7.8},
    # the ring reaches these states (km² of each within the 30 miles: maryland 9,602, pennsylvania 4,818, new-jersey 4,167)
    extracts=['delaware', 'maryland', 'pennsylvania', 'new-jersey'],
    # z13 for the box is 56 MB (dry run), under the 500 MB a file may be
    basemap_max_zoom=13,
    # OpenAddresses' sources for the state (555,453 points after repeats), downloaded with
    # Andrew's account and merged into one CSV by scripts/make_openaddresses_csv.py, each point
    # tagged with its Census county. Terms differ by source (docs/DATA-SOURCES.md, "OpenAddresses,
    # state by state"); Andrew's rule (2026-12-05) is to use every source we can reasonably reach.
    # Two ZIP codes are held out of the index for the search corpus (app/corpus/search/README.md):
    # 19943 (8,052 points) and 19944 (1,660, rural).
    address_points=AddressPoints(
        source=Source(
            key="us/oa-de-addresses.csv",
            url="https://batch.openaddresses.io/data?source=us/de",
            licence="per source (OpenAddresses' Delaware sources; see docs/DATA-SOURCES.md)",
            attribution="Delaware and its counties and cities, via OpenAddresses",
            manual="Made from OpenAddresses' Delaware sources with an account: "
                   "set -a; . ../.env; set +a; uv run python scripts/make_openaddresses_csv.py de 10",
        ),
        schema="nena-csv",
        hold_out={"Post_Code": frozenset({"19943", "19944"})},
    ),
    address_points_credit={"text": "Address points: Delaware's state, county and city registers, via OpenAddresses",
                           "url": "https://openaddresses.io"},
)

REGION = STATE.region
ADDRESS_POINTS = STATE.address_points
build_zones, build_roads, build_walkability, build_geocode, build_basemap, build_manifest = STATE.steps()
build_transit = STATE.build_transit
