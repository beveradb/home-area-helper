"""Estonia's neighbourhood measure: homearea.info's own index of hardship for the country's
settlement units (villages, small towns, towns) and, in the towns that have them, their
sub-districts (Tallinn's 84 asumid, Tartu's 33, Pärnu's, Narva's...), made from the 2021 census
(2026-12-09). It is our index: never call it an official one.

**Why our own.** Estonia publishes no deprivation index, and no census table about work,
education or income below the municipality, except for Tallinn's eight city districts and the
towns the census lists as settlement units of their own (Keila, Kehra, Paldiski, Jõhvi...). The
one finer socio-economic figure is on Eurostat's 1 km census grid (Census 2021, from Statistics
Estonia's register-based census): the number of people **employed** in each square, beside the
number aged 15 to 64. (Statistics Estonia's own grid is population by sex and age only;
``docs/research/2026-12-08-countries/ee.md`` lists what else was looked for.) So the index has
two halves, as the research proposed:

1. **Employment, area by area** (``employment``): the people employed per person aged 15 to 64
   (``EMP / Y_1564``) on the 1 km grid, shared out among the areas each square touches by where
   its homes are. Each square's counts go to the areas in proportion to the addresses of the
   national address register (ADS) in each, every flat counted (``ee-addresses.csv``, its
   ``UNITS``): a square half town and half forest gives the town nearly all its people. An area
   needs ``MIN_WORKING_AGE`` people of 15 to 64; the smaller villages of a municipality are pooled
   and share one rate (and when even the pool is too small, the municipality's).
2. **Its census unit's figures** (``education`` and the rest of ``overall``): from Statistics
   Estonia's census tables by place of residence (the 79 municipalities, Tallinn's 8 districts,
   Kohtla-Järve's 5, and about 20 towns given on their own, each with the rest of its municipality
   beside it): the unemployment rate of people aged 15 to 64 (``RL21132``), and of people aged 25
   to 64 the share with basic education or less and the share with higher education
   (``RL21302``; age 25 to 64 so that students and pensioners don't set the figure).

``overall`` is the two halves averaged with equal weights: the area's employment rate, and its
census unit's three measures (each standardised and averaged, ``index.combine``). Every area is
then ranked into tenths of Estonia's people aged 15 to 64 (``people_deciles``: each tenth holds a
tenth of the people, not of the areas), **10 the least hardship**. ``education`` is the two
education shares alone (one value per census unit); ``employment`` the grid rate alone.

**Left out on purpose.** The grid's age, sex, country of birth and moving columns; every census
table about ethnic nationality, mother tongue, citizenship, religion, disability (long-term
illness), household or family. The main-source-of-subsistence table (``RL21142``) was looked at
and not used: its "benefits" include students' allowances, so it marks Tartu, a university town.

**What it can't do.** The grid's squares are 1 km across: inside Tallinn and Tartu an asum of a
square kilometre or two shares squares with its neighbours, so neighbouring asumid come out
alike. The census half has one value per municipality or district: Tartu (97,000 people), Pärnu
and Narva are one unit each. The grid's small counts are perturbed for confidentiality by
Eurostat, which is why the smallest villages are pooled.

**Areas.** Statistics Estonia's settlement units of 2021 (``SA_ASULAD_2021``: 4,712, joined on
``AKOOD``). A settlement unit that the Land and Spatial Development Board's map of "unofficial
areas" (``mitteametlikud_piirkonnad``) divides completely into asumid (or else into unofficial
city districts) is replaced by those: Tallinn's eight districts by its 84 asumid, Tartu by 33,
Pärnu, Narva, Viljandi, Rakvere, Elva, Võru and a few more by theirs (``split_towns``).

Licences: Eurostat's grid "© European Union 2026" (re-use allowed with the source named, and
changes stated: this ranks and combines it); Statistics Estonia's tables and boundaries CC BY-SA
4.0 (share-alike: what we derive from them is shared alike); the Land Board's unofficial areas
and the address register, its open data licence (credit the Land and Spatial Development Board).
"""

from __future__ import annotations

import csv
import io
import json
import re
import zipfile
from collections import defaultdict
from collections.abc import Iterable, Iterator
from pathlib import Path

