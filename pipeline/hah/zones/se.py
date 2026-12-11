"""Sweden's neighbourhood measure: homearea.info's own score per DeSO, made from Statistics
Sweden's figures with the formula of SCB's socio-economic index (2026-12-08). It is our score:
never call it SCB's index in what the app shows (SCB publishes its index for RegSO areas only).

**The official index.** SCB publishes a "Socioekonomiskt index" (table TAB6586, the measure
behind the Segregationsbarometern) for the 3,363 RegSO areas. It is the plain mean of three
percentages, and a higher figure means worse conditions:

- V1: people in households with a low economic standard (under 60% of the national median);
- V2: people with pre-secondary education only (nine years of school or fewer); SCB's description
  of the index says aged 20 to 64, its DeSO table (TAB6534) has 25 to 65, which is what is read;
- V3: people with social assistance for ten months or more, and/or unemployed for over six.

**What is built here** (decision by the lead session, 2026-12-08, for the owner to check): the
same index one level finer, for the 6,160 DeSO areas (232 to 3,041 people, 1,657 in the middle
one; a RegSO is one to nine of them), from SCB's own DeSO tables for 2024, the official index's
latest year:

- V1 exactly: TAB6685, "Låg ekonomisk standard, procent", all ages. Whole percentages.
- V2 exactly: TAB6534, population 25 to 65 by level of education: pre-secondary as a share of
  everyone in the table (those with no level recorded included, which matches the official
  figure better than leaving them out).
- V3 **by a stand-in**: SCB publishes nothing per DeSO on how long people have had social
  assistance or been unemployed. The stand-in is the unemployed as a share of the population
  aged 20 to 65 (TAB6680). The share of adults with any social assistance in the year (TAB6683)
  was the other candidate: it is suppressed in 690 of the 6,160 areas, so it is not used.

The three are averaged as the official formula does and ranked into tenths, **10 the best
conditions** (the lowest score). Checked against the official index by adding the DeSO figures up
to RegSO (weighted by population): the made index correlates 0.997 with the published one
(Pearson; 0.997 on ranks; 3,362 RegSO), and is 0.56 points from it on average. Ingredient by
ingredient: V1 0.9997, V2 0.997, V3 0.92 (0.87 on ranks). ``compare_with_official`` repeats it.

**Indicators.** ``overall`` (the index), ``income`` (V1), ``education`` (V2), ``employment``
(the stand-in for V3). The index has no other domains: nothing on crime, health or housing.

**Protected characteristics.** None of the three ingredients is one. The same SCB folders hold
tables by Swedish or foreign background, region of birth, citizenship, age, civil status and
household type (TAB6571, TAB6572, TAB6569, TAB6574, TAB6570, TAB6568) and the sickness and
disability benefit figure (TAB5751): none is read. TAB6685 and TAB6680 also come by age band and
sex; only the all-ages (V1) and both-sexes, 20 to 65 (V3) rows are asked for, and any other row
in a file is ignored.

**Boundaries.** SCB's DeSO 2025 (``stat:DeSO_2025`` on its open WFS, SWEREF 99 TM, as a
GeoPackage; the server is slow, about two minutes for 42 MB). A DeSO has a code and no name, so
each is shown under the name of its RegSO ("Rinkeby", "Djursholm södra"), from the RegSO
layer's attributes. The polygons cover the whole country, lakes and coastal water included.

Licence: CC0 for all of it (SCB's open data page: "Vi använder licensen CC0 för dessa data"; the
API's ``/config`` says the same; the WFS states no fees and no constraints). SCB asks for
"Källa: SCB".
"""

from __future__ import annotations

import csv
from collections.abc import Iterable, Iterator
from pathlib import Path

from ..sources import Source, cache_dir, fetch
from .index import Indicator, deciles, geojson_features, index_meta, number, write_zones, zone_data

NATION = "se"
YEAR = "2024"  # the official index's latest year; every table has it on DeSO 2025
CODE_KEY = "desokod"  # "1280C1070"
REGSO_KEY = "regsokod"  # "1280R055"

_API = "https://statistikdatabasen.scb.se/api/v2/tables"
_WFS = "https://geodata.scb.se/geoserver/stat/wfs"
_LICENCE = "CC0 1.0"


