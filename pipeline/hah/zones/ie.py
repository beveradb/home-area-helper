"""Ireland's neighbourhood measure: the Pobal HP Deprivation Index 2022 for the 18,919 Small Areas
of Census 2022, with education and employment from the Central Statistics Office's Small Area
Population Statistics (SAPS; CC BY 4.0) beside it.

**Overall ("Deprivation")**: the Pobal HP Deprivation Index 2022 (Pobal; Trutz Haase and Jonathan
Pratschke), its relative score per Small Area (``pobal_hp_index_2022``: mean 0, -56.1 to 29.4;
higher is more affluent), ranked among Ireland's Small Areas into tenths, 10 the most affluent
(``index.deciles``, as other published scores are). Andrew, 2026-12-08: use the published index;
what goes into it is the publisher's call. It replaces homearea.info's own economic-hardship
index, used overnight on 2026-12-08 (Spearman 0.916 with Pobal's score).

**Its ingredients** (Pobal's 2022 briefing, table 1): ten Census measures in three dimensions
(demographic vitality, social class composition, labour market situation): age dependency,
population change, low and high education, professional and managerial, persons per room, lone
parents, low-skilled, male and female unemployment. Age dependency (age) and lone parents
(family status) are protected characteristics, so the filter carries a short caution
(``CAUTION``, ``Indicator.caution``) shown while it is in use.

**Where it comes from, and its terms** (checked 2026-12-08). Pobal publishes the Small Area
scores only in its own public ArcGIS layer (item ``9e0e876cb65d420b91ef60aa07669e33``, owner
PobalMaps, ``PobalHPDeprivationIndexSmallArea2022/FeatureServer/84``; no token), read through
its open-data hub's CSV export (``POBAL``). The item states no licence (``licenseInfo`` is empty).
Pobal's Electoral Division files of the same index are CC BY 4.0 (data.gov.ie, and the hub's ED
item); a 2024 bulletin quoting Pobal's launch says the Small Area data is "on license with
authors". Used, credited to Pobal with the authors named, as a publicly served file
(``docs/DATA-SOURCES.md``, Ireland): Andrew to confirm.

**The other indicators**, from SAPS (``MEASURES``; "not stated" is left out of every
denominator; a rate needs ``MIN_DENOMINATOR``):

- ``education``: adults whose education stopped at lower secondary or before, and adults
  without an ordinary degree or higher (theme 10), standardised and averaged;
- ``employment``: unemployed or looking for a first job, of the labour force (theme 8).

Nothing in SAPS about age, marital status, families, migration, ethnicity, religion, the Irish
language, disability or health is read for them.

**Boundaries.** Tailte Éireann's "CSO Small Areas - National Statistical Boundaries - 2022 -
Generalised 20m" (CC BY 4.0), GeoJSON in Irish Transverse Mercator (EPSG:2157), turned into
WGS84 by ``ogr2ogr``. ``SA_PUB2022`` is the join key and equals SAPS's ``GEOGID`` and Pobal's
``small_area_id`` for all 18,919. Ids are text: 2,082 have a suffix or are a joined pair
("017002003/01"). Small Areas have no names; each takes its Electoral Division's ("Arran Quay
B"), so several areas share a name.
"""

from __future__ import annotations

import csv
import re
from collections.abc import Callable, Iterable, Iterator
from pathlib import Path

from ..sources import Source, cache_dir, fetch
from .index import HARDSHIP_LEVELS, Indicator, combine, deciles, geojson_features, index_meta, number, spearman, write_zones, zone_data

NATION = "ie"
CODE_KEY = "SA_PUB2022"
NAME_KEY = "ED_ENGLISH"  # upper case in the file: "DÚN LAOGHAIRE-EAST CENTRAL"
SMALL_AREAS = 18_919  # Census 2022

