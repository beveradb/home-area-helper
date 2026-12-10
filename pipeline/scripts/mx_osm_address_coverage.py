"""Which Mexican municipalities have their doors numbered in OpenStreetMap (2026-12-09): the same
count as ``pt_osm_address_coverage.py`` (Portugal's), per municipality (``mun``, "State/Municipality":
what ``HELD_OUT`` in ``hah/regions/mx.py`` holds out), over INEGI's doors. Run on the builder, after
``scripts/make_mx_addresses_csv.py``:

    uv run python scripts/mx_osm_address_coverage.py > mx-coverage.tsv
"""

from __future__ import annotations

import csv
import gzip
import math
import sys
from collections import Counter, defaultdict

import osmium

sys.path.insert(0, ".")
from hah.regions import mx  # noqa: E402
from hah.sources import cache_dir, fetch  # noqa: E402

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
    # the whole extract, not clipped: every door is inside Mexico anyway
    h.apply_file(str(fetch(mx.OSM_MX)), locations=True, idx="flex_mem")
    print(f"# OSM numbered points: {sum(len(v) for v in h.cells.values())}", file=sys.stderr)
    total: Counter = Counter()
    hit: Counter = Counter()
    city: dict[str, str] = {}
    with gzip.open(cache_dir() / mx.INEGI_ADDRESSES.key, "rt", encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            mun, num = r["mun"], r["number"].strip().lower()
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
    print("mun\tcity\tdoors\tshare_in_osm")
    for mun, n in sorted(total.items(), key=lambda kv: -hit[kv[0]] / kv[1] if kv[1] >= 2000 else 1):
        print(f"{mun}\t{city[mun]}\t{n}\t{hit[mun] / n:.3f}")


if __name__ == "__main__":
    main()
