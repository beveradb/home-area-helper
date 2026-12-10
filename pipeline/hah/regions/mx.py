"""Mexico: the whole country as one region (2026-12-09), built in the cloud (``hah cloud``).

Sources and why: ``docs/DATA-SOURCES.md`` ("Mexico") and the research,
``docs/research/2026-12-08-countries/mx.md``; what was built: ``docs/DATA.md`` "Mexico" and
``docs/research/2026-12-08-countries/mx-impl.md``. Decisions marked (session) were made by the
session that added it, for the owner to check.

- Neighbourhoods: CONAPO's urban marginalisation index 2020 per urban AGEB, as published, ranked
  into tenths (``zones/mx.py``): 50,790 census tracts in every town and city; the countryside is
  unshaded (CONAPO scores it on another scale).
- Area: the country plus 15 km, as a ring (``scripts/make_country_area.py MEX
  --home=-118.6,14.3,-86.5,32.8 --km 15``); simplified outwards, it takes in sea and the Rio Grande
  valley's US side, where the Mexican extract has no data, and the map is cut to Mexico's land.
- Roads, places, walkability: Geofabrik's Mexico extract (650 MB). Drive profile ``mx`` (session):
  autopistas 110, open roads 80, built-up 50, local streets 30 (Mexico City's local limit).
- Places are written with their state (OSM level 4: "Zapopan, Jalisco"); municipalities (6) are
  read for search; the country at level 2 for ``home``.
- Addresses: INEGI's geographic addresses (31 million rows, 14 million with a door number), from
  the copy OpenAddresses serves without a login (``mx/countrywide``), made readable by
  ``scripts/make_mx_addresses_csv.py`` (the capitals in title case, unnamed streets left out). The
  research found no register: this one was found by this session. Two municipalities are held
  out for the search answer key (``HELD_OUT``).
- Addresses are written the Spanish way: the number after the street ("Avenida Insurgentes Sur
  1602"), "No." or "#" before it, "S/N" for none, the colonia and the postcode before the town
  ("Col. Roma Norte, 06700 Ciudad de México"): ``language="es"`` with Mexico's short forms
  (``app/src/geocode.ts``).
- Postcodes: five digits before the town, each at the middle of its INEGI addresses; GeoNames
  (CC BY 4.0) for codes no address has.
- Timetables (session): every schedule feed on Codeando México's transport data hub
  (hdtp.codeandomexico.org, which mirrors the publishers' files): Mexico City (SEMOVI's feed of
  Metro, Metrobús, RTP, trolleybus, light rail, Cablebús, the suburban train and the concession
  corridors; Metrobús's own; El Insurgente), Jalisco (Guadalajara's Mi Tren, Mi Macro and buses;
  Puerto Vallarta), Yucatán (Va y Ven: Mérida), Querétaro (Qrobús), Estado de México (Jilotepec), Aguascalientes, Oaxaca (BinniBus, Huatulco,
  Salina Cruz), Zamora and Los Cabos; five are left out for made-up times (``LEFT_OUT``). Most are frequency-based. Missing:
  Monterrey, Puebla, León, Tijuana, Juárez, Torreón (no open feed found). **Build transit with
  ``HAH_TRANSIT_DATE``** (2026-12-15 for this build): the step's own choice skips the Christmas
  weeks, and Jalisco's and Yucatán's files end on 2026-12-31. Mexico City's SEMOVI feed runs its
  network on services that ended on 2025-12-31: it is read on the same weekday a year before
  (``Feed.within``); its frequencies hardly change.
- Several clocks (Mexico City, Cancún, the Pacific, Tijuana): ``timezone=None``, each feed on its own.
- Homes: Inmuebles24 on the map (its website's own search, the drawn cell as a polygon, through a
  Mexican proxy), Casas y Terrenos after it; Mercado Libre's map view in box links (``HOME_LINKS``).
"""

from __future__ import annotations

import datetime as dt
import os
from collections.abc import Iterator
from pathlib import Path

