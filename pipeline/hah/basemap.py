"""Self-hosted basemap: a Protomaps vector-tile extract for the region plus fonts and sprites,
so the map has no runtime dependency on any third party."""

from __future__ import annotations

import json
import logging
import math
import re
import shutil
import subprocess
import tempfile
import zipfile
from pathlib import Path

import requests

from .sources import USER_AGENT, Source, cache_dir, fetch

log = logging.getLogger(__name__)

ASSETS = Source(
    key="basemap/basemaps-assets.zip",
    url="https://github.com/protomaps/basemaps-assets/archive/refs/heads/main.zip",
    licence="OFL (fonts), BSD-3 (sprites)",
    attribution="Protomaps basemaps assets",
)
BUILDS = "https://build-metadata.protomaps.dev/builds.json"
SPRITES = ("light", "dark")


def latest_build() -> str:
    r = requests.get(BUILDS, timeout=60, headers={"User-Agent": USER_AGENT})
    r.raise_for_status()
    builds = [b["key"] for b in r.json()]
    # the newest build can still be uploading; take the second newest
    return sorted(builds)[-2]


def extract_basemap(bbox: list[float], maxzoom: int, key: str, *, build: str | None = None, refresh: bool = False,
                    outline: dict | None = None, minzoom: int = 0, x: tuple[int, int] | None = None) -> Path:
    """The region's tiles from the Protomaps build: its box, or, given an ``outline`` (a GeoJSON
    feature: ``area.country_outline``), only the tiles that touch that shape. ``minzoom`` above 0
    cuts a band of zooms (``build_basemap``'s ``bands``). ``x``: a stripe of the band (tile
    columns x[0] <= x < x[1] at ``minzoom``); it only names the cached file, as ``outline`` is
    then the stripe's own shape (``stripe_region``)."""
    dest = cache_dir() / "basemap" / f"{_cache_name(key, minzoom, maxzoom, x)}.pmtiles"
    if dest.exists() and not refresh:
        return dest
    build = build or latest_build()
    tmp = dest.with_suffix(".tmp.pmtiles")
    dest.parent.mkdir(parents=True, exist_ok=True)  # a fresh cache (a cloud builder's first run) has no basemap/
    if outline is not None:
        shape_file = dest.with_suffix(".outline.geojson")
        shape_file.write_text(json.dumps(outline))
        where = f"--region={shape_file}"
    else:
        where = f"--bbox={','.join(str(v) for v in bbox)}"
    subprocess.run(
        ["pmtiles", "extract", f"https://build.protomaps.com/{build}", str(tmp), where, f"--maxzoom={maxzoom}",
         *([f"--minzoom={minzoom}"] if minzoom else []), "--download-threads=8"],
        check=True,
    )
    tmp.replace(dest)
    return dest


def _cache_name(key: str, minzoom: int, maxzoom: int, x: tuple[int, int] | None = None) -> str:
    name = f"{key}-z{maxzoom}" if not minzoom else f"{key}-z{minzoom}-{maxzoom}"
    return name if x is None else f"{name}-x{x[0]}-{x[1]}"


# ---------------------------------------------------------------------------------------------
# a band of zooms split by area

#: a band is split once its extract would be over this: under publish.MAX_OBJECT_BYTES (500 MB)
#: with room to spare, as the dry run's figure is rounded and isn't the file to the byte
SPLIT_BYTES = 450_000_000
#: a basemap cut to a country's outline keeps zooms 0 to CONTEXT_ZOOM uncut, over its box and
#: CONTEXT_MARGIN_DEG more, so the first view isn't the country floating in blank sea: cut tiles stop
#: a tile row past the border, and at zoom 5 that is a band of nothing under southern Canada
#: (2026-12-09). Canada's costs 47 MB, Norway's 43 MB.
CONTEXT_ZOOM = 7
CONTEXT_MARGIN_DEG = 10.0
_SIZE = re.compile(r"archive size of ([\d.]+)\s*([kKMGT]?i?B)\b")
_UNITS = {"B": 1, "kB": 1e3, "KB": 1e3, "MB": 1e6, "GB": 1e9, "TB": 1e12,
          "KiB": 2**10, "MiB": 2**20, "GiB": 2**30, "TiB": 2**40}
