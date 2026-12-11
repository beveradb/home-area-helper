"""Spain's neighbourhood measure: homearea.info's own economic-hardship index for census sections
(secciones censales), made from the open tables of the Instituto Nacional de Estadística (INE)
(2026-12-08).

Spain has no current official small-area deprivation index. The only published one is the
Sociedad Española de Epidemiología's "Índice de Privación 2011" (2011 census, 2011 sections; its
2021 edition is planned, not published): too old to show, so it is read here only to check ours
against (``correlation_with_ip2011``). So this is our index, made the way ``acs.py`` makes the US
one (``index.combine``): never call it INE's.

**Scope** (decision by the lead session, 2026-12-08, for the owner to check): the peninsula and
the Balearic Islands. The sections of the Canaries (provinces 35 and 38: another time zone and a
separate map extract; a second region later), Ceuta (51) and Melilla (52: a box reaching them
takes in northern Morocco) are left out (``LEFT_OUT``), and are not among the sections ranked.

**Sources**, all INE, CC BY 4.0 (its "Aviso legal": credit INE, give the date, don't suggest INE
endorses the reuse):

- *Atlas de distribución de renta de los hogares* (ADRH), 2024 figures, from tax records: an
  experimental statistic. There is no national file: each province has its own tables
  (``ADRH_TABLES``), read through INE's JSON service one request at a time with a pause between,
  each response kept under ``hah-data-cache/es/adrh/`` (so a build that stops carries on from
  where it was). Two requests a province: the income table (net income per person, median income
  per consumption unit) and the relative-thresholds table (the share of people below 60% of the
  national median income per consumption unit: the at-risk-of-poverty rate), sex "Total" only.
- *Censo anual de población*, 2024 figures: national files by section (about 360 MB each, four
  years by sex), ``66594`` people aged 16 or over by relation with activity and ``66592`` people
  aged 15 or over by level of studies. Only the rows for both sexes together and the latest year
  are read; what is read is kept beside each file as a small JSON.
- Boundaries: INE's ``seccionado_2025`` (the sections of 1 January 2025, which the 2024 figures
  of both sources use: 36,554 sections, 35,047 of them in scope), a shapefile in ETRS89 / UTM
  zone 30N.

**The index** (decisions by the lead session for the owner to check). Five measures, each
standardised across the sections in scope, turned so that higher is better, and averaged with
equal weights; a section needs at least four of them (``MIN_MEASURES``). Sections are then ranked
into tenths among Spain's (the peninsula's and the Balearics'), **10 the least hardship**.

- ``median_income``: the median income per consumption unit, euros (ADRH)
- ``poverty``: the share of people whose income per consumption unit is below 60% of the median (ADRH)
- ``unemployment``: the unemployed as a share of the employed and unemployed (census: ``Parado/a /
  (Ocupado/a + Parado/a)``)
- ``low_education``: people whose highest studies are the first stage of secondary education or
  less, as a share of people aged 15 or over (census)
- ``no_degree``: people without higher education, as a share of people aged 15 or over (census)

Three more indicators come from one measure each: ``income`` (the net income per person, euros:
the figure people know, and not one of the five), ``employment`` (unemployment) and
``education`` (low education).

**Missing figures.** INE publishes nothing for sections under 50 inhabitants in the census, and
withholds ADRH figures for the smallest sections (a null value). A missing figure and a rate over
fewer than ``MIN_BASE`` people are *missing*, not zero. A section with fewer than four measures
has no index and is left out of the layer (1,657 of the 35,047 sections in scope: 33,390 are
scored). ADRH also caps its figures at both ends (no section is given a net income per person
under 5,828 or over 40,089 euros, or a poverty share over 58.8%): the ranking keeps the ties.

**Protected characteristics.** Nothing about nationality, country of birth, age, sex or
household type is an ingredient. Not requested or read at all: ADRH's tables by nationality and
by age band, its demographic indicators (average age, share aged 65 or over and under 18, share
of Spanish nationals, one-person households, household size) and its income sources (the pension
share is a proxy for age); the census tables by country of birth (66593, 66595); every "Hombres"
and "Mujeres" row. "Aged 15 or over" and "aged 16 or over" are only the populations the census
tables count. Not used from the activity table: pensioners (age, disability), students and "other
inactivity". Borderline, kept: education falls with age across a population (older people
studied for fewer years), so the two education measures lean a little against sections with many
old people.
"""

