"""Portugal: the mainland as one region (2026-12-09).

Sources and why: ``docs/DATA-SOURCES.md``; the data: ``docs/DATA.md`` "Portugal". Decisions marked
(session) were made by the session that added it, for the owner to check.

- Scope (session): the mainland. Madeira (two bus feeds of its own) and the Azores (nine islands,
  600 km out, another time zone, no timetables) would each be a region later: one region is one
  ring (``hah/area.py``), and a ring round all three would be mostly ocean. Spain left out its
  Canaries the same way.
- Area: the country plus 25 km, as a ring (``scripts/make_country_area.py PRT
  --home=-9.6,36.9,-6.1,42.2``): the Berlengas inside, and a strip of Galicia, Castile and León,
  Extremadura and Andalusia (Vigo, Badajoz and Ayamonte are commuter neighbours).
- Neighbourhoods (session): homearea.info's own economic-hardship index per parish (freguesia),
  from INE's 2021 census and 2024 tax-return income (``zones/pt.py``; CC BY 4.0). No published
  index is current: EDI-PT is from the 2011 census.
- Roads, places, walkability: Geofabrik's Portugal extract (it has Madeira and the Azores; the ring
  cuts them off). Drive profile ``pt`` (``roads/profiles.py``; untuned): where no
  limit is tagged, motorways 120, trunk roads 100, primary to tertiary 80 to 60, minor roads 50,
  residential streets 40 (Portugal's general limits: 50 in town, 90 outside, 100 on roads for
  motor vehicles only, 120 on motorways).
- Places are written with their municipality (concelho: "Carcavelos, Cascais"): OpenStreetMap
  level 7, with the district (6) above and the parish (8) below.
- Addresses: INE's address dataset (its building register's addresses, INSPIRE, CC BY 4.0), from
  the copy OpenAddresses serves without a login, made readable by ``scripts/make_pt_addresses_csv.py``
  (the postal service's short forms spelled out: "R FLORES" is "Rua Flores"): 2,314,373 doors on
  the mainland, against about 600,000 numbers in OpenStreetMap. Two postcode areas (central Coimbra, Estremoz) are held out for
  the search answer key (``HELD_OUT_CP4``).
- Postcodes: seven digits written "1000-289", before the town; each at the middle of its addresses
  in the same file (about 190,000 codes, one a street or a stretch of one). The first four digits
  are an area, searchable alone.
- Timetables (session): every feed that needs no key. From their publishers: CP (the national
  railway, with Lisbon's and Porto's suburban trains), Metro de Lisboa, Metro do Porto and STCP
  (Porto's buses; the city's open-data portal: the latest upload, read from its catalogue),
  Carris Metropolitana (the buses of the Lisbon area outside the city) and Fertagus. Everything
  else the Mobility Database's mirror holds for Portugal (Carris, Lisbon's buses and trams; Metro
  Sul do Tejo; Transtejo's ferries; Barreiro, Cascais, Braga and the Algarve's networks). FlixBus's
  Europe-wide feed as coaches. Missing: Rede Expressos, the north's and centre's regional buses,
  Porto's suburban buses (UNIR). **Set ``HAH_TRANSIT_DATE`` when building in December**: Metro de
  Lisboa's, Metro do Porto's and Carris's files end on 2026-12-31 and the step's own choice skips
  the Christmas weeks (it would pick 2027-01-12). Built for 2026-12-15. STCP's latest file ended on
  2026-11-26: it is read on the same weekday inside its dates.
- Homes: Casa Sapo on the map (the listings service sends the drawn area to Casa Sapo's own map
  search: ``listings/hah_listings/adapters/casasapo.py``), and Imovirtual in links that carry the
  drawn area (``engine/src/portals.ts``).
"""

from __future__ import annotations

import os
import re
from pathlib import Path

import requests

