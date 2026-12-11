"""Germany: the whole country as one region (2026-12-08), built in the cloud (``hah cloud``).

Sources and why: ``docs/DATA-SOURCES.md`` ("Germany") and the research,
``docs/research/2026-12-08-countries/de.md``; the data: ``docs/DATA.md`` "Germany".

- Neighbourhoods (Andrew, 2026-12-08: use the published index): the Robert Koch Institute's
  GISD 2023 per municipality, its deciles as published, turned round (``zones/de.py``; CC BY 4.0),
  on BKG's VG250-EW 2023 municipalities. One value per municipality: cities are flat, and the
  filter's help says so.
- Area: the country plus 20 km, as a ring (``scripts/make_country_area.py DEU --home
  5.5,47,15.5,55.2 --km 20``). Geofabrik's Germany extract has nothing beyond the border anyway;
  the ring keeps search and the map to the country.
- Roads, places, walkability: Geofabrik's Germany extract (4.6 GB). Drive profile ``de``: 50 in
  built-up areas, 100 outside, motorways 130 (no general limit; ``maxspeed=none`` read as 130).
- Places are written with their Land (OSM level 4: "Frankfurt am Main, Hessen"); Kreise (6) and
  Gemeinden (8) are read for search; the country at level 2 for ``home``.
- Addresses: the official house coordinates of the fifteen Länder that publish them openly
  (``scripts/make_de_csv.py``, from OpenAddresses' processed copies of each Land's file); Bavaria
  publishes none, so its addresses are OpenStreetMap's alone. Two areas are held out of the index
  for the search corpus: the town of Quedlinburg (Sachsen-Anhalt, whose file has no postcodes: held
  out by its name) and postcode 24937, the centre of Flensburg (Schleswig-Holstein).
- Postcodes: five digits before the town ("10115 Berlin"), each at the middle of its addresses
  where the Land's file carries postcodes; GeoNames' points (CC BY 4.0) for the codes it doesn't
  (North Rhine-Westphalia, Hesse and Bavaria publish no postcodes with their coordinates).
- Timetables: gtfs.de's free national feed (every operator in DELFI's national timetable, CC BY
  4.0; no shapes; valid about a month from each daily rebuild), and FlixBus's European feed as
  coaches. **Set ``HAH_TRANSIT_DATE`` when building transit in December:** the step's own choice
  skips the weeks around Christmas and New Year, which leaves no Tuesday inside the feed's month,
  and it then picks one after the feed ends (0 connections; 2026-12-09). The published build
  (2026-12-09) was made with ``HAH_TRANSIT_DATE=2026-12-15``: nothing in this file pins the day,
  so a rebuild without it reads another one.
- Homes: ImmoScout24, on the map and in links that carry the drawn area (``PORTALS`` below).
"""

from __future__ import annotations

from collections.abc import Iterator

from ..address_points import AddressPoints
from ..sources import ManualDownloadRequired, Source, cache_dir, fetch
from ..transit import Feed
from ..zones import de as zones_de
from .country import (
    GEONAMES_ATTRIBUTION,
    OSM_ATTRIBUTION,
    PROTOMAPS_ATTRIBUTION,
    WALKABILITY_ATTRIBUTION,
    Country,
    PostcodeFormat,
    flix,
    geofabrik,
    geonames_postcodes,
    read_geonames_postcodes,
    register_postcodes,
)

