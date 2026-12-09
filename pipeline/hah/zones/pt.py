"""Portugal's neighbourhood measure: homearea.info's own index of economic hardship per parish
(freguesia), from the 2021 census and tax-return income published by Statistics Portugal (INE)
(2026-12-09).

**No published index to use.** Andrew's rule (2026-12-08) is to use a public deprivation index
wherever one exists. Portugal's only small-area one is the Portuguese version of the European
Deprivation Index (EDI-PT, Ribeiro et al., figshare 7188554): built from the **2011** census on the
2011 census sections (18,084); the public file has a score per parish on 2020 codes. Fifteen years
old, it is too old to show, as Spain's 2011 index was (``zones/es.py``); it agrees loosely with ours
(Spearman 0.33 over 2,872 parishes, 2026-12-09). INE publishes no
index of its own. So this is our index, made the way ``es.py`` and ``acs.py`` make theirs
(``index.combine``): never call it INE's.

**Why parishes.** The 2021 census's small areas (sections, about 725 people; subsections, about
45) carry only counts of buildings, dwellings, households and people by sex and age: no education,
employment or income (the 2011 edition had them). Those figures are published per parish: 3,092
freguesias, 2,874 of them on the mainland, from a few dozen people to 70,000 (Lisbon's 24 and
Porto's 7 are the large ones). Coarse in the two big cities; the help text says so.

**Sources**, all INE, CC BY 4.0 (INE's terms; "cc-by" on each indicator's dados.gov.pt entry),
read through INE's keyless indicator service (``pindica.jsp``), each response kept under
``hah-data-cache/pt/ine/``:

- ``0012328`` unemployment rate, Census 2021 (both sexes)
- ``0012316`` share of residents with a completed higher-education degree, Census 2021
- ``0012315`` share of residents who completed at least lower secondary school (3º ciclo do
  ensino básico, nine years), Census 2021
- ``0012480`` households in overcrowded conventional dwellings, over ``0012470`` households in
  conventional dwellings of usual residence (both "Total"), Census 2021
- ``0012749`` median gross income declared per taxpayer, 2024 (tax returns). INE publishes it for
  parishes with 2,000 taxpayers or more (787 of 3,092); every other parish takes its
  municipality's (all 308 are published). Said in the help text.
- Boundaries: the BGRI 2021 (INE's census geography, mainland file ``BGRI21_CONT``), its
  subsections dissolved by parish code (``DTMNFR21``, the same six digits as the indicators'
  ``geocod``), with their people summed.

**The index** (decisions by this session, for the owner to check): the five measures, each
standardised across the mainland's parishes, turned so that higher is better and averaged with
equal weights; a parish needs four (``MIN_MEASURES``). Parishes are ranked into tenths among the
mainland's, **10 the least hardship**. Four more indicators come from one measure each: income,
education (lower secondary), employment (unemployment) and housing (overcrowding).

**Protected characteristics.** None is an ingredient. Not requested at all: INE's indicators by
nationality, religion, disability ("difficulties", 0012329/0012330), age group, marital status or
household type. "Residents" are the census's own population. Borderline, kept: education falls
with age across a population (older people went to school for fewer years), so the two education
measures lean a little against parishes with many old people, as in Spain's.

**Scope:** the mainland. Madeira and the Azores (codes 3x and 4x) are left out of the region
(``regions/pt.py``) and out of the ranking.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import time
from collections.abc import Iterable, Iterator
from pathlib import Path

import requests

from ..sources import USER_AGENT, Source, cache_dir, fetch
from .acs import HARDSHIP_LEVELS
from .index import Indicator, combine, deciles, index_meta, write_zones, zone_data

NATION = "pt"
CODE_KEY = "DTMNFR21"
MIN_MEASURES = 4
#: seconds between two requests to INE's service
PAUSE_S = 1.0
#: the mainland's districts are 01-18; Madeira's 31-32, the Azores' 41-49
MAINLAND = tuple(f"{d:02d}" for d in range(1, 19))

INE_LICENCE = "CC BY 4.0"
INE_TERMS_URL = "https://www.ine.pt/xportal/xmain?xpid=INE&xpgid=ine_cont_inst&INST=3585857"
INE_API = "https://www.ine.pt/ine/json_indicador/pindica.jsp?op=2&varcd={code}&Dim1=S7A{year}{dims}&lang=PT"
CENSUS_URL = "https://censos.ine.pt"

#: indicator code -> (our name, year, extra dimensions asked for)
SERIES: dict[str, tuple[str, int, str]] = {
    "0012328": ("unemployment", 2021, "&Dim3=T"),
    "0012316": ("degree", 2021, "&Dim3=T"),
    "0012315": ("lower_secondary", 2021, "&Dim3=T"),
    "0012480": ("overcrowded_households", 2021, "&Dim3=T"),
    "0012470": ("households", 2021, "&Dim3=T"),
    "0012749": ("median_income", 2024, ""),
}
INCOME_YEAR = SERIES["0012749"][1]

#: measure of the index -> whether higher is better
MEASURES: dict[str, bool] = {
    "median_income": True,
    "unemployment": False,
    "degree": True,
    "lower_secondary": True,
    "overcrowding": False,
}
#: the indicators made from one measure each
SINGLE: dict[str, tuple[str, bool]] = {"income": ("median_income", True), "education": ("lower_secondary", True),
                                       "employment": ("unemployment", False), "housing": ("overcrowding", False)}

BGRI = Source(
    key="pt/BGRI21_CONT.zip",
    url="https://mapas.ine.pt/download/filesGPG/2021/BGRI21_CONT.zip",
    licence="Public access without restrictions (mapas.ine.pt/metadados/bgri.html); INE's terms: CC BY 4.0",
    attribution="INE, Base Geográfica de Referenciação de Informação (BGRI) 2021, mainland",
)
PARISHES_KEY = "pt/bgri2021-freguesias.geojsonseq"

INDICATORS = [
    Indicator("overall", "Economic hardship", "homearea.info index from INE figures (Census 2021, income 2024)", featured=True,
              chip="Hardship", scale=("Most hardship", "Least hardship"), ends=("Anywhere", "Only the lowest-hardship areas"),
              help="Five figures about the people living in a parish (freguesia), weighted equally: typical income, "
                   "unemployment, how many adults finished secondary school or have a degree, and how many households "
                   "live in overcrowded homes. They come from Portugal's statistics office, INE (the 2021 census, and "
                   f"tax returns for {INCOME_YEAR}). Parishes are compared with the rest of mainland Portugal. A parish "
                   "can be large: Lisbon has 24 and Porto 7, so each is one value across many streets. homearea.info "
                   "puts the figures together; it is not an official index."),
    Indicator("income", "Income", f"Valor mediano do rendimento bruto declarado por sujeito passivo, {INCOME_YEAR}", featured=True,
              scale=("Lowest incomes", "Highest incomes"), ends=("Anywhere", "Only the highest-income areas"),
              help=f"The middle income declared on tax returns in {INCOME_YEAR}, before tax. INE publishes it for parishes "
                   "with at least 2,000 taxpayers; a smaller parish takes its municipality's figure."),
    Indicator("education", "Education", "Proporção da população com pelo menos o 3º ciclo do ensino básico", featured=True,
              scale=("Fewest qualifications", "Most qualifications"), ends=("Anywhere", "Only the most qualified areas"),
              help="How many residents finished at least nine years of school (the 3º ciclo). From the 2021 census of "
                   "Portugal's statistics office, INE."),
    Indicator("employment", "Employment", "Taxa de desemprego",
              scale=("Most unemployment", "Least unemployment"), ends=("Anywhere", "Only the lowest-unemployment areas"),
              help="How many of the people who are working or looking for work are unemployed. From the 2021 census of "
                   "Portugal's statistics office, INE."),
    Indicator("housing", "Overcrowding", "Agregados em alojamentos sobrelotados",
              scale=("Most overcrowding", "Least overcrowding"), ends=("Anywhere", "Only the least overcrowded areas"),
              help="How many households live in a home with fewer rooms than they need. From the 2021 census of "
                   "Portugal's statistics office, INE."),
]

DECILE_NOTE = ("Ranked among the parishes (freguesias) of mainland Portugal (2,874, from a few dozen people to 70,000) on "
               "homearea.info's own index, made from INE's 2021 census and 2024 income figures: 1 is the tenth with the most "
               "economic hardship, 10 the least.")
COVERAGE_NOTE = ("Economic hardship is only measured inside mainland Portugal. Spain is left out when you use it, and so are "
                 "Madeira and the Azores (not part of this map yet).")


# ---- INE's indicator service ---------------------------------------------------------------------
def series_path(code: str) -> Path:
    return cache_dir() / f"pt/ine/{code}-{SERIES[code][1]}.json"


def ine_series(code: str, *, get=None, pause: float = PAUSE_S) -> list[dict]:
    """The rows of one indicator for its year, every place level (cached)."""
    path = series_path(code)
    if not (path.exists() and path.stat().st_size > 0):
        name, year, dims = SERIES[code]
        url = INE_API.format(code=code, year=year, dims=dims)
        get = get or (lambda u: requests.get(u, headers={"User-Agent": USER_AGENT}, timeout=300))
        for attempt in range(4):
            r = get(url)
            if getattr(r, "status_code", 200) == 200:
                body = r.json()
                break
            time.sleep(pause * (attempt + 2) * 5)
        else:
            raise RuntimeError(f"INE {code}: HTTP {r.status_code}")
        item = body[0] if isinstance(body, list) else body
        if "Dados" not in item:
            raise RuntimeError(f"INE {code}: no data in the answer ({str(item)[:200]})")
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(path.name + ".partial")
        tmp.write_text(json.dumps(item, ensure_ascii=False))
        tmp.replace(path)
        time.sleep(pause)
    item = json.loads(path.read_text())
    return [row for rows in item["Dados"].values() for row in rows]


def _value(row: dict) -> float | None:
    try:
        return float(row["valor"])
    except (KeyError, TypeError, ValueError):
        return None


def parse_series(rows: Iterable[dict]) -> tuple[dict[str, float], dict[str, float], dict[str, str], dict[str, str]]:
    """(per parish, per municipality, parish names, municipality names) from an indicator's rows.
    A census indicator's ``geocod`` is the code itself (parish six digits, municipality four); an
    income one's has its NUTS III code in front ("1A0110656", "1A01106"): the last six or four."""
    parish: dict[str, float] = {}
    mun: dict[str, float] = {}
    pnames: dict[str, str] = {}
    mnames: dict[str, str] = {}
    for row in rows:
        geo = str(row.get("geocod") or "")
        if len(geo) in (6, 9):
            code, into, names = geo[-6:], parish, pnames
        elif len(geo) in (4, 7):
            code, into, names = geo[-4:], mun, mnames
        else:
            continue
        if not code.isdigit():
            continue
        names[code] = str(row.get("geodsg") or "").strip()
        v = _value(row)
        if v is not None:
            into[code] = v
    return parish, mun, pnames, mnames


