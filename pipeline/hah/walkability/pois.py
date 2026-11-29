"""Everyday destinations from OpenStreetMap, grouped into Walk Score-like categories.

Points come from tagged nodes and from areas (closed ways and multipolygons). An area counts
at a point inside it; parks also count at points along their edge, because you reach a park
at its edge, not at its middle.
"""

from __future__ import annotations

import logging
import shutil
import subprocess
from array import array
from pathlib import Path

import numpy as np
import osmium
from shapely import wkb
from shapely.geometry import MultiPolygon

log = logging.getLogger(__name__)

GROCERY_SHOPS = {"supermarket", "convenience", "greengrocer", "grocery", "food", "butcher", "deli", "health_food"}
NOT_SHOPS = {"vacant", "no", "disused", "empty"}

CATEGORIES = ("grocery", "restaurants", "shopping", "coffee", "banks", "parks", "schools", "books", "entertainment")

PARK_EDGE_STEP_M = 150.0
_DEG_M = 111_320.0  # metres per degree of latitude (good enough for spacing edge samples)


def classify(tags: dict[str, str]) -> list[str]:
    """Categories a tagged OSM object belongs to (usually zero or one)."""
    out: list[str] = []
    amenity, shop, leisure, tourism = tags.get("amenity"), tags.get("shop"), tags.get("leisure"), tags.get("tourism")
    if shop:
        if shop in GROCERY_SHOPS:
            out.append("grocery")
        elif shop == "books":
            out.append("books")
        elif shop == "coffee":
            out.append("coffee")
        elif shop not in NOT_SHOPS:
            out.append("shopping")
    if amenity in {"restaurant", "fast_food", "pub", "bar", "food_court", "biergarten"}:
        out.append("restaurants")
    elif amenity == "cafe":
        out.append("coffee")
    elif amenity in {"bank", "post_office"}:
        out.append("banks")
    elif amenity == "school":
        out.append("schools")
    elif amenity == "library":
        out.append("books")
    elif amenity in {"cinema", "theatre", "arts_centre", "community_centre"}:
        out.append("entertainment")
    if leisure in {"park", "recreation_ground", "common", "village_green", "playground", "garden"}:
        # private squares and gardens (common in London) aren't somewhere you can walk to
        if tags.get("access") in {None, "yes", "public", "permissive", "destination"}:
            out.append("parks")
    elif leisure in {"fitness_centre", "sports_centre"}:
        out.append("entertainment")
    if tourism == "museum":
        out.append("entertainment")
    if tags.get("access") in {"private", "no"}:
        return []
    return list(dict.fromkeys(out))


def prefilter(pbf: Path, out: Path) -> Path:
    """Keep only objects that can be destinations (osmium-tool; cached next to ``out``)."""
    if out.exists() and out.stat().st_mtime >= pbf.stat().st_mtime:
        return out
    if shutil.which("osmium") is None:
        raise RuntimeError("osmium-tool is required (brew install osmium-tool)")
    subprocess.run(
        ["osmium", "tags-filter", "--overwrite", "-o", str(out), str(pbf),
         "nwr/amenity", "nwr/shop", "nwr/leisure", "nwr/tourism=museum"],
        check=True,
    )
    return out


def _edge_points(geom, step_m: float) -> list[tuple[float, float]]:
    pts: list[tuple[float, float]] = []
    polys = geom.geoms if isinstance(geom, MultiPolygon) else [geom]
    for p in polys:
        ring = p.exterior
        # metres -> degrees along the ring, roughly (latitude spacing; fine for sampling)
        n = max(1, int(ring.length * _DEG_M / step_m))
        if n == 1:
            continue
        for i in range(n):
            q = ring.interpolate(i / n, normalized=True)
            pts.append((q.x, q.y))
    return pts


def extract_pois(pbf: Path) -> dict[str, np.ndarray]:
    """Return ``{category: float64[n, 2] lon/lat}`` for every category (possibly empty)."""
    filtered = prefilter(pbf, pbf.with_name(pbf.name.replace(".osm.pbf", "") + ".pois.osm.pbf"))
    coords = {c: (array("d"), array("d")) for c in CATEGORIES}
    factory = osmium.geom.WKBFactory()

    def add(cat: str, lon: float, lat: float) -> None:
        coords[cat][0].append(lon)
        coords[cat][1].append(lat)

    fp = osmium.FileProcessor(str(filtered)).with_areas().with_filter(osmium.filter.EmptyTagFilter())
    n = 0
    for obj in fp:
        if obj.is_node():
            cats = classify(dict(obj.tags))
            if cats and obj.location.valid():
                for c in cats:
                    add(c, obj.location.lon, obj.location.lat)
                n += 1
        elif obj.is_area():
            cats = classify(dict(obj.tags))
            if not cats:
                continue
            try:
                geom = wkb.loads(factory.create_multipolygon(obj), hex=True)
            except Exception:  # broken multipolygons are common and harmless to skip
                continue
            if geom.is_empty:
                continue
            rp = geom.representative_point()
            for c in cats:
                add(c, rp.x, rp.y)
                if c == "parks":
                    for lo, la in _edge_points(geom, PARK_EDGE_STEP_M):
                        add(c, lo, la)
            n += 1
    out = {c: np.column_stack([np.frombuffer(lo), np.frombuffer(la)]) if len(lo) else np.zeros((0, 2))
           for c, (lo, la) in coords.items()}
    log.info("POIs from %d objects: %s", n, {c: len(v) for c, v in out.items()})
    return out
