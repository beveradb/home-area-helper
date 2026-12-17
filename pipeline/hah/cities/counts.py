"""What is in each town: places counted from OpenStreetMap, and the shares of its people who live
in very walkable streets and in the better half of neighbourhoods (read from the region's own
published tiles, so a version already live can be counted without rebuilding it)."""

from __future__ import annotations

import json
import logging
import re
import shutil
import subprocess
from collections import Counter
from collections.abc import Iterator
from pathlib import Path

import numpy as np

from ..walkability.pois import classify
from .towns import Cells, Town

log = logging.getLogger(__name__)

COUNTED = ("cafes", "coffee", "food", "health", "schools", "parks", "eating", "stations")
#: The walkability score's categories, where a criterion counts the same thing.
FROM_WALKABILITY = {"coffee": "cafes", "grocery": "food", "schools": "schools", "parks": "parks", "restaurants": "eating"}
HEALTH_AMENITIES = {"doctors", "clinic", "pharmacy"}
HEALTHCARE = {"doctor", "clinic", "pharmacy"}
#: A café name met this often in a region is a chain's, branded on the map or not.
CHAIN_TIMES = 5
SAME_STATION_M = 500.0
VERY_WALKABLE = 70
BETTER_HALF = 6


def prefilter(pbf: Path) -> Path:
    """Only what City Finder reads, kept beside the extract (as the walkability step does)."""
    if pbf.name.endswith(".cities.osm.pbf"):
        return pbf
    out = pbf.with_name(pbf.name.replace(".osm.pbf", "") + ".cities.osm.pbf")
    if out.exists() and out.stat().st_mtime >= pbf.stat().st_mtime:
        return out
    if shutil.which("osmium") is None:
        raise RuntimeError("osmium-tool is required (brew install osmium-tool)")
    tmp = out.with_name("partial-" + out.name)  # renamed once whole: a stopped run leaves nothing to trust
    subprocess.run(["osmium", "tags-filter", "--overwrite", "-o", str(tmp), str(pbf), "nwr/amenity", "nwr/shop", "nwr/leisure",
                    "nwr/healthcare", "nwr/railway=station,halt", "n/place=city,town,village,suburb"], check=True)
    tmp.replace(out)
    return out


def _name(tags: dict[str, str]) -> str:
    return re.sub(r"[^\w]+", " ", tags.get("name", "").casefold()).strip()


def is_chain(tags: dict[str, str], seen: Counter) -> bool:
    return "brand" in tags or "brand:wikidata" in tags or seen[_name(tags)] >= CHAIN_TIMES


def kinds(tags: dict[str, str]) -> list[str]:
    """The criteria one mapped thing counts towards (``coffee`` is settled later, once every name is known)."""
    out = [FROM_WALKABILITY[c] for c in classify(tags) if c in FROM_WALKABILITY]
    if tags.get("amenity") in HEALTH_AMENITIES or tags.get("healthcare") in HEALTHCARE:
        out.append("health")
    if tags.get("railway") in ("station", "halt") and tags.get("disused") != "yes" and tags.get("abandoned") != "yes":
        out.append("stations")
    return out


