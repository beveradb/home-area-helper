"""A region's clip area: a ring of [lon, lat] corners drawn around the region plus its margin.

A region's ``bbox`` is a rectangle, and a rectangle around a state that isn't one takes in a lot
that is nowhere near it: North Carolina's reaches Atlanta and Columbia, each more than 60 miles
from the state line. A region may name an ``area`` as well: roads, places, ZIP codes and address
ranges are then kept only inside the ring, while the ``bbox`` (the ring's bounds) stays what the
app and the basemap use. A region without one is clipped to its bbox, as before.
"""

from __future__ import annotations

import json
from pathlib import Path


class Area:
    def __init__(self, ring: list[list[float]]) -> None:
        if len(ring) < 3:
            raise ValueError("an area needs at least three corners")
        self.ring = [(float(x), float(y)) for x, y in ring]
        if self.ring[0] == self.ring[-1]:
            self.ring.pop()

    @property
    def bbox(self) -> list[float]:
        xs, ys = [p[0] for p in self.ring], [p[1] for p in self.ring]
        return [min(xs), min(ys), max(xs), max(ys)]

    def contains(self, lon: float, lat: float) -> bool:
        """Even-odd rule; a point exactly on an edge may fall either way."""
        inside = False
        ring = self.ring
        j = len(ring) - 1
        for i in range(len(ring)):
            (xi, yi), (xj, yj) = ring[i], ring[j]
            if (yi > lat) != (yj > lat) and lon < (xj - xi) * (lat - yi) / (yj - yi) + xi:
                inside = not inside
            j = i
        return inside

    def geojson(self) -> dict:
        closed = [list(p) for p in self.ring] + [list(self.ring[0])]
        return {"type": "Feature", "properties": {}, "geometry": {"type": "Polygon", "coordinates": [closed]}}

    def write(self, path: Path) -> Path:
        """The ring as a GeoJSON file (what ``osmium extract --polygon`` reads). Rewritten only
        when it changed, so files cached from it stay fresh."""
        text = json.dumps(self.geojson())
        if not path.exists() or path.read_text() != text:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text)
        return path


def _countries():
    """``(ADM0_A3 code, land)`` for every country, from Natural Earth's 1:10m borders."""
    import subprocess

    from shapely import make_valid
    from shapely.geometry import shape

    from .sources import Source, cache_dir, fetch

    zipped = fetch(Source(key="world/ne_10m_admin_0_countries.zip",
                          url="https://naciscdn.org/naturalearth/10m/cultural/ne_10m_admin_0_countries.zip",
                          licence="Public domain (Natural Earth terms of use)", attribution="Made with Natural Earth"))
    lines = cache_dir() / "world/ne_10m_admin_0_countries.named.geojsonseq"
    if not lines.exists() or lines.stat().st_size == 0:
        tmp = lines.with_name(lines.name + ".partial")
        tmp.unlink(missing_ok=True)
        subprocess.run(["ogr2ogr", "-f", "GeoJSONSeq", str(tmp), f"/vsizip/{zipped}/{zipped.stem}.shp",
                        "-select", "ADM0_A3,NAME", "-lco", "COORDINATE_PRECISION=5"], check=True)
        tmp.replace(lines)
    with open(lines, encoding="utf-8") as f:
        for line in f:
            line = line.strip().lstrip("\x1e")
            if line:
                feature = json.loads(line)
                yield feature["properties"]["ADM0_A3"], make_valid(shape(feature["geometry"]))


#: Natural Earth's code for each region's country (a state or province: the part before the dash).
COUNTRY_CODES = {"at": "AUT", "au": "AUS", "be": "BEL", "br": "BRA", "ca": "CAN", "ch": "CHE", "cl": "CHL", "cz": "CZE", "de": "DEU",
                 "dk": "DNK", "ee": "EST", "es": "ESP", "fi": "FIN+ALD", "fr": "FRA", "gb": "GBR", "hk": "HKG", "ie": "IRL",
                 "isl": "ISL", "it": "ITA", "lu": "LUX", "mx": "MEX", "nir": "GBR", "nl": "NLD", "no": "NOR", "nz": "NZL",
                 "pl": "POL", "pt": "PRT", "se": "SWE", "sg": "SGP", "us": "USA"}


