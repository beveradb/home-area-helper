"""Which Spanish municipalities have their doors numbered in OpenStreetMap (2026-12-08).

The search corpus holds two municipalities out of the address index (``HELD_OUT_MUNICIPALITIES``
in ``hah/regions/es.py``); their addresses must then be found from OpenStreetMap alone. Where OSM
has no house numbers the answer can only be the street, hundreds of metres from the door, and the
corpus measures OSM's coverage rather than the search. This counts, per municipality (INE code),
the share of CartoCiudad's doors that OSM numbers too (the same number within 60 m), to choose
held-out municipalities where OSM has the numbers. Run on the builder (it needs the extract):

    uv run python scripts/es_osm_address_coverage.py > es-coverage.tsv
"""

from __future__ import annotations

import csv
import gzip
import math
import sys
from collections import Counter, defaultdict

import osmium

sys.path.insert(0, ".")
from hah.regions import es  # noqa: E402
from hah.sources import cache_dir  # noqa: E402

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
    # the whole extract, not clipped: every door is inside Spain anyway
    h.apply_file(str(cache_dir() / es.OSM_ES.key), locations=True, idx="flex_mem")
    print(f"# OSM numbered points: {sum(len(v) for v in h.cells.values())}", file=sys.stderr)
    total: Counter = Counter()
    hit: Counter = Counter()
    city: dict[str, str] = {}
    with gzip.open(cache_dir() / es.CARTOCIUDAD.key, "rt", encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            mun, num = r["ine_mun"], r["number"].strip().lower()
            lon, lat = float(r["lon"]), float(r["lat"])
            total[mun] += 1
            city.setdefault(mun, r["city"])
            cx, cy = int(lon // CELL), int(lat // CELL)
            k = 111_000 * math.cos(math.radians(lat))
            found = False
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    for n, x, y in h.cells.get((cx + dx, cy + dy), ()):
                        if n == num and math.hypot((x - lon) * k, (y - lat) * 111_000) <= 60:
                            found = True
                            break
                    if found:
                        break
                if found:
                    break
            hit[mun] += found
    print("ine_mun\tcity\tdoors\tshare_in_osm")
    for mun, n in sorted(total.items(), key=lambda kv: -kv[1]):
        print(f"{mun}\t{city[mun]}\t{n}\t{hit[mun] / n:.3f}")


if __name__ == "__main__":
    main()