import requests

from ..sources import USER_AGENT, Source, cache_dir, fetch
from .index import Indicator, combine, geojson_features, index_meta, write_zones, zone_data

NATION = "ee"
CODE_KEY = "code"
NAME_KEY = "name"
#: people aged 15 to 64 an area needs for an employment rate of its own
MIN_WORKING_AGE = 100
#: an unofficial area set must cover this share of its settlement unit to replace it
COVER = 0.95

GRID = Source(
    key="eu/Eurostat_Census-GRID_2021_V3.zip",
    url="https://gisco-services.ec.europa.eu/census/2021/Eurostat_Census-GRID_2021_V3.zip",
    licence="© European Union 2026 (re-use with the source named; changes stated)",
    attribution="Eurostat, Census 2021 population grid (1 km), V3",
)
GRID_MEMBER = "ESTAT_Census_2021_V3.csv"
SETTLEMENTS = Source(
    key="ee/SA_ASULAD_2021.zip",
    url="https://www.stat.ee/sites/default/files/2023-04/SA_ASULAD_2021.zip",
    licence="CC BY-SA 4.0",
    attribution="Statistics Estonia, settlement units of the 2021 census",
)
UNOFFICIAL = Source(
    key="ee/mitteametlikud_piirkonnad.shp.zip",
    url="https://aks.geoportaal.ee/aks-open-api/public/ruumiandmed/mitteametlikud_piirkonnad.shp.zip",
    licence="Maa- ja Ruumiamet open data licence (credit the Land and Spatial Development Board)",
    attribution="Maa- ja Ruumiamet (Land and Spatial Development Board), unofficial areas",
)
STAT_API = "https://andmed.stat.ee/api/v1/en/stat/rahvaloendus/rel2021"
STAT_PAGE = "https://andmed.stat.ee/en/stat/rahvaloendus__rel2021"
STAT_LICENCE = "CC BY-SA 4.0"
#: (cache key, table path, query): the census tables read, as Statistics Estonia's PxWeb API
#: answers a POST (JSON-stat 2), each one file in the cache
TABLES = {
    "activity": ("ee/rl21132-activity.json", "rahvastiku-majanduslik-aktiivsus/majanduslik-aktiivsus-elatusallikad/RL21132.px", {
        "query": [
            {"code": "Elukoht", "selection": {"filter": "all", "values": ["*"]}},
            {"code": "Sugu", "selection": {"filter": "item", "values": ["1"]}},  # males and females
            {"code": "Vanuserühm", "selection": {"filter": "item", "values": ["3", "4", "5"]}},  # 15-29, 30-49, 50-64
            {"code": "Tööhõiveseisund", "selection": {"filter": "item", "values": ["2", "4"]}},  # active, unemployed
        ],
        "response": {"format": "json-stat2"},
    }),
    "education": ("ee/rl21302-education.json", "haridus/RL21302.px", {
        "query": [
            {"code": "Elukoht", "selection": {"filter": "all", "values": ["*"]}},
            {"code": "Sugu", "selection": {"filter": "item", "values": ["0"]}},  # males and females
            # 25-29 ... 60-64
            {"code": "Vanuserühm", "selection": {"filter": "item", "values": ["4", "5", "6", "7", "8", "9", "10", "11"]}},
            # total, basic or less, higher, unknown
            {"code": "Haridustase", "selection": {"filter": "item", "values": ["1", "2", "11", "16"]}},
        ],
        "response": {"format": "json-stat2"},
    }),
}

