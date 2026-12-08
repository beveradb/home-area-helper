"""France's neighbourhood measure: homearea.info's own economic-hardship index per IRIS, made
from INSEE's open tables (2026-12-08). Metropolitan France with Corsica.

France publishes no deprivation index with domains. The two published ones are single scores:
FDep (communes only) and F-EDI (per IRIS, but four of its ten ingredients are protected
characteristics: households of six or more, single-parent households, foreign nationality,
unmarried people; they cannot be taken out of one score, so it is not used). So this is our
index, made the way ``acs.py`` makes the US one (``index.combine``): never call it INSEE's.

The area is the **IRIS** (INSEE's "îlots regroupés pour l'information statistique"): towns of
10,000 people or more, and most of 5,000 to 10,000, are cut into IRIS of about 2,000 residents;
every other commune is one IRIS. 48,569 in metropolitan France (geography of 1 January 2024).

**The index** (decisions by the lead session, 2026-12-08, for the owner to check). Four
measures, each standardised across France's IRIS, turned so that higher is better, and averaged
with equal weights; an IRIS needs at least three of them (``MIN_MEASURES``). IRIS are then
ranked into tenths among metropolitan France's, **10 the least hardship**.

- ``living_standard``: the mean standard of living (disposable income per consumption unit,
  winsorised by INSEE), euros a year: ``sum(ind_snv) / sum(ind)`` over the cells of the Filosofi
  2021 200 m grid whose centre is in the IRIS
- ``poverty``: households below the poverty line (60% of the median standard of living) as a
  share of households: ``sum(men_pauv) / sum(men)`` over the same cells
- ``unemployment``: the unemployed as a share of the active population aged 15 to 64, census
  2022 (``P22_CHOM1564 / P22_ACT1564``)
- ``no_diploma``: people aged 15 or over and out of education with no diploma, or at most the
  primary certificate, as a share of them, census 2022 (``P22_NSCOL15P_DIPLMIN / P22_NSCOL15P``)

Three of them are also indicators on their own: ``income`` (the mean standard of living),
``employment`` (unemployment) and ``education`` (no diploma). Income counts twice in the overall
index (its level and the share of households in poverty): it is half of it.

**Why the grid for income.** Filosofi's own IRIS file has a median for only 14,490 IRIS (towns of
5,000 or more), and its commune file has no poverty rate outside the big communes and nothing at
all for 3,600 small ones. The 200 m grid covers every inhabited cell of the country with the
same four counts, so one method serves everywhere. Each cell goes to the IRIS its centre falls
in (the cell's corner is in its identifier, in EPSG:3035); a cell whose centre is just outside
every IRIS (the coast, the border) goes to the nearest one within ``NEAR_DEG``. Cells with fewer
than 11 households carry values INSEE has imputed from their neighbours (four cells in five,
holding one person in five): summing to IRIS smooths that out. ``income_check`` compares the
result with Filosofi's published IRIS medians.

**Missing figures.** A rate over fewer than ``MIN_BASE`` people or households is *missing*, not
zero: the census counts of an IRIS are estimates from a sample in the larger communes. An IRIS
with fewer than three measures has no index and is left out of the layer (activity zones, and
communes of a few dozen people).

**Protected characteristics.** Nothing about age, sex, household type, nationality or origin is
an ingredient. Not read at all: the grid's age bands (``ind_0_3`` … ``ind_80p``), its
single-parent households (``men_fmp``) and household sizes (``men_1ind``, ``men_5ind``); the
census tables' breakdowns by sex (``P22_H…``, ``P22_F…``) and by age band, and the census's
population and household tables (nationality, immigrants, family types), which are not
downloaded. "Aged 15 to 64" and "aged 15 or over and out of education" appear only as the
denominators INSEE gives for unemployment and diplomas. Borderline, kept: the share with no
diploma falls with each generation, so the education measure leans against areas with many old
people (as Finland's does).

Vintages: the grid is incomes of 2021 (the last Filosofi vintage: INSEE did not produce 2022),
placed by coordinates, so its commune geography doesn't matter; the census is 2022 in the
geography of 1 January 2024, which is the boundaries' (IGN and INSEE's Contours… IRIS, edition
2024). Everything is under the Licence Ouverte / Open Licence 2.0 (Etalab), read on INSEE's
legal page and data.gouv.fr's record of the boundaries: credit "Insee" and "IGN" with the date.
"""

