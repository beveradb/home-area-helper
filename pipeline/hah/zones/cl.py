"""Chile's neighbourhood measure: homearea.info's own index of education and work per urban census
zone (zona censal), from INE's Censo de Población y Vivienda 2024 (2026-12-10).

**Why our own.** Andrew's rule (2026-12-08) is to use a published deprivation index wherever one
exists. Chile's small-area one is the Observatorio de Ciudades UC's ISMT (Índice Socio Material
Territorial), but it is built on the **2017** census and its 4,846 zones are 2017's, which don't
match the 2024 cartography; no 2024 edition was published by 2026-12-10 (checked: the
Observatorio's ArcGIS services, the ``ismtchile`` R package's site, a web search). The Ministry of
Social Development's Índice de Prioridad Social is per commune and for the Santiago region only. So,
as Portugal did beside a 2011 index, this is our own from the fresh census: never call it INE's or
the ISMT.

**Source.** INE's zone and locality table (``Base_zona_localidad_CPV24.csv`` in
``Datos_agregados/Base_zona_localidad_CPV24.zip``, published 2025-12-16): 15,006 rows, of which
5,161 urban zones (``AREA_C`` = 1; 16.0 million of the 18.5 million people counted) and 9,845 rural
localities (median 106 people: too small for this, left unshaded). Every column is a count, except
``prom_escolaridad18`` (mean years of schooling of people of 18 or over, decimal comma). Each
commune has a "contenedor comunal" row (``CONTENEDOR_COMUNAL`` = 1, ``COD_ZONA`` 999: people the
census could not place in a zone, the homeless among them): it has no boundary and is left out.

**The index** (decisions by this session, for the owner to check): three measures, standardised
across Chile's urban zones, turned so that higher is better and averaged with equal weights
(``index.combine``), ranked into tenths, **10 the least hardship**:

- ``schooling``: mean years of schooling of adults (``prom_escolaridad18``; higher is better);
- ``skilled``: the share of workers in managerial, professional and technical occupations (ISCO
  major groups 1 to 3, ``n_ciuo_1..3`` over ``n_ciuo_1..9``; the armed forces, group 0, left out
  of both): the usual stand-in for income in Chilean indices, which the census doesn't ask;
- ``unemployment``: ``n_desocupado`` over ``n_ocupado + n_desocupado`` (higher is worse).

Two indicators come from one measure each: education (schooling) and employment (unemployment).
Housing stands beside them, not in the index: overcrowded homes (``n_viv_hacinadas``), homes beyond
repair (``n_viv_irrecuperables``) and households sharing another's home (``n_hog_allegados``), over
the occupied homes and the households: the ISMT's own housing ingredients, on 2024 figures. Left out
everywhere: indigenous peoples, migrants and nationality, religion, disability, age, sex, marital
status and household make-up (protected characteristics). Zones of under 100 people (139) are not
ranked: their shares are a handful of people.

**Boundaries.** INE's Cartografía Censo 2024, the national GeoPackage, layer ``Zonal_CPV24``
(SIRGAS 2000, EPSG:4674, treated as WGS84 by ``ogr2ogr``'s reprojection): one polygon per urban
zone, ``ID_ZONA`` as a number, joined to the table's ``ID_ZONA`` (Santiago's region checked
2026-12-10: 1,865 polygons against 1,863 table rows).

**Names.** Zones are numbered: each is called after the nearest OpenStreetMap neighbourhood or
suburb (villas and poblaciones are mostly mapped so) within 1.5 km of its middle, with the commune
("Bellavista, Providencia"); failing that, the commune alone.

Licence (read on ``https://www.ine.gob.cl/terminos-de-uso-y-licencia-de-datos-abiertos``, research
2026-12-08): Creative Commons Attribution-ShareAlike 4.0 (CC BY-SA 4.0): what we derive from it (the
index, the zone tiles) is offered under the same licence.
"""

from __future__ import annotations

import csv
import io
import re
import zipfile
from collections.abc import Callable, Iterable, Iterator
from pathlib import Path

from ..sources import Source, fetch
from .index import HARDSHIP_LEVELS, Indicator, combine, deciles, geojson_features, index_meta, number, write_zones, zone_data

NATION = "cl"
CODE_KEY = "ID_ZONA"
NAME_KEY = "name"
MIN_PEOPLE = 100
#: fewer urban zones read than this is the wrong file
MIN_ZONES = 4_000

LICENCE = "CC BY-SA 4.0 (Instituto Nacional de Estadísticas)"
TERMS = "https://www.ine.gob.cl/terminos-de-uso-y-licencia-de-datos-abiertos"
CENSUS_PAGE = "https://censo2024.ine.gob.cl/resultados/"
BUCKET = "https://storage.googleapis.com/bktdescargascenso2024"
ZONE_TABLE = Source(
    key="cl/Base_zona_localidad_CPV24.zip",
    url=f"{BUCKET}/Datos_agregados/Base_zona_localidad_CPV24.zip",
    licence=LICENCE,
    attribution="INE, Censo de Población y Vivienda 2024, zone and locality table",
)
BOUNDARIES = Source(
    key="cl/Cartografia_censo2024_Pais.zip",
    url=f"{BUCKET}/Cartografia/GPKG/Cartografia_censo2024_Pais.zip",
    licence=LICENCE,
    attribution="INE, Cartografía Censo 2024 (zonas censales)",
)
LAYER = "Zonal_CPV24"

