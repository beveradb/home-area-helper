"""A country region's clip area: the country plus a margin, as a ring to paste into ``area`` in its
module (``hah/area.py`` says what an area does). For a country whose rectangle takes in a lot of
its neighbours (Norway's holds half of Sweden): ``scripts/make_area.py`` does the same for a US state.

The country's outline (Natural Earth 1:10m, public domain; only the parts whose middle is inside
``--home``, so not Svalbard or overseas territories) is widened by the margin (25 km by default,
measured in an equidistant projection centred on the country) and simplified outwards to at most
``--corners`` corners, so it still holds the whole margin. The neighbours' land inside the margin
stays in: the region's own OSM extract decides what data there is over the border.

Run from pipeline/:

    uv run python scripts/make_country_area.py NOR --home 4,57.5,31.5,71.5
    uv run python scripts/make_country_area.py NOR --home 4,57.5,31.5,71.5 --km 25 --corners 56
"""

from __future__ import annotations

import argparse
import math
import sys

import numpy as np
from pyproj import Transformer
from shapely import force_2d, make_valid
from shapely import transform as _transform
from shapely.geometry import Polygon

sys.path.insert(0, ".")
from scripts.make_overview_map import countries, home_land  # noqa: E402


def transform(fn, geom):
    return _transform(geom, lambda c: np.column_stack(fn(c[:, 0], c[:, 1])))


def area(a3: str, home: tuple[float, float, float, float], km: float, corners: int) -> tuple[Polygon, dict, object]:
    geom = next((g for code, _name, g in countries() if code == a3), None)
    if geom is None:
        raise SystemExit(f"no country {a3} in Natural Earth")
    land = make_valid(home_land(geom, home))
    cx, cy = land.centroid.coords[0]
    proj = f"+proj=aeqd +lat_0={cy} +lon_0={cx} +datum=WGS84 +units=m"
    to_m = Transformer.from_crs("EPSG:4326", proj, always_xy=True).transform
    to_deg = Transformer.from_crs(proj, "EPSG:4326", always_xy=True).transform
    wide = make_valid(transform(to_deg, transform(to_m, land).buffer(km * 1000)))
    if wide.geom_type == "MultiPolygon":
        # islands beyond the margin: one ring round everything (the sea between costs nothing)
        wide = wide.convex_hull if len(wide.geoms) > 8 else make_valid(transform(to_deg, transform(to_m, wide).buffer(60_000).buffer(-60_000)))
        if wide.geom_type == "MultiPolygon":
            wide = wide.convex_hull
    keep = Polygon(wide.exterior)
    tolerance = 0.02
    while True:
        ring = force_2d(keep.buffer(tolerance * 1.2, join_style="mitre").simplify(tolerance, preserve_topology=True))
        ring = Polygon(ring.exterior)
        if len(ring.exterior.coords) - 1 <= corners:
            break
        tolerance *= 1.15
    if not ring.contains(keep):
        raise RuntimeError("the simplified ring lost part of the margin")
    km2 = lambda g: transform(to_m, g).area / 1e6  # noqa: E731
    w, s, e, n = ring.bounds
    info = {"corners": len(ring.exterior.coords) - 1, "tolerance_deg": round(tolerance, 4), "bbox": [round(v, 4) for v in ring.bounds],
            "ring_km2": round(km2(ring)), "box_km2": round(km2(Polygon([(w, s), (e, s), (e, n), (w, n)]))), "country_km2": round(km2(land))}
    return ring, info, land


def main(argv: list[str]) -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("a3", help="Natural Earth ADM0_A3 code (NOR, SWE, FRA)")
    p.add_argument("--home", required=True, help="w,s,e,n: the box the country's home land is in")
    p.add_argument("--km", type=float, default=25)
    p.add_argument("--corners", type=int, default=48)
    a = p.parse_args(argv)
    ring, info, land = area(a.a3, tuple(float(v) for v in a.home.split(",")), a.km, a.corners)
    for k, v in info.items():
        print(f"# {k}: {v}", file=sys.stderr)
    cx, cy = ring.centroid.coords[0]
    away = lambda v, c: (math.ceil if v > c else math.floor)(v * 100) / 100  # noqa: E731
    coords = [[away(x, cx), away(y, cy)] for x, y in ring.exterior.coords[:-1]]
    if not Polygon(coords).is_valid:
        raise RuntimeError("the rounded ring crosses itself: try more or fewer --corners")
    if not Polygon(coords).buffer(0.02).contains(land):
        raise RuntimeError("the rounded ring cuts into the country: try more --corners or a wider --km")
    rows = [coords[i:i + 6] for i in range(0, len(coords), 6)]
    print("[\n" + "\n".join("    " + " ".join(f"[{x}, {y}]," for x, y in row) for row in rows) + "\n]")


if __name__ == "__main__":
    main(sys.argv[1:])
