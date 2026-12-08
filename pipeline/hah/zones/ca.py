"""Canada's neighbourhood measure, for any province: homearea.info's own economic-hardship index
for the 2021 Census's dissemination areas (DAs: 400 to 700 people each), with three single
measures beside it. A province's region (``regions/ca_province.py``) asks for its own province by
Statistics Canada's code (``pruid``: "35" Ontario, "24" Quebec, "59" British Columbia...).

Why our own (decided by the lead session, 2026-12-08; for the owner to check): the published
index is Statistics Canada's Canadian Index of Multiple Deprivation 2021 (CIMD). It has no overall
score, and each of its four dimensions is one principal-component score with protected
characteristics inside it that can't be taken out: residential instability (married or
common-law, living alone), economic dependency (aged 65 and over, the dependency ratio),
ethno-cultural composition (foreign-born, visible minority, language, recent immigrants) and
situational vulnerability (Indigenous identity, single-parent families). Like ``acs.py`` for the
US and ``au.py`` for Australia, this is **our index: never call it the CIMD.**

**Overall ("Economic hardship")**, from the 2021 Census Profile at DA level (Statistics Canada
Open Licence), read through the keyless Census Profile web service. Six measures (``MEASURES``),
none a protected characteristic:

- median after-tax income of households in 2020 (its logarithm);
- people in low income by the after-tax low-income measure (LIM-AT), per cent;
- unemployment, of the labour force;
- people aged 25 to 64 with no certificate, diploma or degree, of that age group (25 to 64 and
  not 15 and over: older people left school earlier, so the wider group follows age);
- households in core housing need, of the owner and tenant households assessed;
- dwellings needing major repairs, of occupied dwellings.

A rate whose denominator is under ``MIN_DENOMINATOR`` is missing, not zero. Each measure is clipped
to its 1st-99th percentile, standardised **within the province**, turned so that higher is better
off and averaged with equal weights (``index.combine``) for DAs with at least ``MIN_POP`` people,
``MIN_MEASURES`` of the six, and one of the two income measures among them (Statistics Canada
publishes no income figures for the smallest DAs: a hardship score without any would be
schooling and housing alone). The score is ranked **among the province's own DAs** into tenths,
as each US state is ranked within itself: **10 = least hardship**.

Left out on purpose: everything the Profile has on age, family and household type, marital
status, Indigenous identity, visible minority, immigration, birthplace, language, religion and
disability. Also left out: government transfers (mostly pensions and child benefits: age and
family by proxy), crowding (persons per room follows family size, as in Australia) and tenure.
What the measures can't avoid: 2020 incomes were lifted at the bottom by pandemic benefits and
the labour figures are May 2021's; counts in the Profile are randomly rounded to 5, and the last
four measures come from the long form, a 25% sample, so one small DA's rank is rough.

**Validation** (``correlation_with_cimd``; validation only, the CIMD is not shipped): Spearman
correlation of our score with the CIMD's national scores over Ontario's DAs that have both,
our score turned round (the CIMD's rise with deprivation): **0.75 against situational
vulnerability** and **0.32 against economic dependency** (19,732 DAs; measured 2026-12-08. Each
measure alone against situational vulnerability: no certificate 0.73, income 0.64, major repairs
0.55, low income 0.54, core housing need 0.37, unemployment 0.31). The rest of situational
vulnerability is what this index leaves out (Indigenous identity, single-parent families) and
dwelling values; economic dependency is mostly age (people aged 65 and over, the dependency
ratio). The US index got 0.85 against CDC SVI theme 1, Australia's 0.90 against IRSAD.

The other indicators, each ranked within the province:

- ``income``: median after-tax household income.
- ``education``: people aged 25 to 64 with no certificate, diploma or degree, and those with a
  postsecondary one, combined with equal weights.
- ``employment``: the unemployment rate, 10 the lowest.

No national small-area crime or health figures exist (crime is per police service).

Boundaries: the 2021 cartographic (land only) DA polygons as carried by the CIMD's own file
geodatabase on the federal geospatial platform (Open Government Licence - Canada). Statistics
Canada's own boundary file (``lda_000b21a_e.zip`` on www12.statcan.gc.ca) answers scripts with a
browser challenge (403, tried 2026-12-08 with this pipeline's User-Agent), and its ArcGIS layer
timed out on every query. The geodatabase has the DAs the CIMD scored: every province's DAs but
those with fewer than 40 people or suppressed figures (and no territory), so a few DAs we score
have no polygon (``build_zones`` logs how many; Ontario: 20,159 polygons for 20,468 DAs, and 12
of the 19,744 DAs we score, 9,526 people, have none). DAs
have no names: a zone is called by its number and its census division ("Dissemination area
35204831, Waterloo").
"""

