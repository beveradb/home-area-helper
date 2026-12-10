"""Mexico's neighbourhood measure: CONAPO's urban marginalisation index 2020 (Índice de
marginación urbana), per urban AGEB, as published (2026-12-09).

**Why this index.** Andrew, 2026-12-08: "if there's a public deprivation index dataset which can be
used, we should use it". The Consejo Nacional de Población publishes one score per urban AGEB
(an INEGI census tract: a few blocks to a few dozen, median 1,512 people) from the 2020 census:
50,790 AGEBs in all 32 states, 98.9 million of Mexico's 126 million people. Its eleven ingredients
are all shares of people or homes: children of 6 to 14 not at school, people of 15 or over without
basic education, people without the right to health services, homes without drainage, electricity,
piped water, a fridge, internet or a mobile phone, earth floors, and overcrowding. **No protected
characteristic** (no ethnicity, indigenous language, religion, disability or family status), so no
caution. The age band in the first one picks out school-age children; it measures schooling.

**Direction and tenths.** The 2020 edition uses the DP2 distance method: a **higher ``IM_2020``
means less marginalised** (53.5 to 128.0; the five grades "Muy alto" to "Muy bajo" are bands of
it). CONAPO publishes the score and the grades, not tenths: the score is ranked into tenths here,
10 the least marginalised, as for every region.

**Beside it, from the same file**: two of the eleven shares, combined here (``index.combine``:
standardised, equal weights, higher better), for people who care about one side of it: education
(children not at school, adults without basic education) and housing (no drainage, electricity or
piped water, earth floors, overcrowding). These two are homearea.info's own sums of CONAPO's
published shares.

**Where it stops.** Urban AGEBs only: rural Mexico (localities under 2,500 people) has CONAPO's
locality index on another scale, which can't be ranked with this one, and is left unshaded. The
help text says so.

**Boundaries.** INEGI's Marco Geoestadístico of the 2020 census (``mg_2020_integrado``), layer
``00a`` (urban and rural AGEBs), urban ones (``Ambito = 'Urbana'``), in INEGI's Lambert conformal
conic (EPSG:6372, read from the ``.prj``). ``CVEGEO`` (13 characters, the last may be a letter)
joins ``CVE_AGEB``: 50,790 of 50,790 (research, 2026-12-08). Later editions renumber AGEBs: use
2020's to match the index.

**Names.** AGEBs are numbered, not named: each zone is called after the nearest OpenStreetMap
neighbourhood or suburb (most colonias are mapped as one) within 1.5 km of its middle, with the
municipality; failing that, its locality and municipality as CONAPO names them.

Licences: CONAPO's files are open data on gob.mx ("Libre Uso MX": free use with attribution;
the terms page itself not read). INEGI's "Términos de libre uso" (read 2026-12-08): copy, publish,
adapt and use commercially, crediting "Fuente: INEGI".
"""

from __future__ import annotations

import re
import zipfile
from collections.abc import Callable, Iterable, Iterator
from pathlib import Path

from ..sources import Source, fetch
from .index import HARDSHIP_LEVELS, Indicator, combine, deciles, geojson_features, index_meta, number, write_zones, zone_data

NATION = "mx"
CODE_KEY = "CVEGEO"
NAME_KEY = "name"
SHEET = "IMU_2020"

CONAPO_PAGE = "https://www.gob.mx/conapo/documentos/indices-de-marginacion-2020-284372"
IMU = Source(
    key="mx/IMU_2020.zip",
    url="https://conapo.segob.gob.mx/work/models/CONAPO/Datos_Abiertos/Marginacion/IMU_2020.zip",
    licence="Libre Uso MX (gob.mx open data: free use with attribution)",
    attribution="CONAPO, Índice de marginación urbana 2020 (estimates from INEGI's Censo de Población y Vivienda 2020)",
)
INEGI_TERMS = "https://www.inegi.org.mx/inegi/terminos.html"
BOUNDARIES = Source(
    key="mx/mg_2020_integrado.zip",
    url="https://www.inegi.org.mx/contenidos/productos/prod_serv/contenidos/espanol/bvinegi/productos/geografia/"
        "marcogeo/889463807469/mg_2020_integrado.zip",
    licence="INEGI Términos de libre uso (free use, commercial too, credit \"Fuente: INEGI\")",
    attribution="Fuente: INEGI, Marco Geoestadístico, Censo de Población y Vivienda 2020",
)

