"""The Netherlands adapter. No network and no GDAL: every source is stubbed (CI has neither)."""

import csv
import json
import zipfile
from pathlib import Path

import jsonschema
import pytest

from hah import manifest as manifest_mod
from hah.regions import nl
from hah.zones.leefbaarometer import leefbaarometer_meta


@pytest.fixture
def cache(tmp_path, monkeypatch):
    c = tmp_path / "cache"
    monkeypatch.setenv("HAH_CACHE", str(c))
    return c


def test_region_config():
    assert nl.REGION["id"] == "nl" and nl.REGION["units"] == "metric" and "area" not in nl.REGION
    w, s, e, n = nl.REGION["bbox"]
    for name, (lon, lat) in {"Cadzand": (3.38, 51.37), "Eemshaven": (6.83, 53.45), "Vaals": (6.02, 50.77),
                             "Den Helder": (4.76, 52.96), "Schiermonnikoog": (6.2, 53.48)}.items():
        assert w < lon < e and s < lat < n, name
    assert nl.ROADS_PROFILE == "nl" and nl.PORTALS == ["funda"]
    assert nl.ADDRESS_POINTS.schema == "bag" and nl.ADDRESS_POINTS.hold_out == {"bronhouder_identificatie": frozenset({"0150", "1950"})}
    for s_ in (nl.LBM_SCORES, nl.LBM_GEOMETRY, nl.BAG):
        assert s_.licence == "CC0 1.0"


def test_module_exposes_the_build_steps():
    from hah.cli import STEPS

    for step in STEPS:
        assert callable(getattr(nl, f"build_{step}")), step


def test_build_manifest(tmp_path):
    (tmp_path / "roads").mkdir()
    (tmp_path / "basemap").mkdir()
    (tmp_path / "zones-meta.json").write_text(json.dumps(leefbaarometer_meta(13987, [])))
    (tmp_path / "roads/roads-meta.json").write_text(json.dumps({
        "walk": {"z": 12, "maxSpeedMs": 1.34}, "cycle": {"z": 11, "maxSpeedMs": 4.4}, "drive": {"z": 10, "maxSpeedMs": 34.7}}))
    (tmp_path / "basemap/basemap-meta.json").write_text(json.dumps(
        {"file": "basemap/nl.pmtiles", "glyphs": "basemap/fonts/{fontstack}/{range}.pbf", "sprite": "basemap/sprites/v4", "maxzoom": 13}))
    m = nl.build_manifest(tmp_path)
    jsonschema.validate(m, manifest_mod.SCHEMA)
    assert (m["id"], m["name"], m["units"], m["locale"]) == ("nl", "Netherlands", "metric", "en-GB")
    assert m["geocode"]["postcode"] == "nl" and m["geocode"]["language"] == "nl" and "state" not in m["geocode"]
    assert m["portals"] == ["funda"] and "homeLinks" not in m
    assert m["listings"] == {"url": "https://listings.homearea.info", "channels": ["rent", "buy"], "source": "funda"}
    assert m["zones"]["indicators"][0]["label"] == "Liveability"
    texts = " ".join(a["text"] for a in m["attribution"])
    assert "Leefbaarometer" in texts and "BAG" in texts and "Census" not in texts


def test_zones_join_scores_to_the_buurten(cache, tmp_path, monkeypatch):
    scores = cache / "nl/lbm-buurten-2002-2024.csv"
    scores.parent.mkdir(parents=True)
    with open(scores, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["bu_code", "bu_naam", "jaar", "lbm", "afw", "fys", "onv", "soc", "vrz", "won"])
        for i in range(10):
            w.writerow([f"BU{i}", f"Buurt {i}", 2024, 4 + i / 100, 0, i, i, i, i, i])
    lines = [json.dumps({"type": "Feature", "properties": {"bu_code": f"BU{i}", "bu_naam": f"Buurt {i}"},
                         "geometry": {"type": "Polygon", "coordinates": [[[5 + i / 10, 52], [5.05 + i / 10, 52], [5.05 + i / 10, 52.05], [5 + i / 10, 52]]]}})
             for i in range(11)]  # BU10 has no score: left out
    (cache / "nl/lbm-buurt-2024.geojsonseq").write_text("\n".join(lines) + "\n")
    written = []

    def fake_pmtiles(features, out):
        from collections import Counter

        feats = list(features)
        written.extend(feats)
        return Counter(f["properties"]["nat"] for f in feats)

    monkeypatch.setattr(nl, "write_pmtiles", fake_pmtiles)
    meta = nl.build_zones(tmp_path)
    assert len(written) == 10 and written[9]["properties"]["overall"] == 10
    assert meta["nations"]["nl"]["zones"] == 10
    assert json.loads((tmp_path / "zones-meta.json").read_text())["decileNote"].startswith("Ranked among the Netherlands'")


def test_members_come_out_of_the_zips_once(cache):
    z = cache / nl.LBM_SCORES.key
    z.parent.mkdir(parents=True)
    with zipfile.ZipFile(z, "w") as zf:
        zf.writestr("Leefbaarometer 3.0 - meting 2024/Leefbaarometer-scores buurten 2002-2024.csv", "bu_code\n")
        zf.writestr("Leefbaarometer 3.0 - meting 2024/Leefbaarometer-scores grids 2002-2024.csv", "grid_id\n")
        zf.writestr("__MACOSX/Leefbaarometer 3.0 - meting 2024/._Leefbaarometer-scores buurten 2002-2024.csv", "junk")
    p = nl.buurt_scores()
    assert p == cache / "nl/lbm-buurten-2002-2024.csv" and p.read_text() == "bu_code\n"
    z.unlink()  # not needed again
    assert nl.buurt_scores() == p


def test_build_geocode_postcodes_from_every_address_but_holds_out_two_municipalities(cache, tmp_path, monkeypatch):
    monkeypatch.setenv("HAH_OSM_PBF", str(Path(__file__).parent / "fixtures/e2e/peterborough.osm.pbf"))
    monkeypatch.delenv("HAH_NO_ADDRESS_POINTS", raising=False)
    from hah import address_points

    asked = []
    every = [("Damrak", "1", "Amsterdam", "1012LG", -0.245, 52.57), ("Brink", "3", "Deventer", "7411BR", -0.24, 52.571)]

    def fake_read(ap, bbox, tally=None):
        asked.append(ap.hold_out)
        return (every, 0) if not ap.hold_out else (every[:1], 1)

    monkeypatch.setattr(address_points, "read_points", fake_read)
    meta = nl.build_geocode(tmp_path)
    assert asked == [{}, nl.ADDRESS_POINTS.hold_out]
    assert meta["postcodes"] == 2 and (tmp_path / "geocode/pc/7411.json").exists()  # Deventer's postcode too
    assert meta["addressPoints"] == 1 and meta["addressPointsHeldOut"] == 1
