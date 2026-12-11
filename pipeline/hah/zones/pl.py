"""Poland's neighbourhood measure: homearea.info's own index of hardship for every gmina (the
urban and rural parts of a mixed gmina apart), Warsaw's 18 districts and the old districts
(delegatury) of Kraków and Łódź, with the bigger towns divided further into the 1 km squares of
Eurostat's 2021 census grid (2026-12-10). It is our index: never call it GUS's.

**Why our own.** Poland publishes no small-area deprivation index (looked for again on
2026-12-10): GUS's poverty maps stop at the powiat (``Mapy ubóstwa``, small-area estimates for
LAU 1), EUROREG's local deprivation studies (2015, 2016) are PDFs of a past census, and GUS's
census grid is population by sex and age only. So, as Estonia's (``zones/ee.py``), the index
has two halves:

1. **Employment, area by area** (``employment``): the people employed per person aged 15 to 64
   (``EMP / Y_1564``) on Eurostat's 1 km census grid (Census 2021, from GUS's register-based
   census). Outside the bigger towns, each square's counts are shared among the units it
   touches by the address points of the national register (PRG) in each (``ee`` does the
   same with Estonia's register). In the bigger towns (an urban unit with at least
   ``SPLIT_WORKING_AGE`` people aged 15 to 64) **each square is an area of its own**, cut to the
   unit: Wrocław, Poznań or Gdańsk are one gmina in the statistics, so the squares are the only
   thing finer than the whole town. A square with fewer than ``MIN_WORKING_AGE`` people of 15
   to 64, or with its employment withheld (-9999 in the grid), takes its unit's rate.
2. **Its unit's figures** (``education``, ``income`` and the rest of ``overall``), from GUS's
   Local Data Bank (BDL, level 6): see ``RAW`` and ``MEASURES``. A unit without a figure (the parts of a
   mixed gmina, Warsaw's districts and the delegatury, for figures GUS gives per gmina only)
   takes its gmina's.

``overall`` is the two halves averaged with equal weights: the area's employment rate, and its
unit's measures (each standardised and averaged, ``index.combine``). Areas are ranked into tenths
of Poland's people aged 15 to 64 (``people_deciles``), **10 the least hardship**.

**Left out on purpose.** The grid's age, sex, country of birth and moving columns; BDL's figures
by sex, age, nationality, religion, disability or household type; social assistance (it says as
much about a gmina's own policy as about need).

**What it can't do.** A square is 1 km across: a street of villas and an estate of blocks in
one square share a value. The unit figures are one value per gmina, town or Warsaw district.
The grid's small counts are perturbed by Eurostat for confidentiality.

**Areas.** GUGiK's register of boundaries (PRG), its cadastral units (``jednostki
ewidencyjne``, 3,227): a gmina, the urban and rural parts of a mixed gmina, Warsaw's
districts, and the delegatury of Kraków and Łódź; their codes are TERYT's (``146505_8`` is
Mokotów). BDL's level-6 units carry the same codes.

Licences: GUS's data are free to reuse with the source named (BDL's terms of use); Eurostat's
grid "© European Union 2026" (re-use allowed with the source named, and changes stated: this
ranks and combines it); PRG free for any use.
"""

from __future__ import annotations

import functools
import json
import os
import time
from collections import defaultdict
from collections.abc import Iterable
from pathlib import Path

import requests

from ..sources import USER_AGENT, Source, cache_dir, fetch
from . import ee
from .index import Indicator, combine, geojson_features, index_meta, write_zones, zone_data

NATION = "pl"
CODE_KEY = "code"
NAME_KEY = "name"
#: people aged 15 to 64 an area needs for an employment rate of its own
MIN_WORKING_AGE = 100
#: an urban unit with this many people aged 15 to 64 is divided into its grid squares
SPLIT_WORKING_AGE = 30_000
#: the kinds of unit (TERYT's last digit) that are towns: a town gmina, the town of a mixed gmina,
#: a Warsaw district, a delegatura
URBAN_KINDS = frozenset("1489")

