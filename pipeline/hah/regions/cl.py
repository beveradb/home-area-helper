"""Chile: the whole country as one region (2026-12-10), built in the cloud (``hah cloud``).

Sources and why: ``docs/DATA-SOURCES.md`` ("Chile") and the research,
``docs/research/2026-12-08-countries/cl.md``; what was built: ``docs/DATA.md`` "Chile" and
``docs/research/2026-12-08-countries/cl-impl.md``. Decisions marked (session) were made by the
session that added it, for the owner to check.

- Neighbourhoods (session): homearea.info's own index of education and work per urban census zone
  (zona censal) from INE's Censo 2024 (``zones/cl.py``): schooling, skilled occupations and
  unemployment; housing beside it. The published small-area index (the Observatorio de Ciudades
  UC's ISMT) is on 2017's census and zones. Towns and cities only; the countryside is unshaded.
- Area: continental Chile with Chiloé and the southern islands plus 15 km, as a ring
  (``scripts/make_country_area.py CHL --home=-76,-56.1,-66.3,-17.4 --km 15 --corners 72``); Easter
  Island and Juan Fernández are out. The map is cut to Chile's own land.
- The default view opens on Santiago (40% of the people): the country is 4,300 km long.
- Roads, places, walkability: Geofabrik's Chile extract (353 MB). Drive profile ``cl`` (session):
  autopistas 120, open roads 100, built-up 50.
- Places are written with their region (OSM level 4: "Pucón, Región de la Araucanía"); provinces (6)
  and communes (8) are read for search; the country at level 2 for ``home``.
- Addresses: INE's census address frame (4.2 million rows, 3.65 million numbered doors), from the
  copy OpenAddresses serves without a login (``cl/countrywide``), made readable by
  ``scripts/make_cl_addresses_csv.py``. The research found no register: this one was found by
  this session. Two communes are held out for the search answer key (``HELD_OUT``).
- Addresses are written the Spanish way: the number after the street ("Avenida Providencia 1234",
  "Pasaje Los Aromos 321", "depto. 502" after it), then the commune ("Providencia, Santiago"):
  ``language="es"`` with Chile's forms (``app/src/geocode.ts``).
- No postcodes (session): Correos de Chile's seven-digit codes are almost never written, and the
  only open list (GeoNames) has one per commune.
- Timetables (session): Santiago's Red Metropolitana de Movilidad (DTPM: Red buses, Metro, EFE's
  Tren Nos and Rancagua trains, the airport bus), its current file read from DTPM's page. **The
  file ends 2026-12-31: the day is pinned to 2026-12-15** (``TRANSIT_DATE``). The regions' city
  buses from the División de Transporte Público Regional (18 cities: Valparaíso, Concepción,
  Temuco, Antofagasta, Iquique, Puerto Montt …), whose files ended on 2025-12-31: read on the same
  weekday a year before (``DTPR_FEEDS``). FlixBus's coaches. Missing: Rancagua, Talca, La
  Serena-Coquimbo, Arica, and every regional train (``docs/DATA-SOURCES.md``).
- Homes: Goplaceit on the map (its map list by box), Portal Inmobiliario after it (through a
  Chilean proxy); Portal Inmobiliario's map view by box in links (``HOME_LINKS``).
"""

from __future__ import annotations

import os
import re
from pathlib import Path

from ..address_points import AddressPoints
from ..sources import ManualDownloadRequired, Source, cache_dir
from ..transit import Feed
from ..zones import cl as zones_cl
from .country import (
    OSM_ATTRIBUTION,
    PROTOMAPS_ATTRIBUTION,
    WALKABILITY_ATTRIBUTION,
    Country,
    geofabrik,
)

