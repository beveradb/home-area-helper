"""The South Carolina adapter: its configuration, zones metadata and manifest."""

import json
import shutil
import subprocess
from pathlib import Path

import jsonschema
import pytest

from hah import manifest as manifest_mod
from hah.regions import us_sc, us_state
from hah.zones import acs

from test_acs_index import bg, block_group, varied, write_acs

HELP = ("Ten Census survey measures of an area's economic circumstances (income, poverty, unemployment, education, "
        "food assistance, crowded housing, and access to a car, internet and health insurance), weighted equally. "
        "Areas are compared with the rest of South Carolina. Survey estimates for small areas are approximate.")
LEVELS = [
    {"value": 0, "label": "Any", "short": "Any"},
    {"value": 4, "label": "Avoid the highest 30%", "short": "Not top 30%"},
    {"value": 6, "label": "Lower half", "short": "Lower half"},
    {"value": 8, "label": "Lowest 30%", "short": "Lowest 30%"},
    {"value": 10, "label": "Lowest 10%", "short": "Lowest 10%"},
]


@pytest.fixture
def cache(tmp_path, monkeypatch):
    c = tmp_path / "cache"
    monkeypatch.setenv("HAH_CACHE", str(c))
    return c


def test_region_config():
    assert us_sc.REGION == {
        "id": "us-sc", "name": "South Carolina", "bbox": [-83.9, 31.6, -78.0, 35.7],
        "defaultView": {"center": [-80.9, 33.9], "zoom": 6.6}, "units": "imperial",
    }
    assert us_sc.STATE.fips == "45" and us_sc.STATE.code == "sc"
    assert us_sc.STATE.portals == []
    assert [s.url for s in us_sc.STATE.osm_extracts] == [
        f"https://download.geofabrik.de/north-america/us/{n}-latest.osm.pbf"
        for n in ("south-carolina", "north-carolina", "georgia")
    ]
    assert us_sc.STATE.osm_extracts[0].key == "us/south-carolina-latest.osm.pbf"


def test_hardship_meta_wording():
    meta = acs.hardship_meta("sc", "South Carolina", 3371, [])
    assert meta["layer"] == "zones" and (meta["minzoom"], meta["maxzoom"]) == (8, 12)
    assert meta["nations"] == {"sc": {"name": "South Carolina", "zones": 3371}}
    assert meta["decileNote"] == ("Ranked among South Carolina census block groups: 1 is the tenth with the most "
                                  "economic hardship, 10 the least.")
    assert meta["indicators"] == [{
        "id": "overall", "label": "Economic hardship", "featured": True,
        "nations": {"sc": "homearea.info index from ACS 2020–2024"},
        "words": {"chip": "Hardship", "help": HELP, "levels": LEVELS, "ends": ["Anywhere", "Only the lowest-hardship areas"],
                  "scale": ["Most hardship", "Least hardship"]},
    }]
    assert meta["coverageNote"] == ("Economic hardship is only measured inside South Carolina. Places over the state "
                                    "line are left out when you use it.")
    text = json.dumps(meta).lower()
    assert "adi" not in text.replace("additional", "") and "deprivation" not in text


def test_osm_override(monkeypatch, tmp_path):
    monkeypatch.setenv("HAH_OSM_PBF", str(tmp_path / "dev.osm.pbf"))
    assert us_sc.STATE.osm_pbf() == tmp_path / "dev.osm.pbf"


def test_osm_pbf_merges_the_neighbours_once(cache, monkeypatch):
    monkeypatch.delenv("HAH_OSM_PBF", raising=False)
    calls = []

    def fake_merge(pbfs, bbox, out):
        calls.append(([p.name for p in pbfs], bbox))
        out.write_bytes(b"x")
        return out

    for s in us_sc.STATE.osm_extracts:
        (cache / s.key).parent.mkdir(parents=True, exist_ok=True)
        (cache / s.key).write_bytes(b"pbf")
    monkeypatch.setattr(us_state, "merge_and_clip", fake_merge)
    p = us_sc.STATE.osm_pbf()
    assert p == cache / "us/us-sc-buffered.osm.pbf"
    assert us_sc.STATE.osm_pbf() == p
    assert calls == [(["south-carolina-latest.osm.pbf", "north-carolina-latest.osm.pbf", "georgia-latest.osm.pbf"],
                      [-83.9, 31.6, -78.0, 35.7])]


