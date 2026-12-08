"""Ireland's neighbourhood measure: homearea.info's own economic-hardship index for the 18,919
Small Areas of Census 2022, made from the Central Statistics Office's Small Area Population
Statistics (SAPS; CC BY 4.0) (2026-12-08). It is our index: never call it the "Pobal HP index".

**Why our own** (decided by the lead session, 2026-12-08, for the owner to check). The index
people know, the Pobal HP Deprivation Index, is not published here: at Small Area level it
carries no licence statement (Pobal's open files stop at Electoral Division), and its single
score has the age dependency ratio (age) and the lone-parent ratio (family status) among its
ten ingredients, which can't be taken out of a combined figure. ``acs.py`` (US states) is the
precedent for an index of our own.

**Method.** Five rates per Small Area, each a count over the people or households who answered
(``MEASURES``; "not stated" is left out of every denominator):

1. unemployment: unemployed or looking for a first job, of the labour force (theme 8);
2. little schooling: adults whose education stopped at lower secondary or before (theme 10);
3. no degree: adults without an ordinary degree or higher (theme 10);
4. semi-skilled and unskilled work: people in those two social classes, of everyone with a
   class (theme 9);
5. council housing: households renting from a local authority (theme 6; tenure).

A rate with fewer than ``MIN_DENOMINATOR`` in its denominator is missing, not zero. Each rate is
standardised across the country and the five are averaged with equal weights (``combine``); an
area needs ``AT_LEAST`` of them. Areas are then ranked among Ireland's Small Areas into tenths,
**10 = least hardship**, as every zone indicator in this project. 18,899 of the 18,919 areas get
a figure (the rest have too few people in work or households: halls of residence, institutions).

Two more indicators come from the same rates: ``education`` (2 and 3 together) and
``employment`` (1 alone).

**Left out on purpose.** Everything in SAPS about age, marital status, families and household
type (themes 1, 4, 5), migration, nationality, ethnicity, religion (theme 2), the Irish language
(theme 3), disability, carers and general health (theme 12). Also three clean measures that were
tried and dropped: households without a car (in Ireland it says "city centre" as much as
"hardship": its rank correlation with Pobal's score is only 0.35), households without internet
(follows the age of the people living there), and persons per room (follows household size, so
family status; no relation to Pobal's score in this file, 0.07).

**Validation.** Spearman rank correlation with Pobal's HP 2022 score over the 18,899 scored
Small Areas: **0.916** (measured 2026-12-08; Pobal's scores were fetched once from its public
ArcGIS service for this check and are not stored in the build or published). With "no car" as
a sixth measure it was 0.873.

**Boundaries.** Tailte Éireann's "CSO Small Areas - National Statistical Boundaries - 2022 -
Generalised 20m" (CC BY 4.0), GeoJSON in Irish Transverse Mercator (EPSG:2157), turned into
WGS84 by ``ogr2ogr``. ``SA_PUB2022`` is the join key and equals SAPS's ``GEOGID`` for all 18,919.
Ids are text: 2,082 have a suffix or are a joined pair ("017002003/01"). Small Areas have no
names; each takes its Electoral Division's ("Arran Quay B"), so several areas share a name.
"""

from __future__ import annotations

import csv
import re
from collections.abc import Callable, Iterable, Iterator
from pathlib import Path

from ..sources import Source, cache_dir, fetch
from .acs import HARDSHIP_LEVELS
from .index import Indicator, combine, deciles, geojson_features, index_meta, number, write_zones, zone_data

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
BOUNDARIES = Source(
    key="ie/small-areas-2022-generalised-20m.geojson",
    url="https://data-osi.opendata.arcgis.com/api/download/v1/items/9472cff586d74f2ba3c240d4344c5720/geojson?layers=0",
    licence="CC BY 4.0",
    attribution="Tailte Éireann, CSO Small Areas: National Statistical Boundaries 2022 (generalised 20m)",
)

MIN_DENOMINATOR = 20
AT_LEAST = 3

_UNEMPLOYED = ("T8_1_LFFJT", "T8_1_STUT", "T8_1_LTUT")  # looking for a first job, short-term, long-term
_DEGREE = ("T10_4_ODNDT", "T10_4_HDPQT", "T10_4_PDT", "T10_4_DT")  # ordinary degree and up


def _sum(row: dict, cols: Iterable[str]) -> float:
    return sum(number(row.get(c)) or 0.0 for c in cols)


def _answered_education(row: dict) -> float:
    return _sum(row, ["T10_4_TT"]) - _sum(row, ["T10_4_NST"])


