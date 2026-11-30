"""Build the small committed region used by the app's end-to-end tests (app/e2e/data/).

Peterborough city centre (~3.4 x 3.3 km): roads and places from
tests/fixtures/e2e/peterborough.osm.pbf, real deprivation zones and PE1/PE2/PE3 postcodes
clipped from a full GB build, and walkability clipped from that build's score grid. No basemap (the app must cope without one).

    uv run python scripts/make_e2e_region.py --gb out/gb
"""

from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path

from shapely.geometry import box, shape

from hah.geocode import NEAR_META, add_context, read_places, write_gazetteer, write_near
from hah.manifest import MODES
from hah.roads.build import MODE_CONFIG
from hah.roads.extract import read_ways
from hah.roads.graph import build_graph
from hah.roads.tiles import write_tiles
from hah.zones.build import write_pmtiles

ROOT = Path(__file__).resolve().parents[2]
PBF = ROOT / "pipeline/tests/fixtures/e2e/peterborough.osm.pbf"
OUT = ROOT / "app/e2e/data"
BBOX = (-0.275, 52.560, -0.225, 52.590)


def add_walkability(region: Path, gb: Path) -> dict:
    """Walkability clipped from the full GB build's score grid (the test extract has no shops
    or amenities to score from); writes walkability.pmtiles, returns the manifest entry."""
    from hah.walkability.build import clip_grid, load_grid, write_pmtiles

    write_pmtiles(clip_grid(load_grid(gb / "walkability-grid.npz"), BBOX), region / "walkability.pmtiles")
    meta = json.loads((gb / "walkability-meta.json").read_text())
    return {k: meta[k] for k in ("file", "layer", "minzoom", "maxzoom", "step", "note")}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--gb", default=str(ROOT / "pipeline/out/gb"), help="a full GB build to clip zones/postcodes from")
    ap.add_argument("--walkability-only", action="store_true", help="only (re)build walkability into the existing region")
    ap.add_argument("--near-only", action="store_true", help="only (re)build the places-by-cell files into the existing region")
    args = ap.parse_args()
    gb = Path(args.gb)
    region = OUT / "e2e"
    if args.walkability_only:
        m = json.loads((region / "manifest.json").read_text())
        m["walkability"] = add_walkability(region, gb)
        (region / "manifest.json").write_text(json.dumps(m, indent=1))
        print("added walkability to", region)
        return
    if args.near_only:
        m = json.loads((region / "manifest.json").read_text())
        write_near(read_places(PBF), region)
        m["geocode"]["near"] = NEAR_META
        (region / "manifest.json").write_text(json.dumps(m, indent=1))
        print("added places by cell to", region)
        return
    shutil.rmtree(OUT, ignore_errors=True)
    region.mkdir(parents=True)

    ways = read_ways(PBF)
    roads_meta = {}
    for mode, cfg in MODE_CONFIG.items():
        g = build_graph(ways, mode, cfg["split_m"])
        write_tiles(g, mode, cfg["z"], region / "roads")
        roads_meta[mode] = {"z": cfg["z"], "maxSpeedMs": cfg["maxSpeedMs"]}

    # zones clipped from the GB tileset
    if True:  # zones re-exported from the cached full-resolution boundaries, clipped to the box
        features = []
        clip = box(*BBOX)
        from hah.sources import cache_dir

        for path in (cache_dir() / "zones/lsoa21_bfe.geojsonseq",):
            with open(path) as f:
                for line in f:
                    feat = json.loads(line)
                    geom = shape(feat["geometry"])
                    if geom.intersects(clip):
                        features.append((feat["properties"]["LSOA21CD"], feat["geometry"]))
        from hah.regions.gb import IOD2025
        from hah.sources import fetch
        from hah.zones.readers import read_england_iod2025

        eng = read_england_iod2025(fetch(IOD2025))
        feats = [
            {"type": "Feature", "properties": {"c": c, "n": eng[c].name, "nat": "eng", **eng[c].deciles}, "geometry": g}
            for c, g in features
            if c in eng
        ]
        write_pmtiles(feats, region / "zones.pmtiles")
    gb_meta = json.loads((gb / "zones-meta.json").read_text())

    pc_dir = region / "geocode/pc"
    pc_dir.mkdir(parents=True)
    for outward in ("PE1", "PE2", "PE3"):
        shutil.copy(gb / f"geocode/pc/{outward}.json", pc_dir / f"{outward}.json")
    entries = read_places(PBF)
    add_context(entries)
    write_gazetteer(entries, region)
    write_near(entries, region)

    manifest = {
        "id": "e2e",
        "name": "Peterborough (test region)",
        "version": "e2e",
        "builtAt": "2026-11-28T00:00:00+00:00",
        "bbox": list(BBOX),
        "defaultView": {"center": [-0.25, 52.575], "zoom": 12},
        "units": "imperial",
        "locale": "en-GB",
        "arriveBy": "09:00",
        "modes": MODES,
        "roads": roads_meta,
        "tuning": json.loads((ROOT / "pipeline/hah/regions/gb_tuning.json").read_text())
        if (ROOT / "pipeline/hah/regions/gb_tuning.json").exists()
        else {},
        "zones": {"file": "zones.pmtiles", **{k: gb_meta[k] for k in ("layer", "minzoom", "maxzoom", "indicators", "decileNote")},
                  "nations": {"eng": {"name": "England", "zones": len(feats)}}},
        "walkability": add_walkability(region, gb),
        "geocode": {"postcodes": "geocode/pc/{outward}.json", "names": "geocode/names/{key}.json", "postcode": "uk", "near": NEAR_META},
        "basemap": {"file": "basemap/none.pmtiles", "glyphs": "basemap/fonts/{fontstack}/{range}.pbf", "sprite": "basemap/sprites/v4", "maxzoom": 13},
        "portals": ["zoopla", "rightmove", "onthemarket"],
        "attribution": [{"text": "© OpenStreetMap contributors"}],
    }
    (region / "manifest.json").write_text(json.dumps(manifest, indent=1))
    (OUT / "regions.json").write_text(json.dumps({"regions": [{"id": "e2e", "name": manifest["name"], "version": "e2e", "path": "e2e", "bbox": list(BBOX)}]}, indent=1))
    size = sum(p.stat().st_size for p in OUT.rglob("*") if p.is_file())
    print(f"wrote {OUT} ({size / 1e6:.1f} MB, {len(feats)} zones)")


if __name__ == "__main__":
    main()
