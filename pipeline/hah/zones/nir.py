"""Northern Ireland's neighbourhood measure: the Northern Ireland Multiple Deprivation Measure
2017 (NIMDM 2017), from the Northern Ireland Statistics and Research Agency (NISRA), at Small Area
level (2026-12-08).

Two files, both from OpenDataNI under the UK Open Government Licence:

- ``nimdm2017-sa.csv``: one row for each of the 4,537 Small Areas (2011 Census; about 400 people
  each), with the overall rank (``MDM_rank``) and the seven domain ranks. **Rank 1 is the most
  deprived** of 4,537. No deciles or scores are published at this level, so each rank becomes a
  tenth here (``canonical.rank_to_decile``: ranks 1-453 are 1, the most deprived tenth; the last
  454 are 10, the least), which is the direction the app wants (10 the best-off) with no turning
  round.
- ``sa2011.json``: the Small Area boundaries as GeoJSON (142 MB, full resolution). **Its
  coordinates are Irish Grid (EPSG:29902) and the file declares no CRS**, so it is reprojected
  explicitly; a reader that assumed WGS84 would put every area in the Gulf of Guinea.

Small Areas have no names of their own. Each is shown under the name of the Super Output Area it
belongs to, as the index's file gives it ("Aldergrove_1" becomes "Aldergrove 1"); several Small
Areas share one.

**Indicators.** The overall measure and all seven domains, on the canonical ids Great Britain's
indices use (``canonical.NATION_SOURCES``): overall, income, employment, health, education,
access, environment, crime.

**Protected characteristics** (decisions by the lead session, 2026-12-08, for the owner to check):

- The Health Deprivation and Disability domain counts, among nine measures of illness and early
  death, people with a long-term health problem or disability; the Employment domain counts
  people on incapacity-type benefits; Education counts pupils with special educational needs
  among its eight measures; Living Environment has one measure of disabled people in homes
  without adaptations. England's, Wales's and Scotland's indices have the same ingredients and
  the Great Britain region shows those domains, so **they are kept here too, for consistency**:
  the two parts of the UK should not differ. Only domain ranks are published per Small Area, so
  an ingredient could not be taken out anyway. Andrew (2026-12-08): use the published index, and
  at most add a subtle caution; so those five indicators (overall, health, employment, education,
  living environment) carry one (``CAUTIONS``), as Great Britain's do (``build.GB_CAUTIONS``).
- The file's other columns are not read. In particular the larger Super Output Area file's
  cuts of the Income domain by age (children, people over 65) are supplementary figures, not
  domains, and are not used.

The measure is from 2017 (data mostly 2015-16), on 2011 areas; NISRA has announced no
replacement.
"""

from __future__ import annotations

import csv
from collections.abc import Iterator
from pathlib import Path

from ..sources import Source, cache_dir, fetch
from .canonical import rank_to_decile
from .index import Indicator, geojson_features, index_meta, number, write_zones, zone_data

NATION = "nir"
#: Small Areas in Northern Ireland (2011 Census), and so the lowest rank
SMALL_AREAS = 4537
CODE_KEY = "SA2011"  # "N00000001", in both files
NAME_KEY = "SOA2001name"  # the index file's only name: the Super Output Area's
BOUNDARY_CRS = "EPSG:29902"  # Irish Grid (TM75); the GeoJSON carries no "crs" member

_ODNI = "https://admin.opendatani.gov.uk/dataset"
NIMDM = Source(
    key="nir/nimdm2017-sa.csv",
    url=f"{_ODNI}/e202fde9-7f0b-4d88-8711-e18a8817cff8/resource/b29fa439-a314-4573-889e-648d3a118691/download/nimdm2017-sa.csv",
    licence="OGL v3",
    attribution="Northern Ireland Multiple Deprivation Measure 2017, Northern Ireland Statistics and Research Agency (NISRA)",
)
BOUNDARIES = Source(
    key="nir/sa2011.json",
    url=f"{_ODNI}/519e5019-6726-445d-8821-12d88f164c1e/resource/b64d8909-883e-42b1-bc79-50dc43f6769e/download/sa2011.json",
    licence="OGL v3",
    attribution="NISRA, Small Area boundaries (2011 Census); © Crown copyright and database right",
)
INDEX_URL = "https://www.nisra.gov.uk/statistics/deprivation/northern-ireland-multiple-deprivation-measure-2017-nimdm2017"

#: canonical id -> the Small Area file's rank column, named as published
COLUMNS: dict[str, str] = {
    "overall": "MDM_rank",
    "income": "D1_Income_rank",
    "employment": "D2_Empl_rank",
    "health": "D3_Health_rank",
    "education": "P4_Education_rank",
    "access": "P5_Access_rank",
    "environment": "D6_LivEnv_rank",
    "crime": "D7_CD_rank",
}

