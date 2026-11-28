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


def extract_basemap(bbox: list[float], maxzoom: int, key: str, *, build: str | None = None, refresh: bool = False) -> Path:
    dest = cache_dir() / "basemap" / f"{key}-z{maxzoom}.pmtiles"
    if dest.exists() and not refresh:
        return dest
    build = build or latest_build()
    tmp = dest.with_suffix(".tmp.pmtiles")
    subprocess.run(
        ["pmtiles", "extract", f"https://build.protomaps.com/{build}", str(tmp),
         f"--bbox={','.join(str(v) for v in bbox)}", f"--maxzoom={maxzoom}", "--download-threads=8"],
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


def build_basemap(out_dir: Path, bbox: list[float], key: str, maxzoom: int = 13) -> dict:
    src = extract_basemap(bbox, maxzoom, key)
    dest = out_dir / "basemap" / f"{key}.pmtiles"
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists() or dest.is_symlink():
        dest.unlink()
    dest.symlink_to(src)  # large; publish uploads the target
    info = install_assets(out_dir)
    meta = {"file": f"basemap/{key}.pmtiles", "maxzoom": maxzoom, "bytes": src.stat().st_size,
            "glyphs": "basemap/fonts/{fontstack}/{range}.pbf", "sprite": "basemap/sprites/v4", **info}
    (out_dir / "basemap" / "basemap-meta.json").write_text(json.dumps(meta, indent=1))
    log.info("basemap: %.0f MB, %d font files, %d sprite files", meta["bytes"] / 1e6, info["fonts"], info["sprites"])
    return meta