from __future__ import annotations

import csv
import json
import logging
import math
import re
import subprocess
from collections.abc import Callable, Iterable, Iterator
from pathlib import Path

import requests

from ..sources import USER_AGENT, Source, cache_dir, fetch
from .index import HARDSHIP_LEVELS, INCOME_LEVELS, Indicator, combine, deciles, index_meta, number, write_zones, zone_data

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
CIMD_LAYER = "multiple_deprivation_can_DA"

MIN_POP, MIN_DENOMINATOR, MIN_MEASURES = 100, 30, 4
#: the overall index's measures: name -> whether higher means better off
MEASURES: dict[str, bool] = {"income": True, "low_income": False, "unemployment": False, "no_certificate": False,
                             "core_need": False, "major_repairs": False}
INCOME_MEASURES = ("income", "low_income")


def indicators(province: str) -> list[Indicator]:
    return [
        Indicator("overall", "Economic hardship", "homearea.info index from the 2021 Census",
                  "Six Census measures of an area's economic circumstances (household income, low incomes, unemployment, "
                  "schooling, housing need and homes needing major repairs), weighted equally. It is homearea.info's own "
                  f"index from Statistics Canada figures for 2021, not an official one. Areas are compared with the rest of {province}.",
                  featured=True, chip="Hardship", scale=("Most hardship", "Least hardship"),
                  ends=("Anywhere", "Only the lowest-hardship areas"), levels=tuple(HARDSHIP_LEVELS)),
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
        Indicator("employment", "Employment", "Unemployment rate, 2021 Census",
                  "The share of people working or looking for work who had no job in May 2021 (Statistics Canada, 2021 "
                  "Census). Areas with less unemployment rank higher.",
                  scale=("Most unemployment", "Least unemployment"), ends=("Anywhere", "Only the areas with least unemployment")),
    ]


def decile_note(province: str) -> str:
    return (f"Ranked among {province}'s neighbourhoods (the 2021 Census's dissemination areas, about 400 to 700 people "
            "each): 1 is the tenth with the most economic hardship, 10 the least.")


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


# ---- the index ---------------------------------------------------------------------------------
def _rate(num: float | None, den: float | None) -> float | None:
    if num is None or den is None or den < MIN_DENOMINATOR:
        return None
    return min(1.0, max(0.0, num / den))


def measures(r: dict[str, float | None]) -> dict[str, float]:
    """One DA's measures (``MEASURES``), without those it has no figure for."""
    income, low = r.get("income"), r.get("low_income")
    out = {
        "income": math.log(income) if income and income > 0 else None,
        "low_income": low / 100 if low is not None else None,
        "unemployment": _rate(r.get("unemployed"), r.get("labour_force")),
        "no_certificate": _rate(r.get("no_certificate"), r.get("adults")),
        "core_need": _rate(r.get("core_need"), r.get("households_assessed")),
        "major_repairs": _rate(r.get("major_repairs"), r.get("dwellings")),
    }
    return {k: v for k, v in out.items() if v is not None}


