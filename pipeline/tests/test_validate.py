import gzip
import json
import struct
import sys
import types
from pathlib import Path

import pytest

from hah import cli
from hah import publish as pub
from hah import validate as v
from hah.find import key_words, street_key_words, write_sharded

KNOWN = {"gb": [
    {"index": "names", "name": "Leeds", "kind": "city"},
    {"index": "names", "name": "Edinburgh Waverley", "kind": "station"},
    {"index": "pc", "code": "PE1 1QL"},
    {"index": "find", "name": "British Museum"},
    {"index": "addr", "name": "Duke Street", "town": "Peterborough", "noNumbers": True},
]}


def make_pmtiles(path: Path, layers: list[str]) -> None:
    """A PMTiles v3 header and gzip metadata naming ``layers`` (no tiles: only what validate reads)."""
    meta = gzip.compress(json.dumps({"vector_layers": [{"id": x} for x in layers]}).encode())
    head = bytearray(127)
    head[:8] = b"PMTiles\x03"
    head[8:40] = struct.pack("<QQQQ", 127, 0, 127, len(meta))
    head[97] = 2
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(bytes(head) + meta)


def _w(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data))


def make_build(root: Path, region: str = "gb", *, shard_limit: int = 250_000) -> Path:
    d = root / region
    m = {
        "id": region, "name": "Test", "version": "2026-12-02", "builtAt": "2026-12-02T00:00:00+00:00",
        "bbox": [-1, 50, 1, 52], "defaultView": {"center": [0, 51], "zoom": 8}, "units": "imperial",
        "locale": "en-GB", "arriveBy": "09:00",
        "modes": {k: {"label": k, "enabled": True} for k in ("walk", "cycle", "drive", "bus", "coach", "train", "transit")},
        "roads": {"walk": {"z": 12, "maxSpeedMs": 1.34}},
        "tuning": {},
        "zones": {"file": "zones.pmtiles", "layer": "zones", "minzoom": 8, "maxzoom": 12, "decileNote": "n",
                  "indicators": [{"id": "overall", "label": "Overall", "nations": {"eng": "IMD"}}],
                  "nations": {"eng": {"name": "England", "zones": 100}}},
        "walkability": {"file": "walkability.pmtiles", "layer": "walk", "minzoom": 8, "maxzoom": 12, "step": 10, "note": "n"},
        "geocode": {"postcodes": "geocode/pc/{outward}.json", "names": "geocode/names/{key}.json", "postcode": "uk",
                    "near": {"path": "geocode/near/{cell}.json", "cellLon": 0.5, "cellLat": 0.25},
                    "find": {"find": "geocode/find/{key}.json", "findKeys": "geocode/find/keys/{c}.json",
                             "addr": "geocode/addr/{key}.json", "addrKeys": "geocode/addr/keys/{c}.json"}},
        "basemap": {"file": "basemap/gb.pmtiles", "glyphs": "basemap/fonts/{fontstack}/{range}.pbf",
                    "sprite": "basemap/sprites/v4", "maxzoom": 12},
        "portals": [], "attribution": [{"text": "x"}],
    }
    _w(d / "manifest.json", m)
    make_pmtiles(d / "zones.pmtiles", ["zones"])
    make_pmtiles(d / "walkability.pmtiles", ["walk"])
    make_pmtiles(d / "basemap/gb.pmtiles", ["earth", "water", "roads", "places", "pois"])
    (d / "basemap/fonts/Noto Sans Regular").mkdir(parents=True)
    (d / "basemap/fonts/Noto Sans Regular/0-255.pbf").write_bytes(b"\0")
    _w(d / "basemap/sprites/v4/light.json", {})
    (d / "roads/walk/12/1").mkdir(parents=True)
    (d / "roads/walk/12/1/2.bin").write_bytes(b"HAHR")
    _w(d / "roads/roads-meta.json", {"walk": {"z": 12, "maxSpeedMs": 1.34, "nodes": 1000, "edges": 2000}})
    _w(d / "geocode/pc/PE1.json", {"PE11QL": [-0.24, 52.57], "PE11AA": [-0.24, 52.58]})
    _w(d / "geocode/names/le.json", [["Leeds", "city", -1.55, 53.8, 100000, ""]])
    _w(d / "geocode/names/ed.json", [["Edinburgh Waverley", "station", -3.19, 55.95, 30000, "Edinburgh"],
                                      ["Edinburgh", "city", -3.19, 55.95, 100000, ""]])
    _w(d / "geocode/near/0_0.json", [["Leeds", "city", -1.55, 53.8, 100000]])
    pois = [["British Museum", "Museum", -0.127, 51.519, 500, "London"]] + [
        [f"Brick Shop {i}", "Shop", 0, 51, 10, ""] for i in range(40)]
    write_sharded(pois, lambda r: key_words(r[0]), d / "geocode/find", sort_key=lambda r: -r[4], limit=shard_limit)
    streets = [["Duke Street", "Peterborough", [["", -0.24, 52.57]]],
               ["Duke Street", "London, W1", [["1", -0.15, 51.51], ["2", -0.15, 51.51]]],
               ["Dukes Road", "Leeds", [["4", -1.5, 53.8]]]]
    write_sharded(streets, lambda r: street_key_words(r[0]), d / "geocode/addr", trim=False, limit=shard_limit)
    return root


