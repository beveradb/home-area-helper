"""Italy's neighbourhood measure: homearea.info's own index of economic hardship per small area,
from ISTAT's census sections of 2021 (2026-12-10).

**No published index to use.** Andrew's rule (2026-12-08) is to use a public deprivation index
wherever one exists. Italy has none for the whole country below the commune (checked again on
2026-12-10): ISTAT's IDISE covers 161 larger communes only, each scaled to its own mean, so it
can't rank Milan against Naples; IFC and IVSM are per commune (IVSM from the 2011 census). So this
is our own index, made as ``pt.py`` and ``at.py`` make theirs (``index.combine``): never call it
ISTAT's.

**Source.** "Basi territoriali e variabili censuarie", census of 2021 (ISTAT, CC BY 4.0): one
workbook per region, one row per populated census section (503,909), counts. Read:

- ``P14`` … ``P29``: people by five-year age band (the denominators of the age standardisation)
- ``P86`` + ``P87`` + ``P88``: people aged 9 and over with no qualification, primary or lower
  secondary only (higher is worse)
- ``P90``: people with a degree or other tertiary qualification (higher is better)
- ``P101``: people in work aged 15 to 64 (higher is better)

**Age.** Older Italians left school earlier, and students and the retired aren't in work, so the
three raw shares would mostly measure how old an area is. Each is **indirectly standardised for
age**: Italy's national rate for each of six broad age bands (Eurostat's Labour Force Survey for
2021, tied to the census's national totals: ``NATIONAL_RATES``), each area's expected count is
its own age bands times those rates, and the measure is observed over expected (an SMR), shrunk
a little towards 1 for areas with small expected counts (``SHRINK``). Age is used only for that.

**The index** (decisions by this session, for the owner to check): the three ratios,
standardised across Italy's areas, turned so that higher is better and averaged with equal
weights; ranked into tenths, **10 the least hardship**. Left out: citizenship (``IT*``, ``ST*``)
and household size (``PF*``), which are protected characteristics; empty dwellings (``A3``, mostly
holiday homes). No income at this level: none is published below the commune.

**Income** (a separate indicator): mean total income per taxpayer per commune, tax year 2024,
from the Ministry of Economy and Finance's tax statistics (Dipartimento delle Finanze; MEF's open
data). One value per commune.

**Areas.** Sections are tiny (the median has about 50 people), too small for steady rates and too
many for the map. They are merged into areas of at least ``MIN_POP`` residents:

- a commune of fewer than ``2 * MIN_POP`` people is one area (its whole territory);
- in a larger one, within each first-level sub-communal area where the commune has them (ISTAT's
  ``COM_ASC1``: Rome's municipi, Milan's municipi, Naples' municipalità…), the sections are put
  in the order of a Hilbert curve through their centres and cut into runs of at least ``MIN_POP``
  people (a short last run joins the one before). Neighbouring sections thus end up together.
  Sections without residents go with their neighbours on the curve, so the areas cover the land.

**Boundaries.** ISTAT's census sections of 2021, per region (``R01_21.zip`` … ``R20_21.zip``,
WGS 84 / UTM 32N), dissolved into those areas.
"""

from __future__ import annotations

import csv
import io
import json
import logging
import zipfile
from collections import defaultdict
from collections.abc import Iterable, Iterator
from pathlib import Path

from ..sources import Source, fetch
from .index import HARDSHIP_LEVELS, INCOME_LEVELS, Indicator, combine, deciles, geojson_features, index_meta, number, write_zones, zone_data

log = logging.getLogger(__name__)

NATION = "it"
LICENCE = "CC BY 4.0 (ISTAT)"
CENSUS_PAGE = "https://www.istat.it/notizia/basi-territoriali-e-variabili-censuarie/"
CENSUS = Source(
    key="it/istat/Dati_regionali_2021.zip",
    url="https://esploradati.istat.it/databrowser/DWL/PERMPOP/SUBCOM/Dati_regionali_2021.zip",
    licence=LICENCE,
    attribution="ISTAT, Censimento permanente 2021, variabili per sezione di censimento",
)
REGIONS = range(1, 21)


