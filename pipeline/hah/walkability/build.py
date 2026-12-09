"""Build the walkability layer for a region.

Output (in ``out_dir``):
- ``walkability.pmtiles``: vector layer ``walk``, polygons of 10-point score bands with
  property ``s`` (10, 20, ... 90 = the band's lower bound). Cells below 10 have no polygon,
  so "no polygon" means "score under 10".
- ``walkability-meta.json``: method, sources, band step and counts, for the manifest.
- ``walkability-grid.npz`` (not published): the 100 m score raster, for calibration and QA
  (not for a region built in chunks).

A region too big for one grid (Canada: about 90° of longitude, 2 billion 100 m cells in one UTM
zone, killed at 128 GB on 2026-12-08) is built in chunks (``chunk_boxes``): each chunk is scored on
its own part of the graph, in its own UTM zone, with a margin wider than anything a score looks at
(``CHUNK_MARGIN_M``), and its band polygons are clipped back to the chunk before they are joined.
"""

from __future__ import annotations

import json
import logging
import subprocess
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from pyproj import CRS, Transformer

from ..roads.extract import prefilter as prefilter_highways
from ..roads.extract import read_ways
from ..roads.graph import Graph, build_graph
from . import score as S
from .pois import extract_pois

log = logging.getLogger(__name__)

#: a grid over more cells than this is built in chunks (one is about 6 arrays of 8 bytes a cell)
MAX_CELLS = 400_000_000
#: a chunk, in degrees (at 45°N about 470 x 445 km: 21 M cells)
CHUNK_LON, CHUNK_LAT = 6.0, 4.0
#: what a chunk sees beyond its edge: the score's cutoff (1.5 miles), the snap (400 m) and the
#: density window (550 m), with room to spare
CHUNK_MARGIN_M = 5000.0

CELL_M = 100.0
BAND = 10
MIN_ZOOM = 8
MAX_ZOOM = 12
DENSITY_RADIUS_CELLS = 5  # intersection density over an 11x11-cell (1.1 km) square


@dataclass
class ScoreGrid:
    crs: str  # projected CRS of the grid (EPSG code)
    x0: float  # west edge (m)
    y0: float  # south edge (m)
    cell: float
    score: np.ndarray  # float32[h, w], row 0 = south; NaN = no data (no paths nearby)

    def sample(self, lon: np.ndarray, lat: np.ndarray) -> np.ndarray:
        """Score at points (NaN outside the grid or where there's no data)."""
        tr = Transformer.from_crs("EPSG:4326", self.crs, always_xy=True)
        x, y = tr.transform(lon, lat)
        i = np.floor((np.asarray(x) - self.x0) / self.cell).astype(np.int64)
        j = np.floor((np.asarray(y) - self.y0) / self.cell).astype(np.int64)
        h, w = self.score.shape
        ok = (i >= 0) & (j >= 0) & (i < w) & (j < h)
        out = np.full(len(i), np.nan)
        out[ok] = self.score[j[ok], i[ok]]
        return out