def statuses(report, check=None):
    return [s for s, c, _ in report.lines if check is None or c == check]


def messages(report, status):
    return [f"{c}: {m}" for s, c, m in report.lines if s == status]


def run(root, **kw):
    kw.setdefault("against", None)
    kw.setdefault("known", KNOWN)
    return v.run(root, kw.pop("region", "gb"), echo=False, **kw)


def test_a_good_build_passes_and_writes_its_counts(tmp_path):
    report = run(make_build(tmp_path))
    assert not report.failed, report.lines
    assert statuses(report, "places") == ["PASS"] * 5
    counts = json.loads((tmp_path / "gb" / "counts.json").read_text())
    assert counts["geocode.postcodes"] == 2 and counts["geocode.names"] == 3 and counts["geocode.nearPlaces"] == 1
    assert counts["zones.eng"] == 100 and counts["roads.walk.tiles"] == 1 and counts["roads.walk.nodes"] == 1000
    assert counts["addr.noNumberRowsFiled"] == 1
    assert counts["find.rowsFiled"] >= 41  # each row once per word it's filed under
    assert counts["basemap.glyphs"] == 1


def test_counts_and_meta_files_are_published_but_npz_is_not():
    """Metadata is published since 2026-12-13: a timetable-only refresh starts from the live version."""
    assert v.published(Path("counts.json")) and v.published(Path("roads/roads-meta.json"))
    assert not v.published(Path("walkability-grid.npz"))


def test_manifest_against_schema_and_missing_files(tmp_path):
    root = make_build(tmp_path)
    for f in (root / "gb/geocode/pc").glob("*.json"):
        f.unlink()
    report = run(root)
    assert any("postcodes (geocode/pc/{outward}.json)" in m for m in messages(report, "FAIL"))
    m = json.loads((root / "gb/manifest.json").read_text())
    del m["zones"]
    _w(root / "gb/manifest.json", m)
    report = run(root)
    assert any("schema" in x for x in messages(report, "FAIL"))


def test_a_region_with_no_postcodes_needs_no_postcode_files(tmp_path):
    # Hong Kong has no postcodes: its manifest says "none" and geocode/pc is empty
    root = make_build(tmp_path)
    for f in (root / "gb/geocode/pc").glob("*.json"):
        f.unlink()
    m = json.loads((root / "gb/manifest.json").read_text())
    m["geocode"]["postcode"] = "none"
    _w(root / "gb/manifest.json", m)
    report = run(root, known={"gb": KNOWN["gb"][:2]})
    assert not report.failed, messages(report, "FAIL")


def test_a_key_without_its_shard_fails(tmp_path):
    root = make_build(tmp_path)
    (root / "gb/geocode/addr/duk.json").unlink()
    report = run(root)
    assert any("geocode/addr: 1 keys without a shard ['duk']" in m for m in messages(report, "FAIL"))


@pytest.mark.parametrize("damage,expect", [
    (lambda p: p.write_bytes(b"<html>not found</html>"), "not a PMTiles file"),
    (lambda p: make_pmtiles(p, ["earth", "water"]), "missing layers ['roads', 'places']"),
    (lambda p: p.write_bytes(p.read_bytes()[:140]), "truncated"),
])
def test_pmtiles_must_open_with_the_layers_the_app_draws(tmp_path, damage, expect):
    root = make_build(tmp_path)
    damage(root / "gb/basemap/gb.pmtiles")
    report = run(root)
    assert any(expect in m for m in messages(report, "FAIL")), report.lines


