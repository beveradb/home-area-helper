"""Wyoming. Its region is clipped to a ring (``area``): the state plus 30 miles, less any other
country's land, drawn by ``scripts/make_area.py 56``. Scaffolded by ``scripts/make_us_state.py wy``.
Everything shared by US states is in ``us_state.py``; sources and why: ``docs/DATA-SOURCES.md``.
"""

from __future__ import annotations

from ..address_points import AddressPoints
from ..sources import Source
from .us_state import UsState

STATE = UsState(
    timezone="America/Denver",
    id="us-wy",
    name="Wyoming",
    fips="56",
    code="wy",
    # The state plus 30 miles (scripts/make_area.py 56). Its bounds are the region's bbox.
    area=[
        [-111.64, 40.95], [-111.68, 45.05], [-111.64, 45.18], [-111.54, 45.29], [-111.41, 45.38], [-111.24, 45.43],
        [-111.06, 45.45], [-109.22, 45.46], [-103.99, 45.45], [-103.76, 45.4], [-103.61, 45.32], [-103.5, 45.22],
        [-103.44, 45.09], [-103.43, 44.88], [-103.46, 40.95], [-103.51, 40.82], [-103.6, 40.71], [-103.73, 40.62],
        [-103.88, 40.57], [-104.05, 40.55], [-104.85, 40.55], [-110.5, 40.55], [-111.11, 40.55], [-111.28, 40.58],
        [-111.42, 40.65], [-111.54, 40.75], [-111.62, 40.86],
    ],
    default_view={"center": [-107.6, 43.0], "zoom": 6.2},
    # the ring reaches these states (km² of each within the 30 miles: montana 30,512, colorado 22,020, utah 15,323, idaho 14,077, south-dakota 12,507, nebraska 10,797)
    extracts=['wyoming', 'montana', 'colorado', 'utah', 'idaho', 'south-dakota', 'nebraska'],
    # z13 for the box is 92 MB (dry run), under the 500 MB a file may be
    basemap_max_zoom=13,
    # OpenAddresses' sources for the state (467,716 points after repeats), downloaded with
    # Andrew's account and merged into one CSV by scripts/make_openaddresses_csv.py, each point
    # tagged with its Census county. Terms differ by source (docs/DATA-SOURCES.md, "OpenAddresses,
    # state by state"); Andrew's rule (2026-12-05) is to use every source we can reasonably reach.
    # Two ZIP codes are held out of the index for the search corpus (app/corpus/search/README.md):
    # 82520 (6,723 points) and 82513 (2,053, rural).
    address_points=AddressPoints(
        source=Source(
            key="us/oa-wy-addresses.csv",
            url="https://batch.openaddresses.io/data?source=us/wy",
            licence="per source (OpenAddresses' Wyoming sources; see docs/DATA-SOURCES.md)",
            attribution="Wyoming and its counties and cities, via OpenAddresses",
            manual="Made from OpenAddresses' Wyoming sources with an account: "
                   "set -a; . ../.env; set +a; uv run python scripts/make_openaddresses_csv.py wy 56",
        ),
        schema="nena-csv",
        hold_out={"Post_Code": frozenset({"82520", "82513"})},
    ),
    address_points_credit={"text": "Address points: Wyoming's state, county and city registers, via OpenAddresses",
                           "url": "https://openaddresses.io"},
)

REGION = STATE.region
ADDRESS_POINTS = STATE.address_points
build_zones, build_roads, build_walkability, build_geocode, build_basemap, build_manifest = STATE.steps()
build_transit = STATE.build_transit
