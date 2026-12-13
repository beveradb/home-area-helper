"""Alaska. Its region is clipped to a ring (``area``): the state plus 30 miles, less any other
country's land, drawn by hand (``HAND_RINGS`` in ``scripts/make_us_state.py``). Scaffolded by ``scripts/make_us_state.py ak``.
Everything shared by US states is in ``us_state.py``; sources and why: ``docs/DATA-SOURCES.md``.
"""

from __future__ import annotations

from ..address_points import AddressPoints
from ..sources import Source
from .us_state import UsState

STATE = UsState(
    timezone="America/Anchorage",
    id="us-ak",
    name="Alaska",
    fips="02",
    code="ak",
    # The state plus 30 miles (drawn by hand). Its bounds are the region's bbox.
    area=[
        [-179.9, 50.9], [-170.0, 51.0], [-150.0, 54.0], [-134.0, 54.3], [-130.9, 54.5], [-129.9, 54.9],
        [-129.6, 55.3], [-129.5, 56.2], [-131.0, 57.0], [-132.2, 57.6], [-134.2, 59.4], [-136.0, 60.0],
        [-138.5, 60.4], [-140.4, 60.8], [-140.4, 72.0], [-179.9, 72.0],
    ],
    default_view={"center": [-149.2, 63.0], "zoom": 3.4},
    # the ring reaches these states (km² of each within the 30 miles: none)
    extracts=['alaska'],
    # z13 for the box is 396 MB (dry run), under the 500 MB a file may be
    basemap_max_zoom=13,
    # Half the state is in no organized borough: OpenStreetMap's county-level area there is the
    # "Unorganized Borough", which tells a searcher nothing ("Nome, Unorganized Borough"). Show
    # the state instead ("Nome, Alaska"); lane C's audit, 2026-12-13.
    admin_hide=("Unorganized Borough",),
    # OpenAddresses' sources for the state (545,199 points after repeats), downloaded with
    # Andrew's account and merged into one CSV by scripts/make_openaddresses_csv.py, each point
    # tagged with its Census county. Terms differ by source (docs/DATA-SOURCES.md, "OpenAddresses,
    # state by state"); Andrew's rule (2026-12-05) is to use every source we can reasonably reach.
    # Two counties are held out of the index for the search corpus (app/corpus/search/README.md):
    # Ketchikan Gateway (9,074 points; chosen by hand: the rule picked Juneau, the capital) and Kodiak
    # Island (5,166, rural).
    address_points=AddressPoints(
        source=Source(
            key="us/oa-ak-addresses.csv",
            url="https://batch.openaddresses.io/data?source=us/ak",
            licence="per source (OpenAddresses' Alaska sources; see docs/DATA-SOURCES.md)",
            attribution="Alaska and its counties and cities, via OpenAddresses",
            manual="Made from OpenAddresses' Alaska sources with an account: "
                   "set -a; . ../.env; set +a; uv run python scripts/make_openaddresses_csv.py ak 02",
        ),
        schema="nena-csv",
        hold_out={"County": frozenset({"KETCHIKAN GATEWAY", "KODIAK ISLAND"})},
    ),
    address_points_credit={"text": "Address points: Alaska's state, county and city registers, via OpenAddresses",
                           "url": "https://openaddresses.io"},
)

REGION = STATE.region
ADDRESS_POINTS = STATE.address_points
build_zones, build_roads, build_walkability, build_geocode, build_basemap, build_manifest = STATE.steps()
build_transit = STATE.build_transit