SAPS = Source(
    key="ie/SAPS_2022_Small_Area_UR_171024.csv",
    url="https://www.cso.ie/en/media/csoie/census/census2022/SAPS_2022_Small_Area_UR_171024.csv",
    licence="CC BY 4.0",
    attribution="Central Statistics Office, Census 2022 Small Area Population Statistics",
)
POBAL_ITEM = "9e0e876cb65d420b91ef60aa07669e33"
POBAL = Source(
    key="ie/pobal-hp-2022-small-areas.csv",
    url=f"https://datadownload-pobal.hub.arcgis.com/api/download/v1/items/{POBAL_ITEM}/csv?layers=84",
    licence="none stated (Pobal's public ArcGIS layer; its Electoral Division files are CC BY 4.0)",
    attribution="Pobal HP Deprivation Index 2022 (Small Areas), Trutz Haase and Jonathan Pratschke, for Pobal",
)
POBAL_PAGE = "https://www.pobal.ie/pobal-hp-deprivation-index/"
BOUNDARIES = Source(
    key="ie/small-areas-2022-generalised-20m.geojson",
    url="https://data-osi.opendata.arcgis.com/api/download/v1/items/9472cff586d74f2ba3c240d4344c5720/geojson?layers=0",
    licence="CC BY 4.0",
    attribution="Tailte Éireann, CSO Small Areas: National Statistical Boundaries 2022 (generalised 20m)",
)

MIN_DENOMINATOR = 20

_UNEMPLOYED = ("T8_1_LFFJT", "T8_1_STUT", "T8_1_LTUT")  # looking for a first job, short-term, long-term
_DEGREE = ("T10_4_ODNDT", "T10_4_HDPQT", "T10_4_PDT", "T10_4_DT")  # ordinary degree and up


def _sum(row: dict, cols: Iterable[str]) -> float:
    return sum(number(row.get(c)) or 0.0 for c in cols)


def _answered_education(row: dict) -> float:
    return _sum(row, ["T10_4_TT"]) - _sum(row, ["T10_4_NST"])


#: name -> (numerator, denominator) from one SAPS row; every rate rises with hardship. Only the
#: columns named here are read.
MEASURES: dict[str, tuple[Callable[[dict], float], Callable[[dict], float]]] = {
    "unemployment": (lambda r: _sum(r, _UNEMPLOYED), lambda r: _sum(r, ("T8_1_WT", *_UNEMPLOYED))),
    "little_schooling": (lambda r: _sum(r, ("T10_4_NFT", "T10_4_PT", "T10_4_LST")), _answered_education),
    "no_degree": (lambda r: _answered_education(r) - _sum(r, _DEGREE), _answered_education),
}
EDUCATION = ("little_schooling", "no_degree")
EMPLOYMENT = ("unemployment",)

CAUTION = ("This score counts lone parents and the share of children and older people among its measures. Use it to "
           "understand an area, not to rule people out.")
INDICATORS = [
    Indicator("overall", "Deprivation", "Pobal HP Deprivation Index 2022", featured=True, chip="Deprivation",
              scale=("Most disadvantaged", "Most affluent"), ends=("Anywhere", "Only the most affluent areas"),
              levels=tuple(HARDSHIP_LEVELS), caution=CAUTION,
              help="The Pobal HP Deprivation Index 2022, Ireland's best-known measure of affluence and disadvantage: "
                   "one score from ten Census 2022 measures such as education, social class, unemployment, lone "
                   "parents, the age of the people and crowding. Each neighbourhood is compared with the rest of Ireland."),
    Indicator("education", "Education", "Education (Census 2022)", featured=True, scale=("Lowest", "Highest"),
              help="How many adults left school at 15 or 16 or earlier, and how many have a degree. From the Central "
                   "Statistics Office's Census 2022."),
    Indicator("employment", "Employment", "Unemployment (Census 2022)", featured=True,
              scale=("Most unemployment", "Least unemployment"),
              help="How many of the people who work or want to work were unemployed at the time of Census 2022. "
                   "From the Central Statistics Office."),
]

DECILE_NOTE = ("Ranked among Ireland's neighbourhoods (the census's Small Areas, about 270 people each): for "
               "deprivation, 1 is the most disadvantaged tenth on the Pobal HP index and 10 the most affluent.")
COVERAGE_NOTE = ("These measures cover the Republic of Ireland only. Northern Ireland has its own map on this site and "
                 "no figures here, so places north of the border are left out when you use them.")


