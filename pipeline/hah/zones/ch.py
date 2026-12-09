"""Switzerland's neighbourhood measure: the median equivalised net income of each commune's
taxpayers, from the Federal Tax Administration's statistics of the direct federal tax (ESTV,
tax year 2022), ranked into tenths among Switzerland's communes (2026-12-09).

**Why this figure.** Switzerland publishes no open deprivation index. The one small-area index,
Swiss-SEP 3 (ISPM Bern and the Swiss National Cohort, per building neighbourhood), is released
only under a signed research agreement, so it can't be used here. Nothing open about income,
education or work is published below the commune. The ESTV's "Statistische Kennzahlen direkte
Bundessteuer, natürliche Personen" give, for each commune, the number of taxpayers and the mean,
median and Gini of their taxable and net income, as they are and equivalised (adjusted for the
size of the household). The **median equivalised net income** (``median_reinka``) is the one
used: the median is not moved by a few very rich taxpayers (Wollerau's mean is two and a half
times its median), and equivalising makes a family's income comparable with a single person's.
The research (``docs/research/2026-12-08-countries/ch.md``) recommends it; the lead's brief
called it "commune taxable income", and taxable income ranks almost the same (it is net income
less social deductions).

It is one figure, so the region has one indicator, ``income``, and no ``overall`` (as Belgium).
No protected characteristic is measured: the file holds incomes and nothing about who earns them.

**What it can't do.** One value per commune: Zürich (420,000 people), Geneva, Basel, Bern and
Lausanne each have one value from edge to edge, and the help text says so (as Germany's GISD).
Most communes are small (the median has about 1,700 people), so in the country and the small
towns it is close to a neighbourhood figure. People taxed at source (many foreign workers
without a C permit) are not in the statistics.

**Boundaries.** swisstopo's swissBOUNDARIES3D of January 2022, layer ``tlm_hoheitsgebiet``,
communes (``objektart = 'Gemeindegebiet'``) of Switzerland (``icc = 'CH'``): 2,148 communes, the
same list as the ESTV's 2022 file. Later releases have fewer communes after mergers (2,131 in
2026), so the 2022 boundaries join every figure without a merger table; a merged commune shows
its old parts, each with its own figure and name. Joined on ``bfs_nummer`` (the FSO commune
number) to the ESTV's ``Gemeindenummer``. A commune's lake area is part of it (Lake Zürich is
divided among its shore communes); the travel-time answer never reaches the water, so the zone
over it is never drawn as an answer. The 2 Kommunanzen (land two communes share) and the 11
lake areas that belong to a canton alone have no figure.

Licences: the ESTV publishes no terms on its statistics pages ("© ESTV, terms not stated");
swisstopo's free geodata may be used, changed and published, commercially too, with "©swisstopo".
"""

from __future__ import annotations

import zipfile
from collections.abc import Iterator
from pathlib import Path

from ..sources import Source, fetch
from .index import INCOME_LEVELS, Indicator, deciles, geojson_features, index_meta, number, write_zones, zone_data

NATION = "ch"
YEAR = "2022"
CODE_KEY = "bfs_nummer"
NAME_KEY = "name"
#: the figure ranked: the median equivalised net income ("Reineinkommen, äquivalenzgewichtet")
MEDIAN = "median_reinka"
SHEET = "Gemeinden - Communes"

ESTV_PAGE = "https://www.estv.admin.ch/de/statistiken-zur-direkten-bundessteuer"
ESTV = Source(
    key=f"ch/statistik-dbst-np-kennzahlen-ohne-{YEAR}.xlsx",
    url="https://www.estv.admin.ch/dam/de/sd-web/amXSFCORT76a/statistik-dbst-np-kennzahlen-ohne-2022.xlsx",
    licence="© ESTV, terms not stated on its statistics pages",
    attribution="Eidgenössische Steuerverwaltung (ESTV), Statistische Kennzahlen direkte Bundessteuer, natürliche "
                "Personen, Steuerjahr 2022 (all taxpayers, with and without a tax bill)",
)
BOUNDARIES = Source(
    key="ch/swissboundaries3d_2022-01_2056_5728.gpkg.zip",
    url="https://data.geo.admin.ch/ch.swisstopo.swissboundaries3d/swissboundaries3d_2022-01/swissboundaries3d_2022-01_2056_5728.gpkg.zip",
    licence="swisstopo free geodata terms (OGD: free use with attribution ©swisstopo)",
    attribution="©swisstopo, swissBOUNDARIES3D (January 2022)",
)
SWISSTOPO_TERMS = "https://www.swisstopo.admin.ch/en/terms-of-use-free-geodata-and-geoservices"

