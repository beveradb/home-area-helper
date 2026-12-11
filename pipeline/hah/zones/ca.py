"""Canada's neighbourhood measure, for any province: Statistics Canada's Canadian Index of
Multiple Deprivation 2021 (CIMD) for the 2021 Census's dissemination areas (DAs: 400 to 700
people each), with three Census figures beside it. A province's region
(``regions/ca_province.py``) asks for its own province by Statistics Canada's code (``pruid``:
"35" Ontario, "24" Quebec, "59" British Columbia...).

**The CIMD** (Andrew, 2026-12-08: use the published index; what goes into it is the publisher's
call). It replaces homearea.info's own economic-hardship index, used overnight on 2026-12-08
because each CIMD dimension has protected characteristics among its ingredients. The CIMD has
**no overall score**: four dimensions, each one principal-component score per DA, published as
scores and quintiles (higher score, higher quintile: more deprived). Each is an indicator here:

- ``vulnerability``: situational vulnerability (featured);
- ``dependency``: economic dependency;
- ``instability``: residential instability;
- ``ethnocultural``: ethno-cultural composition.

They are read from the CIMD's **regional** layer for the province (``REGIONAL_LAYERS``: Ontario,
Quebec and British Columbia have their own; the Atlantic provinces and the Prairies share one),
which Statistics Canada computed for comparing areas within that region, and each score is
ranked **among the province's own DAs** into tenths, 10 the least deprived (``index.deciles``,
as other published scores are). Each dimension carries a short caution (``Indicator.caution``)
naming its protected ingredients, shown beside the filter while it is in use.

The other indicators, clean single measures from the 2021 Census Profile at DA level (Statistics
Canada Open Licence; the keyless Census Profile web service), each ranked within the province,
for DAs with at least ``MIN_POP`` people:

- ``income``: median after-tax household income in 2020 (featured);
- ``education``: people aged 25 to 64 with no certificate, diploma or degree, and those with a
  postsecondary one, combined with equal weights (featured);
- ``employment``: the unemployment rate, 10 the lowest.

A rate whose denominator is under ``MIN_DENOMINATOR`` is missing, not zero. Counts in the Profile
are randomly rounded to 5, and the education and labour figures come from the long form (a 25%
sample), so one small DA's rank is rough.

**Validation** (Ontario's regional layer, 20,159 DAs; measured 2026-12-08): Spearman of each
dimension's score with median after-tax household income: situational vulnerability -0.62,
residential instability -0.73, economic dependency -0.35, ethno-cultural composition 0.16. With
the old own index (turned round; 19,732 DAs): 0.70, 0.65, 0.28, 0.10. Each dimension's score and
its published quintile: 0.98.

No national small-area crime or health figures exist (crime is per police service).

Boundaries: the 2021 cartographic (land only) DA polygons as carried by the CIMD's own file
geodatabase on the federal geospatial platform (Open Government Licence - Canada). Statistics
Canada's own boundary file (``lda_000b21a_e.zip`` on www12.statcan.gc.ca) answers scripts with a
browser challenge (403, tried 2026-12-08 with this pipeline's User-Agent), and its ArcGIS layer
timed out on every query. The geodatabase has the DAs the CIMD scored: every province's DAs but
those with fewer than 40 people or suppressed figures (and no territory), so a few DAs with
Census figures have no polygon (``build_zones`` logs how many). DAs have no names: a zone is
called by its number and its census division ("Dissemination area 35204831, Waterloo").
"""

from __future__ import annotations

import csv
import json
import logging
import re
import subprocess
from collections.abc import Callable, Iterable, Iterator
from pathlib import Path

import requests

from ..sources import USER_AGENT, Source, cache_dir, fetch
from .index import HARDSHIP_LEVELS, INCOME_LEVELS, Indicator, combine, deciles, index_meta, number, spearman, write_zones, zone_data

log = logging.getLogger(__name__)

