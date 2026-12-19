"""Tests for the glue: sources cache, CLI, manifest, roads build, boundaries, basemap assets, dev server."""

import json
import shutil
import sys
import threading
import types
import zipfile
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import jsonschema
import pytest
import requests

from hah import cli, manifest, sources
from hah.basemap import install_assets
from hah.roads.build import build_roads
from hah.roads.tiles import read_tile
from hah.serve import RangeHandler
from hah.zones import boundaries

FIX = Path(__file__).parent / "fixtures"


@pytest.fixture
def http_dir(tmp_path):
    """Serve tmp_path/www over HTTP on a free port."""
    www = tmp_path / "www"
    www.mkdir()
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), partial(RangeHandler, directory=str(www)))
    t = threading.Thread(target=httpd.serve_forever, daemon=True)
    t.start()
    yield www, f"http://127.0.0.1:{httpd.server_address[1]}"
    httpd.shutdown()


@pytest.fixture
def cache(tmp_path, monkeypatch):
    c = tmp_path / "cache"
    monkeypatch.setenv("HAH_CACHE", str(c))
    return c


def test_fetch_downloads_once_and_caches(http_dir, cache):
    www, base = http_dir
    (www / "data.csv").write_text("a,b\n1,2\n")
    src = sources.Source("zones/data.csv", f"{base}/data.csv", "OGL", "test")
    p = sources.fetch(src)
    assert p == cache / "zones/data.csv" and p.read_text() == "a,b\n1,2\n"
    (www / "data.csv").write_text("changed")
    assert sources.fetch(src).read_text() == "a,b\n1,2\n"  # served from cache
    assert sources.fetch(src, refresh=True).read_text() == "changed"


def test_fetch_missing_reports_manual_instructions(http_dir, cache):
    _, base = http_dir
    src = sources.Source("zones/x.xlsx", f"{base}/missing.xlsx", "OGL", "t", manual="Download it by hand.")
    with pytest.raises(sources.ManualDownloadRequired, match="Download it by hand"):
        sources.fetch(src)
    plain = sources.Source("zones/y.xlsx", f"{base}/missing.xlsx", "OGL", "t")
    with pytest.raises(requests.HTTPError):
        sources.fetch(plain)
    assert not (cache / "zones/x.xlsx").exists()  # nothing half-written


def test_range_handler_serves_partial_content(http_dir):
    www, base = http_dir
    (www / "f.bin").write_bytes(bytes(range(100)))
    r = requests.get(f"{base}/f.bin", headers={"Range": "bytes=10-19"}, timeout=5)
    assert r.status_code == 206 and r.content == bytes(range(10, 20))
    assert r.headers["Content-Range"] == "bytes 10-19/100"
    assert r.headers["Access-Control-Allow-Origin"] == "*"
    assert r.headers["Cache-Control"] == "no-cache"
    assert requests.get(f"{base}/f.bin", headers={"Range": "bytes=500-"}, timeout=5).status_code == 416
    assert requests.get(f"{base}/f.bin", timeout=5).content == bytes(range(100))
    assert requests.options(f"{base}/f.bin", timeout=5).status_code == 204


def test_cli_build_runs_requested_steps(tmp_path, monkeypatch):
    calls = []
    fake = types.ModuleType("hah.regions.fake")
    fake.build_zones = lambda out: calls.append(("zones", out))
    fake.build_manifest = lambda out: calls.append(("manifest", out))
    monkeypatch.setitem(sys.modules, "hah.regions.fake", fake)
    cli.main(["build", "fake", "--only", "zones", "manifest", "roads", "--out", str(tmp_path)])
    assert calls == [("zones", tmp_path / "fake"), ("manifest", tmp_path / "fake")]


def _fake_region(monkeypatch, calls):
    fake = types.ModuleType("hah.regions.fake")
    for step in cli.STEPS:
        setattr(fake, f"build_{step}", lambda out, step=step: calls.append(step))
    fake.REGION = {"id": "fake", "bbox": [0, 0, 1, 1]}
    fake.osm_pbf = lambda: Path("x.osm.pbf")
    monkeypatch.setitem(sys.modules, "hah.regions.fake", fake)
    monkeypatch.setattr("hah.cities.build.build_cities", lambda region, pbf, out, **kw: calls.append("cities") or {"towns": []})
    monkeypatch.setattr("hah.cities.build.live_file", lambda region, name="towns.json": None)  # never the network
    return fake