from ..address_points import AddressPoints
from ..sources import ManualDownloadRequired, Source, cache_dir, fetch
from ..transit import Feed
from ..zones import mx as zones_mx
from .country import (
    GEONAMES_ATTRIBUTION,
    OSM_ATTRIBUTION,
    PROTOMAPS_ATTRIBUTION,
    WALKABILITY_ATTRIBUTION,
    Country,
    PostcodeFormat,
    geofabrik,
    geonames_postcodes,
    read_geonames_postcodes,
    register_postcodes,
)

# Mexico plus 15 km (19 corners; make_country_area.py MEX --home=-118.6,14.3,-86.5,32.8 --km 15).
# Its bounds are the region's box.
AREA = [
    [-92.25, 14.38], [-114.82, 18.16], [-114.91, 18.2], [-114.96, 18.28], [-118.55, 29.1], [-117.41, 32.51],
    [-117.25, 32.66], [-117.16, 32.69], [-114.71, 32.88], [-106.33, 31.9], [-101.32, 29.92], [-86.92, 21.71],
    [-86.69, 21.53], [-86.54, 21.24], [-86.56, 20.56], [-87.08, 18.61], [-87.19, 18.36], [-87.26, 18.27],
    [-92.12, 14.42],
]
BBOX = [-118.55, 14.38, -86.54, 32.88]

OSM_MX = geofabrik("north-america/mexico")

# ---- addresses and postcodes ---------------------------------------------------------------------
INEGI_ADDRESSES = Source(
    key="mx/inegi-addresses.csv.gz",
    # made by a script from OpenAddresses' copy of INEGI's addresses
    url="https://batch.openaddresses.io/data#source=mx/countrywide",
    licence="INEGI Términos de libre uso (free use, commercial too; credit INEGI)",
    attribution="INEGI, geographic addresses, via digital-guard and OpenAddresses",
    manual="run scripts/make_mx_addresses_csv.py (in pipeline/)",
)
#: municipalities ("State/Municipality", as the CSV's ``mun``, in capitals) kept out of the street
#: index for the search answer key: their addresses must then be found from OpenStreetMap alone, so
#: they are chosen where OSM numbers the doors too (Spain's lesson). Counted on the builder
#: (``scripts/mx_osm_address_coverage.py``, 2026-12-09): OSM numbers 7.7% of INEGI's doors nationally,
#: but Guanajuato's were imported: Irapuato 99.3% of 85,084; and Lagos de Moreno, Jalisco, 95.9% of 26,405.
HELD_OUT = frozenset({"GUANAJUATO/IRAPUATO", "JALISCO/LAGOS DE MORENO"})
ADDRESS_POINTS = AddressPoints(
    source=INEGI_ADDRESSES,
    schema="csv",
    columns={"street": "street", "number": "number", "city": "city", "postcode": "postcode", "lon": "lon", "lat": "lat"},
    hold_out={"mun": HELD_OUT} if HELD_OUT else {},
)
GEONAMES_MX = geonames_postcodes("MX")


def _addresses_made() -> Path:
    path = cache_dir() / INEGI_ADDRESSES.key
    if not (path.exists() and path.stat().st_size > 0):
        raise ManualDownloadRequired(f"{path} is missing: {INEGI_ADDRESSES.manual}, or set HAH_NO_ADDRESS_POINTS=1")
    return path


def postcodes() -> Iterator[tuple[str, float, float]]:
    """Every postcode at the middle of its INEGI addresses (the held-out ones too: postcodes are
    their own search), then GeoNames' points for codes no address has."""
    seen: set[str] = set()
    if not os.environ.get("HAH_NO_ADDRESS_POINTS"):
        _addresses_made()
        for code, lon, lat in register_postcodes(ADDRESS_POINTS, BBOX):
            seen.add(code)
            yield code, lon, lat
    for code, lon, lat in read_geonames_postcodes(fetch(GEONAMES_MX), BBOX):
        if code not in seen:
            yield code, lon, lat


# ---- timetables ------------------------------------------------------------------------------------
HUB = "https://hdtp.codeandomexico.org"