def home_countries(region_id: str) -> set[str]:
    """The Natural Earth codes of the country a region is (or is part of)."""
    code = COUNTRY_CODES.get(region_id) or COUNTRY_CODES.get(region_id.split("-")[0])
    if not code:
        raise ValueError(f"{region_id}: add its country to COUNTRY_CODES (hah/area.py)")
    return set(code.split("+"))


def country_code(region_id: str) -> str:
    """A region's country in two letters, as GeoNames writes it."""
    first = region_id.split("-")[0]
    return {"isl": "IS", "nir": "GB"}.get(first, first.upper())


def land_abroad(region: dict):
    """The land of every other country near a region, or None where there is none. The sea is
    nobody's, so a harbour that the 1:10m coast cuts across stays the region's own."""
    from shapely.geometry import box
    from shapely.ops import unary_union

    home = home_countries(region["id"])
    w, s, e, n = region["bbox"]
    near = box(w - 1, s - 1, e + 1, n + 1)
    parts = [g.intersection(near) for code, g in _countries() if code not in home and g.intersects(near)]
    return unary_union(parts) if parts else None


def state_land(region: dict):
    """A US state's own land (Census cartographic boundary, 1:500,000), a little wider than its line."""
    import subprocess

    from shapely import make_valid
    from shapely.geometry import shape

    from .sources import Source, cache_dir, fetch

    zipped = fetch(Source(key="us/cb_2024_us_state_500k.zip", url="https://www2.census.gov/geo/tiger/GENZ2024/shp/cb_2024_us_state_500k.zip",
                          licence="Public domain (U.S. Census Bureau)", attribution="U.S. Census Bureau, 2024 Cartographic Boundary Files (states)"))
    lines = cache_dir() / "us/cb_2024_us_state_500k.by-code.geojsonseq"
    if not lines.exists() or lines.stat().st_size == 0:
        tmp = lines.with_name(lines.name + ".partial")
        tmp.unlink(missing_ok=True)
        subprocess.run(["ogr2ogr", "-f", "GeoJSONSeq", str(tmp), f"/vsizip/{zipped}/{zipped.stem}.shp", "-select", "STUSPS",
                        "-t_srs", "EPSG:4326", "-lco", "COORDINATE_PRECISION=5"], check=True)
        tmp.replace(lines)
    code = region["id"].split("-")[1].upper()
    for line in lines.read_text(encoding="utf-8").splitlines():
        f = json.loads(line.strip().lstrip("\x1e")) if line.strip() else None
        if f and f["properties"]["STUSPS"] == code:
            return make_valid(shape(f["geometry"])).buffer(0.002)  # about 200 m: a harbour's point is often on the water
    raise ValueError(f"no state {code} in the Census boundaries")


def country_outline(codes: str, home: tuple[float, float, float, float], *, margin_deg: float = 0.02,
                    tolerance_deg: float = 0.01) -> dict:
    """A country's own land as a GeoJSON feature, a little wider than its coast (``margin_deg``):
    what a basemap is cut to when the region's box or ring holds far more than the country
    (Norway's ring takes in half of Sweden, and its basemap for the ring is three times the
    500 MB a file may be). ``codes``: Natural Earth ADM0_A3 codes joined by "+" ("FIN+ALD");
    ``home``: the box its home land is in (parts whose middle is outside are left out)."""
    from shapely.geometry import mapping
    from shapely.ops import unary_union

    w, s, e, n = home
    wanted, parts = set(codes.split("+")), []
    for code, geom in _countries():
        if code not in wanted:
            continue
        for part in getattr(geom, "geoms", [geom]):
            if w <= part.centroid.x <= e and s <= part.centroid.y <= n:
                parts.append(part)
    if not parts:
        raise ValueError(f"no land for {codes} inside {home} in Natural Earth")
    outline = unary_union(parts).buffer(margin_deg).simplify(tolerance_deg)
    return {"type": "Feature", "properties": {}, "geometry": mapping(outline)}
