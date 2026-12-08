"""Utah. Its region is clipped to a ring (``area``): the state plus 30 miles, less any other
country's land, drawn by ``scripts/make_area.py 49``. Scaffolded by ``scripts/make_us_state.py ut``.
Everything shared by US states is in ``us_state.py``; sources and why: ``docs/DATA-SOURCES.md``.
"""

from __future__ import annotations

from ..address_points import AddressPoints
from ..sources import Source
from .us_state import UsState

STATE = UsState(
    timezone="America/Denver",
    id="us-ut",
    name="Utah",
    fips="49",
    code="ut",
    # The state plus 30 miles (scripts/make_area.py 49). Its bounds are the region's bbox.
    area=[
        [-114.62, 36.99], [-114.64, 42.08], [-114.6, 42.17], [-114.55, 42.25], [-114.47, 42.31], [-114.38, 42.37],
        [-114.15, 42.44], [-110.98, 42.45], [-110.81, 42.42], [-110.66, 42.35], [-110.54, 42.25], [-110.49, 42.18],
        [-110.45, 42.09], [-110.44, 42.01], [-110.45, 41.44], [-108.99, 41.45], [-108.77, 41.4], [-108.59, 41.29],
        [-108.52, 41.22], [-108.48, 41.14], [-108.45, 41.01], [-108.49, 38.3], [-108.47, 38.16], [-108.48, 36.99],
        [-108.51, 36.86], [-108.58, 36.75], [-108.65, 36.68], [-108.78, 36.6], [-108.88, 36.57], [-109.04, 36.55],
        [-114.06, 36.55], [-114.27, 36.59], [-114.45, 36.68], [-114.57, 36.82], [-114.6, 36.9],
    ],
    default_view={"center": [-111.5, 39.5], "zoom": 6.0},
    # the ring reaches these states (km² of each within the 30 miles: nevada 28,849, colorado 21,652, arizona 21,364, wyoming 14,774, idaho 13,682, new-mexico 1,831)
    extracts=['utah', 'nevada', 'colorado', 'arizona', 'wyoming', 'idaho', 'new-mexico'],
    # z13 for the box is 89 MB (dry run), under the 500 MB a file may be
    basemap_max_zoom=13,
    # OpenAddresses' sources for the state (1,579,262 points after repeats), downloaded with
    # Andrew's account and merged into one CSV by scripts/make_openaddresses_csv.py, each point
    # tagged with its Census county. Terms differ by source (docs/DATA-SOURCES.md, "OpenAddresses,
    # state by state"); Andrew's rule (2026-12-05) is to use every source we can reasonably reach.
    # Two counties are held out of the index for the search corpus (app/corpus/search/README.md):
    # Box Elder (26,448 points) and Juab (4,766, rural).
    address_points=AddressPoints(
        source=Source(
            key="us/oa-ut-addresses.csv",
            url="https://batch.openaddresses.io/data?source=us/ut",
            licence="per source (OpenAddresses' Utah sources; see docs/DATA-SOURCES.md)",
            attribution="Utah and its counties and cities, via OpenAddresses",
            manual="Made from OpenAddresses' Utah sources with an account: "
                   "set -a; . ../.env; set +a; uv run python scripts/make_openaddresses_csv.py ut 49",
        ),
        schema="nena-csv",
        hold_out={"County": frozenset({"BOX ELDER", "JUAB"})},
    ),
    address_points_credit={"text": "Address points: Utah's state, county and city registers, via OpenAddresses",
                           "url": "https://openaddresses.io"},
)

REGION = STATE.region
ADDRESS_POINTS = STATE.address_points
build_zones, build_roads, build_walkability, build_geocode, build_basemap, build_manifest = STATE.steps()
build_transit = STATE.build_transit
