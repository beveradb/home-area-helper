"""Which places are towns, where each one ends, and how many people live there.

One rule for every region, from the EU Joint Research Centre's Global Human Settlement Layer
(R2023A, epoch 2025, CC BY 4.0): a built-up area is the 1 km cells of settlement class 21 and up
(suburban, semi-dense and dense urban cluster, urban centre) joined edge to edge.

An area often holds many towns (London's runs on to Slough, Reading and Stevenage), so its cells
are shared out between the OpenStreetMap cities and towns inside: each cell goes to the place whose
edge is nearest. A place's edge is a circle big enough for its population at the density the area's
people live at, so Woking keeps the streets around it, while Wimbledon, well inside London's circle, is
London. People are summed from the 100 m population grid. A town under ``MIN_PEOPLE`` is left out.
"""

from __future__ import annotations

import json
import logging
import re
import unicodedata
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import NamedTuple, Protocol

import numpy as np
from pyproj import Transformer
from shapely.geometry import shape
from shapely.geometry.base import BaseGeometry

from ..sources import note_read

log = logging.getLogger(__name__)

MIN_PEOPLE = 5000
BUILT = (21, 22, 23, 30)
UNTAGGED_PEOPLE = 10_000
#: A place's point this many cells from its streets still names them (a harbour town's is on water).
SNAP_CELLS = 2
#: A place mapped as a city with this many people is never just a part of a bigger one beside it.
OWN_GROUND = 50_000
#: A place with more than this part of its own circle in bigger places is counted with them.
SWALLOWED = 0.6
#: Population windows read at once (each is a small request, so a region is mostly waiting).
READERS = 12
#: Read this far past the region's box, so that a town at its edge is whole.
MARGIN_M = 30_000.0

GHSL = "https://jrc-ghsl.s3.amazonaws.com/"
SMOD_URL = GHSL + "ghs-smod/r2023a/54009/1000m/2025/GHS_SMOD_E2025_GLOBE_R2023A_54009_1000_V2_0.tif"
POP1K_URL = GHSL + "ghs-pop/r2023a/54009/1000m/2025/GHS_POP_E2025_GLOBE_R2023A_54009_1000_V1_0.tif"
POP_URL = GHSL + "ghs-pop/r2023a/54009/100m/2025/GHS_POP_E2025_GLOBE_R2023A_54009_100_V1_0.tif"
MOLLWEIDE = "ESRI:54009"


class OsmPlace(NamedTuple):
    name: str
    kind: str  # city, town, village, suburb
    lon: float
    lat: float
    people: int | None  # its population tag


@dataclass
class Town:
    id: str
    name: str
    lon: float
    lat: float
    people: int
    outline: BaseGeometry  # lon/lat


class Cells(NamedTuple):
    """The 100 m cells someone lives in, in a town; ``town`` indexes the list of towns."""

    lon: np.ndarray
    lat: np.ndarray
    people: np.ndarray
    town: np.ndarray


class Rasters(Protocol):
    """Windows of the grids (``pop1k``: people per settlement cell, the same window as ``smod``), ``bounds`` (west, south, east, north) in Mollweide metres: the
    array (row 0 north), its west and north edges, and its cell size."""

    def smod(self, bounds) -> tuple[np.ndarray, float, float, float]: ...
    def pop1k(self, bounds) -> np.ndarray: ...
    def pop(self, bounds) -> tuple[np.ndarray, float, float, float]: ...


@lru_cache(maxsize=2)
def _transformer(forward: bool) -> Transformer:
    a, b = ("EPSG:4326", MOLLWEIDE) if forward else (MOLLWEIDE, "EPSG:4326")
    return Transformer.from_crs(a, b, always_xy=True)


def to_moll(lon, lat):
    return _transformer(True).transform(lon, lat)


def from_moll(x, y):
    return _transformer(False).transform(x, y)


class GhslRasters:
    """The published grids, read in windows over HTTP: the population file is 5.7 GB, and a
    region needs a few MB of it."""

    def __init__(self, smod: str = SMOD_URL, pop1k: str = POP1K_URL, pop: str = POP_URL) -> None:
        self.urls = {"smod": smod, "pop1k": pop1k, "pop": pop}

    def _read(self, which: str, bounds):
        import rasterio
        from rasterio.windows import Window, from_bounds

        note_read(f"ghsl/{self.urls[which].rsplit('/', 1)[1]}", self.urls[which])
        with rasterio.Env(GDAL_HTTP_MAX_RETRY=5, GDAL_HTTP_RETRY_DELAY=5, GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR",
                          CPL_VSIL_CURL_ALLOWED_EXTENSIONS=".tif"):
            with rasterio.open(f"/vsicurl/{self.urls[which]}") as d:
                w = from_bounds(*bounds, d.transform).round_offsets().round_lengths()
                w = w.intersection(Window(0, 0, d.width, d.height))
                a = d.read(1, window=w)
                t = d.window_transform(w)
        return a, t.c, t.f, t.a

    def smod(self, bounds):
        return self._read("smod", bounds)

    def pop1k(self, bounds):
        return np.maximum(self._read("pop1k", bounds)[0], 0)

    def pop(self, bounds):
        a, x0, y1, cell = self._read("pop", bounds)
        return np.maximum(a, 0), x0, y1, cell  # nodata is -200


