"""Which Italian communes have their doors numbered in OpenStreetMap (2026-12-10): the same count
as ``mx_osm_address_coverage.py``, per commune (ISTAT code: what ``HOLD_OUT`` in
``hah/regions/it.py`` holds out), over ANNCSU's numbers with coordinates. Run on the builder:

    uv run python scripts/it_osm_address_coverage.py > it-coverage.tsv
"""

from __future__ import annotations

import csv
import math
import sys
from collections import Counter, defaultdict

import osmium

sys.path.insert(0, ".")
from hah.regions import it  # noqa: E402
from hah.sources import fetch  # noqa: E402

CELL = 0.005  # degrees: about 400 x 550 m


class Numbers(osmium.SimpleHandler):
    def __init__(self) -> None:
        super().__init__()
        self.cells: dict[tuple[int, int], list[tuple[str, float, float]]] = defaultdict(list)

    def _add(self, tags, lon: float, lat: float) -> None:
        n = tags.get("addr:housenumber")
        if n:
            self.cells[(int(lon // CELL), int(lat // CELL))].append((n.strip().lower(), lon, lat))

    def node(self, n) -> None:
        if "addr:housenumber" in n.tags and n.location.valid():
            self._add(n.tags, n.location.lon, n.location.lat)

    def way(self, w) -> None:
        if "addr:housenumber" in w.tags:
            pts = [(x.lon, x.lat) for x in w.nodes if x.location.valid()]
            if pts:
                self._add(w.tags, sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts))


def main() -> None:
    h = Numbers()
    h.apply_file(str(fetch(it.OSM_IT)), locations=True, idx="flex_mem")
    print(f"# OSM numbered points: {sum(len(v) for v in h.cells.values())}", file=sys.stderr)
    total: Counter = Counter()
    hit: Counter = Counter()
    city: dict[str, str] = {}
    with open(it.make_addresses(), encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            com, num = r["COMMUNE"], r["NUMBER"].strip().lower()
            lon, lat = float(r["LON"]), float(r["LAT"])
            total[com] += 1
            city.setdefault(com, r["CITY"])
            cx, cy = int(lon // CELL), int(lat // CELL)
            k = 111_000 * math.cos(math.radians(lat))
            found = any(n == num and math.hypot((x - lon) * k, (y - lat) * 111_000) <= 60
                        for dx in (-1, 0, 1) for dy in (-1, 0, 1) for n, x, y in h.cells.get((cx + dx, cy + dy), ()))
            hit[com] += found
    print("commune\tcity\tnumbers\tshare_in_osm")
    for com, n in sorted(total.items(), key=lambda kv: -hit[kv[0]] / kv[1] if kv[1] >= 5000 else 1):
        print(f"{com}\t{city[com]}\t{n}\t{hit[com] / n:.3f}")


if __name__ == "__main__":
    main()