def figures(*, get=None, pause: float = PAUSE_S) -> tuple[dict[str, dict[str, float]], dict[str, str]]:
    """``{measure: {parish: value}}`` for the mainland's parishes, and each parish's name as
    "Arroios, Lisboa" (the parish, then its municipality)."""
    raw = {}
    pnames: dict[str, str] = {}
    mnames: dict[str, str] = {}
    income_mun: dict[str, float] = {}
    for code, (name, _, _) in SERIES.items():
        parish, mun, pn, mn = parse_series(ine_series(code, get=get, pause=pause))
        raw[name] = parish
        pnames.update({k: v for k, v in pn.items() if v})
        mnames.update({k: v for k, v in mn.items() if v})
        if name == "median_income":
            income_mun = mun
    mainland = {c for c in pnames if c[:2] in MAINLAND}
    out: dict[str, dict[str, float]] = {m: {} for m in MEASURES}
    for c in mainland:
        inc = raw["median_income"].get(c, income_mun.get(c[:4]))
        if inc is not None:
            out["median_income"][c] = inc
        for m in ("unemployment", "degree", "lower_secondary"):
            if c in raw[m]:
                out[m][c] = raw[m][c]
        h, o = raw["households"].get(c), raw["overcrowded_households"].get(c)
        if h and o is not None:
            out["overcrowding"][c] = 100.0 * o / h
    names = {c: (f"{pnames[c]}, {mnames[c[:4]]}" if mnames.get(c[:4]) and mnames[c[:4]] != pnames[c] else pnames[c]) for c in mainland}
    return out, names


