"""Alabama. Its region is clipped to a ring (``area``): the state plus 30 miles, less any other
country's land, drawn by ``scripts/make_area.py 01``. Scaffolded by ``scripts/make_us_state.py al``.
Everything shared by US states is in ``us_state.py``; sources and why: ``docs/DATA-SOURCES.md``.
"""

from __future__ import annotations

from ..address_points import AddressPoints
from ..sources import Source
from .us_state import UsState

STATE = UsState(
    timezone="America/Chicago",
    id="us-al",
    name="Alabama",
    fips="01",
    code="al",
    # The state plus 30 miles (scripts/make_area.py 01). Its bounds are the region's bbox.
    area=[
        [-89.01, 31.86], [-88.67, 34.76], [-88.74, 34.89], [-88.76, 35.07], [-88.71, 35.2], [-88.59, 35.34],
        [-88.46, 35.41], [-88.26, 35.46], [-85.59, 35.44], [-85.32, 35.38], [-85.13, 35.22], [-85.05, 35.05],
        [-84.67, 33.06], [-84.36, 32.32], [-84.38, 32.1], [-84.53, 31.91], [-84.57, 31.8], [-84.51, 31.55],
        [-84.55, 31.29], [-84.49, 31.12], [-84.47, 30.99], [-84.52, 30.81], [-84.63, 30.67], [-84.76, 30.59],
        [-84.95, 30.55], [-86.86, 30.54], [-86.84, 30.38], [-86.89, 30.25], [-87.05, 30.01], [-87.21, 29.89],
        [-87.43, 29.83], [-87.77, 29.77], [-88.36, 29.77], [-88.51, 29.8], [-88.65, 29.86], [-88.75, 29.96],
        [-88.92, 30.3],
    ],
    default_view={"center": [-86.7, 32.6], "zoom": 6.2},
    # the ring reaches these states (km² of each within the 30 miles: mississippi 25,168, georgia 23,826, tennessee 15,043, florida 13,592)
    extracts=['alabama', 'mississippi', 'georgia', 'tennessee', 'florida'],
    # z13 for the box is 184 MB (dry run), under the 500 MB a file may be
    basemap_max_zoom=13,
    # OpenAddresses' sources for the state (2,213,580 points after repeats), downloaded with
    # Andrew's account and merged into one CSV by scripts/make_openaddresses_csv.py, each point
    # tagged with its Census county. Terms differ by source (docs/DATA-SOURCES.md, "OpenAddresses,
    # state by state"); Andrew's rule (2026-12-05) is to use every source we can reasonably reach.
    # Two counties are held out of the index for the search corpus (app/corpus/search/README.md):
    # Houston (44,260 points) and Pike (19,160, rural).
    address_points=AddressPoints(
        source=Source(
            key="us/oa-al-addresses.csv",
            url="https://batch.openaddresses.io/data?source=us/al",
            licence="per source (OpenAddresses' Alabama sources; see docs/DATA-SOURCES.md)",
            attribution="Alabama and its counties and cities, via OpenAddresses",
            manual="Made from OpenAddresses' Alabama sources with an account: "
                   "set -a; . ../.env; set +a; uv run python scripts/make_openaddresses_csv.py al 01",
        ),
        schema="nena-csv",
        hold_out={"County": frozenset({"HOUSTON", "PIKE"})},
    ),
    address_points_credit={"text": "Address points: Alabama's state, county and city registers, via OpenAddresses",
                           "url": "https://openaddresses.io"},
)

REGION = STATE.region
ADDRESS_POINTS = STATE.address_points
build_zones, build_roads, build_walkability, build_geocode, build_basemap, build_manifest = STATE.steps()
build_transit = STATE.build_transit