#: measure of the index -> whether higher is better
MEASURES: dict[str, bool] = {"schooling": True, "skilled": True, "unemployment": False}
#: the indicators made from one measure each
SINGLE: dict[str, tuple[str, bool]] = {"education": ("schooling", True), "employment": ("unemployment", False)}

INDICATORS = [
    Indicator("overall", "Economic hardship", "homearea.info index from INE's Censo 2024 figures", featured=True,
              chip="Hardship", scale=("Most hardship", "Least hardship"), ends=("Anywhere", "Only the lowest-hardship areas"),
              levels=tuple(HARDSHIP_LEVELS),
              help="Three figures about the people living in a census zone, weighted equally: how many years adults spent "
                   "at school, how many workers are managers, professionals or technicians, and unemployment. They come "
                   "from the 2024 census (INE). The census doesn't ask about income, so this stands in for it. "
                   "homearea.info puts the figures together; it is not an official index."),
    Indicator("education", "Education", "Promedio de años de escolaridad (18+), Censo 2024", featured=True,
              scale=("Least schooling", "Most schooling"), ends=("Anywhere", "Only the best-schooled areas"),
              help="The average years of schooling of people aged 18 and over, from the 2024 census (INE)."),
    Indicator("employment", "Employment", "Desocupados sobre fuerza de trabajo, Censo 2024",
              scale=("Most unemployment", "Least unemployment"), ends=("Anywhere", "Only the lowest-unemployment areas"),
              help="How many of the people who are working or looking for work are unemployed, from the 2024 census (INE)."),
    Indicator("housing", "Housing", "Viviendas hacinadas e irrecuperables, hogares allegados, Censo 2024",
              scale=("Poorest housing", "Best housing"), ends=("Anywhere", "Only the best-housed areas"),
              help="How many homes are overcrowded or beyond repair, and how many households live in someone else's home "
                   "for want of their own (allegados), from the 2024 census (INE), combined by homearea.info."),
]
DECILE_NOTE = ("Ranked among Chile's urban census zones (about 5,000, of a few thousand people each) on homearea.info's own index, "
               "made from INE's 2024 census figures: 1 is the tenth with the most economic hardship, 10 the least.")
COVERAGE_NOTE = ("Towns and cities only: the census zones cover the urban areas (16 million of Chile's 18.5 million people). "
                 "Villages and the countryside are counted in much smaller localities and aren't shaded.")


def table_rows(path: Path) -> Iterator[dict]:
    """The zone table's rows (``;``-separated, UTF-8 with a BOM), from the zip."""
    with zipfile.ZipFile(path) as z:
        member = next(n for n in z.namelist() if n.lower().endswith(".csv"))
        with z.open(member) as f:
            yield from csv.DictReader(io.TextIOWrapper(f, encoding="utf-8-sig", newline=""), delimiter=";")


def _n(r: dict, key: str) -> float:
    v = number(r.get(key))
    return v or 0.0


def zone_code(value) -> str:
    """``ID_ZONA`` as text: the table writes ``110101002``, the GeoPackage ``1340206001.0``."""
    if isinstance(value, (int, float)):
        return str(int(value))
    text = str(value or "").strip()
    return text[:-2] if text.endswith(".0") else text


def read_table(rows: Iterable[dict]) -> tuple[dict[str, dict[str, float]], dict[str, str]]:
    """``{measure: {zone: value}}`` (the index's three and the housing ones) and each zone's commune
    ("Providencia"), for urban zones of at least ``MIN_PEOPLE``."""
    out: dict[str, dict[str, float]] = {m: {} for m in (*MEASURES, "crowded", "beyond_repair", "allegados")}
    communes: dict[str, str] = {}
    for r in rows:
        if (r.get("AREA_C") or "").strip() != "1" or (r.get("CONTENEDOR_COMUNAL") or "0").strip() != "0":
            continue
        code = zone_code(r.get("ID_ZONA") or "")
        if not code.isdigit() or _n(r, "n_per") < MIN_PEOPLE:
            continue
        communes[code] = commune_name(r.get("COMUNA") or "")
        school = number(r.get("prom_escolaridad18"))
        if school is not None:
            out["schooling"][code] = school
        occupied = sum(_n(r, f"n_ciuo_{i}") for i in range(1, 10))
        if occupied > 0:
            out["skilled"][code] = sum(_n(r, f"n_ciuo_{i}") for i in (1, 2, 3)) / occupied
        force = _n(r, "n_ocupado") + _n(r, "n_desocupado")
        if force > 0:
            out["unemployment"][code] = _n(r, "n_desocupado") / force
        homes, households = _n(r, "n_vp_ocupada"), _n(r, "n_hog")
        if homes > 0:
            out["crowded"][code] = _n(r, "n_viv_hacinadas") / homes
            out["beyond_repair"][code] = _n(r, "n_viv_irrecuperables") / homes
        if households > 0:
            out["allegados"][code] = _n(r, "n_hog_allegados") / households
    if len(communes) < MIN_ZONES:
        raise RuntimeError(f"INE's zone table: only {len(communes)} urban zones read (expected about 5,000)")
    return out, communes