def count_places(pbf: Path, towns: list[Town]) -> list[dict[str, int]]:
    """Each town's counts, in the towns' order. Something mapped as an area counts once."""
    import osmium
    import shapely
    from shapely import STRtree, wkb

    factory = osmium.geom.WKBFactory()
    lon, lat, what = [], [], []
    for o in osmium.FileProcessor(str(prefilter(pbf))).with_areas().with_filter(osmium.filter.EmptyTagFilter()):
        if o.is_node():
            if not o.location.valid():
                continue
            tags = dict(o.tags)
            found = kinds(tags)
            at = (o.location.lon, o.location.lat)
        elif o.is_area():
            tags = dict(o.tags)
            found = kinds(tags)
            if not found:
                continue
            try:
                p = wkb.loads(factory.create_multipolygon(o), hex=True).representative_point()
            except Exception:  # broken multipolygons are common and harmless to skip
                continue
            if p.is_empty:
                continue
            at = (p.x, p.y)
        else:
            continue
        for k in found:
            lon.append(at[0])
            lat.append(at[1])
            what.append((k, tags if k in ("cafes", "stations") else None))

    seen = Counter(_name(t) for k, t in what if k == "cafes")
    out = [dict.fromkeys(COUNTED, 0) for _ in towns]
    if not what:
        return out
    which, where = STRtree([t.outline for t in towns]).query(shapely.points(lon, lat), predicate="within")
    stations: dict[tuple[int, str], list[tuple[float, float]]] = {}
    for i, t in zip(which.tolist(), where.tolist()):
        kind, tags = what[i]
        if kind == "stations":
            # one station is often several points: its platforms' line, its building, its tube half
            x, y = lon[i] * 111_320 * np.cos(np.radians(lat[i])), lat[i] * 110_574
            known = stations.setdefault((t, _name(tags)), [])
            if any(np.hypot(x - a, y - b) < SAME_STATION_M for a, b in known):
                continue
            known.append((x, y))
        out[t][kind] += 1
        if kind == "cafes" and _name(tags) and not is_chain(tags, seen):
            out[t]["coffee"] += 1
    log.info("places in towns: %s", {k: sum(c[k] for c in out) for k in COUNTED})
    return out


def tile_features(path: Path, zoom: int) -> Iterator[tuple[dict, dict]]:
    """(properties, geometry) of every feature in a PMTiles file's ``zoom``, tile by tile."""
    p = subprocess.Popen(["tippecanoe-decode", "-c", f"-Z{zoom}", f"-z{zoom}", str(path)], stdout=subprocess.PIPE, text=True)
    assert p.stdout is not None
    for line in p.stdout:
        line = line.strip().rstrip(",")
        if line.startswith('{ "type": "Feature"') or line.startswith('{"type":"Feature"'):
            f = json.loads(line)
            yield f["properties"], f["geometry"]
    if p.wait():
        raise RuntimeError(f"tippecanoe-decode couldn't read {path}")


def band_shares(region_dir: Path, n_towns: int, cells: Cells) -> tuple[list[float | None], list[float | None], list[float]]:
    """Per town, the share of its people in very walkable streets (score 70 or more), and in small
    areas in the better half on the region's overall measure. None where there is nothing to
    count from; the second is a share of the people whose area has a figure. Last, the share whose
    home is in any of the region's small areas: a town over its border has next to none."""
    import shapely
    from shapely import STRtree
    from shapely.geometry import shape

    tree = STRtree(shapely.points(cells.lon, cells.lat))

    def inside(path: Path, zoom: int, test) -> np.ndarray:
        hit = np.zeros(len(cells.lon), dtype=bool)
        for props, geom in tile_features(path, zoom):
            if test(props):
                hit[tree.query(shape(geom), predicate="intersects")] = True
        return hit

    def people(mask=None) -> np.ndarray:
        w = cells.people if mask is None else np.where(mask, cells.people, 0)
        return np.bincount(cells.town, weights=w, minlength=n_towns)

    def share(part: np.ndarray, whole: np.ndarray) -> list[float | None]:
        return [round(float(a / b), 3) if b > 0 else None for a, b in zip(part, whole)]

    none: list[float | None] = [None] * n_towns
    walkable, better = none, none
    wm = region_dir / "walkability-meta.json"
    if wm.exists():
        m = json.loads(wm.read_text())
        walkable = share(people(inside(region_dir / m["file"], m["maxzoom"], lambda p: p["s"] >= VERY_WALKABLE)), people())
    m = json.loads((region_dir / "zones-meta.json").read_text())
    covered = share(people(inside(region_dir / "zones.pmtiles", m["maxzoom"], lambda p: True)), people())
    if any(i["id"] == "overall" for i in m["indicators"]):
        f, z = region_dir / "zones.pmtiles", m["maxzoom"]
        good = inside(f, z, lambda p: (p.get("overall") or 0) >= BETTER_HALF)
        rest = inside(f, z, lambda p: 0 < (p.get("overall") or 0) < BETTER_HALF)
        better = share(people(good), people(good | rest))
    return walkable, better, [c or 0.0 for c in covered]