from ..address_points import AddressPoints
from ..sources import USER_AGENT, ManualDownloadRequired, Source, cache_dir
from ..transit import Feed
from ..zones import pt as zones_pt
from .country import (OSM_ATTRIBUTION, PROTOMAPS_ATTRIBUTION, WALKABILITY_ATTRIBUTION, Country, PostcodeFormat, flix,
                      geofabrik, mobility_feeds, register_postcodes)

# The country plus 25 km (40 corners; make_country_area.py PRT --home=-9.6,36.9,-6.1,42.2). Its
# bounds are the region's box.
AREA = [
    [-9.86, 38.73], [-9.76, 39.45], [-9.44, 39.71], [-9.03, 41.02], [-9.26, 41.77], [-9.22, 41.98],
    [-9.03, 42.18], [-8.24, 42.46], [-8.0, 42.4], [-7.77, 42.2], [-7.51, 42.17], [-7.2, 42.29],
    [-6.53, 42.26], [-6.32, 42.18], [-5.89, 41.74], [-5.88, 41.42], [-6.46, 40.94], [-6.42, 40.36],
    [-6.54, 40.13], [-6.52, 39.93], [-6.7, 39.54], [-6.92, 39.4], [-6.69, 39.24], [-6.61, 39.02],
    [-6.93, 38.5], [-6.66, 38.38], [-6.58, 38.17], [-6.72, 37.85], [-7.12, 37.57], [-7.04, 37.16],
    [-7.15, 36.95], [-7.88, 36.66], [-8.24, 36.78], [-8.97, 36.7], [-9.22, 36.78], [-9.36, 37.01],
    [-9.17, 37.49], [-9.26, 37.93], [-9.2, 38.11], [-9.5, 38.21],
]
BBOX = [-9.86, 36.66, -5.88, 42.46]

OSM_PT = geofabrik("europe/portugal")

# ---- addresses and postcodes ---------------------------------------------------------------------
#: postcode areas (the first four digits) kept out of the street index, for the search answer key:
#: their addresses must then be found from OpenStreetMap alone, so they are chosen where OSM numbers
#: the doors too (Spain's lesson, 2026-12-08: a held-out town OSM barely numbers measures OSM, not
#: the search). Counted on the builder (``scripts/pt_osm_address_coverage.py``, 2026-12-09): OSM numbers
#: 15% of INE's doors nationally, but 88% in 3000 (central Coimbra, 4,126 doors) and 85% in 7100
#: (Estremoz, an Alentejo town, 3,929): those two are held out.
HELD_OUT_CP4 = frozenset({"3000", "7100"})

INE_ADDRESSES_URL = "https://inspire.ine.pt/AD/atom/downloadservice.html"
INE_ADDRESSES = Source(
    key="pt/ine-addresses.csv.gz",
    # the service the data comes from: the file is made by a script from OpenAddresses' copy
    url=INE_ADDRESSES_URL,
    licence="CC BY 4.0 (Instituto Nacional de Estatística, I.P.)",
    attribution="INE, addresses of the building register (INSPIRE Addresses), via OpenAddresses",
    manual="run scripts/make_pt_addresses_csv.py",
)
ADDRESS_POINTS = AddressPoints(
    source=INE_ADDRESSES,
    schema="csv",
    columns={"street": "street", "number": "number", "city": "city", "postcode": "postcode", "lon": "lon", "lat": "lat"},
    hold_out={"cp4": HELD_OUT_CP4},
)


def _addresses_made() -> Path:
    path = cache_dir() / INE_ADDRESSES.key
    if not (path.exists() and path.stat().st_size > 0):
        raise ManualDownloadRequired(f"{path} is missing: {INE_ADDRESSES.manual} (in pipeline/), or set HAH_NO_ADDRESS_POINTS=1")
    return path


def postcodes():
    """Every postcode at the middle of its INE addresses (the held-out areas' too: postcodes are
    their own search)."""
    _addresses_made()
    return register_postcodes(ADDRESS_POINTS, BBOX)


