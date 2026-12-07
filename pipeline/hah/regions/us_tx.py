"""Texas, the third US state. Its rectangle takes in a third of Oklahoma, half of Louisiana and
much of northern Mexico, so the region is clipped to a ring (``area``): the state plus 30 miles,
less Mexico, drawn by ``scripts/make_area.py 48``. The ring hugs the Rio Grande from outside by
up to about 10 km, so the edge of Ciudad Juárez, Nuevo Laredo and Matamoros is inside it; the US
extracts hold nothing there, so nothing is found or reached. Everything shared by US states is
in ``us_state.py``; sources and why: ``docs/DATA-SOURCES.md``.
"""

from __future__ import annotations

from ..address_points import AddressPoints
from ..sources import Source
from .us_state import UsState

STATE = UsState(
    timezone="America/Chicago",
    id="us-tx",
    name="Texas",
    fips="48",
    code="tx",
    # The state plus 30 miles, so a commute to Shreveport, Texarkana, Lake Charles, Las Cruces,
    # Hobbs, Lawton or Durant works (scripts/make_area.py 48). Its bounds are the region's bbox.
    area=[
        [-107.23, 31.64], [-107.15, 32.33], [-106.76, 32.56], [-103.72, 32.57], [-103.72, 36.56], [-103.46, 36.95],
        [-99.94, 37.06], [-99.54, 36.91], [-99.35, 36.62], [-99.34, 35.02], [-98.68, 34.73], [-97.95, 34.7],
        [-97.31, 34.48], [-95.04, 34.51], [-93.57, 33.95], [-93.39, 33.63], [-93.39, 32.25], [-92.87, 30.99],
        [-93.32, 29.35], [-94.22, 29.0], [-96.47, 27.6], [-96.76, 27.06], [-96.58, 25.73], [-96.88, 25.44],
        [-97.53, 25.24], [-97.31, 25.71], [-99.21, 26.33], [-99.67, 27.49], [-100.41, 28.19], [-100.92, 29.14],
        [-101.51, 29.62], [-102.58, 29.6], [-102.77, 29.12], [-103.06, 28.85], [-103.34, 28.84], [-104.61, 29.53],
        [-105.1, 30.55], [-106.47, 31.6],
    ],
    default_view={"center": [-99.3, 31.3], "zoom": 5.3},
    # the ring reaches these states (km² of each within the 30 miles: OK 51,695, NM 43,135,
    # LA 19,141, AR 6,904; Kansas only by the simplified ring's overreach, so no extract)
    extracts=["texas", "oklahoma", "new-mexico", "louisiana", "arkansas"],
    # z13 for the box is 344 MB (dry run, 2026-12-04), under the 500 MB a file may be
    basemap_max_zoom=13,
    # StratMap Address Points (TxGIO, the Texas Geographic Information Office), 2026 edition: the
    # 9-1-1 districts' points gathered by the state, 12.1M in all 254 counties, NENA field names,
    # CC0 (TxGIO DataHub). Nueces County holds only Port Aransas and Robstown (Corpus Christi is
    # missing) and Gregg only half of Longview: OSM and the Census ranges cover them. Its server
    # refuses scripted downloads, so it is fetched once in a browser (``manual``). Two counties
    # are held out of the index for the search corpus (app/corpus/search/README.md): McLennan
    # (Waco, a city and Baylor) and Milam (rural).
    address_points=AddressPoints(
        source=Source(
            key="us/stratmap-2026-address-points_48_ap.zip",
            url="https://data.geographic.texas.gov/be6d5f05-2f5f-4bb6-9717-1165de96e6cb/resources/"
                "stratmap-2026-address-points_48_ap.zip",
            licence="CC0 1.0 (TxGIO DataHub)",
            attribution="StratMap Address Points 2026, Texas Geographic Information Office (TxGIO); Texas 9-1-1 districts",
            manual="TxGIO's download server refuses scripted requests. Open the URL in a browser "
                   "(or data.geographic.texas.gov, search \"address points\", the 2026 statewide zip, 331 MB).",
        ),
        schema="nena",
        gdb="stratmap-2026-address-points_48.gdb",
        layer="stratmap_2026_address_points_48",
        hold_out={"County": frozenset({"MCLENNAN", "MILAM"})},
    ),
    address_points_credit={"text": "Address points: StratMap Address Points, TxGIO (Texas's 9-1-1 districts)",
                           "url": "https://geographic.texas.gov/stratmap/address-points.html"},
)

REGION = STATE.region
ADDRESS_POINTS = STATE.address_points
build_zones, build_roads, build_walkability, build_geocode, build_basemap, build_manifest = STATE.steps()
build_transit = STATE.build_transit