# Germany plus 20 km (45 corners; make_country_area.py DEU --home 5.5,47,15.5,55.2 --km 20). Its
# bounds, [5.47, 46.99, 15.43, 55.35], are the region's box.
AREA = [
    [5.47, 51.0], [5.65, 51.42], [5.56, 51.91], [6.18, 52.3], [6.29, 52.73], [6.58, 53.03],
    [6.28, 53.51], [6.29, 53.72], [7.39, 54.16], [7.83, 54.6], [8.03, 55.19], [8.39, 55.35],
    [11.73, 54.68], [13.38, 54.97], [13.92, 54.8], [14.6, 54.03], [14.86, 53.26], [14.79, 52.96],
    [15.04, 52.62], [15.11, 51.83], [15.43, 51.24], [15.01, 50.59], [13.8, 50.42], [12.99, 50.0],
    [13.07, 49.62], [13.99, 49.06], [14.19, 48.8], [14.08, 48.41], [13.44, 47.97], [13.46, 47.63],
    [13.3, 47.29], [13.0, 47.18], [12.0, 47.32], [10.18, 46.99], [9.09, 47.36], [7.65, 47.26],
    [7.28, 47.43], [7.24, 47.23], [7.06, 47.27], [7.29, 48.56], [7.05, 48.78], [6.47, 48.94],
    [6.01, 49.32], [5.72, 49.98], [5.77, 50.42],
]
BBOX = [5.47, 46.99, 15.43, 55.35]

OSM_DE = geofabrik("europe/germany")

# Made by scripts/make_de_csv.py on the builder (the URL is OpenAddresses' German sources: never
# downloaded as it is). Columns: NUMBER, STREET, CITY, POSTCODE, LON, LAT, LAND.
HAUSKOORDINATEN = Source(
    key="de/de-addresses.csv",
    url="https://batch.openaddresses.io/data#source=de",
    licence="the Länder's own: dl-de/zero-2-0, dl-de/by-2-0 or CC BY 4.0 (docs/DATA-SOURCES.md, Germany)",
    attribution="Amtliche Hauskoordinaten of 15 Länder (ALKIS), via OpenAddresses",
    manual="Run from pipeline/ on the builder: hah cloud run -- \"uv run python scripts/make_de_csv.py && uv run hah build de\"",
)
#: held out of the index for the search corpus: Quedlinburg by name (Sachsen-Anhalt's file has no
#: postcodes) and central Flensburg by postcode
HOLD_OUT = {"CITY": frozenset({"QUEDLINBURG"}), "POSTCODE": frozenset({"24937"})}
ADDRESS_POINTS = AddressPoints(
    source=HAUSKOORDINATEN, schema="csv", hold_out=HOLD_OUT,
    columns={"street": "STREET", "number": "NUMBER", "city": "CITY", "postcode": "POSTCODE", "lon": "LON", "lat": "LAT"})

GEONAMES_DE = geonames_postcodes("DE")


def postcodes() -> Iterator[tuple[str, float, float]]:
    """``(postcode, lon, lat)``: every address in the Länder files that carry postcodes (the
    held-out ones too), then GeoNames' points for the codes none of them has."""
    path = cache_dir() / HAUSKOORDINATEN.key
    if not path.exists() or path.stat().st_size == 0:
        raise ManualDownloadRequired(f"{path} is missing.\n{HAUSKOORDINATEN.manual}")
    seen: set[str] = set()
    for code, lon, lat in register_postcodes(ADDRESS_POINTS, BBOX):
        seen.add(code)
        yield code, lon, lat
    for code, lon, lat in read_geonames_postcodes(fetch(GEONAMES_DE), BBOX):
        if code not in seen:
            yield code, lon, lat


GTFS_DE = Source(
    key="transit/de/gtfs-de-free.zip",
    url="https://download.gtfs.de/germany/free/latest.zip",
    licence="CC BY 4.0 (gtfs.de/en/feeds/de_full/; data from DELFI e.V.)",
    attribution="gtfs.de, Germany's national timetable (DELFI e.V.)",
)
FLIX_EU = flix("eu")


def feeds() -> list[Feed]:
    """gtfs.de's national feed (rail, U-Bahn, trams, buses, ferries: 546 agencies) and FlixBus."""
    return [Feed("gtfs-de", GTFS_DE), Feed("flix-eu", FLIX_EU, coach=True)]


