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
