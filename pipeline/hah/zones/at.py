"""Austria's neighbourhood measure: homearea.info's own index of economic hardship per commune
(Gemeinde), with Vienna as its 23 districts, from Statistik Austria's register-based labour-market
statistics for 2024 (2026-12-09).

**No published index to use.** Andrew's rule (2026-12-08) is to use a public deprivation index
wherever one exists; Austria publishes none for small areas (checked again on 2026-12-09: Statistik
Austria's open-data catalogue, Stadt Wien's, data.gv.at). Everything finer than a commune is sold:
the census packages per Zählsprengel (about 1,000 people) and on the 250 m grid (income
€9,267.30 a package, for internal or scientific use). Vienna publishes nothing socio-economic per
Zählbezirk (250 of them): only counts of buildings, dwellings and workplaces. So this is our own
index, made as ``pt.py`` and ``es.py`` make theirs (``index.combine``): never call it Statistik
Austria's.

**Source.** "Gemeindeergebnisse der Abgestimmten Erwerbsstatistik und Arbeitsstättenzählung ab
2011" (``OGDEXT_AEST_GEMTAB_1``, CC BY 4.0): one row per commune and year, the register count of
31 October, 2011 to 2024. 2024 has 2,115 units: 2,092 communes and Vienna's 23 districts (codes
``90101``…``92301``), 9,189,929 people. Columns read (percentages, decimal comma):

- ``ALQ_15PLUS``: the unemployment rate (higher is worse)
- ``EDU_15_TER``: the share of people 15 and over with a tertiary education (higher is better)
- ``EDU_15_SEK``: the share whose highest is upper-secondary; with ``EDU_15_TER`` it gives the
  share with compulsory schooling only, ``100 - SEK - TER`` (higher is worse)

**The index** (decisions by this session, for the owner to check): the three measures,
standardised across Austria's units, turned so that higher is better and averaged with equal
weights; ranked into tenths, **10 the least hardship**. Left out: the employment rate
(``EWTQ_15BIS64``: much of its spread is students and early retirement, so it measures age as much
as hardship), the shares of children and of people over 65 (age), foreign nationals (nationality),
household size and families (family status). Two more indicators come from one measure each:
education (compulsory schooling only) and employment (the unemployment rate). No income: none is
published per commune as open data.

**What it can't do.** One value per commune: Graz (300,000 people), Linz, Salzburg and Innsbruck
each have one value from edge to edge, and Vienna's districts hold 16,000 to 227,000 people. Most
communes are small (the median has about 1,900 people), so in the country and small towns it is
close to a neighbourhood figure. Validated against Vienna's net income per employee by district
(Stadt Wien, wage-tax statistics 2021): see ``docs/DATA.md``, "Austria".

**Boundaries.** Statistik Austria's communes of 1 January 2024 (``STATISTIK_AUSTRIA_GEM_20240101``,
CC BY 4.0; Austria Lambert, EPSG:31287): 2,115 polygons, Vienna as its 23 districts, the same list
as the 2024 figures (the 2025 layer has merged Söchau into Fürstenfeld).
"""

from __future__ import annotations

import csv
import io
from collections.abc import Iterable, Iterator
from pathlib import Path

from ..sources import Source, fetch
from .acs import HARDSHIP_LEVELS
from .index import Indicator, combine, deciles, geojson_features, index_meta, number, write_zones, zone_data

NATION = "at"
YEAR = "2024"
CODE_KEY = "g_id"
NAME_KEY = "g_name"
MIN_MEASURES = 3

LICENCE = "CC BY 4.0 (Statistik Austria)"
OGD_PAGE = "https://data.statistik.gv.at/web/meta.jsp?dataset=OGDEXT_AEST_GEMTAB_1"
GEMTAB = Source(
    key="at/OGDEXT_AEST_GEMTAB_1.csv",
    url="https://data.statistik.gv.at/data/OGDEXT_AEST_GEMTAB_1.csv",
    licence=LICENCE,
    attribution="Statistik Austria, Abgestimmte Erwerbsstatistik, Gemeindeergebnisse (31 October 2024)",
)
BOUNDARIES = Source(
    key="at/STATISTIK_AUSTRIA_GEM_20240101.zip",
    url="https://www.statistik.gv.at/gs-open/GEODATA/ows?service=WFS&version=1.0.0&request=GetFeature"
        "&typeName=GEODATA:STATISTIK_AUSTRIA_GEM_20240101&outputFormat=SHAPE-ZIP&format_options=CHARSET:UTF-8",
    licence=LICENCE,
    attribution="Statistik Austria, Gemeindegrenzen 1 January 2024 (Vienna by district)",
)
BOUNDARIES_PAGE = "https://data.statistik.gv.at/web/meta.jsp?dataset=OGDEXT_GEM_1"

#: measure of the index -> whether higher is better
MEASURES: dict[str, bool] = {"unemployment": False, "tertiary": True, "compulsory_only": False}
#: the indicators made from one measure each
SINGLE: dict[str, tuple[str, bool]] = {"education": ("compulsory_only", False), "employment": ("unemployment", False)}

