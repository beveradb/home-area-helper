"""Iceland: the whole country as one region (2026-12-08).

The region's id is ``isl``, not ``is``: ``is`` is a Python keyword, so a module of that name
could not be imported by name (``from hah.regions import is``).

Sources and why: ``docs/DATA-SOURCES.md``; the data: ``docs/DATA.md`` "Iceland". Decisions marked
(lead) were made by the lead session on 2026-12-08 for the owner to check.

- Neighbourhoods (lead): homearea.info's own index of economic hardship from Statistics
  Iceland's 2021 census (income, unemployment, education; CC BY 4.0) for its 205 small areas,
  "smásvæði" (``zones/isl.py``). Iceland publishes no index of deprivation. Age, sex, origin and
  citizenship, family and household type are left out; so is tenure (the reasons are in
  ``zones/isl.py``).
- Box (lead): the island and its near islands, Vestmannaeyjar in the south and Grímsey on the
  Arctic Circle. The register's addresses span 24.53° to 13.51° W and 63.32° to 66.56° N.
- Roads, places, walkability: Geofabrik's Iceland extract (65 MB). Drive profile ``is``
  (``roads/profiles.py``; untuned): where no limit is tagged, trunk roads 90, primary 85,
  secondary 75, tertiary 65, minor roads 55, residential streets 40. Iceland's general limits (Umferðarlög 77/2019,
  arts. 37-38): 50 km/h in built-up areas, 90 on paved roads outside them, 80 on gravel; there
  are no motorways, in law or in the data. Many residential streets are signed 30.
- Admin areas: the country (2, "Ísland", so that nothing outside ranks first), the eight regions
  (5, landshlutar) and the 61 municipalities (6, sveitarfélög); the municipality is shown. A
  municipality's name is often not the town's (Selfoss is in "Sveitarfélagið Árborg", Akureyri in
  "Akureyrarbær"); the address register's rows carry the postal town instead.
- Addresses (lead): the national register, Staðfangaskrá (HMS; the government's open licence),
  through ``scripts/make_isl_addresses_csv.py``: one row for each form of a street's name, the
  nominative ("Laugavegur 26") and the dative an address is written in ("Laugavegi 26"), and
  the postal town from Byggðastofnun's postcode table. Two municipalities are held out of the
  index for the search corpus, by their number (``SVFNR``): Akranes (3000, a town of about
  8,000 across the bay from Reykjavík) and Dalabyggð (3811, rural: Búðardalur and the farms
  round it, in the west).
- Postcodes (lead): three digits, written before the town ("101 Reykjavík"), each at the middle
  of its addresses in the register.
- Language (lead): none yet. ``LANGUAGES`` (``app/src/geocode.ts``) has no Icelandic entry, so
  addresses are read the English way for now; the report says what an ``is`` entry needs.
- Timetables (lead): Strætó's GTFS, which carries the capital's buses, the country buses it runs
  for the Road Administration, and the town buses of Akureyri and Reykjanesbær. Buses only:
  Iceland has no railway. Ferries, the Westfjords' and Vestmannaeyjar's own buses and airport
  coaches are in no feed.
- Homes (lead): to rent, Igloo (myigloo.is) takes a box in a link (tested 2026-12-08: the box
  round Akureyri returned 13 homes, all inside it). To buy, no site takes a box or a point
  (fasteignir.visir.is takes a list of postcodes; mbl.is refuses scripts), so buying has only the
  apology for now. No listings on the map yet: Igloo's own keyless JSON search
  (``rent-api.myigloo.is/api/listings/`` with the same four box parameters) is the adapter to
  write.
"""

from __future__ import annotations

from ..address_points import AddressPoints
from ..sources import ManualDownloadRequired, Source, cache_dir
from ..transit import Feed
from ..zones import isl as zones_isl
from .country import (OSM_ATTRIBUTION, PROTOMAPS_ATTRIBUTION, WALKABILITY_ATTRIBUTION, Country, PostcodeFormat, geofabrik,
                      register_postcodes)

# Bjargtangar 24.53° W, Gerpir 13.50° W, Surtsey 63.30° N, Grímsey 66.56° N, and a little more
BBOX = [-24.7, 63.2, -13.3, 66.7]

OSM_ISL = geofabrik("europe/iceland")

GTFS_STRAETO = Source(
    key="transit/isl/straeto.zip",
    url="https://opendata.straeto.is/data/gtfs/gtfs.zip",
    licence="Strætó's open data licence (straeto.is/en/open-data; modelled on the UK Open Government Licence): "
            "free, perpetual, any use, commercial too; credit the source",
    attribution="Strætó bs. timetables (with the buses of Akureyri and Reykjanesbær)",
)