BOUNDARIES = Source(
    key="pl/00_jednostki_administracyjne.zip",
    url="https://opendata.geoportal.gov.pl/prg/granice/00_jednostki_administracyjne.zip",
    licence="Free for any use (Państwowy Rejestr Granic, GUGiK open data)",
    attribution="Główny Urząd Geodezji i Kartografii, Państwowy Rejestr Granic: jednostki ewidencyjne",
)
BOUNDARY_LAYER = "A05_Granice_jednostek_ewidencyjnych"
GRID = ee.GRID

BDL_API = "https://bdl.stat.gov.pl/api/v1"
BDL_PAGE = "https://bdl.stat.gov.pl/bdl/start"
BDL_LICENCE = "Free to reuse with the source named (GUS, Bank Danych Lokalnych)"
#: the BDL variables read (level 6), as (id, year): chosen 2026-12-10 (``scripts/bdl_variables.py``)
RAW: dict[str, tuple[int, int]] = {
    # registered unemployed as a share of people of working age (%), all, 2024 (subject P2670)
    "unemployed": (79214, 2024),
    # census 2021, people aged 13 and over by their highest education (subject P4315): all, higher,
    # primary completed, primary not completed or none, not known
    "edu_all": (1671256, 2021),
    "edu_higher": (1671257, 2021),
    "edu_primary": (1671263, 2021),
    "edu_none": (1671264, 2021),
    "edu_unknown": (1671265, 2021),
    # the gmina's share of its residents' personal income tax, zł per person (subject P2627), 2023:
    # the last year of the old shares (38.34% to the gmina, 10.25% to the powiat). From 2024 a new law
    # sets the shares and adds transfers, and small gminas jump (Perzów 2,315 to 4,384 zł).
    "pit": (149128, 2023),
}
#: a city with powiat rights reports its budget whole, the powiat's share of PIT with the gmina's:
#: its figure is cut to the gmina's part, 38.34 / (38.34 + 10.25), to compare with other gminas
CITY_PIT_SHARE = 38.34 / (38.34 + 10.25)
#: measure of the index -> whether higher is better
MEASURES: dict[str, bool] = {"unemployment": False, "higher_education": True, "primary_or_less": False, "pit_per_head": True}
SOURCES_READ = ("registered unemployment as a share of people of working age (2024); census 2021, education of people "
                "aged 13 and over; gminas' share of personal income tax per person (2023)")

UNDERSTAND = "Use it to understand an area, not to rule people out."
INDICATORS = [
    Indicator("overall", "Hardship", "homearea.info's own index (Eurostat census grid 2021; GUS Local Data Bank)",
              featured=True, chip="Hardship",
              help="Half from how many people of working age have a job in the area itself (the 2021 census on a 1 km "
                   "grid), half from its gmina's or district's figures from GUS for unemployment, education and income. "
                   "It is our own index, not an official one. In the bigger towns each square kilometre has its own "
                   "employment figure; the rest of the index is one value per town or Warsaw district."),
    Indicator("employment", "Employment", "People employed per person aged 15 to 64 (Eurostat census grid, 2021)",
              help="People in work for every person aged 15 to 64 living in the area, from the 2021 census on a 1 km "
                   "grid. In the bigger towns each square has its own figure; elsewhere the squares are shared among "
                   "gminas by where their homes are."),
    Indicator("education", "Education & skills", "Education of adults (GUS, census 2021)",
              help="How many adults have higher education, and how few have primary education or less, from the 2021 "
                   "census. One value per gmina, or per district in Warsaw; Kraków's and Łódź's districts take their city's."),
    Indicator("income", "Income", "Personal income tax paid per person (GUS, gmina budgets)",
              help="The gmina's share of its residents' income tax, per person: it follows what people there earn. "
                   "One value per gmina: Warsaw, Kraków and Łódź each have one."),
]
DECILE_NOTE = ("Ranked among Poland's gminas, towns, Warsaw's districts and the squares of its bigger towns on "
               "homearea.info's own index, in tenths of the country's people: 1 is the tenth of people in the areas "
               "with the most hardship, 10 the least.")