INDICATORS = [
    Indicator("overall", "Economic hardship", "homearea.info index from Statistik Austria figures (2024)", featured=True,
              chip="Hardship", scale=("Most hardship", "Least hardship"), ends=("Anywhere", "Only the lowest-hardship areas"),
              help="Three figures about the people living in a commune, weighted equally: unemployment, how many adults "
                   "left school after the compulsory years, and how many have a degree or other tertiary education. They "
                   "come from Statistik Austria's register count of October 2024. It has one value per commune, and Vienna "
                   "one per district, so it cannot tell neighbourhoods apart inside Graz, Linz, Salzburg or a Vienna "
                   "district. homearea.info puts the figures together; it is not an official index, and it has no income "
                   "figure in it."),
    Indicator("education", "Education", "Anteil mit höchstens Pflichtschulabschluss (15+)", featured=True,
              scale=("Fewest qualifications", "Most qualifications"), ends=("Anywhere", "Only the most qualified areas"),
              help="How many people aged 15 and over have no qualification beyond compulsory school. From Statistik "
                   "Austria's register count of October 2024."),
    Indicator("employment", "Employment", "Arbeitslosenquote (15+)",
              scale=("Most unemployment", "Least unemployment"), ends=("Anywhere", "Only the lowest-unemployment areas"),
              help="How many of the people who are working or looking for work are unemployed. From Statistik Austria's "
                   "register count of October 2024."),
]

DECILE_NOTE = ("Ranked among Austria's communes and Vienna's districts (2,115, from 40 people to 227,000) on homearea.info's "
               "own index, made from Statistik Austria's figures for 2024: 1 is the tenth with the most economic hardship, "
               "10 the least.")
COVERAGE_NOTE = ("One value per commune, and in Vienna per district: a town has the same value everywhere in it, so this can't "
                 "pick out the better parts of a town. The figures stop at the Austrian border.")


def read_gemtab(rows: Iterable[dict], year: str = YEAR) -> tuple[dict[str, dict[str, float]], dict[str, str]]:
    """``{measure: {code: value}}`` and each unit's name for one year of the commune table
    (``;``-separated, decimal comma). Vienna's districts are written "Wien-Neubau": kept as the
    table writes them."""
    out: dict[str, dict[str, float]] = {m: {} for m in MEASURES}
    names: dict[str, str] = {}
    for r in rows:
        if (r.get("JAHR") or "").strip() != year:
            continue
        code = (r.get("GCD") or "").strip()
        if not (len(code) == 5 and code.isdigit()):
            continue
        names[code] = (r.get("GEM_NAME") or code).strip()
        une, ter, sek = number(r.get("ALQ_15PLUS")), number(r.get("EDU_15_TER")), number(r.get("EDU_15_SEK"))
        if une is not None:
            out["unemployment"][code] = une
        if ter is not None:
            out["tertiary"][code] = ter
        if ter is not None and sek is not None:
            out["compulsory_only"][code] = max(0.0, 100.0 - sek - ter)
    if not names:
        raise RuntimeError(f"the commune table has no rows for {year}")
    return out, names


def gemtab_rows(path: Path) -> Iterator[dict]:
    with open(path, encoding="utf-8-sig", newline="") as f:
        yield from csv.DictReader(io.StringIO(f.read()), delimiter=";")


def hardship_scores(values: dict[str, dict[str, float]]) -> dict[str, float]:
    return combine([(values[m], up) for m, up in MEASURES.items()], at_least=MIN_MEASURES)


def ranked(values: dict[str, dict[str, float]]) -> dict[str, dict[str, int]]:
    out = {"overall": deciles(hardship_scores(values))}
    for ind, (measure, up) in SINGLE.items():
        out[ind] = deciles(values[measure], higher_is_better=up)
    return out


def boundaries() -> Iterator[dict]:
    for f in geojson_features(fetch(BOUNDARIES), select=(CODE_KEY, NAME_KEY)):
        f["properties"][CODE_KEY] = str(f["properties"][CODE_KEY]).strip().strip('"')
        yield f


def meta(zones: int) -> dict:
    sources = [{"name": GEMTAB.attribution, "licence": LICENCE, "url": OGD_PAGE},
               {"name": BOUNDARIES.attribution, "licence": LICENCE, "url": BOUNDARIES_PAGE}]
    m = index_meta(nations={NATION: ("Austria", zones)}, indicators=INDICATORS, decile_note=DECILE_NOTE,
                   coverage_note=COVERAGE_NOTE, sources=sources)
    m["indicators"][0]["words"]["levels"] = [dict(level) for level in HARDSHIP_LEVELS]
    return m


def build_zones(out_dir: Path) -> dict:
    """Write ``zones.pmtiles`` and ``zones-meta.json`` for Austria."""
    values, names = read_gemtab(gemtab_rows(fetch(GEMTAB)))
    data = zone_data(NATION, names, ranked(values))
    return write_zones(out_dir, boundaries(), data, CODE_KEY, None, lambda counts: meta(counts[NATION]))