def read_saps(path: Path) -> Iterator[dict]:
    """The Small Area rows of the SAPS file (its last row is the national total: left out)."""
    with open(path, encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            code = (row.get("GEOGID") or "").strip()
            if code and code[0].isdigit():
                yield {**row, "GEOGID": code}


def read_pobal(path: Path) -> dict[str, float]:
    """Pobal's relative index score per Small Area code (higher is more affluent)."""
    with open(path, encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        if not {"small_area_id", "pobal_hp_index_2022"} <= set(reader.fieldnames or []):
            raise RuntimeError(f"{path}: no small_area_id or pobal_hp_index_2022 column")
        return {code: v for r in reader if (code := (r["small_area_id"] or "").strip())
                and (v := number(r["pobal_hp_index_2022"])) is not None}


def rates(rows: Iterable[dict]) -> dict[str, dict[str, float]]:
    """``rates[measure][code]``: each of ``MEASURES`` for the areas with enough people to say."""
    out: dict[str, dict[str, float]] = {m: {} for m in MEASURES}
    for row in rows:
        for m, (num, den) in MEASURES.items():
            d = den(row)
            if d >= MIN_DENOMINATOR:
                out[m][row["GEOGID"]] = min(1.0, max(0.0, num(row) / d))
    return out


def scores(r: dict[str, dict[str, float]]) -> dict[str, dict[str, float]]:
    """Per Census indicator, a score per area where **higher is better off**."""
    lower = lambda names: combine([(r[m], False) for m in names], at_least=len(names))  # noqa: E731
    return {"education": lower(EDUCATION), "employment": lower(EMPLOYMENT)}


def rank(rows: Iterable[dict], pobal: dict[str, float]) -> dict[str, dict[str, int]]:
    """Deciles per indicator (``ranked[indicator][code]``, 10 = best-off): Pobal's score and the SAPS rates."""
    return {"overall": deciles(pobal), **{ind: deciles(s) for ind, s in scores(rates(rows)).items()}}


def correlations() -> dict[str, tuple[float, int]]:
    """Pobal's score against the SAPS indicators (the validation in ``docs/DATA-SOURCES.md``)."""
    pobal = read_pobal(fetch(POBAL))
    return {ind: spearman(pobal, s) for ind, s in scores(rates(read_saps(fetch(SAPS)))).items()}


_SMALL_WORDS = {"and", "of", "the", "on", "in", "upon", "le", "na", "an", "de"}


def place_name(text: str) -> str:
    """An Electoral Division's name as written in a sentence: "DÚN LAOGHAIRE-EAST CENTRAL" ->
    "Dún Laoghaire-East Central", "ST. MARY'S" -> "St. Mary's", "CARRICK-ON-SUIR" -> "Carrick-on-Suir"."""
    words = []
    for i, w in enumerate(text.strip().lower().split()):
        if i and w in _SMALL_WORDS:
            words.append(w)
            continue
        w = re.sub(r"(^|[-/(.])(\w)", lambda m: m.group(1) + m.group(2).upper(), w)
        w = re.sub(r"\bO'(\w)", lambda m: "O'" + m.group(1).upper(), w)
        w = re.sub(r"\bMc(\w)", lambda m: "Mc" + m.group(1).upper(), w)
        words.append(re.sub(r"-(On|Upon|In|Le|Na)-", lambda m: m.group(0).lower(), w))
    return " ".join(words)


def boundary_features() -> Iterator[dict]:
    """The Small Area polygons in WGS84 with their id, Electoral Division and county, made once
    into GeoJSON lines beside the download."""
    return geojson_features(fetch(BOUNDARIES), select=(CODE_KEY, NAME_KEY, "COUNTY_ENGLISH"),
                            cache=cache_dir() / "ie/small-areas-2022.geojsonseq")


def names_from(features: Iterable[dict]) -> dict[str, str]:
    return {str(f["properties"][CODE_KEY]): place_name(str(f["properties"].get(NAME_KEY) or "")) for f in features}


def zones_meta(zones: int) -> dict:
    return index_meta(
        nations={NATION: ("Ireland", zones)}, indicators=INDICATORS, decile_note=DECILE_NOTE, coverage_note=COVERAGE_NOTE,
        sources=[{"name": POBAL.attribution, "licence": POBAL.licence, "url": POBAL_PAGE},
                 {"name": SAPS.attribution, "licence": SAPS.licence,
                  "url": "https://www.cso.ie/en/census/census2022/census2022smallareapopulationstatistics/"},
                 {"name": BOUNDARIES.attribution, "licence": BOUNDARIES.licence,
                  "url": "https://data-osi.opendata.arcgis.com/datasets/9472cff586d74f2ba3c240d4344c5720"}])


def build_zones(out_dir: Path) -> dict:
    """Write ``zones.pmtiles`` and ``zones-meta.json`` for Ireland's Small Areas."""
    ranked = rank(read_saps(fetch(SAPS)), read_pobal(fetch(POBAL)))
    data = zone_data(NATION, names_from(boundary_features()), ranked, need="")
    return write_zones(out_dir, boundary_features(), data, CODE_KEY, NAME_KEY, lambda counts: zones_meta(counts[NATION]))
