"""North Dakota. Its region is clipped to a ring (``area``): the state plus 30 miles, less any other
country's land, drawn by ``scripts/make_area.py 38``. Scaffolded by ``scripts/make_us_state.py nd``.
Everything shared by US states is in ``us_state.py``; sources and why: ``docs/DATA-SOURCES.md``.
"""

from __future__ import annotations

from ..address_points import AddressPoints
from ..sources import Source
from .us_state import UsState

STATE = UsState(
    timezone="America/Chicago",
    id="us-nd",
    name="North Dakota",
    fips="38",
    code="nd",
    # The state plus 30 miles (scripts/make_area.py 38). Its bounds are the region's bbox.
    area=[
        [-104.68, 45.89], [-104.72, 49.01], [-104.08, 49.01], [-104.05, 49.03], [-97.77, 49.03], [-96.54, 49.01],
        [-96.43, 48.74], [-96.43, 48.65], [-96.46, 48.53], [-96.46, 48.22], [-96.37, 48.01], [-96.27, 47.83],
        [-96.2, 47.65], [-96.17, 47.11], [-96.13, 47.03], [-96.11, 46.95], [-96.13, 46.71], [-96.1, 46.61],
        [-96.03, 46.53], [-95.97, 46.4], [-95.91, 46.1], [-95.94, 45.84], [-96.01, 45.71], [-96.12, 45.61],
        [-96.27, 45.53], [-96.5, 45.49], [-104.05, 45.49], [-104.29, 45.53], [-104.44, 45.59], [-104.57, 45.69],
        [-104.65, 45.8],
    ],
    default_view={"center": [-100.3, 47.5], "zoom": 6.1},
    # the ring reaches these states (km² of each within the 30 miles: south-dakota 27,608, minnesota 19,403, montana 18,094)
    extracts=['north-dakota', 'south-dakota', 'minnesota', 'montana'],
    # z13 for the box is 61 MB (dry run), under the 500 MB a file may be
    basemap_max_zoom=13,
    # OpenAddresses' sources for the state (562,612 points after repeats), downloaded with
    # Andrew's account and merged into one CSV by scripts/make_openaddresses_csv.py, each point
    # tagged with its Census county. Terms differ by source (docs/DATA-SOURCES.md, "OpenAddresses,
    # state by state"); Andrew's rule (2026-12-05) is to use every source we can reasonably reach.
    # Two counties are held out of the index for the search corpus (app/corpus/search/README.md):
    # Williams (29,696 points) and Traill (4,355, rural).
    address_points=AddressPoints(
        source=Source(
            key="us/oa-nd-addresses.csv",
            url="https://batch.openaddresses.io/data?source=us/nd",
            licence="per source (OpenAddresses' North Dakota sources; see docs/DATA-SOURCES.md)",
            attribution="North Dakota and its counties and cities, via OpenAddresses",
            manual="Made from OpenAddresses' North Dakota sources with an account: "
                   "set -a; . ../.env; set +a; uv run python scripts/make_openaddresses_csv.py nd 38",
        ),
        schema="nena-csv",
        hold_out={"County": frozenset({"WILLIAMS", "TRAILL"})},
    ),
    address_points_credit={"text": "Address points: North Dakota's state, county and city registers, via OpenAddresses",
                           "url": "https://openaddresses.io"},
)

REGION = STATE.region
ADDRESS_POINTS = STATE.address_points
build_zones, build_roads, build_walkability, build_geocode, build_basemap, build_manifest = STATE.steps()
build_transit = STATE.build_transit
