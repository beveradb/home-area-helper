"""Denmark's neighbourhood measure: homearea.info's own index of work and education per parish
(sogn), from Statistics Denmark's StatBank (2026-12-08).

Denmark publishes no index of deprivation for small areas (``docs/research/2026-12-08-countries/
dk.md``), and nothing on income, poverty, crime, health or housing below the 98 municipalities.
The finest open figures are Statistics Denmark's parish tables, so the index is made here from
the two clean measures they carry (decision by the lead session, 2026-12-08, for the owner to
check: an own index of clean census measures, validated):

- ``employment``: unemployment, the unemployed as a share of the labour force (employed plus
  unemployed), from **KMSTA005** (population aged 15 and over by socio-economic status,
  1 January 2025). "Outside the labour force" is not used: it is mostly pensioners and students,
  so it measures age.
- ``education``: from **KMST007A** (population aged 15 and over by highest education completed,
  1 October 2025): the share with primary school only (H10) and the share with a higher education
  (H40 short-cycle to H80 PhD), both of those whose education is known (H90 "not stated" left
  out), standardised and averaged. Everyone aged 15 and over is counted, so a parish with many
  teenagers still at school, or many old people, scores a little lower than its working-age
  adults would: the table has no split by age.
- ``overall``: the two domain scores standardised and averaged with equal weights, ranked into
  tenths among Denmark's parishes, 10 the least unemployment and the most education. It is
  called "Work and education", not deprivation or hardship: there is no income in it, and saying
  so is part of the measure.

**Small parishes.** A parish holds 86 adults in the tenth that are smallest and 39,000 in the
largest; in one of a hundred adults a single unemployed person moves the rate by two points. Each
rate is therefore pulled towards the national rate by a fixed number of people
(``PRIOR_LABOUR`` for unemployment, ``PRIOR_ADULTS`` for education: an empirical-Bayes style
shrinkage, as small-area statistics usually do): a big parish keeps its own rate, a tiny one lands
near the middle, which is what its figures can honestly say.

**Protected characteristics, never read.** Both tables split every parish by membership of the
National Church (``FKMED``): that is religion, and the queries leave the variable out, so
StatBank adds the two together and the split never reaches the pipeline. Ancestry (KMSTA001),
age and sex (SOGN1, KM5, KMGALDER) and church statistics (KM1-KM4) are not read.

**Validation.** Nothing is published per parish to check against, so the parishes are added up
to municipalities (weighted by people aged 15 and over) and compared with the municipalities'
average disposable income (INDKP101) and share of people in families at risk of poverty
(IFOR12P, 60% of the median), both for 2024: ``compare_with_income`` repeats it.

**Boundaries.** DAGI ``Sogneinddeling`` (version 4, current), the parish layer of Denmark's
administrative boundaries, from Datafordeleren's file download as a GeoPackage in a zip (22 MB;
ETRS89 / UTM 32N, polygons with a Z coordinate, which is dropped). It needs an API key, read
from ``DATAFORDELER_API_KEY`` (a free Datafordeler account and IT system; the key is never
written to the cache, the logs or an error message). ``sognekode`` is the join key and equals the
first four characters of StatBank's parish code. Parishes merge every year: where DAGI has a
merged parish ("Skellerup-Ellinge", 9360) that StatBank still counts as its old parts (7729,
7730), the parts' people are added together into the new parish (``merged_into``, by name).

Licences: Statistics Denmark, "can be used free of charge commercially as well as
non-commercially. It is, however, required to indicate the source. This corresponds to ... CC
4.0 BY" (https://www.dst.dk/en/presse/kildeangivelse); figures we derive are our own
calculations. DAGI: free geographic data under CC BY 4.0; credit "Danmarks Meteorologiske
Institut, Kort og Grunddata" (https://datafordeler.dk/vejledning/brugervilkaar/dmikg-geografiske-data/).
"""

from __future__ import annotations

