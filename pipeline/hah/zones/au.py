"""Australia's neighbourhood measure: homearea.info's own economic-hardship index for the 2021
Census's Statistical Areas Level 1 (SA1: about 400 people each), with three single measures
beside it.

Why our own (decided by the lead session, 2026-12-08; for the owner to check): the ABS's SEIFA
2021 is the published index, but its broad indexes (IRSD, IRSAD, IER) are each one
principal-component score with protected characteristics inside it (disability under 70,
one-parent families, separated or divorced, lone-person households, poor English), and only the
combined score is published, so they can't be taken out. Like ``acs.py`` for the US, this is
**our index: never call it SEIFA, IRSAD or IRSD.**

**Overall ("Economic hardship")**, from the Census 2021 General Community Profile DataPack at SA1
(ABS, CC BY 4.0). Six measures (``MEASURES``), none a protected characteristic:

- median weekly household income (G02; its logarithm);
- households on under $650 a week, of those that stated their income (G33);
- unemployment, of the labour force (G43);
- people aged 15 and over who left school before Year 12, of those who stated it (G01);
- people aged 15 and over without a bachelor's degree or higher (G43);
- households without a motor vehicle, of those that stated it (G34).

A rate whose denominator is under ``MIN_DENOMINATOR`` is missing, not zero. Each measure is clipped
to its 1st-99th percentile, standardised, turned so that higher is better off and averaged with
equal weights (``index.combine``) for SA1s with at least ``MIN_MEASURES`` of the six, at least
``MIN_POP`` people, and not among the ABS's own exclusions (an SA1 the ABS gave no SEIFA score:
too few people, or too many of them in institutions or with answers not stated). The score is
ranked across Australia into tenths, **10 = least hardship**.

Left out on purpose: anything on disability, family or household type, marital status, age,
Indigenous status, birthplace, ancestry, language or religion (all in the DataPack); and renting
from a housing authority (SEIFA's LOWRENT is close to it), which stands in for income source.
Also left out: the Census's "average people per bedroom" (tried as a crowding measure: it rises
with children in the household, so it is a measure of family size, and ran the wrong way against
every other measure). What the measures can't avoid: household income and schooling both follow
age (pensioners, and people who left school when most did at 15), as they do inside SEIFA.

**Validation** (``correlation_with_irsad``; the US index got 0.85 against CDC SVI theme 1):
Spearman correlation of our score with SEIFA's IRSAD score over every SA1 that has both:
**0.90** (59,234 SA1s; measured 2026-12-08. Each measure alone: income 0.84, no degree 0.83, left school
early 0.78, low income 0.63, unemployment 0.46, no vehicle 0.23).

The other indicators:

- ``education``: SEIFA 2021's Index of Education and Occupation (IEO), the one SEIFA index with
  no protected characteristic among its ingredients (schooling, qualifications, occupation skill
  levels, unemployment). Its own national deciles, kept as published: 1 is the most disadvantaged
  tenth, 10 the most advantaged, which is the way round this project uses.
- ``income``: median weekly household income (G02), ranked into tenths.
- ``employment``: the unemployment rate (G43), ranked into tenths, 10 the lowest.

No national small-area crime or health figures exist (crime is per state police force).

Boundaries: ASGS Edition 3 (2021) SA1s (ABS, CC BY 4.0), GDA2020 (within about 1.8 m of WGS84),
simplified to about 2 m. SA1s have no names: a zone is called by its SA2 (a suburb or district).
The other territories (codes starting 9: Jervis Bay, Christmas, Cocos and Norfolk Islands; 13
scored SA1s) are left out.
"""

from __future__ import annotations

import csv
import io
import json
import math
import subprocess
import zipfile
from collections.abc import Iterable, Iterator
from pathlib import Path

from ..sources import Source, cache_dir, fetch
from .acs import HARDSHIP_LEVELS
from .index import Indicator, combine, deciles, index_meta, number, write_zones, zone_data

NATION = "au"
ABS_LICENCE = "CC BY 4.0"
ABS_URL = "https://www.abs.gov.au"