def _clipped(values: dict[str, float]) -> dict[str, float]:
    """Values held to their 1st-99th percentile, so a handful of extremes don't set the scale."""
    if len(values) < 100:
        return values
    ordered = sorted(values.values())
    lo, hi = ordered[len(ordered) // 100], ordered[-(len(ordered) // 100) - 1]
    return {k: min(hi, max(lo, v)) for k, v in values.items()}


def eligible(rows: dict[str, dict]) -> dict[str, dict[str, float]]:
    """The measures of each DA that can be scored: enough people, and an income figure."""
    out = {}
    for code, r in rows.items():
        if (r.get("pop") or 0) < MIN_POP:
            continue
        m = measures(r)
        if any(k in m for k in INCOME_MEASURES):
            out[code] = m
    return out


def hardship_scores(rows: dict[str, dict]) -> dict[str, float]:
    """The overall index per DA: the mean of its standardised measures, **higher = better off**.
    ``rows`` are one province's, so the standardising and the ranking are within it."""
    per_area = eligible(rows)
    parts = [(_clipped({c: m[name] for c, m in per_area.items() if name in m}), up) for name, up in MEASURES.items()]
    return combine(parts, at_least=MIN_MEASURES)


def ranked(rows: dict[str, dict]) -> dict[str, dict[str, int]]:
    """Deciles per indicator per DA (10 = best-off), for the DAs the overall index scores."""
    overall = deciles(hardship_scores(rows))
    per_area = {c: rows[c] for c in overall}
    income = {c: r["income"] for c, r in per_area.items() if (r.get("income") or 0) > 0}
    jobless = {c: v for c, r in per_area.items() if (v := _rate(r.get("unemployed"), r.get("labour_force"))) is not None}
    none = {c: v for c, r in per_area.items() if (v := _rate(r.get("no_certificate"), r.get("adults"))) is not None}
    post = {c: v for c, r in per_area.items() if (v := _rate(r.get("postsecondary"), r.get("adults"))) is not None}
    education = combine([(_clipped(none), False), (_clipped(post), True)], at_least=2)
    return {"overall": overall, "income": deciles(income), "education": deciles(education),
            "employment": deciles(jobless, higher_is_better=False)}


def spearman(a: dict[str, float], b: dict[str, float]) -> tuple[float, int]:
    """Spearman's rank correlation over the keys both have (ties share their mean rank), and how many."""
    from .au import spearman as _spearman

    return _spearman(a, b)


# ---- the CIMD's file: boundaries, and its scores for validation ------------------------------------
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


def cimd_scores(pruid: str) -> dict[str, dict[str, float | None]]:
    """The CIMD's national scores per DA of a province (``situational``, ``dependency``): for
    validation only, never shipped."""
    out = cache_dir() / f"ca/cimd-2021-{pruid}.csv"
    if not (out.exists() and out.stat().st_size > 0):
        tmp = out.with_name(out.name + ".partial.csv")
        tmp.unlink(missing_ok=True)
        subprocess.run(["ogr2ogr", "-f", "CSV", str(tmp), str(fetch(CIMD)), CIMD_LAYER, "-where", f"PRUID = '{pruid}'",
                        "-select", "DAUID,Situational_vulnerability_S,Economic_dependency_S"], check=True)
        tmp.replace(out)
    with open(out, encoding="utf-8", newline="") as f:
        return {r["DAUID"]: {"situational": number(r["Situational_vulnerability_S"]), "dependency": number(r["Economic_dependency_S"])}
                for r in csv.DictReader(f)}


def correlation_with_cimd(pruid: str) -> dict[str, tuple[float, int]]:
    """Our score (turned round: the CIMD's scores rise with deprivation) against the CIMD's
    situational vulnerability and economic dependency scores (the validation in the module docstring)."""
    ours = {c: -v for c, v in hardship_scores(read_profile(profile(pruid))).items()}
    cimd = cimd_scores(pruid)
    return {k: spearman(ours, {c: r[k] for c, r in cimd.items() if r[k] is not None}) for k in ("situational", "dependency")}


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
        {"name": PROFILE.attribution, "licence": STATCAN_LICENCE, "url": "https://www12.statcan.gc.ca/census-recensement/2021/dp-pd/prof/index.cfm"},
        {"name": CIMD.attribution, "licence": CIMD.licence, "url": "https://www150.statcan.gc.ca/n1/en/catalogue/45200001"},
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
        scores = ranked(rows)
        divisions = census_division_names(fetch(CENSUS_DIVISIONS).read_text(encoding="utf-8"))
        data = zone_data(nation, zone_names(scores["overall"], divisions), scores)
        m = write_zones(out_dir, iter_boundaries(da_boundaries(pruid)), data, "DAUID", None,
                        lambda counts: meta(nation, province, counts[nation]), min_share=min_share)
        wrote = m["nations"][nation]["zones"]
        log.info("zones: %s: %d dissemination areas in the Profile, %d scored, %d written (%d scored without a polygon)",
                 province, len(rows), len(data), wrote, len(data) - wrote)
        return m

    return build_zones
