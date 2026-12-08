"""Norway's neighbourhood measure: median household income after tax per delområde, from
Statistics Norway (Statistisk sentralbyrå, SSB), table 06944 (2026-12-08).

Norway publishes no small-area deprivation index. The only national socio-economic figure that
is open below the municipality is this one: the income after tax of the middle household of
each *delområde* (a group of neighbouring basic statistical units, grunnkretser; about 1,100
households in the typical one, 1,547 in the country). Low income, education, overcrowding and
inequality stop at the kommune and the districts of the four largest cities.

**Decisions made by the lead session (2026-12-08), for the owner to check:**

- **One indicator, ``income``, and no ``overall``.** The figure is kroner, not a rank: it is
  ranked here into tenths among Norway's delområder, **10 the highest incomes**.
- **All households only** (``HusholdType=0000``, ``InntSkatt``). The table also splits households
  by type (living alone, couples with and without children, single parents). That is family
  status, a protected characteristic: the split is not read, not as a filter and not to
  standardise the figure.
- **The figure is not adjusted for household size**, so an area where many people live alone
  (city centres, student areas) ranks lower than it is. The help text says so.
- **Boundaries are dissolved from Kartverket's grunnkretser**: the grunnkretser sharing the first
  six digits of ``grunnkretsnummer`` (kommune 4 + delområde 2) are one delområde. SSB's code for
  it is those six digits and ``00``. Names are the SSB table's labels.
- Not used: SSB's dwelling-value model per grunnkrets (table 14737; a price, not income) and
  the new levekårssoner of Helsedirektoratet (a third of the population so far; several of its
  tables are split by immigration background).

Nothing in the figure measures race, ethnicity, immigration, religion, age, disability, family
status or language.

Licences: SSB, CC BY 4.0 (https://www.ssb.no/diverse/lisens: "Creative Commons Navngivelse 4.0
Internasjonal"); Kartverket's "Statistiske enheter grunnkretser", CC BY 4.0 (Geonorge metadata).
"""

from __future__ import annotations

import json
import shutil
import subprocess
from collections.abc import Iterator
from pathlib import Path

import requests

from ..sources import USER_AGENT, Source, cache_dir, fetch
from .index import INCOME_LEVELS, Indicator, deciles, index_meta, number, write_zones, zone_data

NATION = "no"
CODE_KEY = "delomrade"  # six digits: kommune 4 + delområde 2 ("030101")

SSB_TABLE = "06944"
SSB_URL = f"https://data.ssb.no/api/v0/no/table/{SSB_TABLE}"
SSB_LICENCE = "CC BY 4.0"
SSB_ATTRIBUTION = "Statistisk sentralbyrå (Statistics Norway), table 06944: income after tax of households, median, by delområde"
INCOME_KEY = "no/ssb-06944-income.json"
#: every region the table has (a "????????" wildcard is refused), all households, the latest year
SSB_QUERY = {
    "query": [
        {"code": "Region", "selection": {"filter": "all", "values": ["*"]}},
        {"code": "HusholdType", "selection": {"filter": "item", "values": ["0000"]}},
        {"code": "ContentsCode", "selection": {"filter": "item", "values": ["InntSkatt", "AntallHushold"]}},
        {"code": "Tid", "selection": {"filter": "top", "values": ["1"]}},
    ],
    "response": {"format": "json-stat2"},
}

GRUNNKRETSER = Source(
    key="no/Basisdata_0000_Norge_4258_Grunnkretser_GeoJSON.zip",
    url="https://nedlasting.geonorge.no/geonorge/Basisdata/Grunnkretser/GeoJSON/Basisdata_0000_Norge_4258_Grunnkretser_GeoJSON.zip",
    licence="CC BY 4.0",
    attribution="Kartverket, Statistiske enheter grunnkretser",
)
GRUNNKRETS_MEMBER = "Basisdata_0000_Norge_4258_Grunnkrets_GeoJSON.geojson"  # UTF-8 with a BOM; layer "Grunnkrets"
DELOMRADER_KEY = "no/delomrader.geojsonseq"

INDICATORS = [
    Indicator("income", "Household income", "Inntekt etter skatt, median (SSB 06944)", featured=True, chip="Income",
              scale=("Lowest incomes", "Highest incomes"), ends=("Anywhere", "Only the highest-income areas"),
              levels=tuple(INCOME_LEVELS),
              help="The income after tax of the middle household in the area, from Statistics Norway. It isn't "
                   "adjusted for household size, so areas where many people live alone, such as city centres and "
                   "student areas, rank lower than they are."),
]

COVERAGE_NOTE = ("The figures cover mainland Norway and its coastal islands, and stop at the border. Svalbard and "
                 "a few areas with very few households have no figure.")


def decile_note(year: str) -> str:
    return (f"Ranked among Norway's neighbourhoods (delområder, about 1,100 households each) by the income after tax "
            f"of the middle household{f' in {year}' if year else ''} (Statistics Norway): 1 is the lowest-income tenth, "
            f"10 the highest.")


def fetch_income(*, refresh: bool = False, session: requests.Session | None = None) -> Path:
    """SSB's answer for the latest year (JSON-stat 2, about 200 kB), from its keyless PxWebApi (a
    POST, so not a ``Source``), kept in one cache file."""
    dest = cache_dir() / INCOME_KEY
    if dest.exists() and dest.stat().st_size > 0 and not refresh:
        return dest
    s = session or requests.Session()
    r = s.post(SSB_URL, json=SSB_QUERY, headers={"User-Agent": USER_AGENT}, timeout=300)
    r.raise_for_status()
    stat = r.json()
    if stat.get("class") != "dataset" or "Region" not in stat.get("dimension", {}):
        raise RuntimeError(f"SSB table {SSB_TABLE}: not the answer expected")
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_name(dest.name + ".partial")
    tmp.write_text(json.dumps(stat), encoding="utf-8")
    tmp.replace(dest)
    return dest