import csv
import json
import os
import re
import shutil
import tempfile
import zipfile
from collections import defaultdict
from collections.abc import Iterable, Iterator
from pathlib import Path

from ..sources import ManualDownloadRequired, Source, cache_dir, fetch
from .index import (
    Indicator,
    combine,
    deciles,
    geojson_features,
    index_meta,
    number,
    write_zones,
    zone_data,
)

NATION = "dk"
YEAR = "2025"
CODE_KEY = "sognekode"
NAME_KEY = "navn"
LICENCE = "CC BY 4.0"
STATBANK = "https://api.statbank.dk/v1"
STATBANK_PAGE = "https://www.statbank.dk/"
LICENCE_PAGE = "https://www.dst.dk/en/presse/kildeangivelse"

#: StatBank codes that are not parishes: people with no address that can be placed, and with no fixed abode
NOT_PARISHES = {"0000", "9999"}
#: people a parish's rate is pulled towards the national rate by (see the module's note)
PRIOR_LABOUR = 100
PRIOR_ADULTS = 50

EMPLOYED, UNEMPLOYED = "001", "002"
PRIMARY = "H10"
HIGHER = ("H40", "H50", "H60", "H70", "H80")
NOT_STATED = "H90"


def _statbank(table: str, query: str, what: str, *, key: str | None = None) -> Source:
    """One year of a StatBank table as CSV (semicolon, UTF-8 with a BOM), codes not labels."""
    return Source(key=key or f"dk/statbank-{table}-{YEAR}.csv",
                  url=f"{STATBANK}/data/{table}/CSV?lang=en&valuePresentation=Code&{query}",
                  licence=LICENCE, attribution=f"Statistics Denmark (Danmarks Statistik), StatBank table {table}: {what}")


#: SOCIO 001 employed, 002 unemployed, 003 outside the labour force, 004 not stated; no FKMED: summed
WORK = _statbank("KMSTA005", f"SOGN=*&SOCIO=*&Tid={YEAR}", "population 15+ by parish and socio-economic status, 1 January 2025")
#: UDDANNELSEF H10 primary … H90 not stated; no FKMED: summed
EDUCATION = _statbank("KMST007A", f"SOGN=*&UDDANNELSEF=*&Tid={YEAR}",
                      "population 15+ by parish and highest education completed, 1 October 2025")
#: the parishes' Danish names in StatBank ("7729 Skellerup (Nyborg Kommune)"), for merged parishes
PARISH_NAMES = Source(key=f"dk/statbank-KMSTA005-tableinfo-da-{YEAR}.json", url=f"{STATBANK}/tableinfo/KMSTA005?lang=da&format=JSON",
                      licence=LICENCE, attribution="Statistics Denmark (Danmarks Statistik), StatBank table KMSTA005: metadata")
#: for ``compare_with_income`` only: municipalities' average disposable income, and the share at risk of poverty, 2024
INCOME = _statbank("INDKP101", "OMR%C3%85DE=*&ENHED=116&KOEN=MOK&INDKOMSTTYPE=100&Tid=2024",
                   "average disposable income by municipality, 2024", key="dk/statbank-INDKP101-2024.csv")
POVERTY = _statbank("IFOR12P", "KOMMUNEDK=*&INDKN=60&Tid=2024", "persons in families at risk of poverty by municipality, 2024",
                    key="dk/statbank-IFOR12P-2024.csv")

DAGI_URL = "https://api.datafordeler.dk/FileDownloads/GetFile?Register=DAGI&LatestTotalForEntity=Sogneinddeling&type=current&format=gpkg"
#: the URL without the key: the key goes on only as the file is fetched (``fetch_parishes``)
PARISHES = Source(
    key="dk/dagi-v4-sogneinddeling-current-gpkg.zip",
    url=DAGI_URL,
    licence="CC BY 4.0",
    attribution="Danmarks Meteorologiske Institut, Kort og Grunddata: DAGI Sogneinddeling (parishes), via Datafordeleren",
    manual="Datafordeleren's file download needs an API key: set DATAFORDELER_API_KEY (a free account at "
           "datafordeler.dk, an IT system and its API key), e.g. direnv exec ~/Projects/beveradb uv run hah build dk --only zones",
)
API_KEY_ENV = "DATAFORDELER_API_KEY"
DAGI_PAGE = "https://datafordeler.dk/dataoversigt/danmarks-administrative-geografiske-inddeling-dagi/dagi-fildownload/"