class Live:
    """Stands in for data.homearea.info: url -> JSON (None = 404)."""

    def __init__(self, files, fail=False):
        self.files, self.fail, self.urls = files, fail, []

    def __call__(self, url):
        self.urls.append(url)
        if self.fail:
            raise ConnectionError("offline")
        return self.files.get(url)


LIVE = "https://data.test"
INDEX = {f"{LIVE}/regions.json": {"regions": [{"id": "gb", "path": "gb/2026-12-01"}]}}


def test_counts_drop_fails_and_rise_warns(tmp_path):
    root = make_build(tmp_path)
    run(root)  # writes this build's counts
    counts = json.loads((root / "gb/counts.json").read_text())
    live = {**counts, "geocode.postcodes": 3, "addr.noNumberRowsFiled": 0, "zones.eng": 80, "find.retired": 5}
    fetch = Live({**INDEX, f"{LIVE}/gb/2026-12-01/counts.json": live})
    report = run(root, against=LIVE, fetch=fetch)
    fails, warns = messages(report, "FAIL"), messages(report, "WARN")
    assert "counts: geocode.postcodes: 3 -> 2 (-33.3%, limit -10%)" in fails
    assert any("find.retired: 5 in live gb/2026-12-01, missing" in m for m in fails)
    assert "counts: zones.eng: 80 -> 100 (+25.0%)" in warns
    assert "counts: addr.noNumberRowsFiled: 0 -> 1" in warns
    # a looser limit lets the drop through
    report = run(root, against=LIVE, fetch=fetch, max_drop=0.5)
    assert not any("postcodes" in m for m in messages(report, "FAIL"))


def test_counts_from_a_live_version_without_counts_json(tmp_path):
    """Versions published before counts.json are compared on their manifest and key files."""
    root = make_build(tmp_path)
    m = json.loads((root / "gb/manifest.json").read_text())
    base = f"{LIVE}/gb/2026-12-01"
    files = {**INDEX, f"{base}/manifest.json": m}
    for kind in ("find", "addr"):
        for f in (root / "gb/geocode" / kind / "keys").glob("*.json"):
            keys = json.loads(f.read_text())
            if kind == "addr":
                keys = {k: n * 10 for k, n in keys.items()}  # live had ten times the streets
            files[f"{base}/geocode/{kind}/keys/{f.name}"] = keys
    report = run(root, against=LIVE, fetch=Live(files))
    assert any(x.startswith("counts: addr.rowsFiled") and "-90.0%" in x for x in messages(report, "FAIL"))
    assert any("from manifest and key files" in x for x in messages(report, "PASS"))


def test_counts_skip_an_unpublished_region_and_warn_when_offline(tmp_path):
    root = make_build(tmp_path)
    report = run(root, against=LIVE, fetch=Live({f"{LIVE}/regions.json": {"regions": [{"id": "us-sc", "path": "x"}]}}))
    assert statuses(report, "counts") == ["SKIP"] and not report.failed
    report = run(root, against=LIVE, fetch=Live({}, fail=True))
    assert statuses(report, "counts") == ["WARN"] and not report.failed


def test_a_shard_over_the_limit_fails_and_the_top_three_are_listed(tmp_path):
    root = make_build(tmp_path)
    report = run(root, max_shard_bytes=150)
    fails = [m for m in messages(report, "FAIL") if m.startswith("shards: geocode/find")]
    assert fails and fails[0].count(".json") == 3


def test_known_places_are_looked_up_like_the_app(tmp_path):
    root = make_build(tmp_path, shard_limit=200)  # tiny shards: keys split ("bri" -> "brit", "bric")
    keys = json.loads((root / "gb/geocode/find/keys/b.json").read_text())
    assert keys["bri"] == -1
    report = run(root)
    assert statuses(report, "places") == ["PASS"] * 5, report.lines
    known = {"gb": [
        {"index": "names", "name": "Leeds", "kind": "town"},  # it's a city
        {"index": "pc", "code": "PE1 9ZZ"},
        {"index": "find", "name": "Tate Modern"},
        {"index": "addr", "name": "Duke Street", "town": "London", "noNumbers": True},  # London's has numbers
        {"index": "addr", "name": "Dukes Road", "town": "Leeds"},
    ]}
    report = run(root, known=known)
    assert statuses(report, "places") == ["FAIL"] * 4 + ["PASS"]