def _hub(code: str, licence: str, attribution: str, **kw) -> Feed:
    """A feed from Codeando México's hub, which mirrors each publisher's file under its code."""
    return Feed(code.removeprefix("mex-"), Source(key=f"transit/mx/{code}.zip", url=f"{HUB}/gtfs/{code}.zip",
                                                  licence=licence, attribution=attribution), **kw)


#: (hub code, licence as the hub gives it, who publishes it). Every schedule feed on the hub on
#: 2026-12-09, Jalisco's and Yucatán's as their whole-state files (the hub's city feeds are parts
#: of them). Most are frequency-based (``frequencies.txt``) and some carry placeholder dates
#: (2000 to 2100): each is read on the same weekday inside its own dates.
HUB_FEEDS = [
    ("mex-cdmx-cdmx-metrobus", "ODC-By 1.0", "Metrobús (Ciudad de México)"),
    ("mex-cdmx-elinsurgente", "ODC-By 1.0", "Tren El Insurgente (Banobras; Codeando México)"),
    ("mex-jal-jalisco-setran", "not stated", "Secretaría de Transporte de Jalisco (Mi Tren, Mi Macro, Mi Transporte)"),
    ("mex-yuc-yucatan-vayven", "not stated", "Va y Ven (Agencia de Transporte de Yucatán)"),
    ("mex-qro-queretaro-qrobus", "not stated", "Qrobús (Agencia de Movilidad del Estado de Querétaro)"),
    ("mex-mex-jilotepec", "CC BY 4.0", "Secretaría de Movilidad del Estado de México (Jilotepec)"),
    ("mex-ags-ags", "CC BY-SA 4.0", "Gobierno del Estado de Aguascalientes"),
    ("mex-oax-oaxaca-binnibus", "not stated", "BinniBus (Secretaría de Movilidad de Oaxaca)"),
    ("mex-oax-huatulco", "ODC-By 1.0", "Secretaría de Movilidad de Oaxaca (Huatulco)"),
    ("mex-oax-salinacruz", "ODC-By 1.0", "Secretaría de Movilidad de Oaxaca (Salina Cruz)"),
    ("mex-mich-zamora", "CC BY 4.0", "Dirección de Movilidad de Zamora"),
    ("mex-bcs-cabosanlucas", "ODC-By 1.0", "IMPLAN Los Cabos (Cabo San Lucas)"),
]
#: left out (session): Toluca's concession routes (``mex-mex-toluca``, made from OpenStreetMap): every
#: one of its 622 routes every 5 minutes from 05:00 to 23:00 (a placeholder, not a timetable) and a
#: stop every few metres (469 a trip), so 7.7 million connections in the two-hour window, twenty
#: times Mexico City's: it would show Toluca's buses as far better than anywhere else's.
#: And four whose times are made up at one speed: every trip runs at 48.7 km/h as the crow flies
#: (Oaxaca's concession routes, Puerto Escondido, Uruapan, Zitácuaro: measured 2026-12-09; a city
#: bus averages 13 to 18 in the other feeds), every 5 to 8 minutes all day. From central Oaxaca they
#: made 30 minutes by bus reach 176 km², twice Mexico City's.
LEFT_OUT = ("mex-mex-toluca", "mex-oax-oaxaca-transporteconcesionado", "mex-oax-puertoescondido", "mex-mich-uruapan",
            "mex-mich-zitacuaro")
#: SEMOVI's feed: twelve of its thirteen services, the Metro's among them, end on 2025-12-31
#: (file of 2024-12-19, the latest on 2026-12-09). Read inside them.
CDMX_WITHIN = (dt.date(2025, 1, 7), dt.date(2025, 12, 16))


def feeds() -> list[Feed]:
    """Mexico's timetables: Mexico City's SEMOVI feed (read inside its 2025 services), then every
    other schedule feed on the hub."""
    cdmx = _hub("mex-cdmx-cdmx", "CC BY 4.0",
                "SEMOVI, Ciudad de México (Metro, Metrobús, RTP, Trolebús, Tren Ligero, Cablebús, Tren Suburbano, corredores)",
                same_weekday=True, within=CDMX_WITHIN)
    return [cdmx, *(_hub(code, lic, who, same_weekday=True) for code, lic, who in HUB_FEEDS)]


