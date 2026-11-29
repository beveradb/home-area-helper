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


def write_zone_fixture() -> None:
    """Three zones around the fixture network: an English square, a Welsh square with a
    hole (the hole has no zone), and a Scottish-coded square, so filters can be checked
    across nations with different indicator sets."""
    from hah.zones.build import write_pmtiles

    def sq(x, y, d):
        return [[x, y], [x + d, y], [x + d, y + d], [x, y + d], [x, y]]

    feats = [
        {"type": "Feature", "properties": {"c": "E1", "n": "Eng", "nat": "eng", "overall": 8, "income": 3},
         "geometry": {"type": "Polygon", "coordinates": [sq(-0.2600, 52.5650, 0.0100)]}},
        {"type": "Feature", "properties": {"c": "W1", "n": "Wal", "nat": "wal", "overall": 4, "income": 9, "housing": 7},
         "geometry": {"type": "Polygon", "coordinates": [sq(-0.2500, 52.5650, 0.0100), sq(-0.2470, 52.5680, 0.0040)[::-1]]}},
        {"type": "Feature", "properties": {"c": "S1", "n": "Sco", "nat": "sco", "overall": 10, "housing": 2},
         "geometry": {"type": "Polygon", "coordinates": [sq(-0.2600, 52.5750, 0.0200)]}},
    ]
    write_pmtiles(feats, OUT / "zones.pmtiles")


def write_walk_fixture() -> None:
    """Walkability bands: 80 over the station's block, 40 in a ring around it, and nothing
    (score under 10) beyond."""
    from hah.walkability.build import write_band_features

    def sq(x, y, d):
        return [[x, y], [x + d, y], [x + d, y + d], [x, y + d], [x, y]]

    inner = sq(-0.2540, 52.5690, 0.0080)
    feats = [
        {"type": "Feature", "properties": {"s": 80}, "geometry": {"type": "Polygon", "coordinates": [inner]}},
        {"type": "Feature", "properties": {"s": 40},
         "geometry": {"type": "Polygon", "coordinates": [sq(-0.2600, 52.5650, 0.0200), inner[::-1]]}},
    ]
    write_band_features(feats, OUT / "walkability.pmtiles")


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
    write_zone_fixture()
    write_walk_fixture()
    print("wrote", OUT)


if __name__ == "__main__":
    main()
