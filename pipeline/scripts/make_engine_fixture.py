"""Generate engine/test/fixtures/tiny: HAHR tiles from tests/fixtures/osm/tiny.osm plus
expected arrive-by times from a plain-Python Dijkstra, so the TypeScript engine is checked
against an independent implementation. Re-run after changing the tile format."""

import heapq
import json
import shutil
from pathlib import Path

import numpy as np

from hah.roads.extract import read_ways
from hah.roads.graph import build_graph
from hah.roads.tiles import write_tiles

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "engine/test/fixtures/tiny"
Z = 16  # tiny tiles so the fixture spans several and exercises foreign refs


def reverse_times(g, target: int) -> dict[int, float]:
    incoming: dict[int, list[tuple[int, float]]] = {}
    for s, d, sec in zip(g.src.tolist(), g.dst.tolist(), g.seconds.tolist()):
        incoming.setdefault(d, []).append((s, round(sec * 10) / 10))
    dist = {target: 0.0}
    pq = [(0.0, target)]
    while pq:
        dd, v = heapq.heappop(pq)
        if dd > dist[v]:
            continue
        for u, c in incoming.get(v, []):
            if dd + c < dist.get(u, float("inf")):
                dist[u] = dd + c
                heapq.heappush(pq, (dd + c, u))
    return dist


def main() -> None:
    shutil.rmtree(OUT, ignore_errors=True)
    ways = read_ways(ROOT / "pipeline/tests/fixtures/osm/tiny.osm")
    expected = {"z": Z, "modes": {}}
    for mode, split in (("walk", 50.0), ("drive", None)):
        g = build_graph(ways, mode, split)
        write_tiles(g, mode, Z, OUT / "roads")
        # target: node 3 (-0.25, 52.572)
        target = int(np.flatnonzero((np.abs(g.lon + 0.25) < 1e-7) & (np.abs(g.lat - 52.572) < 1e-7))[0])
        times = reverse_times(g, target)
        expected["modes"][mode] = {
            "target": [-0.25, 52.572],
            "nodes": [
                {"lon": round(float(g.lon[i]), 6), "lat": round(float(g.lat[i]), 6), "seconds": times.get(i)}
                for i in range(g.n_nodes)
            ],
        }
    (OUT / "expected.json").write_text(json.dumps(expected, indent=1))
    print("wrote", OUT)


if __name__ == "__main__":
    main()
