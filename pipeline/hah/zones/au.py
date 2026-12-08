"""Australia's neighbourhood measure: the Australian Bureau of Statistics' SEIFA 2021 for the 2021
Census's Statistical Areas Level 1 (SA1: about 400 people each), with two Census figures beside it.

**Overall ("Socio-economic disadvantage")**: SEIFA 2021's Index of Relative Socio-economic
Disadvantage (IRSD), the ABS's own national deciles kept as published (1 the most disadvantaged
tenth, 10 the least: the way round this project uses). Andrew, 2026-12-08: use the published
index; what goes into it is the publisher's call. It replaces homearea.info's own
economic-hardship index, used overnight on 2026-12-08 because the IRSD has protected
characteristics among its ingredients. **The caution:** the IRSD's one score counts people with
a disability who need assistance (under 70), one-parent families, separated or divorced people
and poor English among its measures (ABS technical paper, 2021), so the filter carries a short
reminder (``Indicator.caution``) shown while it is in use.

Not used, and why (2026-12-08): **IRSAD** (advantage and disadvantage) ranks within 0.94 of the
IRSD (Spearman over 59,280 SA1s) and adds only the top end, which income and the Index of
Education and Occupation already show; **IER** (economic resources) is income, rent and tenure
(0.78 with median household income), and household income is here as a plain figure.

The other indicators:

- ``education``: SEIFA 2021's Index of Education and Occupation (IEO): schooling,
  qualifications, occupation skill levels and unemployment. Its own national deciles, as
  published. No protected characteristic among its ingredients.
- ``income``: median weekly household income (Census 2021 General Community Profile, G02),
  ranked into tenths.
- ``employment``: the unemployment rate (G43), ranked into tenths, 10 the lowest.

An SA1 is a zone when the ABS scored it on some SEIFA index (the ABS's own exclusions: too few
people, or too many in institutions or not stated) and it is in a state or mainland territory.
A rate whose denominator is under ``MIN_DENOMINATOR`` is missing, not zero.

**Validation** (``correlations``, measured 2026-12-08): Spearman of the IRSD score with the old
own index 0.89 (59,234 SA1s), with median household income 0.83, with the unemployment rate
-0.57 (59,230), with the IEO 0.79, IRSAD 0.94, IER 0.79.

No national small-area crime or health figures exist (crime is per state police force).

Boundaries: ASGS Edition 3 (2021) SA1s (ABS, CC BY 4.0), GDA2020 (within about 1.8 m of WGS84),
simplified to about 2 m. SA1s have no names: a zone is called by its SA2 (a suburb or district).
The other territories (codes starting 9: Jervis Bay, Christmas, Cocos and Norfolk Islands) are
left out.
"""

from __future__ import annotations

import csv
import io
import json
import subprocess
import zipfile
from collections.abc import Iterable, Iterator
from pathlib import Path

from ..sources import Source, cache_dir, fetch
from .index import HARDSHIP_LEVELS, Indicator, deciles, index_meta, number, spearman, write_zones, zone_data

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

MIN_DENOMINATOR = 10
#: the DataPack's tables and the columns read from each (nothing about who lives there)
TABLES: dict[str, tuple[str, ...]] = {
    "G02": ("Median_tot_hhd_inc_weekly",),
    "G43": ("lfs_Unmplyed_lookng_for_wrk_P", "lfs_Tot_LF_P"),
}
#: SEIFA's four indexes as the workbook names them -> our key for its score (the decile is ``<key>_decile``)
SEIFA_INDEXES = {
    "Index of Relative Socio-economic Disadvantage": "irsd",
    "Index of Relative Socio-economic Advantage and Disadvantage": "irsad",
    "Index of Economic Resources": "ier",
    "Index of Education and Occupation": "ieo",
}

IRSD_CAUTION = ("This score counts disability, one-parent families, separation and divorce, and poor English among "
                "its measures. Use it to understand an area, not to rule people out.")