#: the shares in each of our two sub-measures (all "more is worse")
EDUCATION = ("P6A14NAE", "SBASC")
HOUSING = ("OVSDE", "OVSEE", "OVSAE", "OVPT", "OVHAC")

INDICATORS = [
    Indicator("overall", "Marginalisation", "Índice de marginación urbana 2020 (CONAPO)", featured=True,
              chip="Marginalisation", scale=("Most marginalised", "Least marginalised"),
              ends=("Anywhere", "Only the least marginalised areas"), levels=tuple(HARDSHIP_LEVELS),
              help="The National Population Council's urban marginalisation index (CONAPO, 2020): one score per census "
                   "tract (AGEB) from eleven census measures: schooling, health cover, drainage, electricity, piped "
                   "water, earth floors, overcrowding, and homes without a fridge, internet or a mobile phone. Each "
                   "tract is compared with every other town and city tract in Mexico. Rural areas aren't scored."),
    Indicator("education", "Education", "Children 6 to 14 not at school; people 15 or over without basic education (CONAPO 2020)",
              scale=("Least schooling", "Most schooling"), ends=("Anywhere", "Only the best-schooled areas"),
              help="How many children of 6 to 14 are not at school and how many people of 15 or over did not finish "
                   "basic education (secundaria), from the 2020 census figures in CONAPO's index, combined by "
                   "homearea.info."),
    Indicator("housing", "Housing", "Homes without drainage, electricity or piped water; earth floors; overcrowding (CONAPO 2020)",
              scale=("Poorest housing", "Best housing"), ends=("Anywhere", "Only the best-housed areas"),
              help="How many homes lack drainage, electricity or piped water, have earth floors or are overcrowded, from "
                   "the 2020 census figures in CONAPO's index, combined by homearea.info."),
]
DECILE_NOTE = ("Ranked among Mexico's 50,790 urban census tracts (AGEBs) on CONAPO's 2020 marginalisation score: 1 is the "
               "most marginalised tenth and 10 the least. CONAPO publishes the score in five grades; homearea.info ranks "
               "it into tenths.")
COVERAGE_NOTE = ("Towns and cities only: CONAPO scores urban census tracts (98.9 million of Mexico's 126 million people). "
                 "Villages and the countryside are scored on another scale and aren't shaded.")


def imu_rows(path: Path) -> Iterator[list]:
    """The data sheet's rows (the first is the header), from the zipped ``.xls`` (old Excel: xlrd)."""
    import xlrd

    with zipfile.ZipFile(path) as z:
        member = next(n for n in z.namelist() if n.lower().endswith(".xls"))
        data = z.read(member)
    book = xlrd.open_workbook(file_contents=data, on_demand=True)
    sheet = book.sheet_by_name(SHEET)
    for i in range(sheet.nrows):
        yield sheet.row_values(i)


def read_imu(rows: Iterable[list]) -> dict[str, dict]:
    """``{CVE_AGEB: {"name", "score", <the eleven shares>}}``. Codes are text, 13 characters
    (the last may be a letter: ``010010001006A``)."""
    it = iter(rows)
    header = [str(h).strip() for h in next(it)]
    col = {h: i for i, h in enumerate(header)}
    out: dict[str, dict] = {}
    for r in it:
        code = str(r[col["CVE_AGEB"]]).strip().upper()
        score = number(r[col["IM_2020"]])
        if len(code) != 13 or score is None:
            continue
        rec = {"name": zone_name(str(r[col["NOM_LOC"]]), str(r[col["NOM_MUN"]]), str(r[col["NOM_ENT"]])), "score": score}
        for k in (*EDUCATION, *HOUSING):
            if k in col:
                v = number(r[col[k]])
                if v is not None:
                    rec[k] = v
        out[code] = rec
    if len(out) < 40_000:
        raise RuntimeError(f"CONAPO's file: only {len(out)} urban AGEBs read (expected 50,790)")
    return out