from __future__ import annotations

import csv
import json
import math
import time
import zipfile
from collections.abc import Iterable, Iterator
from pathlib import Path

import requests

from ..sources import USER_AGENT, Source, cache_dir, fetch
from .acs import HARDSHIP_LEVELS
from .index import Indicator, combine, deciles, geojson_features, index_meta, write_zones, zone_data

NATION = "es"
YEAR = 2024  # the figures' year; the sections are those of 1 January of the next
CODE_KEY = "CUSEC"  # province (2) + municipality (3) + district (2) + section (3)
MIN_MEASURES = 4
#: the fewest people a rate is worked out over (the census's own threshold for publishing a section)
MIN_BASE = 50
#: provinces outside the region: Las Palmas and Santa Cruz de Tenerife (the Canaries), Ceuta, Melilla
LEFT_OUT = frozenset({"35", "38", "51", "52"})
#: seconds between two requests to INE's service
PAUSE_S = 1.5

INE_LICENCE = "CC BY 4.0"
INE_LEGAL_URL = "https://www.ine.es/dyngs/AYU/index.htm?cid=125"
ADRH_URL = "https://www.ine.es/dynt3/inebase/index.htm?padre=7132"
CENSO_URL = "https://www.ine.es/dynt3/inebase/index.htm?padre=10608&capsel=10614"
ADRH_API = "https://servicios.ine.es/wstempus/js/ES/DATOS_TABLA/{table}?nult=1&tip=AM&{filters}"
ADRH_ATTRIBUTION = f"INE, Atlas de distribución de renta de los hogares {YEAR}"

#: province -> (its "Indicadores de renta media y mediana" table, its "umbrales relativos por
#: sexo" table). The second is usually the first plus 5; Gipuzkoa's is not. All 52 are listed;
#: ``LEFT_OUT`` are not fetched.
ADRH_TABLES: dict[str, tuple[int, int]] = {
    "02": (30656, 30661), "03": (30833, 30838), "04": (30842, 30847), "01": (30851, 30856), "33": (30860, 30865),
    "05": (30869, 30874), "06": (30878, 30883), "07": (30887, 30892), "08": (30896, 30901), "48": (30917, 30922),
    "09": (30926, 30931), "10": (30935, 30940), "11": (30944, 30949), "39": (30953, 30958), "12": (30962, 30967),
    "13": (30971, 30976), "14": (30980, 30985), "15": (30989, 30994), "16": (30998, 31003), "20": (31007, 37742),
    "17": (31016, 31021), "18": (31025, 31030), "19": (31034, 31039), "21": (31043, 31048), "22": (31052, 31057),
    "23": (31061, 31066), "24": (31070, 31075), "25": (31079, 31084), "27": (31088, 31093), "28": (31097, 31102),
    "29": (31106, 31111), "30": (31115, 31120), "31": (31124, 31129), "32": (31133, 31138), "34": (31142, 31147),
    "35": (31151, 31156), "36": (31160, 31165), "26": (31169, 31174), "37": (31178, 31183), "38": (31187, 31192),
    "40": (31196, 31201), "41": (31205, 31210), "42": (31214, 31219), "43": (31223, 31228), "44": (31232, 31237),
    "45": (31241, 31246), "46": (31250, 31255), "47": (31259, 31264), "49": (31268, 31273), "50": (31277, 31282),
    "51": (31286, 31291), "52": (31295, 31300),
}