from __future__ import annotations

import csv
import io
import re
import shutil
import subprocess
import zipfile
from collections.abc import Iterable, Iterator
from pathlib import Path

import numpy as np

from ..sources import Source, cache_dir, fetch
from .acs import HARDSHIP_LEVELS
from .index import Indicator, combine, deciles, geojson_features, index_meta, number, write_zones, zone_data

NATION = "fr"
CODE_KEY = "code_iris"  # "751010102": the commune's five characters and the IRIS's four ("0000": the whole commune)
MIN_MEASURES = 3
#: the fewest people or households a rate is worked out over
MIN_BASE = 30
#: how far outside every IRIS a cell's centre may be and still go to the nearest (about 500 m)
NEAR_DEG = 0.005
LICENCE = "Licence Ouverte / Open Licence 2.0 (Etalab)"

GRID = Source(
    key="fr/Filosofi2021_carreaux_200m_csv.zip",
    url="https://www.insee.fr/fr/statistiques/fichier/8735162/Filosofi2021_carreaux_200m_csv.zip",
    licence=LICENCE,
    attribution="Insee, Filosofi 2021, données carroyées à 200 m (revenus, pauvreté et niveau de vie)",
)
GRID_PAGE = "https://www.insee.fr/fr/statistiques/8735162"
ACTIVITY = Source(
    key="fr/base-ic-activite-residents-2022_csv.zip",
    url="https://www.insee.fr/fr/statistiques/fichier/8647006/base-ic-activite-residents-2022_csv.zip",
    licence=LICENCE,
    attribution="Insee, Recensement de la population 2022, base infracommunale (IRIS): activité des résidents",
)
ACTIVITY_PAGE = "https://www.insee.fr/fr/statistiques/8647006"
DIPLOMAS = Source(
    key="fr/base-ic-diplomes-formation-2022_csv.zip",
    url="https://www.insee.fr/fr/statistiques/fichier/8647010/base-ic-diplomes-formation-2022_csv.zip",
    licence=LICENCE,
    attribution="Insee, Recensement de la population 2022, base infracommunale (IRIS): diplômes et formation",
)
DIPLOMAS_PAGE = "https://www.insee.fr/fr/statistiques/8647010"
CONTOURS = Source(
    key="fr/CONTOURS-IRIS_3-0__GPKG_LAMB93_FXX_2024-01-01.7z",
    url=("https://data.geopf.fr/telechargement/download/CONTOURS-IRIS/CONTOURS-IRIS_3-0__GPKG_LAMB93_FXX_2024-01-01/"
         "CONTOURS-IRIS_3-0__GPKG_LAMB93_FXX_2024-01-01.7z"),
    licence=LICENCE,
    attribution="IGN et Insee, Contours… IRIS, édition 2024",
)
CONTOURS_PAGE = "https://geoservices.ign.fr/contoursiris"
#: only for ``income_check``: Filosofi's own figures for the IRIS of towns of 5,000 people or more
FILOSOFI_IRIS = Source(
    key="fr/BASE_TD_FILO_IRIS_2021_DISP_CSV.zip",
    url="https://www.insee.fr/fr/statistiques/fichier/8229323/BASE_TD_FILO_IRIS_2021_DISP_CSV.zip",
    licence=LICENCE,
    attribution="Insee, Filosofi 2021, revenus et pauvreté des ménages à l'IRIS (revenus disponibles)",
)

#: measure -> whether higher is better
MEASURES: dict[str, bool] = {
    "living_standard": True,
    "poverty": False,
    "unemployment": False,
    "no_diploma": False,
}
#: the indicators made from one measure each
SINGLE: dict[str, str] = {"income": "living_standard", "employment": "unemployment", "education": "no_diploma"}