# ---- the tables ---------------------------------------------------------------------------------
def read_table(path: Path) -> list[dict]:
    with open(path, newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f, delimiter=";"))


def counts(rows: Iterable[dict], dim: str) -> dict[str, dict[str, float]]:
    """``counts[parish][code of dim]``: people, from a StatBank CSV in codes. Rows of the two
    non-parishes are skipped; a figure StatBank leaves out ("..") counts as none."""
    out: dict[str, dict[str, float]] = defaultdict(lambda: defaultdict(float))
    for r in rows:
        code = str(r.get("SOGN", "")).strip()
        if not code or code in NOT_PARISHES:
            continue
        v = number(r.get("INDHOLD"))
        if v:
            out[code][str(r[dim]).strip()] += v
    return {c: dict(v) for c, v in out.items()}


def parish_names(info: dict) -> dict[str, str]:
    """Parish code -> its Danish name from StatBank's table metadata ("7729 Skellerup (Nyborg
    Kommune)" -> "Skellerup")."""
    sogn = next(v for v in info["variables"] if v["id"] == "SOGN")
    out = {}
    for v in sogn["values"]:
        name = re.sub(r"^\d{4}\s+", "", v["text"])
        out[v["id"]] = re.sub(r"\s*\([^()]*\)\s*$", "", name).strip()
    return out


def municipalities(info: dict) -> dict[str, str]:
    """Parish code -> its first municipality as StatBank writes it ("Nyborg Kommune"): a parish
    across a border names several, and the first is where most of it is."""
    sogn = next(v for v in info["variables"] if v["id"] == "SOGN")
    out = {}
    for v in sogn["values"]:
        m = re.search(r"\(([^()]*)\)\s*$", v["text"])
        if m:
            out[v["id"]] = m.group(1).split(",")[0].strip()
    return out


def _fold(s: str) -> str:
    return re.sub(r"[^a-z0-9æøå]", "", s.lower().replace("sankt", "skt"))


def merged_into(old_names: dict[str, str], boundaries: dict[str, str], counted: Iterable[str]) -> dict[str, str]:
    """Old parish code -> new, for parishes StatBank still counts that DAGI has merged: a DAGI
    parish whose code StatBank doesn't count, named after its parts ("Skellerup-Ellinge"), takes
    the counted codes of those names that have no boundary of their own. A name that matches
    more than one such code is left alone (no guessing)."""
    orphans = [c for c in counted if c not in boundaries and c not in NOT_PARISHES]
    by_name: dict[str, list[str]] = defaultdict(list)
    for c in orphans:
        by_name[_fold(old_names.get(c, ""))].append(c)
    out = {}
    counted = set(counted)
    for new, name in boundaries.items():
        if new in counted:
            continue
        for part in re.split(r"\s*-\s*", name):
            got = by_name.get(_fold(part), [])
            if len(got) == 1:
                out[got[0]] = new
    return out


def regroup(by_parish: dict[str, dict[str, float]], merges: dict[str, str]) -> dict[str, dict[str, float]]:
    """Counts with merged parishes' parts added into the new parish."""
    out: dict[str, dict[str, float]] = defaultdict(lambda: defaultdict(float))
    for code, cells in by_parish.items():
        for k, v in cells.items():
            out[merges.get(code, code)][k] += v
    return {c: dict(v) for c, v in out.items()}


