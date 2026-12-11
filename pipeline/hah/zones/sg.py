"""Singapore's neighbourhood measure: homearea.info's own score of the homes people live in, per URA
subzone, from the type of dwelling its residents live in (General Household Survey 2025) (2026-12-10).

**No published index to use.** Andrew's rule (2026-12-08) is to use a public deprivation index
wherever one exists. Singapore publishes none for small areas: the academic SEDI / SAI (2015) is per
planning area from the 2010 census, with no dataset (research, ``docs/research/2026-12-08-countries/sg.md``).

**What is published, where.** Income, education, occupation and tenancy are published only per
planning area (55 of them; Tampines holds 270,000 people). Per subzone (332 areas, Master Plan
2019) only four things are: type of dwelling, floor area of the home, age and sex, ethnic group and
sex. The last two are protected characteristics and are not used. Type of dwelling is the accepted
open proxy for a household's means in Singapore (the "Singapore Housing Index", PMC8489093, is the
same idea per building).

**The score.** Each resident's home is given a rung: 1- and 2-room HDB flats 1, 3-room 2, 4-room
3, 5-room and executive flats 4, condominiums and other flats 5, landed houses 6 ("Others", such as
shophouses and hostels, is left out). A subzone's score is its residents' mean rung, ranked into
tenths among the subzones that have one, **10 the largest, most private homes**. Subzones with
fewer than 500 residents in the table (industrial estates, the airport, islands) have no score.

**Validation** (``validate`` below; numbers in ``docs/DATA.md``): the same score per planning area
against the share of working households earning S$15,000 a month or more (GHS 2025): Spearman 0.74
over 29 planning areas; against the share of graduates 0.46 (young graduates live in new HDB towns).
Adding floor area made it worse (0.64), so it is left out.

**Boundaries.** URA's Master Plan 2019 subzones (no sea), the areas both surveys use. The tables
name the subzones ("Ang Mo Kio Town Centre"); the boundaries carry the names in capitals and a code
(``SUBZONE_C``): joined by name (all 332 match).
"""

from __future__ import annotations

import csv
import json
from collections.abc import Iterator
from pathlib import Path

from ..datagov_sg import LICENCE, LICENCE_URL, dataset, fetch_dataset
from .index import INCOME_LEVELS, Indicator, deciles, index_meta, number, spearman, write_zones, zone_data

NATION = "sg"
CODE_KEY = "SUBZONE_C"
NAME_KEY = "name"
MIN_RESIDENTS = 500
#: fewer subzones with residents than this in the table is a broken download (236 in GHS 2025)
MIN_SUBZONES = 200

DWELLING = dataset("d_59f9cd511cc4ba054f4007f9c3bbe405", "sg/ghs2025-subzone-dwelling.csv",
                   "Department of Statistics: residents by subzone and type of dwelling (General Household Survey 2025)")
BOUNDARIES = dataset("d_8594ae9ff96d0c708bc2af633048edfb", "sg/mp2019-subzone-nosea.geojson",
                     "Urban Redevelopment Authority: Master Plan 2019 subzone boundaries (no sea)")
#: for validation only (``validate``): planning-area household income from work and qualifications
INCOME = dataset("d_f399acf41f283bc8d666880f31fe1d84", "sg/ghs2025-pa-household-income.csv",
                 "Department of Statistics: households by monthly household income from work (GHS 2025)")
QUALIFICATION = dataset("d_6ba57fb4cc8505f555cdfa04fa4466f2", "sg/ghs2025-pa-qualification.csv",
                        "Department of Statistics: residents by highest qualification (GHS 2025)")
DATASET_PAGE = "https://data.gov.sg/datasets/d_59f9cd511cc4ba054f4007f9c3bbe405/view"
BOUNDARIES_PAGE = "https://data.gov.sg/datasets/d_8594ae9ff96d0c708bc2af633048edfb/view"

#: the column of each type of dwelling -> its rung (1 smallest public flat … 6 landed house)
RUNGS = {
    "HDBDwellings_HDB1_and2_RoomFlats1": 1,
    "HDBDwellings_HDB3_RoomFlats": 2,
    "HDBDwellings_HDB4_RoomFlats": 3,
    "HDBDwellings_HDB5_RoomandExecutiveFlats": 4,
    "CondominiumandOtherApartments": 5,
    "LandedProperties": 6,
}

INDICATORS = [
    Indicator("overall", "Type of home", "homearea.info score from the General Household Survey 2025 (type of dwelling)",
              featured=True, chip="Type of home", scale=("Smaller public flats", "Private and landed homes"),
              ends=("Anywhere", "Only the areas with the largest, most private homes"), levels=tuple(INCOME_LEVELS),
              help="What kind of homes the people of a subzone live in, from the Department of Statistics' General "
                   "Household Survey 2025: 1- and 2-room HDB flats count lowest, then 3-, 4- and 5-room and executive "
                   "flats, then condominiums and other private flats, then landed houses. It says nothing directly about "
                   "income, but across Singapore's planning areas it follows household income closely. Singapore "
                   "publishes no income figures for areas this small. homearea.info puts the figures together; it is "
                   "not an official index."),
]
DECILE_NOTE = ("Ranked among Singapore's subzones with 500 or more residents on homearea.info's own score of the homes "
               "they live in (General Household Survey 2025): 1 is the tenth with the smallest, most public homes, 10 the "
               "largest and most private.")