# a stripe's shape stops this far (degrees) inside its columns' edges, so pmtiles doesn't take the
# column next door for touching it; far under a tile's width at any zoom served (z20: 3e-4)
_INSET = 1e-7


def parse_dry_run(text: str) -> int:
    """Bytes, from the last line of ``pmtiles extract --dry-run`` ("... for an archive size of 1.2 GB")."""
    found = _SIZE.findall(text)
    if not found:
        raise ValueError(f"no archive size in pmtiles' dry run: {text[-300:]!r}")
    n, unit = found[-1]
    return int(float(n) * _UNITS[unit])


def extract_size(build: str, region: dict, minzoom: int, maxzoom: int) -> int:
    """What ``pmtiles extract`` would write for ``region`` (a GeoJSON feature) and these zooms,
    from a dry run, which reads only the archive's directories. (Tests replace this.)"""
    with tempfile.TemporaryDirectory() as d:
        shape_file = Path(d) / "region.geojson"
        shape_file.write_text(json.dumps(region))
        r = subprocess.run(
            ["pmtiles", "extract", f"https://build.protomaps.com/{build}", "/dev/null", f"--region={shape_file}",
             f"--minzoom={minzoom}", f"--maxzoom={maxzoom}", "--dry-run"],
            check=True, capture_output=True, text=True,
        )
    return parse_dry_run(r.stdout + r.stderr)


def tile_x(lon: float, z: int) -> int:
    """The tile column at zoom ``z`` that holds longitude ``lon``."""
    n = 1 << z
    return min(n - 1, max(0, math.floor((lon + 180) / 360 * n)))


def column_lon(x: int, z: int) -> float:
    """The west edge of tile column ``x`` at zoom ``z``."""
    return x / (1 << z) * 360 - 180


def region_shape(bbox: list[float], outline: dict | None):
    """The basemap's area as a shapely geometry: the outline (a GeoJSON feature, collection or
    geometry), or else the box."""
    from shapely.geometry import box, shape
    from shapely.ops import unary_union

    if outline is None:
        return box(*bbox)
    if outline.get("type") == "FeatureCollection":
        return unary_union([shape(f["geometry"]) for f in outline["features"]])
    return shape(outline["geometry"] if outline.get("type") == "Feature" else outline)


def _feature(geom) -> dict:
    from shapely.geometry import mapping

    return {"type": "Feature", "properties": {}, "geometry": json.loads(json.dumps(mapping(geom)))}  # lists, not tuples


def stripe_region(geom, x: tuple[int, int], z: int) -> dict | None:
    """The part of ``geom`` in tile columns x[0] <= x < x[1] at zoom ``z`` as a GeoJSON feature,
    or None where there's none."""
    from shapely.geometry import MultiPolygon, box

    part = geom.intersection(box(column_lon(x[0], z) + _INSET, -90, column_lon(x[1], z) - _INSET, 90))
    polys = [p for g in getattr(part, "geoms", [part]) if g.geom_type in ("Polygon", "MultiPolygon")
             for p in getattr(g, "geoms", [g]) if not p.is_empty]
    if not polys:
        return None
    return _feature(polys[0] if len(polys) == 1 else MultiPolygon(polys))


def plan_stripes(geom, minzoom: int, maxzoom: int, size, *, limit: int = SPLIT_BYTES) -> list[tuple[int, int, int]]:
    """A band of zooms as stripes of whole tile columns at ``minzoom``, west to east, each under
    ``limit``: the columns are halved until each piece fits, each measured with
    ``size(region, minzoom, maxzoom)``. Returns (x0, x1, bytes) per stripe (columns x0 <= x < x1),
    contiguous: x1 of one is x0 of the next (columns with no land join the stripe to their west)."""
    w, _, e, _ = geom.bounds
    whole = (tile_x(w, minzoom), tile_x(e, minzoom) + 1)
    pieces: list[tuple[int, int, int]] = []

    def split(x0: int, x1: int) -> None:
        region = stripe_region(geom, (x0, x1), minzoom)
        if region is None:
            return
        n = size(region, minzoom, maxzoom)
        if n <= limit:
            pieces.append((x0, x1, n))
            return
        if x1 - x0 <= 1:
            raise SystemExit(f"basemap z{minzoom}-{maxzoom}: one tile column ({x0}) is {n / 1e6:.0f} MB, over "
                             f"{limit / 1e6:.0f} MB: start a band at a higher zoom (basemap_bands)")
        mid = (x0 + x1) // 2
        split(x0, mid)
        split(mid, x1)

    split(*whole)
    pieces.sort()
    out = [(x0, pieces[i + 1][0] if i + 1 < len(pieces) else whole[1], n) for i, (x0, _, n) in enumerate(pieces)]
    if out:
        out[0] = (whole[0], out[0][1], out[0][2])
    return out