UNDERSTAND = "Use it to understand an area, not to rule people out."
INDICATORS = [
    Indicator("overall", "Hardship", "homearea.info's own index from the 2021 census (Eurostat grid; Statistics Estonia)",
              featured=True, chip="Hardship",
              help="Half from how many people of working age have a job in the area itself (the 2021 census on a 1 km "
                   "grid), half from its municipality's or Tallinn district's census figures for unemployment and "
                   "education. It is our own index, not an official one. Inside Tallinn and Tartu, neighbouring asumid "
                   "share grid squares, so they come out alike."),
    Indicator("employment", "Employment", "People employed per person aged 15 to 64 (Eurostat census grid, 2021)",
              help="People in work for every person aged 15 to 64 living in the area, from the 2021 census on a 1 km "
                   "grid, shared among areas by where their homes are. The smallest villages share one figure with "
                   "the other small villages of their municipality."),
    Indicator("education", "Education & skills", "Education of people aged 25 to 64 (Statistics Estonia, census 2021)",
              help="How many people aged 25 to 64 have higher education, and how few have basic education or less, "
                   "from the 2021 census. One value per municipality, or per district in Tallinn, so it can't tell "
                   "the parts of Tartu, Pärnu or Narva apart."),
]
DECILE_NOTE = ("Ranked among Estonia's villages, towns and town districts on homearea.info's own index from the 2021 census, "
               "in tenths of the country's people: 1 is the tenth of people in the areas with the most hardship, 10 the least.")
COVERAGE_NOTE = ("Every settlement unit in Estonia, with Tallinn, Tartu and a few other towns divided into their asumid. "
                 "The figures stop at the border.")


# ---- the grid -----------------------------------------------------------------------------------
_CELL = re.compile(r"^CRS3035RES1000mN(\d+)E(\d+)$")


def cell_key(grd_id: str) -> tuple[int, int] | None:
    """``CRS3035RES1000mN4285000E5160000`` -> (5160, 4285): the square's lower-left corner in km
    (EPSG:3035 easting, northing)."""
    m = _CELL.match(grd_id or "")
    return (int(m.group(2)) // 1000, int(m.group(1)) // 1000) if m else None


def read_grid(rows: Iterable[dict], country: str = "EE") -> dict[tuple[int, int], tuple[float, float]]:
    """``{square: (employed, aged 15 to 64)}`` for a country's squares with people (Estonia's
    unless ``country`` says; the grid's negative codes, -8888 confidential and -9999 not
    available, are left out). Poland's index reads it too (``zones/pl.py``)."""
    out: dict[tuple[int, int], tuple[float, float]] = {}
    for r in rows:
        if country not in (r.get("CNTR_ID") or "").split("-"):
            continue
        key = cell_key(r.get("GRD_ID", ""))
        try:
            emp, work = float(r["EMP"]), float(r["Y_1564"])
        except (KeyError, TypeError, ValueError):
            continue
        if key is None or emp < 0 or work <= 0:
            continue
        out[key] = (emp, work)
    if not out:
        raise RuntimeError(f"the Eurostat grid has no squares for {country}")
    return out


def grid_rows(path: Path) -> Iterator[dict]:
    with zipfile.ZipFile(path) as z:
        member = next(n for n in z.namelist() if n.endswith(GRID_MEMBER))
        with z.open(member) as f:
            yield from csv.DictReader(io.TextIOWrapper(f, encoding="utf-8-sig", newline=""))


def grid_estonia() -> dict[tuple[int, int], tuple[float, float]]:
    """The Estonian squares, read once from the European file (566 MB zipped) into a small cache file."""
    dest = cache_dir() / "ee/eurostat-grid-2021-ee.json"
    if dest.exists() and dest.stat().st_size > 0:
        return {tuple(map(int, k.split(","))): tuple(v) for k, v in json.loads(dest.read_text()).items()}
    got = read_grid(grid_rows(fetch(GRID)))
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps({f"{e},{n}": v for (e, n), v in got.items()}))
    return got


# ---- the census tables ----------------------------------------------------------------------------
def fetch_table(name: str, *, refresh: bool = False) -> Path:
    """One census table (JSON-stat 2) from Statistics Estonia's keyless PxWeb API: a POST, so not
    a ``Source``; kept in one cache file."""
    key, table, query = TABLES[name]
    dest = cache_dir() / key
    if dest.exists() and dest.stat().st_size > 0 and not refresh:
        return dest
    r = requests.post(f"{STAT_API}/{table}", json=query, headers={"User-Agent": USER_AGENT}, timeout=300)
    r.raise_for_status()
    stat = r.json()
    if stat.get("class") != "dataset" or "Elukoht" not in stat.get("id", []):
        raise RuntimeError(f"Statistics Estonia {table}: not the answer expected")
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_name(dest.name + ".partial")
    tmp.write_text(json.dumps(stat), encoding="utf-8")
    tmp.replace(dest)
    return dest