# INE's ids for the values asked for (``tv=<variable>:<value>``) and which of our figures each is
NET_INCOME_PER_PERSON, MEDIAN_INCOME_PER_UNIT, BELOW_60_OF_MEDIAN, SEX_TOTAL = 284048, 382441, 322972, 451
INCOME_FILTERS = f"tv=482:{NET_INCOME_PER_PERSON}&tv=482:{MEDIAN_INCOME_PER_UNIT}"
POVERTY_FILTERS = f"tv=18:{SEX_TOTAL}&tv=848:{BELOW_60_OF_MEDIAN}"
ADRH_VALUES = {NET_INCOME_PER_PERSON: "net_income", MEDIAN_INCOME_PER_UNIT: "median_income", BELOW_60_OF_MEDIAN: "poverty"}

CENSO_ACTIVITY = Source(
    key="es/censo/66594.csv",
    url="https://www.ine.es/jaxiT3/files/t/es/csv_bdsc/66594.csv",
    licence=INE_LICENCE,
    attribution=f"INE, Censo anual de población {YEAR}: población de 16 y más años por relación con la actividad, por sección censal",
)
CENSO_EDUCATION = Source(
    key="es/censo/66592.csv",
    url="https://www.ine.es/jaxiT3/files/t/es/csv_bdsc/66592.csv",
    licence=INE_LICENCE,
    attribution=f"INE, Censo anual de población {YEAR}: población de 15 y más años por nivel de estudios, por sección censal",
)
SECTIONS = Source(
    key="es/seccionado_2025.zip",
    url="https://www.ine.es/prodyser/cartografia/seccionado_2025.zip",
    licence=INE_LICENCE,
    attribution="INE, cartografía de secciones censales a 1 de enero de 2025",
)
#: validation only, never shown: the published 2011 index (no licence stated on its page)
IP2011 = Source(
    key="es/IP2011_RE.xlsx",
    url="https://www.seepidemiologia.es/documents/dummy/IP2011_RE.xlsx",
    licence="not stated (used to check our index, not published)",
    attribution="Sociedad Española de Epidemiología, Índice de Privación 2011",
)

EMPLOYED, UNEMPLOYED = "Ocupado/a", "Parado/a"
PRIMARY, LOWER_SECONDARY, HIGHER, ALL = ("Educación primaria e inferior", "Primera etapa de Educación Secundaria y similar",
                                         "Educación superior", "Total")

#: measure of the index -> whether higher is better
MEASURES: dict[str, bool] = {
    "median_income": True,
    "poverty": False,
    "unemployment": False,
    "low_education": False,
    "no_degree": False,
}
#: the indicators made from one figure each: (figure, whether higher is better)
SINGLE: dict[str, tuple[str, bool]] = {"income": ("net_income", True), "employment": ("unemployment", False),
                                       "education": ("low_education", False)}

INDICATORS = [
    Indicator("overall", "Economic hardship", f"homearea.info index from INE figures for {YEAR}", featured=True, chip="Hardship",
              scale=("Most hardship", "Least hardship"), ends=("Anywhere", "Only the lowest-hardship areas"),
              help="Five figures about the people living in a census section, weighted equally: typical income, how many "
                   "people live on a low income, unemployment, and how many adults left education early or have no "
                   "higher education. They come from Spain's statistics office, INE. Areas are compared with the rest "
                   "of mainland Spain and the Balearic Islands (the Canary Islands, Ceuta and Melilla are not on this "
                   "map yet). homearea.info puts the figures together; it is not an official index."),
    Indicator("income", "Income", "Renta neta media por persona", featured=True, scale=("Lowest incomes", "Highest incomes"),
              ends=("Anywhere", "Only the highest-income areas"),
              help="The average income per person after tax, from tax records. Published by Spain's statistics office, "
                   "INE, in its atlas of household income."),
    Indicator("education", "Education", "Estudios hasta primera etapa de secundaria", featured=True,
              scale=("Fewest qualifications", "Most qualifications"), ends=("Anywhere", "Only the most qualified areas"),
              help="How many people aged 15 or over studied beyond the first stage of secondary school. From the "
                   "yearly census of Spain's statistics office, INE."),
    Indicator("employment", "Employment", "Parados sobre ocupados y parados",
              scale=("Most unemployment", "Least unemployment"), ends=("Anywhere", "Only the lowest-unemployment areas"),
              help="How many of the people who are working or looking for work are unemployed. From the yearly census "
                   "of Spain's statistics office, INE."),
]