def test_zip_codes_and_regions_without_a_find_index(tmp_path):
    root = make_build(tmp_path)
    m = json.loads((root / "gb/manifest.json").read_text())
    m["geocode"]["postcode"] = "us-zip"
    del m["geocode"]["find"]
    _w(root / "gb/manifest.json", m)
    _w(root / "gb/geocode/pc/294.json", {"29401": [-79.93, 32.78]})
    report = run(root, known={"gb": [{"index": "pc", "code": "29401"}, {"index": "addr", "name": "Joan Street"}]})
    assert messages(report, "FAIL") == ["places: Joan Street: not found in addr (no find/addr index in the manifest)"]


def test_leaves_follows_split_keys_like_the_app(tmp_path):
    keys = {"sta": -1, "sta_": 3, "stat": 10, "stan": 4, "star": -1, "starb": 2}
    _w(tmp_path / "s.json", keys)
    assert v.leaves(tmp_path, "station") == (["stat"], 10)
    assert v.leaves(tmp_path, "sta") == (["sta_", "stat", "stan", "starb"], 19)
    assert v.leaves(tmp_path, "starbucks") == (["starb"], 2)
    assert v.leaves(tmp_path, "stx") is None
    assert v.leaves(tmp_path, "zzz") is None  # no keys file for "z"
    many = {"sta": -1, "sta_": 3, **{f"sta{c}": 1 for c in "abcdefg"}}
    _w(tmp_path / "s.json", many)
    assert v.leaves(tmp_path, "sta") == (["sta_"], 3)  # too many longer keys: only the exact word


def test_files_too_big_for_the_edge_fail(tmp_path, monkeypatch):
    root = make_build(tmp_path)
    (root / "gb/walkability-grid.npz").write_bytes(b"\0" * 5000)  # not published: ignored
    report = v.Report(echo=False)
    v.check_sizes(root / "gb", report, limit=1000)
    assert report.failed and "basemap/gb.pmtiles" not in report.failed[0][2]
    assert "walkability-grid" not in report.failed[0][2]
    v.check_sizes(root / "gb", report2 := v.Report(echo=False), limit=10_000)
    assert not report2.failed


def test_known_places_table_is_well_formed():
    for region, places in v.KNOWN_PLACES.items():
        if region.startswith("_"):
            continue
        assert places, region
        for p in places:
            assert p["index"] in ("names", "pc", "find", "addr")
            assert p.get("name") or p.get("code")


def test_cli_validate_exits_non_zero_on_failure(tmp_path, capsys):
    root = make_build(tmp_path)
    cli.main(["validate", "gb", "--out", str(root), "--offline"])
    assert "PASS  manifest" in capsys.readouterr().out
    (root / "gb/zones.pmtiles").write_bytes(b"nope")
    with pytest.raises(SystemExit) as e:
        cli.main(["validate", "gb", "--out", str(root), "--offline"])
    assert e.value.code == 1


def test_a_full_build_ends_with_validate(tmp_path, monkeypatch):
    calls = []
    fake = types.ModuleType("hah.regions.fake")
    fake.build_zones = lambda out: calls.append("zones")
    monkeypatch.setitem(sys.modules, "hah.regions.fake", fake)
    monkeypatch.setattr("hah.cities.build.build_step", lambda mod, out: None)
    monkeypatch.setattr(v, "run", lambda out, region, **kw: calls.append(("validate", region)) or v.Report(
        lines=[("FAIL", "x", "y")], echo=False))
    with pytest.raises(SystemExit, match="failed validation"):
        cli.main(["build", "fake", "--out", str(tmp_path)])
    assert calls[-1] == ("validate", "fake")
    calls.clear()
    cli.main(["build", "fake", "--out", str(tmp_path), "--only", "zones"])  # a partial build isn't checked
    cli.main(["build", "fake", "--out", str(tmp_path), "--skip-validate"])
    assert calls == ["zones", "zones"]