def shrunk_rate(num: dict[str, float], den: dict[str, float], prior: float) -> dict[str, float]:
    """``(n + prior × p) / (d + prior)`` per parish, ``p`` the national rate: a small parish's
    rate is pulled towards the country's. Parishes with nobody have none."""
    total_n, total_d = sum(num.get(c, 0.0) for c in den), sum(den.values())
    p = total_n / total_d if total_d else 0.0
    return {c: (num.get(c, 0.0) + prior * p) / (d + prior) for c, d in den.items() if d > 0}


def measures(work: dict[str, dict[str, float]], education: dict[str, dict[str, float]]) -> dict[str, dict[str, float]]:
    """``measures[name][parish]`` from the two tables' counts (already regrouped)."""
    unemployed = {c: v.get(UNEMPLOYED, 0.0) for c, v in work.items()}
    labour = {c: v.get(EMPLOYED, 0.0) + v.get(UNEMPLOYED, 0.0) for c, v in work.items()}
    known = {c: sum(n for k, n in v.items() if k != NOT_STATED) for c, v in education.items()}
    return {
        "unemployment": shrunk_rate(unemployed, labour, PRIOR_LABOUR),
        "primary_only": shrunk_rate({c: v.get(PRIMARY, 0.0) for c, v in education.items()}, known, PRIOR_ADULTS),
        "higher": shrunk_rate({c: sum(v.get(h, 0.0) for h in HIGHER) for c, v in education.items()}, known, PRIOR_ADULTS),
    }


def scores(m: dict[str, dict[str, float]]) -> dict[str, dict[str, float]]:
    """Per indicator, a score per parish where **higher is better**."""
    employment = combine([(m["unemployment"], False)])
    education = combine([(m["primary_only"], False), (m["higher"], True)], at_least=2)
    overall = combine([(employment, True), (education, True)], at_least=2)
    return {"overall": overall, "education": education, "employment": employment}


def rank(m: dict[str, dict[str, float]]) -> dict[str, dict[str, int]]:
    return {ind: deciles(s) for ind, s in scores(m).items()}


# ---- boundaries ---------------------------------------------------------------------------------
def fetch_datafordeler(src: Source, *, timeout: int = 3600) -> Path:
    """A Datafordeler file download (``src.url`` without the key) into the cache, the key from
    ``DATAFORDELER_API_KEY`` added only for the request. An error never repeats the URL it was
    sent with (requests puts it, and so the key, in its messages)."""
    path = cache_dir() / src.key
    if path.exists() and path.stat().st_size > 0:
        return path
    key = os.environ.get(API_KEY_ENV, "").strip()
    if not key:
        raise ManualDownloadRequired(f"{API_KEY_ENV} is not set.\n{src.manual or PARISHES.manual}\nOr save the file as: {path}")
    try:
        return fetch(Source(key=src.key, url=f"{src.url}&apikey={key}", licence=src.licence, attribution=src.attribution),
                     timeout=timeout)
    except Exception as e:  # noqa: BLE001 -- any error may carry the URL, and so the key: all are redacted
        raise RuntimeError(f"Datafordeler download of {src.key} failed: {type(e).__name__}: {str(e).replace(key, '***')}") from None


def fetch_parishes() -> Path:
    """The DAGI parish GeoPackage, unpacked from its zip into the cache."""
    gpkg = cache_dir() / "dk/dagi-sogneinddeling.gpkg"
    if gpkg.exists() and gpkg.stat().st_size > 0:
        return gpkg
    zipped = fetch_datafordeler(PARISHES)
    with zipfile.ZipFile(zipped) as z:
        member = next(n for n in z.namelist() if n.lower().endswith(".gpkg"))
        with z.open(member) as src, tempfile.NamedTemporaryFile(dir=gpkg.parent, delete=False) as tmp:
            shutil.copyfileobj(src, tmp)
    Path(tmp.name).replace(gpkg)
    return gpkg