def plan_band(geom, lo: int, hi: int, size, *, limit: int = SPLIT_BYTES) -> list[tuple[int, int, tuple[int, int] | None]]:
    """How a band of zooms ``lo``..``hi`` is cut into files, each (minzoom, maxzoom, x or None):
    whole if it fits under ``limit``; else in stripes (``plan_stripes``). The first band (``lo`` 0)
    can't be striped at its own minzoom (z0 is one tile), so it keeps as many of its low zooms
    whole as fit in one file and stripes the rest."""
    whole = _feature(geom)
    if size(whole, lo, hi) <= limit:
        return [(lo, hi, None)]
    head: list[tuple[int, int, tuple[int, int] | None]] = []
    if lo == 0:
        start = next((s for s in range(hi, 0, -1) if size(whole, 0, s - 1) <= limit), None)
        if start is None:
            raise SystemExit(f"basemap: zoom 0 alone is over {limit / 1e6:.0f} MB")
        head, lo = [(0, start - 1, None)], start
    stripes = plan_stripes(geom, lo, hi, size, limit=limit)
    if len(stripes) == 1:  # the zooms left after the head fit in one file
        return [*head, (lo, hi, None)]
    return [*head, *((lo, hi, (x0, x1)) for x0, x1, _ in stripes)]


def install_assets(out_dir: Path) -> dict:
    """Copy fonts (all Noto stacks) and the light/dark v4 sprites into out_dir/basemap."""
    zpath = fetch(ASSETS)
    base = out_dir / "basemap"
    fonts = sprites = 0
    with zipfile.ZipFile(zpath) as z:
        for info in z.infolist():
            parts = info.filename.split("/", 1)
            if len(parts) < 2 or info.is_dir():
                continue
            rel = parts[1]
            if rel.startswith("fonts/") and rel.endswith(".pbf"):
                fonts += 1
            elif rel.startswith("sprites/v4/") and rel.split("/")[-1].split(".")[0].split("@")[0] in SPRITES:
                sprites += 1
            else:
                continue
            target = base / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            with z.open(info) as src, open(target, "wb") as dst:
                shutil.copyfileobj(src, dst)
    return {"fonts": fonts, "sprites": sprites}