def test_publish_refuses_a_failing_build_before_uploading(tmp_path, monkeypatch):
    root = make_build(tmp_path)
    (root / "gb/zones.pmtiles").write_bytes(b"nope")
    monkeypatch.setattr(v, "fetch_json", Live({}, fail=True))
    uploaded = []
    monkeypatch.setattr(pub, "rclone_env", lambda: uploaded.append("env") or {})
    with pytest.raises(SystemExit, match="failed validation"):
        pub.publish(root, "gb", None)
    assert uploaded == []
    class Uploading(Exception):
        pass

    def stop():
        raise Uploading

    monkeypatch.setattr(pub, "rclone_env", stop)
    with pytest.raises(Uploading):  # --skip-validate goes on to upload
        pub.publish(root, "gb", None, skip_validate=True)


# --- transit feeds, shortfalls, replaced regions (2026-12-09: Canada's day past most feeds' end) ---

TRANSIT = {"transit": {"stops": "transit/stops.bin"}}


def write_transit_meta(d: Path, feeds, **extra):
    _w(d / "transit-meta.json", {"date": "2027-01-12", "feeds": feeds, **extra})


def feed(fid, connections, stops=None, **kw):
    f = {"id": fid, "name": fid.upper(), "connections": connections, **kw}
    if stops is not None:
        f["stops"] = stops
    return f


def test_a_big_feed_with_no_service_on_the_day_fails(tmp_path):
    # TransLink, TTC and STM at 0 on 2027-01-12 while the region as a whole had connections
    feeds = [feed("ttc", 0, 9000), feed("go", 5000, 4000), *[feed(f"small{i}", 100, 100) for i in range(60)]]
    write_transit_meta(tmp_path, feeds)
    report = v.Report(echo=False)
    v.check_transit_feeds(tmp_path, TRANSIT, report)
    fails = messages(report, "FAIL")
    assert len(fails) == 1 and "TTC (47% of stops)" in fails[0] and "only 53% of the feeds' stops" in fails[0]


def test_small_idle_feeds_pass_and_unread_feeds_and_a_doubtful_day_warn(tmp_path):
    feeds = [feed("big", 9000, 9000), feed("school", 0, 300), feed("broken", 0, error="HTTP 404")]
    write_transit_meta(tmp_path, feeds, dateCoverage={"suits": 7, "of": 10})
    report = v.Report(echo=False)
    v.check_transit_feeds(tmp_path, TRANSIT, report)
    assert statuses(report, "transit feeds") == ["WARN", "WARN", "PASS"]
    warns = messages(report, "WARN")
    assert "couldn't be read: broken" in warns[0] and "inside 7 of 10 feeds' own dates" in warns[1]
    assert "97% of 9,300 stops served" in messages(report, "PASS")[0]


def test_feeds_built_before_their_sizes_were_recorded_only_warn(tmp_path):
    write_transit_meta(tmp_path, [feed("a", 0), feed("b", 10)])
    report = v.Report(echo=False)
    v.check_transit_feeds(tmp_path, TRANSIT, report)
    assert statuses(report) == ["WARN"] and "1 of 2 feeds have no service" in report.lines[0][2]


def test_feeds_are_counted_and_compared_with_the_live_version_one_by_one(tmp_path):
    root = make_build(tmp_path)
    d = root / "gb"
    m = json.loads((d / "manifest.json").read_text())
    _w(d / "manifest.json", {**m, **TRANSIT})
    write_transit_meta(d, [feed("ttc", 0, 9000), feed("go", 400, 4000), feed("tiny", 1, 10)])
    counts = v.build_counts(d, {**m, **TRANSIT})
    assert counts["transit.feed.ttc"] == 0 and counts["transit.feed.go"] == 400
    live = {**counts, "transit.feed.ttc": 90_000, "transit.feed.go": 5000, "transit.feed.tiny": 50, "transit.feed.gone": 3000}
    report = v.Report(echo=False)
    v.check_counts(d, {**m, **TRANSIT}, "gb", LIVE, report, fetch=Live({**INDEX, f"{LIVE}/gb/2026-12-01/counts.json": live}))
    fails, warns = messages(report, "FAIL"), messages(report, "WARN")
    assert any("ttc (90,000 -> 0)" in f and "gone (3,000 -> 0)" in f for f in fails)
    assert any("go (5,000 -> 400)" in w for w in warns)
    # the 10% rule doesn't apply to feeds: no "counts" line for them
    assert not any("transit.feed" in x for x in fails + warns if x.startswith("counts:"))


