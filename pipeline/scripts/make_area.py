"""A US state region's clip area: the state plus a margin, as a ring to paste into ``area`` in
its module (``hah/regions/us_tx.py``; ``hah/area.py`` says what an area does).

The state's outline (Census cartographic boundary file, 1:500,000) is widened by the margin
(30 miles by default, measured in metres in the CONUS Albers projection), less any other
country's land (Natural Earth's 1:10m countries, public domain): the US extracts hold nothing
over the border, and a place in Ciudad Juárez is not in Texas's region. The ring is then
simplified outwards, to at most ``--corners`` corners, so it still holds the whole margin.

Run from pipeline/:

    uv run python scripts/make_area.py 48                  # Texas
    uv run python scripts/make_area.py 48 --miles 30 --corners 48

It prints the ring as a Python list, and on stderr: its corners, its bounds (the region's
bbox), how much it overreaches the margin, and which other states it reaches into (each of them
needs its Geofabrik extract in the state's ``extracts``).
"""

from __future__ import annotations

import argparse
import math
import subprocess
import sys

from pyproj import Transformer
import numpy as np
from shapely import force_2d, make_valid
from shapely import transform as _transform
from shapely.geometry import Polygon, shape
from shapely.ops import unary_union

sys.path.insert(0, ".")
from hah.sources import Source, cache_dir, fetch  # noqa: E402
from scripts.make_home_outline import states  # noqa: E402

COUNTRIES = Source(
    key="world/ne_10m_admin_0_countries.zip",
    url="https://naciscdn.org/naturalearth/10m/cultural/ne_10m_admin_0_countries.zip",
    licence="Public domain (Natural Earth terms of use)",
    attribution="Made with Natural Earth",
)
METRES_PER_MILE = 1609.344
TO_M = Transformer.from_crs("EPSG:4326", "EPSG:5070", always_xy=True).transform
TO_DEG = Transformer.from_crs("EPSG:5070", "EPSG:4326", always_xy=True).transform


def transform(fn, geom):
    return _transform(geom, lambda c: np.column_stack(fn(c[:, 0], c[:, 1])))
# Geofabrik's names for the US state extracts, by FIPS code (the lower 48 and DC)
GEOFABRIK = {
    "01": "alabama", "04": "arizona", "05": "arkansas", "06": "california", "08": "colorado", "09": "connecticut",
    "10": "delaware", "11": "district-of-columbia", "12": "florida", "13": "georgia", "16": "idaho", "17": "illinois",
    "18": "indiana", "19": "iowa", "20": "kansas", "21": "kentucky", "22": "louisiana", "23": "maine", "24": "maryland",
    "25": "massachusetts", "26": "michigan", "27": "minnesota", "28": "mississippi", "29": "missouri", "30": "montana",
    "31": "nebraska", "32": "nevada", "33": "new-hampshire", "34": "new-jersey", "35": "new-mexico", "36": "new-york",
    "37": "north-carolina", "38": "north-dakota", "39": "ohio", "40": "oklahoma", "41": "oregon", "42": "pennsylvania",
    "44": "rhode-island", "45": "south-carolina", "46": "south-dakota", "47": "tennessee", "48": "texas", "49": "utah",
    "50": "vermont", "51": "virginia", "53": "washington", "54": "west-virginia", "55": "wisconsin", "56": "wyoming",
}


def foreign_land() -> object:
    """Every country's land but the USA's, in WGS84."""
    zipped = fetch(COUNTRIES)
    dest = cache_dir() / "world/ne_10m_admin_0_countries.geojsonseq"
    if not dest.exists() or dest.stat().st_size == 0:
        tmp = dest.with_suffix(".tmp")
        tmp.unlink(missing_ok=True)
        subprocess.run(["ogr2ogr", "-f", "GeoJSONSeq", str(tmp), f"/vsizip/{zipped}/{zipped.stem}.shp",
                        "-select", "ADM0_A3", "-lco", "COORDINATE_PRECISION=6"], check=True)
        tmp.replace(dest)
    import json

    parts = []
    with open(dest) as f:
        for line in f:
            line = line.strip().lstrip("\x1e")
            if line:
                feature = json.loads(line)
                if feature["properties"]["ADM0_A3"] != "USA":
                    parts.append(shape(feature["geometry"]))
    return make_valid(unary_union([make_valid(g) for g in parts]))


def area(fips: str, miles: float, corners: int) -> tuple[Polygon, dict, object]:
    all_states = states()
    state = make_valid(all_states[fips])
    margin = miles * METRES_PER_MILE
    wide = make_valid(transform(TO_DEG, transform(TO_M, state).buffer(margin)))
    foreign = foreign_land().intersection(wide.buffer(0.5))
    # less the other countries' land, but never the state itself (the two files' borders differ
    # by a few hundred metres)
    keep = unary_union([wide.difference(foreign), state.buffer(0.01)])
    if keep.geom_type == "MultiPolygon":  # crumbs over the border: keep the piece with the state
        keep = max(keep.geoms, key=lambda g: g.intersection(state).area)
    keep = Polygon(keep.exterior)
    tolerance = 0.01
    while True:
        # buffered by more than the tolerance first, so simplifying can't cut into the margin
        ring = force_2d(keep.buffer(tolerance * 1.2, join_style="mitre").simplify(tolerance, preserve_topology=True))
        ring = Polygon(ring.exterior)
        if len(ring.exterior.coords) - 1 <= corners:
            break
        tolerance *= 1.15
    if not ring.contains(keep):
        raise RuntimeError("the simplified ring lost part of the margin")
    km2 = lambda g: transform(TO_M, g).area / 1e6  # noqa: E731
    reaches = sorted(k for k, g in all_states.items() if k != fips and g.intersects(ring) and k in GEOFABRIK)
    info = {
        "corners": len(ring.exterior.coords) - 1,
        "tolerance_deg": round(tolerance, 4),
        "bbox": [round(v, 4) for v in ring.bounds],
        "km2": round(km2(ring)),
        "margin_km2": round(km2(keep)),
        "state_km2": round(km2(state)),
        # km² of each other state within the margin itself (not just the simplified ring's overreach):
        # a state with almost none needs no extract
        "reaches": {f"{k} {GEOFABRIK[k]}": round(km2(make_valid(all_states[k]).intersection(keep))) for k in reaches},
    }
    return ring, info, state


def main(argv: list[str]) -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("fips")
    p.add_argument("--miles", type=float, default=30)
    p.add_argument("--corners", type=int, default=40)
    a = p.parse_args(argv)
    ring, info, state = area(a.fips, a.miles, a.corners)
    for k, v in info.items():
        print(f"# {k}: {v}", file=sys.stderr)
    # 2 decimals (about a kilometre), rounded away from the middle so rounding can't cut a corner off
    cx, cy = ring.centroid.coords[0]
    away = lambda v, c: (math.ceil if v > c else math.floor)(v * 100) / 100  # noqa: E731
    coords = [[away(x, cx), away(y, cy)] for x, y in ring.exterior.coords[:-1]]
    if not Polygon(coords).is_valid:
        raise RuntimeError("the rounded ring crosses itself")
    # rounding away from the middle is not outward at a concave corner: check the state is still in
    if not Polygon(coords).contains(state):
        raise RuntimeError("the rounded ring cuts into the state: try more --corners or a wider --miles")
    rows = [coords[i:i + 6] for i in range(0, len(coords), 6)]
    print("[\n" + "\n".join("    " + " ".join(f"[{x}, {y}]," for x, y in row) for row in rows) + "\n]")


if __name__ == "__main__":
    main(sys.argv[1:])