def read_town_places(pbf: Path) -> list[OsmPlace]:
    """Cities, towns, villages and suburbs, each with its population tag where it has one. (The
    gazetteer's rank mixes populations with made-up ranks, so it can't weigh one town against
    another.)"""
    import osmium

    kinds = ("city", "town", "village", "suburb")
    out = []
    fp = osmium.FileProcessor(str(pbf), osmium.osm.NODE).with_filter(osmium.filter.TagFilter(*(("place", k) for k in kinds)))
    for o in fp:
        name = o.tags.get("name")
        if not name or not o.location.valid():
            continue
        people = re.sub(r"[,.  ]", "", o.tags.get("population", ""))
        out.append(OsmPlace(name, o.tags["place"], o.location.lon, o.location.lat,
                            int(people) if people.isascii() and people.isdigit() and int(people) > 0 else None))
    return out


#: GeoNames' places of 15,000 people or more: ``[name, lon, lat, people, country, division]``
OFFICIAL = Path(__file__).resolve().parents[3] / "engine/plausible/towns.json"


@lru_cache(maxsize=1)
def official_places() -> list[list]:
    if not OFFICIAL.exists():
        log.warning("no %s: places without a population on the map count as %d people", OFFICIAL, UNTAGGED_PEOPLE)
        return []
    return json.loads(OFFICIAL.read_text())


def _plain(name: str) -> str:
    folded = unicodedata.normalize("NFKD", name.casefold())
    return re.sub(r"[^\w]+", " ", "".join(c for c in folded if not unicodedata.combining(c))).strip()


@lru_cache(maxsize=1)
def _official_by_name() -> dict[str, list[list]]:
    by_name: dict[str, list[list]] = {}
    for o in official_places():
        by_name.setdefault(_plain(o[0]), []).append(o)
    return by_name


def _official_at(p: OsmPlace) -> list[list]:
    """The official places of ``p``'s name within about 10 km of it."""
    return [o for o in _official_by_name().get(_plain(p.name), []) if abs(o[1] - p.lon) < 0.15 and abs(o[2] - p.lat) < 0.1]


def _officially_in(p: OsmPlace, country: str) -> bool:
    """Whether the official list has ``p`` in ``country``, under its name or a shorter form of it
    ("Nogales" for Heroica Nogales)."""
    words = f" {_plain(p.name)} "
    return any(o[4] == country and abs(o[1] - p.lon) < 0.15 and abs(o[2] - p.lat) < 0.1 and f" {_plain(o[0])} " in words for o in official_places())


def with_official(places: list[OsmPlace]) -> list[OsmPlace]:
    """Places with no population on the map, given the official one where a place of that name is
    within about 10 km: it decides how much of a joined-up area is theirs, not what is shown."""
    out = []
    for p in places:
        if p.people is None and p.kind in ("city", "town"):
            near = [o[3] for o in _official_at(p)]
            p = p._replace(people=max(near) if near else None)
        out.append(p)
    return out


