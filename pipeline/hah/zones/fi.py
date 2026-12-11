"""Finland's neighbourhood measure: homearea.info's own economic-hardship index for postcode
areas, made from Statistics Finland's Paavo postal code area statistics (2026-12-08).

Finland publishes no small-area deprivation index. The only open small-area statistics are
Paavo's, for the 3,018 statistical postcode areas (the 250 m and 1 km grid database with the same
contents is paid and behind a login). So this is our index, made the way ``acs.py`` makes the US
one (``index.combine``): never call it Statistics Finland's.

One file holds everything: the ``pno_tilasto_2026`` layer of Statistics Finland's WFS, asked for
as GeoJSON in WGS84. Each feature is a postcode area's polygon cut at the coastline, with 104
figures. Edition 2026: the areas of January 2026, figures for 31 December 2024.

**The index** (decisions by the lead session, 2026-12-08, for the owner to check). Five
measures, each standardised across the country's areas, turned so that higher is better, and
averaged with equal weights; an area needs at least four of them (``MIN_MEASURES``). Areas are
then ranked into tenths among Finland's postcode areas, **10 the least hardship**.

- ``median_income``: the median disposable income of inhabitants aged 18 or over, euros (``hr_mtu``)
- ``low_income``: households in the lowest income class (the lowest two tenths of households
  nationally, by income per consumption unit) as a share of households (``tr_pi_tul / tr_kuty``)
- ``unemployment``: the unemployed as a share of the labour force (``pt_tyott / (pt_tyoll + pt_tyott)``)
- ``basic_only``: adults with no qualification after basic education, as a share of inhabitants
  aged 18 or over (``ko_perus / ko_ika18y``)
- ``no_degree``: adults without a degree from a university or a university of applied sciences
  (``1 - (ko_al_kork + ko_yl_kork) / ko_ika18y``)

Three of them are also indicators on their own: ``income`` (median income), ``employment``
(unemployment) and ``education`` (basic education only).

**Missing figures.** Paavo writes ``-1`` where a figure is suppressed (fewer than 30
inhabitants; fewer than 10 for dwellings and workplaces), and 17 areas have nobody living in
them. A suppressed figure, a zero median income and a rate over fewer than ``MIN_BASE`` people
or households are all *missing*, not zero. An area with fewer than four measures has no index and
is left out of the layer.

**Protected characteristics.** Nothing about age, sex, household type, language or origin is an
ingredient. Not read at all: the age and sex structure (every ``he_*`` column), pensioners and pensioner households (``pt_elakel``, ``te_elak``), children
(``pt_0_14``), the households' life stage (``te_*``: with children, young, adult, single), and
students (``pt_opisk``: not protected, but it would mark student districts as poor). "Aged 18 or
over" appears only as the denominator Paavo gives for income and education. Paavo has no
language, nationality, origin, religion or disability figure. Borderline, kept: education falls
with age across a population (older people studied for fewer years), so the two education
measures lean a little against areas with many old people.

**How coarse it is.** Half of the areas have fewer than 435 inhabitants, but most people live in
big ones: 58% in areas of more than 5,000 people, 26% in areas of more than 10,000, and Helsinki's
84 areas have a median of 7,600. In the cities one area is a whole district. The decile note says
so.

Licence: CC BY 4.0, from Statistics Finland's terms of use ("Statistics Finland's open data
materials and public content of the web service are covered by the Creative Commons Attribution
4.0 International licence"); credit "Source: Statistics Finland".
"""

from __future__ import annotations

import json
from collections.abc import Iterable, Iterator
from pathlib import Path

from ..sources import Source, fetch
from .acs import HARDSHIP_LEVELS
from .index import Indicator, combine, deciles, index_meta, number, write_zones, zone_data

NATION = "fi"
EDITION = 2026
CODE_KEY = "postinumeroalue"  # "00250"
NAME_KEY = "nimi"  # the area's Finnish name ("Taka-Töölö"); "namn" is its Swedish one
MIN_MEASURES = 4
#: the fewest people or households a rate is worked out over (Paavo's own threshold for publishing)
MIN_BASE = 30

