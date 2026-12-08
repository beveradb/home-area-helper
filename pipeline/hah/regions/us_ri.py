"""Rhode Island. Its region is clipped to a ring (``area``): the state plus 30 miles, less any other
country's land, drawn by ``scripts/make_area.py 44``. Scaffolded by ``scripts/make_us_state.py ri``.
Everything shared by US states is in ``us_state.py``; sources and why: ``docs/DATA-SOURCES.md``.
"""

from __future__ import annotations

from ..address_points import AddressPoints
from ..sources import Source
from .us_state import UsState

STATE = UsState(
    id="us-ri",
    name="Rhode Island",
    fips="44",
    code="ri",
    # The state plus 30 miles (scripts/make_area.py 44). Its bounds are the region's bbox.
    area=[
        [-72.39, 41.58], [-72.4, 42.05], [-72.36, 42.18], [-72.27, 42.3], [-72.13, 42.39], [-72.02, 42.43],
        [-71.85, 42.46], [-71.39, 42.47], [-71.21, 42.45], [-71.05, 42.4], [-70.92, 42.31], [-70.82, 42.2],
        [-70.75, 42.01], [-70.61, 41.88], [-70.56, 41.8], [-70.54, 41.72], [-70.53, 41.43], [-70.55, 41.35],
        [-70.63, 41.23], [-70.8, 41.1], [-70.97, 41.04], [-71.05, 40.9], [-71.17, 40.8], [-71.32, 40.74],
        [-71.48, 40.71], [-71.62, 40.7], [-71.78, 40.72], [-71.93, 40.77], [-72.1, 40.9], [-72.26, 40.97],
        [-72.37, 41.07], [-72.43, 41.15], [-72.46, 41.24], [-72.46, 41.34], [-72.43, 41.48],
    ],
    default_view={"center": [-71.5, 41.6], "zoom": 8.4},
    # the ring reaches these states (km² of each within the 30 miles: massachusetts 8,064, connecticut 3,982, new-york 262)
    extracts=['rhode-island', 'massachusetts', 'connecticut', 'new-york'],
    # z13 for the box is 56 MB (dry run), under the 500 MB a file may be
    basemap_max_zoom=13,
    # OpenAddresses' sources for the state (421,238 points after repeats), downloaded with
    # Andrew's account and merged into one CSV by scripts/make_openaddresses_csv.py, each point
    # tagged with its Census county. Terms differ by source (docs/DATA-SOURCES.md, "OpenAddresses,
    # state by state"); Andrew's rule (2026-12-05) is to use every source we can reasonably reach.
    # Two ZIP codes are held out of the index for the search corpus (app/corpus/search/README.md):
    # 02915 (6,403 points) and 02807 (1,815, rural).
    address_points=AddressPoints(
        source=Source(
            key="us/oa-ri-addresses.csv",
            url="https://batch.openaddresses.io/data?source=us/ri",
            licence="per source (OpenAddresses' Rhode Island sources; see docs/DATA-SOURCES.md)",
            attribution="Rhode Island and its counties and cities, via OpenAddresses",
            manual="Made from OpenAddresses' Rhode Island sources with an account: "
                   "set -a; . ../.env; set +a; uv run python scripts/make_openaddresses_csv.py ri 44",
        ),
        schema="nena-csv",
        hold_out={"Post_Code": frozenset({"02915", "02807"})},
    ),
    address_points_credit={"text": "Address points: Rhode Island's state, county and city registers, via OpenAddresses",
                           "url": "https://openaddresses.io"},
)

REGION = STATE.region
ADDRESS_POINTS = STATE.address_points
build_zones, build_roads, build_walkability, build_geocode, build_basemap, build_manifest = STATE.steps()
build_transit = STATE.build_transit