DECILE_NOTE = ("Ranked among the census sections of mainland Spain and the Balearic Islands (about 35,000, each of 1,000 to "
               f"2,500 people) on homearea.info's own index, made from INE's figures for {YEAR}: 1 is the tenth with the "
               "most economic hardship, 10 the least.")
COVERAGE_NOTE = ("Economic hardship is only measured inside Spain: the mainland and the Balearic Islands. Portugal, France, "
                 "Andorra and Gibraltar are left out when you use it, and so are the Canary Islands, Ceuta and Melilla "
                 "(not part of this map yet) and sections with too few people for INE to publish figures.")


# ---- ADRH: income and poverty, a province at a time ----------------------------------------------
def adrh_path(table: int, what: str) -> Path:
    return cache_dir() / f"es/adrh/{table}-{what}-{YEAR}.json"


def adrh_series(table: int, what: str, filters: str, *, get=None, pause: float = PAUSE_S) -> list[dict]:
    """One ADRH table's latest year from INE's JSON service (the series named by ``filters``),
    cached as received. One request, then a pause: the caller asks for them one after another.
    INE answers a refusal as JSON too (``{"status": …}``): that is an error, not data, and is not kept."""
    path = adrh_path(table, what)
    if path.exists() and path.stat().st_size > 0:
        return json.loads(path.read_text(encoding="utf-8"))
    url = ADRH_API.format(table=table, filters=filters)
    last: Exception | None = None
    for attempt in range(2):
        try:
            r = (get or requests.get)(url, headers={"User-Agent": USER_AGENT}, timeout=300)
            if r.status_code != 200:
                raise RuntimeError(f"HTTP {r.status_code}")
            data = json.loads(r.content.decode("utf-8"))
            if not isinstance(data, list) or not data:
                raise RuntimeError(f"no series: {str(data)[:200]}")
            break
        except (requests.RequestException, RuntimeError, ValueError) as e:
            last = e
            time.sleep(pause * 4 * (attempt + 1))
    else:
        raise RuntimeError(f"INE table {table} ({what}): {last}")
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".partial")
    tmp.write_bytes(r.content)
    tmp.replace(path)
    time.sleep(pause)
    return data


def parse_adrh(series: Iterable[dict]) -> dict[str, dict[str, float]]:
    """``values[figure][section]`` from one response: the series that are about a section
    (municipalities and districts are in the table too), for both sexes together, with a value."""
    out: dict[str, dict[str, float]] = {}
    for s in series:
        code = figure = None
        total = True
        for m in s.get("MetaData") or ():
            if m.get("T3_Variable") == "Secciones":
                code = str(m.get("Codigo") or "").strip()
            elif m.get("T3_Variable") == "Sexo":
                total = m.get("Id") == SEX_TOTAL
            elif m.get("Id") in ADRH_VALUES:
                figure = ADRH_VALUES[m["Id"]]
        if not code or len(code) != 10 or figure is None or not total:
            continue
        data = s.get("Data") or ()
        value = data[0].get("Valor") if data else None
        if value is None or data[0].get("Anyo") != YEAR:
            continue
        value = float(value)
        if math.isnan(value) or (figure != "poverty" and value <= 0):
            continue
        out.setdefault(figure, {})[code] = value
    return out