# ---- homes -----------------------------------------------------------------------------------------
# Homes (docs/DATA-SOURCES.md, "Mexico"). On the map: Inmuebles24's own website search, the cell as a
# polygon, through a Mexican residential IP (Cloudflare refuses others), newest 60 a lookup; then
# Casas y Terrenos' map search by box (``listings/hah_listings/adapters/``). No Mexican portal takes
# a drawn area in a link: Mercado Libre's map view takes a box (checked 2026-12-09 through the proxy:
# Monterrey 1,349 to rent and 1,435 for sale; it lists land and premises too).
MERCADO_LIBRE = "https://inmuebles.mercadolibre.com.mx/{channel}/_DisplayType_M_item*location_lat:{{south}}*{{north}},lon:{{west}}*{{east}}"
PORTALS: list[str] = []
HOME_LINKS = [
    {"name": "Mercado Libre: homes to rent", "url": MERCADO_LIBRE.format(channel="renta"), "shape": "box"},
    {"name": "Mercado Libre: homes for sale", "url": MERCADO_LIBRE.format(channel="venta"), "shape": "box"},
]
LISTINGS = {"url": "https://listings.homearea.info", "channels": ["rent", "buy"], "source": "inmuebles24"}

ATTRIBUTION = [
    OSM_ATTRIBUTION,
    PROTOMAPS_ATTRIBUTION,
    {"text": "Marginalisation: CONAPO, Índice de marginación urbana 2020 (from INEGI's Censo 2020); education and housing "
             "combined by homearea.info from its figures", "url": zones_mx.CONAPO_PAGE},
    {"text": "Census tracts and addresses: Fuente: INEGI, Marco Geoestadístico 2020 and geographic addresses (via OpenAddresses)",
     "url": zones_mx.INEGI_TERMS},
    GEONAMES_ATTRIBUTION,
    {"text": "Timetables: SEMOVI, Metrobús, SETRAN Jalisco, Va y Ven, Qrobús, the states of México, Aguascalientes, Oaxaca and "
             "Michoacán, IMPLAN Los Cabos, via Codeando México's transport data hub", "url": HUB},
    WALKABILITY_ATTRIBUTION,
]

COUNTRY = Country(
    id="mx",
    name="Mexico",
    bbox=BBOX,
    area=AREA,
    default_view={"center": [-102.5, 23.6], "zoom": 4.6},
    osm=[OSM_MX],
    profile="mx",
    # 2: the country (the home area); 4: states, written after a place; 6: municipalities (alcaldías)
    admin_levels=(2, 4, 6),
    show_level=4,
    home="México",
    # each tract named after the nearest OpenStreetMap colonia
    zones=lambda out_dir: zones_mx.build_zones(out_dir, places=lambda: zones_mx.osm_places(COUNTRY.osm_pbf())),
    attribution=ATTRIBUTION,
    units="metric",
    locale="en-GB",
    postcode=PostcodeFormat(pattern=r"\d{5}", shard=2, position="before-town", label="Postcode"),
    postcodes=postcodes,
    language="es",
    country_names=("México", "Mexico", "Méx", "MX", "Estados Unidos Mexicanos"),
    address_points=ADDRESS_POINTS,
    feeds=feeds,
    holidays="MX",
    timezone=None,
    mode_labels={"train": "Train, metro & light rail"},
    portals=PORTALS,
    home_links=HOME_LINKS,
    listings=LISTINGS,
    # the ring takes in sea and a strip of the USA, Guatemala and Belize: cut to Mexico's own land
    basemap_outline=("MEX", (-118.6, 14.3, -86.5, 32.8)),
)
REGION = COUNTRY.region
build_zones, build_roads, build_walkability, _build_geocode, build_basemap, build_transit, build_manifest = COUNTRY.steps()


def build_geocode(out_dir: Path) -> dict:
    """The shared step, once the address CSV is known to be there: ``fetch`` would otherwise save
    OpenAddresses' page under the CSV's name (the file is made by a script)."""
    if not os.environ.get("HAH_NO_ADDRESS_POINTS"):
        _addresses_made()
    return _build_geocode(out_dir)