INDICATORS = [
    Indicator("overall", "Economic hardship", "homearea.info index from Insee's Filosofi 2021 and census 2022", featured=True,
              chip="Hardship", scale=("Most hardship", "Least hardship"), ends=("Anywhere", "Only the lowest-hardship areas"),
              help="Four figures from Insee, France's statistics office, about the people living in a neighbourhood, weighted "
                   "equally: average income, households below the poverty line, unemployment, and how many adults left "
                   "education with no diploma. Neighbourhoods are compared with the rest of mainland France and Corsica. "
                   "homearea.info puts the figures together; it is not an official index."),
    Indicator("income", "Income", "Mean standard of living (Filosofi 2021)", featured=True,
              scale=("Lowest incomes", "Highest incomes"), ends=("Anywhere", "Only the highest-income areas"),
              help="The average income after taxes and benefits of the people living there, adjusted for the size of each "
                   "household. From Insee's 2021 income figures for 200 metre squares, added up by homearea.info."),
    Indicator("education", "Education", "No diploma, people aged 15 or over out of education (census 2022)", featured=True,
              scale=("Fewest qualifications", "Most qualifications"), ends=("Anywhere", "Only the most qualified areas"),
              help="How many of the adults who have finished their education left it with a diploma. From Insee's 2022 census."),
    Indicator("employment", "Employment", "Unemployment rate, ages 15 to 64 (census 2022)",
              scale=("Most unemployment", "Least unemployment"), ends=("Anywhere", "Only the lowest-unemployment areas"),
              help="How many of the people who are working or looking for work say they are unemployed. From Insee's 2022 "
                   "census."),
]

DECILE_NOTE = ("Ranked among the neighbourhoods of mainland France and Corsica (Insee's IRIS: a district of about 2,000 "
               "people in a town, a whole commune elsewhere) on homearea.info's own index, made from Insee's 2021 income "
               "figures and 2022 census: 1 is the tenth with the most economic hardship, 10 the least.")
COVERAGE_NOTE = ("Economic hardship is only measured inside France. Places over the border are left out when you use it, and "
                 "so are business districts and communes with too few inhabitants for a reliable figure.")


# ---- boundaries -------------------------------------------------------------------------------

def iris_gpkg() -> Path:
    """The boundaries' GeoPackage (Lambert-93), taken out of IGN's ``.7z`` once (167 MB)."""
    dest = cache_dir() / "fr/contours-iris-2024.gpkg"
    if dest.exists() and dest.stat().st_size > 0:
        return dest
    archive = fetch(CONTOURS)
    tmp = dest.with_name(dest.name + ".partial")
    seven = shutil.which("7zz") or shutil.which("7z")
    with open(tmp, "wb") as out:
        if seven:
            subprocess.run([seven, "e", "-y", "-so", str(archive), "contours-iris.gpkg", "-r"], check=True, stdout=out)
        else:
            # bsdtar (macOS's tar, libarchive) reads 7z; a member is named by its whole path
            tar = shutil.which("bsdtar") or shutil.which("tar")
            if not tar:
                raise RuntimeError("7z, 7zz or bsdtar is needed to unpack the IRIS boundaries: brew install sevenzip")
            names = subprocess.run([tar, "-tf", str(archive)], check=True, capture_output=True, text=True).stdout.splitlines()
            member = next(n for n in names if n.endswith("contours-iris.gpkg"))
            subprocess.run([tar, "-xOf", str(archive), member], check=True, stdout=out)
    if tmp.stat().st_size == 0:
        tmp.unlink()
        raise RuntimeError(f"{archive}: no contours-iris.gpkg inside")
    tmp.replace(dest)
    return dest