def read_adrh(provinces: Iterable[str] | None = None, *, get=None, pause: float = PAUSE_S) -> dict[str, dict[str, float]]:
    """Net income per person, median income per consumption unit and the share below 60% of the
    median, per section, for every province in scope (two requests each, one at a time)."""
    out: dict[str, dict[str, float]] = {"net_income": {}, "median_income": {}, "poverty": {}}
    strays: list[tuple[str, str, float]] = []
    for province in sorted(provinces if provinces is not None else set(ADRH_TABLES) - LEFT_OUT):
        income, thresholds = ADRH_TABLES[province]
        for table, what, filters in ((income, "income", INCOME_FILTERS), (thresholds, "poverty", POVERTY_FILTERS)):
            got = parse_adrh(adrh_series(table, what, filters, get=get, pause=pause))
            own = sum(1 for values in got.values() for code in values if code.startswith(province))
            total = sum(len(values) for values in got.values())
            if not own or own < 0.9 * total:
                # no sections, or another province's: a wrong table id is worth stopping for
                raise RuntimeError(f"INE table {table} ({what}): {own} of {total} section figures for {YEAR} are province {province}'s")
            for figure, values in got.items():
                for code, value in values.items():
                    # a table can carry a stray section of another province (Balears' has one of
                    # Alicante's): kept only where its own province's table has no figure for it
                    if code.startswith(province):
                        out[figure][code] = value
                    elif code[:2] not in LEFT_OUT:
                        strays.append((figure, code, value))
    for figure, code, value in strays:
        out[figure].setdefault(code, value)
    return out


# ---- the yearly census: activity and studies, national files -------------------------------------
def es_count(text: str) -> float | None:
    """A count as INE's CSVs write it: a dot between thousands ("1.344"), a comma for decimals,
    blank or "." or ".." where there is none."""
    t = (text or "").strip()
    if not t or not any(ch.isdigit() for ch in t):
        return None
    try:
        return float(t.replace(".", "").replace(",", "."))
    except ValueError:
        return None


def parse_censo(rows: Iterable[list[str]], keep: Iterable[str]) -> dict[str, dict[str, float]]:
    """``counts[section][category]`` from a census file's rows (``Total Nacional; Provincias;
    Municipios; Secciones; Sexo; <category>; Periodo; Total``): the sections in scope, both sexes
    together, the year ``YEAR``, the categories in ``keep``. Rows by sex are skipped unread."""
    keep = set(keep)
    year = str(YEAR)
    out: dict[str, dict[str, float]] = {}
    for row in rows:
        if len(row) < 8 or row[4] != "Total" or row[6] != year or row[5] not in keep:
            continue
        code = row[3][:10]
        if len(code) != 10 or not code.isdigit() or code[:2] in LEFT_OUT:
            continue
        value = es_count(row[7])
        if value is not None:
            out.setdefault(code, {})[row[5]] = value
    return out


def read_censo(src: Source, keep: tuple[str, ...]) -> dict[str, dict[str, float]]:
    """A census file's counts per section (``parse_censo``), kept as a small JSON beside the file
    so the 360 MB are read once. INE's server sometimes ends these downloads early: a file with
    too few sections is refused, not used."""
    small = cache_dir() / src.key.replace(".csv", f"-{YEAR}.json")
    if small.exists() and small.stat().st_size > 0:
        return json.loads(small.read_text(encoding="utf-8"))
    path = fetch(src, timeout=1200)
    with open(path, encoding="utf-8-sig", newline="") as f:
        counts = parse_censo(csv.reader(f, delimiter=";"), keep)
    if len(counts) < 30_000:
        raise RuntimeError(f"{path}: only {len(counts)} sections: the download was cut short. Delete it and build again.")
    tmp = small.with_name(small.name + ".partial")
    tmp.write_text(json.dumps(counts, separators=(",", ":")), encoding="utf-8")
    tmp.replace(small)
    return counts


