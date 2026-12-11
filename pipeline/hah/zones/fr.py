"""France's neighbourhood measure: the French European Deprivation Index (F-EDI) 2021 per IRIS,
as its publishers score it, with three of INSEE's own figures beside it (2026-12-08).
Metropolitan France with Corsica.

**Overall ("Deprivation")**: F-EDI 2021 (MapInMed and Anticipe, Inserm U1086, Caen; published by
Santé publique France on Odissé under the Licence Ouverte 2.0), one score per IRIS from ten
census measures. Andrew, 2026-12-08: where a public deprivation index exists, use it as its
publisher presents it; what goes into it is the publisher's call. F-EDI publishes the score and
quintiles; homearea.info ranks the score into tenths among metropolitan France's IRIS (higher
score = more deprived, so it is turned: 10 the least deprived). **The caution:** four of its ten
ingredients are protected characteristics (households of six or more people, single-parent
households, foreign nationality, people who are not married), so the filter carries a short
reminder (``Indicator.caution``) shown while it is in use. The other six: households without a
car, overcrowding, not owning one's home, unemployment, manual and lower-grade jobs, and no
education beyond school. It replaced homearea.info's own economic-hardship index (the overnight
build of 2026-12-08, never shipped), which left F-EDI out for its protected ingredients.

Not used: **FDep20** (Cnam and Santé publique France): communes only, no licence stated; a check.

**Validation** (``correlations``, measured 2026-12-08 over the IRIS both have): Spearman of the
F-EDI score, turned so that higher is better off, against the old own index 0.80 (46,777 IRIS),
the mean standard of living 0.64 (47,996), the poverty share -0.72, unemployment -0.76 and no
diploma -0.58. Spot checks (mean decile of a commune's IRIS, 10 the least deprived):
Neuilly-sur-Seine 8.4, Versailles 7.8, Paris 7e 7.1, Paris 16e 6.3; La Courneuve 1.1,
Saint-Denis 1.2, Roubaix 1.4, Clichy-sous-Bois 1.8, Marseille 15e 1.9. Central Paris ranks lower
than on income because households without a car and renters count as deprived in F-EDI: the
income filter is beside it for that.

The other indicators, each ranked into tenths among metropolitan France's IRIS:

- ``income``: the mean standard of living (disposable income per consumption unit, winsorised by
  INSEE), euros a year: ``sum(ind_snv) / sum(ind)`` over the cells of the Filosofi 2021 200 m
  grid whose centre is in the IRIS
- ``employment``: the unemployed as a share of the active population aged 15 to 64, census 2022
  (``P22_CHOM1564 / P22_ACT1564``), 10 the least unemployment
- ``education``: people aged 15 or over and out of education with no diploma, or at most the
  primary certificate, as a share of them, census 2022 (``P22_NSCOL15P_DIPLMIN / P22_NSCOL15P``),
  10 the fewest

The area is the **IRIS** (INSEE's "îlots regroupés pour l'information statistique"): towns of
10,000 people or more, and most of 5,000 to 10,000, are cut into IRIS of about 2,000 residents;
every other commune is one IRIS. 48,569 in metropolitan France (geography of 1 January 2024).
F-EDI 2021 is in the geography of 2023: 48,554 of its codes are the boundaries' too; the 15 IRIS
whose code changed in 2024 (merged communes) have INSEE's figures but no F-EDI decile.

**Why the grid for income.** Filosofi's own IRIS file has a median for only 14,490 IRIS (towns of
5,000 or more), and its commune file has nothing for 3,600 small ones. The 200 m grid covers every
inhabited cell of the country, so one method serves everywhere. Each cell goes to the IRIS its
centre falls in (the cell's corner is in its identifier, in EPSG:3035); a cell whose centre is
just outside every IRIS (the coast, the border) goes to the nearest one within ``NEAR_DEG``.
Cells with fewer than 11 households carry values INSEE has imputed from their neighbours: summing
to IRIS smooths that out. ``income_check`` compares the result with Filosofi's published IRIS
medians (Spearman 0.975 over 14,046 IRIS).

**Missing figures.** A rate over fewer than ``MIN_BASE`` people or households is *missing*, not
zero: the census counts of an IRIS are estimates from a sample in the larger communes.

Nothing about age, sex, household type, nationality or origin is read for the three plain
figures: the grid's age bands, single-parent households and household sizes, and the census
tables' breakdowns by sex and age, are not read.

Vintages: the grid is incomes of 2021 (the last Filosofi vintage), placed by coordinates; the
census is 2022 in the geography of 1 January 2024, which is the boundaries' (IGN and INSEE's
Contours… IRIS, edition 2024). Everything is under the Licence Ouverte / Open Licence 2.0
(Etalab): credit "Insee", "IGN" and F-EDI's publishers with the date.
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
from .index import HARDSHIP_LEVELS, Indicator, combine, deciles, geojson_features, index_meta, number, spearman, write_zones, zone_data

NATION = "fr"
CODE_KEY = "code_iris"  # "751010102": the commune's five characters and the IRIS's four ("0000": the whole commune)
#: for the old own index, kept as a check on F-EDI (``correlations``): an IRIS needed three of its four measures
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
FEDI = Source(
    key="fr/f-edi-2021-iris.csv",
    url="https://odisse.santepubliquefrance.fr/api/explore/v2.1/catalog/datasets/"
        "french-european-deprivation-index-f-edi-2021-par-iris/exports/csv",
    licence=LICENCE,
    attribution="MapInMed et Anticipe (Inserm U1086), French European Deprivation Index (F-EDI) 2021 par IRIS, via Santé publique France (Odissé)",
)
FEDI_PAGE = "https://odisse.santepubliquefrance.fr/explore/dataset/french-european-deprivation-index-f-edi-2021-par-iris/"
#: only for ``income_check``: Filosofi's own figures for the IRIS of towns of 5,000 people or more
FILOSOFI_IRIS = Source(
    key="fr/BASE_TD_FILO_IRIS_2021_DISP_CSV.zip",
    url="https://www.insee.fr/fr/statistiques/fichier/8229323/BASE_TD_FILO_IRIS_2021_DISP_CSV.zip",
    licence=LICENCE,
    attribution="Insee, Filosofi 2021, revenus et pauvreté des ménages à l'IRIS (revenus disponibles)",
)

#: the measures of the old own index (``own_index``, a check on F-EDI) -> whether higher is better
MEASURES: dict[str, bool] = {
    "living_standard": True,
    "poverty": False,
    "unemployment": False,
    "no_diploma": False,
}
#: the indicators made from one of INSEE's figures each
SINGLE: dict[str, str] = {"income": "living_standard", "employment": "unemployment", "education": "no_diploma"}

CAUTION = ("This score counts large households, single parents, foreign nationality and unmarried people among its "
           "measures. Use it to understand an area, not to rule people out.")

INDICATORS = [
    Indicator("overall", "Deprivation", "French European Deprivation Index (F-EDI) 2021", featured=True,
              chip="Deprivation", scale=("Most deprived", "Least deprived"), ends=("Anywhere", "Only the least deprived areas"),
              levels=tuple(HARDSHIP_LEVELS), caution=CAUTION,
              help="The French European Deprivation Index (F-EDI 2021), made by researchers at Inserm in Caen and "
                   "published by Santé publique France: one score from ten census measures such as unemployment, "
                   "jobs, education, cars, crowding, home ownership and the make-up of households. Each "
                   "neighbourhood is compared with the rest of mainland France and Corsica."),
    Indicator("income", "Income", "Mean standard of living (Filosofi 2021)", featured=True,
              scale=("Lowest incomes", "Highest incomes"), ends=("Anywhere", "Only the highest-income areas"),
              help="The average income after taxes and benefits of the people living there, adjusted for the size of each "
                   "household. From Insee's 2021 income figures for 200 metre squares, added up by homearea.info."),
    Indicator("education", "Education", "No diploma, people aged 15 or over out of education (census 2022)", featured=True,
              scale=("Fewest qualifications", "Most qualifications"), ends=("Anywhere", "Only the most qualified areas"),
              help="How many of the people aged 15 or over who have finished their education left it with no diploma, or "
                   "with no more than the primary school certificate. From Insee's 2022 census."),
    Indicator("employment", "Employment", "Unemployment rate, ages 15 to 64 (census 2022)",
              scale=("Most unemployment", "Least unemployment"), ends=("Anywhere", "Only the lowest-unemployment areas"),
              help="How many of the people who are working or looking for work say they are unemployed. From Insee's 2022 "
                   "census."),
]

DECILE_NOTE = ("Ranked among the neighbourhoods of mainland France and Corsica (Insee's IRIS: a district of about 2,000 "
               "people in a town, a whole commune elsewhere): for deprivation, 1 is the most deprived tenth on the F-EDI "
               "score and 10 the least. F-EDI's publishers give fifths; homearea.info ranks the score into tenths.")
COVERAGE_NOTE = ("These measures cover France only. Places over the border are left out when you use them, and so are "
                 "communes with too few inhabitants for a reliable figure.")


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


def read_fedi(rows: Iterable[dict]) -> dict[str, float]:
    """F-EDI's score per IRIS code (higher: more deprived), metropolitan France only (the file
    holds the overseas départements too, codes starting 97, which are not ranked with it)."""
    out: dict[str, float] = {}
    for r in rows:
        code = (r.get("iris") or "").strip()
        v = number(r.get("edi"))
        if code and v is not None and not code.startswith("97"):
            out[code] = v
    return out


def fedi_scores() -> dict[str, float]:
    with open(fetch(FEDI), encoding="utf-8-sig", newline="") as f:
        return read_fedi(csv.DictReader(f, delimiter=";"))


def own_index(values: dict[str, dict[str, float]]) -> dict[str, float]:
    """The old own index (four measures, equal weights; higher is less hardship): a check on F-EDI."""
    return combine([(values[m], up) for m, up in MEASURES.items()], at_least=MIN_MEASURES)


def ranked(values: dict[str, dict[str, float]], fedi: dict[str, float]) -> dict[str, dict[str, int]]:
    """Deciles per indicator (``ranked[indicator][code]``), **10 the least deprived**, among the
    IRIS in ``fedi`` and ``values`` (the caller keeps both to metropolitan France's boundaries)."""
    out = {"overall": deciles(fedi, higher_is_better=False)}
    for indicator, measure in SINGLE.items():
        out[indicator] = deciles(values[measure], higher_is_better=MEASURES[measure])
    return out


def correlations() -> dict[str, tuple[float, int]]:
    """F-EDI's score (turned: higher is better off) against INSEE's figures and the old own index:
    the validation in the module docstring."""
    names = iris_names(iris_features())
    values = read_measures(set(names))
    fedi = {c: -v for c, v in fedi_scores().items() if c in names}
    return {"own_index": spearman(fedi, own_index(values)), "living_standard": spearman(fedi, values["living_standard"]),
            "poverty": spearman(fedi, values["poverty"]), "unemployment": spearman(fedi, values["unemployment"]),
            "no_diploma": spearman(fedi, values["no_diploma"])}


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
               for s, url in ((FEDI, FEDI_PAGE), (GRID, GRID_PAGE), (ACTIVITY, ACTIVITY_PAGE), (DIPLOMAS, DIPLOMAS_PAGE),
                              (CONTOURS, CONTOURS_PAGE))]
    return index_meta(nations={NATION: ("France", zones)}, indicators=INDICATORS, decile_note=DECILE_NOTE,
                      coverage_note=COVERAGE_NOTE, sources=sources)


def build_zones(out_dir: Path) -> dict:
    """Write ``zones.pmtiles`` and ``zones-meta.json`` for France."""
    names = iris_names(iris_features())
    fedi = {c: v for c, v in fedi_scores().items() if c in names}
    # every IRIS with any figure: the 15 whose code changed after F-EDI's geography keep INSEE's
    data = zone_data(NATION, names, ranked(read_measures(set(names)), fedi), need="")
    return write_zones(out_dir, iris_features(), data, CODE_KEY, None, lambda counts: meta(counts[NATION]))