# Made by scripts/make_isl_addresses_csv.py from HMS's register (never downloaded as it is: the
# URL is the catalogue's record of it). Columns: NUMBER, STREET, CITY, POSTCODE, LON, LAT, SVFNR, FORM.
STADFANGASKRA = Source(
    key="isl/stadfangaskra.csv",
    url="https://gatt.lmi.is/geonetwork/srv/api/records/%7BA879D973-CA98-49D7-AA50-7BC35047E461%7D",
    licence="Icelandic government open licence for public-sector information (modelled on the UK Open Government "
            "Licence v3): free, perpetual, any use; state the source",
    attribution="Byggir á upplýsingum frá HMS (Staðfangaskrá)",
    manual="Run from pipeline/: uv run python scripts/make_isl_addresses_csv.py",
)
#: held out of the index for the search corpus, by municipality number: Akranes and Dalabyggð
HOLD_OUT = frozenset({"3000", "3811"})
ADDRESS_POINTS = AddressPoints(
    source=STADFANGASKRA, schema="csv", hold_out={"SVFNR": HOLD_OUT},
    columns={"street": "STREET", "number": "NUMBER", "city": "CITY", "postcode": "POSTCODE", "lon": "LON", "lat": "LAT"})


def postcodes():
    """``(postcode, lon, lat)`` for every address in the register, the held-out municipalities' too."""
    path = cache_dir() / STADFANGASKRA.key
    if not path.exists() or path.stat().st_size == 0:
        raise ManualDownloadRequired(f"{path} is missing.\n{STADFANGASKRA.manual}")
    return register_postcodes(ADDRESS_POINTS, BBOX)


def feeds() -> list[Feed]:
    """One feed. It is the Mobility Database's only Icelandic one, so its catalogue isn't read;
    FlixBus doesn't run here."""
    return [Feed("straeto", GTFS_STRAETO)]


ATTRIBUTION = [
    OSM_ATTRIBUTION,
    PROTOMAPS_ATTRIBUTION,
    {"text": "Economic hardship: homearea.info's own index from Statistics Iceland's 2021 census (income, unemployment "
             "and education by small area; CC BY 4.0). homearea.info combines and ranks the figures; Statistics Iceland "
             "doesn't endorse this site.",
     "url": "https://statice.is/publications/open-data-access"},
    {"text": "Neighbourhood boundaries: Statistics Iceland, Smásvæði 2021 (CC BY 4.0)",
     "url": "https://gatt.lmi.is/geonetwork/srv/api/records/26cf063e-51b3-459e-afd2-934b55250d48"},
    {"text": "Addresses and postcodes: byggir á upplýsingum frá HMS (Staðfangaskrá); postal towns: byggt á gögnum frá "
             "Byggðastofnun",
     "url": "https://gatt.lmi.is/geonetwork/srv/api/records/%7BA879D973-CA98-49D7-AA50-7BC35047E461%7D"},
    {"text": "Timetables: Strætó bs.", "url": "https://www.straeto.is/en/open-data", "feeds": ["straeto"]},
    WALKABILITY_ATTRIBUTION,
]

COUNTRY = Country(
    id="isl",
    name="Iceland",
    bbox=BBOX,
    default_view={"center": [-19.0, 64.95], "zoom": 6},
    osm=[OSM_ISL],
    profile="is",
    # 2: the country; 5: the eight regions; 6: the 61 municipalities
    admin_levels=(2, 5, 6),
    show_level=6,
    home="Ísland",
    zones=zones_isl.build_zones,
    attribution=ATTRIBUTION,
    units="metric",
    locale="en-GB",
    postcode=PostcodeFormat(pattern=r"\d{3}", shard=1, position="before-town"),
    postcodes=postcodes,
    language="is",
    country_names=("Iceland", "Ísland", "Island", "IS"),
    address_points=ADDRESS_POINTS,
    feeds=feeds,
    holidays="IS",
    timezone="Atlantic/Reykjavik",
    portals=[],
    home_links=[{"name": "Igloo: homes to rent",
                 "url": "https://myigloo.is/listings?sw_lat={south}&sw_lng={west}&ne_lat={north}&ne_lng={east}",
                 "shape": "box"}],
    listings=None,
    basemap_max_zoom=13,
)
REGION = COUNTRY.region
build_zones, build_roads, build_walkability, build_geocode, build_basemap, build_transit, build_manifest = COUNTRY.steps()
