"""Build tiled reverse road graphs for every mode from an OSM extract."""

from __future__ import annotations

import json
import logging
from pathlib import Path

from .extract import prefilter, read_ways
from .graph import build_graph
from .profiles import CYCLE_MS, WALK_MS, drive_max_ms
from .tiles import write_tiles

log = logging.getLogger(__name__)

# Tile zoom and edge split length per mode; see docs/DATA.md for the size trade-offs.
MODE_CONFIG = {
    "walk": {"z": 12, "split_m": 250.0, "maxSpeedMs": WALK_MS},
    "cycle": {"z": 11, "split_m": 250.0, "maxSpeedMs": CYCLE_MS},
    "drive": {"z": 10, "split_m": None, "maxSpeedMs": 112 / 3.6},
}


def build_roads(pbf: Path, out_dir: Path, modes: list[str] | None = None, profile: str = "gb") -> dict:
    """``profile`` picks the country's drive speeds and speed-limit conventions (roads/profiles.py)."""
    roads_dir = out_dir / "roads"
    filtered = prefilter(pbf, pbf.with_name(pbf.stem.replace(".osm", "") + ".highways.osm.pbf"))
    ways = read_ways(filtered, profile=profile)
    summary = {}
    for mode in modes or list(MODE_CONFIG):
        cfg = MODE_CONFIG[mode]
        g = build_graph(ways, mode, cfg["split_m"])
        stats = write_tiles(g, mode, cfg["z"], roads_dir)
        log.info("%s: %d nodes, %d edges, %d tiles, %.1f MB (max tile %.0f KB)", mode, stats.nodes, stats.edges,
                 stats.tiles, stats.bytes / 1e6, stats.max_tile_bytes / 1e3)
        top = drive_max_ms(profile) if mode == "drive" else cfg["maxSpeedMs"]
        summary[mode] = {"z": cfg["z"], "maxSpeedMs": top, "nodes": stats.nodes, "edges": stats.edges,
                         "tiles": stats.tiles, "bytes": stats.bytes, "maxTileBytes": stats.max_tile_bytes}
    meta_path = roads_dir / "roads-meta.json"
    existing = json.loads(meta_path.read_text()) if meta_path.exists() and modes else {}
    meta_path.write_text(json.dumps({**existing, **summary}, indent=1))  # building some modes keeps the others
    return summary