GCP = Source(
    key="au/2021_GCP_SA1_for_AUS_short-header.zip",
    url="https://www.abs.gov.au/census/find-census-data/datapacks/download/2021_GCP_SA1_for_AUS_short-header.zip",
    licence=ABS_LICENCE,
    attribution="Australian Bureau of Statistics, Census of Population and Housing 2021, General Community Profile DataPack (SA1)",
)
SEIFA = Source(
    key="au/seifa-2021-sa1.xlsx",
    url="https://www.abs.gov.au/statistics/people/people-and-communities/socio-economic-indexes-areas-seifa-australia/2021/"
        "Statistical%20Area%20Level%201%2C%20Indexes%2C%20SEIFA%202021.xlsx",
    licence=ABS_LICENCE,
    attribution="Australian Bureau of Statistics, Socio-Economic Indexes for Areas (SEIFA) 2021, SA1 indexes",
)
SA1_BOUNDARIES = Source(
    key="au/SA1_2021_AUST_SHP_GDA2020.zip",
    url="https://www.abs.gov.au/statistics/standards/australian-statistical-geography-standard-asgs/"
        "edition-3-july-2021-june-2026/access-and-downloads/digital-boundary-files/SA1_2021_AUST_SHP_GDA2020.zip",
    licence=ABS_LICENCE,
    attribution="Australian Bureau of Statistics, Australian Statistical Geography Standard Edition 3, Statistical Areas Level 1 (2021)",
)

MIN_POP, MIN_DENOMINATOR, MIN_MEASURES = 20, 10, 5
LOW_INCOME = ("HI_1_149_Tot", "HI_150_299_Tot", "HI_300_399_Tot", "HI_400_499_Tot", "HI_500_649_Tot")
LEFT_SCHOOL_EARLY = ("High_yr_schl_comp_Yr_11_eq_P", "High_yr_schl_comp_Yr_10_eq_P", "High_yr_schl_comp_Yr_9_eq_P",
                     "High_yr_schl_comp_Yr_8_belw_P", "High_yr_schl_comp_D_n_g_sch_P")
DEGREE = ("non_sch_qual_PostGrad_Dgre_P", "non_sch_qual_Gr_Dip_Gr_Crt_P", "non_sch_qual_Bchelr_Degree_P")
#: the DataPack's tables and the columns read from each
TABLES: dict[str, tuple[str, ...]] = {
    "G01": ("Tot_P_P", "High_yr_schl_comp_Yr_12_eq_P", *LEFT_SCHOOL_EARLY),
    "G02": ("Median_tot_hhd_inc_weekly",),
    "G33": (*LOW_INCOME, "Tot_Tot", "Partial_income_stated_Tot", "All_incomes_not_stated_Tot"),
    "G34": ("Num_MVs_per_dweling_0_MVs", "Num_MVs_per_dweling_Tot"),
    "G43": ("P_15_yrs_over_P", "lfs_Unmplyed_lookng_for_wrk_P", "lfs_Tot_LF_P", *DEGREE),
}
#: the overall index's measures: name -> whether higher means better off
MEASURES: dict[str, bool] = {"income": True, "low_income": False, "unemployment": False, "left_school_early": False,
                             "no_degree": False, "no_vehicle": False}

