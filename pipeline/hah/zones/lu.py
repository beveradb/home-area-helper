"""Luxembourg's neighbourhood measure: homearea.info's own economic-hardship index for the
country's 100 communes, made from two of STATEC's open commune tables (2026-12-08).

Luxembourg publishes nothing socio-economic below the commune. STATEC's census grid (1 km) is
population and nationality only, the capital's "Observatoire social" is a PDF for one commune, and
the open commune tables stop at the commune. So an area here is a whole commune: fine for
villages (most communes hold 1,000 to 10,000 people), coarse in the south, and Luxembourg City
(about 130,000 people, a fifth of the country) is **one** area. The decile note and the help text
say so plainly.

**Decisions made by the lead session (2026-12-08), for the owner to check:**

- **Our own index, never called STATEC's** (made the way ``acs.py`` makes the US one,
  ``index.combine``). Two measures, each standardised across the communes, turned so that higher
  is better, and averaged with equal weights; a commune needs both. Communes are then ranked into
  tenths among Luxembourg's communes, **10 the least hardship**.

  - ``median_salary``: the median monthly salary, euros (lustat ``DF_C1600``, indicator ``M030``)
  - ``unemployment``: the unemployment rate, % (lustat ``DF_X026``, variable ``C6``; from IGSS and
    ADEM, the situation at the end of March)

  Each is also an indicator on its own: ``income`` (the salary) and ``employment`` (the rate).
- **The official "indice socio-économique par commune" (STATEC and the Ministère de l'Intérieur,
  2017) is not used.** One of its five ingredients is the share of single-parent households
  (family status, a protected characteristic), and its values are a table in a PDF bulletin, not
  data. Its other ingredients that are not open by commune (people on the guaranteed minimum
  income, REVIS; the share of low-skilled occupations) could not be added: lustat has no commune
  table for them, nor one for education.
- **Nothing from the 2021 census by commune is read**: those tables are by age, sex, citizenship,
  country of birth, marital status and household type.

Nothing in the index measures race, ethnicity, immigration, religion, age, disability, family
status or language.

**Cautions.** STATEC's own note on the unemployment table: IGSS and ADEM place people by
postcode, some postcodes cross commune borders, and it "recommends very careful use of the
published figures". The salary table does not say in its notes whose salaries a commune's are;
the ranking (residential communes round the capital at the top) reads as employees by where they
live. With 100 areas a tenth is ten communes.

**The join is by name.** STATEC's codes (``C580``, ``CM11004``) are its own, not the LAU2 codes
of the boundary file, so names are matched with case, accents and punctuation folded
(``ALIASES`` holds the one that still differs). The zone's code is the boundary file's ``LAU2``,
which is also the address register's ``lau2``.

Boundaries: the Administration du cadastre et de la topographie's "Limites administratives du
Grand-Duché de Luxembourg" (``limadmin.geojson``: one JSON object holding four collections,
already in WGS84; the ``communes`` one is read, no GDAL needed).

Licences: both as catalogued on data.public.lu, read 2026-12-08: the boundaries **CC0**
(``cc-zero``); STATEC's tables **CC0** (``cc-zero`` on the portal's entries for STATEC's
datasets; lustat's own licence page was not read).
"""

from __future__ import annotations

import csv
import json
import re
import unicodedata
from collections import Counter
from collections.abc import Iterable
from pathlib import Path

from ..sources import Source, fetch
from .index import HARDSHIP_LEVELS, INCOME_LEVELS, Indicator, combine, deciles, index_meta, number, write_zones, zone_data

NATION = "lu"
CODE_KEY = "LAU2"  # four digits: "0304" is Luxembourg City
NAME_KEY = "COMMUNE"
#: the fewest communes a year must have figures for, to be the year read
MIN_COMMUNES = 90
#: the fewest of the boundary file's communes that must find both figures
MIN_JOINED = 98

LUSTAT = "https://lustat.statec.lu/rest/data"
# one indicator each, from 2020 on (the latest year with figures is read), as SDMX-CSV with labels
SALARIES = Source(
    key="lu/statec-c1600-median-salary.csv",
    url=f"{LUSTAT}/LU1,DF_C1600,1.1/M030..A?startPeriod=2020&format=csvfilewithlabels",
    licence="CC0 (as catalogued on data.public.lu)",
    attribution="STATEC, Monthly salaries by municipality (lustat DF_C1600)",
)
UNEMPLOYMENT = Source(
    key="lu/statec-x026-unemployment-rate.csv",
    url=f"{LUSTAT}/LU1,DF_X026,1.1/C6..A?startPeriod=2020&format=csvfilewithlabels",
    licence="CC0 (as catalogued on data.public.lu)",
    attribution="STATEC, Employment and unemployment by canton and municipality (lustat DF_X026; data from IGSS and ADEM)",
)
# the portal's permalink: it redirects to the newest monthly file
BOUNDARIES = Source(
    key="lu/limadmin.geojson",
    url="https://data.public.lu/fr/datasets/r/39af91a6-9ce4-4c18-8271-313b3ad7c7f5",
    licence="CC0",
    attribution="Administration du cadastre et de la topographie, Limites administratives du Grand-Duché de Luxembourg",
)
BOUNDARIES_URL = "https://data.public.lu/fr/datasets/limites-administratives-du-grand-duche-de-luxembourg/"