def boundaries_source(region: int) -> Source:
    return Source(key=f"it/istat/R{region:02d}_21.zip",
                  url=f"https://www.istat.it/storage/cartografia/basi_territoriali/2021/R{region:02d}_21.zip",
                  licence=LICENCE, attribution="ISTAT, basi territoriali 2021 (sezioni di censimento)")


MEF_PAGE = "https://www1.finanze.gov.it/finanze/analisi_stat/public/index.php?opendata=yes"
MEF = Source(
    key="it/mef/Redditi_IRPEF_comunale_2024.zip",
    url="https://www1.finanze.gov.it/finanze/analisi_stat/public/v_4_0_0/contenuti/"
        "Redditi_e_principali_variabili_IRPEF_su_base_comunale_CSV_2024.zip",
    licence="MEF Dipartimento delle Finanze open data (CC BY 4.0 as listed on dati.gov.it)",
    attribution="Dipartimento delle Finanze, dichiarazioni IRPEF per comune, anno d'imposta 2024",
)

#: an area holds at least this many residents (a commune smaller than twice this is one area)
MIN_POP = 1500
#: expected counts added to both sides of each ratio: an area with few expected people leans to 1
SHRINK = 10.0
#: broad age bands from the census's five-year ones (P14 under 5 … P29 75 and over), wide enough
#: that their rates can be told apart; ``P15`` is 5 to 9, of whom the 9-year-olds (a fifth) count
#: from 9 and over
AGE_BANDS: dict[str, dict[str, float]] = {
    "9-14": {"P15": 0.2, "P16": 1.0},
    "15-24": {"P17": 1.0, "P18": 1.0},
    "25-44": {"P19": 1.0, "P20": 1.0, "P21": 1.0, "P22": 1.0},
    "45-64": {"P23": 1.0, "P24": 1.0, "P25": 1.0, "P26": 1.0},
    "65-74": {"P27": 1.0, "P28": 1.0},
    "75+": {"P29": 1.0},
}
#: of working age (15 to 64), for employment
WORK_BANDS: dict[str, dict[str, float]] = {
    "15-24": {"P17": 1.0, "P18": 1.0},
    "25-34": {"P19": 1.0, "P20": 1.0},
    "35-54": {"P21": 1.0, "P22": 1.0, "P23": 1.0, "P24": 1.0},
    "55-64": {"P25": 1.0, "P26": 1.0},
}
LOW_EDUCATION = ("P86", "P87", "P88")
DEGREE = "P90"
EMPLOYED = "P101"
COLUMNS = ("PROCOM", "COMUNE", "SEZ21_ID", "COM_ASC1", "COM_ASC2", "COM_ASC3", "P1", *(f"P{i}" for i in range(14, 30)), *LOW_EDUCATION, DEGREE, EMPLOYED)

#: measure of the index -> whether higher is better
MEASURES: dict[str, bool] = {"low_education": False, "degree": True, "employment": True}
SINGLE: dict[str, tuple[str, bool]] = {"education": ("low_education", False), "employment": ("employment", True)}

INDICATORS = [
    Indicator("overall", "Economic hardship", "homearea.info index from ISTAT census figures (2021)", featured=True,
              chip="Hardship", scale=("Most hardship", "Least hardship"), ends=("Anywhere", "Only the lowest-hardship areas"),
              help="Three figures about the people living in an area of about 1,500 to 3,000 people, weighted equally: how "
                   "many are in work, how many left school early, and how many have a degree. Each is compared with what "
                   "the area's ages would lead you to expect, so an older area isn't marked down for being older. They "
                   "come from ISTAT's census of 2021. homearea.info puts the figures together; it is not an official "
                   "index, and it has no income figure in it."),
    Indicator("education", "Education", "Licenza media o meno (9+), standardizzata per età",
              scale=("Fewest qualifications", "Most qualifications"), ends=("Anywhere", "Only the most qualified areas"),
              help="How many people left school with lower secondary schooling or less, against what the area's ages "
                   "would lead you to expect. From ISTAT's census of 2021."),
    Indicator("employment", "Employment", "Occupati 15-64, standardizzato per età",
              scale=("Fewest in work", "Most in work"), ends=("Anywhere", "Only the areas with most people in work"),
              help="How many people aged 15 to 64 are in work, against what the area's ages would lead you to expect. "
                   "From ISTAT's census of 2021."),
    Indicator("income", "Income", "Reddito complessivo medio per contribuente (MEF, 2024)", featured=True,
              chip="Income", scale=("Lowest incomes", "Highest incomes"), ends=("Anywhere", "Only the highest-income areas"),
              levels=tuple(INCOME_LEVELS),
              help="The average total income declared per taxpayer in the commune, from the Ministry of Economy and "
                   "Finance's tax statistics for 2024. It has one value per commune, so it is the same everywhere in "
                   "Rome, Milan or any other town."),
]

