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


def country_outline(codes: str, home: tuple[float, float, float, float], *, margin_deg: float = 0.02,
                    tolerance_deg: float = 0.01) -> dict:
    """A country's own land as a GeoJSON feature, a little wider than its coast (``margin_deg``):
    what a basemap is cut to when the region's box or ring holds far more than the country
    (Norway's ring takes in half of Sweden, and its basemap for the ring is three times the
    500 MB a file may be). ``codes``: Natural Earth ADM0_A3 codes joined by "+" ("FIN+ALD");
    ``home``: the box its home land is in (parts whose middle is outside are left out)."""
    import subprocess

    from shapely import make_valid
    from shapely.geometry import mapping, shape
    from shapely.ops import unary_union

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
    w, s, e, n = home
    wanted, parts = set(codes.split("+")), []
    with open(lines, encoding="utf-8") as f:
        for line in f:
            line = line.strip().lstrip("\x1e")
            if not line:
                continue
            feature = json.loads(line)
            if feature["properties"]["ADM0_A3"] not in wanted:
                continue
            geom = make_valid(shape(feature["geometry"]))
            for part in getattr(geom, "geoms", [geom]):
                if w <= part.centroid.x <= e and s <= part.centroid.y <= n:
                    parts.append(part)
    if not parts:
        raise ValueError(f"no land for {codes} inside {home} in Natural Earth")
    outline = unary_union(parts).buffer(margin_deg).simplify(tolerance_deg)
    return {"type": "Feature", "properties": {}, "geometry": mapping(outline)}
