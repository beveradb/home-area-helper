"""Hawaii. Its region is clipped to a ring (``area``): the state plus 30 miles, less any other
country's land, drawn by hand (``HAND_RINGS`` in ``scripts/make_us_state.py``). Scaffolded by ``scripts/make_us_state.py hi``.
Everything shared by US states is in ``us_state.py``; sources and why: ``docs/DATA-SOURCES.md``.
"""

from __future__ import annotations

from ..address_points import AddressPoints
from ..sources import Source
from .us_state import UsState

STATE = UsState(
    timezone="Pacific/Honolulu",
    id="us-hi",
    name="Hawaii",
    fips="15",
    code="hi",
    # The state plus 30 miles (drawn by hand). Its bounds are the region's bbox.
    area=[
        [-160.8, 18.4], [-154.3, 18.4], [-154.3, 22.7], [-160.8, 22.7],
    ],
    default_view={"center": [-157.5, 20.6], "zoom": 6.6},
    # the ring reaches these states (km² of each within the 30 miles: none)
    extracts=['hawaii'],
    # z13 for the box is 7 MB (dry run), under the 500 MB a file may be
    basemap_max_zoom=13,
    # OpenAddresses' sources for the state (370,507 points after repeats), downloaded with
    # Andrew's account and merged into one CSV by scripts/make_openaddresses_csv.py, each point
    # tagged with its Census county. Terms differ by source (docs/DATA-SOURCES.md, "OpenAddresses,
    # state by state"); Andrew's rule (2026-12-05) is to use every source we can reasonably reach.
    # Two ZIP codes are held out of the index for the search corpus (app/corpus/search/README.md):
    # 96732 (6,507 points) and 96763 (1,520, rural).
    address_points=AddressPoints(
        source=Source(
            key="us/oa-hi-addresses.csv",
            url="https://batch.openaddresses.io/data?source=us/hi",
            licence="per source (OpenAddresses' Hawaii sources; see docs/DATA-SOURCES.md)",
            attribution="Hawaii and its counties and cities, via OpenAddresses",
            manual="Made from OpenAddresses' Hawaii sources with an account: "
                   "set -a; . ../.env; set +a; uv run python scripts/make_openaddresses_csv.py hi 15",
        ),
        schema="nena-csv",
        hold_out={"Post_Code": frozenset({"96732", "96763"})},
    ),
    address_points_credit={"text": "Address points: Hawaii's state, county and city registers, via OpenAddresses",
                           "url": "https://openaddresses.io"},
)

REGION = STATE.region
ADDRESS_POINTS = STATE.address_points
build_zones, build_roads, build_walkability, build_geocode, build_basemap, build_manifest = STATE.steps()
build_transit = STATE.build_transit
