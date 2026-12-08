"""Self-hosted basemap: a Protomaps vector-tile extract for the region plus fonts and sprites,
so the map has no runtime dependency on any third party."""

from __future__ import annotations

import json
import logging
import shutil
import subprocess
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
                    outline: dict | None = None, minzoom: int = 0) -> Path:
    """The region's tiles from the Protomaps build: its box, or, given an ``outline`` (a GeoJSON
    feature: ``area.country_outline``), only the tiles that touch that shape. ``minzoom`` above 0
    cuts a band of zooms (``build_basemap``'s ``bands``)."""
    dest = cache_dir() / "basemap" / (f"{key}-z{maxzoom}.pmtiles" if not minzoom else f"{key}-z{minzoom}-{maxzoom}.pmtiles")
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
                  bands: tuple[int, ...] = ()) -> dict:
    """``bands``: zooms at which a new file starts, for a country whose basemap is over the 500 MB
    a file may be (Sweden to z13 is 992 MB even cut to its outline): ``(12, 13)`` with ``maxzoom``
    13 writes ``<key>.pmtiles`` (zooms 0 to 11), ``<key>-z12.pmtiles`` and ``<key>-z13.pmtiles``,
    and the manifest lists the later ones in ``basemap.more`` for the app to read by zoom."""
    starts = [0, *sorted(b for b in bands if 0 < b <= maxzoom)]
    ends = [*(s - 1 for s in starts[1:]), maxzoom]
    (out_dir / "basemap").mkdir(parents=True, exist_ok=True)
    for old in (out_dir / "basemap").glob(f"{key}*.pmtiles"):
        old.unlink()
    files = []
    for lo, hi in zip(starts, ends, strict=True):
        src = extract_basemap(bbox, hi, key, outline=outline, minzoom=lo)
        name = f"{key}.pmtiles" if lo == 0 else f"{key}-z{lo}.pmtiles"
        (out_dir / "basemap" / name).symlink_to(src)  # large; publish uploads the target
        files.append({"file": f"basemap/{name}", "minzoom": lo, "maxzoom": hi, "bytes": src.stat().st_size})
    src = cache_dir() / "basemap"  # (only its files' sizes are reported below)
    info = install_assets(out_dir)
    meta = {"file": files[0]["file"], "maxzoom": maxzoom, "bytes": sum(f["bytes"] for f in files),
            **({"more": [{k: f[k] for k in ("file", "minzoom", "maxzoom")} for f in files[1:]]} if len(files) > 1 else {}),
            "glyphs": "basemap/fonts/{fontstack}/{range}.pbf", "sprite": "basemap/sprites/v4", **info}
    (out_dir / "basemap" / "basemap-meta.json").write_text(json.dumps(meta, indent=1))
    log.info("basemap: %.0f MB, %d font files, %d sprite files", meta["bytes"] / 1e6, info["fonts"], info["sprites"])
    return meta