def zone_name(loc: str, mun: str, state: str) -> str:
    """"Iztapalapa, Ciudad de México"; "Tlaquepaque, San Pedro Tlaquepaque, Jalisco"."""
    loc, mun, state = loc.strip(), mun.strip(), state.strip()
    parts = [loc] if loc == mun or not mun else [loc, mun]
    if state and state != parts[-1]:
        parts.append(state)
    return ", ".join(p for p in parts if p)


def ranked(imu: dict[str, dict]) -> dict[str, dict[str, int]]:
    """The score (higher less marginalised) into tenths, and our two sub-measures."""
    out = {"overall": deciles({code: r["score"] for code, r in imu.items()})}
    for ind, keys in (("education", EDUCATION), ("housing", HOUSING)):
        measures = [({code: r[k] for code, r in imu.items() if k in r}, False) for k in keys]
        out[ind] = deciles(combine(measures, at_least=len(keys)))
    return out


def boundaries(path: Path) -> Iterator[dict]:
    """Urban AGEBs from the 2020 frame, in WGS84 (``CVEGEO``)."""
    yield from geojson_features(ageb_shapefile(path), select=(CODE_KEY,), where="Ambito = 'Urbana'")


def ageb_shapefile(path: Path) -> Path:
    """The AGEB layer's files (``conjunto_de_datos/00a.*``), taken out of INEGI's zip once: GDAL can't
    open the zip as a whole (dozens of layers in its folders, file names in a legacy encoding)."""
    folder = path.with_name("mg_2020_00a")
    shp = folder / "00a.shp"
    if not (shp.exists() and shp.stat().st_size > 0):
        folder.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(path) as z:
            for name in z.namelist():
                if name.startswith("conjunto_de_datos/00a."):
                    tmp = folder / (name.rsplit("/", 1)[1] + ".partial")
                    with z.open(name) as src, open(tmp, "wb") as dst:
                        while chunk := src.read(1 << 20):
                            dst.write(chunk)
                    tmp.replace(folder / name.rsplit("/", 1)[1])
    return shp


#: the OSM places a zone may be named after (colonias are mostly neighbourhoods or suburbs)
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


_COLONIA = re.compile(r"^(?:col\.?|colonia)\s+", re.I)


def named(features: Iterable[dict], imu: dict[str, dict], namer: Callable[[float, float], str] | None) -> Iterator[dict]:
    """Each feature with a ``name``: the nearest OSM colonia and the municipality ("Roma Norte,
    Cuauhtémoc"), else CONAPO's locality and municipality."""
    from shapely.geometry import shape

    for f in features:
        code = f["properties"][CODE_KEY]
        rec = imu.get(code)
        if rec is None:
            continue
        name = ""
        if namer is not None:
            pt = shape(f["geometry"]).representative_point()
            name = _COLONIA.sub("", namer(pt.x, pt.y)).strip()
        if name:
            place = rec["name"].split(", ")
            name = f"{name}, {place[0]}" if place and place[0].lower() != name.lower() else name
        f["properties"][NAME_KEY] = name or rec["name"]
        yield f


def meta(zones: int) -> dict:
    sources = [{"name": IMU.attribution, "licence": IMU.licence, "url": CONAPO_PAGE},
               {"name": BOUNDARIES.attribution, "licence": BOUNDARIES.licence, "url": INEGI_TERMS}]
    return index_meta(nations={NATION: ("Mexico", zones)}, indicators=INDICATORS, decile_note=DECILE_NOTE,
                      coverage_note=COVERAGE_NOTE, sources=sources)


def build_zones(out_dir: Path, places: Callable[[], Iterable[tuple[str, float, float]]] | None = None) -> dict:
    from .hk import nearest_place_namer

    imu = read_imu(imu_rows(fetch(IMU)))
    namer = nearest_place_namer(places(), NAME_KM) if places is not None else None
    feats = list(named(boundaries(fetch(BOUNDARIES)), imu, namer))
    names = {f["properties"][CODE_KEY]: f["properties"][NAME_KEY] for f in feats}
    data = zone_data(NATION, names, ranked(imu))
    return write_zones(out_dir, feats, data, CODE_KEY, NAME_KEY, lambda counts: meta(counts[NATION]))

