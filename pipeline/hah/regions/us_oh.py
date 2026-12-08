"""Ohio. Its region is clipped to a ring (``area``): the state plus 30 miles, less any other
country's land, drawn by ``scripts/make_area.py 39``. Scaffolded by ``scripts/make_us_state.py oh``.
Everything shared by US states is in ``us_state.py``; sources and why: ``docs/DATA-SOURCES.md``.
"""

from __future__ import annotations

from ..address_points import AddressPoints
from ..sources import Source
from .us_state import UsState

STATE = UsState(
    id="us-oh",
    name="Ohio",
    fips="39",
    code="oh",
    # The state plus 30 miles (scripts/make_area.py 39). Its bounds are the region's bbox.
    area=[
        [-85.42, 39.1], [-85.42, 41.7], [-85.39, 41.84], [-85.23, 42.04], [-84.96, 42.15], [-83.11, 42.21],
        [-83.13, 42.01], [-83.08, 41.9], [-82.66, 41.7], [-82.43, 41.71], [-81.28, 42.24], [-80.25, 42.4],
        [-80.01, 42.25], [-79.9, 42.03], [-79.91, 40.6], [-79.99, 40.41], [-80.03, 40.16], [-80.12, 40.0],
        [-80.32, 39.44], [-80.45, 39.29], [-80.86, 39.01], [-81.16, 38.9], [-81.27, 38.66], [-81.38, 38.56],
        [-81.61, 38.46], [-81.69, 38.34], [-81.92, 38.11], [-82.1, 38.02], [-82.42, 37.95], [-82.82, 37.98],
        [-83.09, 38.16], [-83.34, 38.13], [-83.98, 38.22], [-84.17, 38.31], [-84.5, 38.4], [-84.66, 38.5],
        [-84.77, 38.62], [-85.1, 38.69], [-85.31, 38.84], [-85.39, 38.96],
    ],
    default_view={"center": [-82.7, 40.2], "zoom": 6.4},
    # the ring reaches these states (km² of each within the 30 miles: indiana 15,903, west-virginia 15,194, kentucky 11,749, pennsylvania 11,581, michigan 7,508)
    extracts=['ohio', 'indiana', 'west-virginia', 'kentucky', 'pennsylvania', 'michigan'],
    # z13 for the box is 221 MB (dry run), under the 500 MB a file may be
    basemap_max_zoom=13,
    # OpenAddresses' sources for the state (5,457,228 points after repeats), downloaded with
    # Andrew's account and merged into one CSV by scripts/make_openaddresses_csv.py, each point
    # tagged with its Census county. Terms differ by source (docs/DATA-SOURCES.md, "OpenAddresses,
    # state by state"); Andrew's rule (2026-12-05) is to use every source we can reasonably reach.
    # Two counties are held out of the index for the search corpus (app/corpus/search/README.md):
    # Medina (79,251 points) and Carroll (16,035, rural).
    address_points=AddressPoints(
        source=Source(
            key="us/oa-oh-addresses.csv",
            url="https://batch.openaddresses.io/data?source=us/oh",
            licence="per source (OpenAddresses' Ohio sources; see docs/DATA-SOURCES.md)",
            attribution="Ohio and its counties and cities, via OpenAddresses",
            manual="Made from OpenAddresses' Ohio sources with an account: "
                   "set -a; . ../.env; set +a; uv run python scripts/make_openaddresses_csv.py oh 39",
        ),
        schema="nena-csv",
        hold_out={"County": frozenset({"MEDINA", "CARROLL"})},
    ),
    address_points_credit={"text": "Address points: Ohio's state, county and city registers, via OpenAddresses",
                           "url": "https://openaddresses.io"},
)

REGION = STATE.region
ADDRESS_POINTS = STATE.address_points
build_zones, build_roads, build_walkability, build_geocode, build_basemap, build_manifest = STATE.steps()
build_transit = STATE.build_transit