def _flat(coords):
    """Coordinates without their Z (DAGI's polygons carry a height of 0)."""
    if coords and isinstance(coords[0], (int, float)):
        return list(coords[:2])
    return [_flat(c) for c in coords]


def parish_features(gpkg: Path | None = None) -> Iterator[dict]:
    """The parishes in WGS84 with ``sognekode`` and ``navn``, in two dimensions."""
    for f in geojson_features(gpkg or fetch_parishes(), layer="sogneinddeling", select=(CODE_KEY, NAME_KEY)):
        g = f.get("geometry")
        if g and (f.get("properties") or {}).get(CODE_KEY):
            yield {**f, "geometry": {"type": g["type"], "coordinates": _flat(g["coordinates"])}}


def boundary_names(features: Iterable[dict]) -> dict[str, str]:
    return {str(f["properties"][CODE_KEY]).strip(): str(f["properties"].get(NAME_KEY) or "").strip() for f in features}


# ---- the words ----------------------------------------------------------------------------------
SOURCE_NAME = "homearea.info index from Statistics Denmark's parish figures"
INDICATORS = [
    Indicator("overall", "Work and education", SOURCE_NAME, featured=True, chip="Work & education",
              scale=("Greatest challenges", "Best conditions"),
              help="Unemployment and education in the parish, weighted equally. It is homearea.info's own index from "
                   "Statistics Denmark's figures for 2025; each parish is compared with the rest of Denmark. Denmark "
                   "publishes no incomes for areas this small, so income is not part of it."),
    Indicator("education", "Education", "Highest education completed (KMST007A)", featured=True, scale=("Lowest", "Highest"),
              help="How many people aged 15 and over have a higher education, and how many finished primary school "
                   "only. From Statistics Denmark, October 2025. Teenagers still at school count as primary only."),
    Indicator("employment", "Employment", "Unemployment (KMSTA005)", scale=("Most unemployment", "Least unemployment"),
              help="How many of the people who work or are looking for work were unemployed on 1 January 2025. From "
                   "Statistics Denmark."),
]

DECILE_NOTE = ("Ranked among Denmark's parishes (about 2,100) on homearea.info's index of unemployment and education: 1 is "
               "the tenth with the greatest challenges, 10 the tenth with the best conditions.")
COVERAGE_NOTE = ("The measure covers Denmark and stops at its border: places in Germany and Sweden have no figure. Parishes "
                 "are small in the countryside but large in the cities (up to 40,000 adults), so differences inside a "
                 "city parish don't show. Greenland and the Faroe Islands are not included.")


def index_sources() -> list[dict]:
    return [*({"name": f"{src.attribution} (homearea.info's own calculations)", "licence": src.licence, "url": STATBANK_PAGE}
              for src in (WORK, EDUCATION)),
            {"name": PARISHES.attribution, "licence": PARISHES.licence, "url": DAGI_PAGE}]


def dk_meta(zones: int) -> dict:
    return index_meta(nations={NATION: ("Denmark", zones)}, indicators=INDICATORS, decile_note=DECILE_NOTE,
                      coverage_note=COVERAGE_NOTE, sources=index_sources())


# ---- the build ----------------------------------------------------------------------------------
def build_measures(boundaries: dict[str, str]) -> tuple[dict[str, dict[str, float]], dict[str, str], dict[str, dict[str, float]]]:
    """The measures per DAGI parish, the merges applied, and the regrouped work counts (for weights)."""
    work = counts(read_table(fetch(WORK)), "SOCIO")
    edu = counts(read_table(fetch(EDUCATION)), "UDDANNELSEF")
    with open(fetch(PARISH_NAMES), encoding="utf-8") as f:
        old_names = parish_names(json.load(f))
    merges = merged_into(old_names, boundaries, set(work) | set(edu))
    work, edu = regroup(work, merges), regroup(edu, merges)
    return measures(work, edu), merges, work


