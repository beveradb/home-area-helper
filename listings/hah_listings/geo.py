"""Geometry: validating the polygon, the fixed cell grid, the cache key, trimming."""

from __future__ import annotations

import math
from typing import Iterable
from urllib.parse import quote

from shapely.geometry import Point, Polygon, box
from shapely.prepared import prep
from shapely.validation import make_valid

from .config import RegionConfig, Settings
from .models import Filters, Listing

Cell = tuple[int, int]

class BadPolygon(ValueError):
    """`code` is one of outside_region, too_many_vertices, too_wide, invalid."""

    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


def _ring(raw: object) -> list[tuple[float, float]]:
    if not isinstance(raw, list) or len(raw) < 4:
        raise BadPolygon("invalid")
    out = []
    for pt in raw:
        if not isinstance(pt, (list, tuple)) or len(pt) < 2:
            raise BadPolygon("invalid")
        lon, lat = pt[0], pt[1]
        point = []
        for v in (lon, lat):
            if isinstance(v, bool) or not isinstance(v, (int, float)):
                raise BadPolygon("invalid")
            try:
                number = float(v)
            except OverflowError as exc:  # an integer too large for a float
                raise BadPolygon("invalid") from exc
            if not math.isfinite(number):
                raise BadPolygon("invalid")
            point.append(number)
        out.append((point[0], point[1]))
    return out


def validate_polygon(poly: dict, region: RegionConfig, s: Settings) -> Polygon:
    """One GeoJSON Polygon (outer ring plus holes) lying wholly inside the region."""
    if not isinstance(poly, dict) or poly.get("type") != "Polygon":
        raise BadPolygon("invalid")
    rings = poly.get("coordinates")
    if not isinstance(rings, list) or not rings:
        raise BadPolygon("invalid")
    if sum(len(r) if isinstance(r, list) else 0 for r in rings) > s.max_vertices:
        raise BadPolygon("too_many_vertices")
    shell, *holes = (_ring(r) for r in rings)
    try:
        shape = Polygon(shell, holes)
        if not shape.is_valid:
            # Repair, keeping only the areas; two or more pieces is not one result area.
            fixed = make_valid(shape)
            parts = [g for g in getattr(fixed, "geoms", [fixed]) if g.geom_type == "Polygon" and g.area > 0]
            if len(parts) != 1:
                raise BadPolygon("invalid")
            shape = parts[0]
    except BadPolygon:
        raise
    except Exception as exc:  # shapely raises several types for degenerate input
        raise BadPolygon("invalid") from exc
    if shape.geom_type != "Polygon" or shape.is_empty or shape.area <= 0:
        raise BadPolygon("invalid")
    west, south, east, north = shape.bounds
    rw, rs, re, rn = region.bbox
    if west < rw or south < rs or east > re or north > rn:
        raise BadPolygon("outside_region")
    return shape


def cell_bbox(cell: Cell, s: Settings) -> tuple[float, float, float, float]:
    """west, south, east, north of a cell, rounded to hide float noise."""
    ix, iy = cell
    c = s.cell_deg
    return (round(ix * c, 6), round(iy * c, 6), round((ix + 1) * c, 6), round((iy + 1) * c, 6))


def cell_ring(cell: Cell, s: Settings) -> list[tuple[float, float]]:
    """The cell's outline as five (lon, lat) points, closed."""
    w, so, e, n = cell_bbox(cell, s)
    return [(w, so), (e, so), (e, n), (w, n), (w, so)]


def cells_for(poly: Polygon, s: Settings) -> list[Cell]:
    """Cells the polygon covers some area of, nearest its centroid first."""
    c = s.cell_deg
    west, south, east, north = poly.bounds
    x0, x1 = math.floor(west / c), math.floor(east / c)
    y0, y1 = math.floor(south / c), math.floor(north / c)
    # The bounding box may span more cells than the polygon touches. Past the hard cap it is
    # refused here, so a hostile shape cannot make us intersect thousands of cells.
    if (x1 - x0 + 1) * (y1 - y0 + 1) > s.max_bbox_cells:
        raise BadPolygon("too_wide")
    cells: list[Cell] = []
    for ix in range(x0, x1 + 1):
        for iy in range(y0, y1 + 1):
            # Area, not touch: a polygon edge lying on a grid line must not pull in the neighbour.
            if poly.intersection(box(*cell_bbox((ix, iy), s))).area > 0:
                cells.append((ix, iy))
    if len(cells) > s.max_cells:
        raise BadPolygon("too_wide")
    centre = poly.centroid

    def distance(cell: Cell) -> float:
        return math.hypot((cell[0] + 0.5) * c - centre.x, (cell[1] + 0.5) * c - centre.y)

    return sorted(cells, key=lambda cell: (distance(cell), cell))


def _num(v: float) -> str:
    return repr(float(v)) if float(v) != int(v) else str(int(v))


# Bumped when what a cached home carries changes: cells cached before have no tags (2026-12-05).
CACHE_FORMAT = "f2"


def filters_key(channel: str, f: Filters, more_ids: Iterable[str] = ()) -> str:
    """A stable cache key for a channel and filter set; no filters gives "buy|".

    Of `more`, only the ids given count: those a source applies for us. Filters we apply
    ourselves to the cached homes don't need cells of their own.
    """
    parts = []
    more = f.more or {}
    for name in sorted(set(more_ids) & set(more)):
        v = more[name]
        if isinstance(v, str) and name == "types":
            v = ",".join(sorted(v.split(",")))  # the same types in another order are the same question
        text = "true" if v is True else _num(v) if isinstance(v, (int, float)) else quote(str(v), safe="")
        parts.append(f"more.{name}={text}")
    for name, value in sorted(f.model_dump(exclude={"more"}).items()):
        if name == "type":
            if value == "any":
                continue
            parts.append(f"type={value}")
        else:
            parts.append(f"{name}={_num(value)}")
    return f"{CACHE_FORMAT}:{channel}|{','.join(sorted(parts))}"


def trim(listings: Iterable[Listing], poly: Polygon) -> list[Listing]:
    """Listings inside the polygon (holes respected), first occurrence of each id."""
    inside = prep(poly)
    seen: set[str] = set()
    out: list[Listing] = []
    for home in listings:
        if home.id in seen:
            continue
        if inside.covers(Point(home.lon, home.lat)):
            seen.add(home.id)
            out.append(home)
    return out