def iris_features() -> Iterator[dict]:
    """Every IRIS of metropolitan France as a WGS84 GeoJSON feature (``code_iris``,
    ``nom_commune``, ``nom_iris``, ``type_iris``), converted once with ogr2ogr (the GeoPackage
    is only unpacked for that: it can be deleted afterwards)."""
    cache = cache_dir() / "fr/contours-iris-2024.geojsonseq"
    made = cache.exists() and cache.stat().st_size > 0
    return geojson_features(cache if made else iris_gpkg(), layer="contours_iris",
                            select=("code_iris", "nom_commune", "nom_iris", "type_iris"), cache=cache)


def iris_name(commune: str, iris: str, kind: str = "") -> str:
    """"Pézenas (Centre Ville)" for a district of a town; just "Lodève" for an IRIS that is a
    whole commune (type Z, or one that carries the commune's name)."""
    commune, iris = (commune or "").strip(), (iris or "").strip()
    if not iris or kind == "Z" or iris.casefold() == commune.casefold():
        return commune or iris
    return f"{commune} ({iris})" if commune else iris


def iris_names(features: Iterable[dict]) -> dict[str, str]:
    return {f["properties"][CODE_KEY]: iris_name(f["properties"].get("nom_commune"), f["properties"].get("nom_iris"),
                                                 f["properties"].get("type_iris") or "")
            for f in features}


# ---- the income grid --------------------------------------------------------------------------

_CELL = re.compile(r"RES(\d+)mN(\d+)E(\d+)$")


def cell_centre(idcar: str) -> tuple[float, float]:
    """The middle of a grid cell, in EPSG:3035 (easting, northing), from its identifier:
    ``CRS3035RES200mN2029400E4259000`` is the 200 m square whose lower-left corner is at northing
    2,029,400 and easting 4,259,000."""
    m = _CELL.search(idcar)
    if not m:
        raise ValueError(f"not a grid cell identifier: {idcar!r}")
    size, north, east = (int(g) for g in m.groups())
    return east + size / 2, north + size / 2


GRID_COLUMNS = ("ind", "men", "men_pauv", "ind_snv")  # people, households, poor households, summed standard of living


def read_grid(rows: Iterable[dict]) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """The cells of the grid as arrays: easting and northing of each centre (EPSG:3035) and its
    four counts (``GRID_COLUMNS``). Only those columns and the identifier are read."""
    xs: list[float] = []
    ys: list[float] = []
    counts: list[tuple[float, ...]] = []
    for r in rows:
        try:
            x, y = cell_centre(r["idcar_200m"])
        except (KeyError, ValueError):
            continue
        vals = tuple(number(r.get(c)) or 0.0 for c in GRID_COLUMNS)
        if vals[0] <= 0:
            continue
        xs.append(x)
        ys.append(y)
        counts.append(vals)
    return np.array(xs), np.array(ys), np.array(counts, dtype=np.float64).reshape(len(xs), len(GRID_COLUMNS))


def assign(lons: np.ndarray, lats: np.ndarray, features: Iterable[dict], *, near: float = NEAR_DEG) -> list[str | None]:
    """The IRIS each point is in (its ``code_iris``), or the nearest one within ``near`` degrees
    for a point just outside them all, else None."""
    from shapely import STRtree, points
    from shapely.geometry import shape

    codes: list[str] = []
    geoms = []
    for f in features:
        if f.get("geometry"):
            codes.append(f["properties"][CODE_KEY])
            geoms.append(shape(f["geometry"]))
    out: list[str | None] = [None] * len(lons)
    if not geoms or not len(lons):
        return out
    tree = STRtree(geoms)
    step = 200_000  # keeps the pairs of one query small
    for lo in range(0, len(lons), step):
        pts = points(lons[lo:lo + step], lats[lo:lo + step])
        # "intersects": a point on a shared edge takes the first IRIS that has it
        hit_p, hit_g = tree.query(pts, predicate="intersects")
        for p, g in zip(hit_p.tolist(), hit_g.tolist(), strict=True):
            if out[lo + p] is None:
                out[lo + p] = codes[g]
        missing = np.array([i for i in range(len(pts)) if out[lo + i] is None], dtype=np.int64)
        if len(missing):
            near_p, near_g = tree.query_nearest(pts[missing], max_distance=near, all_matches=False)
            for p, g in zip(near_p.tolist(), near_g.tolist(), strict=True):
                out[lo + int(missing[p])] = codes[g]
    return out