#: STATEC's name -> the boundary file's, both folded (``fold``), where they differ
ALIASES = {"redange sur attert": "redange attert"}

#: measure -> whether higher is better
MEASURES: dict[str, bool] = {"median_salary": True, "unemployment": False}
#: the indicators made from one measure each
SINGLE: dict[str, str] = {"income": "median_salary", "employment": "unemployment"}

INDICATORS = [
    Indicator("overall", "Economic hardship", "homearea.info index from STATEC's commune figures", featured=True, chip="Hardship",
              scale=("Most hardship", "Least hardship"), ends=("Anywhere", "Only the lowest-hardship areas"),
              levels=tuple(HARDSHIP_LEVELS),
              help="Two figures from STATEC, Luxembourg's statistics office, weighted equally: the typical salary and the "
                   "unemployment rate. Each commune has one figure, so all of Luxembourg City counts as one area. "
                   "homearea.info puts the figures together; it is not an official index."),
    Indicator("income", "Salaries", "Median monthly salary (STATEC)", featured=True, chip="Salary",
              scale=("Lowest salaries", "Highest salaries"), ends=("Anywhere", "Only the highest-salary areas"),
              levels=tuple(INCOME_LEVELS),
              help="The monthly salary of the employee in the middle of the commune's employees, from STATEC. One "
                   "figure for each commune: all of Luxembourg City counts as one area."),
    Indicator("employment", "Employment", "Unemployment rate (STATEC, from IGSS and ADEM)", featured=True,
              scale=("Most unemployment", "Least unemployment"), ends=("Anywhere", "Only the lowest-unemployment areas"),
              help="How many of the people who are working or looking for work are unemployed, from STATEC. One figure "
                   "for each commune: all of Luxembourg City counts as one area."),
]

COVERAGE_NOTE = ("Economic hardship is only measured inside Luxembourg. Places over the border in Belgium, France and "
                 "Germany are left out when you use it.")


def decile_note(year: str = "") -> str:
    return ("Ranked among Luxembourg's 100 communes on homearea.info's own index, made from STATEC's figures for the "
            f"typical salary and the unemployment rate{f' ({year})' if year else ''}: 1 is the tenth with the most economic "
            "hardship, 10 the least. Nothing finer is published: each commune has one figure, so the whole of Luxembourg "
            "City (about 130,000 people) is a single area, and so is each of the southern towns.")


def fold(name: str) -> str:
    """A commune's name for matching: no case, accents or punctuation ("Redange-sur-Attert" ->
    "redange sur attert")."""
    s = unicodedata.normalize("NFKD", name)
    s = "".join(ch for ch in s if not unicodedata.combining(ch)).lower()
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def read_statec(rows: Iterable[dict], *, code: str, name: str, only: str = "", expect: tuple[str, str] | None = None) -> tuple[dict[str, float], str]:
    """One figure per commune, keyed by its folded name, for the latest year that at least
    ``MIN_COMMUNES`` communes have, and that year. ``rows``: lustat's SDMX-CSV with labels
    (``code``/``name``: the columns holding the area's code and name). ``only``: the start of a
    commune's code where the table also has cantons and the country ("CM"). ``expect``: a column
    and the one value it may hold (the indicator asked for): anything else is refused."""
    by_year: dict[str, dict[str, float]] = {}
    for r in rows:
        if expect and (r.get(expect[0]) or "").strip() != expect[1]:
            raise ValueError(f"lustat: expected only {expect[0]}={expect[1]}, got {r.get(expect[0])!r}")
        if only and not (r.get(code) or "").strip().upper().startswith(only):
            continue
        v = number(r.get("OBS_VALUE"))
        key = fold(r.get(name) or "")
        if v is None or v <= 0 or not key:
            continue
        by_year.setdefault((r.get("TIME_PERIOD") or "").strip(), {})[ALIASES.get(key, key)] = v
    full = [y for y, vals in by_year.items() if len(vals) >= MIN_COMMUNES]
    if not full:
        raise RuntimeError(f"lustat: no year with figures for {MIN_COMMUNES} communes (got {({y: len(v) for y, v in by_year.items()})})")
    year = max(full)
    return by_year[year], year


