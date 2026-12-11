"""Join deprivation deciles to boundaries and write the zones PMTiles tileset.

Output (in ``out_dir``):
- ``zones.pmtiles``: vector layer ``zones``; properties ``c`` (code), ``n`` (name),
  ``nat`` (eng/wal/sco) and one integer per canonical indicator the zone has.
- ``zones-meta.json``: indicator labels, per-nation sources and zone counts.
"""

from __future__ import annotations

import json
import subprocess
import tempfile
from collections import Counter
from collections.abc import Iterable, Iterator
from pathlib import Path

from shapely.geometry import mapping, shape
from shapely.validation import make_valid

from .canonical import CANONICAL, LABELS, NATION_NAMES, NATION_SOURCES, ZoneData

MIN_ZOOM = 8
MAX_ZOOM = 12

# Wording for the GB deprivation indicators, published with each one so the app holds no
# region's words. These equal what the app hard-coded before (app/src/criteria.ts keeps a copy
# as the fallback for manifests older than this; tests/test_zones.py checks the two agree).
GB_FEATURED = ("overall", "crime", "education")  # shown without opening "More detail"
GB_LEVELS = [
    {"value": 0, "label": "Any", "short": "Any"},
    {"value": 4, "label": "Avoid the worst 30%", "short": "Top 70%"},
    {"value": 6, "label": "Better half", "short": "Top half"},
    {"value": 8, "label": "Best 30%", "short": "Top 30%"},
    {"value": 10, "label": "Best 10%", "short": "Top 10%"},
]
GB_ENDS = ["Anywhere", "Only the best areas"]


#: A short caution beside an indicator whose published score counts a protected characteristic,
#: shown while the filter is in use (Andrew, 2026-12-08; ``zones/index.py`` ``Indicator.caution``).
#: Checked against the technical reports: IoD 2025 (England), WIMD 2025, SIMD 2020. Disability:
#: the Health domains count disability benefits (England's Comparative Illness and Disability
#: Ratio, Scotland's Comparative Illness Factor, Wales's limiting long-term illness) and the
#: Employment domains count people on ESA, Incapacity Benefit and Severe Disablement Allowance.
#: Language: England's Education domain counts adults who cannot speak English well. Each
#: overall index weights those domains in.
UNDERSTAND = "Use it to understand an area, not to rule people out."
GB_CAUTIONS = {
    "overall": f"This score counts disability among its measures, and in England poor spoken English too. {UNDERSTAND}",
    "health": f"This score counts disability among its measures. {UNDERSTAND}",
    "employment": f"This score counts people out of work because of illness or disability. {UNDERSTAND}",
}
#: England's alone: Wales's and Scotland's education domains have no such measure
GB_ENGLAND_CAUTIONS = {
    "education": f"In England, this score counts adults who can't speak English well among its measures. {UNDERSTAND}",
}


#: What each GB indicator measures, in the words of the explainer (app/src/methodology/regions/gb.ts):
#: the three nations' official indices as published, each neighbourhood ranked only within its nation.
GB_RANKED = "Each neighbourhood is ranked only against the rest of its own nation (England, Wales or Scotland)."
GB_HELP = {
    "overall": "The official index of deprivation of each nation: England's Indices of Deprivation 2025, the Welsh "
               "Index of Multiple Deprivation 2025 and the Scottish Index of Multiple Deprivation 2020v2. Each "
               "combines income, employment, education, health, access to services, crime, housing and surroundings "
               f"into one score. {GB_RANKED}",
    "income": f"People living on low incomes, counted from benefit and tax credit claims. From each nation's official index. {GB_RANKED}",
    "employment": "Working-age people who want to work but can't: claiming unemployment benefits, or out of work because "
                  f"of illness or disability. From each nation's official index. {GB_RANKED}",
    "education": "School results, young people staying in education, and adults with few or no qualifications (in "
                 f"England, also adults who can't speak English well). From each nation's official index. {GB_RANKED}",
    "health": "Early deaths, illness and disability, mental health and emergency hospital stays among the people living "
              f"there. From each nation's official index. {GB_RANKED}",
    "crime": "Recorded crime for the number of people living there, in England and Scotland (Wales measures it within "
             f"Community safety). From each nation's official index. {GB_RANKED}",
    "access": "How long it takes to reach everyday services such as a GP, shops and schools. England's version also counts "
              f"how hard it is to get a home. From each nation's official index. {GB_RANKED}",
    "housing": "Wales and Scotland only: overcrowding, and homes in poor condition or hard to heat. From each nation's "
               f"official index. {GB_RANKED}",
    "environment": "England and Wales only: the quality of the surroundings, such as homes in poor condition, air "
                   f"quality, noise and, in Wales, flood risk and green space. From each nation's official index. {GB_RANKED}",
    "safety": "Wales only: recorded crime and other measures of how safe an area is, from the Welsh Index of Multiple "
              f"Deprivation 2025's Community safety domain. {GB_RANKED}",
}


