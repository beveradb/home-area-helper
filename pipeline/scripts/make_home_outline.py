"""A coarse outline of a US state, for the app's region table (`app/src/config.ts`, `home`).

The app asks "which region is this point's home?" before it looks at the regions' boxes, which
overlap widely (`app/src/data/elsewhere.ts`, `regionAt`). The outline is the state itself:

- it contains the state, and follows the state line from a little outside it. Next to the other
  states named on the command line (the neighbours that are regions too) it keeps within a
  kilometre or two of the line, so two neighbours' rings overlap only in a sliver along it;
  along the rest it is as coarse as about 60 corners allow;
- along the coast it is pushed out to sea, so barrier islands, sounds and piers are inside. The
  push stops short of a neighbouring state's waters.

From the Census cartographic boundary file of the states (1:500,000). Run from pipeline/:

    uv run python scripts/make_home_outline.py 45 37     # both Carolinas: two TypeScript arrays, and
                                                         # (on stderr) how much they overlap
    uv run python scripts/make_home_outline.py 45        # one state, coarse all the way round

Since 2026-12-08 the app holds every state's outline (the lower 48 and DC), drawn together so
each keeps close to all its neighbours' lines, in `app/src/data/us-home-outlines.json`:

    uv run python scripts/make_home_outline.py --fine 0.015 --max-vertices 110 \
        --json ../app/src/data/us-home-outlines.json 01 04 05 06 08 09 10 11 12 13 16 17 18 19 20 21 22 \
        23 24 25 26 27 28 29 30 31 32 33 34 35 36 37 38 39 40 41 42 44 45 46 47 48 49 50 51 53 54 55 56

(`--fine`: degrees the line may stray along a shared state line; `--max-vertices`: corners a
state may have. With a neighbour on every side the defaults, made for two or three states,
don't fit.) Without `--json` it prints TypeScript arrays to paste.
"""

from __future__ import annotations

import json
import math
import subprocess
import sys

from shapely.geometry import Polygon, shape

sys.path.insert(0, ".")
from shapely.ops import unary_union

from hah.sources import Source, cache_dir, fetch
from hah.zones.acs import CENSUS_LICENCE

STATES = Source(
    key="us/cb_2024_us_state_500k.zip",
    url="https://www2.census.gov/geo/tiger/GENZ2024/shp/cb_2024_us_state_500k.zip",
    licence=CENSUS_LICENCE,
    attribution="U.S. Census Bureau, 2024 Cartographic Boundary Files (states)",
)
SEA = 0.25  # degrees the outline is pushed out where no other state is near (about 25 km)
FINE = 0.008  # degrees a simplified line may stray along the line shared with a named neighbour (under a kilometre)
NEAR = 0.15  # degrees from a named neighbour within which the line is drawn finely
MAX_VERTICES = 60
KM2_PER_DEG2 = 111.2**2


def states() -> dict[str, object]:
    """Every state's boundary by FIPS code, in WGS84 (converted once with ogr2ogr and cached)."""
    zipped = fetch(STATES)
    dest = cache_dir() / "us/cb_2024_us_state_500k.geojsonseq"
    if not dest.exists() or dest.stat().st_size == 0 or dest.stat().st_mtime < zipped.stat().st_mtime:
        tmp = dest.with_suffix(".tmp")
        tmp.unlink(missing_ok=True)
        subprocess.run(
            ["ogr2ogr", "-f", "GeoJSONSeq", str(tmp), f"/vsizip/{zipped}/{zipped.stem}.shp", "-t_srs", "EPSG:4326",
             "-ct_opt", "WARN_ABOUT_DIFFERENT_COORD_OP=NO", "-select", "STATEFP", "-lco", "COORDINATE_PRECISION=6"],
            check=True,
        )
        tmp.replace(dest)
    out = {}
    with open(dest) as f:
        for line in f:
            line = line.strip().lstrip("\x1e")
            if line:
                feature = json.loads(line)
                out[feature["properties"]["STATEFP"]] = shape(feature["geometry"])
    return out


