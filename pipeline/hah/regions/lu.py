"""Luxembourg: the whole country as one region (2026-12-08).

Sources and why: ``docs/DATA-SOURCES.md``; the data: ``docs/DATA.md`` "Luxembourg". Decisions
marked (lead) were made by the lead session on 2026-12-08 for the owner to check.

- Neighbourhoods (lead): our own economic-hardship index per commune (100 of them), from STATEC's
  open commune tables (median salary and unemployment rate, CC0), ranked among Luxembourg's
  communes (``zones/lu.py``). Nothing finer is open: Luxembourg City is one area of about
  130,000 people. The official 2017 socio-economic index is not used (single-parent households
  are one of its ingredients, and its values aren't published as data).
- Box (lead): the country and about 10 km round it. People commute in from Trier, Arlon and
  Thionville, and the national timetable reaches them; the neighbourhood measure, the addresses
  and the postcodes stop at the border. Roads and places come from Geofabrik's Luxembourg extract
  alone, which ends a little past the border.
- Roads: drive profile ``lu`` (``roads/profiles.py``; untuned): where no limit is tagged,
  motorways 130, trunk roads 100, primary to tertiary 80 to 60, minor roads 50, residential
  streets 40. Luxembourg's general limits are 50 in built-up areas, 90 on open roads and 130 on motorways (110 in the wet).
- Admin areas: the country (2, so that places over the border rank after those at home), cantons
  (6) and communes (8); the commune is shown ("Kirchberg, Luxembourg", "Belval, Sanem"). The
  country's own ``name`` in OpenStreetMap is Luxembourgish: "Lëtzebuerg".
- Addresses (lead): the national register, BD-Adresses (Administration du cadastre et de la
  topographie, CC0): one CSV with WGS84 coordinates, read as published (the ``csv`` schema). Two
  communes are held out of the index for the search corpus, by LAU2 code: Ettelbruck (0605, a
  northern town, 2,421 addresses) and Wincrange (0502, rural, 27 villages in the Éislek with
  Luxembourgish street names, 1,953 addresses).
- Postcodes (lead): four digits, written before the town with the country's letter ("L-1468
  Luxembourg"); the register has the digits alone, and so does the index. Each code is at the
  middle of its addresses in the register (4,201 codes, most of them one street). The pattern is
  the four digits: the app does not yet read the code out of "L-1468" (see the report).
- Language (lead): "fr". The number comes first ("13, rue Erasme") and 61% of the register's
  street names (76% of its addresses) start with a French kind of street. The rest are
  Luxembourgish: a preposition and a field name ("Um Bierg", "Op der Heed", "An der Gaass") or
  one word ("Haaptstrooss", "Duerfstrooss", "Millewee"), which no language entry covers yet.
- Timetables (lead): one national feed (Administration des transports publics, CC BY): CFL's
  trains, Luxtram, the RGTR's national buses, the capital's AVL buses and TICE in the south, and
  the cross-border lines. Its file name changes every week, so the current one is found through
  data.public.lu's API (``gtfs_source``). Public transport is free in Luxembourg: nothing here
  depends on fares. FlixBus publishes no Luxembourg feed (``gtfs_generic_lu.zip`` answers 403).
- Homes (lead): athome.lu takes the drawn area in a link (``geopolygon``, JSON, latitude first):
  the app's builder is the lead session's. A ring of 100 points returned homes inside it; rings
  of 200 and 300 points returned none (2026-12-08), so the builder should keep to about 100.
  No listings on the map yet.
"""

from __future__ import annotations

import json

import requests

from ..address_points import AddressPoints
from ..sources import USER_AGENT, Source, cache_dir
from ..transit import Feed
from ..zones import lu as zones_lu
from .country import (OSM_ATTRIBUTION, PROTOMAPS_ATTRIBUTION, WALKABILITY_ATTRIBUTION, Country, PostcodeFormat, geofabrik,
                      register_postcodes)

# The country: 5.736° to 6.531° E, 49.448° to 50.183° N (ACT's outline), and about 10 km more.
# Arlon, Trier's centre and Thionville's northern edge are inside.
BBOX = [5.59, 49.36, 6.67, 50.27]

OSM_LU = geofabrik("europe/luxembourg")

# The portal's permalink: it redirects to the newest weekly file. Semicolons, UTF-8 with a BOM:
# rue;numero;localite;code_postal;id_caclr_rue;id_caclr_bat;lat_wgs84;lon_wgs84;coord_est_luref;
# coord_nord_luref;id_geoportail;commune;lau2
ADDRESSES = Source(
    key="lu/addresses.csv",
    url="https://data.public.lu/fr/datasets/r/5cadc5b8-6a7d-4283-87bc-f9e58dd771f7",
    licence="CC0",
    attribution="Administration du cadastre et de la topographie, Adresses géoréférencées (BD-Adresses)",
)
#: held out of the index for the search corpus, by LAU2 code: Ettelbruck and Wincrange
HOLD_OUT = frozenset({"0605", "0502"})
ADDRESS_POINTS = AddressPoints(
    source=ADDRESSES, schema="csv", delimiter=";", hold_out={"lau2": HOLD_OUT},
    # the locality (542 villages and towns), not the commune: it is what an address is written with
    columns={"street": "rue", "number": "numero", "city": "localite", "postcode": "code_postal", "lon": "lon_wgs84", "lat": "lat_wgs84"})