def _table(table: str, name: str, query: str, *, areas: str = "DeSO2025") -> Source:
    """One year of an SCB table for every DeSO (or RegSO), as CSV (ISO-8859-1) from the
    Statistikdatabasen's API: no key, at most 150,000 cells a request."""
    return Source(
        key=f"se/scb-{table}-{areas.lower()}-{YEAR}.csv",
        url=f"{_API}/{table}/data?lang=sv&valueCodes[Region]=*&codelist[Region]=vs_{areas}&{query}"
            f"&valueCodes[Tid]={YEAR}&outputFormat=csv",
        licence=_LICENCE,
        attribution=f"Statistics Sweden (SCB), {name}",
    )


#: V1: "Låg ekonomisk standard, procent" (000008AC) and the people counted (000008AE), all ages
LOW_STANDARD = _table("TAB6685", "low economic standard by DeSO (TAB6685)",
                      "valueCodes[Alder]=tot&valueCodes[ContentsCode]=000008AC,000008AE")
#: V2: population 25 to 65 by level of education (21: pre-secondary … US: not recorded)
EDUCATION = _table("TAB6534", "population 25-65 by level of education by DeSO (TAB6534)",
                   "valueCodes[UtbildningsNiva]=*&valueCodes[ContentsCode]=000007Z6")
#: the stand-in for V3: unemployed (0000089W) and everyone (0000089Y), both sexes, 20 to 65
WORK = _table("TAB6680", "labour market status by DeSO (TAB6680)",
              "valueCodes[Kon]=1%2B2&valueCodes[Alder]=20-65&valueCodes[ContentsCode]=0000089W,0000089Y")
#: the published index per RegSO: not part of the build, only of ``compare_with_official``
OFFICIAL = _table("TAB6586", "Socioekonomiskt index by RegSO (TAB6586)", "valueCodes[ContentsCode]=000008IT", areas="RegSO2025")

DESO = Source(
    key="se/deso-2025.gpkg",
    url=f"{_WFS}?service=WFS&REQUEST=GetFeature&version=1.1.0&TYPENAMES=stat:DeSO_2025&outputFormat=geopackage",
    licence=_LICENCE,
    attribution="Statistics Sweden (SCB), DeSO 2025 boundaries",
)
#: RegSO codes and names without their shapes (166 kB): a DeSO is shown under its RegSO's name
REGSO_NAMES = Source(
    key="se/regso-2025-names.csv",
    url=f"{_WFS}?service=WFS&version=2.0.0&request=GetFeature&typeNames=stat:RegSO_2025&propertyName=regsokod,regsonamn&outputFormat=csv",
    licence=_LICENCE,
    attribution="Statistics Sweden (SCB), RegSO 2025",
)

PRE_SECONDARY = "21"
#: tables in the same SCB folders that are never read (see the module's note)
NOT_READ = ("TAB6571", "TAB6572", "TAB6569", "TAB6574", "TAB6570", "TAB6568", "TAB5723", "TAB5741", "TAB5751")

INDICATORS = [
    Indicator("overall", "Socio-economic conditions", "homearea.info's score on SCB's socio-economic index formula, per DeSO",
              featured=True, chip="Conditions", scale=("Greatest challenges", "Best conditions"),
              help="homearea.info's own score, worked out for each neighbourhood from Statistics Sweden's figures with "
                   "the formula of its socio-economic index: the average of three shares, of people on a low income, of "
                   "adults who have only compulsory schooling, and of adults out of work (a stand-in for Statistics "
                   "Sweden's long-term measure). Statistics Sweden publishes its own index only for larger areas."),
    Indicator("income", "Income", "Låg ekonomisk standard", featured=True,
              help="The share of people who live in a household with less than 60% of Sweden's middle income, "
                   "allowing for the household's size. From Statistics Sweden."),
    Indicator("education", "Education", "Förgymnasial utbildning", featured=True,
              help="The share of people aged 25 to 65 who have only compulsory schooling (nine years or fewer). "
                   "From Statistics Sweden, which publishes this age band for neighbourhoods (its index describes 20 to 64)."),
    Indicator("employment", "Employment", "Arbetslösa 20–65 år",
              help="The share of people aged 20 to 65 who are unemployed. From Statistics Sweden."),
]

DECILE_NOTE = ("Ranked among Sweden's neighbourhoods (DeSO areas of about 1,700 people) on homearea.info's own score, "
               "made from Statistics Sweden's figures with the formula of its socio-economic index: 1 is the tenth with "
               "the greatest challenges, 10 the tenth with the best conditions.")
COVERAGE_NOTE = ("The measure covers the whole of Sweden and stops at its border: places in Norway, Finland and Denmark "
                 "have no figure.")