def utm_crs(lon: float, lat: float) -> str:
    zone = int((lon + 180) // 6) + 1
    return f"EPSG:{(32600 if lat >= 0 else 32700) + zone}"


def _box_sum(a: np.ndarray, r: int) -> np.ndarray:
    """Sum over a (2r+1)^2 square around each cell (zero outside)."""
    h, w = a.shape
    c = np.zeros((h + 2 * r + 1, w + 2 * r + 1))
    c[1:, 1:] = np.pad(a.astype(np.float64), r).cumsum(0).cumsum(1)
    k = 2 * r + 1
    return c[k:k + h, k:k + w] - c[:h, k:k + w] - c[k:k + h, :w] + c[:h, :w]


def score_grid(g: Graph, pois: dict[str, np.ndarray], bbox: tuple[float, float, float, float] | None = None,
               crs: str | None = None, cell: float = CELL_M) -> tuple[ScoreGrid, dict]:
    """Walkability on a regular grid from a walk graph and destinations (lon/lat)."""
    t0 = time.time()
    if bbox is None:
        bbox = (float(g.lon.min()), float(g.lat.min()), float(g.lon.max()), float(g.lat.max()))
    crs = crs or utm_crs((bbox[0] + bbox[2]) / 2, (bbox[1] + bbox[3]) / 2)
    tr = Transformer.from_crs("EPSG:4326", crs, always_xy=True)
    nx, ny = tr.transform(g.lon, g.lat)
    xy_nodes = np.column_stack([nx, ny])
    pois_xy = {c: np.column_stack(tr.transform(p[:, 0], p[:, 1])) if len(p) else np.zeros((0, 2)) for c, p in pois.items()}

    csr = S.reverse_csr(g)
    raw, nearest = S.raw_scores(csr, xy_nodes, pois_xy)
    log.info("node scores for %d nodes in %.0fs", g.n_nodes, time.time() - t0)

    bx = np.array(tr.transform([bbox[0], bbox[2], bbox[0], bbox[2]], [bbox[1], bbox[1], bbox[3], bbox[3]]))
    x0, y0 = np.floor(bx[0].min() / cell) * cell, np.floor(bx[1].min() / cell) * cell
    w = int(np.ceil((bx[0].max() - x0) / cell))
    h = int(np.ceil((bx[1].max() - y0) / cell))
    i = np.floor((nx - x0) / cell).astype(np.int64)
    j = np.floor((ny - y0) / cell).astype(np.int64)
    ok = (i >= 0) & (j >= 0) & (i < w) & (j < h)
    flat = j[ok] * w + i[ok]
    cnt = np.bincount(flat, minlength=w * h).reshape(h, w)
    sm = np.bincount(flat, weights=raw[ok], minlength=w * h).reshape(h, w)
    inter = np.bincount(flat, weights=S.intersection_nodes(g)[ok].astype(np.float64), minlength=w * h).reshape(h, w)

    area_km2 = ((2 * DENSITY_RADIUS_CELLS + 1) * cell / 1000) ** 2
    density = _box_sum(inter, DENSITY_RADIUS_CELLS) / area_km2
    with np.errstate(invalid="ignore", divide="ignore"):
        mean = sm / cnt
    # cells with no path node take the best neighbouring cell (a home 100 m from a path is fine)
    empty = cnt == 0
    if empty.any():
        from scipy.ndimage import maximum_filter

        filled = maximum_filter(np.where(empty, -1.0, mean), size=3, mode="constant", cval=-1.0)
        mean = np.where(empty, np.where(filled >= 0, filled, np.nan), mean)
    penalised = mean * (1 - S.penalty_for_density(density))
    final = S.calibrate(penalised).astype(np.float32)
    final[np.isnan(penalised)] = np.nan
    stats = {
        "nodes": int(g.n_nodes),
        "cells": int(w * h),
        "cellsWithData": int(np.isfinite(final).sum()),
        "pois": {c: int(len(p)) for c, p in pois.items()},
        "seconds": round(time.time() - t0),
    }
    return ScoreGrid(crs, float(x0), float(y0), cell, final), stats


def band_polygons(grid: ScoreGrid, step: int = BAND):
    """Yield (band, shapely geometry in lon/lat) for each band >= step."""
    import rasterio.features
    import shapely
    from affine import Affine
    from shapely.geometry import shape

    s = np.nan_to_num(grid.score, nan=0.0)
    band = (np.minimum(np.floor(s / step) * step, 100 - step)).astype(np.uint8)
    # rasterio wants row 0 at the top
    band_n = band[::-1].copy()
    h = band.shape[0]
    transform = Affine(grid.cell, 0, grid.x0, 0, -grid.cell, grid.y0 + h * grid.cell)
    tr = Transformer.from_crs(grid.crs, "EPSG:4326", always_xy=True)
    for geom, v in rasterio.features.shapes(band_n, mask=band_n >= step, transform=transform, connectivity=4):
        poly = shape(geom)
        poly = shapely.transform(poly, lambda c: np.column_stack(tr.transform(c[:, 0], c[:, 1])))
        yield int(v), poly


def write_pmtiles(grid: ScoreGrid, out: Path) -> dict[int, int]:
    from shapely.geometry import mapping

    return write_band_features(
        ({"type": "Feature", "properties": {"s": v}, "geometry": mapping(poly)} for v, poly in band_polygons(grid)), out
    )


def write_band_features(features, out: Path) -> dict[int, int]:
    """Write band polygons (GeoJSON features with property ``s``) with tippecanoe; returns
    the number of polygons per band."""
    counts: dict[int, int] = {}
    with tempfile.NamedTemporaryFile("w", suffix=".geojsonseq", delete=False) as tmp:
        for f in features:
            v = f["properties"]["s"]
            counts[v] = counts.get(v, 0) + 1
            tmp.write(json.dumps(f, separators=(",", ":")) + "\n")
    out.unlink(missing_ok=True)
    if not counts:
        Path(tmp.name).unlink()
        raise RuntimeError("no walkability bands of 10 or more: does this extract contain shops and amenities?")
    subprocess.run(
        ["tippecanoe", "-q", "-o", str(out), "-l", "walk", f"-Z{MIN_ZOOM}", f"-z{MAX_ZOOM}",
         "--detect-shared-borders", "--no-feature-limit", "--no-tile-size-limit",
         "--no-tiny-polygon-reduction", "--buffer=8", "-P", tmp.name],
        check=True,
    )
    Path(tmp.name).unlink()
    return dict(sorted(counts.items()))


def grid_cells(bbox: tuple[float, float, float, float], cell: float = CELL_M) -> float:
    """About how many cells one grid over ``bbox`` would have."""
    mid = np.radians((bbox[1] + bbox[3]) / 2)
    w = (bbox[2] - bbox[0]) * 111_320 * max(np.cos(mid), 0.05)
    h = (bbox[3] - bbox[1]) * 110_574
    return (w / cell) * (h / cell)


def chunk_boxes(bbox: tuple[float, float, float, float], lon: float = CHUNK_LON, lat: float = CHUNK_LAT):
    """The region's box cut into chunks of ``lon`` x ``lat`` degrees, west to east, south to north."""
    w, s, e, n = bbox
    xs = list(np.arange(w, e, lon)) + [e]
    ys = list(np.arange(s, n, lat)) + [n]
    return [(float(x0), float(y0), float(x1), float(y1)) for y0, y1 in zip(ys, ys[1:]) for x0, x1 in zip(xs, xs[1:])]


def subgraph(g: Graph, keep: np.ndarray) -> Graph:
    """The nodes in ``keep`` (a mask) and the edges between them, renumbered."""
    new = np.full(g.n_nodes, -1, dtype=np.int64)
    new[keep] = np.arange(int(keep.sum()))
    e = keep[g.src] & keep[g.dst]
    return Graph(lon=g.lon[keep], lat=g.lat[keep], flags=g.flags[keep], src=new[g.src[e]], dst=new[g.dst[e]],
                 seconds=g.seconds[e], cls=g.cls[e])


def chunked_band_features(g: Graph, pois: dict[str, np.ndarray], bbox: tuple[float, float, float, float]):
    """Band polygons (GeoJSON features) for a region built in chunks; also returns the stats."""
    import shapely
    from shapely.geometry import box, mapping

    stats = {"nodes": int(g.n_nodes), "cells": 0, "cellsWithData": 0, "chunks": 0,
             "pois": {c: int(len(p)) for c, p in pois.items()}}
    t0 = time.time()

    def features():
        for inner in chunk_boxes(bbox, CHUNK_LON, CHUNK_LAT):
            mid = np.radians((inner[1] + inner[3]) / 2)
            dlat = CHUNK_MARGIN_M / 110_574
            dlon = CHUNK_MARGIN_M / (111_320 * max(np.cos(mid), 0.05))
            outer = (inner[0] - dlon, inner[1] - dlat, inner[2] + dlon, inner[3] + dlat)
            keep = (g.lon >= outer[0]) & (g.lon <= outer[2]) & (g.lat >= outer[1]) & (g.lat <= outer[3])
            if keep.sum() < 2:
                continue
            sub = subgraph(g, keep)
            sub_pois = {c: p[(p[:, 0] >= outer[0]) & (p[:, 0] <= outer[2]) & (p[:, 1] >= outer[1]) & (p[:, 1] <= outer[3])]
                        if len(p) else p for c, p in pois.items()}
            grid, st = score_grid(sub, sub_pois, outer)
            stats["cells"] += st["cells"]
            stats["cellsWithData"] += st["cellsWithData"]
            stats["chunks"] += 1
            clip = box(*inner)
            for v, poly in band_polygons(grid):
                part = shapely.intersection(poly, clip)
                if not part.is_empty and part.area > 0:
                    yield {"type": "Feature", "properties": {"s": v}, "geometry": mapping(part)}
            log.info("walkability: chunk %s: %d nodes", tuple(round(c, 1) for c in inner), int(keep.sum()))
        stats["seconds"] = round(time.time() - t0)

    return features(), stats


def walk_graph(pbf: Path) -> Graph:
    filtered = prefilter_highways(pbf, pbf.with_name(pbf.name.replace(".osm.pbf", "") + ".highways.osm.pbf"))
    return build_graph(read_ways(filtered), "walk", 250.0)


def build_walkability(pbf: Path, out_dir: Path, bbox: tuple[float, float, float, float] | None = None) -> dict:
    g = walk_graph(pbf)
    pois = extract_pois(pbf)
    out_dir.mkdir(parents=True, exist_ok=True)
    whole = bbox or (float(g.lon.min()), float(g.lat.min()), float(g.lon.max()), float(g.lat.max()))
    if grid_cells(whole) > MAX_CELLS:
        log.info("walkability: %.1e cells in one grid: building in chunks", grid_cells(whole))
        features, stats = chunked_band_features(g, pois, whole)
        counts = write_band_features(features, out_dir / "walkability.pmtiles")
    else:
        grid, stats = score_grid(g, pois, bbox)
        np.savez_compressed(out_dir / "walkability-grid.npz", score=grid.score, crs=grid.crs, x0=grid.x0, y0=grid.y0, cell=grid.cell)
        counts = write_pmtiles(grid, out_dir / "walkability.pmtiles")
    meta = {
        "file": "walkability.pmtiles",
        "layer": "walk",
        "minzoom": MIN_ZOOM,
        "maxzoom": MAX_ZOOM,
        "step": BAND,
        "cellM": CELL_M,
        "note": "An open walkability score (0–100) from OpenStreetMap: walking distance to everyday places "
        "(shops, food, cafés, parks, schools, banks, libraries, entertainment), less a little where streets "
        "are poorly connected. Calibrated so it reads like Walk Score®: 70+ very walkable, 90+ a walker's paradise.",
        "bands": counts,
        "stats": stats,
    }
    (out_dir / "walkability-meta.json").write_text(json.dumps(meta, indent=1))
    return meta


def clip_grid(grid: ScoreGrid, bbox: tuple[float, float, float, float]) -> ScoreGrid:
    """The part of a grid covering a lon/lat box (for small test regions)."""
    tr = Transformer.from_crs("EPSG:4326", grid.crs, always_xy=True)
    xs, ys = tr.transform([bbox[0], bbox[2], bbox[0], bbox[2]], [bbox[1], bbox[1], bbox[3], bbox[3]])
    i0 = max(0, int(np.floor((min(xs) - grid.x0) / grid.cell)))
    j0 = max(0, int(np.floor((min(ys) - grid.y0) / grid.cell)))
    i1 = min(grid.score.shape[1], int(np.ceil((max(xs) - grid.x0) / grid.cell)))
    j1 = min(grid.score.shape[0], int(np.ceil((max(ys) - grid.y0) / grid.cell)))
    return ScoreGrid(grid.crs, grid.x0 + i0 * grid.cell, grid.y0 + j0 * grid.cell, grid.cell, grid.score[j0:j1, i0:i1].copy())


def load_grid(path: Path) -> ScoreGrid:
    z = np.load(path)
    return ScoreGrid(str(z["crs"]), float(z["x0"]), float(z["y0"]), float(z["cell"]), z["score"])