COVERAGE_NOTE = ("One value per URA subzone (median about 9,000 residents, some over 100,000): a whole HDB town centre "
                 "or estate shares one value. Industrial estates, the airport and the islands have no residents to score.")


def read_dwelling(rows: Iterator[dict]) -> tuple[dict[str, float], dict[str, float], dict[str, float]]:
    """``(subzone score, planning-area score, residents per subzone)``, subzones by name. Rows
    ending " - Total" are a planning area's; ``-`` is nil; "Others" is left out."""
    sub: dict[str, float] = {}
    area: dict[str, float] = {}
    residents: dict[str, float] = {}
    for r in rows:
        name = (r.get("Number") or "").strip()
        if not name or name == "Total":
            continue
        counted = {k: number(r.get(k)) or 0.0 for k in RUNGS}
        total = sum(counted.values())
        if total <= 0:
            continue
        score = sum(counted[k] * rung for k, rung in RUNGS.items()) / total
        if name.endswith(" - Total"):
            area[name[: -len(" - Total")]] = score
        else:
            sub[name] = score
            residents[name] = total
    if len(sub) < MIN_SUBZONES:
        raise RuntimeError(f"only {len(sub)} subzones with residents read (236 in GHS 2025)")
    return sub, area, residents


def scores(sub: dict[str, float], residents: dict[str, float], at_least: int = MIN_RESIDENTS) -> dict[str, float]:
    return {k: v for k, v in sub.items() if residents.get(k, 0) >= at_least}


def csv_rows(path: Path) -> Iterator[dict]:
    with open(path, encoding="utf-8-sig", newline="") as f:
        yield from csv.DictReader(f)


def boundaries(path: Path, names: dict[str, str]) -> Iterator[dict]:
    """The subzones as features (``SUBZONE_C``, ``name``), named as the tables write them where
    they have a figure (``names``: upper case -> as written), else title-cased."""
    data = json.loads(path.read_text(encoding="utf-8"))
    for f in data["features"]:
        p = f["properties"]
        upper = str(p.get("SUBZONE_N") or "").strip()
        yield {"type": "Feature", "geometry": f["geometry"],
               "properties": {CODE_KEY: str(p[CODE_KEY]).strip(), NAME_KEY: names.get(upper) or upper.title()}}


def codes_by_name(path: Path) -> dict[str, str]:
    """``{SUBZONE_N: SUBZONE_C}`` from the boundary file."""
    data = json.loads(path.read_text(encoding="utf-8"))
    return {str(f["properties"]["SUBZONE_N"]).strip(): str(f["properties"][CODE_KEY]).strip() for f in data["features"]}


def validate(area: dict[str, float], income_rows: Iterator[dict], qual_rows: Iterator[dict]) -> dict[str, tuple[float, int]]:
    """Spearman of the planning-area score against the share of working households earning
    S$15,000 a month or more, and against the share of residents with a degree."""
    high = ["15_000_17_499", "17_500_19_999", "20_000_24_999", "25_000_29_999", "30_000_34_999", "35_000andOver"]
    rich: dict[str, float] = {}
    for r in income_rows:
        name, total = (r.get("Number") or "").strip(), number(r.get("Total"))
        working = (total or 0) - (number(r.get("NoEmployedPerson")) or 0)
        if name not in ("Total", "Others") and working > 0:
            rich[name] = sum(number(r.get(k)) or 0 for k in high) / working
    grads: dict[str, float] = {}
    for r in qual_rows:
        name, total = (r.get("Number") or "").strip(), number(r.get("Total"))
        if name not in ("Total", "Others") and total:
            grads[name] = (number(r.get("University")) or 0) / total
    return {"income_15k": spearman(area, rich), "university": spearman(area, grads)}


def meta(zones: int) -> dict:
    sources = [{"name": DWELLING.attribution, "licence": LICENCE, "url": DATASET_PAGE},
               {"name": BOUNDARIES.attribution, "licence": LICENCE, "url": BOUNDARIES_PAGE},
               {"name": "Singapore Open Data Licence 1.0", "licence": LICENCE, "url": LICENCE_URL}]
    return index_meta(nations={NATION: ("Singapore", zones)}, indicators=INDICATORS, decile_note=DECILE_NOTE,
                      coverage_note=COVERAGE_NOTE, sources=sources)


def build_zones(out_dir: Path) -> dict:
    """Write ``zones.pmtiles`` and ``zones-meta.json`` for Singapore."""
    sub, _area, residents = read_dwelling(csv_rows(fetch_dataset(DWELLING)))
    path = fetch_dataset(BOUNDARIES)
    by_name = codes_by_name(path)
    missing = [n for n in sub if n.upper() not in by_name]
    if missing:
        raise RuntimeError(f"subzones in the table but not in the boundaries: {missing[:5]}")
    scored = {by_name[n.upper()]: v for n, v in scores(sub, residents).items()}
    names = {by_name[n.upper()]: n for n in sub}
    data = zone_data(NATION, names, {"overall": deciles(scored)})
    feats = boundaries(path, {n.upper(): n for n in sub})
    return write_zones(out_dir, feats, data, CODE_KEY, NAME_KEY, lambda counts: meta(counts[NATION]))
