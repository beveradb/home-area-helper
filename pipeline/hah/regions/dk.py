"""Denmark: the whole country, Bornholm and Christiansø included, as one region (2026-12-08).
Greenland and the Faroe Islands are not part of it.

Sources and why: ``docs/DATA-SOURCES.md`` ("Denmark") and the research,
``docs/research/2026-12-08-countries/dk.md``; the data: ``docs/DATA.md`` "Denmark". Decisions
marked (lead) were made by the lead session on 2026-12-08 for the owner to check.

- Neighbourhoods (lead): Denmark publishes no deprivation index, and nothing on income below the
  98 municipalities. homearea.info's own index of unemployment and education per parish (sogn,
  about 2,100) from Statistics Denmark's StatBank (``zones/dk.py``; CC BY 4.0), on DAGI's parish
  boundaries from Datafordeleren (needs ``DATAFORDELER_API_KEY``). Called "Work and education":
  there is no income in it.
- Area: the country plus 25 km, as a ring (``scripts/make_country_area.py DNK --home
  7.9,54.5,15.3,57.8``): the rectangle holds half of Skåne and Schleswig-Holstein. The ring keeps
  the Øresund's Swedish shore (Malmö, Helsingborg) and the border strip, without a neighbourhood
  figure.
- Roads, places, walkability: Geofabrik's Denmark extract (no Greenland, no Faroes). Danish
  limits (drive profile ``dk``): 50 in built-up areas, 80 outside, 130 on motorways (110 where
  signed); OSM's ``DK:urban``, ``DK:rural`` and ``DK:motorway``.
- Places are written with their municipality (OSM level 7, "Aarhus Kommune"), regions (level 4)
  above them, and the country at level 2 for ``home``.
- Addresses (lead): DAR, the national register (CC BY 4.0), through ``scripts/make_dar_csv.py``
  (Datafordeleren's Husnummer and Adressepunkt, joined; needs the key). OpenStreetMap carries the
  same addresses (a bot copies the register daily), so this mainly gives the search corpus an
  official answer key. Two postcode areas are held out of the index: 6760 Ribe (an old town and
  the marsh round it, Esbjerg Kommune) and 7800 Skive (a market town and farmland, in Salling).
- Postcodes: four digits before the post town ("8000 Aarhus C"), each at the middle of its
  addresses in DAR.
- Timetables: Rejseplanen's national GTFS (every Danish operator: DSB, the metro, Movia,
  Midttrafik, FynBus, NT, Sydtrafik, BAT, the light rails, ferries; CC BY 4.0, "Retningslinjer
  for Labs"). The Mobility Database's only active Danish feed is the same file. FlixBus
  publishes no feed for Denmark of its own.
- Homes (lead): on the map, the listings service: Boligsiden's search for sale (it takes the
  drawn area as a polygon) and BoligPortal to rent (listings/hah_listings/adapters/). No link
  template is verified yet (EDC's polygon link needs one check by hand in a browser).
"""

from __future__ import annotations

from ..address_points import AddressPoints
from ..sources import ManualDownloadRequired, Source, cache_dir
from ..transit import Feed
from ..zones import dk as zones_dk
from .country import (
    OSM_ATTRIBUTION,
    PROTOMAPS_ATTRIBUTION,
    WALKABILITY_ATTRIBUTION,
    Country,
    PostcodeFormat,
    geofabrik,
    register_postcodes,
)

# Denmark plus 25 km (46 corners; make_country_area.py DNK --home 7.9,54.5,15.3,57.8). Its bounds,
# [7.66, 54.3, 15.59, 58.02], are the region's box.
AREA = [
    [7.66, 55.59], [7.72, 55.78], [7.66, 56.08], [7.68, 56.61], [7.84, 56.93], [8.08, 57.16],
    [8.4, 57.36], [9.19, 57.5], [9.74, 57.82], [10.62, 58.02], [10.98, 57.92], [11.25, 57.66],
    [11.58, 57.47], [11.71, 57.13], [12.05, 56.85], [12.24, 56.54], [13.0, 56.18], [13.06, 56.08],
    [13.07, 55.81], [13.28, 55.59], [13.58, 55.47], [13.93, 55.42], [14.3, 55.45], [14.68, 55.56],
    [14.91, 55.55], [15.45, 55.32], [15.59, 55.14], [15.47, 54.86], [15.31, 54.77], [15.11, 54.73],
    [14.61, 54.81], [14.02, 55.05], [13.66, 55.08], [13.4, 55.05], [13.09, 54.94], [12.85, 54.76],
    [12.55, 54.63], [12.24, 54.36], [11.93, 54.3], [10.11, 54.58], [9.22, 54.54], [8.48, 54.65],
    [8.32, 54.73], [8.09, 54.94], [7.95, 55.22], [7.68, 55.46],
]
BBOX = [7.66, 54.3, 15.59, 58.02]

OSM_DK = geofabrik("europe/denmark")