def hardship_scores(values: dict[str, dict[str, float]]) -> dict[str, float]:
    return combine([(values[m], up) for m, up in MEASURES.items()], at_least=MIN_MEASURES)


def ranked(values: dict[str, dict[str, float]]) -> dict[str, dict[str, int]]:
    out = {"overall": deciles(hardship_scores(values))}
    for ind, (measure, up) in SINGLE.items():
        out[ind] = deciles(values[measure], higher_is_better=up)
    return out


# ---- boundaries ----------------------------------------------------------------------------------
def _layer(gpkg: str) -> str:
    """The first layer of a GeoPackage (BGRI21_CONT's is named like the file)."""
    out = subprocess.run(["ogrinfo", "-q", "-ro", gpkg], check=True, capture_output=True, text=True).stdout
    for line in out.splitlines():
        if ":" in line and line.split(":")[0].strip().isdigit():
            return line.split(":", 1)[1].strip().split(" (")[0]
    raise RuntimeError(f"{gpkg}: no layer")


def parishes(*, refresh: bool = False) -> Path:
    """The mainland's 2021 parishes as WGS84 GeoJSON lines (``DTMNFR21``, ``people``), dissolved
    once with ogr2ogr from the BGRI's subsections (repaired first, simplified by 5 m)."""
    dest = cache_dir() / PARISHES_KEY
    if dest.exists() and dest.stat().st_size > 0 and not refresh:
        return dest
    if not shutil.which("ogr2ogr"):
        raise RuntimeError("ogr2ogr (GDAL) is needed to read the BGRI: brew install gdal")
    zipped = fetch(BGRI)
    import zipfile

    with zipfile.ZipFile(zipped) as z:
        member = next(n for n in z.namelist() if n.lower().endswith(".gpkg"))
    gpkg = f"/vsizip/{zipped}/{member}"
    layer = _layer(gpkg)
    sql = (f"SELECT {CODE_KEY}, SUM(N_INDIVIDUOS) AS people, "
           f"ST_SimplifyPreserveTopology(ST_Union(ST_MakeValid(geom)), 5) AS geometry FROM \"{layer}\" GROUP BY {CODE_KEY}")
    tmp = dest.with_name(dest.name + ".partial")
    tmp.unlink(missing_ok=True)
    dest.parent.mkdir(parents=True, exist_ok=True)
    try:
        subprocess.run(["ogr2ogr", "-f", "GeoJSONSeq", str(tmp), gpkg, "-dialect", "SQLite", "-sql", sql, "-t_srs", "EPSG:4326",
                        "-nlt", "PROMOTE_TO_MULTI", "-lco", "COORDINATE_PRECISION=6"], check=True)
        tmp.replace(dest)
    finally:
        tmp.unlink(missing_ok=True)
    return dest


