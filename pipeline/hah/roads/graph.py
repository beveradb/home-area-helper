"""Turn the ways a mode can use into a compact directed graph (vectorised with numpy).

Graph nodes are way ends, nodes shared by two or more usable ways (junctions) and, for
walk/cycle, extra existing OSM points so no edge is much longer than ``split_m``; that keeps
off-network spreading realistic along long paths. Shape points in between are dropped and
their length folded into the edge.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .extract import WaySet
from .profiles import CLASSES

EARTH_R = 6_371_008.8
NO_PARK = {CLASSES["motorway"], CLASSES["link"]}  # drive: can't stop and walk off here


@dataclass
class Graph:
    lon: np.ndarray  # float64[n]
    lat: np.ndarray  # float64[n]
    flags: np.ndarray  # uint8[n], bit0 = can start/finish here (snap target, spread on foot)
    src: np.ndarray  # int64[m]
    dst: np.ndarray  # int64[m]
    seconds: np.ndarray  # float32[m] free-flow travel time src -> dst
    cls: np.ndarray  # uint8[m]

    @property
    def n_nodes(self) -> int:
        return len(self.lon)

    @property
    def n_edges(self) -> int:
        return len(self.src)


def haversine(lon1, lat1, lon2, lat2):
    p1, p2 = np.radians(lat1), np.radians(lat2)
    dphi = p2 - p1
    dl = np.radians(lon2 - lon1)
    a = np.sin(dphi / 2) ** 2 + np.cos(p1) * np.cos(p2) * np.sin(dl / 2) ** 2
    return 2 * EARTH_R * np.arcsin(np.sqrt(np.minimum(a, 1.0)))


def build_graph(ways: WaySet, mode: str, split_m: float | None) -> Graph:
    mw = ways.modes[mode]
    sel = np.nonzero(mw.usable)[0]
    lengths = (ways.way_start[1:] - ways.way_start[:-1])[sel]
    total = int(lengths.sum())
    way_of_pt = np.repeat(np.arange(len(sel)), lengths)  # index into sel
    first_pt = np.repeat(np.cumsum(lengths) - lengths, lengths)
    offset = np.arange(total) - first_pt
    pt = ways.way_start[sel][way_of_pt] + offset

    refs = ways.refs[pt]
    lon, lat = ways.lon[pt], ways.lat[pt]

    # cumulative distance along each way
    seg = np.zeros(total)
    same_way = way_of_pt[1:] == way_of_pt[:-1]
    seg[1:] = np.where(same_way, haversine(lon[:-1], lat[:-1], lon[1:], lat[1:]), 0.0)
    cum = np.cumsum(seg)
    way_first = np.cumsum(lengths) - lengths  # position of each way's first point
    cum -= np.repeat(cum[way_first], lengths)  # distance from the start of its own way

    _, inv, counts = np.unique(refs, return_inverse=True, return_counts=True)
    is_first = offset == 0
    is_last = offset == np.repeat(lengths - 1, lengths)
    is_node = (counts[inv] > 1) | is_first | is_last
    if split_m:
        bucket = np.floor(cum / split_m)
        changed = np.zeros(total, dtype=bool)
        changed[1:] = same_way & (bucket[1:] != bucket[:-1])
        is_node |= changed

    idx = np.nonzero(is_node)[0]
    pair = way_of_pt[idx[:-1]] == way_of_pt[idx[1:]]
    a, b = idx[:-1][pair], idx[1:][pair]
    length = cum[b] - cum[a]
    w = sel[way_of_pt[a]]  # original way index of each segment

    node_refs, node_of = np.unique(refs[idx], return_inverse=True)
    # map point position -> graph node index
    pos_to_node = np.full(total, -1, dtype=np.int64)
    pos_to_node[idx] = node_of
    na, nb = pos_to_node[a], pos_to_node[b]
    keep = na != nb
    na, nb, length, w = na[keep], nb[keep], length[keep], w[keep]

    secs = (length / mw.speed[w]).astype(np.float32)
    cls = mw.cls[w]
    fwd, bwd = mw.forward[w], mw.backward[w]
    src = np.concatenate([na[fwd], nb[bwd]])
    dst = np.concatenate([nb[fwd], na[bwd]])
    seconds = np.concatenate([secs[fwd], secs[bwd]])
    ecls = np.concatenate([cls[fwd], cls[bwd]])

    # de-duplicate parallel edges, keeping the fastest
    order = np.lexsort((seconds, dst, src))
    src, dst, seconds, ecls = src[order], dst[order], seconds[order], ecls[order]
    uniq = np.ones(len(src), dtype=bool)
    uniq[1:] = (src[1:] != src[:-1]) | (dst[1:] != dst[:-1])
    src, dst, seconds, ecls = src[uniq], dst[uniq], seconds[uniq], ecls[uniq]

    n = len(node_refs)
    node_lon = np.zeros(n)
    node_lat = np.zeros(n)
    node_lon[pos_to_node[idx]] = lon[idx]
    node_lat[pos_to_node[idx]] = lat[idx]

    flags = np.zeros(n, dtype=np.uint8)
    parkable = ~np.isin(ecls & 0x7F, list(NO_PARK)) if mode == "drive" else np.ones(len(src), dtype=bool)
    flags[src[parkable]] = 1
    flags[dst[parkable]] = 1
    return Graph(node_lon, node_lat, flags, src, dst, seconds, ecls)