# ---- timetables ------------------------------------------------------------------------------------
def _feed(name: str, url: str, licence: str, attribution: str, *, same_weekday: bool = False) -> Feed:
    return Feed(name, Source(key=f"transit/pt/{name}.zip", url=url, licence=licence, attribution=attribution), same_weekday=same_weekday)


#: Porto's open-data portal (CKAN): STCP's dataset gets a new resource with each upload
PORTO_CKAN = "https://dadosabertos.cm-porto.pt/api/3/action/package_search?q=gtfs"
STCP_DATASET = "Horários, paragens e rotas da STCP"
STCP_LATEST = ("https://dadosabertos.cm-porto.pt/dataset/71490e40-9e19-11f1-84ed-6abdb6d5cf34/resource/"
               "94ad1662-e033-4ccf-b63c-8806f124c3dc/download/gtfs_feed.zip")  # 2026-11-16
METRO_PORTO_PAGE = "https://www.metrodoporto.pt/pages/337"
METRO_PORTO_LATEST = "https://www.metrodoporto.pt/metrodoporto/uploads/document/file/794/google_transit.zip"  # 2026-12-09


def stcp_url(get=None) -> str:
    """The newest upload of STCP's timetable on Porto's portal (the resource id changes with each)."""
    get = get or (lambda u: requests.get(u, headers={"User-Agent": USER_AGENT}, timeout=60))
    try:
        for pkg in get(PORTO_CKAN).json()["result"]["results"]:
            if pkg.get("title") != STCP_DATASET:
                continue
            zips = [r for r in pkg.get("resources", []) if str(r.get("url", "")).endswith(".zip")]
            if zips:
                return max(zips, key=lambda r: r.get("last_modified") or r.get("created") or "")["url"]
    except Exception:  # noqa: BLE001 - the portal is down: the last one known
        pass
    return STCP_LATEST


def metro_porto_url(get=None) -> str:
    """Metro do Porto's timetable, linked from its open-data page (the upload's number changes)."""
    get = get or (lambda u: requests.get(u, headers={"User-Agent": USER_AGENT}, timeout=60))
    try:
        m = re.search(r'(/metrodoporto/uploads/document/file/\d+/google_transit\.zip)', get(METRO_PORTO_PAGE).text)
        if m:
            return "https://www.metrodoporto.pt" + m.group(1)
    except Exception:  # noqa: BLE001
        pass
    return METRO_PORTO_LATEST


#: the catalogue's entries for the feeds read from their publishers below, and Transportes
#: Metropolitanos de Lisboa's combined file (mdb-3412: Carris, Carris Metropolitana, the metro, CP's
#: Lisbon trains, Fertagus, ferries… again) and Transtejo's older entry (mdb-1038; mdb-2921 is the
#: current one). The three Leiria-area feeds ended in 2025.
CATALOGUE_SKIP = ("mdb-2057", "mdb-2027", "tld-716", "tld-715", "mdb-3412", "mdb-1038", "mdb-2148", "tld-7825", "tld-7876",
                  "tld-7877")
FLIX_EU = flix("eu")


def feeds() -> list[Feed]:
    """Portugal's timetables: the publishers' own files, whatever else the Mobility Database's
    mirror holds for the mainland, and FlixBus's Europe-wide feed as coaches."""
    publishers = [
        _feed("cp", "https://publico.cp.pt/gtfs/gtfs.zip", "not stated (CP open data)", "CP - Comboios de Portugal"),
        _feed("metro-lisboa", "https://www.metrolisboa.pt/google_transit/googleTransit.zip", "not stated", "Metropolitano de Lisboa"),
        _feed("metro-porto", metro_porto_url(), "not stated", "Metro do Porto"),
        # STCP's newest upload often ends before the day the region is built for: read on the same
        # weekday inside its dates (a city bus timetable hardly changes week to week)
        _feed("stcp", stcp_url(), "CC0 (Porto's open-data portal)", "STCP (Porto)", same_weekday=True),
        _feed("carris-metropolitana", "https://api.carrismetropolitana.pt/gtfs", "not stated", "Carris Metropolitana"),
        _feed("fertagus", "https://www.fertagus.pt/GTFSTMLzip/Fertagus_GTFS.zip", "not stated", "Fertagus"),
    ]
    rest = mobility_feeds(BBOX, ("PT",), prefix="pt", skip_ids=CATALOGUE_SKIP)
    return [*publishers, *rest, Feed("flix-eu", FLIX_EU, coach=True)]