DECILE_NOTE = ("Ranked among Italy's small areas (communes, and parts of larger communes of at least 1,500 people) on "
               "homearea.info's own index, made from ISTAT's census of 2021: 1 is the tenth with the most economic "
               "hardship, 10 the least. Income is ranked among the same areas by its commune's figure.")
COVERAGE_NOTE = ("Areas of about 1,500 to 3,000 people in towns, and whole communes elsewhere. Income has one value per "
                 "commune. The figures stop at the Italian border, and San Marino and the Vatican have none.")


# ---- reading ---------------------------------------------------------------------------------------
def census_rows(path: Path) -> Iterator[dict]:
    """Each section's row from the national zip of regional workbooks, as ``{column: value}`` for
    ``COLUMNS`` (codes as text, counts as numbers)."""
    import openpyxl

    with zipfile.ZipFile(path) as z:
        for name in sorted(n for n in z.namelist() if n.endswith("_indicatori_2021_sezioni.xlsx")):
            with z.open(name) as f:
                wb = openpyxl.load_workbook(io.BytesIO(f.read()), read_only=True, data_only=True)
            rows = wb.active.iter_rows(values_only=True)
            header = [str(h).strip() if h is not None else "" for h in next(rows)]
            col = {h: i for i, h in enumerate(header)}
            idx = [(c, col[c]) for c in COLUMNS if c in col]
            for r in rows:
                if not r or r[col["SEZ21_ID"]] is None:
                    continue
                yield {c: r[i] for c, i in idx}
            wb.close()
            log.info("read %s", name)


def _code(v) -> str:
    """"7001", 7001, "007001" -> "7001": ISTAT's commune code without leading zeros."""
    s = str(v or "").strip()
    if s.endswith(".0"):
        s = s[:-2]
    return s.lstrip("0") or "0"


def _count(v) -> float:
    n = number(v)
    return n if n is not None and n > 0 else 0.0


# ---- age standardisation -------------------------------------------------------------------------
def band_people(r: dict, bands: dict[str, dict[str, float]]) -> list[float]:
    return [sum(_count(r.get(c)) * w for c, w in parts.items()) for parts in bands.values()]


#: Italy's national rates per age band (Eurostat's Labour Force Survey for 2021, read 2026-12-10:
#: ``edat_lfse_03``, the shares with ISCED 0-2 and 5-8 by age; ``lfsa_ergan``, employment rates by
#: age). The census can't give them itself: the age structures of 500,000 sections are too alike,
#: and too tied to what each area is like, for least squares to tell the bands apart (tried on
#: 2026-12-10: free, it gave employment at 25-34 a rate of 0; bounded, rates sat on their bounds in
#: the wrong order; in a fixed shape, every adult band the same schooling). 25-44 and 45-64 are the
#: survey's ten-year bands averaged; 65-74 is its 25-74 figure less its 25-64 bands, weighted by
#: Italy's people; 75+ (beyond the survey, which stops at 74) is the session's estimate, carrying
#: on the trend. Children of 9 to 14 have at most lower secondary schooling and no degree. The
#: survey's shape is kept and its level tied to the census's national total (``calibrated``).
NATIONAL_RATES: dict[str, dict[str, float]] = {
    "low_education": {"9-14": 1.0, "15-24": 0.500, "25-44": 0.273, "45-64": 0.450, "65-74": 0.641, "75+": 0.80},
    "degree": {"9-14": 0.0, "15-24": 0.060, "25-44": 0.264, "45-64": 0.150, "65-74": 0.099, "75+": 0.05},
    # 25-34: the survey's 25-29 (56.8%) and 30-34 (68.1%); 35-54 from its 25-54 (70.2%) less 25-34
    "employment": {"15-24": 0.175, "25-34": 0.625, "35-54": 0.730, "55-64": 0.534},
}