COVERAGE_NOTE = ("Every gmina in Poland, with the bigger towns divided into 1 km squares. The figures stop at the border.")


# ---- units and codes ------------------------------------------------------------------------------
def teryt(je_code: str) -> str:
    """PRG's ``146505_8`` -> TERYT ``1465058``."""
    return (je_code or "").replace("_", "").strip()


def bdl_teryt(unit_id: str) -> str | None:
    """A BDL level-6 unit id (``071412865058``, Mokotów) -> its TERYT (``1465058``): voivodeship
    (digits 3-4), powiat (8-9), gmina (10-11), kind (12)."""
    u = (unit_id or "").strip()
    if len(u) != 12 or not u.isdigit():
        return None
    return u[2:4] + u[7:9] + u[9:11] + u[11]


def is_city_county(code: str) -> bool:
    """A city with powiat rights (miasto na prawach powiatu): its powiat code is 61 or more."""
    return len(code) == 7 and code[2:4] >= "61" and code[6] == "1"


def gmina_of(code: str) -> str:
    """The gmina a unit's figures fall back to: a mixed gmina's town or rural part (4, 5) ->
    the gmina (3); a Warsaw district (8) or delegatura (9) -> the city (``…011``)."""
    if len(code) != 7:
        return code
    kind = code[6]
    if kind in "45":
        return code[:6] + "3"
    if kind in "89":
        return code[:4] + "011"
    return code


# ---- BDL ------------------------------------------------------------------------------------------
def fetch_variable(var: int, year: int, *, get=None, pause: float | None = None) -> Path:
    """One variable for every level-6 unit and one year, from BDL's API (pages of 100, about 45 a
    variable), into one cache file. With ``BDL_API_KEY`` (a free registered key, sent as
    ``X-ClientId``: 500 requests in 15 minutes) it waits 2 s between pages; without, BDL's
    anonymous limits (100 in 15 minutes, 1,000 in 12 hours, and on 2026-12-10 none at all for
    some of its lists) need 9.5 s. A 429 waits as it says."""
    dest = cache_dir() / f"pl/bdl-{var}-{year}.json"
    if dest.exists() and dest.stat().st_size > 0:
        return dest
    key = os.environ.get("BDL_API_KEY", "").strip()
    if pause is None:
        pause = 2.0 if key else 9.5
    headers = {"User-Agent": USER_AGENT, **({"X-ClientId": key} if key else {})}
    get = get or (lambda url: requests.get(url, headers=headers, timeout=120))
    rows: list[dict] = []
    page = 0
    errors = 0
    while True:
        url = f"{BDL_API}/data/by-variable/{var}?format=json&unit-level=6&year={year}&page-size=100&page={page}"
        try:
            r = get(url)
        except requests.RequestException:
            r = None
        if (r is None or r.status_code >= 500) and errors < 5:  # BDL drops or 500s a page now and then
            errors += 1
            time.sleep(15 * errors)
            continue
        if r is None:
            raise RuntimeError(f"BDL variable {var}: no answer for page {page}")
        if r.status_code == 429:
            wait = int("".join(c for c in str(r.headers.get("Retry-After", "60")) if c.isdigit()) or 60)
            if wait > 3600:
                raise RuntimeError(f"BDL: over its 12-hour limit (retry in {wait} s)")
            time.sleep(wait + 5)
            continue
        r.raise_for_status()
        d = r.json()
        rows.extend(d.get("results") or [])
        if not d.get("links", {}).get("next") or not d.get("results"):
            break
        page += 1
        time.sleep(pause)
    if not rows:
        raise RuntimeError(f"BDL variable {var}: no level-6 values for {year}")
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_name(dest.name + ".partial")
    tmp.write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
    tmp.replace(dest)
    return dest