# ---- the tables ---------------------------------------------------------------------------------
def read_table(path: Path) -> list[dict]:
    """An SCB CSV as rows. The API writes ISO-8859-1; a value's column is headed by its
    ContentsCode and the year ("000008AC 2024")."""
    with open(path, newline="", encoding="iso-8859-1") as f:
        return list(csv.DictReader(f))


def area_code(region: str) -> str:
    """"0114A0010_DeSO2025" → "0114A0010" (the boundary file's ``desokod``)."""
    return str(region).split("_")[0].strip()


def _value(row: dict, contents: str) -> float | None:
    """The row's figure for a ContentsCode, or None for SCB's ".." (suppressed or none)."""
    for key, v in row.items():
        if key and key.split()[0] == contents:
            return number(v)
    return None


def low_standard(rows: Iterable[dict]) -> dict[str, float]:
    """V1: percent of people with a low economic standard, per area (all ages: rows for an age
    band are not read)."""
    out = {}
    for r in rows:
        v = _value(r, "000008AC")
        if r.get("Alder", "tot") == "tot" and v is not None:
            out[area_code(r["Region"])] = v
    return out


def pre_secondary(rows: Iterable[dict]) -> dict[str, float]:
    """V2: percent of people aged 25 to 65 with pre-secondary education only, of everyone in the
    table. An area with a level missing, or nobody, has no figure."""
    levels: dict[str, dict[str, float | None]] = {}
    for r in rows:
        levels.setdefault(area_code(r["Region"]), {})[r["UtbildningsNiva"]] = _value(r, "000007Z6")
    out = {}
    for code, by_level in levels.items():
        if PRE_SECONDARY not in by_level or any(v is None for v in by_level.values()):
            continue
        total = sum(by_level.values())
        if total > 0:
            out[code] = 100 * by_level[PRE_SECONDARY] / total
    return out


def unemployed(rows: Iterable[dict]) -> dict[str, float]:
    """The stand-in for V3: percent of people aged 20 to 65 who are unemployed (both sexes
    together: rows for one sex or another age band are not read)."""
    out = {}
    for r in rows:
        if r.get("Kon", "1+2") != "1+2" or r.get("Alder", "20-65") != "20-65":
            continue
        n, total = _value(r, "0000089W"), _value(r, "0000089Y")
        if n is not None and total:
            out[area_code(r["Region"])] = 100 * n / total
    return out


def index(v1: dict[str, float], v2: dict[str, float], v3: dict[str, float]) -> dict[str, float]:
    """SCB's formula, (V1 + V2 + V3) / 3, for the areas that have all three. Higher is worse."""
    return {code: (v1[code] + v2[code] + v3[code]) / 3 for code in v1 if code in v2 and code in v3}


def measures() -> dict[str, dict[str, float]]:
    """The index and its three ingredients per DeSO, as percentages (higher is worse)."""
    v1 = low_standard(read_table(fetch(LOW_STANDARD)))
    v2 = pre_secondary(read_table(fetch(EDUCATION)))
    v3 = unemployed(read_table(fetch(WORK)))
    return {"overall": index(v1, v2, v3), "income": v1, "education": v2, "employment": v3}


def rank(values: dict[str, dict[str, float]]) -> dict[str, dict[str, int]]:
    """Tenths per indicator, **10 the best conditions**: every measure here is a share of people
    in a bad way, so the lowest tenth of each is the app's 10."""
    return {ind: deciles(vals, higher_is_better=False) for ind, vals in values.items()}


# ---- boundaries and names -----------------------------------------------------------------------
def deso_features() -> Iterator[dict]:
    """DeSO 2025 polygons in WGS84 with ``desokod`` and ``regsokod``. The GeoPackage (SWEREF 99
    TM) is turned into GeoJSON lines once (``se/deso-2025.geojsonseq`` in the cache)."""
    lines = cache_dir() / "se/deso-2025.geojsonseq"
    if not (lines.exists() and lines.stat().st_size > 0):
        fetch(DESO)
    return geojson_features(cache_dir() / DESO.key, select=(CODE_KEY, REGSO_KEY), cache=lines)


def regso_names(path: Path) -> dict[str, str]:
    """RegSO code → name from the WFS's CSV (UTF-8; columns ``regsokod``, ``regsonamn``). Malmö's
    91 are written "RegSO-Lindängen": the prefix is dropped."""
    with open(path, newline="", encoding="utf-8") as f:
        names = {r["regsokod"].strip(): r["regsonamn"].strip().removeprefix("RegSO-").strip() for r in csv.DictReader(f)}
    return {code: name for code, name in names.items() if code and name}