def test_a_whole_build_makes_cities_before_the_manifest_that_names_them(tmp_path, monkeypatch):
    calls = []
    _fake_region(monkeypatch, calls)
    cli.main(["build", "fake", "--out", str(tmp_path), "--skip-validate"])
    assert calls[-2:] == ["cities", "manifest"]


def test_a_timetable_refresh_keeps_city_finder(tmp_path, monkeypatch):
    """The monthly refresh starts from the live version's files and makes a new manifest."""
    out = tmp_path / "fake"
    _write_meta(out)
    (out / "towns.json").write_text(json.dumps({"version": 1, "towns": [{}, {}], "attribution": [{"text": "GHSL"}, {"text": "x"}]}))
    fake = _fake_region(monkeypatch, [])
    fake.build_manifest = lambda o: manifest.build_manifest(o, REGION, portals=[], attribution=[{"text": "x"}])
    cli.main(["build", "fake", "--only", "transit", "manifest", "--out", str(tmp_path)])
    m = json.loads((out / "manifest.json").read_text())
    assert m["cities"] == {"file": "towns.json", "count": 2}
    assert m["attribution"] == [{"text": "x"}, {"text": "GHSL"}]


LIVE_CITIES = {"version": 1, "built": "2026-10-01", "towns": [{"id": str(i)} for i in range(10)], "attribution": []}


def _broken_cities(monkeypatch, tmp_path, *, live, made=None, calls=None, prices=None):
    """A build whose cities step fails (or makes ``made``), over a live version holding ``live``."""
    fake = _fake_region(monkeypatch, calls if calls is not None else [])

    def step(region, pbf, out, **kw):
        if made is None:
            raise RuntimeError("the grids didn't answer")
        out.mkdir(parents=True, exist_ok=True)
        (out / "towns.json").write_text(json.dumps(made))
        return made

    monkeypatch.setattr("hah.cities.build.build_cities", step)
    files = {"towns.json": live, "prices.json": prices}
    monkeypatch.setattr("hah.cities.build.live_file", lambda region, name="towns.json": json.dumps(files[name]).encode() if files[name] else None)
    return fake


def test_a_cities_failure_keeps_the_live_towns_and_the_rest_of_the_build(tmp_path, monkeypatch, caplog):
    calls = []
    _broken_cities(monkeypatch, tmp_path, live=LIVE_CITIES, calls=calls)
    cli.main(["build", "fake", "--out", str(tmp_path), "--skip-validate"])
    assert calls[-1] == "manifest"
    assert json.loads((tmp_path / "fake/towns.json").read_text()) == LIVE_CITIES
    assert "DEGRADED cities: the grids didn't answer" in caplog.text


def test_a_cities_failure_keeps_the_live_prices_by_type_too(tmp_path, monkeypatch):
    """prices.json goes with the towns it is about: the live version's stand in together."""
    prices = {"version": 1, "of": "price", "towns": {"a": {"flat": 1}}}
    _broken_cities(monkeypatch, tmp_path, live=LIVE_CITIES, prices=prices)
    cli.main(["build", "fake", "--out", str(tmp_path), "--skip-validate"])
    assert json.loads((tmp_path / "fake/prices.json").read_text()) == prices


def test_a_cities_failure_with_nothing_live_leaves_them_out(tmp_path, monkeypatch):
    _broken_cities(monkeypatch, tmp_path, live=None)
    cli.main(["build", "fake", "--out", str(tmp_path), "--skip-validate"])
    assert not (tmp_path / "fake/towns.json").exists()


@pytest.mark.parametrize("towns", [0, 3])
def test_too_few_towns_counts_as_a_failure(tmp_path, monkeypatch, caplog, towns):
    """Caught here, where the live towns can stand in; validate would refuse the whole region."""
    _broken_cities(monkeypatch, tmp_path, live=LIVE_CITIES, made={**LIVE_CITIES, "built": "now", "towns": LIVE_CITIES["towns"][:towns]})
    cli.main(["build", "fake", "--out", str(tmp_path), "--skip-validate"])
    assert json.loads((tmp_path / "fake/towns.json").read_text()) == LIVE_CITIES
    assert "DEGRADED cities" in caplog.text


def test_building_only_the_cities_fails_out_loud(tmp_path, monkeypatch):
    _broken_cities(monkeypatch, tmp_path, live=LIVE_CITIES)
    with pytest.raises(RuntimeError, match="didn't answer"):
        cli.main(["build", "fake", "--only", "cities", "--out", str(tmp_path)])