def build_basemap(out_dir: Path, bbox: list[float], key: str, maxzoom: int = 13, outline: dict | None = None,
                  bands: tuple[int, ...] = (), *, limit: int = SPLIT_BYTES) -> dict:
    """``bands``: zooms at which a new file starts, for a country whose basemap is over the 500 MB
    a file may be (Sweden to z13 is 992 MB even cut to its outline): ``(12, 13)`` with ``maxzoom``
    13 writes ``<key>.pmtiles`` (zooms 0 to 11), ``<key>-z12.pmtiles`` and ``<key>-z13.pmtiles``,
    and the manifest lists the later ones in ``basemap.more`` for the app to read by zoom.

    Any band whose file would still be over ``limit`` is split by area, on its own (``plan_band``):
    into stripes of tile columns, ``<key>-z<lo>-0.pmtiles``, ``-1`` … west to east, each listed in
    ``more`` with its columns (``"x": [x0, x1]`` at the band's minzoom). The first band keeps
    its low zooms whole in ``<key>.pmtiles`` and stripes the rest. Sizes come from pmtiles' dry
    runs; a split is remembered in the cache (``<name>.plan.json``) so a rebuild doesn't measure
    again. A band that fits is built exactly as before."""
    context = outline is not None and maxzoom > CONTEXT_ZOOM
    starts = sorted({0, *(b for b in bands if 0 < b <= maxzoom), *([CONTEXT_ZOOM + 1] if context else [])})
    ends = [*(s - 1 for s in starts[1:]), maxzoom]
    (out_dir / "basemap").mkdir(parents=True, exist_ok=True)
    for old in (out_dir / "basemap").glob(f"{key}*.pmtiles"):
        old.unlink()
    build: str | None = None
    geom = None

    def size(region: dict, lo: int, hi: int) -> int:
        nonlocal build
        build = build or latest_build()
        n = extract_size(build, region, lo, hi)
        log.info("basemap z%d-%d: %.0f MB for %s", lo, hi, n / 1e6, region_shape([], region).bounds)
        return n

    files = []
    for lo, hi in zip(starts, ends, strict=True):
        plan_file = cache_dir() / "basemap" / f"{_cache_name(key, lo, hi)}.plan.json"
        cached = cache_dir() / "basemap" / f"{_cache_name(key, lo, hi)}.pmtiles"
        if context and lo == 0:
            # the context band: the box and a margin, not cut, small enough for one file
            m = CONTEXT_MARGIN_DEG
            wide = [max(bbox[0] - m, -180.0), max(bbox[1] - m, -85.0), min(bbox[2] + m, 180.0), min(bbox[3] + m, 85.0)]
            src = extract_basemap(wide, hi, f"{key}-context", minzoom=0, build=build)
            (out_dir / "basemap" / f"{key}.pmtiles").symlink_to(src)
            files.append({"file": f"basemap/{key}.pmtiles", "minzoom": 0, "maxzoom": hi, "bytes": src.stat().st_size})
            continue
        if plan_file.exists():
            pieces = [(a, b, tuple(x) if x else None) for a, b, x in json.loads(plan_file.read_text())]
        elif cached.exists() and cached.stat().st_size <= limit:
            pieces = [(lo, hi, None)]  # built before and fits: no need to measure
        else:
            geom = geom if geom is not None else region_shape(bbox, outline)
            pieces = plan_band(geom, lo, hi, size, limit=limit)
            if len(pieces) > 1:
                plan_file.parent.mkdir(parents=True, exist_ok=True)
                plan_file.write_text(json.dumps([[a, b, list(x) if x else None] for a, b, x in pieces]))
                log.info("basemap z%d-%d split by area: %s", lo, hi, pieces)
        stripe_no: dict[int, int] = {}
        for a, b, x in pieces:
            if x is None:
                src = extract_basemap(bbox, b, key, outline=outline, minzoom=a, build=build)
                name = f"{key}.pmtiles" if a == 0 else f"{key}-z{a}.pmtiles"
            else:
                geom = geom if geom is not None else region_shape(bbox, outline)
                region = stripe_region(geom, x, a)
                if region is None:
                    raise SystemExit(f"basemap z{a}-{b}: stripe {x} has no land (a stale {plan_file.name}?)")
                src = extract_basemap(bbox, b, key, outline=region, minzoom=a, x=x, build=build)
                n = stripe_no[a] = stripe_no.get(a, -1) + 1
                name = f"{key}-z{a}-{n}.pmtiles"
            (out_dir / "basemap" / name).symlink_to(src)  # large; publish uploads the target
            files.append({"file": f"basemap/{name}", "minzoom": a, "maxzoom": b, "bytes": src.stat().st_size,
                          **({"x": list(x)} if x else {})})
    info = install_assets(out_dir)
    more = [{k: f[k] for k in ("file", "minzoom", "maxzoom", "x") if k in f} for f in files[1:]]
    meta = {"file": files[0]["file"], "maxzoom": maxzoom, "bytes": sum(f["bytes"] for f in files),
            **({"more": more} if more else {}),
            "glyphs": "basemap/fonts/{fontstack}/{range}.pbf", "sprite": "basemap/sprites/v4", **info}
    (out_dir / "basemap" / "basemap-meta.json").write_text(json.dumps(meta, indent=1))
    log.info("basemap: %.0f MB, %d font files, %d sprite files", meta["bytes"] / 1e6, info["fonts"], info["sprites"])
    return meta