def build_zones(out_dir: Path) -> dict:
    """Write ``zones.pmtiles`` and ``zones-meta.json`` for Denmark's parishes."""
    boundaries = boundary_names(parish_features())
    m, merges, _work = build_measures(boundaries)
    ranked = rank({k: {c: v for c, v in vals.items() if c in boundaries} for k, vals in m.items()})
    names = {c: f"{n} Sogn" if n else c for c, n in boundaries.items()}
    data = zone_data(NATION, names, ranked)
    meta = write_zones(out_dir, parish_features(), data, CODE_KEY, None, lambda c: dk_meta(c[NATION]))
    print(f"dk zones: {len(data)} parishes scored of {len(boundaries)} boundaries; {len(merges)} old parishes merged "
          f"into {len(set(merges.values()))} new ones")
    return meta


# ---- the check against income -------------------------------------------------------------------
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


def municipality_key(name: str) -> str:
    """"Københavns Kommune", "København", "Copenhagen" -> one key; StatBank's municipality tables
    and its parish labels write them differently."""
    n = re.sub(r"\s+(kommune|municipality)$", "", name.strip(), flags=re.IGNORECASE)
    n = {"københavns": "københavn", "copenhagen": "københavn", "frederiksberg": "frederiksberg"}.get(n.lower(), n.lower())
    return _fold(n)


def compare(score: dict[str, float], weights: dict[str, float], parish_to_muni: dict[str, str], muni: dict[str, float]) -> dict:
    """The parish score added up to municipalities (a mean weighted by ``weights``) against a
    municipal figure: how many municipalities, and both correlations."""
    total: dict[str, float] = defaultdict(float)
    weight: dict[str, float] = defaultdict(float)
    for code, v in score.items():
        m, w = parish_to_muni.get(code), weights.get(code)
        if m and w:
            total[m] += v * w
            weight[m] += w
    both = sorted(m for m in total if m in muni)
    xs, ys = [total[m] / weight[m] for m in both], [muni[m] for m in both]
    if len(both) < 3:
        return {"municipalities": len(both)}
    return {"municipalities": len(both), "pearson": round(_pearson(xs, ys), 3), "spearman": round(_pearson(_ranks(xs), _ranks(ys)), 3)}


def _municipal(path: Path, dim: str) -> dict[str, float]:
    """A municipal StatBank CSV (in codes) as municipality name key -> figure, via the table's
    own labels fetched alongside (codes are what the API returns; names join to the parishes)."""
    out = {}
    for r in read_table(path):
        v = number(r.get("INDHOLD"))
        if v is not None and r[dim] != "000":
            out[r[dim]] = v
    return out


def compare_with_income() -> dict:
    """Run the check on the real files (fetches two small municipal tables). Municipalities are
    joined by name: the municipal tables' Danish labels, the parishes' first municipality."""
    import requests

    from ..sources import USER_AGENT

    boundaries = boundary_names(parish_features())
    m, _merges, work = build_measures(boundaries)
    with open(fetch(PARISH_NAMES), encoding="utf-8") as f:
        to_muni = {c: municipality_key(n) for c, n in municipalities(json.load(f)).items()}
    weights = {c: sum(v.values()) for c, v in work.items()}
    s = {k: {c: v for c, v in vals.items() if c in boundaries} for k, vals in scores(m).items()}
    out = {}
    for name, src, dim, table in (("disposableIncome", INCOME, "OMRÅDE", "INDKP101"), ("povertyRisk", POVERTY, "KOMMUNEDK", "IFOR12P")):
        info = requests.get(f"{STATBANK}/tableinfo/{table}?lang=da&format=JSON", timeout=60, headers={"User-Agent": USER_AGENT}).json()
        labels = {v["id"]: municipality_key(v["text"]) for v in next(x for x in info["variables"] if x["id"] == dim)["values"]}
        muni = {labels[c]: v for c, v in _municipal(fetch(src), dim).items() if c in labels and len(c) == 3}
        out[name] = {ind: compare(vals, weights, to_muni, muni) for ind, vals in s.items()}
    return out