def calibrated(rows: list[dict], target, bands: dict[str, dict[str, float]], rates: dict[str, float]) -> dict[str, float]:
    """``rates`` scaled together so that they give the census's national total of ``target`` (the
    survey and the census count a little differently); a rate of 0 or 1 is a definition and stays."""
    names = list(bands)
    people = [0.0] * len(names)
    observed = 0.0
    for r in rows:
        for i, p in enumerate(band_people(r, bands)):
            people[i] += p
        observed += target(r)
    fixed = {b for b in names if rates[b] in (0.0, 1.0)}
    held = sum(people[i] * rates[b] for i, b in enumerate(names) if b in fixed)
    rest = sum(people[i] * rates[b] for i, b in enumerate(names) if b not in fixed)
    scale = (observed - held) / rest if rest else 1.0
    return {b: (float(rates[b]) if b in fixed else min(1.0, max(0.0, rates[b] * scale))) for b in names}


def low_education(r: dict) -> float:
    return sum(_count(r.get(c)) for c in LOW_EDUCATION)


def degree(r: dict) -> float:
    return _count(r.get(DEGREE))


def employed(r: dict) -> float:
    return _count(r.get(EMPLOYED))


TARGETS = {"low_education": (low_education, AGE_BANDS), "degree": (degree, AGE_BANDS), "employment": (employed, WORK_BANDS)}


def section_counts(rows: list[dict], rates: dict[str, dict[str, float]]) -> dict[str, dict[str, tuple[float, float]]]:
    """``{section: {measure: (observed, expected)}}``."""
    out: dict[str, dict[str, tuple[float, float]]] = {}
    for r in rows:
        sec = _code(r["SEZ21_ID"])
        out[sec] = {m: (fn(r), sum(p * rt for p, rt in zip(band_people(r, bands), rates[m].values(), strict=True)))
                    for m, (fn, bands) in TARGETS.items()}
    return out


def ratio(observed: float, expected: float) -> float:
    return (observed + SHRINK) / (expected + SHRINK)


# ---- areas -----------------------------------------------------------------------------------------
def hilbert(x: int, y: int, order: int = 16) -> int:
    """Position of cell (x, y) on a Hilbert curve over a 2^order square."""
    d, s = 0, 1 << (order - 1)
    while s:
        rx = 1 if x & s else 0
        ry = 1 if y & s else 0
        d += s * s * ((3 * rx) ^ ry)
        if ry == 0:
            if rx == 1:
                x, y = s - 1 - x, s - 1 - y
            x, y = y, x
        s >>= 1
    return d


def runs(sections: list[tuple[str, float, float, float]], min_pop: float = MIN_POP) -> list[list[str]]:
    """Sections ``(id, lon, lat, people)`` cut into groups of at least ``min_pop`` people, in
    Hilbert order (neighbours together). A short last group joins the one before; a unit with
    fewer than ``min_pop`` people is one group."""
    if not sections:
        return []
    w = min(s[1] for s in sections)
    so = min(s[2] for s in sections)
    span = max(max(s[1] for s in sections) - w, max(s[2] for s in sections) - so) or 1e-9
    n = (1 << 16) - 1
    order = sorted(sections, key=lambda s: (hilbert(int((s[1] - w) / span * n), int((s[2] - so) / span * n)), s[0]))
    groups: list[list[str]] = [[]]
    people = 0.0
    for sid, _, _, pop in order:
        if people >= min_pop:
            groups.append([])
            people = 0.0
        groups[-1].append(sid)
        people += pop
    if len(groups) > 1 and people < min_pop:
        last = groups.pop()
        groups[-1].extend(last)
    return groups


