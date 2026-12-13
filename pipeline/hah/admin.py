"""Which administrative areas (district, county, state) each indexed place is in.

People name a place by its county or district when the name alone is ambiguous ("Wick, South
Gloucestershire", not Wick in Caithness; "Georgetown, SC", not Georgetown in Georgia). The index
rows carry a small number pointing into ``geocode/admin.json``::

    {"areas": [{"names": ["Kirklees", "West Yorkshire"], "show": "West Yorkshire",
                "also": ["..."], "away": false}, ...]}

- ``names``: the areas the point is in, finest first (GB: district then county; US: county then
  state).
- ``show``: the one worth showing beside a result to tell same-named places apart (the county).
- ``also``: other names for those areas (Welsh and Gaelic names, "SC" for South Carolina): words to
  match, never shown.
- ``away``: the point is outside the region's home area (a South Carolina region reaches 30 miles
  into Georgia and North Carolina): a tie goes to the place at home.

Rows that are in no area at all (offshore, or over a state line where the extract has cut the
neighbour's boundaries) point to an entry with no names, which is ``away`` when the region has a
home area.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import shapely

ALSO_TAGS = ("official_name", "short_name", "alt_name", "name:en", "name:cy", "name:gd")
# boundary detail beyond ~30 m changes nothing for a search, and slows every point test
SIMPLIFY_DEG = 0.0003


class AdminAreas:
    """Collects ``boundary=administrative`` areas at the given levels during the OSM pass."""

    def __init__(self, levels: tuple[int, ...], show_level: int, home: str | None = None,
                 hide: tuple[str, ...] = ()) -> None:
        self.levels = tuple(sorted(levels, reverse=True))  # finest (highest admin_level) first
        self.show_level = show_level
        # areas at the show level that tell nobody anything ("Unorganized Borough": half of Alaska):
        # the next coarser area is shown instead ("Nome, Alaska")
        self.hide = frozenset(hide)
        self.home = home
        self.areas: dict[int, list[tuple[str, list[str], object]]] = {lv: [] for lv in self.levels}
        self._wkb = None

    def wants(self, tags) -> int | None:
        if tags.get("boundary") != "administrative" or "name" not in tags:
            return None
        try:
            level = int(tags.get("admin_level", ""))
        except ValueError:
            return None
        return level if level in self.areas else None

    def add(self, obj, level: int) -> None:
        import osmium

        if self._wkb is None:
            self._wkb = osmium.geom.WKBFactory()
        try:
            geom = shapely.from_wkb(bytes.fromhex(self._wkb.create_multipolygon(obj)))
        except Exception:  # noqa: BLE001 - a broken boundary (cut by the extract) is just left out
            return
        geom = shapely.simplify(geom, SIMPLIFY_DEG)
        if geom.is_empty:
            return
        tags = obj.tags
        also = []
        for k in ALSO_TAGS:
            for v in (tags.get(k) or "").split(";"):
                if v.strip() and v.strip() != tags["name"]:
                    also.append(v.strip())
        iso = tags.get("ISO3166-2", "")
        if "-" in iso:
            also.append(iso.split("-", 1)[1])  # "US-SC" -> "SC"
        self.areas[level].append((tags["name"], also, geom))

    def places(self, towns: list[list], rank: int = 8_000) -> list[list]:
        """The counties themselves, as gazetteer entries ("Richland County", "Kent"), at a point
        inside each. Not those named like a city or town within 30 km ("York", "Bristol"): the
        place is what's meant, and it's there already."""
        from .geocode import normalise

        named = {}
        for t in towns:
            if t[1] in ("city", "town"):
                named.setdefault(normalise(t[0]), []).append((t[2], t[3]))
        out = []
        for name, also, geom in self.areas.get(self.show_level, ()):
            p = shapely.point_on_surface(geom)
            lon, lat = round(p.x, 5), round(p.y, 5)
            key = normalise(name)
            for prefix in ("city of ", "county of ", "royal borough of ", "borough of "):
                key = key.removeprefix(prefix)
            if any(abs(x - lon) < 0.45 and abs(y - lat) < 0.27 for x, y in named.get(key, ())):
                continue
            out.append([name, "county", lon, lat, rank, "; ".join(also)] if also else [name, "county", lon, lat, rank])
        return out

    def assign(self, lons, lats) -> tuple[list[int], list[dict]]:
        """For each point, the index of its entry in the table, and the table."""
        n = len(lons)
        pts = shapely.points(np.asarray(lons, dtype=float), np.asarray(lats, dtype=float))
        # for each level, which area (index into self.areas[level]) each point is in, or -1
        found = {}
        for lv in self.levels:
            geoms = [a[2] for a in self.areas[lv]]
            hit = np.full(n, -1, dtype=np.int64)
            if geoms:
                tree = shapely.STRtree(geoms)
                p_idx, g_idx = tree.query(pts, predicate="within")
                # a point on a shared edge may fall in two: the first is as good as the other
                hit[p_idx[::-1]] = g_idx[::-1]
            found[lv] = hit
        table: list[dict] = []
        index: dict[tuple, int] = {}
        ids = []
        for i in range(n):
            key = tuple(int(found[lv][i]) for lv in self.levels)
            j = index.get(key)
            if j is None:
                j = index[key] = len(table)
                table.append(self._entry(key))
            ids.append(j)
        return ids, table

    def _entry(self, key: tuple[int, ...]) -> dict:
        names, also, show = [], [], ""
        for lv, a in zip(self.levels, key):
            if a < 0:
                continue
            name, alts, _ = self.areas[lv][a]
            if name not in names:
                names.append(name)
            also += [x for x in alts if x not in also and x not in names]
            if lv == self.show_level and name not in self.hide:
                show = name
            elif lv < self.show_level and not show and any(  # coarser, and the show-level area is hidden
                    self.areas[sl][b][0] in self.hide for sl, b in zip(self.levels, key) if sl == self.show_level and b >= 0):
                show = name
        e: dict = {"names": names}
        if show:
            e["show"] = show
        if also:
            e["also"] = also
        if self.home is not None and self.home not in names:
            e["away"] = True
        return e


def write_admin(table: list[dict], out_dir: Path) -> dict:
    geo = out_dir / "geocode"
    geo.mkdir(parents=True, exist_ok=True)
    (geo / "admin.json").write_text(json.dumps({"areas": table}, separators=(",", ":"), ensure_ascii=False))
    return {"adminAreas": len(table)}