def _share(num: float | None, base: float | None) -> float | None:
    if num is None or base is None or base < MIN_BASE:
        return None
    return min(1.0, num / base)


def censo_measures(activity: dict[str, dict[str, float]], education: dict[str, dict[str, float]]) -> dict[str, dict[str, float]]:
    """Unemployment, low education and no higher education per section, from the census counts."""
    out: dict[str, dict[str, float]] = {"unemployment": {}, "low_education": {}, "no_degree": {}}
    for code, c in activity.items():
        employed, unemployed = c.get(EMPLOYED), c.get(UNEMPLOYED)
        rate = _share(unemployed, None if employed is None or unemployed is None else employed + unemployed)
        if rate is not None:
            out["unemployment"][code] = rate
    for code, c in education.items():
        total, primary, lower, higher = c.get(ALL), c.get(PRIMARY), c.get(LOWER_SECONDARY), c.get(HIGHER)
        low = _share(None if primary is None or lower is None else primary + lower, total)
        degree = _share(higher, total)
        if low is not None:
            out["low_education"][code] = low
        if degree is not None:
            out["no_degree"][code] = 1.0 - degree
    return out


# ---- the index ---------------------------------------------------------------------------------
def figures() -> dict[str, dict[str, float]]:
    """Every figure per section (``values[figure][section]``): ADRH's three and the census's three."""
    values = read_adrh()
    values.update(censo_measures(read_censo(CENSO_ACTIVITY, (EMPLOYED, UNEMPLOYED)),
                                 read_censo(CENSO_EDUCATION, (ALL, PRIMARY, LOWER_SECONDARY, HIGHER))))
    return values


def hardship_scores(values: dict[str, dict[str, float]]) -> dict[str, float]:
    """The index before ranking: higher is less hardship."""
    return combine([(values.get(m, {}), up) for m, up in MEASURES.items()], at_least=MIN_MEASURES)


def ranked(values: dict[str, dict[str, float]]) -> dict[str, dict[str, int]]:
    """Deciles per indicator (``ranked[indicator][section]``), **10 the least hardship**."""
    out = {"overall": deciles(hardship_scores(values))}
    for indicator, (figure, up) in SINGLE.items():
        out[indicator] = deciles(values.get(figure, {}), higher_is_better=up)
    return out


# ---- validation against the published 2011 index ---------------------------------------------------
def read_ip2011(xlsx: Path) -> dict[str, float]:
    """``IP2011`` per section code of 2011 (a standardised score: higher is more deprived)."""
    import openpyxl

    wb = openpyxl.load_workbook(xlsx, read_only=True)
    try:
        out: dict[str, float] = {}
        col: tuple[int, int] | None = None
        ws = wb.worksheets[0]
        ws.reset_dimensions()  # the sheet declares one column; its rows have eight
        for row in ws.iter_rows(values_only=True):
            if col is None:
                head = [str(c).strip() if c is not None else "" for c in row]
                if "CUSEC" in head and "IP2011" in head:
                    col = (head.index("CUSEC"), head.index("IP2011"))
                continue
            if len(row) <= max(col):
                continue
            code, value = row[col[0]], row[col[1]]
            if code is None or not isinstance(value, (int, float)):
                continue
            code = str(code).strip().zfill(10)
            if code[:2] not in LEFT_OUT:
                out[code] = float(value)
        return out
    finally:
        wb.close()


def correlation_with_ip2011(values: dict[str, dict[str, float]] | None = None) -> tuple[float, int]:
    """Spearman's rank correlation of our index with the 2011 one (turned round, so that agreement
    is positive) over the sections whose code exists in both, and how many those are. A code that
    is in both years is usually, not always, the same streets: sections are split and merged."""
    from .index import spearman

    ours = hardship_scores(values if values is not None else figures())
    return spearman(ours, {c: -v for c, v in read_ip2011(fetch(IP2011)).items()})