def test_a_region_without_cities_says_nothing_of_them(tmp_path):
    _write_meta(tmp_path)
    assert "cities" not in manifest.build_manifest(tmp_path, REGION, portals=[], attribution=[])


def _write_meta(out: Path) -> None:
    (out / "roads").mkdir(parents=True)
    (out / "basemap").mkdir()
    (out / "zones-meta.json").write_text(json.dumps({
        "layer": "zones", "minzoom": 8, "maxzoom": 12, "decileNote": "n",
        "indicators": [{"id": "overall", "label": "Overall", "nations": {"eng": "IMD"}}],
        "nations": {"eng": {"name": "England", "zones": 1}},
    }))
    (out / "roads/roads-meta.json").write_text(json.dumps({"walk": {"z": 12, "maxSpeedMs": 1.34, "tiles": 1}}))
    (out / "basemap/basemap-meta.json").write_text(json.dumps(
        {"file": "basemap/x.pmtiles", "glyphs": "g/{fontstack}/{range}.pbf", "sprite": "s", "maxzoom": 13}))


def test_build_manifest_validates_and_writes(tmp_path):
    _write_meta(tmp_path)
    region = {"id": "test", "name": "Test", "bbox": [0, 0, 1, 1], "defaultView": {"center": [0.5, 0.5], "zoom": 8}, "units": "metric"}
    m = manifest.build_manifest(tmp_path, region, version="v1", tuning={"walk": {"offNetworkCapS": 60}},
                                portals=["zoopla"], attribution=[{"text": "x"}])
    assert json.loads((tmp_path / "manifest.json").read_text()) == m
    assert m["roads"] == {"walk": {"z": 12, "maxSpeedMs": 1.34}}
    assert m["modes"]["bus"]["enabled"] is False
    with pytest.raises(jsonschema.ValidationError):
        manifest.build_manifest(tmp_path, {**region, "id": "Bad Id"}, portals=["zoopla"], attribution=[])


REGION = {"id": "test", "name": "Test", "bbox": [0, 0, 1, 1], "defaultView": {"center": [0.5, 0.5], "zoom": 8}, "units": "metric"}


def test_build_manifest_defaults_are_gb(tmp_path):
    _write_meta(tmp_path)
    m = manifest.build_manifest(tmp_path, REGION, portals=["zoopla", "rightmove", "onthemarket"], attribution=[])
    assert m["locale"] == "en-GB"
    assert m["geocode"]["postcode"] == "uk"
    assert "listings" not in m
    assert "coverageNote" not in m["zones"]  # only regions whose data stops at a border carry one


def test_build_manifest_area_is_optional_and_closed(tmp_path):
    _write_meta(tmp_path)
    plain = manifest.build_manifest(tmp_path, REGION, portals=[], attribution=[])
    assert "area" not in plain  # a region clipped to its box (gb, us-sc) says nothing
    ring = [[0, 0], [1, 0], [1, 1], [0.2, 0.9]]
    m = manifest.build_manifest(tmp_path, {**REGION, "area": ring}, portals=[], attribution=[])
    assert m["area"] == [*ring, ring[0]]  # one closed ring of [lon, lat]
    assert json.loads((tmp_path / "manifest.json").read_text())["area"] == m["area"]
    already = manifest.build_manifest(tmp_path, {**REGION, "area": [*ring, ring[0]]}, portals=[], attribution=[])
    assert already["area"] == [*ring, ring[0]]


@pytest.mark.parametrize("area", [[[0, 0], [1, 0], [0, 0]], [[0, 0], [1, 0], [1, 1], [0, 1]], [[0, 0, 5], [1, 0], [1, 1], [0, 0]], "ring", [[0, "0"], [1, 0], [1, 1], [0, "0"]]])
def test_schema_rejects_an_area_that_is_not_a_closed_ring_of_points(tmp_path, area):
    m = _valid_manifest(tmp_path)
    jsonschema.validate(m, manifest.SCHEMA)  # without an area
    jsonschema.validate({**m, "area": [[0, 0], [1, 0], [1, 1], [0, 0]]}, manifest.SCHEMA)
    with pytest.raises((jsonschema.ValidationError, ValueError)):
        manifest.check({**m, "area": area})