def _csv(path: Path) -> list[dict]:
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def read_salaries(path: Path | None = None) -> tuple[dict[str, float], str]:
    """The median monthly salary (euros) per commune by folded name, and the year."""
    return read_statec(_csv(path or fetch(SALARIES)), code="MUNICIPALITY", name="Municipality", expect=("INDICATOR", "M030"))


def read_unemployment(path: Path | None = None) -> tuple[dict[str, float], str]:
    """The unemployment rate (%) per commune by folded name, and the year. The table's cantons
    (``CT…``) and the country (``LU``) are left out."""
    return read_statec(_csv(path or fetch(UNEMPLOYMENT)), code="SPECIFICATION", name="Specification", only="CM",
                       expect=("VARIABLE", "C6"))


def commune_features(path: Path | None = None) -> list[dict]:
    """The communes as GeoJSON features in WGS84 (properties ``COMMUNE``, ``CANTON``, ``LAU2``).
    ACT's file is one object with a collection per level (``cantons``, ``communes``, ``districts``,
    ``pays``); a plain FeatureCollection of communes is read too."""
    with open(path or fetch(BOUNDARIES), encoding="utf-8-sig") as f:
        doc = json.load(f)
    collection = doc.get("communes", doc) if isinstance(doc, dict) else {}
    features = [f for f in collection.get("features", []) if f.get("geometry") and (f.get("properties") or {}).get(CODE_KEY)]
    if not features:
        raise RuntimeError("limadmin.geojson: no communes found (expected a 'communes' collection with LAU2 codes)")
    return features


def by_code(values: dict[str, float], features: Iterable[dict]) -> dict[str, float]:
    """Figures keyed by folded name, re-keyed by the LAU2 code of the commune of that name."""
    codes = {fold(f["properties"][NAME_KEY]): f["properties"][CODE_KEY] for f in features}
    return {codes[name]: v for name, v in values.items() if name in codes}


def ranked(values: dict[str, dict[str, float]]) -> dict[str, dict[str, int]]:
    """Deciles per indicator (``ranked[indicator][code]``), **10 the least hardship**."""
    out = {"overall": deciles(combine([(values[m], up) for m, up in MEASURES.items()], at_least=len(MEASURES)))}
    for indicator, measure in SINGLE.items():
        out[indicator] = deciles(values[measure], higher_is_better=MEASURES[measure])
    return out


def meta(zones: int, year: str = "") -> dict:
    when = f", {year}" if year else ""
    return index_meta(
        nations={NATION: ("Luxembourg", zones)}, indicators=INDICATORS, decile_note=decile_note(year), coverage_note=COVERAGE_NOTE,
        sources=[{"name": SALARIES.attribution + when, "licence": SALARIES.licence,
                  "url": "https://lustat.statec.lu/vis?df[ds]=ds-release&df[id]=DF_C1600&df[ag]=LU1"},
                 {"name": UNEMPLOYMENT.attribution + when, "licence": UNEMPLOYMENT.licence,
                  "url": "https://lustat.statec.lu/vis?df[ds]=ds-release&df[id]=DF_X026&df[ag]=LU1"},
                 {"name": BOUNDARIES.attribution, "licence": BOUNDARIES.licence, "url": BOUNDARIES_URL}])


def build_zones(out_dir: Path) -> dict:
    """Write ``zones.pmtiles`` and ``zones-meta.json`` for Luxembourg."""
    features = commune_features()
    salaries, salary_year = read_salaries()
    rates, rate_year = read_unemployment()
    values = {"median_salary": by_code(salaries, features), "unemployment": by_code(rates, features)}
    names = {f["properties"][CODE_KEY]: f["properties"][NAME_KEY] for f in features}
    both = set(values["median_salary"]) & set(values["unemployment"])
    if len(both) < min(MIN_JOINED, len(names)):
        missing = sorted(names[c] for c in set(names) - both)
        raise RuntimeError(f"Luxembourg: only {len(both)} of {len(names)} communes found both figures by name; missing {missing}: "
                           f"add the differing names to ALIASES")
    years = Counter([salary_year, rate_year])
    year = salary_year if len(years) == 1 else f"{min(years)} and {max(years)}"
    data = zone_data(NATION, names, ranked(values))
    return write_zones(out_dir, features, data, CODE_KEY, NAME_KEY, lambda counts: meta(counts[NATION], year))