# ---- boundaries and the build --------------------------------------------------------------------
ARTICLES = {"el", "la", "los", "las", "l'", "els", "les", "es", "sa", "ses", "s'", "a", "o", "os", "as"}


def municipality_name(nmun: str) -> str:
    """INE files a municipality under its noun ("Acebeda, La", "Coruña, A", "Atzúbia, l'", "Alqueries,
    les/Alquerías del Niño Perdido"): written the way it is said ("La Acebeda", "l'Atzúbia")."""
    def one(name: str) -> str:
        head, sep, article = name.strip().rpartition(", ")
        if not sep or article.lower() not in ARTICLES:
            return name.strip()
        return f"{article}{head}" if article.endswith("'") else f"{article} {head}"

    return "/".join(one(part) for part in (nmun or "").split("/"))


def section_name(props: dict) -> str:
    """ "Madrid (01-001)": the municipality with the section's district and number (sections have no names)."""
    code = str(props.get(CODE_KEY) or "")
    return f"{municipality_name(str(props.get('NMUN') or ''))} ({code[5:7]}-{code[7:10]})".strip()


def sections_shapefile() -> Path:
    """The sections' shapefile, unpacked beside its zip (the zip's folder name is not UTF-8, which
    GDAL's zip reader refuses, so its members are written out under their own names)."""
    zipped = fetch(SECTIONS)
    folder = zipped.with_suffix("")
    shp = next(iter(folder.glob("*.shp")), None) if folder.exists() else None
    if shp is None:
        folder.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(zipped) as z:
            for info in z.infolist():
                name = info.filename.replace("\\", "/").rsplit("/", 1)[-1]
                if name and not info.is_dir():
                    (folder / name).write_bytes(z.read(info))
        shp = next(iter(folder.glob("*.shp")))
    return shp


def section_features() -> Iterator[dict]:
    """The sections in scope in WGS84 (from ETRS89 / UTM zone 30N), each with its ``CUSEC`` and ``NMUN``."""
    quoted = ",".join(f"'{p}'" for p in sorted(LEFT_OUT))
    return geojson_features(sections_shapefile(), select=(CODE_KEY, "NMUN"), s_srs="EPSG:25830", where=f"CPRO NOT IN ({quoted})",
                            cache=cache_dir() / "es/seccionado_2025.geojsonseq")


def names_from(features: Iterable[dict]) -> dict[str, str]:
    return {str(f["properties"][CODE_KEY]): section_name(f["properties"]) for f in features}


def meta(zones: int) -> dict:
    sources = [
        {"name": ADRH_ATTRIBUTION, "licence": INE_LICENCE, "url": ADRH_URL},
        {"name": CENSO_ACTIVITY.attribution, "licence": INE_LICENCE, "url": CENSO_URL},
        {"name": CENSO_EDUCATION.attribution, "licence": INE_LICENCE, "url": CENSO_URL},
        {"name": SECTIONS.attribution, "licence": INE_LICENCE, "url": "https://www.ine.es/ss/Satellite?c=Page&cid=1259952026632&pagename=ProductosYServicios%2FPYSLayout"},
    ]
    m = index_meta(nations={NATION: ("Spain", zones)}, indicators=INDICATORS, decile_note=DECILE_NOTE, coverage_note=COVERAGE_NOTE,
                   sources=sources)
    # the hardship index's own level words (as the US one's): it doesn't call places "best" and "worst"
    m["indicators"][0]["words"]["levels"] = [dict(level) for level in HARDSHIP_LEVELS]
    return m


def build_zones(out_dir: Path) -> dict:
    """Write ``zones.pmtiles`` and ``zones-meta.json`` for Spain."""
    values = figures()
    names = names_from(section_features())
    data = zone_data(NATION, names, ranked(values))
    return write_zones(out_dir, section_features(), data, CODE_KEY, None, lambda counts: meta(counts[NATION]))
