"""Tiled binary road graphs ("HAHR" v1), read by engine/src/roads.ts.

Each tile holds the graph nodes located inside one Web Mercator tile at zoom ``z`` and every
edge whose *destination* is one of those nodes, as an incoming-edge CSR. The engine searches
backwards from a target (arrive-by), so for node v it needs the edges u -> v. Sources in other
tiles are referenced through a per-tile foreign table.

Layout (little-endian; all u32 arrays before u16/u8 so typed-array views stay aligned)::

    char[4] "HAHR" | u8 version=1 | u8 mode (0 walk, 1 cycle, 2 drive) | u8 z | u8 reserved
    u32 x | u32 y | u32 nNodes | u32 nEdges | u32 nForeign
    i32  lonE6[nNodes]       | i32 latE6[nNodes]
    u32  inOffset[nNodes+1]  (edges into node v are inOffset[v] .. inOffset[v+1]-1)
    u32  srcRef[nEdges]      (bit 31 clear: local node index; set: index into foreign table)
    u32  foreignTile[nForeign] ((x << 16) | y, same zoom) | u32 foreignIndex[nForeign]
    u16  costDs[nEdges]      (free-flow seconds * 10, max 65535)
    u8   cls[nEdges]         (road class, bit 0x80 = low speed limit)
    u8   flags[nNodes]       (bit 0 = can start/finish here)
"""

from __future__ import annotations

import math
import shutil
import struct
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from .graph import Graph

MAGIC = b"HAHR"
VERSION = 1
MODE_CODES = {"walk": 0, "cycle": 1, "drive": 2}
HEADER = struct.Struct("<4sBBBBIIIII")
FOREIGN_BIT = 0x8000_0000
MAX_COST_DS = 65535


def lonlat_to_tile(lon: np.ndarray, lat: np.ndarray, z: int) -> tuple[np.ndarray, np.ndarray]:
    n = 2**z
    x = np.floor((lon + 180.0) / 360.0 * n).astype(np.int64)
    lat_r = np.radians(np.clip(lat, -85.0511, 85.0511))
    y = np.floor((1.0 - np.log(np.tan(lat_r) + 1.0 / np.cos(lat_r)) / math.pi) / 2.0 * n).astype(np.int64)
    return np.clip(x, 0, n - 1), np.clip(y, 0, n - 1)


@dataclass
class TileStats:
    tiles: int
    nodes: int
    edges: int
    bytes: int
    max_tile_bytes: int


MAX_TILE_NODES = 1 << 22  # engine addresses nodes as slot * 2^22 + local index