def _index(category: dict) -> list[str]:
    idx = category["index"]
    return sorted(idx, key=idx.get) if isinstance(idx, dict) else list(idx)


def cube(stat: dict) -> tuple[list[str], dict[str, str], Iterator[tuple[dict[str, str], float | None]]]:
    """A JSON-stat 2 answer as (places in order, place names, ``({dimension: code}, value)`` per cell)."""
    dims, size = stat["id"], stat["size"]
    codes = {d: _index(stat["dimension"][d]["category"]) for d in dims}
    names = stat["dimension"]["Elukoht"]["category"].get("label", {})

    def cells():
        for i, v in enumerate(stat["value"]):
            at, rest = {}, i
            for d, n in zip(reversed(dims), reversed(size), strict=True):
                at[d] = codes[d][rest % n]
                rest //= n
            yield at, (None if v is None else float(v))

    return codes["Elukoht"], names, cells()


def read_activity(stat: dict) -> dict[str, float]:
    """The unemployment rate (unemployed of the economically active, aged 15 to 64) per place."""
    _, _, cells = cube(stat)
    active, unemployed = defaultdict(float), defaultdict(float)
    for at, v in cells:
        if v is None:
            continue
        (active if at["Tööhõiveseisund"] == "2" else unemployed)[at["Elukoht"]] += v
    return {p: unemployed[p] / a for p, a in active.items() if a >= 50}


def read_education(stat: dict) -> tuple[dict[str, float], dict[str, float]]:
    """Of people aged 25 to 64 whose education is known, the share with basic education or less
    and the share with higher education, per place."""
    _, _, cells = cube(stat)
    tot = defaultdict(lambda: defaultdict(float))
    for at, v in cells:
        if v is not None:
            tot[at["Elukoht"]][at["Haridustase"]] += v
    basic, higher = {}, {}
    for p, t in tot.items():
        known = t["1"] - t["16"]
        if known >= 50:
            basic[p], higher[p] = t["2"] / known, t["11"] / known
    return basic, higher


def census_units(places: list[str], names: dict[str, str]) -> tuple[dict[str, str], dict[str, str], dict[str, str]]:
    """How the census's places map to settlement units and municipalities. Its codes are county
    (4), municipality (4), settlement unit (4) and a kind (2): ``003707840176L6`` is Haabersti, a
    district (settlement unit 0176) of Tallinn (0784). Returns ``(by settlement unit code, by
    municipality code, the rest of a municipality given apart from its towns)``: Anija's
    "excl. Kehra" row follows Anija (``00370141000001``) and its town Kehra (``…2928M5``)."""
    towns, munis, rest = {}, {}, {}
    current = None
    for p in places:
        if len(p) == 14 and p[:4].isdigit() and p[4:8].isdigit() and p[4:8] != "0000":
            muni, settl = p[4:8], p[8:12]
            if settl == "0000":
                munis[muni], current = p, muni
            elif current == muni or p.endswith(("5", "6")):
                towns[settl] = p
        elif p.isdigit() and current and "excl." in names.get(p, ""):
            rest[current] = p
    return towns, munis, rest


def unit_for(akood: str, okood: str, towns: dict[str, str], munis: dict[str, str], rest: dict[str, str]) -> str | None:
    """The census place a settlement unit's figures come from: itself (a town or district the
    census gives), else the rest of its municipality, else the municipality."""
    return towns.get(akood) or rest.get(okood) or munis.get(okood)