PAAVO_URL = "https://stat.fi/en/services/statistical-data-services/geographic-data/geographic-data-by-postal-code-area"
PAAVO = Source(
    key=f"fi/pno_tilasto_{EDITION}.geojson",
    url=("https://geo.stat.fi/geoserver/postialue/wfs?service=WFS&version=2.0.0&request=GetFeature"
         f"&typeNames=postialue:pno_tilasto_{EDITION}&outputFormat=application/json&srsName=EPSG:4326"),
    licence="CC BY 4.0",
    attribution=f"Statistics Finland, Paavo postal code area statistics {EDITION} and postal code area boundaries",
)

#: measure -> whether higher is better
MEASURES: dict[str, bool] = {
    "median_income": True,
    "low_income": False,
    "unemployment": False,
    "basic_only": False,
    "no_degree": False,
}
#: the indicators made from one measure each
SINGLE: dict[str, str] = {"income": "median_income", "employment": "unemployment", "education": "basic_only"}

INDICATORS = [
    Indicator("overall", "Economic hardship", f"homearea.info index from Paavo {EDITION}", featured=True, chip="Hardship",
              scale=("Most hardship", "Least hardship"), ends=("Anywhere", "Only the lowest-hardship areas"),
              help="Five figures from Statistics Finland about the people living in a postcode area, weighted equally: "
                   "typical income, households on low incomes, unemployment, and how many adults have only basic "
                   "education or no degree. Areas are compared with the rest of Finland. homearea.info puts the "
                   "figures together; it is not an official index."),
    Indicator("income", "Income", "Median income of inhabitants", featured=True, scale=("Lowest incomes", "Highest incomes"),
              ends=("Anywhere", "Only the highest-income areas"),
              help="The income, after tax, of the person in the middle of the area's adults. From Statistics Finland's "
                   "postcode area statistics."),
    Indicator("education", "Education", "Basic level studies only", featured=True,
              scale=("Fewest qualifications", "Most qualifications"), ends=("Anywhere", "Only the most qualified areas"),
              help="How many adults have a qualification beyond basic education (comprehensive school). From "
                   "Statistics Finland's postcode area statistics."),
    Indicator("employment", "Employment", "Unemployed, share of the labour force",
              scale=("Most unemployment", "Least unemployment"), ends=("Anywhere", "Only the lowest-unemployment areas"),
              help="How many of the people who are working or looking for work are unemployed. From Statistics "
                   "Finland's postcode area statistics."),
]

#: ``{scored}``: the areas written (2,817 in the 2026 edition): the others have too few people for figures
DECILE_NOTE = ("Ranked among the {scored:,} of Finland's 3,018 postcode areas with enough figures for a score, on "
               "homearea.info's own index, made from Statistics Finland's "
               f"Paavo figures ({EDITION} edition): 1 is the tenth with the most economic hardship, 10 the least. Postcode "
               "areas are coarse in the cities: more than half of people live in an area of over 5,000 people, and a "
               "Helsinki area has about 7,600, so one figure covers a whole district.")
COVERAGE_NOTE = ("Economic hardship is only measured inside Finland (Åland included). Places over the border are left out "
                 "when you use it, and so are postcode areas with too few inhabitants for Statistics Finland to publish "
                 "figures.")


def paavo_features() -> list[dict]:
    """Every postcode area of the edition: a GeoJSON feature in WGS84 with Paavo's figures as
    properties (downloaded once: about 25 MB)."""
    with open(fetch(PAAVO), encoding="utf-8") as f:
        return json.load(f)["features"]


def _count(props: dict, column: str) -> float | None:
    """A figure, or None where it is suppressed (``-1``) or absent."""
    v = number(props.get(column))
    return None if v is None or v < 0 else v