STATCAN_LICENCE = "Statistics Canada Open Licence"
STATCAN_LICENCE_URL = "https://www.statcan.gc.ca/en/reference/licence"
API = "https://api.statcan.gc.ca/census-recensement/profile/sdmx/rest"
#: Statistics Canada's province and territory codes (the first two digits of a DA's number)
PROVINCES = {"10": "Newfoundland and Labrador", "11": "Prince Edward Island", "12": "Nova Scotia", "13": "New Brunswick",
             "24": "Quebec", "35": "Ontario", "46": "Manitoba", "47": "Saskatchewan", "48": "Alberta", "59": "British Columbia",
             "60": "Yukon", "61": "Northwest Territories", "62": "Nunavut"}

#: the Census Profile's characteristics read (ids from its codelist CL_CHARACTERISTIC) -> our column
CHARACTERISTICS: dict[int, str] = {
    1: "pop",  # Population, 2021
    230: "income",  # Median after-tax income of household in 2020 ($)
    331: "low_income",  # Prevalence of low income based on the Low-income measure, after tax (LIM-AT) (%)
    2224: "labour_force",  # In the labour force (aged 15 and over)
    2226: "unemployed",
    2014: "adults",  # Total - Highest certificate, diploma or degree for the population aged 25 to 64
    2015: "no_certificate",  # No certificate, diploma or degree (25 to 64)
    2017: "postsecondary",  # Postsecondary certificate, diploma or degree (25 to 64)
    1435: "dwellings",  # Total - Occupied private dwellings by dwelling condition
    1437: "major_repairs",
    1465: "households_assessed",  # Total - Owner and tenant households ... (the core housing need universe)
    1466: "core_need",
}
COLUMNS = ["DAUID", *CHARACTERISTICS.values()]

PROFILE = Source(
    key="ca/profile-da-{pruid}.csv",  # one per province, all written by one request (``profile``)
    url=f"{API}/data/STC_CP,DF_DA/A5..1.{'+'.join(str(c) for c in CHARACTERISTICS)}.1",
    licence=STATCAN_LICENCE,
    attribution="Statistics Canada, Census Profile, 2021 Census of Population (dissemination areas)",
)
CENSUS_DIVISIONS = Source(
    key="ca/census-divisions-2021.xml",
    url=f"{API}/codelist/STC_CP/CL_GEO_CD",
    licence=STATCAN_LICENCE,
    attribution="Statistics Canada, Census Profile, 2021 Census of Population (census division names)",
)
CIMD = Source(
    key="ca/multiple_deprivation_2021.gdb.zip",
    url="https://ftp.maps.canada.ca/pub/statcan_statcan/Economic-indicators_Indicateur-economique/multiple_deprivation/"
        "2021/multiple_deprivation_2021.gdb.zip",
    licence="Open Government Licence - Canada",
    attribution="Statistics Canada, The Canadian Index of Multiple Deprivation, 2021 (catalogue no. 45-20-0001): "
                "its dissemination area boundaries (2021 Census cartographic boundary file)",
)
CIMD_LAYER = "multiple_deprivation_can_DA"  # the national layer: its polygons are the boundaries
#: the CIMD's regional layer for each province (Statistics Canada computed the index again for each region)
REGIONAL_LAYERS = {"10": "atl", "11": "atl", "12": "atl", "13": "atl", "24": "qc", "35": "on", "46": "prairies",
                   "47": "prairies", "48": "prairies", "59": "bc"}
#: our indicator -> the CIMD's field stem (``<stem>_S`` the score, ``<stem>_Q`` the quintile)
DIMENSIONS = {"vulnerability": "Situational_vulnerability", "dependency": "Economic_dependency",
              "instability": "Residential_instability", "ethnocultural": "Ethno_cultural_composition"}
CIMD_URL = "https://www150.statcan.gc.ca/n1/en/catalogue/45200001"

MIN_POP, MIN_DENOMINATOR = 100, 30

CAUTIONS = {
    "vulnerability": "This score counts Indigenous identity and single-parent families among its measures. Use it to "
                     "understand an area, not to rule people out.",
    "dependency": "This score counts age (people aged 65 and over, and children and older people for each adult of "
                  "working age) among its measures. Use it to understand an area, not to rule people out.",
    "instability": "This score counts people living alone and people not married or living common-law among its "
                   "measures. Use it to understand an area, not to rule people out.",
    # Ontario's and British Columbia's regional versions also count religion (the CIMD's user guide)
    "ethnocultural": "This score is made mostly from immigration, birthplace, visible minorities and language, and in "
                     "Ontario and British Columbia religion too. Use it to understand an area, not to rule people out.",
}