INDICATORS = [
    Indicator("overall", "Economic hardship", "homearea.info index from the 2021 Census",
              "Six Census measures of an area's economic circumstances (household income, low incomes, unemployment, "
              "schooling, degrees and access to a car), weighted equally. It is homearea.info's own "
              "index from Australian Bureau of Statistics figures for 2021, not an official one.",
              featured=True, chip="Hardship", scale=("Most hardship", "Least hardship"),
              ends=("Anywhere", "Only the lowest-hardship areas")),
    Indicator("education", "Education and occupation", "SEIFA 2021 Index of Education and Occupation",
              "How far people went at school and after it, and the skill level of the jobs they do. The Australian "
              "Bureau of Statistics publishes it from the 2021 Census.",
              featured=True, chip="Education", scale=("Lowest", "Highest"), ends=("Anywhere", "Only the highest-ranked areas")),
    Indicator("income", "Household income", "Median weekly household income, Census 2021",
              "The income of the household in the middle of each area, before tax, as the Australian Bureau of "
              "Statistics counted it in the 2021 Census.",
              featured=True, chip="Income", scale=("Lowest incomes", "Highest incomes"),
              ends=("Anywhere", "Only the highest-income areas")),
    Indicator("employment", "Employment", "Unemployment rate, Census 2021",
              "The share of people working or looking for work who had no job at the 2021 Census (Australian Bureau "
              "of Statistics). Areas with less unemployment rank higher.",
              scale=("Most unemployment", "Least unemployment"), ends=("Anywhere", "Only the areas with least unemployment")),
]
DECILE_NOTE = ("Ranked among Australia's neighbourhoods (the 2021 Census's SA1 areas, about 400 people each): 1 is the "
               "tenth with the most economic hardship, 10 the least.")
COVERAGE_NOTE = ("These measures cover the states and mainland territories only. Islands outside them, and areas where "
                 "too few people live, are left out when you use them.")


# ---- reading -----------------------------------------------------------------------------------
def gcp_table(zipped: Path, table: str, columns: Iterable[str]) -> dict[str, dict[str, float | None]]:
    """``columns`` of one DataPack table per SA1 code (a blank or unreadable cell is None)."""
    cols = tuple(columns)
    with zipfile.ZipFile(zipped) as z:
        names = [n for n in z.namelist() if n.endswith(f"_{table}_AUST_SA1.csv")]
        if len(names) != 1:
            raise RuntimeError(f"{zipped}: expected one {table} table, found {names}")
        reader = csv.DictReader(io.TextIOWrapper(z.open(names[0]), encoding="utf-8-sig", newline=""))
        missing = [c for c in cols if c not in (reader.fieldnames or [])]
        if missing:
            raise RuntimeError(f"{names[0]} has no column {missing}")
        return {r["SA1_CODE_2021"].strip(): {c: number(r[c]) for c in cols} for r in reader}


def read_gcp(zipped: Path) -> dict[str, dict[str, float | None]]:
    """Every column of ``TABLES`` per SA1 code, in one row."""
    rows: dict[str, dict[str, float | None]] = {}
    for table, cols in TABLES.items():
        for code, r in gcp_table(zipped, table, cols).items():
            rows.setdefault(code, {}).update(r)
    return rows


def read_seifa(xlsx: Path) -> dict[str, dict[str, float | None]]:
    """SEIFA's summary table per SA1 code: ``irsad`` (score, for validation only), ``ieo`` (the
    Index of Education and Occupation's national decile) and ``pop``. Every SA1 the ABS scored on
    any index is in it; the ones it excluded are not."""
    import openpyxl

    wb = openpyxl.load_workbook(xlsx, read_only=True)
    try:
        ws = wb["Table 1"]
        out: dict[str, dict[str, float | None]] = {}
        col: dict[str, int] | None = None
        above: tuple = ()
        for row in ws.iter_rows(values_only=True):
            if col is None:
                if row and row[0] and "Statistical Area Level 1" in str(row[0]) and "Score" in [str(c) for c in row]:
                    # the index names are on the row above, each over its Score and Decile
                    index_at = {str(v).strip(): i for i, v in enumerate(above) if v}
                    irsad = index_at["Index of Relative Socio-economic Advantage and Disadvantage"]
                    ieo = index_at["Index of Education and Occupation"]
                    pop = [str(c).strip() if c else "" for c in row].index("Usual Resident Population")
                    col = {"irsad": irsad, "ieo": ieo + 1, "pop": pop}
                above = row
                continue
            code = str(row[0]).strip() if row[0] is not None else ""
            if len(code) == 11 and code.isdigit():
                out[code] = {k: number(row[i]) for k, i in col.items()}
        if col is None:
            raise RuntimeError(f"{xlsx}: no header row in Table 1")
        return out
    finally:
        wb.close()