def _index(category: dict) -> dict[str, int]:
    """A JSON-stat category's codes and their positions (the index is a map or a list)."""
    idx = category["index"]
    return dict(idx) if isinstance(idx, dict) else {code: i for i, code in enumerate(idx)}


def read_income(stat: dict) -> tuple[dict[str, str], dict[str, float], dict[str, int], str]:
    """Names, median income after tax (kroner) and households per delområde, keyed by its six
    digits, and the year. Only the all-households figure is read. The table's other regions (the
    country, counties, kommuner, city districts) and delområder without a figure (old codes, and
    areas with too few households) are left out."""
    dims = stat["id"]
    size = stat["size"]
    cats = {d: _index(stat["dimension"][d]["category"]) for d in dims}
    for d, only in (("HusholdType", "0000"),):
        if list(cats[d]) != [only]:
            raise ValueError(f"SSB {SSB_TABLE}: expected only {d}={only} (all households), got {sorted(cats[d])}")
    if len(cats["Tid"]) != 1:
        raise ValueError(f"SSB {SSB_TABLE}: expected one year, got {sorted(cats['Tid'])}")
    year = next(iter(cats["Tid"]))
    stride = {}
    step = 1
    for d, n in zip(reversed(dims), reversed(size)):
        stride[d] = step
        step *= n
    values = stat["value"]

    def at(region: int, content: str):
        i = region * stride["Region"] + cats["ContentsCode"][content] * stride["ContentsCode"]
        return values[i] if isinstance(values, list) else values.get(str(i))

    labels = stat["dimension"]["Region"]["category"].get("label", {})
    names: dict[str, str] = {}
    income: dict[str, float] = {}
    households: dict[str, int] = {}
    for code, pos in cats["Region"].items():
        if not (len(code) == 8 and code.isdigit() and code.endswith("00")):
            continue  # a delområde is kommune 4 + delområde 2 + "00"
        v = number(at(pos, "InntSkatt"))
        if v is None or v <= 0:
            continue
        key = code[:6]
        income[key] = v
        names[key] = str(labels.get(code) or "").strip() or key
        h = number(at(pos, "AntallHushold")) if "AntallHushold" in cats["ContentsCode"] else None
        if h is not None:
            households[key] = int(h)
    return names, income, households, year


def delomrader(*, refresh: bool = False) -> Path:
    """Delområder as WGS84 GeoJSON lines (property ``delomrade``), dissolved once with ogr2ogr from
    Kartverket's grunnkretser: those sharing the first six digits of their number are one area.
    Each grunnkrets is repaired first: a few outlines cross themselves, and the union of a group
    holding one of those comes back empty (four delområder in the 2026 file)."""
    dest = cache_dir() / DELOMRADER_KEY
    if dest.exists() and dest.stat().st_size > 0 and not refresh:
        return dest
    zipped = fetch(GRUNNKRETSER)
    if not shutil.which("ogr2ogr"):
        raise RuntimeError("ogr2ogr (GDAL) is needed to read the grunnkretser: brew install gdal")
    tmp = dest.with_name(dest.name + ".partial")
    tmp.unlink(missing_ok=True)
    sql = (f"SELECT substr(grunnkretsnummer, 1, 6) AS {CODE_KEY}, ST_Union(ST_MakeValid(geometry)) AS geometry "
           f"FROM Grunnkrets GROUP BY substr(grunnkretsnummer, 1, 6)")
    try:
        subprocess.run(["ogr2ogr", "-f", "GeoJSONSeq", str(tmp), f"/vsizip/{zipped}/{GRUNNKRETS_MEMBER}",
                        "-dialect", "SQLite", "-sql", sql, "-t_srs", "EPSG:4326", "-nlt", "PROMOTE_TO_MULTI",
                        "-lco", "COORDINATE_PRECISION=6"], check=True)
        tmp.replace(dest)
    finally:
        tmp.unlink(missing_ok=True)
    return dest


def delomrade_features() -> Iterator[dict]:
    with open(delomrader(), encoding="utf-8") as f:
        for line in f:
            line = line.strip().lstrip("\x1e")
            if not line:
                continue
            feature = json.loads(line)
            if not feature.get("geometry"):
                raise RuntimeError(f"delområde {feature['properties'].get(CODE_KEY)} has no outline: delete {DELOMRADER_KEY} and rebuild")
            yield feature


def income_meta(zones: int, year: str = "") -> dict:
    return index_meta(
        nations={NATION: ("Norway", zones)}, indicators=INDICATORS, decile_note=decile_note(year), coverage_note=COVERAGE_NOTE,
        sources=[{"name": SSB_ATTRIBUTION + (f", {year}" if year else ""), "licence": SSB_LICENCE,
                  "url": "https://www.ssb.no/statbank/table/06944"},
                 {"name": GRUNNKRETSER.attribution + " (joined into delområder by homearea.info)", "licence": GRUNNKRETSER.licence,
                  "url": "https://kartkatalog.geonorge.no/metadata/statistiske-enheter-grunnkretser/51d279f8-e2be-4f5e-9f72-1a53f7535ec1"}])


def build_zones(out_dir: Path) -> dict:
    """Write ``zones.pmtiles`` and ``zones-meta.json`` for Norway."""
    names, income, _households, year = read_income(json.loads(fetch_income().read_text(encoding="utf-8")))
    data = zone_data(NATION, names, {"income": deciles(income)}, need="income")
    return write_zones(out_dir, delomrade_features(), data, CODE_KEY, None, lambda counts: income_meta(counts[NATION], year))
