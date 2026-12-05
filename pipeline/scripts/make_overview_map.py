"""The overview map on "Where are you looking?" (`app/src/data/overview-map.json`, drawn by
`app/src/components/OverviewMap.tsx`): the world's land from Natural Earth (public domain), the US
states from the Census cartographic boundary file (public domain), and each region's own shape,
projected (Web Mercator, so Great Britain looks as people know it) and simplified to a few tens of
kilobytes. Nothing here is fetched at runtime: the app bundles the file.

Run from pipeline/ when a region is added that isn't a US state or Great Britain (a US state's
shape is already in `states`, under its USPS code):

    uv run python scripts/make_overview_map.py

Shapes: `land` is every country but the USA (name, path), `states` every US state (USPS code ->
name, path), `regions` the regions that aren't a whole US state (id -> path). Paths are SVG, in
map units: x = 10 × longitude, y = 10 × the Mercator latitude in degrees (north is negative),
so a degree of longitude is 10 units everywhere; whole units, relative moves (`l`).
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path

from shapely import make_valid
from shapely.geometry import MultiPolygon, Polygon, box, shape
from shapely.ops import unary_union

sys.path.insert(0, ".")
from hah.sources import Source, cache_dir, fetch  # noqa: E402
from scripts.make_home_outline import states as census_states  # noqa: E402

COUNTRIES = Source(
    key="world/ne_10m_admin_0_countries.zip",
    url="https://naciscdn.org/naturalearth/10m/cultural/ne_10m_admin_0_countries.zip",
    licence="Public domain (Natural Earth terms of use)",
    attribution="Made with Natural Earth",
)

OUT = Path(__file__).resolve().parents[2] / "app/src/data/overview-map.json"
# what the map can ever show: North America and Europe, with room around them
FRAME = (-140.0, 0.0, 50.0, 76.0)
UNITS = 10  # map units per degree of longitude
TOL_LAND = 3.0  # how far a simplified coast may stray, in map units (about 0.3°)
TOL_FINE = 1.0  # for the states and regions people press (0.1°)
USPS = {
    "01": "AL", "02": "AK", "04": "AZ", "05": "AR", "06": "CA", "08": "CO", "09": "CT", "10": "DE", "11": "DC", "12": "FL",
    "13": "GA", "15": "HI", "16": "ID", "17": "IL", "18": "IN", "19": "IA", "20": "KS", "21": "KY", "22": "LA", "23": "ME",
    "24": "MD", "25": "MA", "26": "MI", "27": "MN", "28": "MS", "29": "MO", "30": "MT", "31": "NE", "32": "NV", "33": "NH",
    "34": "NJ", "35": "NM", "36": "NY", "37": "NC", "38": "ND", "39": "OH", "40": "OK", "41": "OR", "42": "PA", "44": "RI",
    "45": "SC", "46": "SD", "47": "TN", "48": "TX", "49": "UT", "50": "VT", "51": "VA", "53": "WA", "54": "WV", "55": "WI",
    "56": "WY",
}
STATE_NAMES = {
    "AL": "Alabama", "AK": "Alaska", "AZ": "Arizona", "AR": "Arkansas", "CA": "California", "CO": "Colorado",
    "CT": "Connecticut", "DE": "Delaware", "DC": "District of Columbia", "FL": "Florida", "GA": "Georgia", "HI": "Hawaii",
    "ID": "Idaho", "IL": "Illinois", "IN": "Indiana", "IA": "Iowa", "KS": "Kansas", "KY": "Kentucky", "LA": "Louisiana",
    "ME": "Maine", "MD": "Maryland", "MA": "Massachusetts", "MI": "Michigan", "MN": "Minnesota", "MS": "Mississippi",
    "MO": "Missouri", "MT": "Montana", "NE": "Nebraska", "NV": "Nevada", "NH": "New Hampshire", "NJ": "New Jersey",
    "NM": "New Mexico", "NY": "New York", "NC": "North Carolina", "ND": "North Dakota", "OH": "Ohio", "OK": "Oklahoma",
    "OR": "Oregon", "PA": "Pennsylvania", "RI": "Rhode Island", "SC": "South Carolina", "SD": "South Dakota",
    "TN": "Tennessee", "TX": "Texas", "UT": "Utah", "VT": "Vermont", "VA": "Virginia", "WA": "Washington",
    "WV": "West Virginia", "WI": "Wisconsin", "WY": "Wyoming",
}


def project(lon: float, lat: float) -> tuple[float, float]:
    lat = max(-85.0, min(85.0, lat))
    y = math.degrees(math.log(math.tan(math.pi / 4 + math.radians(lat) / 2)))
    return lon * UNITS, -y * UNITS


def projected(geom):
    def ring(coords):
        return [project(x, y) for x, y in coords]

    polys = geom.geoms if isinstance(geom, MultiPolygon) else [geom]
    out = [Polygon(ring(p.exterior.coords), [ring(h.coords) for h in p.interiors]) for p in polys if isinstance(p, Polygon)]
    return make_valid(MultiPolygon(out)) if len(out) > 1 else out[0]


def path(geom, tol: float, min_area: float) -> str:
    """SVG path data, one subpath per ring, dropping specks smaller than ``min_area`` units²."""
    g = geom.simplify(tol, preserve_topology=True)
    polys = [p for p in (g.geoms if hasattr(g, "geoms") else [g]) if isinstance(p, Polygon) and p.area >= min_area]
    parts = []
    for p in polys:
        for r in [p.exterior, *p.interiors]:
            pts = [(round(x), round(y)) for x, y in r.coords[:-1]]
            pts = [p for i, p in enumerate(pts) if i == 0 or p != pts[i - 1]]
            if len(pts) < 3:
                continue
            # relative moves between whole map units: short, and a tenth of a degree is plenty
            (x0, y0), d = pts[0], f"M{pts[0][0]} {pts[0][1]}"
            for x, y in pts[1:]:
                d += f"l{x - x0} {y - y0}"
                x0, y0 = x, y
            parts.append(d + "z")
    return "".join(parts)


def countries() -> list[tuple[str, str, object]]:
    """(ISO code, name, geometry) for every country, from the cached Natural Earth file."""
    import subprocess

    zipped = fetch(COUNTRIES)
    full = cache_dir() / "world/ne_10m_admin_0_countries.named.geojsonseq"
    if not full.exists():
        subprocess.run(["ogr2ogr", "-f", "GeoJSONSeq", str(full), f"/vsizip/{zipped}/{zipped.stem}.shp",
                        "-select", "ADM0_A3,NAME", "-lco", "COORDINATE_PRECISION=5"], check=True)
    out = []
    with open(full) as f:
        for line in f:
            line = line.strip().lstrip("\x1e")
            if line:
                feat = json.loads(line)
                out.append((feat["properties"]["ADM0_A3"], feat["properties"]["NAME"], make_valid(shape(feat["geometry"]))))
    return out


def great_britain(uk) -> object:
    """England, Scotland and Wales: the United Kingdom less Northern Ireland (its parts on the
    island of Ireland, south of Scotland's islands and west of 5.4°W)."""
    parts = uk.geoms if hasattr(uk, "geoms") else [uk]
    keep = [p for p in parts if not (p.centroid.x < -5.4 and p.centroid.y < 55.35)]
    return unary_union(keep)


def main() -> None:
    frame = box(*FRAME)
    land, regions = [], {}
    for code, name, geom in countries():
        if code == "USA" or not geom.intersects(frame):
            continue
        g = geom.intersection(frame)
        if code == "GBR":
            regions["gb"] = path(projected(great_britain(g)), TOL_FINE, 0.5)
        d = path(projected(g), TOL_LAND, 30.0)
        if d:
            land.append([name, d])
    states = {}
    for fips, geom in census_states().items():
        if fips not in USPS:
            continue  # Puerto Rico and the territories
        g = make_valid(geom).intersection(frame)
        d = path(projected(g), TOL_FINE, 0.5)
        if d:
            states[USPS[fips]] = [STATE_NAMES[USPS[fips]], d]
    x0, y1 = project(FRAME[0], FRAME[1])
    x1, y0 = project(FRAME[2], FRAME[3])
    data = {
        "_comment": "Made by pipeline/scripts/make_overview_map.py from Natural Earth (public domain) and the "
                    "Census cartographic boundary file of the states (public domain). Don't edit by hand.",
        "units": UNITS,
        "bounds": [round(x0), round(y0), round(x1), round(y1)],
        "land": land,
        "states": states,
        "regions": regions,
    }
    OUT.write_text(json.dumps(data, separators=(",", ":")) + "\n")
    print(f"{OUT}: {OUT.stat().st_size / 1024:.0f} kB; {len(land)} countries, {len(states)} states, regions {sorted(regions)}")


if __name__ == "__main__":
    main()