def postcodes():
    """``(postcode, lon, lat)`` for every address in the register, the held-out communes' too. Each
    is filed twice, as "1468" and as "L1468": people write "L-1468", and a typed code is looked up
    by its letters and digits."""
    for code, lon, lat in register_postcodes(ADDRESS_POINTS, BBOX):
        yield code, lon, lat
        yield f"L{code}", lon, lat


GTFS_DATASET = "https://data.public.lu/api/1/datasets/horaires-et-arrets-des-transport-publics-gtfs/"
GTFS_KEY = "transit/lu/lu-gtfs.zip"
GTFS_LICENCE = "CC BY (as catalogued on data.public.lu)"
GTFS_ATTRIBUTION = "Administration des transports publics, Horaires et arrêts des transports publics (GTFS)"


def newest_gtfs(dataset: dict) -> dict:
    """The dataset's newest timetable file: every weekly file is kept as a resource
    (``gtfs-20261202-20270702.zip``), so the one modified last is the current one."""
    files = [r for r in dataset.get("resources", [])
             if (r.get("format") or "").lower() == "zip" and (r.get("title") or "").lower().startswith("gtfs") and r.get("url")]
    if not files:
        raise RuntimeError("data.public.lu: no GTFS zip among the dataset's resources")
    return max(files, key=lambda r: r.get("last_modified") or r.get("created_at") or "")


def gtfs_source(session: requests.Session | None = None) -> Source:
    """The national feed as a ``Source``. Its URL changes every week, so it is looked up through
    the portal's API, unless the file is already in the cache (delete ``transit/lu/lu-gtfs.zip``
    for a newer one). What was resolved is noted beside it (``lu-gtfs.json``)."""
    dest = cache_dir() / GTFS_KEY
    if dest.exists() and dest.stat().st_size > 0:
        return Source(key=GTFS_KEY, url=GTFS_DATASET, licence=GTFS_LICENCE, attribution=GTFS_ATTRIBUTION)
    r = (session or requests.Session()).get(GTFS_DATASET, headers={"User-Agent": USER_AGENT}, timeout=120)
    r.raise_for_status()
    newest = newest_gtfs(r.json())
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.with_suffix(".json").write_text(json.dumps({k: newest.get(k) for k in ("title", "url", "last_modified", "filesize")}, indent=1))
    return Source(key=GTFS_KEY, url=newest["url"], licence=GTFS_LICENCE, attribution=GTFS_ATTRIBUTION)


def feeds() -> list[Feed]:
    """One national feed: trains, tram and every bus network. The Mobility Database's two entries
    for Luxembourg are stale copies of it (both inactive), so its catalogue isn't read."""
    return [Feed("lu-gtfs", gtfs_source())]


ATTRIBUTION = [
    OSM_ATTRIBUTION,
    PROTOMAPS_ATTRIBUTION,
    {"text": "Economic hardship, salaries and employment: homearea.info's own figures from STATEC's tables of monthly "
             "salaries and of employment and unemployment by municipality (CC0). homearea.info ranks the communes; STATEC "
             "doesn't endorse this site.",
     "url": "https://lustat.statec.lu"},
    {"text": "Commune boundaries: Administration du cadastre et de la topographie, Limites administratives du "
             "Grand-Duché de Luxembourg (CC0)",
     "url": "https://data.public.lu/fr/datasets/limites-administratives-du-grand-duche-de-luxembourg/"},
    {"text": "Addresses and postcodes: Administration du cadastre et de la topographie, BD-Adresses (CC0)",
     "url": "https://data.public.lu/fr/datasets/adresses-georeferencees-bd-adresses/"},
    {"text": "Timetables: Administration des transports publics, Luxembourg (CC BY)",
     "url": "https://data.public.lu/fr/datasets/horaires-et-arrets-des-transport-publics-gtfs/", "feeds": ["lu-gtfs"]},
    WALKABILITY_ATTRIBUTION,
]

COUNTRY = Country(
    id="lu",
    name="Luxembourg",
    bbox=BBOX,
    default_view={"center": [6.13, 49.77], "zoom": 9},
    osm=[OSM_LU],
    profile="lu",
    # 2: the country; 6: the 12 cantons; 8: the 100 communes
    admin_levels=(2, 6, 8),
    show_level=8,
    home="Lëtzebuerg",
    zones=zones_lu.build_zones,
    attribution=ATTRIBUTION,
    units="metric",
    locale="en-GB",
    postcode=PostcodeFormat(pattern=r"(?:L[-\s]?)?\d{4}", shard=2, position="before-town"),
    postcodes=postcodes,
    language="fr",
    # not "Luxembourg" itself: the capital has the country's name, and "…, Luxembourg" at the end of
    # an address is the city
    country_names=("Grand Duchy of Luxembourg", "Grand-Duché de Luxembourg", "LU"),
    address_points=ADDRESS_POINTS,
    feeds=feeds,
    holidays="LU",
    timezone="Europe/Luxembourg",
    mode_labels={"train": "Train & tram"},
    portals=["athome"],
    home_links=[],
    listings=None,
    basemap_max_zoom=14,
)
REGION = COUNTRY.region
build_zones, build_roads, build_walkability, build_geocode, build_basemap, build_transit, build_manifest = COUNTRY.steps()