def test_address_rows_that_dont_read_are_a_shortfall(tmp_path):
    for kept, status in ((40, "FAIL"), (70, "WARN"), (95, "PASS")):
        _w(tmp_path / "geocode/geocode-meta.json", {"addressPoints": kept, "addressRows": {"inBox": 100, "kept": kept}})
        report = v.Report(echo=False)
        v.check_shortfalls(tmp_path, report)
        assert statuses(report, "shortfalls") == [status]
    # no register, or a build from before the tally (addressPoints alone, a number)
    for meta in ({}, {"addressPoints": 5000}):
        _w(tmp_path / "geocode/geocode-meta.json", meta)
        report = v.Report(echo=False)
        v.check_shortfalls(tmp_path, report)
        assert report.lines == []


def test_a_region_holds_at_least_what_the_region_it_replaces_did(tmp_path, monkeypatch):
    mod = types.ModuleType("hah.regions.zz")
    mod.REPLACES = {"zz-old": "zz-old/2026-12-08b"}
    monkeypatch.setitem(sys.modules, "hah.regions.zz", mod)
    old = {"geocode.postcodes": 1000, "roads.walk.nodes": 500, "zones.indicators": 9, "find.shards": 40, "transit.feed.x": 5,
           "addr.noNumberRowsFiled": 300}
    fetch = Live({f"{LIVE}/zz-old/2026-12-08b/counts.json": old})
    report = v.Report(echo=False)
    v.check_replaced("zz", {"geocode.postcodes": 800, "roads.walk.nodes": 600, "zones.indicators": 4, "find.shards": 3}, LIVE, report, fetch=fetch)
    fails = messages(report, "FAIL")
    assert len(fails) == 1 and "geocode.postcodes: 1,000 in zz-old/2026-12-08b, 800 here" in fails[0]
    assert "indicators" not in fails[0] and "shards" not in fails[0]
    report = v.Report(echo=False)
    v.check_replaced("zz", {"geocode.postcodes": 5000, "roads.walk.nodes": 600}, LIVE, report, fetch=fetch)
    assert statuses(report) == ["PASS"]
    # no REPLACES, or offline: nothing to say
    report = v.Report(echo=False)
    v.check_replaced("gb", {}, LIVE, report, fetch=fetch)
    v.check_replaced("zz", {}, None, report, fetch=fetch)
    assert report.lines == []


def test_a_city_finder_with_no_towns_is_refused(tmp_path):
    d = make_build(tmp_path) / "gb"
    m = json.loads((d / "manifest.json").read_text())
    m["cities"] = {"file": "cities.json", "count": 0}
    _w(d / "manifest.json", m)
    _w(d / "cities.json", {"version": 1, "towns": []})
    r = v.run(tmp_path, "gb", against=None, known={}, echo=False)
    assert any(check == "cities" for _, check, _ in r.failed)


def test_towns_are_counted_so_a_drop_from_live_shows(tmp_path):
    d = make_build(tmp_path) / "gb"
    m = json.loads((d / "manifest.json").read_text())
    _w(d / "cities.json", {"version": 1, "towns": [{}, {}, {}]})
    assert v.build_counts(d, {**m, "cities": {"file": "cities.json", "count": 3}})["cities.towns"] == 3


@pytest.mark.parametrize("outline,ok", [(b"", True), (None, False)])
def test_city_finder_passes_with_towns_and_fails_when_too_heavy_for_a_phone(tmp_path, outline, ok):
    import os

    d = make_build(tmp_path) / "gb"
    m = json.loads((d / "manifest.json").read_text())
    m["cities"] = {"file": "cities.json", "count": 1}
    _w(d / "manifest.json", m)
    _w(d / "cities.json", {"version": 1, "towns": [{"name": "A", "x": os.urandom(1_200_000).hex() if outline is None else ""}]})
    r = v.run(tmp_path, "gb", against=None, known={}, echo=False)
    assert [s for s, check, _ in r.lines if check == "cities"] == ["PASS" if ok else "FAIL"]