# ---- the areas ----------------------------------------------------------------------------------
def split_towns(units: list[dict], parts: list[dict]) -> list[dict]:
    """Settlement units, with each one that the unofficial areas cover whole replaced by them
    (asumid where they cover it, else city districts), each clipped to it. Features in WGS84 with
    ``code``, ``name``, ``akood`` (its settlement unit) and ``okood`` (its municipality)."""
    from shapely import STRtree, unary_union
    from shapely.geometry import mapping, shape

    by_kind: dict[str, list] = defaultdict(list)
    for f in parts:
        p = f["properties"]
        by_kind[p.get("liik_nimi") or ""].append((shape(f["geometry"]), p))
    trees = {k: (STRtree([g for g, _ in v]), v) for k, v in by_kind.items()}
    out = []
    for u in units:
        p = u["properties"]
        geom = shape(u["geometry"])
        replaced = None
        for kind in ("mitteametlik asum", "mitteametlik linnaosa"):
            if kind not in trees:
                continue
            tree, items = trees[kind]
            inside = [items[i] for i in tree.query(geom) if geom.contains(items[i][0].representative_point())]
            if len(inside) < 2:
                continue
            union = unary_union([g for g, _ in inside])
            covered = union.intersection(geom).area
            if covered >= COVER * geom.area and sum(g.area for g, _ in inside) <= 1.02 * union.area:
                replaced = inside
                break
        if replaced is None:
            out.append({"type": "Feature", "geometry": u["geometry"],
                        "properties": {CODE_KEY: p["AKOOD"], NAME_KEY: p["ANIMI"], "akood": p["AKOOD"], "okood": p["OKOOD"]}})
            continue
        for g, q in replaced:
            clipped = g.intersection(geom)
            if clipped.is_empty:
                continue
            out.append({"type": "Feature", "geometry": mapping(clipped),
                        "properties": {CODE_KEY: f"{p['AKOOD']}-{q['tunnus']}", NAME_KEY: q["nimi"],
                                       "akood": p["AKOOD"], "okood": p["OKOOD"]}})
    return out


def areas() -> list[dict]:
    units = list(geojson_features(fetch(SETTLEMENTS), select=("AKOOD", "ANIMI", "OKOOD")))
    parts = list(geojson_features(fetch(UNOFFICIAL), select=("tunnus", "nimi", "liik_nimi"),
                                  where="liik_nimi IN ('mitteametlik asum', 'mitteametlik linnaosa')"))
    return split_towns(units, parts)


