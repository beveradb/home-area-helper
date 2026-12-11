"""The overview map on "Where are you looking?" (`app/src/data/overview-map.json`, drawn by
`app/src/components/OverviewMap.tsx`): the world's land from Natural Earth (public domain), the US
states from the Census cartographic boundary file (public domain), and each region's own shape,
projected (Web Mercator, so Great Britain looks as people know it) and simplified to a few tens of
kilobytes. Nothing here is fetched at runtime: the app bundles the file.

Run from pipeline/ when a region is added that isn't a US state or Great Britain (a US state's
shape is already in `states`, under its USPS code):

    uv run python scripts/make_overview_map.py                         # and the outlines of gb, us-sc, us-nc, us-tx
    uv run python scripts/make_overview_map.py gb us-sc us-nc us-tx us-ca  # a new region's outline too

Shapes: `land` is every country but the USA (name, path), `states` every US state (USPS code ->
name, path), `regions` the regions that aren't a whole US state (id -> path), and `countries` the
countries split into regions, for the picker's first level (code -> [the country's path, the
view of its second level: [x0, y0, x1, y1]]): for the USA, the 48 contiguous states. Paths are SVG, in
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
from hah.sources import cache_dir, fetch  # noqa: E402
from scripts.make_area import COUNTRIES  # noqa: E402
from scripts.make_home_outline import states as census_states  # noqa: E402

OUT = Path(__file__).resolve().parents[2] / "app/src/data/overview-map.json"
# each region's own outline, finer, for its map (app/src/map/regionOutline.ts): one small file each,
# loaded only with that region. Regions listed in app/src/config.ts get one; pass others by id.
OUTLINES = OUT.parent / "outlines"
OUTLINE_REGIONS = ["gb", "us-sc", "us-nc", "us-tx", "us-ny", "us-ca", "nl"]
# A country that is one region: its Natural Earth code, and the box its home land is in (the parts
# of the country whose middle is outside it are left out: overseas territories, far islands).
# Northern Ireland is the United Kingdom's part on the island of Ireland. Each gets an outline too.
COUNTRY_REGIONS: dict[str, tuple[str, tuple[float, float, float, float]]] = {
    "nl": ("NLD", (0.0, 50.0, 8.0, 54.0)),
    "au": ("AUS", (112.0, -44.5, 154.5, -9.0)),
    "be": ("BEL", (2.0, 49.0, 7.0, 52.0)),
    "ca": ("CAN", (-141.1, 41.6, -52.5, 83.2)),
    "ch": ("CHE", (5.9, 45.8, 10.5, 47.9)),
    "at": ("AUT", (9.4, 46.3, 17.2, 49.1)),
    "pl": ("POL", (14.0, 49.0, 24.2, 54.9)),
    "it": ("ITA", (6.6, 35.4, 18.6, 47.1)),
    "mx": ("MEX", (-118.6, 14.3, -86.5, 32.8)),
    "br": ("BRA", (-74.2, -34.0, -34.5, 5.5)),
    "cl": ("CHL", (-76.0, -56.1, -66.3, -17.4)),
    "cz": ("CZE", (12.0, 48.4, 19.0, 51.2)),
    "de": ("DEU", (5.5, 47.0, 15.5, 55.2)),
    "dk": ("DNK", (7.9, 54.5, 15.3, 57.8)),
    "ee": ("EST", (21.6, 57.4, 28.3, 59.9)),
    "es": ("ESP", (-9.5, 35.9, 4.5, 43.9)),
    "fi": ("FIN+ALD", (19.0, 59.5, 32.0, 70.2)),
    "fr": ("FRA", (-5.5, 41.0, 10.0, 51.5)),
    "ie": ("IRL", (-11.0, 51.2, -5.3, 55.6)),
    "isl": ("ISL", (-25.0, 63.0, -13.0, 67.0)),
    "lu": ("LUX", (5.5, 49.3, 6.7, 50.3)),
    "nir": ("GBR", (-8.3, 53.9, -5.3, 55.4)),
    # the mainland: Madeira and the Azores are outside the home box (not part of the region)
    "pt": ("PRT", (-9.6, 36.9, -6.1, 42.2)),
    "no": ("NOR", (4.0, 57.5, 31.5, 71.5)),
    "se": ("SWE", (10.0, 55.0, 25.0, 69.5)),
    "nz": ("NZL", (165.0, -48.0, 179.5, -33.5)),
    "hk": ("HKG", (113.8, 22.1, 114.55, 22.6)),
    "sg": ("SGP", (103.55, 1.15, 104.15, 1.5)),
}
TOL_OUTLINE = 0.003  # degrees a region's own outline may stray (about 300 m)
# coarser where a country's far coast is all islands: Canada's Arctic made its outline 309 kB at
# the default; nobody looks for a home on Ellesmere Island at 300 m
# and Chile's southern fjords and archipelagos (72 kB at the default)
TOL_OUTLINE_BY_REGION = {"ca": (0.02, 0.05), "cl": (0.01, 0.02)}  # (tolerance, smallest island kept), degrees
# what the map can ever show: the inhabited world (it showed North America and Europe only until
# regions were added beyond them, 2026-12-08). The picker's view fits the regions published.
FRAME = (-170.0, -56.0, 180.0, 78.0)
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


def outline_rings(geom, tol: float = TOL_OUTLINE, min_area: float = 1e-4) -> list[list[int]]:
    """A region's outline for its own map: each ring (outer and inner) as whole thousandths of a
    degree, the first point absolute and the rest as differences: [x0, y0, dx1, dy1, ...]."""
    g = geom.simplify(tol, preserve_topology=True)
    polys = [p for p in (g.geoms if hasattr(g, "geoms") else [g]) if isinstance(p, Polygon) and p.area >= min_area]
    out = []
    for p in polys:
        for r in [p.exterior, *p.interiors]:
            pts = [(round(x * 1000), round(y * 1000)) for x, y in r.coords[:-1]]
            pts = [q for i, q in enumerate(pts) if i == 0 or q != pts[i - 1]]
            if len(pts) < 3:
                continue
            flat = [pts[0][0], pts[0][1]]
            for (ax, ay), (bx, by) in zip(pts, pts[1:]):
                flat += [bx - ax, by - ay]
            out.append(flat)
    return out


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


def home_land(country, home: tuple[float, float, float, float]) -> object:
    """The parts of a country whose middle is inside ``home``: the Netherlands without its
    Caribbean islands, France without its overseas departments."""
    w, s, e, n = home
    parts = country.geoms if hasattr(country, "geoms") else [country]
    return unary_union([p for p in parts if w <= p.centroid.x <= e and s <= p.centroid.y <= n])


def main() -> None:
    frame = box(*FRAME)
    land, regions = [], {}
    wanted = sys.argv[1:] or [*OUTLINE_REGIONS, *(r for r in COUNTRY_REGIONS if r not in OUTLINE_REGIONS)]
    shapes = {}  # region id -> its shape in degrees, for its outline file
    for code, name, geom in countries():
        if code == "USA" or not geom.intersects(frame):
            continue
        g = geom.intersection(frame)
        if code == "GBR":
            shapes["gb"] = great_britain(g)
            regions["gb"] = path(projected(shapes["gb"]), TOL_FINE, 0.5)
        for rid, (a3, home) in COUNTRY_REGIONS.items():
            # (a country may be several of Natural Earth's: Finland is "FIN+ALD", with Åland)
            if code in a3.split("+"):
                shapes[rid] = unary_union([shapes[rid], home_land(geom, home)]) if rid in shapes else home_land(geom, home)
                # Canada's Arctic coast at the regions' fine tolerance is 36 kB of a 120 kB file
                # (and Chile's southern archipelagos: 7 kB at it)
                fine = (TOL_LAND, 20.0) if rid in ("ca", "cl") else (TOL_FINE, 0.5)
                regions[rid] = path(projected(shapes[rid]), *fine)
        d = path(projected(g), TOL_LAND, 30.0)
        if d:
            land.append([name, d])
    states, contiguous = {}, []
    for fips, geom in census_states().items():
        if fips not in USPS:
            continue  # Puerto Rico and the territories
        g = make_valid(geom).intersection(frame)
        shapes[f"us-{USPS[fips].lower()}"] = make_valid(geom)
        if USPS[fips] not in ("AK", "HI"):
            contiguous.append(projected(g))
        d = path(projected(g), TOL_FINE, 0.5)
        if d:
            states[USPS[fips]] = [STATE_NAMES[USPS[fips]], d]
    # the 48 contiguous states as one shape (no lines between them), and the view they're seen in;
    # Alaska and Hawaii are apart from it, and drawn as states (the app draws a state outside the view)
    lower48 = unary_union(contiguous)
    us = path(lower48, TOL_LAND, 30.0)  # seen only at world scale
    countries_ = {"us": [us, [round(v) for v in lower48.bounds]]}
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
        "countries": countries_,
    }
    OUT.write_text(json.dumps(data, separators=(",", ":")) + "\n")
    print(f"{OUT}: {OUT.stat().st_size / 1024:.0f} kB; {len(land)} countries, {len(states)} states, regions {sorted(regions)}")
    OUTLINES.mkdir(exist_ok=True)
    for rid in wanted:
        if rid not in shapes:
            raise SystemExit(f"no shape for {rid}: add it to this script")
        f = OUTLINES / f"{rid}.json"
        f.write_text(json.dumps({"rings": outline_rings(shapes[rid], *TOL_OUTLINE_BY_REGION.get(rid, (TOL_OUTLINE, 1e-4)))}, separators=(",", ":")) + "\n")
        print(f"{f}: {f.stat().st_size / 1024:.0f} kB")


if __name__ == "__main__":
    main()