# ---- the index ---------------------------------------------------------------------------------
def _rate(num: float | None, den: float | None) -> float | None:
    if num is None or den is None or den < MIN_DENOMINATOR:
        return None
    return min(1.0, max(0.0, num / den))


def _sum(r: dict, cols: Iterable[str]) -> float | None:
    vals = [r.get(c) for c in cols]
    return None if any(v is None for v in vals) else float(sum(vals))


def measures(r: dict[str, float | None]) -> dict[str, float]:
    """One SA1's measures (``MEASURES``), without those it has no figure for."""
    out: dict[str, float | None] = {}
    income = r.get("Median_tot_hhd_inc_weekly")
    out["income"] = math.log(income) if income and income > 0 else None  # 0: no median published
    stated = None
    if all(r.get(c) is not None for c in ("Tot_Tot", "Partial_income_stated_Tot", "All_incomes_not_stated_Tot")):
        stated = r["Tot_Tot"] - r["Partial_income_stated_Tot"] - r["All_incomes_not_stated_Tot"]
    out["low_income"] = _rate(_sum(r, LOW_INCOME), stated)
    out["unemployment"] = _rate(r.get("lfs_Unmplyed_lookng_for_wrk_P"), r.get("lfs_Tot_LF_P"))
    early = _sum(r, LEFT_SCHOOL_EARLY)
    year12 = r.get("High_yr_schl_comp_Yr_12_eq_P")
    out["left_school_early"] = _rate(early, early + year12 if early is not None and year12 is not None else None)
    degree = _rate(_sum(r, DEGREE), r.get("P_15_yrs_over_P"))
    out["no_degree"] = None if degree is None else 1 - degree
    out["no_vehicle"] = _rate(r.get("Num_MVs_per_dweling_0_MVs"), r.get("Num_MVs_per_dweling_Tot"))
    return {k: v for k, v in out.items() if v is not None}