def _boundaries(cache: Path, tmp_path: Path, geoids: list[str]) -> None:
    feats = []
    for k, g in enumerate(geoids):
        x = -81.0 + 0.02 * k
        feats.append({"type": "Feature", "properties": {"GEOID": g}, "geometry": {
            "type": "Polygon", "coordinates": [[[x, 34.0], [x + 0.02, 34.0], [x + 0.02, 34.02], [x, 34.02], [x, 34.0]]]}})
    src = tmp_path / "bg.geojson"
    src.write_text(json.dumps({"type": "FeatureCollection", "features": feats,
                               "crs": {"type": "name", "properties": {"name": "urn:ogc:def:crs:EPSG::4269"}}}))
    shp = tmp_path / "shp"
    shp.mkdir()
    subprocess.run(["ogr2ogr", "-f", "ESRI Shapefile", str(shp / "cb_2024_45_bg_500k.shp"), str(src)], check=True)
    (cache / "us").mkdir(parents=True, exist_ok=True)
    shutil.make_archive(str(cache / "us" / "cb_2024_45_bg_500k"), "zip", shp)


@pytest.mark.skipif(shutil.which("tippecanoe") is None or shutil.which("ogr2ogr") is None, reason="tippecanoe/GDAL not installed")
def test_build_zones_scored_block_groups_only(cache, tmp_path):
    rows = {k.replace("US99", "US45"): v for k, v in varied(10, "45001000100").items()}
    unscored = "450010002001"
    rows[bg(unscored)] = block_group(B01003_E001=12)  # too few people for a score
    write_acs(cache, rows)
    geoids = sorted(g[9:] for g in rows)
    _boundaries(cache, tmp_path, geoids)
    out = tmp_path / "out"
    meta = us_sc.build_zones(out)
    assert meta["nations"] == {"sc": {"name": "South Carolina", "zones": 10}}
    assert json.loads((out / "zones-meta.json").read_text()) == meta
    assert [s["licence"] for s in meta["sources"]] == ["US government work (public domain)"] * 2
    shown = subprocess.run(["pmtiles", "show", str(out / "zones.pmtiles")], capture_output=True, text=True, check=True).stdout
    assert "max zoom: 12" in shown
    # the unscored block group is absent, not written as the worst decile
    dump = subprocess.run(["tippecanoe-decode", str(out / "zones.pmtiles")], capture_output=True, text=True, check=True).stdout
    assert unscored not in dump
    assert '"c": "450010001000"' in dump and '"nat": "sc"' in dump and '"overall": 10' in dump
    assert '"n": "Block group 0, tract 1"' in dump


@pytest.mark.skipif(shutil.which("tippecanoe") is None or shutil.which("ogr2ogr") is None, reason="tippecanoe/GDAL not installed")
def test_build_zones_fails_when_a_scored_block_group_has_no_boundary(cache, tmp_path):
    rows = {k.replace("US99", "US45"): v for k, v in varied(10, "45001000100").items()}
    write_acs(cache, rows)
    _boundaries(cache, tmp_path, sorted(g[9:] for g in rows)[:-1])
    with pytest.raises(RuntimeError, match="boundar"):
        us_sc.build_zones(tmp_path / "out")


