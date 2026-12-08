"""Colorado. Its region is clipped to a ring (``area``): the state plus 30 miles, less any other
country's land, drawn by ``scripts/make_area.py 08``. Scaffolded by ``scripts/make_us_state.py co``.
Everything shared by US states is in ``us_state.py``; sources and why: ``docs/DATA-SOURCES.md``.
"""

from __future__ import annotations

from ..address_points import AddressPoints
from ..sources import Source
from .us_state import UsState

STATE = UsState(
    timezone="America/Denver",
    id="us-co",
    name="Colorado",
    fips="08",
    code="co",
    # The state plus 30 miles (scripts/make_area.py 08). Its bounds are the region's bbox.
    area=[
        [-109.63, 36.56], [-101.47, 36.56], [-101.47, 41.44], [-109.63, 41.44],
    ],
    default_view={"center": [-105.6, 39.0], "zoom": 6.2},
    # the ring reaches these states (km² of each within the 30 miles: new-mexico 25,803, wyoming 21,900, utah 21,651, kansas 16,279, nebraska 15,269, oklahoma 5,937, arizona 1,830)
    extracts=['colorado', 'new-mexico', 'wyoming', 'utah', 'kansas', 'nebraska', 'oklahoma', 'arizona'],
    # z13 for the box is 146 MB (dry run), under the 500 MB a file may be
    basemap_max_zoom=13,
    # OpenAddresses' sources for the state (3,404,877 points after repeats), downloaded with
    # Andrew's account and merged into one CSV by scripts/make_openaddresses_csv.py, each point
    # tagged with its Census county. Terms differ by source (docs/DATA-SOURCES.md, "OpenAddresses,
    # state by state"); Andrew's rule (2026-12-05) is to use every source we can reasonably reach.
    # Two counties are held out of the index for the search corpus (app/corpus/search/README.md):
    # Park (51,329 points) and Yuma (10,052, rural).
    address_points=AddressPoints(
        source=Source(
            key="us/oa-co-addresses.csv",
            url="https://batch.openaddresses.io/data?source=us/co",
            licence="per source (OpenAddresses' Colorado sources; see docs/DATA-SOURCES.md)",
            attribution="Colorado and its counties and cities, via OpenAddresses",
            manual="Made from OpenAddresses' Colorado sources with an account: "
                   "set -a; . ../.env; set +a; uv run python scripts/make_openaddresses_csv.py co 08",
        ),
        schema="nena-csv",
        hold_out={"County": frozenset({"PARK", "YUMA"})},
    ),
    address_points_credit={"text": "Address points: Colorado's state, county and city registers, via OpenAddresses",
                           "url": "https://openaddresses.io"},
)

REGION = STATE.region
ADDRESS_POINTS = STATE.address_points
build_zones, build_roads, build_walkability, build_geocode, build_basemap, build_manifest = STATE.steps()
build_transit = STATE.build_transit