def indicators(province: str) -> list[Indicator]:
    by = f"Statistics Canada's Canadian Index of Multiple Deprivation 2021, compared within {province}"
    deprived = ("Most deprived", "Least deprived")
    return [
        Indicator("vulnerability", "Situational vulnerability", "CIMD 2021: Situational vulnerability",
                  "Measures such as homes needing major repairs, adults without a high school diploma, single-parent "
                  f"families, Indigenous identity and home values, together as one score. From {by}.",
                  featured=True, chip="Vulnerability", scale=deprived, ends=("Anywhere", "Only the least deprived areas"),
                  levels=tuple(HARDSHIP_LEVELS), caution=CAUTIONS["vulnerability"]),
        Indicator("income", "Household income", "Median after-tax household income in 2020, 2021 Census",
                  "The income after tax of the household in the middle of each area in 2020, as Statistics Canada "
                  "published it from the 2021 Census.",
                  featured=True, chip="Income", scale=("Lowest incomes", "Highest incomes"),
                  ends=("Anywhere", "Only the highest-income areas"), levels=tuple(INCOME_LEVELS)),
        Indicator("education", "Education", "Certificates, diplomas and degrees of people aged 25 to 64, 2021 Census",
                  "How many people aged 25 to 64 have no certificate, diploma or degree, and how many have one from "
                  "college, a trade or university (Statistics Canada, 2021 Census).",
                  featured=True, chip="Education", scale=("Fewest qualifications", "Most qualifications"),
                  ends=("Anywhere", "Only the areas with most qualifications")),
        Indicator("dependency", "Economic dependency", "CIMD 2021: Economic dependency",
                  "Measures such as how much income comes from government transfers, how many people are in work, and "
                  f"how many are aged 65 and over, together as one score. From {by}.",
                  chip="Dependency", scale=deprived, ends=("Anywhere", "Only the least deprived areas"),
                  levels=tuple(HARDSHIP_LEVELS), caution=CAUTIONS["dependency"]),
        Indicator("instability", "Residential instability", "CIMD 2021: Residential instability",
                  "Measures such as how many homes are apartments or rented, how many people moved in the last five "
                  f"years, live alone or aren't married or living common-law, together as one score. From {by}.",
                  chip="Instability", scale=deprived, ends=("Anywhere", "Only the least deprived areas"),
                  levels=tuple(HARDSHIP_LEVELS), caution=CAUTIONS["instability"]),
        Indicator("ethnocultural", "Ethno-cultural composition", "CIMD 2021: Ethno-cultural composition",
                  "Measures such as how many people are recent immigrants, were born outside Canada, belong to a visible "
                  f"minority or speak neither English nor French, together as one score. From {by}.",
                  chip="Ethno-cultural", scale=("Highest score", "Lowest score"), ends=("Anywhere", "Only the lowest-scoring areas"),
                  levels=tuple(HARDSHIP_LEVELS), caution=CAUTIONS["ethnocultural"]),
        Indicator("employment", "Employment", "Unemployment rate, 2021 Census",
                  "The share of people working or looking for work who had no job in May 2021 (Statistics Canada, 2021 "
                  "Census). Areas with less unemployment rank higher.",
                  scale=("Most unemployment", "Least unemployment"), ends=("Anywhere", "Only the areas with least unemployment")),
    ]


def decile_note(province: str) -> str:
    return (f"Ranked among {province}'s neighbourhoods (the 2021 Census's dissemination areas, about 400 to 700 people "
            "each): 10 is the tenth with the least deprivation, or the highest incomes, most qualifications or least "
            "unemployment; 1 is the other end.")


def coverage_note(province: str) -> str:
    return (f"These measures stop at {province}'s border: places in another province or country are left out when you "
            "use them, as are areas where too few people live for figures to be published.")