# Homes (docs/DATA-SOURCES.md, "Germany"). ImmoScout24, the market leader, takes the drawn area in
# a link (a base64 Google polyline: engine/src/portals.ts, checked live 2026-12-08) and, through its
# app's API, on our map (listings/hah_listings/adapters/immoscout.py: rent and buy). Its radius
# links are the rough fallback (checked with immobilie-kaufen and 2.3 km).
PORTALS = ["immoscout"]
HOME_LINKS = [
    {"name": "ImmoScout24: homes to rent",
     "url": "https://www.immobilienscout24.de/Suche/radius/immobilie-mieten?centerofsearchaddress=;;;;;&geocoordinates={lat};{lon};{km}",
     "shape": "circle"},
    {"name": "ImmoScout24: homes for sale",
     "url": "https://www.immobilienscout24.de/Suche/radius/immobilie-kaufen?centerofsearchaddress=;;;;;&geocoordinates={lat};{lon};{km}",
     "shape": "circle"},
]
LISTINGS = {"url": "https://listings.homearea.info", "channels": ["rent", "buy"], "source": "immoscout"}

ATTRIBUTION = [
    OSM_ATTRIBUTION,
    PROTOMAPS_ATTRIBUTION,
    {"text": "Deprivation: German Index of Socioeconomic Deprivation (GISD), Robert Koch-Institut (CC BY 4.0)",
     "url": zones_de.GISD_REPO},
    {"text": "Municipal boundaries: © GeoBasis-DE / BKG (2023), dl-de/by-2-0", "url": "https://gdz.bkg.bund.de"},
    {"text": "Addresses: the Länder's official house coordinates (Berlin, Brandenburg, Baden-Württemberg, Bremen, "
             "Hessen, Hamburg, Mecklenburg-Vorpommern, Niedersachsen, Nordrhein-Westfalen, Rheinland-Pfalz, "
             "Schleswig-Holstein, Saarland, Sachsen, Sachsen-Anhalt, Thüringen), via OpenAddresses",
     "url": "https://openaddresses.io"},
    GEONAMES_ATTRIBUTION,
    {"text": "Timetables: gtfs.de, data from DELFI e.V. (CC BY 4.0); FlixBus", "url": "https://gtfs.de",
     "feeds": ["gtfs-de", "flix-eu"]},
    WALKABILITY_ATTRIBUTION,
]

COUNTRY = Country(
    id="de",
    name="Germany",
    bbox=BBOX,
    area=AREA,
    default_view={"center": [10.4, 51.2], "zoom": 5.6},
    osm=[OSM_DE],
    profile="de",
    # 2: Deutschland (the home area); 4: Länder, written after a place; 6: Kreise; 8: Gemeinden
    admin_levels=(2, 4, 6, 8),
    show_level=4,
    home="Deutschland",
    zones=zones_de.build_zones,
    attribution=ATTRIBUTION,
    units="metric",
    locale="en-GB",
    postcode=PostcodeFormat(pattern=r"\d{5}", shard=2, position="before-town"),
    postcodes=postcodes,
    language="de",
    country_names=("Germany", "Deutschland", "DE", "BRD"),
    address_points=ADDRESS_POINTS,
    feeds=feeds,
    holidays="DE",
    timezone="Europe/Berlin",
    mode_labels={"train": "Train, metro & tram"},
    portals=PORTALS,
    home_links=HOME_LINKS,
    listings=LISTINGS,
    # cut to Germany's own land, in two files by zoom (dry runs, 2026-12-08, Protomaps 20261207):
    # to z11 283 MB, z12 369 MB; z13 alone would be 675 MB, over the 500 MB a file may be
    basemap_max_zoom=12,
    basemap_outline=("DEU", (5.5, 47.0, 15.5, 55.2)),
    basemap_bands=(12,),
)
REGION = COUNTRY.region
build_zones, build_roads, build_walkability, build_geocode, build_basemap, build_transit, build_manifest = COUNTRY.steps()
