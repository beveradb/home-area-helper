"""New York, the fourth US state. Its rectangle takes in much of Pennsylvania, all of Connecticut
and Vermont, and Canada's side of the St Lawrence and Lake Ontario, so the region is clipped to a
ring (``area``): the state plus 30 miles, less Canada, drawn by ``scripts/make_area.py 36``. New
York City's commute shed runs into New Jersey and Connecticut, which the 30 miles takes in.
Everything shared by US states is in ``us_state.py``; sources and why: ``docs/DATA-SOURCES.md``.
"""

from __future__ import annotations

from ..address_points import AddressPoints
from ..sources import Source
from .us_state import UsState

STATE = UsState(
    train_label="Train, subway & light rail",
    id="us-ny",
    name="New York",
    fips="36",
    code="ny",
    # The state plus 30 miles, so a commute from Jersey City, Newark, Stamford, Greenwich,
    # Scranton or Burlington works (scripts/make_area.py 36, less a spike over
    # Montreal). Its bounds are the region's bbox.
    area=[
        [-80.37, 41.79], [-80.41, 42.41], [-79.02, 42.9], [-79.16, 43.05], [-79.15, 43.3], [-79.29, 43.51],
        [-78.7, 43.71], [-76.86, 43.7], [-76.37, 44.27], [-75.92, 44.48], [-75.35, 44.92], [-74.58, 45.15],
        # (make_area's ring bridged the St Lawrence here to take in the island of Montreal: left out)
        [-74.34, 45.08], [-72.66, 45.09],
        [-72.61, 44.42], [-72.72, 44.01], [-72.56, 43.57], [-72.59, 42.71], [-72.82, 42.06], [-72.87, 41.47],
        [-72.24, 41.75], [-71.68, 41.76], [-71.32, 41.49], [-71.2, 41.0], [-71.45, 40.66], [-72.13, 40.39],
        [-73.08, 40.13], [-74.38, 40.0], [-74.67, 40.11], [-74.86, 40.32], [-74.9, 40.53], [-74.8, 40.81],
        [-75.43, 41.1], [-75.72, 41.49], [-79.89, 41.5], [-80.17, 41.59],
    ],
    default_view={"center": [-75.5, 42.9], "zoom": 6.1},
    # the ring reaches these states (km² of each within the 30 miles: PA 24,023, VT 12,680,
    # CT 8,426, NJ 8,246, MA 3,883, RI 1,021)
    extracts=["new-york", "pennsylvania", "vermont", "connecticut", "new-jersey", "massachusetts", "rhode-island"],
    # z13 for the box is 439 MB (dry run, 2026-12-05), under the 500 MB a file may be
    basemap_max_zoom=13,
    # NYS Street and Address Maintenance (SAM) address points, NYS ITS GIS Program Office: one
    # statewide file geodatabase, 6.59M points including New York City's 967k (NYC's own file is
    # in it), CC0 (gis.ny.gov/streets-addresses, "Access to NYS Address Points is governed by
    # Creative Commons 0"). Its fields are NENA's parts under SAM's own names; only primary points
    # (5.46M: one per address, not one per entrance or unit). ``ZipName`` is the town people write
    # ("Brooklyn", "Far Rockaway"; ``CityTownName`` says "New York" for all of Brooklyn). Two
    # counties are held out of the index for the search corpus (app/corpus/search/README.md):
    # Broome (Binghamton) and Schoharie (rural).
    address_points=AddressPoints(
        source=Source(
            key="us/nys-sam-address-points.gdb.zip",
            url="https://gisdata.ny.gov/GISData/State/Address_Points/SAM_Master_Statewide_Database.gdb.zip",
            licence="CC0 1.0 (gis.ny.gov)",
            attribution="NYS Street and Address Maintenance (SAM) address points, NYS ITS Geospatial Services",
        ),
        schema="nena",
        gdb="SAM_Master_Statewide_Database.gdb/SAM_Master_Statewide_Database.gdb",
        layer="AddressPoints_SAM",
        aliases={
            "AddNum_Pre": "PrefixAddressNumber", "Add_Number": "AddressNumber", "AddNum_Suf": "SuffixAddressNumber",
            "Unit": "Unit", "St_PreMod": "PreModifier", "St_PreDir": "PreDirectional", "St_PreTyp": "PreType",
            "St_PreSep": "SeparatorElement", "St_Name": "StreetName", "St_PosTyp": "PostType",
            "St_PosDir": "PostDirectional", "St_PosMod": "PostModifier", "Post_Comm": "ZipName",
            "Inc_Muni": "IncorporatedMunicipality", "Uninc_Comm": "UnincorporatedMunicipality",
            "Post_Code": "ZipCode", "County": "CountyName",
        },
        where="PrimaryPoint = 'Y' AND (Status IS NULL OR Status = 'Active')",
        hold_out={"County": frozenset({"BROOME", "SCHOHARIE"})},
    ),
    address_points_credit={"text": "Address points: NYS Street and Address Maintenance (SAM), NYS ITS",
                           "url": "https://gis.ny.gov/streets-addresses"},
)

REGION = STATE.region
ADDRESS_POINTS = STATE.address_points
build_zones, build_roads, build_walkability, build_geocode, build_basemap, build_manifest = STATE.steps()
build_transit = STATE.build_transit