# Continental Chile plus 15 km (64 corners; make_country_area.py CHL --home=-76,-56.1,-66.3,-17.4 --km 15
# --corners 72). Its bounds are the region's box.
AREA = [
    [-76.11, -46.55], [-75.28, -45.48], [-75.61, -44.73], [-74.99, -44.16], [-75.23, -43.49], [-74.59, -42.74],
    [-74.1, -39.88], [-73.65, -39.33], [-74.41, -38.18], [-74.08, -37.88], [-73.93, -36.74], [-73.26, -36.21],
    [-72.46, -34.58], [-71.87, -32.56], [-72.1, -30.6], [-71.72, -29.73], [-71.9, -28.88], [-71.08, -26.51],
    [-70.94, -22.9], [-70.46, -21.4], [-70.75, -18.27], [-70.06, -17.39], [-69.44, -17.15], [-68.77, -17.84],
    [-68.59, -18.77], [-68.02, -19.43], [-68.23, -20.29], [-67.53, -22.28], [-66.64, -23.04], [-67.06, -24.24],
    [-68.0, -24.78], [-67.97, -27.15], [-69.28, -28.6], [-69.54, -30.52], [-70.06, -31.41], [-69.33, -33.33],
    [-69.44, -34.29], [-69.97, -35.06], [-70.01, -36.18], [-70.7, -36.92], [-70.74, -37.71], [-70.38, -38.48],
    [-71.18, -39.84], [-71.46, -40.78], [-71.33, -42.13], [-71.67, -42.65], [-70.72, -44.72], [-71.46, -47.33],
    [-71.98, -47.81], [-71.9, -48.46], [-73.05, -49.92], [-71.95, -50.45], [-71.61, -51.56], [-68.15, -52.04],
    [-68.15, -54.33], [-66.2, -54.87], [-65.82, -55.28], [-66.8, -56.21], [-67.66, -56.28], [-73.49, -54.73],
    [-75.13, -52.96], [-75.73, -51.86], [-76.12, -49.11], [-75.68, -47.43],
]
BBOX = [-76.12, -56.28, -65.82, -17.15]

OSM_CL = geofabrik("south-america/chile")

# ---- addresses -------------------------------------------------------------------------------------
INE_ADDRESSES = Source(
    key="cl/ine-addresses.csv.gz",
    # made by a script from OpenAddresses' copy of INE's addresses
    url="https://batch.openaddresses.io/data#source=cl/countrywide",
    licence="Chile government transparency law (Ley 20.285; attribution: Instituto Nacional de Estadísticas)",
    attribution="Instituto Nacional de Estadísticas, census addresses, via digital-guard and OpenAddresses",
    manual="run scripts/make_cl_addresses_csv.py (in pipeline/)",
)
#: communes (as the CSV's ``comuna``, in capitals) kept out of the street index for the search answer
#: key: their addresses must then be found from OpenStreetMap alone, so they are chosen where OSM
#: numbers the doors too. Counted 2026-12-10 (Overpass, addresses with a street and a number, against
#: INE's numbered doors): Vitacura 8,354 of 15,301 (55%), Ñuñoa 12,498 of 24,614 (51%), Las Condes 45%,
#: Santiago 35%, Puerto Montt 20%, Valdivia 11%, Concepción 8%. The best two are held out.
HELD_OUT = frozenset({"ÑUÑOA", "VITACURA"})
COLUMNS = {"street": "street", "number": "number", "city": "city", "lon": "lon", "lat": "lat"}
#: the file as written (the corpus reads the held-out communes' rows from it)
ADDRESS_FILE = AddressPoints(source=INE_ADDRESSES, schema="csv", columns=COLUMNS, hold_out={"comuna": HELD_OUT})

# INE writes most streets without their kind and many without accents ("IRARRAZAVAL", "JOSE IGNACIO
# VERGARA"), where OpenStreetMap has "Avenida Irarrázaval" and "José Ignacio Vergara". The index files
# a register's point under its own spelling unless OSM's is the same street (``find.group_streets``),
# so each INE name is replaced by the OSM street nearby that is the same name without its kind and
# accents: one street in the index, spelled as people and signs spell it.
#: kinds of street that come first ("Avenida Irarrázaval" is "irarrazaval")
STREET_KINDS = frozenset("calle avenida av avda pasaje pje psje camino carretera ruta autopista costanera paseo alameda "
                         "diagonal callejon pasarela plaza circunvalacion senda".split())
#: how far from an address its street's OSM line may be (degrees, about 1.1 km)
NEAR_DEG = 0.01


def street_core(name: str) -> str:
    """A street's name without its kind, accents or punctuation ("Avenida Irarrázaval" -> "irarrazaval")."""
    from ..geocode import normalise

    words = normalise(name).split()
    while len(words) > 1 and words[0] in STREET_KINDS:
        words = words[1:]
    return " ".join(words)