#: words written small inside a name
SMALL = frozenset({"de", "del", "la", "las", "los", "el", "y", "e", "a", "al", "en"})


def commune_name(text: str) -> str:
    """"ESTACIÓN CENTRAL" -> "Estación Central"; "PEDRO AGUIRRE CERDA"; "LLAY-LLAY" -> "Llay-Llay";
    "O'HIGGINS" -> "O'Higgins"."""
    words = re.sub(r"\s+", " ", text).strip().lower().split(" ")
    out = []
    for i, w in enumerate(words):
        if i and w in SMALL:
            out.append(w)
            continue
        out.append("-".join("'".join(p[:1].upper() + p[1:] for p in part.split("'")) for part in w.split("-")))
    return " ".join(out)


def ranked(values: dict[str, dict[str, float]]) -> dict[str, dict[str, int]]:
    out = {"overall": deciles(combine([(values[m], up) for m, up in MEASURES.items()], at_least=len(MEASURES)))}
    for ind, (measure, up) in SINGLE.items():
        out[ind] = deciles(values[measure], higher_is_better=up)
    out["housing"] = deciles(combine([(values[m], False) for m in ("crowded", "beyond_repair", "allegados")], at_least=3))
    return out


def gpkg(path: Path) -> Path:
    """The national GeoPackage, taken out of INE's zip once (GDAL reads a GeoPackage in a zip only
    slowly, through SQLite)."""
    dest = path.with_name("Cartografia_censo2024_Pais.gpkg")
    if not (dest.exists() and dest.stat().st_size > 0):
        tmp = dest.with_name(dest.name + ".partial")
        with zipfile.ZipFile(path) as z:
            member = next(n for n in z.namelist() if n.lower().endswith(".gpkg"))
            with z.open(member) as src, open(tmp, "wb") as dst:
                while chunk := src.read(1 << 20):
                    dst.write(chunk)
        tmp.replace(dest)
    return dest


def boundaries(path: Path) -> Iterator[dict]:
    """Urban zones in WGS84, ``ID_ZONA`` as text."""
    for f in geojson_features(gpkg(path), layer=LAYER, select=(CODE_KEY,)):
        f["properties"][CODE_KEY] = zone_code(f["properties"].get(CODE_KEY))
        yield f


#: the OSM places a zone may be named after
NAME_KINDS = ("neighbourhood", "quarter", "suburb")
NAME_KM = 1.5


def osm_places(pbf: Path) -> list[tuple[str, float, float]]:
    """Named neighbourhood and suburb nodes in an extract."""
    import osmium

    out = []
    fp = osmium.FileProcessor(str(pbf), osmium.osm.NODE).with_filter(osmium.filter.TagFilter(*(("place", k) for k in NAME_KINDS)))
    for o in fp:
        name = o.tags.get("name")
        if name and o.location.valid():
            out.append((name, o.location.lon, o.location.lat))
    return out


def named(features: Iterable[dict], communes: dict[str, str], namer: Callable[[float, float], str] | None) -> Iterator[dict]:
    """Each scored zone with a ``name``: the nearest OSM neighbourhood and the commune
    ("Bellavista, Providencia"), else the commune."""
    from shapely.geometry import shape

    for f in features:
        code = f["properties"][CODE_KEY]
        commune = communes.get(code)
        if commune is None:
            continue
        name = ""
        if namer is not None:
            pt = shape(f["geometry"]).representative_point()
            name = namer(pt.x, pt.y).strip()
        f["properties"][NAME_KEY] = f"{name}, {commune}" if name and name.lower() != commune.lower() else commune
        yield f


def meta(zones: int) -> dict:
    sources = [{"name": ZONE_TABLE.attribution, "licence": LICENCE, "url": CENSUS_PAGE},
               {"name": BOUNDARIES.attribution, "licence": LICENCE, "url": TERMS}]
    return index_meta(nations={NATION: ("Chile", zones)}, indicators=INDICATORS, decile_note=DECILE_NOTE,
                      coverage_note=COVERAGE_NOTE, sources=sources)


def build_zones(out_dir: Path, places: Callable[[], Iterable[tuple[str, float, float]]] | None = None) -> dict:
    """Write ``zones.pmtiles`` and ``zones-meta.json`` for Chile."""
    from .hk import nearest_place_namer

    values, communes = read_table(table_rows(fetch(ZONE_TABLE)))
    namer = nearest_place_namer(places(), NAME_KM) if places is not None else None
    feats = list(named(boundaries(fetch(BOUNDARIES)), communes, namer))
    names = {f["properties"][CODE_KEY]: f["properties"][NAME_KEY] for f in feats}
    data = zone_data(NATION, names, ranked(values))
    return write_zones(out_dir, feats, data, CODE_KEY, NAME_KEY, lambda counts: meta(counts[NATION]))
