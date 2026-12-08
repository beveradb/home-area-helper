"""New Mexico. Its region is clipped to a ring (``area``): the state plus 30 miles, less any other
country's land, drawn by ``scripts/make_area.py 35``. Scaffolded by ``scripts/make_us_state.py nm``.
Everything shared by US states is in ``us_state.py``; sources and why: ``docs/DATA-SOURCES.md``.
"""

from __future__ import annotations

from ..address_points import AddressPoints
from ..sources import Source
from .us_state import UsState

STATE = UsState(
    timezone="America/Denver",
    id="us-nm",
    name="New Mexico",
    fips="35",
    code="nm",
    # The state plus 30 miles (scripts/make_area.py 35). Its bounds are the region's bbox.
    area=[
        [-109.58, 31.31], [-109.61, 37.0], [-109.59, 37.13], [-109.54, 37.21], [-109.48, 37.29], [-109.36, 37.37],
        [-109.21, 37.43], [-109.05, 37.45], [-103.0, 37.45], [-102.83, 37.43], [-102.69, 37.37], [-102.56, 37.29],
        [-102.48, 37.17], [-102.45, 37.09], [-102.44, 37.01], [-102.44, 36.51], [-102.45, 36.42], [-102.48, 36.34],
        [-102.53, 31.99], [-102.56, 31.86], [-102.6, 31.78], [-102.66, 31.71], [-102.77, 31.62], [-102.91, 31.57],
        [-103.06, 31.55], [-106.08, 31.55], [-106.19, 31.45], [-106.22, 31.46], [-106.29, 31.55], [-106.37, 31.7],
        [-106.4, 31.73], [-106.52, 31.76], [-108.19, 31.76], [-108.19, 31.33], [-108.21, 31.31],
    ],
    default_view={"center": [-106.0, 34.2], "zoom": 5.9},
    # the ring reaches these states (km² of each within the 30 miles: texas 41,828, arizona 30,565, colorado 27,497, oklahoma 2,687, utah 1,824)
    extracts=['new-mexico', 'texas', 'arizona', 'colorado', 'oklahoma', 'utah'],
    # z13 for the box is 85 MB (dry run), under the 500 MB a file may be
    basemap_max_zoom=13,
    # OpenAddresses' sources for the state (2,294,377 points after repeats), downloaded with
    # Andrew's account and merged into one CSV by scripts/make_openaddresses_csv.py, each point
    # tagged with its Census county. Terms differ by source (docs/DATA-SOURCES.md, "OpenAddresses,
    # state by state"); Andrew's rule (2026-12-05) is to use every source we can reasonably reach.
    # Two counties are held out of the index for the search corpus (app/corpus/search/README.md):
    # Rio Arriba (25,523 points) and Mora (4,465, rural).
    address_points=AddressPoints(
        source=Source(
            key="us/oa-nm-addresses.csv",
            url="https://batch.openaddresses.io/data?source=us/nm",
            licence="per source (OpenAddresses' New Mexico sources; see docs/DATA-SOURCES.md)",
            attribution="New Mexico and its counties and cities, via OpenAddresses",
            manual="Made from OpenAddresses' New Mexico sources with an account: "
                   "set -a; . ../.env; set +a; uv run python scripts/make_openaddresses_csv.py nm 35",
        ),
        schema="nena-csv",
        hold_out={"County": frozenset({"RIO ARRIBA", "MORA"})},
    ),
    address_points_credit={"text": "Address points: New Mexico's state, county and city registers, via OpenAddresses",
                           "url": "https://openaddresses.io"},
)

REGION = STATE.region
ADDRESS_POINTS = STATE.address_points
build_zones, build_roads, build_walkability, build_geocode, build_basemap, build_manifest = STATE.steps()
build_transit = STATE.build_transit
