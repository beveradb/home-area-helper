"""Connecticut. Its region is clipped to a ring (``area``): the state plus 30 miles, less any other
country's land, drawn by ``scripts/make_area.py 09``. Scaffolded by ``scripts/make_us_state.py ct``.
Everything shared by US states is in ``us_state.py``; sources and why: ``docs/DATA-SOURCES.md``.
"""

from __future__ import annotations

from ..address_points import AddressPoints
from ..sources import Source
from .us_state import UsState

STATE = UsState(
    train_label="Train",
    id="us-ct",
    name="Connecticut",
    fips="09",
    code="ct",
    # The state plus 30 miles (scripts/make_area.py 09). Its bounds are the region's bbox.
    area=[
        [-74.14, 40.72], [-74.31, 41.01], [-74.32, 41.14], [-74.28, 41.27], [-74.14, 41.42], [-74.08, 42.16],
        [-74.04, 42.24], [-73.98, 42.32], [-73.8, 42.44], [-73.63, 42.49], [-73.45, 42.5], [-71.73, 42.47],
        [-71.56, 42.44], [-71.4, 42.37], [-71.29, 42.27], [-71.22, 42.15], [-71.19, 42.04], [-71.18, 41.67],
        [-71.21, 41.31], [-71.27, 41.17], [-71.33, 41.09], [-71.4, 41.02], [-71.55, 40.93], [-71.77, 40.87],
        [-72.3, 40.82], [-72.74, 40.79], [-73.42, 40.56], [-73.64, 40.53], [-73.81, 40.55], [-74.01, 40.62],
    ],
    default_view={"center": [-72.8, 41.5], "zoom": 8.1},
    # the ring reaches these states (km² of each within the 30 miles: new-york 12,185, massachusetts 8,758, rhode-island 2,711, new-jersey 1,014)
    extracts=['connecticut', 'new-york', 'massachusetts', 'rhode-island', 'new-jersey'],
    # z13 for the box is 104 MB (dry run), under the 500 MB a file may be
    basemap_max_zoom=13,
    # OpenAddresses' sources for the state (1,409,989 points after repeats), downloaded with
    # Andrew's account and merged into one CSV by scripts/make_openaddresses_csv.py, each point
    # tagged with its Census county. Terms differ by source (docs/DATA-SOURCES.md, "OpenAddresses,
    # state by state"); Andrew's rule (2026-12-05) is to use every source we can reasonably reach.
    # Two counties are held out of the index for the search corpus (app/corpus/search/README.md):
    # Northeastern Connecticut (45,533 points) and Northwest Hills (48,316, rural).
    address_points=AddressPoints(
        source=Source(
            key="us/oa-ct-addresses.csv",
            url="https://batch.openaddresses.io/data?source=us/ct",
            licence="per source (OpenAddresses' Connecticut sources; see docs/DATA-SOURCES.md)",
            attribution="Connecticut and its counties and cities, via OpenAddresses",
            manual="Made from OpenAddresses' Connecticut sources with an account: "
                   "set -a; . ../.env; set +a; uv run python scripts/make_openaddresses_csv.py ct 09",
        ),
        schema="nena-csv",
        hold_out={"County": frozenset({"NORTHEASTERN CONNECTICUT", "NORTHWEST HILLS"})},
    ),
    address_points_credit={"text": "Address points: Connecticut's state, county and city registers, via OpenAddresses",
                           "url": "https://openaddresses.io"},
)

REGION = STATE.region
ADDRESS_POINTS = STATE.address_points
build_zones, build_roads, build_walkability, build_geocode, build_basemap, build_manifest = STATE.steps()
build_transit = STATE.build_transit