def deso_names(features: Iterable[dict], regso: dict[str, str]) -> dict[str, str]:
    """A name for each DeSO: its RegSO's (several DeSO share one), or its own code."""
    names = {}
    for f in features:
        p = f["properties"]
        code = str(p.get(CODE_KEY) or "").strip()
        if code:
            names[code] = regso.get(str(p.get(REGSO_KEY) or "").strip()) or code
    return names


def deso_to_regso(features: Iterable[dict]) -> dict[str, str]:
    return {str(f["properties"][CODE_KEY]).strip(): str(f["properties"].get(REGSO_KEY) or "").strip() for f in features}


# ---- the check against the published index ------------------------------------------------------
def _pearson(xs: list[float], ys: list[float]) -> float:
    n = len(xs)
    mx, my = sum(xs) / n, sum(ys) / n
    sxy = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    sxx, syy = sum((x - mx) ** 2 for x in xs), sum((y - my) ** 2 for y in ys)
    return sxy / ((sxx * syy) ** 0.5 or 1.0)


def _ranks(vals: list[float]) -> list[float]:
    order = sorted(range(len(vals)), key=vals.__getitem__)
    out = [0.0] * len(vals)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and vals[order[j + 1]] == vals[order[i]]:
            j += 1
        for k in range(i, j + 1):
            out[order[k]] = (i + j) / 2
        i = j + 1
    return out


def compare(made: dict[str, float], weights: dict[str, float], to_regso: dict[str, str], official: dict[str, float]) -> dict:
    """The DeSO index added up to RegSO (a mean weighted by ``weights``) against the published
    one: how many RegSO, both correlations, and the mean difference in points."""
    total: dict[str, float] = {}
    weight: dict[str, float] = {}
    for code, v in made.items():
        r, w = to_regso.get(code), weights.get(code)
        if r and w:
            total[r] = total.get(r, 0.0) + v * w
            weight[r] = weight.get(r, 0.0) + w
    both = sorted(r for r in total if r in official)
    xs, ys = [total[r] / weight[r] for r in both], [official[r] for r in both]
    if len(both) < 2:
        return {"regso": len(both)}
    return {"regso": len(both), "pearson": round(_pearson(xs, ys), 4), "spearman": round(_pearson(_ranks(xs), _ranks(ys)), 4),
            "meanDifference": round(sum(abs(x - y) for x, y in zip(xs, ys)) / len(both), 2)}


def compare_with_official() -> dict:
    """Run the check on the real files (fetches the published RegSO index as well), weighted by
    the people in each DeSO (TAB6685's count)."""
    people = {area_code(r["Region"]): _value(r, "000008AE") for r in read_table(fetch(LOW_STANDARD)) if r.get("Alder", "tot") == "tot"}
    official = {area_code(r["Region"]): _value(r, "000008IT") for r in read_table(fetch(OFFICIAL))}
    return compare(measures()["overall"], {k: v for k, v in people.items() if v}, deso_to_regso(deso_features()),
                   {k: v for k, v in official.items() if v is not None})


# ---- the build ----------------------------------------------------------------------------------
def scb_meta(zones: int) -> dict:
    return index_meta(
        nations={NATION: ("Sweden", zones)}, indicators=INDICATORS, decile_note=DECILE_NOTE, coverage_note=COVERAGE_NOTE,
        sources=[{"name": f"{src.attribution}, {YEAR}", "licence": src.licence, "url": "https://www.statistikdatabasen.scb.se/"}
                 for src in (LOW_STANDARD, EDUCATION, WORK)]
        + [{"name": "Statistics Sweden (SCB), DeSO and RegSO 2025 boundaries and names", "licence": _LICENCE,
            "url": "https://www.scb.se/vara-tjanster/oppna-data/oppna-geodata/demografiska-statistikomraden-deso/"}])


def build_zones(out_dir: Path) -> dict:
    """Write ``zones.pmtiles`` and ``zones-meta.json`` for Sweden."""
    ranked = rank(measures())
    names = deso_names(deso_features(), regso_names(fetch(REGSO_NAMES)))
    data = zone_data(NATION, names, ranked)
    return write_zones(out_dir, deso_features(), data, CODE_KEY, None, lambda counts: scb_meta(counts[NATION]))