# ---- reading -----------------------------------------------------------------------------------
def profile_path(pruid: str) -> Path:
    return cache_dir() / PROFILE.key.format(pruid=pruid)


def parse_profile(lines: Iterable[str]) -> dict[str, dict[str, str]]:
    """The web service's CSV (one row per DA per characteristic) as one row per DA: its 8-digit
    number -> our column -> the published value as text ("" where suppressed)."""
    rows: dict[str, dict[str, str]] = {}
    for r in csv.DictReader(lines):
        try:
            name = CHARACTERISTICS[int(r["CHARACTERISTIC"])]
        except (KeyError, ValueError):
            continue
        code = (r.get("ALT_GEO_CODE") or "").strip()
        if len(code) == 8 and code.isdigit() and r.get("GENDER", "1") == "1" and r.get("STATISTIC", "1") == "1":
            rows.setdefault(code, {})[name] = (r.get("OBS_VALUE") or "").strip()
    return rows


def write_profiles(rows: dict[str, dict[str, str]]) -> dict[str, int]:
    """One small CSV per province in the cache from the national answer; DAs per province."""
    by_province: dict[str, list[str]] = {}
    for code in sorted(rows):
        by_province.setdefault(code[:2], []).append(code)
    for pruid, codes in by_province.items():
        dest = profile_path(pruid)
        dest.parent.mkdir(parents=True, exist_ok=True)
        tmp = dest.with_name(dest.name + ".partial")
        with open(tmp, "w", encoding="utf-8", newline="") as f:
            w = csv.writer(f)
            w.writerow(COLUMNS)
            for code in codes:
                w.writerow([code, *[rows[code].get(c, "") for c in COLUMNS[1:]]])
        tmp.replace(dest)
    return {p: len(c) for p, c in by_province.items()}


def profile(pruid: str) -> Path:
    """The province's Census Profile figures (``COLUMNS``), cached per province. The web service
    has no filter by province, so the first call asks once for every DA in Canada (about 90 MB,
    four minutes; no key) and writes every province's file: the next province costs nothing."""
    dest = profile_path(pruid)
    if dest.exists() and dest.stat().st_size > 0:
        return dest
    log.info("census profile: asking Statistics Canada for every dissemination area (several minutes)")
    with requests.get(PROFILE.url, stream=True, timeout=(60, 1800),
                      headers={"User-Agent": USER_AGENT, "Accept": "text/csv"}) as r:
        r.raise_for_status()
        r.encoding = "utf-8"
        counts = write_profiles(parse_profile(r.iter_lines(decode_unicode=True)))
    if pruid not in counts:
        raise RuntimeError(f"the Census Profile answer has no dissemination areas for province {pruid} (got {counts})")
    log.info("census profile: %s", ", ".join(f"{p} {n:,}" for p, n in sorted(counts.items())))
    return dest


def read_profile(path: Path) -> dict[str, dict[str, float | None]]:
    with open(path, encoding="utf-8", newline="") as f:
        return {r["DAUID"]: {c: number(r.get(c)) for c in COLUMNS[1:]} for r in csv.DictReader(f)}


def census_division_names(xml: str) -> dict[str, str]:
    """Census division code ("3520") -> name ("Toronto") from the Profile's codelist (ids are
    DGUIDs: ``2021A0003`` then the four digits)."""
    out = {}
    for code, body in re.findall(r'<structure:Code id="2021A0003(\d{4})"[^>]*>(.*?)</structure:Code>', xml, re.S):
        m = re.search(r'<common:Name xml:lang="en">(.*?)</common:Name>', body, re.S)
        if m:
            out[code] = " ".join(m.group(1).replace("&amp;", "&").split())
    return out


def zone_names(codes: Iterable[str], divisions: dict[str, str]) -> dict[str, str]:
    return {c: f"Dissemination area {c}" + (f", {divisions[c[:4]]}" if c[:4] in divisions else "") for c in codes}


# ---- the Census figures ------------------------------------------------------------------------
def _rate(num: float | None, den: float | None) -> float | None:
    if num is None or den is None or den < MIN_DENOMINATOR:
        return None
    return min(1.0, max(0.0, num / den))