def test_build_manifest_us_fields(tmp_path):
    _write_meta(tmp_path)
    zm = json.loads((tmp_path / "zones-meta.json").read_text())
    zm["indicators"][0].update(featured=True, words={
        "chip": "Hardship", "help": "h", "ends": ["Anywhere", "Only the lowest-hardship areas"],
        "levels": [{"value": 0, "label": "Any", "short": "Any"}, {"value": 10, "label": "Lowest 10%", "short": "Lowest 10%"}]})
    (tmp_path / "zones-meta.json").write_text(json.dumps(zm))
    listings = {"url": "https://listings.homearea.info", "channels": ["buy", "rent"]}
    m = manifest.build_manifest(tmp_path, REGION, portals=[], attribution=[], locale="en-US", postcode="us-zip", listings=listings)
    assert m["locale"] == "en-US" and m["geocode"]["postcode"] == "us-zip"
    assert m["portals"] == [] and m["listings"] == listings
    assert m["zones"]["indicators"][0]["words"]["chip"] == "Hardship"
    assert m["zones"]["indicators"][0]["featured"] is True


def _valid_manifest(tmp_path) -> dict:
    _write_meta(tmp_path)
    return manifest.build_manifest(tmp_path, REGION, portals=["zoopla"], attribution=[])


@pytest.mark.parametrize("drop", ["locale", "geocode.postcode", "none"])
def test_schema_accepts_manifests_without_the_new_fields(tmp_path, drop):
    m = _valid_manifest(tmp_path)
    assert "words" not in m["zones"]["indicators"][0] and "featured" not in m["zones"]["indicators"][0]  # an old-style indicator
    if drop == "locale":
        del m["locale"]
    elif drop == "geocode.postcode":
        del m["geocode"]["postcode"]
    jsonschema.validate(m, manifest.SCHEMA)


@pytest.mark.parametrize("path,value", [
    (("locale",), "fr-FR"),
    (("geocode", "postcode"), "eircode"),
    (("portals",), [3]),
    (("listings",), {"url": "https://x"}),
    (("listings",), {"url": "https://x", "channels": ["lease"]}),
    (("zones", "indicators", 0, "featured"), "yes"),
    (("zones", "indicators", 0, "words"), {"chip": "x", "ends": ["a", "b"]}),
    (("zones", "indicators", 0, "words"), {"chip": "x", "levels": [{"value": 0, "label": "Any"}], "ends": ["a", "b"]}),
    (("zones", "indicators", 0, "words"), {"chip": "x", "levels": [], "ends": ["a"]}),
])
def test_schema_rejects_bad_new_fields(tmp_path, path, value):
    m = _valid_manifest(tmp_path)
    node = m
    for k in path[:-1]:
        node = node[k]
    node[path[-1]] = value
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate(m, manifest.SCHEMA)


def test_schema_accepts_any_portal_id_and_none(tmp_path):
    m = _valid_manifest(tmp_path)
    for portals in ([], ["zoopla"], ["some-future-portal"]):
        jsonschema.validate({**m, "portals": portals}, manifest.SCHEMA)


def test_build_manifest_needs_step_outputs(tmp_path):
    with pytest.raises(FileNotFoundError, match="run the step"):
        manifest.build_manifest(tmp_path, {}, portals=[], attribution=[])


@pytest.mark.skipif(shutil.which("osmium") is None, reason="osmium-tool not installed")
def test_build_roads_end_to_end(tmp_path):
    pbf = tmp_path / "e2e.osm.pbf"
    shutil.copy(FIX / "e2e/peterborough.osm.pbf", pbf)
    summary = build_roads(pbf, tmp_path / "out")
    assert set(summary) == {"walk", "cycle", "drive"}
    assert summary["walk"]["nodes"] > summary["drive"]["nodes"] > 0
    tile = next((tmp_path / "out/roads/drive").rglob("*.bin"))
    t = read_tile(tile.read_bytes())
    assert t.z == summary["drive"]["z"] and len(t.lon) > 0
    assert json.loads((tmp_path / "out/roads/roads-meta.json").read_text()) == summary


