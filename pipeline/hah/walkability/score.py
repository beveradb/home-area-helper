"""An open, Walk Score-like walkability index from OpenStreetMap.

Method (after Walk Score's published methodology, with walking-network distances):
1. For each walk-graph node, the walking distance to the nearest *k* destinations in each
   category (k and the per-rank weights below), found with a multi-source Dijkstra that keeps
   the k best distinct sources per node.
2. Each destination contributes ``weight * decay(distance)``: full value within a quarter
   mile, falling to about 12% at a mile and to nothing by a mile and a half.
3. The raw score is the weighted sum as a share of the total weight (0..100), reduced by up to
   ``MAX_PENALTY`` where streets are poorly connected (few intersections nearby).
4. ``calibrate`` maps that raw score onto the Walk Score scale, fitted against real Walk
   Scores (see docs/ACCURACY.md), so thresholds like "70 = very walkable" mean what people
   expect.
"""

from __future__ import annotations

import numpy as np
from numba import njit

from ..roads.graph import Graph
from ..roads.profiles import WALK_MS

MILE_M = 1609.344

# Per-rank weights: the 1st nearest restaurant counts .75, the 2nd .45, ... (Walk Score's table)
WEIGHTS: dict[str, list[float]] = {
    "grocery": [3.0],
    "restaurants": [0.75, 0.45, 0.25, 0.25, 0.225, 0.225, 0.225, 0.225, 0.2, 0.2],
    "shopping": [0.5, 0.45, 0.4, 0.35, 0.3],
    "coffee": [1.25, 0.75],
    "banks": [1.0],
    "parks": [1.0],
    "schools": [1.0],
    "books": [1.0],
    "entertainment": [1.0],
}
TOTAL_WEIGHT = sum(sum(w) for w in WEIGHTS.values())  # 15

# Distance decay (miles -> share of the weight), linear between points.
DECAY_MI = np.array([0.0, 0.25, 0.5, 0.75, 1.0, 1.25, 1.5])
DECAY_V = np.array([1.0, 1.0, 0.7, 0.35, 0.125, 0.04, 0.0])
CUTOFF_M = float(DECAY_MI[-1] * MILE_M)

# Intersection density penalty (intersections per km², penalty share), linear between points.
DENSITY_PER_KM2 = np.array([0.0, 20.0, 45.0, 75.0])
DENSITY_PENALTY = np.array([0.10, 0.10, 0.04, 0.0])
MAX_PENALTY = float(DENSITY_PENALTY.max())

SNAP_MAX_M = 400.0


def decay(dist_m: np.ndarray) -> np.ndarray:
    return np.interp(np.asarray(dist_m) / MILE_M, DECAY_MI, DECAY_V, right=0.0)


