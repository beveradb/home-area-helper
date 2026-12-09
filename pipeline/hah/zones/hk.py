"""Hong Kong's neighbourhood measure: the General Household Economic Status Index (GHESI) 2021 of
the Health Bureau, per Small Subunit Group (SSUG), as published (2026-12-09).

**Why GHESI.** Andrew, 2026-12-08: "if there's a public deprivation index dataset which can be
used, we should use it". GHESI is the government's own small-area index (Health Bureau with the
Census and Statistics Department and the Rating and Valuation Department, from the 2021 Population
Census; method: BMC Public Health 2024, doi 10.1186/s12889-024-21067-7). Its seven ingredients are
household income per member, live-in workers, a home owned outright, the type of housing (private,
subsidised, public rental, temporary), subdivided units, saleable area per member and rateable
value per square foot: no protected characteristic, so no caution. Foreign domestic helpers and
people outside domestic households are not in its study population.

**What it publishes, and the deciles.** Each household gets a territory-wide decile (1 the most
well-off tenth, 10 the least); an area's figure is the mean of its households' deciles (1.0 to 9.8
among SSUGs). That is a mean, not a rank of areas, so the 2,252 areas are ranked into tenths here,
the most well-off 10, as for every region. Ties share a tenth.

**Areas.** 2,252 SSUGs (at least 400 study population, median 1,293). 2,180 are C&SD's own SSUGs
(census 2021 boundaries, CSDI); the other 72 (codes ending ``(A)``) merge two or more SSUGs, named
as their parts' names in brackets ("[113/24] & [113/25]"): their boundaries are the parts'
dissolved, found by those names (all 72 found, 2026-12-09). 14 of C&SD's 2,342 SSUGs have no GHESI
figure (too few households) and no zone.

**Names.** SSUGs are numbered, not named ("111/01-02"): each zone is called after the nearest
OpenStreetMap neighbourhood, suburb, town or village (in English) to its middle, within 2 km; its
number is shown as the code.

**Licence.** None stated on the ArcGIS items; the method paper (CC BY-NC-ND 4.0) says the area
figures "are available for online public access". Credited to the Health Bureau. Boundaries:
C&SD via CSDI, data.gov.hk terms (free, commercial use allowed, attribution).
"""

from __future__ import annotations

import json
import math
import re
from collections.abc import Callable, Iterable, Iterator
from pathlib import Path

from ..sources import Source, fetch
from .index import INCOME_LEVELS, Indicator, deciles, index_meta, write_zones, zone_data

NATION = "hk"
CODE_KEY = "ssbg"
NAME_KEY = "name"

GHESI_URL = "https://experience.arcgis.com/experience/b4c7643feb9043eb94b3add386c4b71c"
GHESI = Source(
    key="hk/ghesi-2021-ssug.xlsx",
    url="https://www.arcgis.com/sharing/rest/content/items/cf9b4d7fbb3c4aca930095105b9f9720/data",
    licence="no licence stated (public ArcGIS item of the Health Bureau, HKSAR Government)",
    attribution="General Household Economic Status Index (GHESI) 2021, Health Bureau, HKSAR Government",
)
BOUNDARIES = Source(
    key="hk/ssug-21c.geojson",
    url="https://portal.csdi.gov.hk/csdi-webpage/file-api?dataset_id=censtatd_rcd_1635933365202_19171&format=geojson&layer_name=SSUG_21C",
    licence="data.gov.hk Terms of Use (free, commercial use allowed, attribution)",
    attribution="Census and Statistics Department, 2021 Population Census Small Subunit Groups (CSDI)",
)

INDICATORS = [
    Indicator("overall", "Household economic status", "GHESI 2021 (Health Bureau)",
              "The Health Bureau's General Household Economic Status Index (GHESI), from the 2021 census: one score per "
              "small area from household income per person, the type of housing (private, subsidised or public "
              "rental), whether the home is owned outright, living space per person, subdivided flats, live-in "
              "domestic helpers and the rateable value of the flat. Each area is compared with the rest of Hong Kong.",
              featured=True, chip="Economic status", scale=("Least well-off", "Most well-off"),
              ends=("Anywhere", "Only the most well-off areas"), levels=tuple(INCOME_LEVELS)),
]
DECILE_NOTE = ("Ranked among Hong Kong's 2,252 small areas by the Health Bureau's mean household decile: 1 is the least "
               "well-off tenth and 10 the most.")
COVERAGE_NOTE = ("Areas of a few hundred to a few thousand people; a handful with too few households have no figure. "
                 "Foreign domestic helpers are not counted.")

#: "[113/24] & [113/25]": the parts of a merged area, by their own names
_PARTS = re.compile(r"\[([^\]]+)\]")


def read_ghesi(path: Path) -> dict[str, tuple[str, float]]:
    """``{code: (name, mean GHESI decile)}`` for every SSUG in the workbook (sheet ``SSUG``; two
    header rows; the last row is the territory's ``Overall``)."""
    import openpyxl

    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    ws = wb["SSUG"] if "SSUG" in wb.sheetnames else wb.worksheets[0]
    out: dict[str, tuple[str, float]] = {}
    for row in ws.iter_rows(values_only=True):
        if not row or row[0] is None or len(row) < 13:
            continue
        code, name, mean = str(row[0]).strip(), str(row[1] or "").strip(), row[12]
        if code == "Overall" or not re.match(r"\d{5}", code) or not isinstance(mean, (int, float)):
            continue
        out[code] = (name, float(mean))
    wb.close()
    if len(out) < 2000:
        raise RuntimeError(f"{path}: only {len(out)} SSUGs read (expected 2,252)")
    return out


