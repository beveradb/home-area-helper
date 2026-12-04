"""Read highway ways from an OSM extract into flat numpy arrays (one pass, all modes)."""

from __future__ import annotations

import logging
import shutil
import subprocess
from array import array
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import osmium

from .profiles import MODES, rule

log = logging.getLogger(__name__)

# Tags the profiles look at; everything else is dropped to keep the pass light.
_KEYS = (
    "highway", "area", "construction", "maxspeed", "oneway", "junction", "oneway:foot",
    "oneway:bicycle", "cycleway", "foot", "bicycle", "vehicle", "motorcar", "motor_vehicle",
    "access", "service", "surface", "sidewalk",
)


@dataclass
class ModeWays:
    usable: np.ndarray  # bool[W]
    forward: np.ndarray  # bool[W]
    backward: np.ndarray  # bool[W]
    speed: np.ndarray  # float32[W] m/s
    cls: np.ndarray  # uint8[W]


@dataclass
class WaySet:
    refs: np.ndarray  # int64[N] OSM node ids, ways concatenated
    lon: np.ndarray  # float64[N]
    lat: np.ndarray  # float64[N]
    way_start: np.ndarray  # int64[W+1]
    modes: dict[str, ModeWays]

    @property
    def n_ways(self) -> int:
        return len(self.way_start) - 1


def prefilter(pbf: Path, out: Path) -> Path:
    """Keep only highway ways (and their nodes) using osmium-tool, which is much faster
    than filtering in Python. Cached next to ``out``."""
    if out.exists() and out.stat().st_mtime >= pbf.stat().st_mtime:
        return out
    if shutil.which("osmium") is None:
        raise RuntimeError("osmium-tool is required (brew install osmium-tool)")
    subprocess.run(["osmium", "tags-filter", "--overwrite", "-o", str(out), str(pbf), "w/highway"], check=True)
    return out


def snapshot(pbf: Path) -> str:
    """When the extract was cut from the planet (Geofabrik writes it in the header), or ""."""
    r = subprocess.run(["osmium", "fileinfo", "-g", "header.option.osmosis_replication_timestamp", str(pbf)],
                       capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else ""


def merge_and_clip(pbfs: list[Path], bbox: list[float], out: Path, polygon: Path | None = None) -> Path:
    """Merge several OSM extracts and keep what lies in ``bbox`` (west, south, east, north):
    a region plus a margin across its borders, so journeys can start or end over the line.
    With ``polygon`` (a GeoJSON file, see ``hah/area.py``) the clip is to that shape instead,
    and administrative boundaries that cross its edge are kept whole (``admin.py`` can then say
    which state a place over the line is in).
    The extracts must be the same day's (see ``snapshot``).
    Cached at ``out``; rebuilt when any input is newer. The merged intermediate is removed."""
    inputs = [*pbfs, *([polygon] if polygon else [])]
    for pbf in inputs:
        if not pbf.exists():
            raise FileNotFoundError(pbf)
    if out.exists() and out.stat().st_size > 0 and all(out.stat().st_mtime >= p.stat().st_mtime for p in inputs):
        return out
    if shutil.which("osmium") is None:
        raise RuntimeError("osmium-tool is required (brew install osmium-tool)")
    # Extracts cut on different days hold different versions of the things on their shared
    # borders, and osmium then stops with "Node ID twice in input": say which to refresh.
    cut = {p.name: snapshot(p) for p in pbfs}
    if len({t for t in cut.values() if t}) > 1:
        raise RuntimeError("these extracts are from different days and can't be merged: "
                           + ", ".join(f"{n} ({t})" for n, t in cut.items())
                           + ". Delete the older ones from the cache so they download again.")
    out.parent.mkdir(parents=True, exist_ok=True)
    merged = out.with_name(out.name.replace(".osm.pbf", "") + ".merged.tmp.osm.pbf")
    clipped = out.with_name(out.name.replace(".osm.pbf", "") + ".clip.tmp.osm.pbf")
    try:
        subprocess.run(["osmium", "merge", "--overwrite", "-o", str(merged), *map(str, pbfs)], check=True)
        # A shape reaches into several neighbours, and the default clip cuts their boundaries where
        # they leave it: no "South Carolina" for Rock Hill to be in. The smart strategy keeps every
        # boundary relation that touches the shape whole (its outline only, nothing inside it).
        clip = (["--polygon", str(polygon), "--strategy", "smart", "-S", "types=boundary"] if polygon
                else ["--bbox", ",".join(str(v) for v in bbox)])
        subprocess.run(["osmium", "extract", "--overwrite", *clip, "-o", str(clipped), str(merged)], check=True)
        clipped.replace(out)  # atomic: a half-written extract never looks cached
    finally:
        merged.unlink(missing_ok=True)
        clipped.unlink(missing_ok=True)
    return out


def read_ways(pbf: Path, profile: str = "gb") -> WaySet:
    refs, lons, lats = array("q"), array("d"), array("d")
    starts = array("q", [0])
    per_mode = {m: (array("b"), array("b"), array("b"), array("f"), array("B")) for m in MODES}
    # Nodes must be read for the location cache; only ways are processed below.
    fp = osmium.FileProcessor(str(pbf), osmium.osm.NODE | osmium.osm.WAY).with_locations()
    n = 0
    for w in fp:
        if not w.is_way() or "highway" not in w.tags:
            continue
        tags = {k: w.tags[k] for k in _KEYS if k in w.tags}
        rules = {m: rule(m, tags, profile) for m in MODES}
        if not any(rules.values()):
            continue
        nodes = [(nd.ref, nd.lon, nd.lat) for nd in w.nodes if nd.location.valid()]
        if len(nodes) < 2:
            continue
        for ref, lo, la in nodes:
            refs.append(ref)
            lons.append(lo)
            lats.append(la)
        starts.append(len(refs))
        for m, r in rules.items():
            u, f, b, s, c = per_mode[m]
            u.append(r is not None)
            f.append(bool(r and r.forward))
            b.append(bool(r and r.backward))
            s.append(r.speed_ms if r else 0.0)
            c.append(r.road_class if r else 0)
        n += 1
        if n % 1_000_000 == 0:
            log.info("read %d ways", n)
    log.info("read %d usable ways, %d node refs", n, len(refs))
    return WaySet(
        refs=np.frombuffer(refs, dtype=np.int64).copy(),
        lon=np.frombuffer(lons, dtype=np.float64).copy(),
        lat=np.frombuffer(lats, dtype=np.float64).copy(),
        way_start=np.frombuffer(starts, dtype=np.int64).copy(),
        modes={
            m: ModeWays(
                usable=np.frombuffer(u, dtype=np.int8).astype(bool),
                forward=np.frombuffer(f, dtype=np.int8).astype(bool),
                backward=np.frombuffer(b, dtype=np.int8).astype(bool),
                speed=np.frombuffer(s, dtype=np.float32).copy(),
                cls=np.frombuffer(c, dtype=np.uint8).copy(),
            )
            for m, (u, f, b, s, c) in per_mode.items()
        },
    )