INDICATORS = [
    Indicator("income", "Income", "Median equivalised net income per taxpayer (ESTV, tax year 2022)", featured=True,
              chip="Income", scale=("Lowest incomes", "Highest incomes"), ends=("Anywhere", "Only the highest-income areas"),
              levels=tuple(INCOME_LEVELS),
              help="The net income of the middle taxpayer in each commune, adjusted for the size of the household, from "
                   "the Federal Tax Administration's figures for 2022. It has one value per commune, so it cannot tell "
                   "districts apart inside Zürich, Geneva, Basel or any other town: each commune is one area. People "
                   "taxed at source are not counted."),
]
DECILE_NOTE = ("Ranked among Switzerland's communes on the Federal Tax Administration's median equivalised net income "
               "per taxpayer for 2022: 1 is the tenth with the lowest incomes, 10 the highest.")
COVERAGE_NOTE = ("One value per commune: a town, Zürich or Geneva included, has the same value everywhere in it, so this "
                 "can't pick out the better districts of a town. The figures stop at the Swiss border.")


def read_estv(rows: Iterator[tuple]) -> dict[str, tuple[str, float]]:
    """``{commune number: (name, median equivalised net income)}`` from the commune sheet's rows
    (the first is the header: German and French names on two lines, then the ESTV's own codes)."""
    it = iter(rows)
    header = [str(h or "").split("\n")[0].strip() for h in next(it)]
    col = {h: i for i, h in enumerate(header)}
    code_i, name_i, unit_i, value_i = col["Gemeindenummer"], col["Gemeinde"], col["Einheit ID"], col[MEDIAN]
    out: dict[str, tuple[str, float]] = {}
    for r in it:
        if not r or r[code_i] is None or (r[unit_i] or "").strip() != "T":
            continue
        value = number(r[value_i])
        if value is None or value <= 0:
            continue
        out[str(int(r[code_i]))] = (str(r[name_i]).strip(), value)
    if not out:
        raise RuntimeError("the ESTV file has no communes")
    return out


def estv_rows(path: Path) -> Iterator[tuple]:
    import openpyxl

    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    try:
        yield from wb[SHEET].iter_rows(values_only=True)
    finally:
        wb.close()


def ranked(estv: dict[str, tuple[str, float]]) -> dict[str, dict[str, int]]:
    return {"income": deciles({code: v for code, (_, v) in estv.items()})}


def _gpkg(zipped: Path) -> Path:
    gpkg = zipped.with_name(zipped.name.removesuffix(".zip"))
    if not (gpkg.exists() and gpkg.stat().st_size > 0):
        with zipfile.ZipFile(zipped) as z:
            inner = next(n for n in z.namelist() if n.endswith(".gpkg"))
            tmp = gpkg.with_name(gpkg.name + ".partial")
            with z.open(inner) as src, open(tmp, "wb") as dst:
                while chunk := src.read(1 << 20):
                    dst.write(chunk)
            tmp.replace(gpkg)
    return gpkg


def communes(features) -> Iterator[dict]:
    """One flat (2D) feature per commune, its parts (exclaves) joined, its number as text."""
    from shapely import force_2d, unary_union
    from shapely.geometry import mapping, shape

    parts: dict[str, list] = {}
    names: dict[str, str] = {}
    for f in features:
        p = f["properties"]
        code = str(int(p[CODE_KEY]))
        parts.setdefault(code, []).append(force_2d(shape(f["geometry"])))
        names[code] = p.get(NAME_KEY) or code
    for code, geoms in parts.items():
        geom = geoms[0] if len(geoms) == 1 else unary_union(geoms)
        yield {"type": "Feature", "properties": {CODE_KEY: code, NAME_KEY: names[code]}, "geometry": mapping(geom)}


def boundaries() -> Iterator[dict]:
    return communes(geojson_features(_gpkg(fetch(BOUNDARIES)), layer="tlm_hoheitsgebiet", select=(CODE_KEY, NAME_KEY),
                                     where="icc = 'CH' AND objektart = 'Gemeindegebiet'"))


def meta(zones: int) -> dict:
    sources = [{"name": ESTV.attribution, "licence": ESTV.licence, "url": ESTV_PAGE},
               {"name": BOUNDARIES.attribution, "licence": BOUNDARIES.licence, "url": SWISSTOPO_TERMS}]
    return index_meta(nations={NATION: ("Switzerland", zones)}, indicators=INDICATORS, decile_note=DECILE_NOTE,
                      coverage_note=COVERAGE_NOTE, sources=sources)


def build_zones(out_dir: Path) -> dict:
    estv = read_estv(estv_rows(fetch(ESTV)))
    names = {code: name for code, (name, _) in estv.items()}
    data = zone_data(NATION, names, ranked(estv), need="income")
    return write_zones(out_dir, boundaries(), data, CODE_KEY, NAME_KEY, lambda counts: meta(counts[NATION]))