# ---- the grid shared among the areas --------------------------------------------------------------
def homes_by_cell_and_area(points: Iterable[tuple[float, float, float]], features: list[dict]) -> dict[tuple[int, int], dict[str, float]]:
    """``{square: {area: homes}}`` from address points ``(lon, lat, homes)``."""
    import numpy as np
    from pyproj import Transformer
    from shapely import STRtree, points as make_points
    from shapely.geometry import shape

    pts = list(points)
    if not pts:
        return {}
    lons, lats, weights = (np.array(c, dtype=float) for c in zip(*pts, strict=True))
    xs, ys = Transformer.from_crs("EPSG:4326", "EPSG:3035", always_xy=True).transform(lons, lats)
    geoms = [shape(f["geometry"]) for f in features]
    codes = [f["properties"][CODE_KEY] for f in features]
    tree = STRtree(geoms)
    pi, gi = tree.query(make_points(lons, lats), predicate="intersects")
    area_of = np.full(len(pts), -1)
    area_of[pi] = gi  # a point on a shared edge: the last area wins
    out: dict[tuple[int, int], dict[str, float]] = defaultdict(lambda: defaultdict(float))
    for i in np.nonzero(area_of >= 0)[0]:
        out[(int(xs[i] // 1000), int(ys[i] // 1000))][codes[area_of[i]]] += weights[i]
    return out


def employment_by_area(grid: dict[tuple[int, int], tuple[float, float]], homes: dict[tuple[int, int], dict[str, float]],
                       features: list[dict]) -> tuple[dict[str, float], dict[str, float]]:
    """Each area's employment rate and its people aged 15 to 64: every square's employed and
    working-age people shared among the areas by their homes in it; an area with fewer than
    ``MIN_WORKING_AGE`` takes the pooled rate of its municipality's small areas, or failing that
    its municipality's."""
    emp, work = defaultdict(float), defaultdict(float)
    for cell, (e, w) in grid.items():
        split = homes.get(cell)
        if not split:
            continue
        total = sum(split.values())
        for code, h in split.items():
            emp[code] += e * h / total
            work[code] += w * h / total
    muni = {f["properties"][CODE_KEY]: f["properties"]["okood"] for f in features}
    rate = {c: emp[c] / work[c] for c in work if work[c] >= MIN_WORKING_AGE}
    pool_e, pool_w, all_e, all_w = defaultdict(float), defaultdict(float), defaultdict(float), defaultdict(float)
    for c, w in work.items():
        m = muni.get(c)
        all_e[m] += emp[c]
        all_w[m] += w
        if c not in rate:
            pool_e[m] += emp[c]
            pool_w[m] += w
    for c, w in work.items():
        if c in rate or w <= 0:
            continue
        m = muni.get(c)
        if pool_w[m] >= MIN_WORKING_AGE:
            rate[c] = pool_e[m] / pool_w[m]
        elif all_w[m] >= MIN_WORKING_AGE:
            rate[c] = all_e[m] / all_w[m]
    return rate, dict(work)


def people_deciles(values: dict[str, float], people: dict[str, float]) -> dict[str, int]:
    """Tenths of Estonia's **people** (aged 15 to 64), not of its areas: the areas in order, each
    in the tenth where the people before it end, 10 the highest values. Ranked by areas, the four
    thousand villages would fill the tenths and every asum of Tallinn (a third of the country)
    would land in the top two; ranked by people, each tenth holds a tenth of the people, as an
    index of equal-sized areas does."""
    order = sorted(values, key=values.__getitem__)
    total = sum(max(0.0, people.get(c, 0.0)) for c in order) or 1.0
    out: dict[str, int] = {}
    before = 0.0
    for c in order:
        w = max(0.0, people.get(c, 0.0))
        out[c] = min(10, int((before + w / 2) / total * 10) + 1)
        before += w
    return out


# ---- the index ------------------------------------------------------------------------------------
def ranked(features: list[dict], employment: dict[str, float], people: dict[str, float], unemployment: dict[str, float],
           basic: dict[str, float], higher: dict[str, float], towns: dict[str, str], munis: dict[str, str],
           rest: dict[str, str]) -> dict[str, dict[str, int]]:
    unit = {}
    for f in features:
        p = f["properties"]
        u = unit_for(p["akood"], p["okood"], towns, munis, rest)
        if u is not None:
            unit[p[CODE_KEY]] = u
    census = combine([(unemployment, False), (basic, False), (higher, True)], at_least=3)
    education = combine([(basic, False), (higher, True)], at_least=2)
    by_area = {c: census[u] for c, u in unit.items() if u in census}
    overall = combine([(employment, True), (by_area, True)], at_least=2)
    return {
        "overall": people_deciles(overall, people),
        "employment": people_deciles(employment, people),
        "education": people_deciles({c: education[u] for c, u in unit.items() if u in education}, people),
    }


def meta(zones: int) -> dict:
    sources = [
        {"name": GRID.attribution, "licence": GRID.licence, "url": "https://ec.europa.eu/eurostat/web/gisco/geodata/population-distribution/population-grids"},
        {"name": "Statistics Estonia, Population and Housing Census 2021 (RL21132, RL21302); settlement units", "licence": STAT_LICENCE,
         "url": STAT_PAGE},
        {"name": UNOFFICIAL.attribution, "licence": UNOFFICIAL.licence, "url": "https://geoportaal.maaruum.ee"},
    ]
    return index_meta(nations={NATION: ("Estonia", zones)}, indicators=INDICATORS, decile_note=DECILE_NOTE,
                      coverage_note=COVERAGE_NOTE, sources=sources)


def build_zones(out_dir: Path, homes: Iterable[tuple[float, float, float]]) -> dict:
    """``homes``: the address register's points as ``(lon, lat, homes at that address)``."""
    features = areas()
    grid = grid_estonia()
    employment, people = employment_by_area(grid, homes_by_cell_and_area(homes, features), features)
    places, names, _ = cube(json.loads(fetch_table("activity").read_text()))
    unemployment = read_activity(json.loads(fetch_table("activity").read_text()))
    basic, higher = read_education(json.loads(fetch_table("education").read_text()))
    towns, munis, rest = census_units(places, names)
    r = ranked(features, employment, people, unemployment, basic, higher, towns, munis, rest)
    data = zone_data(NATION, {f["properties"][CODE_KEY]: f["properties"][NAME_KEY] for f in features}, r, need="overall")
    return write_zones(out_dir, features, data, CODE_KEY, NAME_KEY, lambda counts: meta(counts[NATION]))