def sum_by_iris(codes: list[str | None], counts: np.ndarray) -> dict[str, list[float]]:
    """The cells' counts added up per IRIS (cells that found none are left out)."""
    sums: dict[str, list[float]] = {}
    for code, row in zip(codes, counts.tolist(), strict=True):
        if code is None:
            continue
        s = sums.setdefault(code, [0.0] * len(GRID_COLUMNS))
        for i, v in enumerate(row):
            s[i] += v
    return sums


def _zip_csv(path: Path, wanted: str, *, delimiter: str) -> Iterator[dict]:
    """The rows of the member of a zip whose name ends with ``wanted`` (ignoring case)."""
    with zipfile.ZipFile(path) as z:
        # (INSEE's zips carry a "meta_<name>.csv" beside each table: the columns' descriptions)
        names = [n for n in z.namelist() if n.lower().endswith(wanted.lower()) and not n.startswith("__MACOSX/")
                 and not n.rsplit("/", 1)[-1].lower().startswith("meta")]
        if len(names) != 1:
            raise RuntimeError(f"{path}: expected one member ending {wanted!r}, found {names or z.namelist()}")
        with z.open(names[0]) as f:
            yield from csv.DictReader(io.TextIOWrapper(f, encoding="utf-8-sig", newline=""), delimiter=delimiter)


