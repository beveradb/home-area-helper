"""North Carolina, the second US state. Unlike South Carolina, the region is clipped to a ring
drawn around the state (``area``) rather than to its rectangle: North Carolina is long and
slanted, and its rectangle takes in Atlanta, Athens and Columbia, none of them within 60 miles of
the state line. Everything shared by US states is in ``us_state.py``; sources and why:
``docs/DATA-SOURCES.md``.
"""

from __future__ import annotations

from ..address_points import AddressPoints
from ..sources import Source
from .us_state import UsState

STATE = UsState(
    id="us-nc",
    name="North Carolina",
    fips="37",
    code="nc",
    # The state plus about 30 miles, so a commute to Rock Hill, Greenville SC, the Tri-Cities,
    # Danville, Norfolk or Myrtle Beach works: a ring around the state line, clockwise from the
    # north-west. Its bounds are the region's bbox.
    area=[
        [-82.2, 37.05], [-75.2, 37.05], [-75.2, 35.0], [-76.2, 34.2], [-77.6, 33.4], [-79.0, 33.4],
        [-80.0, 34.3], [-81.3, 34.35], [-82.6, 34.6], [-83.3, 34.5], [-84.9, 34.5], [-84.9, 35.5],
        [-84.2, 36.0], [-83.2, 36.6],
    ],
    default_view={"center": [-79.8, 35.4], "zoom": 6},
    extracts=["north-carolina", "south-carolina", "georgia", "tennessee", "virginia"],
    # AddressNC, which NC OneMap (the state's Center for Geographic Information and Analysis)
    # derives monthly from the counties' NG911 submissions and publishes as one file geodatabase
    # (NENA field names, without ``AddNum_Pre``). "Free and unrestricted use"
    # (nconemap.gov/pages/terms). Two counties are held out of the index: the search corpus's
    # addresses come from them (app/corpus/search/README.md). Wayne has a city (Goldsboro) and an
    # air base; Ashe is rural and in the mountains.
    address_points=AddressPoints(
        source=Source(
            key="us/addressnc-addresses-11-24-2026.zip",
            url="https://s3.amazonaws.com/dit-cgia-gis-data/NCOM-data/addresses/AddressNC-addresses-11-24-2026.zip",
            licence="Free and unrestricted use (NC OneMap terms, nconemap.gov/pages/terms)",
            attribution="AddressNC address points, NC OneMap (NC Center for Geographic Information and Analysis; "
                        "NC 911 Board NG911 Program; county and local governments)",
        ),
        schema="nena",
        gdb="AddressNC.gdb",
        layer="AddressNC",
        hold_out={"County": frozenset({"WAYNE", "ASHE"})},
    ),
    address_points_credit={"text": "Address points: AddressNC, NC OneMap (North Carolina's counties and the NC 911 Board)",
                           "url": "https://www.nconemap.gov/pages/addresses"},
)

REGION = STATE.region
ADDRESS_POINTS = STATE.address_points
build_zones, build_roads, build_walkability, build_geocode, build_basemap, build_manifest = STATE.steps()
build_transit = STATE.build_transit