# ---- homes -----------------------------------------------------------------------------------------
ATTRIBUTION = [
    OSM_ATTRIBUTION,
    PROTOMAPS_ATTRIBUTION,
    {"text": "Economic hardship, income, education, employment and overcrowding: homearea.info's own figures from "
             "Statistics Portugal's Census 2021 and local income statistics 2024 (source: INE, www.ine.pt; CC BY 4.0). "
             "homearea.info combines and ranks them; INE doesn't endorse this site.", "url": zones_pt.INE_TERMS_URL},
    {"text": "Neighbourhood boundaries: INE, BGRI 2021 (parishes)", "url": "https://mapas.ine.pt"},
    {"text": "Addresses and postcode points: INE, addresses of the building register (INSPIRE), CC BY 4.0, via OpenAddresses",
     "url": INE_ADDRESSES_URL},
    {"text": "Timetables: CP, Metro de Lisboa, Metro do Porto, STCP, Carris Metropolitana, Fertagus, and the operators in the "
             "Mobility Database", "url": "https://mobilitydatabase.org"},
    {"text": "Coach timetables: FlixBus (Flix)", "url": "https://gtfs.gis.flix.tech", "feeds": ["flix-eu"]},
    WALKABILITY_ATTRIBUTION,
]

COUNTRY = Country(
    id="pt",
    name="Portugal",
    bbox=BBOX,
    area=AREA,
    default_view={"center": [-8.2, 39.6], "zoom": 6.2},
    osm=[OSM_PT],
    profile="pt",
    # 6: distrito; 7: município (concelho); 8: freguesia
    admin_levels=(6, 7, 8),
    show_level=7,
    home="Portugal",
    zones=zones_pt.build_zones,
    attribution=ATTRIBUTION,
    units="metric",
    locale="en-GB",
    postcode=PostcodeFormat(pattern=r"\d{4}(?:[-\s]?\d{3})?", shard=4, areas=(4,), position="before-town",
                            label="Código postal", area_label="Postcode area"),
    postcodes=postcodes,
    language="pt",
    country_names=("Portugal", "PT"),
    address_points=ADDRESS_POINTS,
    feeds=feeds,
    holidays="PT",
    timezone="Europe/Lisbon",
    mode_labels={"train": "Train, metro & tram"},
    portals=["imovirtual"],
    home_links=[],
    listings={"url": "https://listings.homearea.info", "channels": ["rent", "buy"], "source": "casasapo"},
    # the box is mostly Portugal and Spain's border strip, and some sea: cut to Portugal's own land
    basemap_max_zoom=13,
    basemap_outline=("PRT", (-9.6, 36.9, -6.1, 42.2)),
)
REGION = COUNTRY.region
build_zones, build_roads, build_walkability, _build_geocode, build_basemap, build_transit, build_manifest = COUNTRY.steps()


def build_geocode(out_dir: Path) -> dict:
    """The shared step, once the address CSV is known to be there: ``fetch`` would otherwise save
    INE's service page under the CSV's name (its ``url`` is a page, the file is made by a script)."""
    if not os.environ.get("HAH_NO_ADDRESS_POINTS"):
        _addresses_made()
    return _build_geocode(out_dir)