def test_fetch_lsoa21_pages_until_short_page(cache, monkeypatch):
    pages = []

    class FakeResp:
        def __init__(self, feats):
            self.feats = feats

        def raise_for_status(self):
            pass

        def json(self):
            return {"features": self.feats}

    class FakeSession:
        headers: dict = {}

        def get(self, url, params, timeout):
            pages.append(params["resultOffset"])
            n = boundaries.ONS_PAGE if params["resultOffset"] < 34000 else 1700
            return FakeResp([{"properties": {"LSOA21CD": "E1", "LSOA21NM": "x"},
                              "geometry": {"type": "Point", "coordinates": [0, 0]}}] * n)

    path = boundaries.fetch_lsoa21(session=FakeSession())
    assert pages[-1] == 34000 and len(pages) == 18
    assert sum(1 for _ in boundaries.iter_features(path)) == 17 * boundaries.ONS_PAGE + 1700
    assert boundaries.fetch_lsoa21(session=FakeSession()) == path  # cached: no more requests
    assert len(pages) == 18


def test_fetch_lsoa21_rejects_incomplete_download(cache):
    class Short:
        headers: dict = {}

        def get(self, url, params, timeout):
            return types.SimpleNamespace(raise_for_status=lambda: None, json=lambda: {"features": []})

    with pytest.raises(RuntimeError, match="incomplete"):
        boundaries.fetch_lsoa21(session=Short())


def test_install_assets_copies_fonts_and_light_dark_sprites(cache, tmp_path):
    z = cache / "basemap/basemaps-assets.zip"
    z.parent.mkdir(parents=True)
    with zipfile.ZipFile(z, "w") as zf:
        zf.writestr("basemaps-assets-main/fonts/Noto Sans Regular/0-255.pbf", b"pbf")
        zf.writestr("basemaps-assets-main/sprites/v4/light.json", "{}")
        zf.writestr("basemaps-assets-main/sprites/v4/light@2x.png", b"png")
        zf.writestr("basemaps-assets-main/sprites/v4/black.json", "{}")
        zf.writestr("basemaps-assets-main/README.md", "x")
    info = install_assets(tmp_path)
    assert info == {"fonts": 1, "sprites": 2}
    assert (tmp_path / "basemap/fonts/Noto Sans Regular/0-255.pbf").read_bytes() == b"pbf"
    assert not (tmp_path / "basemap/sprites/v4/black.json").exists()


def test_build_roads_us_profile_meta(tmp_path, monkeypatch):
    """The profile reaches the ways reader and the published top speed."""
    from hah.roads import build as roads_build

    seen = {}
    real = roads_build.read_ways

    def spy(path, profile="gb"):
        seen["profile"] = profile
        return real(path, profile=profile)

    monkeypatch.setattr(roads_build, "prefilter", lambda pbf, out: pbf)
    monkeypatch.setattr(roads_build, "read_ways", spy)
    summary = roads_build.build_roads(FIX / "osm/tiny.osm", tmp_path / "out", profile="us")
    assert seen["profile"] == "us"
    assert summary["drive"]["maxSpeedMs"] == pytest.approx(105 * 1.25 / 3.6)  # no US edge is faster
    assert summary["walk"]["maxSpeedMs"] == pytest.approx(1.34)
    gb = roads_build.build_roads(FIX / "osm/tiny.osm", tmp_path / "gb")
    assert seen["profile"] == "gb" and gb["drive"]["maxSpeedMs"] == pytest.approx(112 / 3.6)


@pytest.mark.skipif(shutil.which("osmium") is None, reason="osmium-tool not installed")
def test_merge_and_clip(tmp_path):
    from hah.roads.extract import merge_and_clip

    a, b = tmp_path / "a.osm.pbf", tmp_path / "b.osm.pbf"
    shutil.copy(FIX / "e2e/peterborough.osm.pbf", a)
    shutil.copy(FIX / "e2e/peterborough.osm.pbf", b)
    out = tmp_path / "cache" / "clipped.osm.pbf"
    assert merge_and_clip([a, b], [-0.26, 52.565, -0.24, 52.58], out) == out
    assert 0 < out.stat().st_size < a.stat().st_size  # duplicates merged away, then clipped
    assert sorted(p.name for p in out.parent.iterdir()) == ["clipped.osm.pbf"]  # no intermediates left
    stamp = out.stat().st_mtime_ns
    assert merge_and_clip([a, b], [-0.26, 52.565, -0.24, 52.58], out).stat().st_mtime_ns == stamp  # cached
    with pytest.raises(FileNotFoundError):
        merge_and_clip([tmp_path / "missing.osm.pbf"], [0, 0, 1, 1], tmp_path / "x.osm.pbf")
