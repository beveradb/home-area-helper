"""Build the small committed region used by the app's end-to-end tests (app/e2e/data/).

Peterborough city centre (~3.4 x 3.3 km): roads and places from
tests/fixtures/e2e/peterborough.osm.pbf, real deprivation zones and PE1/PE2/PE3 postcodes
clipped from a full GB build, and walkability clipped from that build's score grid. No basemap (the app must cope without one).

Two regions are written, so the tests can choose between them: ``gb`` (in the folder ``e2e``),
and ``us-sc``, the same Peterborough data dressed as a US region (American English, ZIP codes,
the economic-hardship wording, no property portals, in-site listings from a stub). Its two ZIP codes sit on real Peterborough
postcodes (``US_ZIPS``): 29401 on PE1 1QL, by the station, and 29403 on PE1 1XS.

    uv run python scripts/make_e2e_region.py --gb out/gb
    uv run python scripts/make_e2e_region.py --us-only     # just (re)make the second region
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
GB_NAME = "Peterborough (test region)"
US_NAME = "South Carolina (test region)"
# ZIP code -> the Peterborough postcode whose point it borrows
US_ZIPS = {"29401": "PE11QL", "29403": "PE11XS"}


def write_index(out: Path) -> None:
    """regions.json for every region folder present, Great Britain first."""
    regions = []
    for folder in ("e2e", "us-sc"):
        path = out / folder / "manifest.json"
        if path.exists():
            m = json.loads(path.read_text())
            regions.append({"id": m["id"], "name": m["name"], "version": m["version"], "path": folder, "bbox": m["bbox"]})
    (out / "regions.json").write_text(json.dumps({"regions": regions}, indent=1))


#: City Finder's towns for the tests: parts of Peterborough dressed as towns of their own, with
#: made-up figures (name, point, people, values). Fletton has no price, as a Scottish town has none.
CITIES = [
    ("Peterborough", (-0.2428, 52.5731), 180_000, {"coffee": 12, "cafes": 40, "stations": 1, "walkable": 0.6, "better": 0.3, "price": 230_000, "gigabit": 0.9}),
    ("Woodston", (-0.2560, 52.5625), 16_000, {"coffee": 1, "cafes": 4, "stations": 0, "walkable": 0.4, "better": 0.5, "price": 210_000, "gigabit": 0.4}),
    ("Fletton", (-0.2370, 52.5610), 9_000, {"coffee": 0, "cafes": 1, "stations": 0, "walkable": 0.2, "better": 0.6, "gigabit": 0.8}),
    ("Westwood", (-0.2700, 52.5850), 30_000, {"coffee": 3, "cafes": 6, "stations": 0, "walkable": 0.1, "better": 0.8, "price": 310_000, "gigabit": 0.1}),
]


def add_cities(region: Path) -> dict:
    """towns.json as the ``cities`` step writes it; returns the manifest entry."""
    from hah.cities.build import COUNTS, GHSL, LABELS, OSM, SHARES

    used = {"coffee", "cafes", "stations"}
    criteria = [{"id": i, "label": label, "kind": "count", "how": how, "source": OSM, "levels": levels} for i, label, how, levels in COUNTS if i in used]
    criteria += [{"id": i, "label": LABELS[i], "kind": "share", "how": "Made up for the tests.", "source": OSM, "levels": SHARES}
                 for i in ("walkable", "better", "gigabit")]
    criteria.append({"id": "price", "label": LABELS["price"], "kind": "money", "unit": "GBP", "how": "Made up for the tests.",
                     "source": OSM, "levels": [200_000, 250_000, 300_000], "byType": "prices.json"})

    def square(lon: float, lat: float, d: float = 0.005) -> list:
        w, s, e, n = round(lon - d, 4), round(lat - d, 4), round(lon + d, 4), round(lat + d, 4)
        return [[w, s], [e, s], [e, n], [w, n], [w, s]]

    doc = {"version": 1, "built": "2026-12-16", "criteria": criteria, "missing": [], "attribution": [GHSL, OSM],
           "towns": [{"id": name.lower(), "name": name, "point": list(at), "people": people, "outline": [square(*at)], "values": v}
                     for name, at, people, v in CITIES]}
    (region / "towns.json").write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":")))
    add_prices(region)
    return {"file": "towns.json", "count": len(CITIES)}


#: made-up typical prices by type of home; Woodston sold too few semis and detached houses, Fletton nothing
PRICES = {"peterborough": {"flat": 120_000, "terraced": 190_000, "semi": 240_000, "detached": 330_000},
          "woodston": {"flat": 110_000, "terraced": 180_000},
          "westwood": {"flat": 200_000, "terraced": 280_000, "semi": 330_000, "detached": 450_000}}


def add_prices(region: Path) -> None:
    """prices.json as the ``cities`` step writes it beside towns.json."""
    from hah.cities.extras import HOME_TYPES, TYPES_HOW

    doc = {"version": 1, "built": "2026-12-18", "of": "price", "how": TYPES_HOW, "types": HOME_TYPES, "towns": PRICES}
    (region / "prices.json").write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":")))


def add_us_region(out: Path) -> None:
    """A second region from the first one's files: same roads, zones, places and walkability,
    with a US manifest (locale, ZIP codes, the hardship index's wording, no portals)."""
    from hah.zones.acs import hardship_meta

    src, dst = out / "e2e", out / "us-sc"
    shutil.rmtree(dst, ignore_errors=True)
    shutil.copytree(src, dst, ignore=shutil.ignore_patterns("pc"))
    m = json.loads((src / "manifest.json").read_text())
    # the zones keep their England nation code (the tiles are the same file)
    meta = hardship_meta("eng", "South Carolina", m["zones"]["nations"]["eng"]["zones"], [])
    m.update({"id": "us-sc", "name": US_NAME, "locale": "en-US", "portals": []})
    # homes come from the listings stub the e2e tests start (app/e2e/stub-listings.mjs)
    m["listings"] = {"url": "http://localhost:8797", "channels": ["buy", "rent"]}
    m["zones"] = {**{k: m["zones"][k] for k in ("file", "layer", "minzoom", "maxzoom")},
                  **{k: meta[k] for k in ("indicators", "nations", "decileNote", "coverageNote")}}
    m["geocode"]["postcode"] = "us-zip"
    # as a version made before manifests named it: the app finds towns.json by its usual name
    m.pop("cities", None)
    if m.get("transit"):  # the US words for its modes, as us_state.py gives a state
        for mode, label in {"coach": "Intercity bus", "train": "Train & light rail", "transit": "Any public transit"}.items():
            m["modes"][mode]["label"] = label
    m["attribution"] = [{"text": "© OpenStreetMap contributors"},
                        {"text": "U.S. Census Bureau (test region: the data is Peterborough's)"}]
    points = {}
    for zip_code, postcode in US_ZIPS.items():
        shard = json.loads((src / f"geocode/pc/{postcode[:-3]}.json").read_text())
        points[zip_code] = shard[postcode]
    by_prefix: dict[str, dict] = {}
    for zip_code, at in points.items():
        by_prefix.setdefault(zip_code[:3], {})[zip_code] = at
    (dst / "geocode/pc").mkdir(parents=True)
    for prefix, shard in by_prefix.items():
        (dst / f"geocode/pc/{prefix}.json").write_text(json.dumps(shard, separators=(",", ":")))
    (dst / "manifest.json").write_text(json.dumps(m, indent=1))
    write_index(out)


def add_walkability(region: Path, gb: Path) -> dict:
    """Walkability clipped from the full GB build's score grid (the test extract has no shops
    or amenities to score from); writes walkability.pmtiles, returns the manifest entry."""
    from hah.walkability.build import clip_grid, load_grid, write_pmtiles

    write_pmtiles(clip_grid(load_grid(gb / "walkability-grid.npz"), BBOX), region / "walkability.pmtiles")
    meta = json.loads((gb / "walkability-meta.json").read_text())
    return {k: meta[k] for k in ("file", "layer", "minzoom", "maxzoom", "step", "note")}


def add_transit(region: Path, gb: Path, manifest: dict) -> None:
    """Peterborough's buses and trains, clipped from a GB build's timetables (the connections
    between two stops inside the box), and the modes and transit block they switch on."""
    from hah.transit import clip_timetable, read_transit, write_transit

    meta = write_transit(clip_timetable(read_transit(gb), BBOX), region)
    modes = {m: dict(v) for m, v in MODES.items()}
    for m in ("bus", "coach", "train", "transit"):
        modes[m] = {"label": modes[m]["label"], "enabled": m in meta["modes"]}
    manifest["modes"] = modes
    manifest["transit"] = {"stops": "transit/stops.bin", **{k: meta[k] for k in ("date", "windowStartS", "windowS", "trips", "modes")},
                           "layers": [{k: layer[k] for k in ("id", "z", "maxSpeedMs", "cats")} for layer in meta["layers"]]}
    (region / "transit-meta.json").unlink()  # build bookkeeping, not served


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--gb", default=str(ROOT / "pipeline/out/gb"), help="a full GB build to clip zones/postcodes from")
    ap.add_argument("--walkability-only", action="store_true", help="only (re)build walkability into the existing region")
    ap.add_argument("--out", default=str(OUT), help="the data root to write (default: app/e2e/data)")
    ap.add_argument("--us-only", action="store_true", help="only (re)make the second, US-flavoured region from the existing first one")
    ap.add_argument("--near-only", action="store_true", help="only (re)build the places-by-cell files into the existing region")
    ap.add_argument("--transit-only", action="store_true", help="only (re)clip the timetables into the existing region (then the US one)")
    ap.add_argument("--cities-only", action="store_true", help="only (re)write City Finder's towns into both regions")
    args = ap.parse_args()
    gb = Path(args.gb)
    out = Path(args.out)
    region = out / "e2e"
    if args.us_only:
        add_us_region(out)
        print("added the US region to", out)
        return
    if args.cities_only:
        m = json.loads((region / "manifest.json").read_text())
        m["cities"] = add_cities(region)
        (region / "manifest.json").write_text(json.dumps(m, indent=1))
        add_us_region(out)
        print("added towns to", region, "and the US region")
        return
    if args.walkability_only:
        m = json.loads((region / "manifest.json").read_text())
        m["walkability"] = add_walkability(region, gb)
        (region / "manifest.json").write_text(json.dumps(m, indent=1))
        print("added walkability to", region)
        return
    if args.transit_only:
        m = json.loads((region / "manifest.json").read_text())
        add_transit(region, gb, m)
        (region / "manifest.json").write_text(json.dumps(m, indent=1))
        add_us_region(out)
        print("added timetables to", region, "and the US region")
        return
    if args.near_only:
        m = json.loads((region / "manifest.json").read_text())
        write_near(read_places(PBF), region)
        m["geocode"]["near"] = NEAR_META
        (region / "manifest.json").write_text(json.dumps(m, indent=1))
        print("added places by cell to", region)
        return
    shutil.rmtree(out, ignore_errors=True)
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
        "id": "gb",  # share links and saved searches without a region mean "gb"
        "name": GB_NAME,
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
        "cities": add_cities(region),
        "geocode": {"postcodes": "geocode/pc/{outward}.json", "names": "geocode/names/{key}.json", "postcode": "uk", "near": NEAR_META},
        "basemap": {"file": "basemap/none.pmtiles", "glyphs": "basemap/fonts/{fontstack}/{range}.pbf", "sprite": "basemap/sprites/v4", "maxzoom": 13},
        "portals": ["zoopla", "rightmove", "onthemarket"],
        "attribution": [{"text": "© OpenStreetMap contributors"}],
    }
    if (gb / "transit-meta.json").exists():
        add_transit(region, gb, manifest)
    (region / "manifest.json").write_text(json.dumps(manifest, indent=1))
    add_us_region(out)  # also writes regions.json
    size = sum(p.stat().st_size for p in out.rglob("*") if p.is_file())
    print(f"wrote {out} ({size / 1e6:.1f} MB, {len(feats)} zones)")


if __name__ == "__main__":
    main()