def split_cells(smod: np.ndarray, corner: tuple[float, float], cell: float, places: list[OsmPlace],
                xy: list[tuple[float, float]], people: np.ndarray) -> np.ndarray:
    """Which place each cell belongs to (an index into ``places``, -1 for none). ``corner`` is the
    grid's north-west corner and ``xy`` the places' points, in metres; ``people`` is how many live in each cell."""
    from scipy.ndimage import label

    areas, n = label(np.isin(smod, BUILT))  # joined edge to edge
    owner = np.full(smod.shape, -1, dtype=np.int32)
    h, w = smod.shape
    inside: dict[int, list[int]] = {}
    for i, (x, y) in enumerate(xy):
        c, r = int((x - corner[0]) // cell), int((corner[1] - y) // cell)
        if not (0 <= c < w and 0 <= r < h):
            continue
        k = int(areas[r, c])
        if not k:
            r0, c0 = max(0, r - SNAP_CELLS), max(0, c - SNAP_CELLS)
            rr, cc = np.nonzero(areas[r0:r + SNAP_CELLS + 1, c0:c + SNAP_CELLS + 1])
            if not len(rr):
                continue
            j = int(np.argmin((rr + r0 - r) ** 2 + (cc + c0 - c) ** 2))
            k = int(areas[rr[j] + r0, cc[j] + c0])
        inside.setdefault(k, []).append(i)
    rows, cols = np.nonzero(areas)
    by_area = np.argsort(areas[rows, cols], kind="stable")
    starts = np.searchsorted(areas[rows, cols][by_area], np.arange(1, n + 2))
    for k, here in inside.items():
        keep = [i for i in here if places[i].kind in ("city", "town")]
        if not keep:  # a place too small for a town of its own names the whole area
            rank = {"village": 1, "suburb": 0}
            keep = [max(here, key=lambda i: (rank[places[i].kind], places[i].people or 0))]
        cells = by_area[starts[k - 1]:starts[k]]
        r, c = rows[cells], cols[cells]
        cx, cy = corner[0] + (c + 0.5) * cell, corner[1] - (r + 0.5) * cell
        here_people = people[r, c]
        area_people = float(here_people.sum())
        if area_people < MIN_PEOPLE:
            continue
        # the density its people live at (each cell counted by its people): the plain average of an
        # area with wide thin suburbs would draw a city's circle over the towns next to it
        per_m2 = float((here_people.astype(np.float64) ** 2).sum()) / area_people / cell**2
        reach = {i: float(np.sqrt((places[i].people or UNTAGGED_PEOPLE) / (np.pi * per_m2))) for i in keep}
        far = {i: np.hypot(cx - xy[i][0], cy - xy[i][1]) for i in keep}
        while True:
            mine = _nearest(keep, reach, far, places)
            # a place whose own middle went to another is part of it: no sliver of it is left at the rim
            swallowed = [i for i in keep if mine[int(np.argmin(far[i]))] != i]
            # nor is one most of whose own circle went to bigger places: what is left would be listed
            # at a fraction of its size
            for i in set(keep) - set(swallowed):
                theirs = mine[far[i] < reach[i]]
                if len(theirs) and np.mean([reach[j] > reach[i] for j in theirs]) > SWALLOWED:
                    swallowed.append(i)
            if not swallowed or len(swallowed) == len(keep):
                break
            keep = [i for i in keep if i not in swallowed]
        owner[r, c] = mine
    return owner


def _nearest(keep: list[int], reach: dict[int, float], far: dict[int, np.ndarray], places: list[OsmPlace]) -> np.ndarray:
    """Each cell's place: the one whose edge is nearest."""
    best = np.full(len(far[keep[0]]), np.inf)
    mine = np.empty(len(best), dtype=np.int32)
    for i in keep:
        d = far[i] - reach[i]
        closer = d < best
        best[closer] = d[closer]
        mine[closer] = i
    # Jersey City lies well inside the circle New York needs. A city keeps what is in its own circle
    # and nearer to its middle than to the other's: between twins either side of a river, that line
    # is about the river
    near = np.empty(len(best))
    for i in keep:
        near[mine == i] = far[i][mine == i]
    for i in keep:
        if places[i].kind != "city" or (places[i].people or 0) < OWN_GROUND:
            continue
        ours = (far[i] < reach[i]) & (far[i] < near)
        near[ours] = far[i][ours]
        mine[ours] = i
    return mine


def _slug(name: str) -> str:
    return re.sub(r"[^\w]+", "-", name.casefold()).strip("-") or "town"


def _outline(mask: np.ndarray, x0: float, y1: float, cell: float) -> BaseGeometry:
    import rasterio.features
    import shapely
    from affine import Affine

    parts = [shape(g) for g, _ in rasterio.features.shapes(mask.astype(np.uint8), mask=mask, transform=Affine(cell, 0, x0, 0, -cell, y1))]
    return shapely.transform(shapely.unary_union(parts), lambda c: np.column_stack(from_moll(c[:, 0], c[:, 1])))


def _once(places: list[OsmPlace]) -> list[OsmPlace]:
    """Sorted, so ids don't depend on the extract's order; a place mapped twice is kept once, with
    its population if either has one."""
    out: list[OsmPlace] = []
    for p in sorted(places, key=lambda p: (p.name, p.kind, p.lon, p.lat, -(p.people or 0))):
        last = out[-1] if out else None
        if last and (last.name, last.kind) == (p.name, p.kind) and abs(last.lon - p.lon) < 0.005 and abs(last.lat - p.lat) < 0.005:
            out[-1] = last._replace(people=last.people or p.people)
        else:
            out.append(p)
    return out


#: A city's own districts are this near its middle (degrees, about 25 km).
PART_DEG = 0.25


def _parts(places: list[OsmPlace], parts: dict[str, tuple[str, ...]]) -> dict[int, int]:
    """Districts to count as their city: ``{district's index: city's index}``."""
    out = {}
    for c, city in enumerate(places):
        names = parts.get(city.name, ()) if city.kind == "city" else ()
        for i, p in enumerate(places):
            if p.name in names and abs(p.lon - city.lon) < PART_DEG and abs(p.lat - city.lat) < PART_DEG:
                out[i] = c
    return out


def find_towns(bbox, within: Callable[[float, float], bool] | None, places: list[OsmPlace], rasters: Rasters,
               abroad: BaseGeometry | None = None, country: str | None = None,
               parts: dict[str, tuple[str, ...]] | None = None) -> tuple[list[Town], Cells]:
    """The region's towns and the cells their people live in. A town is the region's when its own
    point is (``bbox`` and, where the region has one, ``within``); the places beyond the edge
    still take their share of an area that crosses it. Cells on ``abroad`` (other countries' land)
    are nobody's: El Paso's streets run on into Ciudad Juárez, whose places the extract lacks."""
    import shapely

    if abroad is not None and places:
        shapely.prepare(abroad)
        over = shapely.contains_xy(abroad, [p.lon for p in places], [p.lat for p in places])
        # the world map's borders are good to a kilometre or two: a town just over the line is kept
        # where the official list has it in this country (Nogales, not Johor Bahru). Its cells over
        # the line aren't
        places = [p for p, o in zip(places, over) if not o or (country and _officially_in(p, country))]
    places = with_official(_once(places))
    w, s, e, n = bbox
    ex, ey = to_moll(*(a.ravel() for a in np.meshgrid(np.linspace(w, e, 60), np.linspace(s, n, 60))))
    bounds = (ex.min() - MARGIN_M, ey.min() - MARGIN_M, ex.max() + MARGIN_M, ey.max() + MARGIN_M)
    smod, x0, y1, cell = rasters.smod(bounds)
    if abroad is not None:
        r, c = np.nonzero(np.isin(smod, BUILT))
        over = shapely.contains_xy(abroad, *from_moll(x0 + (c + 0.5) * cell, y1 - (r + 0.5) * cell))
        smod = smod.copy()
        smod[r[over], c[over]] = 0
    xy = list(zip(*to_moll([p.lon for p in places], [p.lat for p in places]))) if places else []
    owner = split_cells(smod, (x0, y1), cell, places, xy, rasters.pop1k(bounds))
    for i, whole in _parts(places, parts or {}).items():
        owner[owner == i] = whole

    rows, cols = np.nonzero(owner >= 0)
    own = owner[rows, cols]
    order = np.argsort(own, kind="stable")
    rows, cols, own = rows[order], cols[order], own[order]
    towns: list[Town] = []
    lon, lat, people, town = [], [], [], []
    used: dict[str, int] = {}

    def window(i: int):
        a, b = np.searchsorted(own, [i, i + 1])
        r0, r1, c0, c1 = rows[a:b].min(), rows[a:b].max() + 1, cols[a:b].min(), cols[a:b].max() + 1
        west, north = x0 + c0 * cell, y1 - r0 * cell
        return owner[r0:r1, c0:c1] == i, west, north, rasters.pop((west, y1 - r1 * cell, x0 + c1 * cell, north))

    here = [int(i) for i in np.unique(own) if w <= places[i].lon <= e and s <= places[i].lat <= n
            and (within is None or within(places[i].lon, places[i].lat))]
    with ThreadPoolExecutor(READERS) as pool:
        windows = pool.map(window, here)
    for i, (mask, west, north, (pop, px, py, pc)) in zip(here, windows):
        p = places[i]
        pr, pk = np.nonzero(pop > 0)
        cx, cy = px + (pk + 0.5) * pc, py - (pr + 0.5) * pc
        rr, cc = ((north - cy) // cell).astype(int), ((cx - west) // cell).astype(int)
        ok = (rr >= 0) & (cc >= 0) & (rr < mask.shape[0]) & (cc < mask.shape[1])
        ok[ok] = mask[rr[ok], cc[ok]]
        count = int(round(float(pop[pr[ok], pk[ok]].sum())))
        if count < MIN_PEOPLE:
            continue
        slug = _slug(p.name)
        used[slug] = used.get(slug, 0) + 1
        lo, la = from_moll(cx[ok], cy[ok])
        lon.append(lo)
        lat.append(la)
        people.append(pop[pr[ok], pk[ok]].astype(np.float32))
        town.append(np.full(len(lo), len(towns), dtype=np.int32))
        towns.append(Town(slug if used[slug] == 1 else f"{slug}-{used[slug]}", p.name, p.lon, p.lat, count,
                          _outline(mask, west, north, cell)))
    none = np.zeros(0)
    cells = Cells(*(np.concatenate(v) if v else none for v in (lon, lat, people, town)))
    log.info("%d towns of %d people or more, from %d places; %d inhabited cells", len(towns), MIN_PEOPLE, len(places), len(cells.lon))
    return towns, cells