#: BDL's attributes that say a value isn't there: 0 (blank: Warsaw's districts in a figure given per
#: gmina), 4 and 91 (confidential or none), 14, 15 (methods changed, none), 50 (not yet available)
NO_VALUE = frozenset({0, 4, 14, 15, 50, 91})


def read_variable(rows: Iterable[dict], year: int) -> dict[str, float]:
    """``{TERYT: value}`` from BDL's answer for one year (values marked as missing left out)."""
    out: dict[str, float] = {}
    for r in rows:
        code = bdl_teryt(r.get("id", ""))
        if code is None:
            continue
        for v in r.get("values") or []:
            if str(v.get("year")) == str(year) and isinstance(v.get("val"), (int, float)) and v.get("attrId", 1) not in NO_VALUE:
                out[code] = float(v["val"])
    return out


def measures_of(raw: dict[str, dict[str, float]]) -> dict[str, dict[str, float]]:
    """The index's measures per unit from the raw variables: education as shares of the people
    whose education is known."""
    out: dict[str, dict[str, float]] = {"unemployment": dict(raw.get("unemployed", {})),
                                        "pit_per_head": {c: v * (CITY_PIT_SHARE if is_city_county(c) else 1.0)
                                                         for c, v in raw.get("pit", {}).items()},
                                        "higher_education": {}, "primary_or_less": {}}
    for code, total in raw.get("edu_all", {}).items():
        known = total - raw.get("edu_unknown", {}).get(code, 0.0)
        if known < 50:
            continue
        if code in raw.get("edu_higher", {}):
            out["higher_education"][code] = raw["edu_higher"][code] / known
        if code in raw.get("edu_primary", {}):
            out["primary_or_less"][code] = (raw["edu_primary"][code] + raw.get("edu_none", {}).get(code, 0.0)) / known
    return out


def unit_values(values: dict[str, float], codes: Iterable[str]) -> dict[str, float]:
    """Each unit's own value, else its gmina's."""
    out = {}
    for c in codes:
        v = values.get(c, values.get(gmina_of(c)))
        if v is not None:
            out[c] = v
    return out


# ---- areas ----------------------------------------------------------------------------------------
def units() -> list[dict]:
    """PRG's cadastral units in WGS84: ``code`` (TERYT), ``name``, ``okood`` (the gmina, for ``ee``'s pooling)."""
    out = []
    for f in geojson_features(fetch(BOUNDARIES), layer=BOUNDARY_LAYER, select=("JPT_KOD_JE", "JPT_NAZWA_")):
        p = f["properties"]
        code = teryt(p.get("JPT_KOD_JE", ""))
        if len(code) != 7:
            continue
        out.append({"type": "Feature", "geometry": f["geometry"],
                    "properties": {CODE_KEY: code, NAME_KEY: unit_name(p.get("JPT_NAZWA_", ""), code), "okood": gmina_of(code)}})
    return out


def unit_name(name: str, code: str) -> str:
    """"Czernikowo - gmina wiejska" -> "Czernikowo"; "Mokotów - dzielnica" -> "Warszawa-Mokotów"
    (a Warsaw district is written with its city, as Kraków's and Łódź's delegatury already are);
    a mixed gmina's rural part: "Pszczyna (rural)"."""
    n = name.split(" - ")[0].strip()
    if code[:4] == "1465" and code[6] == "8":
        n = f"Warszawa-{n}"
    elif code[6] == "5":
        n = f"{n} (rural)"
    return n


@functools.cache
def _from_grid():
    from pyproj import Transformer

    return Transformer.from_crs("EPSG:3035", "EPSG:4326", always_xy=True)


