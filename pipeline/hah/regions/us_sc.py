"""South Carolina, the first US state: a rectangle around the state is a fair fit, so it has a
``bbox`` and no ``area``. Everything shared by US states is in ``us_state.py``; sources and why:
``docs/DATA-SOURCES.md``.
"""

from __future__ import annotations

from ..address_points import AddressPoints
from ..sources import Source
from .us_state import UsState

STATE = UsState(
    id="us-sc",
    name="South Carolina",
    fips="45",
    code="sc",
    # the state plus about 30 miles, so a commute to Charlotte, Augusta or Savannah works
    bbox=[-83.9, 31.6, -78.0, 35.7],
    default_view={"center": [-80.9, 33.9], "zoom": 6.6},
    extracts=["south-carolina", "north-carolina", "georgia"],
    # The state's 911 address points (NENA schema), as OpenAddresses collects them
    # (us/sc/statewide). Two counties are held out of the index: the search corpus's addresses
    # come from them, so it's graded against points the index has never seen
    # (app/corpus/search/README.md). Sumter has a city and an air base; Williamsburg is rural.
    address_points=AddressPoints(
        source=Source(
            key="corpus/sc-statewide-ng911.zip",
            url="https://data.openaddresses.io/cache/uploads/jeffdefacto/2025-11-11-05ekg/SC.zip",
            licence="Public record; not for commercial solicitation (S.C. Code 30-2-50)",
            attribution="South Carolina statewide NG911 address points, via OpenAddresses (us/sc/statewide)",
        ),
        schema="nena",
        gdb="SC/StatewideAddresses.gdb",
        layer="StatewideAddresses",
        hold_out={"County": frozenset({"SUMTER COUNTY", "WILLIAMSBURG COUNTY"})},
        city_fields=("City", "Post_Comm", "Inc_Muni", "Uninc_Comm"),
    ),
    address_points_credit={"text": "Address points: South Carolina NG911, via OpenAddresses", "url": "https://openaddresses.io"},
)

REGION = STATE.region
ADDRESS_POINTS = STATE.address_points
build_zones, build_roads, build_walkability, build_geocode, build_basemap, build_manifest = STATE.steps()
build_transit = STATE.build_transit