def write_tiles(g: Graph, mode: str, z: int, out_dir: Path) -> TileStats:
    # start clean: stale tiles from an earlier build would be published alongside new ones
    shutil.rmtree(out_dir / mode, ignore_errors=True)
    tx, ty = lonlat_to_tile(g.lon, g.lat, z)
    tile_key = (tx << 16) | ty
    # local index of each node within its tile (nodes sorted by tile, stable)
    order = np.argsort(tile_key, kind="stable")
    sorted_keys = tile_key[order]
    starts = np.flatnonzero(np.r_[True, sorted_keys[1:] != sorted_keys[:-1]])
    local = np.empty(g.n_nodes, dtype=np.int64)
    run_start = np.repeat(starts, np.diff(np.r_[starts, g.n_nodes]))
    local[order] = np.arange(g.n_nodes) - run_start

    cost = np.minimum(np.round(g.seconds * 10.0), MAX_COST_DS).astype(np.uint16)
    edge_tile = tile_key[g.dst]
    e_order = np.lexsort((local[g.dst], edge_tile))
    e_keys = edge_tile[e_order]
    e_starts = np.flatnonzero(np.r_[True, e_keys[1:] != e_keys[:-1]]) if len(e_keys) else np.array([], dtype=np.int64)
    e_bounds = dict(zip(e_keys[e_starts].tolist(), zip(e_starts.tolist(), np.r_[e_starts[1:], len(e_keys)].tolist())))

    total_bytes, max_bytes, n_tiles = 0, 0, 0
    for i, s in enumerate(starts):
        e = starts[i + 1] if i + 1 < len(starts) else g.n_nodes
        key = int(sorted_keys[s])
        nodes = order[s:e]  # global ids, in local-index order
        if len(nodes) >= MAX_TILE_NODES:
            raise ValueError(f"tile {key >> 16}/{key & 0xFFFF} has {len(nodes)} nodes; use a higher zoom for {mode}")
        x, y = key >> 16, key & 0xFFFF
        es, ee = e_bounds.get(key, (0, 0))
        edges = e_order[es:ee]
        dst_local = local[g.dst[edges]]
        in_offset = np.zeros(len(nodes) + 1, dtype=np.uint32)
        np.add.at(in_offset, dst_local + 1, 1)
        in_offset = np.cumsum(in_offset, dtype=np.uint32)

        src = g.src[edges]
        src_key = tile_key[src]
        is_foreign = src_key != key
        src_ref = local[src].astype(np.uint32)
        f_pairs = np.stack([src_key[is_foreign], local[src[is_foreign]]], axis=1) if is_foreign.any() else np.zeros((0, 2), np.int64)
        f_uniq, f_inv = np.unique(f_pairs, axis=0, return_inverse=True) if len(f_pairs) else (f_pairs, np.zeros(0, np.int64))
        src_ref[is_foreign] = (f_inv.reshape(-1).astype(np.uint32)) | np.uint32(FOREIGN_BIT)

        blob = b"".join(
            [
                HEADER.pack(MAGIC, VERSION, MODE_CODES[mode], z, 0, x, y, len(nodes), len(edges), len(f_uniq)),
                np.round(g.lon[nodes] * 1e6).astype("<i4").tobytes(),
                np.round(g.lat[nodes] * 1e6).astype("<i4").tobytes(),
                in_offset.astype("<u4").tobytes(),
                src_ref.astype("<u4").tobytes(),
                f_uniq[:, 0].astype("<u4").tobytes() if len(f_uniq) else b"",
                f_uniq[:, 1].astype("<u4").tobytes() if len(f_uniq) else b"",
                cost[edges].astype("<u2").tobytes(),
                g.cls[edges].astype("u1").tobytes(),
                g.flags[nodes].astype("u1").tobytes(),
            ]
        )
        path = out_dir / mode / str(z) / str(x) / f"{y}.bin"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(blob)
        total_bytes += len(blob)
        max_bytes = max(max_bytes, len(blob))
        n_tiles += 1
    return TileStats(n_tiles, g.n_nodes, g.n_edges, total_bytes, max_bytes)


@dataclass
class Tile:
    mode: int
    z: int
    x: int
    y: int
    lon: np.ndarray
    lat: np.ndarray
    in_offset: np.ndarray
    src_ref: np.ndarray
    foreign_tile: np.ndarray
    foreign_index: np.ndarray
    cost_ds: np.ndarray
    cls: np.ndarray
    flags: np.ndarray


def read_tile(data: bytes) -> Tile:
    magic, ver, mode, z, _, x, y, n, m, f = HEADER.unpack_from(data, 0)
    if magic != MAGIC or ver != VERSION:
        raise ValueError("not a HAHR v1 tile")
    off = HEADER.size

    def take(dtype: str, count: int) -> np.ndarray:
        nonlocal off
        arr = np.frombuffer(data, dtype=dtype, count=count, offset=off)
        off += arr.nbytes
        return arr

    lon = take("<i4", n) / 1e6
    lat = take("<i4", n) / 1e6
    in_offset = take("<u4", n + 1)
    src_ref = take("<u4", m)
    ft = take("<u4", f)
    fi = take("<u4", f)
    cost = take("<u2", m)
    cls = take("u1", m)
    flags = take("u1", n)
    if off != len(data):
        raise ValueError(f"tile has {len(data) - off} trailing bytes")
    return Tile(mode, z, x, y, lon, lat, in_offset, src_ref, ft, fi, cost, cls, flags)