def _clipped(values: dict[str, float]) -> dict[str, float]:
    """Values held to their 1st-99th percentile, so a handful of extremes don't set the scale."""
    if len(values) < 100:
        return values
    ordered = sorted(values.values())
    lo, hi = ordered[len(ordered) // 100], ordered[-(len(ordered) // 100) - 1]
    return {k: min(hi, max(lo, v)) for k, v in values.items()}


def eligible(rows: dict[str, dict], scored_by_abs: Iterable[str] | None = None) -> list[str]:
    """SA1s of the states and mainland territories with enough people, less the ABS's exclusions."""
    allowed = None if scored_by_abs is None else set(scored_by_abs)
    return [c for c, r in rows.items() if c[:1] in "12345678" and (r.get("Tot_P_P") or 0) >= MIN_POP
            and (allowed is None or c in allowed)]


def hardship_scores(rows: dict[str, dict], scored_by_abs: Iterable[str] | None = None) -> dict[str, float]:
    """The overall index per SA1: the mean of its standardised measures, **higher = better off**."""
    per_area = {c: measures(rows[c]) for c in eligible(rows, scored_by_abs)}
    parts = [(_clipped({c: m[name] for c, m in per_area.items() if name in m}), up) for name, up in MEASURES.items()]
    return combine(parts, at_least=MIN_MEASURES)


def spearman(a: dict[str, float], b: dict[str, float]) -> tuple[float, int]:
    """Spearman's rank correlation over the keys both have (ties share their mean rank), and how many."""
    keys = sorted(set(a) & set(b))

    def ranks(vals: list[float]) -> list[float]:
        order = sorted(range(len(vals)), key=vals.__getitem__)
        out = [0.0] * len(vals)
        i = 0
        while i < len(order):
            j = i
            while j + 1 < len(order) and vals[order[j + 1]] == vals[order[i]]:
                j += 1
            for k in range(i, j + 1):
                out[order[k]] = (i + j) / 2 + 1
            i = j + 1
        return out

    n = len(keys)
    if n < 2:
        return 0.0, n
    ra, rb = ranks([a[k] for k in keys]), ranks([b[k] for k in keys])
    ma, mb = sum(ra) / n, sum(rb) / n
    cov = sum((x - ma) * (y - mb) for x, y in zip(ra, rb, strict=True))
    va, vb = sum((x - ma) ** 2 for x in ra), sum((y - mb) ** 2 for y in rb)
    return (cov / math.sqrt(va * vb) if va and vb else 0.0), n


def correlation_with_irsad() -> tuple[float, int]:
    """Our score against SEIFA's IRSAD score (the validation in the module docstring)."""
    seifa = read_seifa(fetch(SEIFA))
    ours = hardship_scores(read_gcp(fetch(GCP)), seifa)
    return spearman(ours, {c: r["irsad"] for c, r in seifa.items() if r["irsad"] is not None})


def ranked(rows: dict[str, dict], seifa: dict[str, dict]) -> dict[str, dict[str, int]]:
    """Deciles per indicator per SA1 (10 = best-off), for the areas the overall index scores."""
    overall = deciles(hardship_scores(rows, seifa))
    per_area = {c: rows[c] for c in overall}
    income = {c: r["Median_tot_hhd_inc_weekly"] for c, r in per_area.items() if (r.get("Median_tot_hhd_inc_weekly") or 0) > 0}
    jobless = {c: v for c, r in per_area.items()
               if (v := _rate(r.get("lfs_Unmplyed_lookng_for_wrk_P"), r.get("lfs_Tot_LF_P"))) is not None}
    # IEO: the ABS's own national deciles, 1 the most disadvantaged: already this project's way round
    education = {c: int(seifa[c]["ieo"]) for c in overall if c in seifa and seifa[c].get("ieo") is not None}
    return {"overall": overall, "education": education, "income": deciles(income),
            "employment": deciles(jobless, higher_is_better=False)}


# ---- boundaries and the build --------------------------------------------------------------------
def sa1_boundaries() -> Path:
    """The SA1 polygons of the states and mainland territories as GeoJSON lines (made once with
    ogr2ogr: GDA2020 read as WGS84's twin, simplified to about 2 m)."""
    out = cache_dir() / "au/sa1-2021.geojsonseq"
    if out.exists() and out.stat().st_size > 0:
        return out
    zipped = fetch(SA1_BOUNDARIES)
    tmp = out.with_name(out.name + ".partial")
    subprocess.run(["ogr2ogr", "-f", "GeoJSONSeq", str(tmp), f"/vsizip/{zipped}", "-t_srs", "EPSG:4326",
                    "-ct_opt", "WARN_ABOUT_DIFFERENT_COORD_OP=NO", "-select", "SA1_CODE21,SA2_NAME21",
                    "-where", "STE_CODE21 IN ('1','2','3','4','5','6','7','8')", "-simplify", "0.00002",
                    "-lco", "COORDINATE_PRECISION=6", "-nlt", "PROMOTE_TO_MULTI"], check=True)
    tmp.replace(out)
    return out


def iter_boundaries(path: Path) -> Iterator[dict]:
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip().lstrip("\x1e")
            if line:
                feature = json.loads(line)
                if feature.get("geometry"):  # the "no usual address" and "migratory" SA1s have none
                    yield feature


def meta(zones: int) -> dict:
    sources = [{"name": s.attribution, "licence": s.licence, "url": ABS_URL} for s in (GCP, SEIFA, SA1_BOUNDARIES)]
    m = index_meta(nations={NATION: ("Australia", zones)}, indicators=INDICATORS, decile_note=DECILE_NOTE,
                   coverage_note=COVERAGE_NOTE, sources=sources)
    # the hardship index's own level words (as the US one's): it doesn't call places "best" and "worst"
    m["indicators"][0]["words"]["levels"] = [dict(level) for level in HARDSHIP_LEVELS]
    return m


def build_zones(out_dir: Path) -> dict:
    data = zone_data(NATION, {}, ranked(read_gcp(fetch(GCP)), read_seifa(fetch(SEIFA))))
    return write_zones(out_dir, iter_boundaries(sa1_boundaries()), data, "SA1_CODE21", "SA2_NAME21",
                       lambda counts: meta(counts[NATION]))