def parish_features() -> Iterator[dict]:
    with open(parishes(), encoding="utf-8") as f:
        for line in f:
            line = line.strip().lstrip("\x1e")
            if not line:
                continue
            feature = json.loads(line)
            if not feature.get("geometry"):
                raise RuntimeError(f"parish {feature['properties'].get(CODE_KEY)} has no outline: delete {PARISHES_KEY} and rebuild")
            yield feature


def meta(zones: int) -> dict:
    sources = [
        {"name": f"INE, Censos 2021 (unemployment, education, overcrowding) and Rendimento ao nível local {INCOME_YEAR}",
         "licence": INE_LICENCE, "url": INE_TERMS_URL},
        {"name": BGRI.attribution, "licence": BGRI.licence, "url": "https://mapas.ine.pt"},
    ]
    m = index_meta(nations={NATION: ("mainland Portugal", zones)}, indicators=INDICATORS, decile_note=DECILE_NOTE,
                   coverage_note=COVERAGE_NOTE, sources=sources)
    m["indicators"][0]["words"]["levels"] = [dict(level) for level in HARDSHIP_LEVELS]
    return m


def build_zones(out_dir: Path) -> dict:
    """Write ``zones.pmtiles`` and ``zones-meta.json`` for mainland Portugal."""
    values, names = figures()
    data = zone_data(NATION, names, ranked(values))
    return write_zones(out_dir, parish_features(), data, CODE_KEY, None, lambda counts: meta(counts[NATION]))