REJSEPLANEN = Source(
    key="transit/dk/rejseplanen.zip",
    url="https://www.rejseplanen.info/labs/GTFS.zip",
    licence="CC BY 4.0",
    attribution="Rejseplanen, national GTFS (timetables of every Danish operator)",
)
#: the Mobility Database's copy of the same file (mdb-1292, the same size on 2026-12-08)
REJSEPLANEN_MIRROR = "https://files.mobilitydatabase.org/mdb-1292/latest.zip"

# Made by scripts/make_dar_csv.py from DAR's Husnummer and Adressepunkt (never downloaded as it
# is: the URL is the register's page). Columns: NUMBER, STREET, CITY, POSTCODE, LON, LAT.
DAR = Source(
    key="dk/dar-addresses.csv",
    url="https://datafordeler.dk/dataoversigt/danmarks-adresseregister-dar/",
    licence="CC BY 4.0 (free basic data; credit Danmarks Meteorologiske Institut, Kort og Grunddata)",
    attribution="Danmarks Adresseregister (DAR), Danmarks Meteorologiske Institut, Kort og Grunddata",
    manual="Run from pipeline/: direnv exec ~/Projects/beveradb uv run python scripts/make_dar_csv.py",
)
#: held out of the index for the search corpus, by postcode: Ribe and Skive
HOLD_OUT = frozenset({"6760", "7800"})
ADDRESS_POINTS = AddressPoints(
    source=DAR, schema="csv", hold_out={"POSTCODE": HOLD_OUT},
    columns={"street": "STREET", "number": "NUMBER", "city": "CITY", "postcode": "POSTCODE", "lon": "LON", "lat": "LAT"})


def postcodes():
    """``(postcode, lon, lat)`` for every address in DAR, the held-out postcodes' too."""
    path = cache_dir() / DAR.key
    if not path.exists() or path.stat().st_size == 0:
        raise ManualDownloadRequired(f"{path} is missing.\n{DAR.manual}")
    return register_postcodes(ADDRESS_POINTS, BBOX)


def feeds() -> list[Feed]:
    """Rejseplanen's national feed: every operator in one file (53 MB; its stops reach Greenland
    and Germany, and the step keeps those in the box)."""
    return [Feed("rejseplanen", REJSEPLANEN)]


ATTRIBUTION = [
    OSM_ATTRIBUTION,
    PROTOMAPS_ATTRIBUTION,
    {"text": "Work and education: homearea.info's own index from Statistics Denmark's parish figures (StatBank tables "
             "KMSTA005 and KMST007A; source: Statistics Denmark, own calculations). Statistics Denmark doesn't endorse "
             "this site.", "url": zones_dk.LICENCE_PAGE},
    {"text": "Parish boundaries and addresses: Danmarks Meteorologiske Institut, Kort og Grunddata (DAGI, DAR; CC BY 4.0), "
             "via Datafordeleren", "url": "https://datafordeler.dk/"},
    {"text": "Timetables: Rejseplanen (CC BY 4.0)", "url": "https://labs.rejseplanen.dk/", "feeds": ["rejseplanen"]},
    WALKABILITY_ATTRIBUTION,
]

COUNTRY = Country(
    id="dk",
    name="Denmark",
    bbox=BBOX,
    area=AREA,
    default_view={"center": [10.5, 56.0], "zoom": 6.3},
    osm=[OSM_DK],
    profile="dk",
    # 2: Danmark (the home area); 4: regioner (5); 7: kommuner (98)
    admin_levels=(2, 4, 7),
    show_level=7,
    home="Danmark",
    zones=zones_dk.build_zones,
    attribution=ATTRIBUTION,
    units="metric",
    locale="en-GB",
    postcode=PostcodeFormat(pattern=r"\d{4}", shard=2, position="before-town"),
    postcodes=postcodes,
    language="da",
    country_names=("Denmark", "Danmark", "DK"),
    address_points=ADDRESS_POINTS,
    feeds=feeds,
    holidays="DK",
    timezone="Europe/Copenhagen",
    mode_labels={"train": "Train, metro & light rail"},
    portals=["boligsiden"],
    # BoligPortal takes a box in a link (checked 2026-12-08: 335 rentals for a box, as its map API gave)
    home_links=[{"name": "BoligPortal: homes to rent",
                 "url": "https://www.boligportal.dk/lejeboliger/?min_lat={south}&max_lat={north}&min_lng={west}&max_lng={east}",
                 "shape": "box"}],
    # homes on the map: the listings service asks Boligsiden (to buy, the drawn area as a polygon) and
    # BoligPortal (to rent). "boligsiden" is a placeholder id: the lead sets the region's source
    listings={"url": "https://listings.homearea.info", "channels": ["rent", "buy"], "source": "boligsiden"},
    basemap_max_zoom=13,
    # cut to Denmark's own land (Bornholm included): the ring holds Skåne and Schleswig-Holstein
    basemap_outline=("DNK", (7.9, 54.5, 15.3, 57.8)),
)
REGION = COUNTRY.region
build_zones, build_roads, build_walkability, build_geocode, build_basemap, build_transit, build_manifest = COUNTRY.steps()
