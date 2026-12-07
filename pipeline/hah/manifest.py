"""Assemble a region's manifest.json from the per-step metadata files in its output dir."""

from __future__ import annotations

import datetime as dt
import json
from pathlib import Path

import jsonschema

from .find import FIND_META
from .geocode import NEAR_META

SCHEMA = json.loads((Path(__file__).parent / "manifest.schema.json").read_text())

MODES = {
    "walk": {"label": "Walk", "enabled": True},
    "cycle": {"label": "Cycle", "enabled": True},
    "drive": {"label": "Drive", "enabled": True},
    "bus": {"label": "Bus", "enabled": False, "note": "Coming soon"},
    "coach": {"label": "Coach", "enabled": False, "note": "Coming soon"},
    "train": {"label": "Train, Tube & tram", "enabled": False, "note": "Coming soon"},
    "transit": {"label": "Any public transport", "enabled": False, "note": "Coming soon"},
}


def _distinct_feeds(feeds: list[dict]) -> list[dict]:
    """One credit per publisher (a region's many BODS regions share one)."""
    seen: dict[str, dict] = {}
    for f in feeds:
        if f.get("connections", 1) > 0:
            seen.setdefault(f["name"], f)
    return list(seen.values())


def check(manifest: dict) -> None:
    """The schema, and what it can't say: an ``area`` is a closed ring."""
    jsonschema.validate(manifest, SCHEMA)
    area = manifest.get("area")
    if area is not None and area[0] != area[-1]:
        raise ValueError("manifest area must be a closed ring: its first corner repeated last")


def _closed(ring: list[list[float]]) -> list[list[float]]:
    ring = [[float(x), float(y)] for x, y in ring]
    return ring if ring[0] == ring[-1] else [*ring, ring[0]]


def _read(path: Path) -> dict:
    if not path.exists():
        raise FileNotFoundError(f"{path} missing: run the step that produces it first")
    return json.loads(path.read_text())


def build_manifest(out_dir: Path, region: dict, *, version: str | None = None, tuning: dict | None = None,
                   portals: list[str], attribution: list[dict], locale: str = "en-GB", postcode: str = "uk",
                   listings: dict | None = None, state: dict | None = None, language: str | None = None,
                   home_links: list[dict] | None = None, mode_labels: dict[str, str] | None = None) -> dict:
    """``locale`` picks the app's spelling and terms, ``postcode`` how it reads postcode-like
    input (``uk``, ``us-zip`` or ``nl``), ``language`` the language addresses are written in where it
    isn't English (``nl``: the number after the street), ``listings`` the in-site listings service, if the region has one.
    A ``region`` clipped to a ring (``area``, see ``area.py``) publishes it, so the app accepts a
    place only where there is data; one clipped to its ``bbox`` has no ``area``."""
    zones = _read(out_dir / "zones-meta.json")
    roads = _read(out_dir / "roads" / "roads-meta.json")
    basemap = _read(out_dir / "basemap" / "basemap-meta.json")
    walk_meta = out_dir / "walkability-meta.json"  # optional: regions can ship without it
    walk = json.loads(walk_meta.read_text()) if walk_meta.exists() else None
    transit_meta = out_dir / "transit-meta.json"  # optional: public transport timetables (transit.py)
    transit = json.loads(transit_meta.read_text()) if transit_meta.exists() else None
    modes = {m: dict(v) for m, v in MODES.items()}
    for m, label in (mode_labels or {}).items():
        modes[m]["label"] = label
    if transit:
        for m, cats in transit["modes"].items():
            modes[m] = {"label": modes[m]["label"], "enabled": True}
        for m in ("bus", "coach", "train", "transit"):
            if m not in transit["modes"]:
                modes[m] = {"label": modes[m]["label"], "enabled": False, "note": "No timetables for this here"}
        attribution = [*attribution, *({"text": f"Timetables: {f['name']}", "url": f["url"]} for f in _distinct_feeds(transit["feeds"]))]
    manifest = {
        "id": region["id"],
        "name": region["name"],
        "version": version or dt.date.today().isoformat(),
        "builtAt": dt.datetime.now(dt.UTC).isoformat(timespec="seconds"),
        "bbox": region["bbox"],
        **({"area": _closed(region["area"])} if region.get("area") else {}),
        "defaultView": region["defaultView"],
        "units": region["units"],
        "locale": locale,
        "arriveBy": "09:00",
        "modes": modes,
        "roads": {m: {"z": v["z"], "maxSpeedMs": v["maxSpeedMs"]} for m, v in roads.items()},
        "tuning": tuning or {},
        **({"transit": {"stops": "transit/stops.bin", "date": transit["date"], "windowStartS": transit["windowStartS"],
                        "windowS": transit["windowS"], "trips": transit["trips"],
                        "layers": [{k: layer[k] for k in ("id", "z", "maxSpeedMs", "cats")} for layer in transit["layers"]],
                        "modes": transit["modes"]}} if transit else {}),
        "zones": {"file": "zones.pmtiles", **{k: zones[k] for k in ("layer", "minzoom", "maxzoom", "indicators", "nations", "decileNote")},
                  # said beside a criterion in use, where the region's zone data stops at a border
                  **({"coverageNote": zones["coverageNote"]} if zones.get("coverageNote") else {})},
        **({"walkability": {k: walk[k] for k in ("file", "layer", "minzoom", "maxzoom", "step", "note")}} if walk else {}),
        "geocode": {"postcodes": "geocode/pc/{outward}.json", "names": "geocode/names/{key}.json",
                    "postcode": postcode,
                    **({"language": language} if language else {}),
                    **({"state": state} if state else {}),
                    **({"near": NEAR_META} if (out_dir / "geocode" / "near").is_dir() else {}),
                    **({"find": FIND_META} if (out_dir / "geocode" / "find" / "keys").is_dir() else {}),
                    **({"admin": "geocode/admin.json"} if (out_dir / "geocode" / "admin.json").is_file() else {})},
        "basemap": {k: basemap[k] for k in ("file", "glyphs", "sprite", "maxzoom")},
        "portals": portals,
        # rough links (a circle or box around an area) for finding homes where no site takes its shape
        **({"homeLinks": home_links} if home_links else {}),
        **({"listings": listings} if listings else {}),
        "attribution": attribution,
    }
    check(manifest)
    (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=1))
    return manifest