_FROM = "From Northern Ireland's official deprivation measure (NISRA, 2017)."
#: the reminder beside a filter whose score counts disability (NIMDM 2017 technical report,
#: checked 2026-12-08), shown while it is in use
_UNDERSTAND = "Use it to understand an area, not to rule people out."
CAUTIONS = {
    "overall": f"This score counts disability among its measures. {_UNDERSTAND}",
    "health": f"This score counts long-term health problems and disability among its measures. {_UNDERSTAND}",
    "employment": f"This score counts people out of work because of illness or disability. {_UNDERSTAND}",
    "education": f"This score counts pupils with special educational needs among its measures. {_UNDERSTAND}",
    "environment": f"This score counts disabled people in homes without adaptations among its measures. {_UNDERSTAND}",
}
INDICATORS = [
    Indicator("overall", "Overall deprivation", "NIMDM 2017", featured=True, chip="Deprivation",
              help="Northern Ireland's official deprivation measure: one figure made from income, work, health, education, "
                   "distance to services, housing and surroundings, and crime. Each neighbourhood is compared with the "
                   "rest of Northern Ireland. Published by NISRA in 2017.",
              caution=CAUTIONS["overall"]),
    Indicator("crime", "Crime", "Crime and Disorder", featured=True,
              help="Recorded violence, burglary, theft, vehicle crime and criminal damage, with deliberate fires and "
                   f"anti-social behaviour, for the number of people living there. {_FROM}"),
    Indicator("education", "Education & skills", "Education, Skills and Training", featured=True,
              help="School results and attendance, young people not in education, work or training, and adults with few or "
                   f"no qualifications. {_FROM}",
              caution=CAUTIONS["education"]),
    Indicator("income", "Income", "Income",
              help=f"How many people live in households on low incomes. {_FROM}"),
    Indicator("employment", "Employment", "Employment",
              help=f"How many people of working age are not in paid work or are on out-of-work benefits. {_FROM}",
              caution=CAUTIONS["employment"]),
    Indicator("health", "Health", "Health Deprivation and Disability",
              help="Early deaths, illness, long-term health problems and disability, and mental health among the people "
                   f"living there. {_FROM}",
              caution=CAUTIONS["health"]),
    Indicator("access", "Access to services", "Access to Services", scale=("Furthest", "Nearest"),
              help="How long it takes to reach everyday services such as a GP, a shop and a school, by car and by public "
                   f"transport, and how good the broadband is. Rural areas rank lowest. {_FROM}"),
    Indicator("environment", "Living environment", "Living Environment",
              help="The condition of homes (disrepair, heating and insulation, overcrowding) and of the surroundings (road defects, road "
                   f"collisions, flood risk). {_FROM}",
              caution=CAUTIONS["environment"]),
]

DECILE_NOTE = ("Ranked among Northern Ireland's neighbourhoods (4,537 Small Areas of about 400 people) on the Northern "
               "Ireland Multiple Deprivation Measure 2017: 1 is the most deprived tenth, 10 the least.")
COVERAGE_NOTE = ("The measure covers Northern Ireland and stops at the border: the parts of Donegal, Leitrim, Cavan, "
                 "Monaghan and Louth on the map have no figure here.")


def read_nimdm(path: Path, total: int = SMALL_AREAS) -> tuple[dict[str, str], dict[str, dict[str, int]]]:
    """Names and tenths per indicator (``ranked[indicator][code]``, **10 the least deprived**) from
    the Small Area file's ranks (1 = most deprived of ``total``). Only the columns in ``COLUMNS``
    are read; an area with a blank or impossible rank in a column has no figure for that
    indicator."""
    names: dict[str, str] = {}
    ranked: dict[str, dict[str, int]] = {ind: {} for ind in COLUMNS}
    with open(path, newline="", encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            code = (row.get(CODE_KEY) or "").strip()
            if not code:
                continue
            names[code] = (row.get(NAME_KEY) or "").strip().replace("_", " ") or code
            for ind, col in COLUMNS.items():
                rank = number(row.get(col))
                if rank is not None and rank == int(rank) and 1 <= rank <= total:
                    ranked[ind][code] = rank_to_decile(int(rank), total)
    return names, ranked


def boundary_features() -> Iterator[dict]:
    """The Small Area polygons in WGS84 with their code, reprojected from Irish Grid once into
    GeoJSON lines (``nir/sa2011.geojsonseq`` in the cache)."""
    lines = cache_dir() / "nir/sa2011.geojsonseq"
    if not (lines.exists() and lines.stat().st_size > 0):
        fetch(BOUNDARIES)
    return geojson_features(cache_dir() / BOUNDARIES.key, select=(CODE_KEY,), s_srs=BOUNDARY_CRS, cache=lines)


def nimdm_meta(zones: int) -> dict:
    return index_meta(
        nations={NATION: ("Northern Ireland", zones)}, indicators=INDICATORS, decile_note=DECILE_NOTE, coverage_note=COVERAGE_NOTE,
        sources=[{"name": NIMDM.attribution, "licence": NIMDM.licence, "url": INDEX_URL},
                 {"name": BOUNDARIES.attribution, "licence": BOUNDARIES.licence,
                  "url": "https://www.nisra.gov.uk/support/geography/northern-ireland-small-areas"}])


def build_zones(out_dir: Path) -> dict:
    """Write ``zones.pmtiles`` and ``zones-meta.json`` for Northern Ireland."""
    names, ranked = read_nimdm(fetch(NIMDM), SMALL_AREAS)
    if len(ranked["overall"]) != SMALL_AREAS:
        raise ValueError(f"NIMDM 2017: expected {SMALL_AREAS} Small Areas with an overall rank, got {len(ranked['overall'])}")
    data = zone_data(NATION, names, ranked)
    # every Small Area has a boundary of its own code: anything less is the wrong file
    return write_zones(out_dir, boundary_features(), data, CODE_KEY, None, lambda counts: nimdm_meta(counts[NATION]), min_share=1.0)