#: name -> (numerator, denominator) from one SAPS row; every rate rises with hardship. Only the
#: columns named here are read: nothing from the themes left out can reach the index.
MEASURES: dict[str, tuple[Callable[[dict], float], Callable[[dict], float]]] = {
    "unemployment": (lambda r: _sum(r, _UNEMPLOYED), lambda r: _sum(r, ("T8_1_WT", *_UNEMPLOYED))),
    "little_schooling": (lambda r: _sum(r, ("T10_4_NFT", "T10_4_PT", "T10_4_LST")), _answered_education),
    "no_degree": (lambda r: _answered_education(r) - _sum(r, _DEGREE), _answered_education),
    "manual_class": (lambda r: _sum(r, ("T9_1_SST", "T9_1_UST")), lambda r: _sum(r, ["T9_1_TT"]) - _sum(r, ["T9_1_OTHGEUT"])),
    "council_rent": (lambda r: _sum(r, ["T6_3_RLAH"]), lambda r: _sum(r, ["T6_3_TH"]) - _sum(r, ["T6_3_NSH"])),
}
OVERALL = ("unemployment", "little_schooling", "no_degree", "manual_class", "council_rent")
EDUCATION = ("little_schooling", "no_degree")
EMPLOYMENT = ("unemployment",)

SOURCE_NAME = "homearea.info index from Census 2022"
INDICATORS = [
    Indicator("overall", "Economic hardship", SOURCE_NAME, featured=True, chip="Hardship",
              scale=("Most hardship", "Least hardship"), ends=("Anywhere", "Only the lowest-hardship areas"),
              help="Five Census 2022 measures of an area's economic circumstances (unemployment, adults who left "
                   "school early, adults without a degree, semi-skilled and unskilled work, and council housing), "
                   "weighted equally. It is homearea.info's own index from the Central Statistics Office's figures; "
                   "each neighbourhood is compared with the rest of Ireland."),
    Indicator("education", "Education", "Education (Census 2022)", featured=True, scale=("Lowest", "Highest"),
              help="How many adults left school at 15 or 16 or earlier, and how many have a degree. From the Central "
                   "Statistics Office's Census 2022."),
    Indicator("employment", "Employment", "Unemployment (Census 2022)", featured=True,
              scale=("Most unemployment", "Least unemployment"),
              help="How many of the people who work or want to work were unemployed at the time of Census 2022. "
                   "From the Central Statistics Office."),
]

DECILE_NOTE = ("Ranked among Ireland's neighbourhoods (the census's Small Areas, about 270 people each) on homearea.info's "
               "index from Census 2022: 1 is the tenth with the most economic hardship, 10 the least.")
COVERAGE_NOTE = ("Economic hardship is only measured in the Republic of Ireland. Northern Ireland has its own map on "
                 "this site and no figures here, so places north of the border are left out when you use it.")


def read_saps(path: Path) -> Iterator[dict]:
    """The Small Area rows of the SAPS file (its last row is the national total: left out)."""
    with open(path, encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            code = (row.get("GEOGID") or "").strip()
            if code and code[0].isdigit():
                yield {**row, "GEOGID": code}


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
    """Per indicator, a score per area where **higher is better off**."""
    lower = lambda names, at_least: combine([(r[m], False) for m in names], at_least=at_least)  # noqa: E731
    return {"overall": lower(OVERALL, AT_LEAST), "education": lower(EDUCATION, len(EDUCATION)), "employment": lower(EMPLOYMENT, 1)}


def rank(rows: Iterable[dict]) -> dict[str, dict[str, int]]:
    """Deciles per indicator (``ranked[indicator][code]``, 10 = least hardship) from SAPS rows."""
    return {ind: deciles(s) for ind, s in scores(rates(rows)).items()}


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


def hardship_meta(zones: int) -> dict:
    meta = index_meta(
        nations={NATION: ("Ireland", zones)}, indicators=INDICATORS, decile_note=DECILE_NOTE, coverage_note=COVERAGE_NOTE,
        sources=[{"name": SAPS.attribution, "licence": SAPS.licence,
                  "url": "https://www.cso.ie/en/census/census2022/census2022smallareapopulationstatistics/"},
                 {"name": BOUNDARIES.attribution, "licence": BOUNDARIES.licence,
                  "url": "https://data-osi.opendata.arcgis.com/datasets/9472cff586d74f2ba3c240d4344c5720"}])
    # the hardship index's own levels, as the US states': it describes the measure, not "best" places
    meta["indicators"][0]["words"]["levels"] = [dict(level) for level in HARDSHIP_LEVELS]
    return meta


def build_zones(out_dir: Path) -> dict:
    """Write ``zones.pmtiles`` and ``zones-meta.json`` for Ireland's Small Areas."""
    ranked = rank(read_saps(fetch(SAPS)))
    data = zone_data(NATION, names_from(boundary_features()), ranked)
    return write_zones(out_dir, boundary_features(), data, CODE_KEY, NAME_KEY, lambda counts: hardship_meta(counts[NATION]))