def osm_streets(pbf: Path) -> dict[str, list[tuple[str, float, float]]]:
    """Every named OSM street's name and a point on it per stretch, by ``street_core``."""
    import osmium

    out: dict[str, list[tuple[str, float, float]]] = {}
    fp = osmium.FileProcessor(str(pbf), osmium.osm.NODE | osmium.osm.WAY).with_locations().with_filter(
        osmium.filter.KeyFilter("highway"))
    for o in fp:
        if not o.is_way():
            continue
        name = o.tags.get("name")
        if not name:
            continue
        pts = [(nd.lon, nd.lat) for nd in o.nodes if nd.location.valid()]
        core = street_core(name)
        if pts and core:
            # a point every few nodes: long avenues are many ways, and a long way has many nodes
            out.setdefault(core, []).extend((name, x, y) for x, y in pts[:: max(1, len(pts) // 8)])
    return out


def osm_spelling(rows, streets: dict[str, list[tuple[str, float, float]]], tally: dict | None = None):
    """The address rows with the street as OSM spells it, where OSM has the same name nearby."""
    tally = tally if tally is not None else {}
    for r in rows:
        name = r.get("street") or ""
        near = streets.get(street_core(name))
        if near:
            try:
                lon, lat = float(r["lon"]), float(r["lat"])
            except (KeyError, TypeError, ValueError):
                yield r
                continue
            best, best_d = None, NEAR_DEG * NEAR_DEG
            for osm_name, x, y in near:
                d = (x - lon) ** 2 + (y - lat) ** 2
                if d <= best_d:
                    best, best_d = osm_name, d
            if best is not None:
                tally["osmSpelling"] = tally.get("osmSpelling", 0) + 1
                if best != name:
                    r = {**r, "street": best}
        yield r


def address_rows():
    """INE's rows, each with OSM's spelling of its street where it has one (the extract read once)."""
    from .. import address_points

    _addresses_made()
    return osm_spelling(address_points.csv_rows(ADDRESS_FILE), osm_streets(COUNTRY.osm_pbf()))


ADDRESS_POINTS = AddressPoints(source=INE_ADDRESSES, schema="rows", columns=COLUMNS, hold_out={"comuna": HELD_OUT},
                               rows=lambda: address_rows())


def _addresses_made() -> Path:
    """The address CSV, made from OpenAddresses' file by the script the first time (a minute)."""
    path = cache_dir() / INE_ADDRESSES.key
    if not (path.exists() and path.stat().st_size > 0):
        import importlib.util

        script = Path(__file__).parents[2] / "scripts" / "make_cl_addresses_csv.py"
        spec = importlib.util.spec_from_file_location("make_cl_addresses_csv", script)
        if spec is None or spec.loader is None:
            raise ManualDownloadRequired(f"{path} is missing: {INE_ADDRESSES.manual}, or set HAH_NO_ADDRESS_POINTS=1")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        module.main()
    return path


# ---- timetables ------------------------------------------------------------------------------------
#: the day read: a Tuesday inside DTPM's file (which ends 2026-12-31), not a holiday (8 December is)
TRANSIT_DATE = "2026-12-15"
DTPM_PAGE = "https://www.dtpm.cl/index.php/noticias/gtfs-vigente"
#: the file current on 2026-12-10 (the name changes with each service plan, about every two months)
DTPM_FILE = "GTFS_20261114_v2.zip"
_DTPM_LINK = re.compile(r"/descargas/gtfs/(GTFS_[\w.-]+\.zip)")


def dtpm_file(page: str | None = None) -> str:
    """The current file's name from DTPM's "GTFS vigente" page (or ``DTPM_FILE`` when the page can't
    be read)."""
    if page is None:
        try:
            import requests

            from ..sources import USER_AGENT

            page = requests.get(DTPM_PAGE, timeout=30, headers={"User-Agent": USER_AGENT}).text
        except Exception:  # noqa: BLE001 - the known file is a fine answer
            return DTPM_FILE
    m = _DTPM_LINK.search(page or "")
    return m.group(1) if m else DTPM_FILE


def dtpm(name: str) -> Feed:
    return Feed("dtpm", Source(
        key=f"transit/cl/dtpm-{name}", url=f"https://www.dtpm.cl/descargas/gtfs/{name}",
        licence="not stated (Directorio de Transporte Público Metropolitano, published for reuse)",
        attribution="Red Metropolitana de Movilidad, Metro de Santiago and EFE (DTPM, Santiago)"))


#: the División de Transporte Público Regional's GTFS files (dtpr.gob.cl, keyless): the regions' city
#: buses, one agency each, every trip timed. Its site was rebuilt on 2025-12-08 and the files not
#: refreshed since: every calendar ends on 2025-12-31 (Tomé's, Linares' and Quintero's run 2021 to
#: 2031 on files of 2022-23), so each is read on the same weekday inside its own dates. The URLs
#: change with each upload: the current ones are the files attached to the site's "GTFS" pages
#: (``https://dtpr.gob.cl/wp-json/wp/v2/pe?search=gtfs``, then ``/wp-json/wp/v2/media?parent=<id>``).
#: (file, feed id, what it covers). No timetable was found for Rancagua, Talca, La Serena-Coquimbo,
#: Arica, Copiapó or Ovalle, nor for any of EFE's regional trains (Metro Valparaíso, Biotrén).
DTPR = "https://dtpr.gob.cl/wp-content/uploads"
DTPR_FEEDS = [
    ("2025/12/GranValparaiso.zip", "valparaiso", "Gran Valparaíso buses"),
    ("2025/12/granconcepcion.zip", "concepcion", "Gran Concepción buses"),
    ("2025/12/Temuco.zip", "temuco", "Temuco and Padre Las Casas buses"),
    ("2025/12/antofagasta.zip", "antofagasta", "Antofagasta buses"),
    ("2025/12/iquique.zip", "iquique", "Iquique and Alto Hospicio buses"),
    ("2025/12/calama.zip", "calama", "Calama buses"),
    ("2025/12/tocopilla.zip", "tocopilla", "Tocopilla buses"),
    ("2025/12/Puerto_Montt.zip", "puerto-montt", "Puerto Montt buses"),
    ("2025/12/osorno.zip", "osorno", "Osorno buses"),
    ("2025/12/valdivia.zip", "valdivia", "Valdivia buses"),
    ("2025/12/villarrica.zip", "villarrica", "Villarrica buses"),
    ("2025/12/castro.zip", "castro", "Castro buses"),
    ("2025/12/quellon.zip", "quellon", "Quellón buses"),
    ("2025/12/PuntaArenas.zip", "punta-arenas", "Punta Arenas buses"),
    ("2025/12/buin-Paine.zip", "buin-paine", "Buin and Paine buses (Región Metropolitana)"),
    ("2025/12/tome.zip", "tome", "Tomé buses"),
    ("2025/12/linares.zip", "linares", "Linares buses"),
    ("2025/12/Quintero-Puchuncavi.zip", "quintero", "Quintero and Puchuncaví buses"),
    ("2022/08/chillan.zip", "chillan", "Chillán buses"),
]
#: FlixBus's Chilean coaches (26 routes, Iquique to Puerto Montt; note the name: ``gtfs_generic_cl`` is refused)
FLIX_CHILE = Source(key="transit/cl/flix-chile.zip", url="https://gtfs.gis.flix.tech/gtfs_generic_chile.zip",
                    licence="not stated (Flix's European feed is ODbL)", attribution="FlixBus timetables (Flix)")


def dtpr(path: str, feed_id: str, what: str) -> Feed:
    return Feed(f"dtpr-{feed_id}", Source(key=f"transit/cl/dtpr-{feed_id}.zip", url=f"{DTPR}/{path}",
                                          licence="not stated (Ministerio de Transportes, published for download)",
                                          attribution=f"{what} (División de Transporte Público Regional)"),
                same_weekday=True)


def feeds() -> list[Feed]:
    """Santiago's network (DTPM's current file), the regions' city buses (DTPR) and FlixBus."""
    return [dtpm(dtpm_file()), *(dtpr(*f) for f in DTPR_FEEDS), Feed("flix-chile", FLIX_CHILE, coach=True)]


# ---- homes -----------------------------------------------------------------------------------------
# Homes (docs/DATA-SOURCES.md, "Chile"). On the map: Goplaceit's map list by the cell's box (each home's
# own point), then Portal Inmobiliario's map view through a Chilean IP (Mercado Libre's captcha wall
# stops most requests) (``listings/hah_listings/adapters/``). No Chilean portal takes a drawn area in a
# link: Portal Inmobiliario's map view takes a box (Mercado Libre's scheme; checked 2026-12-10 through
# the proxy: a Providencia box, "100 de 417 inmuebles en esta área", every one inside it). A person's
# own browser passes its wall.
PORTAL_INMOBILIARIO = ("https://www.portalinmobiliario.com/{channel}/{kind}/_DisplayType_M_item*location_lat:{{south}}*{{north}},"
                       "lon:{{west}}*{{east}}")
PORTALS: list[str] = []
HOME_LINKS = [
    {"name": "Portal Inmobiliario: flats to rent", "url": PORTAL_INMOBILIARIO.format(channel="arriendo", kind="departamento"),
     "shape": "box"},
    {"name": "Portal Inmobiliario: flats for sale", "url": PORTAL_INMOBILIARIO.format(channel="venta", kind="departamento"),
     "shape": "box"},
    {"name": "Portal Inmobiliario: houses for sale", "url": PORTAL_INMOBILIARIO.format(channel="venta", kind="casa"), "shape": "box"},
]
LISTINGS = {"url": "https://listings.homearea.info", "channels": ["rent", "buy"], "source": "goplaceit"}

ATTRIBUTION = [
    OSM_ATTRIBUTION,
    PROTOMAPS_ATTRIBUTION,
    {"text": "Census zones, education and work: INE, Censo de Población y Vivienda 2024 (CC BY-SA 4.0); index by homearea.info",
     "url": zones_cl.TERMS},
    {"text": "Addresses: Instituto Nacional de Estadísticas (via OpenAddresses)", "url": "https://www.ine.gob.cl"},
    {"text": "Timetables: Directorio de Transporte Público Metropolitano (Red, Metro de Santiago, EFE); División de Transporte "
             "Público Regional; FlixBus", "url": DTPM_PAGE},
    WALKABILITY_ATTRIBUTION,
]

COUNTRY = Country(
    id="cl",
    name="Chile",
    bbox=BBOX,
    area=AREA,
    default_view={"center": [-70.65, -33.47], "zoom": 9.6},
    osm=[OSM_CL],
    profile="cl",
    # 2: the country (the home area); 4: regions, written after a place; 6: provinces; 8: communes
    admin_levels=(2, 4, 6, 8),
    show_level=4,
    home="Chile",
    # each zone named after the nearest OpenStreetMap neighbourhood
    zones=lambda out_dir: zones_cl.build_zones(out_dir, places=lambda: zones_cl.osm_places(COUNTRY.osm_pbf())),
    attribution=ATTRIBUTION,
    units="metric",
    locale="en-GB",
    postcode=None,
    language="es",
    country_names=("Chile", "CL", "República de Chile"),
    address_points=ADDRESS_POINTS,
    feeds=feeds,
    holidays="CL",
    timezone="America/Santiago",
    mode_labels={"train": "Metro & train"},
    portals=PORTALS,
    home_links=HOME_LINKS,
    listings=LISTINGS,
    # the ring takes in strips of Argentina, Bolivia and Peru: cut to Chile's own land
    basemap_outline=("CHL", (-76.0, -56.1, -66.3, -17.4)),
)
REGION = COUNTRY.region
build_zones, build_roads, build_walkability, _build_geocode, build_basemap, _build_transit, build_manifest = COUNTRY.steps()


def build_geocode(out_dir: Path) -> dict:
    """The shared step, once the address CSV is known to be there (it is made by a script)."""
    if not os.environ.get("HAH_NO_ADDRESS_POINTS"):
        _addresses_made()
    return _build_geocode(out_dir)


def build_transit(out_dir: Path) -> dict | None:
    """The shared step on ``TRANSIT_DATE`` (``HAH_TRANSIT_DATE`` overrides it)."""
    from ..transit import pin_service_date

    pin_service_date(TRANSIT_DATE)  # until three weeks after it; then the step chooses
    return _build_transit(out_dir)