def _clipped(values: dict[str, float]) -> dict[str, float]:
    """Values held to their 1st-99th percentile, so a handful of extremes don't set the scale."""
    if len(values) < 100:
        return values
    ordered = sorted(values.values())
    lo, hi = ordered[len(ordered) // 100], ordered[-(len(ordered) // 100) - 1]
    return {k: min(hi, max(lo, v)) for k, v in values.items()}


def census_ranked(rows: dict[str, dict]) -> dict[str, dict[str, int]]:
    """Deciles of the three Census indicators per DA (10 = best-off), for DAs with ``MIN_POP``
    people. ``rows`` are one province's, so the ranking is within it."""
    per_area = {c: r for c, r in rows.items() if (r.get("pop") or 0) >= MIN_POP}
    income = {c: r["income"] for c, r in per_area.items() if (r.get("income") or 0) > 0}
    jobless = {c: v for c, r in per_area.items() if (v := _rate(r.get("unemployed"), r.get("labour_force"))) is not None}
    none = {c: v for c, r in per_area.items() if (v := _rate(r.get("no_certificate"), r.get("adults"))) is not None}
    post = {c: v for c, r in per_area.items() if (v := _rate(r.get("postsecondary"), r.get("adults"))) is not None}
    education = combine([(_clipped(none), False), (_clipped(post), True)], at_least=2)
    return {"income": deciles(income), "education": deciles(education), "employment": deciles(jobless, higher_is_better=False)}


# ---- the CIMD's file: its scores, and the boundaries ------------------------------------------------
def cimd_path(pruid: str) -> Path:
    return cache_dir() / f"ca/cimd-2021-{REGIONAL_LAYERS[pruid]}-{pruid}.csv"


def cimd_scores(pruid: str) -> dict[str, dict[str, float]]:
    """The CIMD's scores per DA of a province, from its region's layer: our indicator -> score
    (higher is more deprived). Made once with ogr2ogr into a small CSV in the cache."""
    if pruid not in REGIONAL_LAYERS:
        raise ValueError(f"the CIMD has no regional layer for province {pruid}")
    out = cimd_path(pruid)
    if not (out.exists() and out.stat().st_size > 0):
        out.parent.mkdir(parents=True, exist_ok=True)
        tmp = out.with_name(out.name + ".partial.csv")
        tmp.unlink(missing_ok=True)
        fields = ",".join(["DAUID", *(f"{stem}_S" for stem in DIMENSIONS.values())])
        subprocess.run(["ogr2ogr", "-f", "CSV", str(tmp), str(fetch(CIMD)), f"multiple_deprivation_{REGIONAL_LAYERS[pruid]}_DA",
                        "-where", f"PRUID = '{pruid}'", "-select", fields], check=True)
        tmp.replace(out)
    return read_cimd(out)


def read_cimd(path: Path) -> dict[str, dict[str, float]]:
    with open(path, encoding="utf-8", newline="") as f:
        out: dict[str, dict[str, float]] = {ind: {} for ind in DIMENSIONS}
        for r in csv.DictReader(f):
            for ind, stem in DIMENSIONS.items():
                if (v := number(r.get(f"{stem}_S"))) is not None:
                    out[ind][r["DAUID"].strip()] = v
        return out


def cimd_ranked(scores: dict[str, dict[str, float]]) -> dict[str, dict[str, int]]:
    """Each dimension's scores ranked among the province's DAs: 10 the least deprived tenth."""
    return {ind: deciles(vals, higher_is_better=False) for ind, vals in scores.items()}


def ranked(rows: dict[str, dict], scores: dict[str, dict[str, float]]) -> dict[str, dict[str, int]]:
    """Every indicator's deciles per DA, in the order of ``indicators``."""
    both = cimd_ranked(scores) | census_ranked(rows)
    return {ind.id: both[ind.id] for ind in indicators("") if ind.id in both}


def correlations(pruid: str) -> dict[str, tuple[float, int]]:
    """Each CIMD dimension's score against median household income (the validation in the docstring)."""
    rows = read_profile(profile(pruid))
    income = {c: r["income"] for c, r in rows.items() if (r.get("income") or 0) > 0}
    return {ind: spearman(vals, income) for ind, vals in cimd_scores(pruid).items()}


def da_boundaries(pruid: str) -> Path:
    """The province's DA polygons as GeoJSON lines (made once with ogr2ogr from the CIMD's
    geodatabase: NAD83 Statistics Canada Lambert to WGS84, simplified to about 2 m)."""
    out = cache_dir() / f"ca/da-2021-{pruid}.geojsonseq"
    if out.exists() and out.stat().st_size > 0:
        return out
    zipped = fetch(CIMD)
    tmp = out.with_name(out.name + ".partial")
    tmp.unlink(missing_ok=True)
    subprocess.run(["ogr2ogr", "-f", "GeoJSONSeq", str(tmp), str(zipped), CIMD_LAYER, "-t_srs", "EPSG:4326",
                    "-ct_opt", "WARN_ABOUT_DIFFERENT_COORD_OP=NO", "-select", "DAUID", "-where", f"PRUID = '{pruid}'",
                    "-simplify", "2",
                    "-lco", "COORDINATE_PRECISION=6", "-nlt", "PROMOTE_TO_MULTI"], check=True)
    tmp.replace(out)
    return out


def iter_boundaries(path: Path) -> Iterator[dict]:
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip().lstrip("\x1e")
            if line:
                feature = json.loads(line)
                if feature.get("geometry"):
                    yield feature


def province_outline(pruid: str, *, margin_deg: float = 0.02, tolerance_deg: float = 0.01) -> dict:
    """The province's own land as a GeoJSON feature, a little wider than its coast and border
    (``margin_deg``, about 2 km): its DA polygons dissolved, holes filled (lakes, and the few DAs
    the file lacks), buffered and simplified. What its basemap is cut to
    (``Country.basemap_outline``). Made once. Each piece is simplified first and islets under
    about 200 m are dropped (the margin covers those near other land): the exact union of
    Ontario's 48,000 pieces took over six minutes and 3 GB; this takes half a minute."""
    out = cache_dir() / f"ca/outline-{pruid}.geojson"
    if out.exists() and out.stat().st_size > 0:
        return json.loads(out.read_text())
    from shapely.geometry import MultiPolygon, Polygon, mapping, shape
    from shapely.ops import unary_union

    pieces = []
    for f in iter_boundaries(da_boundaries(pruid)):
        geom = shape(f["geometry"])
        for part in getattr(geom, "geoms", [geom]):
            w, s, e, n = part.bounds
            if e - w < margin_deg / 10 and n - s < margin_deg / 10:
                continue
            piece = Polygon(part.exterior).simplify(tolerance_deg / 5)
            if not piece.is_valid:
                piece = piece.buffer(0)
            if not piece.is_empty:
                pieces.append(piece)
    if not pieces:
        raise RuntimeError(f"no dissemination area polygons for province {pruid}")
    land = unary_union(pieces).buffer(margin_deg, quad_segs=2)
    outline = unary_union([Polygon(p.exterior) for p in getattr(land, "geoms", [land])]).simplify(tolerance_deg)
    if outline.geom_type == "Polygon":
        outline = MultiPolygon([outline])
    feature = {"type": "Feature", "properties": {"pruid": pruid}, "geometry": mapping(outline)}
    tmp = out.with_name(out.name + ".partial")
    tmp.write_text(json.dumps(feature))
    tmp.replace(out)
    return feature


# ---- the build -----------------------------------------------------------------------------------
def meta(nation: str, province: str, zones: int) -> dict:
    sources = [
        {"name": "Statistics Canada, The Canadian Index of Multiple Deprivation, 2021 (catalogue no. 45-20-0001)",
         "licence": CIMD.licence, "url": CIMD_URL},
        {"name": PROFILE.attribution, "licence": STATCAN_LICENCE, "url": "https://www12.statcan.gc.ca/census-recensement/2021/dp-pd/prof/index.cfm"},
    ]
    return index_meta(nations={nation: (province, zones)}, indicators=indicators(province), decile_note=decile_note(province),
                      coverage_note=coverage_note(province), sources=sources)


def zones_builder(pruid: str, nation: str, *, min_share: float = 0.98) -> Callable[[Path], dict]:
    """A province's ``build_zones``: ``nation`` is the code its zones carry in the tileset and
    manifest (its postal abbreviation in lower case: "on"). ``min_share``: the least share of
    scored DAs that must find a polygon (the boundary file lacks the DAs the CIMD didn't score)."""
    province = PROVINCES[pruid]

    def build_zones(out_dir: Path) -> dict:
        rows = read_profile(profile(pruid))
        scores = ranked(rows, cimd_scores(pruid))
        divisions = census_division_names(fetch(CENSUS_DIVISIONS).read_text(encoding="utf-8"))
        codes = set().union(*[set(v) for v in scores.values()])
        data = zone_data(nation, zone_names(codes, divisions), scores, need="")
        m = write_zones(out_dir, iter_boundaries(da_boundaries(pruid)), data, "DAUID", None,
                        lambda counts: meta(nation, province, counts[nation]), min_share=min_share)
        wrote = m["nations"][nation]["zones"]
        log.info("zones: %s: %d dissemination areas in the Profile, %d with a figure, %d written (%d without a polygon)",
                 province, len(rows), len(data), wrote, len(data) - wrote)
        return m

    return build_zones


# ---- Canada as one region (2026-12-08) -----------------------------------------------------------
#: a province's code in a national build's tileset and manifest: its postal abbreviation
NATIONS = {"10": "nl", "11": "pe", "12": "ns", "13": "nb", "24": "qc", "35": "on", "46": "mb", "47": "sk", "48": "ab", "59": "bc"}


def national_decile_note() -> str:
    return ("Ranked among the neighbourhoods of the same province (the 2021 Census's dissemination areas, about 400 to "
            "700 people each), as Statistics Canada compares them: 10 is the tenth with the least deprivation, or the "
            "highest incomes, most qualifications or least unemployment; 1 is the other end.")


def national_coverage_note() -> str:
    return ("These measures cover the ten provinces. Yukon, the Northwest Territories and Nunavut have no index, and "
            "places in another country or areas where too few people live for figures to be published are left out "
            "when you use them.")


def national_meta(counts: dict[str, int]) -> dict:
    sources = [
        {"name": "Statistics Canada, The Canadian Index of Multiple Deprivation, 2021 (catalogue no. 45-20-0001)",
         "licence": CIMD.licence, "url": CIMD_URL},
        {"name": PROFILE.attribution, "licence": STATCAN_LICENCE, "url": "https://www12.statcan.gc.ca/census-recensement/2021/dp-pd/prof/index.cfm"},
    ]
    nations = {NATIONS[p]: (PROVINCES[p], counts.get(NATIONS[p], 0)) for p in NATIONS}
    return index_meta(nations=nations, indicators=indicators("its province"), decile_note=national_decile_note(),
                      coverage_note=national_coverage_note(), sources=sources)


def national_zones_builder(*, min_share: float = 0.98) -> Callable[[Path], dict]:
    """Canada's ``build_zones``: every province built as a province's region builds it (its CIMD
    regional layer and Census figures, ranked within the province), written as one layer in
    which each province is a nation, as Great Britain's England, Scotland and Wales are."""
    from itertools import chain

    def build_zones(out_dir: Path) -> dict:
        divisions = census_division_names(fetch(CENSUS_DIVISIONS).read_text(encoding="utf-8"))
        data: dict = {}
        for pruid, nation in NATIONS.items():
            rows = read_profile(profile(pruid))
            scores = ranked(rows, cimd_scores(pruid))
            codes = set().union(*[set(v) for v in scores.values()])
            data.update(zone_data(nation, zone_names(codes, divisions), scores, need=""))
            log.info("zones: %s: %d dissemination areas with a figure", PROVINCES[pruid], len(codes))
        features = chain.from_iterable(iter_boundaries(da_boundaries(p)) for p in NATIONS)
        m = write_zones(out_dir, features, data, "DAUID", None, national_meta, min_share=min_share)
        log.info("zones: Canada: %d scored, %d written", len(data), sum(n["zones"] for n in m["nations"].values()))
        return m

    return build_zones