def test_build_manifest(tmp_path):
    (tmp_path / "roads").mkdir()
    (tmp_path / "basemap").mkdir()
    (tmp_path / "geocode" / "near").mkdir(parents=True)
    (tmp_path / "zones-meta.json").write_text(json.dumps(acs.hardship_meta("sc", "South Carolina", 3371, [])))
    (tmp_path / "roads/roads-meta.json").write_text(json.dumps({
        "walk": {"z": 12, "maxSpeedMs": 1.34}, "cycle": {"z": 11, "maxSpeedMs": 4.4}, "drive": {"z": 10, "maxSpeedMs": 29.2}}))
    (tmp_path / "basemap/basemap-meta.json").write_text(json.dumps(
        {"file": "basemap/us-sc.pmtiles", "glyphs": "basemap/fonts/{fontstack}/{range}.pbf", "sprite": "basemap/sprites/v4", "maxzoom": 13}))
    m = us_sc.build_manifest(tmp_path)
    jsonschema.validate(m, manifest_mod.SCHEMA)
    assert (m["id"], m["name"], m["units"], m["locale"]) == ("us-sc", "South Carolina", "imperial", "en-US")
    assert m["bbox"] == [-83.9, 31.6, -78.0, 35.7] and m["defaultView"] == {"center": [-80.9, 33.9], "zoom": 6.6}
    assert "area" not in m  # clipped to its box
    assert m["portals"] == []
    assert m["listings"] == {"url": "https://listings.homearea.info", "channels": ["buy", "rent"]}
    assert m["geocode"]["postcode"] == "us-zip" and "near" in m["geocode"]
    assert m["tuning"] == {}  # engine defaults: US driving is unmeasured (docs/ACCURACY.md)
    assert m["zones"]["indicators"][0]["label"] == "Economic hardship"
    assert m["zones"]["nations"] == {"sc": {"name": "South Carolina", "zones": 3371}}
    assert m["zones"]["coverageNote"].startswith("Economic hardship is only measured inside South Carolina.")
    assert m["zones"]["indicators"][0]["words"]["scale"] == ["Most hardship", "Least hardship"]
    texts = [a["text"] for a in m["attribution"]]
    assert texts[0] == "© OpenStreetMap contributors" and texts[1] == "Protomaps"
    assert ("U.S. Census Bureau, 2020–2024 American Community Survey 5-Year Estimates and 2024 Cartographic Boundary "
            "Files. Index calculated by homearea.info; not endorsed by the Census Bureau.") in texts
    assert any(t.startswith("Walkability: homearea.info's own score") for t in texts)


def test_build_geocode_writes_zips_and_places(cache, tmp_path, monkeypatch):
    import zipfile

    gaz = cache / us_state.ZCTA_GAZETTEER.key
    gaz.parent.mkdir(parents=True)
    with zipfile.ZipFile(gaz, "w") as zf:
        zf.writestr("gaz.txt", "GEOID|INTPTLAT|INTPTLONG\n29401|32.779312|-79.935431\n99501|61.2|-149.9\n")
    monkeypatch.setenv("HAH_OSM_PBF", str(Path(__file__).parent / "fixtures/e2e/peterborough.osm.pbf"))
    # the Census address ranges come from 154 county downloads: one block stands in for them
    from hah import tiger

    seen_bbox = []
    monkeypatch.setattr(tiger, "read_ranges", lambda bbox, within=None: seen_bbox.append(bbox) or [("Joan St", "29203", 609, 699, -0.25, 52.57, -0.24, 52.57)])
    from hah import address_points
    monkeypatch.setattr(address_points, "read_points", lambda ap, bbox, tally=None: ([("Joan Street", "612", "Columbia", "29203", -0.245, 52.57)], 7))
    meta = us_sc.build_geocode(tmp_path)
    assert seen_bbox == [us_sc.REGION["bbox"]]
    assert meta["addressRanges"] == 1
    assert meta["addressPoints"] == 1 and meta["addressPointsHeldOut"] == 7
    assert meta["postcodes"] == 1 and meta["outwards"] == 1 and meta["names"] > 0
    assert json.loads((tmp_path / "geocode/pc/294.json").read_text()) == {"29401": [-79.93543, 32.77931]}
    assert json.loads((tmp_path / "geocode/geocode-meta.json").read_text()) == meta
    assert (tmp_path / "geocode/near").is_dir()