def ranked(ghesi: dict[str, tuple[str, float]]) -> dict[str, dict[str, int]]:
    """The mean decile (higher less well-off) ranked into tenths: 10 the most well-off."""
    return {"overall": deciles({code: mean for code, (_, mean) in ghesi.items()}, higher_is_better=False)}


def merged_parts(ghesi: dict[str, tuple[str, float]]) -> dict[str, list[str]]:
    """``{merged code: [its parts' names]}`` for the areas GHESI merged (codes ending ``(A)``)."""
    return {code: _PARTS.findall(name) for code, (name, _) in ghesi.items() if code.endswith("(A)")}


def features(path: Path, ghesi: dict[str, tuple[str, float]], namer: Callable[[float, float], str] | None = None) -> Iterator[dict]:
    """GHESI's areas as GeoJSON features (``ssbg``, ``name``): C&SD's SSUGs as they are, the merged
    ones dissolved from their parts (found by name)."""
    from shapely.geometry import mapping, shape
    from shapely.ops import unary_union

    data = json.loads(path.read_text(encoding="utf-8"))
    by_code: dict[str, dict] = {}
    by_name: dict[str, dict] = {}
    for f in data["features"]:
        p = f["properties"]
        by_code[str(p["ssbg"])] = f
        by_name[str(p.get("ssbg_eng", "")).strip()] = f
    merged = merged_parts(ghesi)
    missing = [code for code, parts in merged.items() if not parts or any(n not in by_name for n in parts)]
    if missing:
        raise RuntimeError(f"merged GHESI areas whose parts aren't in the boundaries: {missing[:5]}")

    def out(code: str, geom) -> dict:
        geom = geom.simplify(0.00001)  # about a metre: C&SD's vertices are centimetres apart
        pt = geom.representative_point()
        name = (namer(pt.x, pt.y) if namer else "") or f"Area {ghesi[code][0]}"
        return {"type": "Feature", "properties": {CODE_KEY: code, NAME_KEY: name}, "geometry": mapping(geom)}

    for code in ghesi:
        if code in merged:
            geom = unary_union([shape(by_name[n]["geometry"]).buffer(0) for n in merged[code]])
            yield out(code, geom)
        elif code in by_code:
            yield out(code, shape(by_code[code]["geometry"]).buffer(0))


#: the OSM places a zone may be named after, nearest first within NAME_KM
NAME_KINDS = ("neighbourhood", "quarter", "suburb", "town", "village")
NAME_KM = 2.0


def nearest_place_namer(places: Iterable[tuple[str, float, float]], km: float = NAME_KM) -> Callable[[float, float], str]:
    """A function giving the name of the nearest of ``places`` (name, lon, lat) within ``km``."""
    cell = 0.02
    grid: dict[tuple[int, int], list[tuple[str, float, float]]] = {}
    for p in places:
        grid.setdefault((int(p[1] // cell), int(p[2] // cell)), []).append(p)
    reach = math.ceil(km / (111 * cell * 0.9))

    def name(lon: float, lat: float) -> str:
        gx, gy = int(lon // cell), int(lat // cell)
        best, best_d = "", km
        for dx in range(-reach, reach + 1):
            for dy in range(-reach, reach + 1):
                for n, x, y in grid.get((gx + dx, gy + dy), ()):
                    d = math.hypot((x - lon) * 111 * math.cos(math.radians(lat)), (y - lat) * 111)
                    if d < best_d:
                        best, best_d = n, d
        return best

    return name


def osm_places(pbf: Path) -> list[tuple[str, float, float]]:
    """Named place nodes (NAME_KINDS) from an extract read with English names."""
    import osmium

    out = []
    fp = osmium.FileProcessor(str(pbf), osmium.osm.NODE).with_filter(osmium.filter.TagFilter(*(("place", k) for k in NAME_KINDS)))
    for o in fp:
        name = o.tags.get("name:en") or o.tags.get("name")
        if name and o.location.valid() and not re.search(r"[㐀-鿿]", name):
            out.append((name, o.location.lon, o.location.lat))
    return out


def meta(zones: int) -> dict:
    sources = [{"name": GHESI.attribution, "licence": GHESI.licence, "url": GHESI_URL},
               {"name": BOUNDARIES.attribution, "licence": BOUNDARIES.licence, "url": "https://portal.csdi.gov.hk"}]
    return index_meta(nations={NATION: ("Hong Kong", zones)}, indicators=INDICATORS, decile_note=DECILE_NOTE,
                      coverage_note=COVERAGE_NOTE, sources=sources)


def build_zones(out_dir: Path, places: Callable[[], Iterable[tuple[str, float, float]]] | None = None) -> dict:
    ghesi = read_ghesi(fetch(GHESI))
    namer = nearest_place_namer(places()) if places is not None else None
    feats = list(features(fetch(BOUNDARIES), ghesi, namer))
    names = {f["properties"][CODE_KEY]: f["properties"][NAME_KEY] for f in feats}
    data = zone_data(NATION, names, ranked(ghesi))
    return write_zones(out_dir, feats, data, CODE_KEY, NAME_KEY, lambda counts: meta(counts[NATION]))