def assign(features: Iterable[tuple[str, str, str, float, float, float]], min_pop: float = MIN_POP) -> dict[str, str]:
    """``{section: area code}`` from sections ``(section, commune, asc1, lon, lat, people)``: a
    small commune whole (its code), else runs within each sub-communal area (``<commune>-<asc>-<n>``)."""
    by_commune: dict[str, list[tuple]] = defaultdict(list)
    for f in features:
        by_commune[f[1]].append(f)
    out: dict[str, str] = {}
    for com, secs in by_commune.items():
        if sum(s[5] for s in secs) < 2 * min_pop:
            for s in secs:
                out[s[0]] = com
            continue
        by_asc: dict[str, list[tuple]] = defaultdict(list)
        for s in secs:
            by_asc[s[2] or "0"].append(s)
        for asc, unit in by_asc.items():
            for i, group in enumerate(runs([(s[0], s[3], s[4], s[5]) for s in unit], min_pop), start=1):
                for sid in group:
                    out[sid] = f"{com}-{asc}-{i}"
    return out


def _asc_names(z: zipfile.ZipFile) -> dict[str, str]:
    """``{COM_ASC1: name}`` from a region's ``TAB/ASC1_Rxx_21.csv`` (UTF-16, tab-separated), if any."""
    names: dict[str, str] = {}
    for n in z.namelist():
        if Path(n).name.upper().startswith("ASC1_") and n.lower().endswith(".csv"):
            raw = z.read(n)
            text = raw.decode("utf-16") if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else raw.decode("utf-8-sig", errors="replace")
            for r in csv.DictReader(io.StringIO(text), delimiter="\t"):
                code, name = _code(r.get("COM_ASC1")), (r.get("DEN_ASC1") or "").strip()
                if code and name:
                    names[code] = name
    return names


def region_sections(region: int) -> tuple[list[dict], dict[str, str]]:
    """A region's section polygons in WGS84 (GeoJSON features with SEZ21_ID, PRO_COM, COM_ASC1,
    POP21) and its sub-communal areas' names."""
    path = fetch(boundaries_source(region))
    with zipfile.ZipFile(path) as z:
        shp = next(n for n in z.namelist() if n.lower().endswith(".shp"))
        asc = _asc_names(z)
    feats = list(geojson_features(f"/vsizip/{path.resolve()}/{shp}", select=("SEZ21_ID", "PRO_COM", "COM_ASC1", "POP21"),
                                  cache=path.with_name(path.stem + ".sections.geojsonseq")))
    return feats, asc


def build_areas(out: Path, names: dict[str, str]) -> tuple[dict[str, str], dict[str, str]]:
    """Dissolve every region's sections into areas, written as GeoJSON lines to ``out`` (``code``
    property). Returns ``{section: area}`` and ``{area: name}``."""
    import shapely
    from shapely.geometry import mapping, shape

    section_area: dict[str, str] = {}
    area_names: dict[str, str] = {}
    tmp = out.with_name(out.name + ".partial")
    with open(tmp, "w", encoding="utf-8") as f:
        for region in REGIONS:
            feats, asc = region_sections(region)
            rows, geoms = [], {}
            for ft in feats:
                p = ft["properties"]
                sid, com, a = _code(p["SEZ21_ID"]), _code(p["PRO_COM"]), _code(p.get("COM_ASC1"))
                g = shape(ft["geometry"])
                if g.is_empty:
                    continue
                c = g.representative_point()
                rows.append((sid, com, "" if a == "0" else a, c.x, c.y, float(p.get("POP21") or 0)))
                geoms[sid] = g
            assigned = assign(rows)
            parts: dict[str, list] = defaultdict(list)
            for sid, area in assigned.items():
                parts[area].append(geoms[sid])
            for area, gs in parts.items():
                com, _, rest = area.partition("-")
                a = rest.split("-")[0] if rest else ""
                name = names.get(com, com)
                if a and asc.get(a):
                    name = f"{name}, {asc[a]}"
                area_names[area] = name
                geom = shapely.union_all(gs)
                if not geom.is_valid:
                    geom = shapely.make_valid(geom)
                f.write(json.dumps({"type": "Feature", "properties": {"code": area}, "geometry": mapping(geom)}) + "\n")
            section_area.update(assigned)
            log.info("region %d: %d sections, %d areas", region, len(rows), len(parts))
    tmp.replace(out)
    return section_area, area_names