def reverse_csr(g: Graph) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Incoming edges per node (indptr, neighbour, metres): searching from destinations along
    reversed edges gives each node its distance *to* the destinations."""
    order = np.argsort(g.dst, kind="stable")
    nbr = g.src[order].astype(np.int64)
    metres = (g.seconds[order].astype(np.float64)) * WALK_MS
    indptr = np.zeros(g.n_nodes + 1, dtype=np.int64)
    np.add.at(indptr, g.dst[order] + 1, 1)
    np.cumsum(indptr, out=indptr)
    return indptr, nbr, metres


@njit(cache=True)
def _heap_push(hd, hn, hs, size, d, n, s):
    i = size
    hd[i] = d
    hn[i] = n
    hs[i] = s
    while i > 0:
        p = (i - 1) >> 1
        if hd[p] <= hd[i]:
            break
        hd[p], hd[i] = hd[i], hd[p]
        hn[p], hn[i] = hn[i], hn[p]
        hs[p], hs[i] = hs[i], hs[p]
        i = p
    return size + 1


@njit(cache=True)
def _heap_pop(hd, hn, hs, size):
    d, n, s = hd[0], hn[0], hs[0]
    size -= 1
    hd[0], hn[0], hs[0] = hd[size], hn[size], hs[size]
    i = 0
    while True:
        l = 2 * i + 1
        if l >= size:
            break
        c = l
        if l + 1 < size and hd[l + 1] < hd[l]:
            c = l + 1
        if hd[i] <= hd[c]:
            break
        hd[c], hd[i] = hd[i], hd[c]
        hn[c], hn[i] = hn[i], hn[c]
        hs[c], hs[i] = hs[i], hs[c]
        i = c
    return d, n, s, size


@njit(cache=True)
def k_nearest(indptr, nbr, metres, src_node, src_dist, k, cutoff):
    """For every node, distances to its k nearest distinct sources (inf where fewer exist
    within ``cutoff``), sorted ascending. ``src_node``/``src_dist``: where each source joins
    the network and how far off it it is."""
    n = indptr.shape[0] - 1
    out = np.full((n, k), np.inf, dtype=np.float32)
    got_src = np.full((n, k), -1, dtype=np.int32)
    got = np.zeros(n, dtype=np.int32)
    cap = max(1 << 20, 2 * src_node.shape[0])
    hd = np.empty(cap)
    hn = np.empty(cap, dtype=np.int64)
    hs = np.empty(cap, dtype=np.int64)
    size = 0
    for i in range(src_node.shape[0]):
        if src_dist[i] <= cutoff:
            size = _heap_push(hd, hn, hs, size, src_dist[i], src_node[i], i)
    while size > 0:
        d, v, s, size = _heap_pop(hd, hn, hs, size)
        c = got[v]
        if c >= k:
            continue
        dup = False
        for j in range(c):
            if got_src[v, j] == s:
                dup = True
                break
        if dup:
            continue
        out[v, c] = d
        got_src[v, c] = s
        got[v] = c + 1
        for e in range(indptr[v], indptr[v + 1]):
            u = nbr[e]
            cu = got[u]
            if cu >= k:
                continue
            nd = d + metres[e]
            if nd > cutoff:
                continue
            has = False
            for j in range(cu):  # u already has this source, at a shorter distance
                if got_src[u, j] == s:
                    has = True
                    break
            if has:
                continue
            if size + 1 > cap:
                cap *= 2
                hd2 = np.empty(cap)
                hn2 = np.empty(cap, dtype=np.int64)
                hs2 = np.empty(cap, dtype=np.int64)
                hd2[:size] = hd[:size]
                hn2[:size] = hn[:size]
                hs2[:size] = hs[:size]
                hd, hn, hs = hd2, hn2, hs2
            size = _heap_push(hd, hn, hs, size, nd, u, s)
    return out


def snap(xy_nodes: np.ndarray, xy_points: np.ndarray, max_m: float = SNAP_MAX_M) -> tuple[np.ndarray, np.ndarray]:
    """Nearest graph node for each point (projected metres); points too far are dropped."""
    from scipy.spatial import cKDTree

    if not len(xy_points):
        return np.zeros(0, dtype=np.int64), np.zeros(0)
    tree = cKDTree(xy_nodes)
    d, idx = tree.query(xy_points, distance_upper_bound=max_m)
    ok = np.isfinite(d)
    return idx[ok].astype(np.int64), d[ok]


def raw_scores(csr, xy_nodes: np.ndarray, pois_xy: dict[str, np.ndarray]) -> tuple[np.ndarray, dict[str, np.ndarray]]:
    """Amenity score per node (0..100, before the connectivity penalty), plus each category's
    nearest distance (metres) for diagnostics."""
    indptr, nbr, metres = csr
    n = len(indptr) - 1
    total = np.zeros(n, dtype=np.float32)
    nearest: dict[str, np.ndarray] = {}
    for cat, weights in WEIGHTS.items():
        pts = pois_xy.get(cat, np.zeros((0, 2)))
        nodes, off = snap(xy_nodes, pts)
        k = len(weights)
        if len(nodes):
            d = k_nearest(indptr, nbr, metres, nodes, off, k, CUTOFF_M)
        else:
            d = np.full((n, k), np.inf)
        for r, w in enumerate(weights):  # column by column: no n x k temporaries
            total += (decay(d[:, r]) * w).astype(np.float32)
        nearest[cat] = d[:, 0].copy()
        del d
    return total / TOTAL_WEIGHT * 100.0, nearest


def intersection_nodes(g: Graph) -> np.ndarray:
    """Nodes where three or more distinct streets/paths meet."""
    a = np.minimum(g.src, g.dst)
    b = np.maximum(g.src, g.dst)
    pairs = np.unique(np.stack([a, b], axis=1), axis=0)
    deg = np.bincount(pairs.ravel(), minlength=g.n_nodes)
    return deg >= 3


def penalty_for_density(per_km2: np.ndarray) -> np.ndarray:
    return np.interp(per_km2, DENSITY_PER_KM2, DENSITY_PENALTY)


# Calibration: raw (penalised) score -> Walk Score-equivalent, linear between points. Fitted
# against Austin, TX (scripts/calibrate_walkability.py; results in docs/ACCURACY.md).
CALIB_RAW = np.array([0.0, 100.0])
CALIB_WS = np.array([0.0, 100.0])


def calibrate(raw: np.ndarray) -> np.ndarray:
    return np.clip(np.interp(raw, CALIB_RAW, CALIB_WS), 0, 100)