def square(cell: tuple[int, int]):
    """A grid square (lower-left corner in km, EPSG:3035) as a WGS84 polygon, its edges densified."""
    from shapely.geometry import Polygon

    e, n = cell[0] * 1000, cell[1] * 1000
    edge = [(e + i * 250, n) for i in range(4)] + [(e + 1000, n + i * 250) for i in range(4)] + \
           [(e + 1000 - i * 250, n + 1000) for i in range(4)] + [(e, n + 1000 - i * 250) for i in range(4)]
    xs, ys = _from_grid().transform([p[0] for p in edge], [p[1] for p in edge])
    return Polygon(list(zip(xs, ys, strict=True)))


def split_units(features: list[dict], homes: dict[tuple[int, int], dict[str, float]],
                grid: dict[tuple[int, int], tuple[float, float]], unit_rate: dict[str, float],
                split: set[str]) -> tuple[list[dict], dict[str, float], dict[str, float], dict[str, str]]:
    """The units in ``split`` replaced by their grid squares, each cut to the unit. Returns the
    features, each square's employment rate and people aged 15 to 64 (its share of the square's,
    by homes), and each square's unit."""
    from pyproj import Transformer
    from shapely.geometry import mapping, shape

    to_grid = Transformer.from_crs("EPSG:4326", "EPSG:3035", always_xy=True)
    out, rate, people, unit_of = [], {}, {}, {}
    for f in features:
        code = f["properties"][CODE_KEY]
        if code not in split:
            out.append(f)
            continue
        geom = shape(f["geometry"])
        lon0, lat0, lon1, lat1 = geom.bounds
        xs, ys = to_grid.transform([lon0, lon0, lon1, lon1], [lat0, lat1, lat0, lat1])
        minx, miny, maxx, maxy = min(xs), min(ys), max(xs), max(ys)
        for ce in range(int(minx // 1000), int(maxx // 1000) + 1):
            for cn in range(int(miny // 1000), int(maxy // 1000) + 1):
                piece = square((ce, cn)).intersection(geom)
                if piece.is_empty or piece.area < 1e-7:  # under about 0.1 ha
                    continue
                sq = f"{code}-{ce}-{cn}"
                emp, work = grid.get((ce, cn), (0.0, 0.0))
                split_homes = homes.get((ce, cn), {})
                total = sum(split_homes.values())
                share = split_homes.get(code, 0.0) / total if total else 0.0
                people[sq] = work * share
                own = emp / work if work >= MIN_WORKING_AGE else None
                rate[sq] = own if own is not None else unit_rate.get(code, 0.0)
                unit_of[sq] = code
                out.append({"type": "Feature", "geometry": mapping(piece),
                            "properties": {CODE_KEY: sq, NAME_KEY: f["properties"][NAME_KEY], "okood": f["properties"]["okood"]}})
    return out, rate, people, unit_of


# ---- the index ------------------------------------------------------------------------------------
def people_deciles(values: dict[str, float], people: dict[str, float]) -> dict[str, int]:
    """Tenths of people, as ``ee.people_deciles``, but areas with equal values share one tenth
    (the one where the middle of their people falls): Warsaw's eighteen districts have one income
    figure between them, and must not be spread over three tenths by the order they were listed."""
    groups: dict[float, list[str]] = defaultdict(list)
    for c, v in values.items():
        groups[v].append(c)
    total = sum(max(0.0, people.get(c, 0.0)) for c in values) or 1.0
    out: dict[str, int] = {}
    before = 0.0
    for v in sorted(groups):
        w = sum(max(0.0, people.get(c, 0.0)) for c in groups[v])
        d = min(10, int((before + w / 2) / total * 10) + 1)
        for c in groups[v]:
            out[c] = d
        before += w
    return out


def unit_score(measures: dict[str, dict[str, float]]) -> dict[str, float]:
    """The units' half of the index: their measures standardised and averaged."""
    return combine([(measures[m], up) for m, up in MEASURES.items() if m in measures], at_least=max(1, len(measures) - 1))


def ranked(areas: dict[str, str], employment: dict[str, float], people: dict[str, float],
           measures: dict[str, dict[str, float]]) -> dict[str, dict[str, int]]:
    """``areas``: area -> its unit. Deciles in tenths of people aged 15 to 64."""
    score = unit_score(measures)
    by_area = {a: score[u] for a, u in areas.items() if u in score}
    overall = combine([(employment, True), (by_area, True)], at_least=2)
    out = {"overall": people_deciles(overall, people),
           "employment": people_deciles(employment, people)}
    edu = [(measures[m], MEASURES[m]) for m in ("higher_education", "primary_or_less") if m in measures]
    if edu:
        e = combine(edu, at_least=len(edu))
        out["education"] = people_deciles({a: e[u] for a, u in areas.items() if u in e}, people)
    if "pit_per_head" in measures:
        inc = measures["pit_per_head"]
        out["income"] = people_deciles({a: inc[u] for a, u in areas.items() if u in inc}, people)
    return out


def meta(zones: int) -> dict:
    sources = [
        {"name": GRID.attribution, "licence": GRID.licence, "url": "https://ec.europa.eu/eurostat/web/gisco/geodata/population-distribution/population-grids"},
        {"name": "GUS, Bank Danych Lokalnych: " + SOURCES_READ, "licence": BDL_LICENCE, "url": BDL_PAGE},
        {"name": BOUNDARIES.attribution, "licence": BOUNDARIES.licence, "url": "https://www.geoportal.gov.pl"},
    ]
    return index_meta(nations={NATION: ("Poland", zones)}, indicators=INDICATORS, decile_note=DECILE_NOTE,
                      coverage_note=COVERAGE_NOTE, sources=sources)


def build_zones(out_dir: Path, homes: Iterable[tuple[float, float, float]]) -> dict:
    """``homes``: the address register's points as ``(lon, lat, 1)``."""
    features = units()
    codes = [f["properties"][CODE_KEY] for f in features]
    raw = {name: read_variable(json.loads(fetch_variable(var, year).read_text()), year) for name, (var, year) in RAW.items()}
    measures = {m: unit_values(v, codes) for m, v in measures_of(raw).items()}
    grid = ee.read_grid(ee.grid_rows(fetch(GRID)), country="PL") if not _grid_cache().exists() else _read_grid_cache()
    _write_grid_cache(grid)
    by_cell = ee.homes_by_cell_and_area(homes, features)
    unit_rate, unit_people = ee.employment_by_area(grid, by_cell, features)
    split = {c for c in codes if c[6] in URBAN_KINDS and unit_people.get(c, 0.0) >= SPLIT_WORKING_AGE}
    areas_f, sq_rate, sq_people, sq_unit = split_units(features, by_cell, grid, unit_rate, split)
    employment = {c: r for c, r in unit_rate.items() if c not in split} | sq_rate
    people = {c: p for c, p in unit_people.items() if c not in split} | sq_people
    areas = {f["properties"][CODE_KEY]: sq_unit.get(f["properties"][CODE_KEY], f["properties"][CODE_KEY]) for f in areas_f}
    r = ranked(areas, employment, people, measures)
    names = {f["properties"][CODE_KEY]: f["properties"][NAME_KEY] for f in areas_f}
    data = zone_data(NATION, names, r, need="overall")
    return write_zones(out_dir, areas_f, data, CODE_KEY, NAME_KEY, lambda counts: meta(counts[NATION]))


def _grid_cache() -> Path:
    return cache_dir() / "pl/eurostat-grid-2021-pl.json"


def _read_grid_cache() -> dict[tuple[int, int], tuple[float, float]]:
    return {tuple(map(int, k.split(","))): tuple(v) for k, v in json.loads(_grid_cache().read_text()).items()}


def _write_grid_cache(grid: dict[tuple[int, int], tuple[float, float]]) -> None:
    dest = _grid_cache()
    if dest.exists():
        return
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps({f"{e},{n}": v for (e, n), v in grid.items()}))