INDICATORS = [
    Indicator("overall", "Socio-economic disadvantage", "SEIFA 2021 Index of Relative Socio-economic Disadvantage",
              "The Australian Bureau of Statistics' Index of Relative Socio-economic Disadvantage (SEIFA 2021): one "
              "score from 2021 Census measures such as low incomes, unemployment, schooling, jobs and housing. Each "
              "neighbourhood is compared with the rest of Australia.",
              featured=True, chip="Disadvantage", scale=("Most disadvantaged", "Least disadvantaged"),
              ends=("Anywhere", "Only the least disadvantaged areas"), levels=tuple(HARDSHIP_LEVELS), caution=IRSD_CAUTION),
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
DECILE_NOTE = ("Ranked among Australia's neighbourhoods (the 2021 Census's SA1 areas, about 400 people each): for "
               "disadvantage, 1 is the most disadvantaged tenth and 10 the least, as the Australian Bureau of "
               "Statistics publishes it.")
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
    """SEIFA's summary table per SA1 code: each index's score and national decile (``irsd``,
    ``irsd_decile``, ``irsad``, ``ier``, ``ieo`` and theirs) and ``pop``. Every SA1 the ABS scored
    on any index is in it; the ones it excluded are not."""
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
                    col = {}
                    for name, key in SEIFA_INDEXES.items():
                        if name not in index_at:
                            raise RuntimeError(f"{xlsx}: no {name} in Table 1")
                        col[key], col[f"{key}_decile"] = index_at[name], index_at[name] + 1
                    col["pop"] = [str(c).strip() if c else "" for c in row].index("Usual Resident Population")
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


# ---- the indicators ----------------------------------------------------------------------------
def _rate(num: float | None, den: float | None) -> float | None:
    if num is None or den is None or den < MIN_DENOMINATOR:
        return None
    return min(1.0, max(0.0, num / den))


def _decile(v: float | None) -> int | None:
    return int(v) if v is not None and 1 <= v <= 10 else None


def zones_of(seifa: dict[str, dict]) -> list[str]:
    """The SA1s that become zones: scored by the ABS, in a state or mainland territory."""
    return [c for c in seifa if c[:1] in "12345678"]


def ranked(rows: dict[str, dict], seifa: dict[str, dict]) -> dict[str, dict[str, int]]:
    """Deciles per indicator per SA1 (10 = best-off). SEIFA's are the ABS's own national deciles,
    kept as published (1 the most disadvantaged: already this project's way round)."""
    codes = zones_of(seifa)
    overall = {c: d for c in codes if (d := _decile(seifa[c].get("irsd_decile"))) is not None}
    education = {c: d for c in codes if (d := _decile(seifa[c].get("ieo_decile"))) is not None}
    per_area = {c: rows[c] for c in codes if c in rows}
    income = {c: r["Median_tot_hhd_inc_weekly"] for c, r in per_area.items() if (r.get("Median_tot_hhd_inc_weekly") or 0) > 0}
    jobless = {c: v for c, r in per_area.items()
               if (v := _rate(r.get("lfs_Unmplyed_lookng_for_wrk_P"), r.get("lfs_Tot_LF_P"))) is not None}
    return {"overall": overall, "education": education, "income": deciles(income),
            "employment": deciles(jobless, higher_is_better=False)}


def correlations() -> dict[str, tuple[float, int]]:
    """The IRSD score against the other measures (the validation in the module docstring)."""
    seifa = read_seifa(fetch(SEIFA))
    rows = read_gcp(fetch(GCP))
    irsd = {c: r["irsd"] for c, r in seifa.items() if r.get("irsd") is not None}
    income = {c: r["Median_tot_hhd_inc_weekly"] for c, r in rows.items() if (r.get("Median_tot_hhd_inc_weekly") or 0) > 0}
    jobless = {c: v for c, r in rows.items() if (v := _rate(r.get("lfs_Unmplyed_lookng_for_wrk_P"), r.get("lfs_Tot_LF_P"))) is not None}
    out = {"income": spearman(irsd, income), "unemployment": spearman(irsd, jobless)}
    for key in ("irsad", "ier", "ieo"):
        out[key] = spearman(irsd, {c: r[key] for c, r in seifa.items() if r.get(key) is not None})
    return out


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
    return index_meta(nations={NATION: ("Australia", zones)}, indicators=INDICATORS, decile_note=DECILE_NOTE,
                      coverage_note=COVERAGE_NOTE, sources=sources)


def build_zones(out_dir: Path) -> dict:
    # every SA1 the ABS scored keeps its zone, though a few (130) have the IEO and no IRSD
    data = zone_data(NATION, {}, ranked(read_gcp(fetch(GCP)), read_seifa(fetch(SEIFA))), need="")
    return write_zones(out_dir, iter_boundaries(sa1_boundaries()), data, "SA1_CODE21", "SA2_NAME21",
                       lambda counts: meta(counts[NATION]))
