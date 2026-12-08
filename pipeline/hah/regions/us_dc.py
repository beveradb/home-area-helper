"""District of Columbia. Its region is clipped to a ring (``area``): the state plus 30 miles, less any other
country's land, drawn by ``scripts/make_area.py 11``. Scaffolded by ``scripts/make_us_state.py dc``.
Everything shared by US states is in ``us_state.py``; sources and why: ``docs/DATA-SOURCES.md``.
"""

from __future__ import annotations

from ..address_points import AddressPoints
from ..sources import Source
from .us_state import UsState

STATE = UsState(
    train_label="Train, Metro & streetcar",
    id="us-dc",
    name="District of Columbia",
    fips="11",
    code="dc",
    # The state plus 30 miles (scripts/make_area.py 11). Its bounds are the region's bbox.
    area=[
        [-77.55, 38.58], [-77.67, 38.78], [-77.69, 38.87], [-77.69, 39.01], [-77.66, 39.1], [-77.58, 39.21],
        [-77.45, 39.32], [-77.32, 39.39], [-77.21, 39.42], [-77.11, 39.44], [-76.93, 39.44], [-76.73, 39.37],
        [-76.45, 39.17], [-76.37, 39.06], [-76.34, 38.98], [-76.33, 38.88], [-76.34, 38.8], [-76.37, 38.72],
        [-76.43, 38.64], [-76.67, 38.45], [-76.86, 38.36], [-77.1, 38.35], [-77.31, 38.39], [-77.48, 38.5],
    ],
    default_view={"center": [-77.0, 38.9], "zoom": 10.6},
    # the ring reaches these states (km² of each within the 30 miles: maryland 6,706, virginia 2,767)
    extracts=['district-of-columbia', 'maryland', 'virginia'],
    # z13 for the box is 38 MB (dry run), under the 500 MB a file may be
    basemap_max_zoom=13,
    # OpenAddresses' sources for the state (142,625 points after repeats), downloaded with
    # Andrew's account and merged into one CSV by scripts/make_openaddresses_csv.py, each point
    # tagged with its Census county. Terms differ by source (docs/DATA-SOURCES.md, "OpenAddresses,
    # state by state"); Andrew's rule (2026-12-05) is to use every source we can reasonably reach.
    # Two ZIP codes are held out of the index for the search corpus (app/corpus/search/README.md):
    # 20017 (6,049 points) and 20024 (2,357, rural).
    address_points=AddressPoints(
        source=Source(
            key="us/oa-dc-addresses.csv",
            url="https://batch.openaddresses.io/data?source=us/dc",
            licence="per source (OpenAddresses' District of Columbia sources; see docs/DATA-SOURCES.md)",
            attribution="District of Columbia and its counties and cities, via OpenAddresses",
            manual="Made from OpenAddresses' District of Columbia sources with an account: "
                   "set -a; . ../.env; set +a; uv run python scripts/make_openaddresses_csv.py dc 11",
        ),
        schema="nena-csv",
        hold_out={"Post_Code": frozenset({"20017", "20024"})},
    ),
    address_points_credit={"text": "Address points: District of Columbia's state, county and city registers, via OpenAddresses",
                           "url": "https://openaddresses.io"},
)

REGION = STATE.region
ADDRESS_POINTS = STATE.address_points
build_zones, build_roads, build_walkability, build_geocode, build_basemap, build_manifest = STATE.steps()
build_transit = STATE.build_transit
