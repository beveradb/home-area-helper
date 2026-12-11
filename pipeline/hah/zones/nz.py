"""New Zealand's neighbourhood measure: the Index of Multiple Deprivation 2023 (IMD23), from the
Health Geography and Deprivation group at the University of Auckland (2026-12-08).

One file holds everything: ``IMD2023.gdb_.zip``, an Esri file geodatabase with one layer
(``IMD2023``) of the 2,311 Statistical Area 2 (SA2 2023) polygons in NZTM2000 (EPSG:2193), each
with the index's ranks and deciles. 2,286 have an index (about 2,000 people each); the 25
without are lakes and uninhabited islands, and are left out. So is the Chatham Islands' one area,
which has an index but lies outside the region's box (2,285 zones).

**Direction.** IMD23's decile 1 is the least deprived tenth and 10 the most (Rotorua Central
and Ōtara Central are 10; Khandallah and Fendalton are 1). The app's 10 is the best-off tenth,
so every decile is turned round (``11 - decile``). The index publishes ranks and deciles only,
and its deciles are kept as published, not ranked again.

**Indicators.** The overall index and all seven of its domains, each on a canonical id:
overall, employment, income, crime, housing, health, education, access.

**Protected characteristics** (decisions by the lead session, 2026-12-08, for the owner to check):

- No domain of IMD23 measures race, ethnicity, immigration, religion, age, disability, family
  status or language, so none is left out. Health is deaths, hospital admissions and cancer
  registrations (standardised by age): health, not disability.
- IMD23's Income domain counts the income-tested benefits the state (MSD) pays for each 1,000
  people (corrected 2026-12-11: an earlier note said it counts Working for Families tax credits;
  IMD23 uses MSD's benefits only). What the domain measures is low income: kept.
- **NZDep2023** (University of Otago), the better-known index with smaller areas (SA1), is not
  used. One of its nine ingredients is people living in sole-parent families (family status),
  and only the combined figure is published, so the ingredient can't be taken out.

Licence, from the "Conditions of supply" in the publisher's workbook: "licensed by The
University of Auckland for re-use under the Creative Commons Attribution 4.0 New Zealand
licence". It was made in Stats NZ's Integrated Data Infrastructure and carries the notice that
its results "are not official statistics".
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator
from pathlib import Path

from ..sources import Source, cache_dir, fetch
from .index import Indicator, geojson_features, index_meta, write_zones, zone_data

NATION = "nz"
LAYER = "IMD2023"
CODE_KEY = "SA22023_V1"  # "100100", the SA2 2023 code as text
NAME_KEY = "SA22023__1"  # the SA2's name with its macrons ("Ōtara Central"); SA22023__2 is without

IMD23 = Source(
    key="nz/IMD2023.gdb.zip",
    url="https://hgd.auckland.ac.nz/files/2025/12/IMD2023.gdb_.zip",
    licence="CC BY 4.0 NZ",
    attribution="The University of Auckland, New Zealand Index of Multiple Deprivation 2023 (IMD23), "
                "developed by Exeter et al. 2017",
)

#: canonical id -> the layer's decile column
COLUMNS: dict[str, str] = {
    "overall": "Decile_Overall",
    "employment": "Decile_Employment",
    "income": "Decile_Income",
    "crime": "Decile_Crime",
    "housing": "Decile_Housing",
    "health": "Decile_Health",
    "education": "Decile_Education",
    "access": "Decile_Access",
}

#: the ends of a deprivation domain's scale (the default, "Worst" and "Best", says nothing of what it measures)
DEPRIVED = ("Most deprived", "Least deprived")
LEAST_DEPRIVED = ("Anywhere", "Only the least deprived areas")

INDICATORS = [
    Indicator("overall", "Overall deprivation", "IMD23", featured=True, chip="Deprivation", scale=DEPRIVED, ends=LEAST_DEPRIVED,
              help="The University of Auckland's Index of Multiple Deprivation 2023: one measure made from work, "
                   "income, health, education, housing, crime and distance to services. Each neighbourhood is "
                   "compared with the rest of New Zealand."),
    Indicator("crime", "Crime", "Crime", featured=True, scale=("Most crime", "Least crime"),
              ends=("Anywhere", "Only the lowest-crime areas"),
              help="How often people there are victims of crime recorded by the police, such as assault, robbery, "
                   "burglary and theft. From the University of Auckland's index."),
    Indicator("education", "Education", "Education", featured=True, scale=DEPRIVED, ends=LEAST_DEPRIVED,
              help="School leavers without NCEA level 2, young people not in work or study, and adults without "
                   "qualifications. From the University of Auckland's index."),
    Indicator("income", "Income", "Income", scale=DEPRIVED, ends=LEAST_DEPRIVED,
              help="How much the state pays out in income-tested benefits for each 1,000 people living there. From "
                   "the University of Auckland's index."),
    Indicator("employment", "Employment", "Employment", scale=("Most unemployment", "Least unemployment"),
              ends=("Anywhere", "Only the lowest-unemployment areas"),
              help="How many people of working age are on a benefit because they are out of work. From the "
                   "University of Auckland's index."),
    Indicator("health", "Health", "Health", scale=DEPRIVED, ends=LEAST_DEPRIVED,
              help="Early deaths, emergency hospital admissions and some serious illnesses, allowing for how old "
                   "people there are. From the University of Auckland's index."),
    Indicator("housing", "Housing", "Housing", scale=("Poorest housing", "Best housing"),
              ends=("Anywhere", "Only the best-housed areas"),
              help="Overcrowded, damp or mouldy homes, and how many households rent. From the University of "
                   "Auckland's index."),
    Indicator("access", "Access to services", "Access", scale=("Furthest", "Nearest"),
              ends=("Anywhere", "Only the areas nearest services"),
              help="How far it is to a GP, supermarket, petrol station, school and early childhood centre. Rural "
                   "areas rank lowest. From the University of Auckland's index."),
]

DECILE_NOTE = ("Ranked among New Zealand's neighbourhoods (SA2 areas of about 2,000 people) on the University of "
               "Auckland's Index of Multiple Deprivation 2023: 1 is the most deprived tenth, 10 the least.")
COVERAGE_NOTE = ("The index covers the North, South and Stewart Islands and the islands close to them. "
                 "It stops at New Zealand's border, and lakes and uninhabited islands have no figure.")


def imd23_features() -> Iterator[dict]:
    """IMD23's SA2 polygons in WGS84, with the code, the name and the decile columns. The
    geodatabase is turned into GeoJSON lines once (``nz/imd2023-sa2.geojsonseq`` in the cache)."""
    lines = cache_dir() / "nz/imd2023-sa2.geojsonseq"
    if not (lines.exists() and lines.stat().st_size > 0):
        fetch(IMD23)
    return geojson_features(cache_dir() / IMD23.key, layer=LAYER, select=(CODE_KEY, NAME_KEY, *COLUMNS.values()), cache=lines)


def _decile(value) -> int | None:
    """A published decile (1-10, as a number or text), or None for a blank or anything else."""
    try:
        d = int(float(value))
    except (TypeError, ValueError):
        return None
    return d if 1 <= d <= 10 and float(value) == d else None


def _first_point(geometry: dict) -> tuple[float, float]:
    c = geometry["coordinates"]
    while not isinstance(c[0], (int, float)):
        c = c[0]
    return c[0], c[1]


def inside(feature: dict, bbox: list[float] | None) -> bool:
    """Whether an area belongs to the region's box, by the first point of its outline (the
    Chatham Islands, 800 km east at 176.5° W, have an index but are outside it)."""
    if bbox is None:
        return True
    lon, lat = _first_point(feature["geometry"])
    return bbox[0] <= lon <= bbox[2] and bbox[1] <= lat <= bbox[3]


def read_imd23(features: Iterable[dict], bbox: list[float] | None = None) -> tuple[dict[str, str], dict[str, dict[str, int]]]:
    """Names and deciles per indicator (``ranked[indicator][code]``, **10 the least deprived**:
    IMD23's own deciles turned round) from the layer's features, for the areas inside ``bbox``.
    Only the columns in ``COLUMNS`` are read; an area with a blank in a column has no figure for
    that indicator."""
    names: dict[str, str] = {}
    ranked: dict[str, dict[str, int]] = {ind: {} for ind in COLUMNS}
    for f in features:
        p = f["properties"]
        code = str(p.get(CODE_KEY) or "").strip()
        if not code or not inside(f, bbox):
            continue
        names[code] = str(p.get(NAME_KEY) or "").strip() or code
        for ind, col in COLUMNS.items():
            d = _decile(p.get(col))
            if d is not None:
                ranked[ind][code] = 11 - d
    return names, ranked


def imd23_meta(zones: int) -> dict:
    return index_meta(
        nations={NATION: ("New Zealand", zones)}, indicators=INDICATORS, decile_note=DECILE_NOTE, coverage_note=COVERAGE_NOTE,
        sources=[{"name": IMD23.attribution, "licence": IMD23.licence, "url": "https://hgd.auckland.ac.nz/data/"},
                 {"name": "Stats NZ, Statistical Area 2 2023 boundaries (in the index's own file)", "licence": "CC BY 4.0",
                  "url": "https://datafinder.stats.govt.nz/"}])


def build_zones(out_dir: Path, bbox: list[float] | None = None) -> dict:
    """Write ``zones.pmtiles`` and ``zones-meta.json`` for New Zealand (the areas inside ``bbox``)."""
    names, ranked = read_imd23(imd23_features(), bbox)
    data = zone_data(NATION, names, ranked)
    return write_zones(out_dir, imd23_features(), data, CODE_KEY, NAME_KEY, lambda counts: imd23_meta(counts[NATION]))