def outline(fips: str, all_states: dict[str, object], neighbours: list[str]) -> Polygon:
    """One ring that contains the state, with at most MAX_VERTICES corners. Near the
    ``neighbours`` (the other states that are regions) it keeps within about a kilometre of the
    state line; everywhere else it is as coarse as the vertex budget needs."""
    state = all_states[fips]
    reach = state.buffer(SEA)
    others = unary_union([g for k, g in all_states.items() if k != fips and g.intersects(reach)])
    # out to sea, but not where another state is within the same distance (its land or its waters)
    generous = unary_union([state, reach.difference(others.buffer(SEA))])
    # islands near another state's shore stay apart (New York's Fishers Island, off Connecticut):
    # join them by the smallest closing that does, across the water between them
    r = 0.01
    while generous.geom_type != "Polygon" and r <= 0.2:
        generous = unary_union([state, reach.difference(others.buffer(SEA))]).buffer(r).buffer(-r).union(state)
        r += 0.01
    # a simplified line strays at most its tolerance, so each is drawn outside the state by more
    near = unary_union([all_states[k] for k in neighbours]).buffer(NEAR) if neighbours else Polygon()
    fine = generous.buffer(FINE * 1.5).simplify(FINE, preserve_topology=True).intersection(near)
    tolerance = FINE * 2
    while True:
        coarse = generous.buffer(tolerance + FINE * 0.5).simplify(tolerance, preserve_topology=True).difference(near)
        # (a metre's buffer closes the hairline gaps the cut along `near` leaves between the two)
        ring = unary_union([coarse, fine]).buffer(1e-5)
        # a scrap of the state over the water from the rest (Delaware's on the New Jersey shore):
        # joined by the smallest closing that does
        for r in (0.005, 0.01, 0.02, 0.05):
            if ring.geom_type == "Polygon":
                break
            ring = unary_union([coarse, fine]).buffer(r).buffer(-r * 0.99)
        if ring.geom_type != "Polygon":
            raise RuntimeError(f"the outline of {fips} is in {len(ring.geoms)} pieces at tolerance {tolerance}")
        if tolerance > 0.5:
            raise RuntimeError(f"the outline of {fips} needs more than {MAX_VERTICES} corners near its neighbours alone")
        # no holes; and the steps where the fine line meets the coarse one are tidied
        ring = Polygon(ring.exterior).simplify(FINE * 0.3, preserve_topology=True)
        if not ring.contains(state):
            raise RuntimeError(f"the outline of {fips} does not contain the state at tolerance {tolerance}")
        if len(ring.exterior.coords) - 1 <= MAX_VERTICES:
            return ring
        tolerance *= 1.1


def km2(geom, lat: float) -> float:
    return geom.area * KM2_PER_DEG2 * math.cos(math.radians(lat))


def main(argv: list[str]) -> None:
    global FINE, MAX_VERTICES
    if not argv:
        raise SystemExit(__doc__)
    # options, for drawing every state at once: each has neighbours all the way round, so the
    # line is fine everywhere and needs more corners than a state with a region on one side
    save = None
    while argv and argv[0].startswith("--"):
        flag, value, argv = argv[0], argv[1], argv[2:]
        if flag == "--fine":
            FINE = float(value)
        elif flag == "--max-vertices":
            MAX_VERTICES = int(value)
        elif flag == "--json":
            save = value
        else:
            raise SystemExit(f"unknown option {flag}")
    all_states = states()
    rings = {}
    saved: dict[str, list[list[float]]] = {}
    for fips in argv:
        ring = outline(fips, all_states, [k for k in argv if k != fips])
        # 4 decimals, rounded away from the middle so rounding can't cut a corner off the state
        cx, cy = ring.centroid.coords[0]
        away = lambda v, c: (math.ceil if v > c else math.floor)(v * 1e4) / 1e4  # noqa: E731
        coords = [[away(x, cx), away(y, cy)] for x, y in ring.exterior.coords[:-1]]
        rounded = Polygon(coords)
        if not rounded.is_valid:
            raise RuntimeError(f"the rounded outline of {fips} crosses itself")
        rings[fips] = rounded
        state = all_states[fips]
        lat = state.centroid.y
        missed = km2(state.difference(rounded), lat)
        print(f"// FIPS {fips}: {len(coords)} vertices; {km2(rounded, lat):,.0f} km² around a state of {km2(state, lat):,.0f} km²; "
              f"{missed:.1f} km² of the state outside", file=sys.stderr)
        saved[fips] = coords
        if save:
            continue
        rows = [coords[i:i + 6] for i in range(0, len(coords), 6)]
        print("[\n" + "\n".join("  " + " ".join(f"[{x}, {y}]," for x, y in row) for row in rows) + "\n]")
    if save:
        from scripts.make_us_state import STATES as BY_CODE

        code = {v[1]: k for k, v in BY_CODE.items()}
        lines = [f' "{code[f]}": {json.dumps(saved[f], separators=(",", ":"))}' for f in sorted(saved, key=lambda f: code[f])]
        with open(save, "w") as out:
            out.write("{\n" + ",\n".join(lines) + "\n}\n")
        print(f"// {save}: {len(saved)} states, {sum(len(c) for c in saved.values())} vertices", file=sys.stderr)
    keys = list(rings)
    for i, a in enumerate(keys):
        for b in keys[i + 1:]:
            both = rings[a].intersection(rings[b])
            on_land = both.intersection(unary_union([all_states[a], all_states[b]]))
            lat = both.centroid.y if not both.is_empty else 0
            width = 0.0
            if not both.is_empty:
                # the sliver's widest point: twice the radius of the largest circle that fits in it
                from shapely import maximum_inscribed_circle

                width = 2 * maximum_inscribed_circle(both).length * 111.2
            print(f"// overlap of {a} and {b}: {km2(both, lat):,.0f} km² ({km2(on_land, lat):,.0f} km² of it on either state's land), "
                  f"at most {width:.1f} km wide", file=sys.stderr)


if __name__ == "__main__":
    main(sys.argv[1:])