def grid_by_iris() -> dict[str, list[float]]:
    """People, households, poor households and summed standard of living per IRIS
    (``GRID_COLUMNS``), from the grid's metropolitan cells. Worked out once (2.3 million cells
    against 48,569 polygons: a few minutes) and kept as a small CSV in the cache."""
    from pyproj import Transformer

    dest = cache_dir() / "fr/filosofi-2021-grid-by-iris-2024.csv"
    if not (dest.exists() and dest.stat().st_size > 0):
        xs, ys, counts = read_grid(_zip_csv(fetch(GRID), "carreaux_200m_met.csv", delimiter=","))
        lons, lats = Transformer.from_crs("EPSG:3035", "EPSG:4326", always_xy=True).transform(xs, ys)
        codes = assign(np.asarray(lons), np.asarray(lats), iris_features())
        lost = [i for i, c in enumerate(codes) if c is None]
        if len(lost) > 0.005 * len(codes):
            raise RuntimeError(f"{len(lost)} of {len(codes)} grid cells fell in no IRIS: the wrong boundaries?")
        sums = sum_by_iris(codes, counts)
        tmp = dest.with_name(dest.name + ".partial")
        with open(tmp, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow([CODE_KEY, *GRID_COLUMNS])
            for code in sorted(sums):
                w.writerow([code, *(round(v, 2) for v in sums[code])])
            # how many cells (and people) found no IRIS, for the record: not an IRIS
            w.writerow(["none", round(float(counts[lost, 0].sum()), 2) if lost else 0, len(lost), 0, 0])
        tmp.replace(dest)
    with open(dest, encoding="utf-8", newline="") as f:
        return {r[CODE_KEY]: [float(r[c]) for c in GRID_COLUMNS] for r in csv.DictReader(f) if r[CODE_KEY] != "none"}


# ---- the measures -----------------------------------------------------------------------------

def _share(num: float | None, base: float | None) -> float | None:
    if num is None or base is None or base < MIN_BASE:
        return None
    return min(1.0, max(0.0, num / base))


def grid_measures(sums: dict[str, list[float]]) -> dict[str, dict[str, float]]:
    """``living_standard`` and ``poverty`` per IRIS from its summed cells."""
    out: dict[str, dict[str, float]] = {"living_standard": {}, "poverty": {}}
    for code, (people, households, poor, living) in sums.items():
        if people >= MIN_BASE and living > 0:
            out["living_standard"][code] = living / people
        rate = _share(poor, households)
        if rate is not None:
            out["poverty"][code] = rate
    return out


def census_rate(rows: Iterable[dict], num: str, base: str) -> dict[str, float]:
    """``num / base`` per IRIS from a census base (its ``IRIS`` column is the code; one row per
    IRIS and per commune that isn't cut into IRIS). Only those three columns are read."""
    out: dict[str, float] = {}
    for r in rows:
        code = (r.get("IRIS") or "").strip()
        rate = _share(number(r.get(num)), number(r.get(base)))
        if code and rate is not None:
            out[code] = rate
    return out


def read_measures(known: set[str] | None = None) -> dict[str, dict[str, float]]:
    """Every measure (``values[measure][code_iris]``) from the cached sources, for the IRIS in
    ``known`` (the boundaries': metropolitan France; the census bases hold the overseas
    départements too, which must not be ranked with it)."""
    values = grid_measures(grid_by_iris())
    values["unemployment"] = census_rate(_zip_csv(fetch(ACTIVITY), "2022.csv", delimiter=";"), "P22_CHOM1564", "P22_ACT1564")
    values["no_diploma"] = census_rate(_zip_csv(fetch(DIPLOMAS), "2022.csv", delimiter=";"), "P22_NSCOL15P_DIPLMIN", "P22_NSCOL15P")
    if known is not None:
        values = {m: {c: v for c, v in vals.items() if c in known} for m, vals in values.items()}
    return values


def scores(values: dict[str, dict[str, float]]) -> dict[str, float]:
    """The index before ranking: higher is less hardship."""
    return combine([(values[m], up) for m, up in MEASURES.items()], at_least=MIN_MEASURES)


def ranked(values: dict[str, dict[str, float]]) -> dict[str, dict[str, int]]:
    """Deciles per indicator (``ranked[indicator][code]``), **10 the least hardship**."""
    out = {"overall": deciles(scores(values))}
    for indicator, measure in SINGLE.items():
        out[indicator] = deciles(values[measure], higher_is_better=MEASURES[measure])
    return out


def income_check() -> dict:
    """How our income measure (the grid's mean standard of living per IRIS) agrees with Filosofi's
    own median disposable income per consumption unit, for the IRIS that have one: Spearman's
    rank correlation. A check for the record (``docs/DATA-SOURCES.md``), not part of the build."""
    from scipy.stats import spearmanr

    ours = grid_measures(grid_by_iris())["living_standard"]
    theirs = {}
    for r in _zip_csv(fetch(FILOSOFI_IRIS), "IRIS_2021_DISP.csv", delimiter=";"):
        v = number(r.get("DISP_MED21"))
        if v is not None:
            theirs[r["IRIS"].strip()] = v
    both = sorted(set(ours) & set(theirs))
    rho = spearmanr([ours[c] for c in both], [theirs[c] for c in both]).statistic
    return {"filosofi_iris_with_median": len(theirs), "compared": len(both), "spearman": round(float(rho), 4)}


def meta(zones: int) -> dict:
    sources = [{"name": s.attribution, "licence": s.licence, "url": url}
               for s, url in ((GRID, GRID_PAGE), (ACTIVITY, ACTIVITY_PAGE), (DIPLOMAS, DIPLOMAS_PAGE), (CONTOURS, CONTOURS_PAGE))]
    m = index_meta(nations={NATION: ("France", zones)}, indicators=INDICATORS, decile_note=DECILE_NOTE,
                   coverage_note=COVERAGE_NOTE, sources=sources)
    # the hardship index's own level words (as the US one's): it doesn't call places "best" and "worst"
    m["indicators"][0]["words"]["levels"] = [dict(level) for level in HARDSHIP_LEVELS]
    return m


def build_zones(out_dir: Path) -> dict:
    """Write ``zones.pmtiles`` and ``zones-meta.json`` for France."""
    names = iris_names(iris_features())
    data = zone_data(NATION, names, ranked(read_measures(set(names))))
    return write_zones(out_dir, iris_features(), data, CODE_KEY, None, lambda counts: meta(counts[NATION]))