def gb_words(indicator: str, nations: Iterable[str] = ("eng", "wal", "sco")) -> dict:
    """The words the app shows for a GB indicator; chips call the overall one "Deprivation"."""
    caution = GB_CAUTIONS.get(indicator) or (GB_ENGLAND_CAUTIONS.get(indicator) if "eng" in nations else None)
    return {"chip": "Deprivation" if indicator == "overall" else LABELS[indicator], "help": GB_HELP[indicator],
            "levels": [dict(level) for level in GB_LEVELS], "ends": list(GB_ENDS), **({"caution": caution} if caution else {})}


def join_features(
    features: Iterable[dict], data: dict[str, ZoneData], code_key: str, name_key: str | None = None
) -> Iterator[dict]:
    """Yield GeoJSON features with canonical properties for every boundary that has data.

    Invalid geometries are repaired; boundaries without data (e.g. LSOAs in the other
    nation's file) are skipped by the caller's choice of ``data``.
    """
    for f in features:
        code = f["properties"][code_key]
        z = data.get(code)
        if z is None:
            continue
        geom = shape(f["geometry"])
        if not geom.is_valid:
            geom = make_valid(geom)
            # make_valid can return a collection with stray lines; keep polygonal parts only
            if geom.geom_type == "GeometryCollection":
                from shapely.geometry import MultiPolygon

                polys = [g for g in geom.geoms if g.geom_type in ("Polygon", "MultiPolygon")]
                geom = MultiPolygon([p for g in polys for p in getattr(g, "geoms", [g])])
        name = z.name if z.name != z.code else (f["properties"].get(name_key) if name_key else z.code)
        props = {"c": z.code, "n": name, "nat": z.nation, **z.deciles}
        yield {"type": "Feature", "properties": props, "geometry": mapping(geom)}


def write_pmtiles(features: Iterable[dict], out: Path) -> Counter:
    """Write features with tippecanoe; returns per-nation counts."""
    counts: Counter = Counter()
    with tempfile.NamedTemporaryFile("w", suffix=".geojsonseq", delete=False) as tmp:
        for f in features:
            counts[f["properties"]["nat"]] += 1
            tmp.write(json.dumps(f, separators=(",", ":")) + "\n")
    out.unlink(missing_ok=True)
    subprocess.run(
        [
            "tippecanoe", "-q", "-o", str(out), "-l", "zones",
            f"-Z{MIN_ZOOM}", f"-z{MAX_ZOOM}",
            "--detect-shared-borders",
            "--no-feature-limit", "--no-tile-size-limit",
            "--no-tiny-polygon-reduction",  # small urban zones must survive at every zoom (the engine reads z8-12)
            "--buffer=8",
            "-P", tmp.name,
        ],
        check=True,
    )
    Path(tmp.name).unlink()
    return counts


def zones_meta(counts: Counter, sources: list[dict]) -> dict:
    present = {nat: sorted(NATION_SOURCES[nat], key=CANONICAL.index) for nat in counts}
    return {
        "layer": "zones",
        "minzoom": MIN_ZOOM,
        "maxzoom": MAX_ZOOM,
        "indicators": [
            {
                "id": ind,
                "label": LABELS[ind],
                "nations": {nat: NATION_SOURCES[nat][ind] for nat in counts if ind in NATION_SOURCES[nat]},
                "featured": ind in GB_FEATURED,
                "words": gb_words(ind, counts),
            }
            for ind in CANONICAL
            if any(ind in present[nat] for nat in counts)
        ],
        "nations": {nat: {"name": NATION_NAMES[nat], "zones": counts[nat]} for nat in sorted(counts)},
        "decileNote": "Deciles run 1 (most deprived 10%) to 10 (least deprived 10%) and are relative "
        "within each nation: England, Wales and Scotland each rank their own areas.",
        "sources": sources,
    }