# ---- measures --------------------------------------------------------------------------------------
def area_measures(counts: dict[str, dict[str, tuple[float, float]]], section_area: dict[str, str]) -> dict[str, dict[str, float]]:
    """``{measure: {area: ratio}}``, summing observed and expected over each area's sections."""
    sums: dict[str, dict[str, list[float]]] = {m: defaultdict(lambda: [0.0, 0.0]) for m in MEASURES}
    for sec, by_measure in counts.items():
        area = section_area.get(sec)
        if area is None:
            continue
        for m, (o, e) in by_measure.items():
            s = sums[m][area]
            s[0] += o
            s[1] += e
    return {m: {a: ratio(o, e) for a, (o, e) in vals.items() if e > 0} for m, vals in sums.items()}


def read_mef(path: Path) -> dict[str, float]:
    """``{commune code: mean total income per taxpayer}`` from MEF's commune CSV (``;``, Latin-1)."""
    out: dict[str, float] = {}
    with zipfile.ZipFile(path) as z:
        name = next(n for n in z.namelist() if n.lower().endswith(".csv"))
        text = z.read(name).decode("latin-1")
    for r in csv.DictReader(io.StringIO(text), delimiter=";"):
        code = _code(r.get("Codice Istat Comune"))
        freq, amount = number(r.get("Reddito complessivo - Frequenza")), number(r.get("Reddito complessivo - Ammontare in euro"))
        if code != "0" and freq and amount is not None and freq > 0:
            out[code] = amount / freq
    return out


def scores(measures: dict[str, dict[str, float]]) -> dict[str, float]:
    return combine([(measures[m], up) for m, up in MEASURES.items()], at_least=len(MEASURES))


def ranked(measures: dict[str, dict[str, float]], income: dict[str, float]) -> dict[str, dict[str, int]]:
    out = {"overall": deciles(scores(measures))}
    for ind, (m, up) in SINGLE.items():
        out[ind] = deciles(measures[m], higher_is_better=up)
    area_income = {a: income[a.split("-")[0]] for a in out["overall"] if a.split("-")[0] in income}
    out["income"] = deciles(area_income)
    return out


def meta(zones: int) -> dict:
    sources = [{"name": CENSUS.attribution, "licence": LICENCE, "url": CENSUS_PAGE},
               {"name": "ISTAT, basi territoriali 2021 (sezioni di censimento)", "licence": LICENCE, "url": CENSUS_PAGE},
               {"name": MEF.attribution, "licence": MEF.licence, "url": MEF_PAGE}]
    m = index_meta(nations={NATION: ("Italy", zones)}, indicators=INDICATORS, decile_note=DECILE_NOTE,
                   coverage_note=COVERAGE_NOTE, sources=sources)
    m["indicators"][0]["words"]["levels"] = [dict(level) for level in HARDSHIP_LEVELS]
    return m


def build_zones(out_dir: Path) -> dict:
    """Write ``zones.pmtiles`` and ``zones-meta.json`` for Italy."""
    rows = list(census_rows(fetch(CENSUS)))
    log.info("census: %d sections", len(rows))
    names = {_code(r["PROCOM"]): str(r.get("COMUNE") or "").strip() for r in rows}
    rates = {m: calibrated(rows, fn, bands, NATIONAL_RATES[m]) for m, (fn, bands) in TARGETS.items()}
    log.info("rates per age band: %s", json.dumps({m: {b: round(v, 3) for b, v in r.items()} for m, r in rates.items()}))
    counts = section_counts(rows, rates)
    del rows
    out_dir.mkdir(parents=True, exist_ok=True)
    areas_file = out_dir / "it-areas.geojsonseq"
    section_area, area_names = build_areas(areas_file, names)
    measures = area_measures(counts, section_area)
    data = zone_data(NATION, area_names, ranked(measures, read_mef(fetch(MEF))))

    def features() -> Iterator[dict]:
        with open(areas_file, encoding="utf-8") as f:
            for line in f:
                yield json.loads(line)

    try:
        return write_zones(out_dir, features(), data, "code", None, lambda counts_: meta(counts_[NATION]))
    finally:
        areas_file.unlink(missing_ok=True)