def _share(num: float | None, base: float | None) -> float | None:
    if num is None or base is None or base < MIN_BASE:
        return None
    return min(1.0, num / base)


def area_measures(props: dict) -> dict[str, float]:
    """The measures one area has (``MEASURES``), from its Paavo figures. Only the columns named
    here are read."""
    out: dict[str, float | None] = {}
    income = _count(props, "hr_mtu")
    out["median_income"] = income if income else None  # 0: nobody lives there
    out["low_income"] = _share(_count(props, "tr_pi_tul"), _count(props, "tr_kuty"))
    unemployed, employed = _count(props, "pt_tyott"), _count(props, "pt_tyoll")
    out["unemployment"] = _share(unemployed, None if unemployed is None or employed is None else unemployed + employed)
    adults = _count(props, "ko_ika18y")
    out["basic_only"] = _share(_count(props, "ko_perus"), adults)
    lower, higher = _count(props, "ko_al_kork"), _count(props, "ko_yl_kork")
    degree = _share(None if lower is None or higher is None else lower + higher, adults)
    out["no_degree"] = None if degree is None else 1.0 - degree
    return {k: v for k, v in out.items() if v is not None}


def read_paavo(features: Iterable[dict]) -> tuple[dict[str, str], dict[str, dict[str, float]]]:
    """Names and measures (``values[measure][code]``) of the areas."""
    names: dict[str, str] = {}
    values: dict[str, dict[str, float]] = {m: {} for m in MEASURES}
    for f in features:
        p = f["properties"]
        code = str(p.get(CODE_KEY) or "").strip()
        if not code:
            continue
        names[code] = str(p.get(NAME_KEY) or "").strip() or code
        for m, v in area_measures(p).items():
            values[m][code] = v
    return names, values


def ranked(values: dict[str, dict[str, float]]) -> dict[str, dict[str, int]]:
    """Deciles per indicator (``ranked[indicator][code]``), **10 the least hardship**."""
    out = {"overall": deciles(combine([(values[m], up) for m, up in MEASURES.items()], at_least=MIN_MEASURES))}
    for indicator, measure in SINGLE.items():
        out[indicator] = deciles(values[measure], higher_is_better=MEASURES[measure])
    return out


def postcode_points(features: Iterable[dict] | None = None) -> Iterator[tuple[str, float, float]]:
    """``(postcode, lon, lat)`` for every postcode area, populated or not: the middle of its
    polygon where that is inside it, else a point that is (an area of several islands)."""
    from shapely.geometry import shape
    from shapely.validation import make_valid

    for f in paavo_features() if features is None else features:
        code = str(f["properties"].get(CODE_KEY) or "").strip()
        if not code or not f.get("geometry"):
            continue
        geom = shape(f["geometry"])
        if not geom.is_valid:
            geom = make_valid(geom)
        if geom.is_empty:
            continue
        point = geom.centroid
        if not geom.contains(point):
            point = geom.representative_point()
        yield code, round(point.x, 6), round(point.y, 6)


def meta(zones: int) -> dict:
    m = index_meta(nations={NATION: ("Finland", zones)}, indicators=INDICATORS, decile_note=DECILE_NOTE.format(scored=zones),
                   coverage_note=COVERAGE_NOTE, sources=[{"name": PAAVO.attribution, "licence": PAAVO.licence, "url": PAAVO_URL}])
    # the hardship index's own level words (as the US one's): it doesn't call places "best" and "worst"
    m["indicators"][0]["words"]["levels"] = [dict(level) for level in HARDSHIP_LEVELS]
    return m


def build_zones(out_dir: Path) -> dict:
    """Write ``zones.pmtiles`` and ``zones-meta.json`` for Finland."""
    features = paavo_features()
    names, values = read_paavo(features)
    data = zone_data(NATION, names, ranked(values))
    return write_zones(out_dir, features, data, CODE_KEY, NAME_KEY, lambda counts: meta(counts[NATION]))
