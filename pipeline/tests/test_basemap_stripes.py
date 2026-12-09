"""A basemap band too big for one file, split by area into stripes of tile columns."""

import json

import pytest
from shapely.geometry import MultiPolygon, box, shape

from hah import basemap
from hah.validate import basemap_problems

CANADA = [-141.0, 41.7, -52.6, 83.1]
LIMIT = 450_000_000


def fake_size(region: dict, lo: int, hi: int) -> int:
    """Bytes in proportion to the region's area and the tiles in its zooms: z13 of the Canada box
    is about 2.2 GB, as measured for the real thing."""
    area = shape(region["geometry"]).area
    return int(area * sum(4**z for z in range(lo, hi + 1)) * 0.0087)


def counting(sizes: list):
    def size(region, lo, hi):
        sizes.append((lo, hi))
        return fake_size(region, lo, hi)
    return size


def test_parse_dry_run():
    log = ("2026/12/08 15:36:41 extract.go:611: Extract required 24 total requests.\n"
           "2026/12/08 15:36:41 extract.go:612: Extract transferred 1.2 GB (overfetch 0.05) for an archive size of 1.2 GB\n")
    assert basemap.parse_dry_run(log) == 1_200_000_000
    assert basemap.parse_dry_run("for an archive size of 6.7 MB") == 6_700_000
    assert basemap.parse_dry_run("for an archive size of 512 kB") == 512_000
    assert basemap.parse_dry_run("for an archive size of 900 B") == 900
    with pytest.raises(ValueError):
        basemap.parse_dry_run("fetching 3 dirs")


def test_tile_columns():
    assert basemap.tile_x(-180, 0) == 0 and basemap.tile_x(179.9, 0) == 0
    assert basemap.tile_x(0, 1) == 1 and basemap.tile_x(-0.0001, 1) == 0
    assert basemap.tile_x(180, 3) == 7  # the east edge belongs to the last column
    for z in (5, 11, 13):
        for x in (0, 17, (1 << z) - 1):
            assert basemap.tile_x(basemap.column_lon(x, z), z) == x
            assert basemap.tile_x(basemap.column_lon(x + 1, z) - 1e-9, z) == x


def stripes_ok(stripes, geom, z):
    w, _, e, _ = geom.bounds
    assert stripes[0][0] == basemap.tile_x(w, z) and stripes[-1][1] == basemap.tile_x(e, z) + 1
    for (a0, a1, _), (b0, _, _) in zip(stripes, stripes[1:]):
        assert a1 == b0  # contiguous: no column in two stripes or none
    for x0, x1, n in stripes:
        assert isinstance(x0, int) and isinstance(x1, int) and x0 < x1 and n <= LIMIT
        region = basemap.stripe_region(geom, (x0, x1), z)
        if region is not None:  # the stripe's shape stays within its own columns
            rw, _, re_, _ = shape(region["geometry"]).bounds
            assert basemap.column_lon(x0, z) < rw and re_ < basemap.column_lon(x1, z)


def test_a_band_over_the_limit_is_split_on_tile_columns():
    geom = box(*CANADA)
    sizes = []
    stripes = basemap.plan_stripes(geom, 13, 13, counting(sizes), limit=LIMIT)
    assert len(stripes) == 8  # 2.2 GB in halves until each is under 450 MB
    stripes_ok(stripes, geom, 13)
    assert all(z == (13, 13) for z in sizes)
    # every tile at z13 and deeper is in exactly one stripe, by its column scaled to z13
    for lon in (-140.99, -120.0, -100.0, -96.5, -80.0, -52.61):
        for z in (13, 14, 16):
            col = basemap.tile_x(lon, z) >> (z - 13)
            assert sum(1 for x0, x1, _ in stripes if x0 <= col < x1) == 1


def test_stripes_stay_contiguous_across_open_water():
    # islands with open water between: pieces of the halving with nothing in them are dropped,
    # and their columns join the stripe to the west
    a, b, c = box(-100, 50, -98, 60), box(-97, 50, -95, 60), box(-56, 50, -55, 60)
    geom = MultiPolygon([a, b, c])
    stripes = basemap.plan_stripes(geom, 12, 12, fake_size, limit=fake_size(basemap._feature(a), 12, 12) + 1)
    assert len(stripes) == 3
    stripes_ok(stripes, geom, 12)
    assert stripes[1][0] <= basemap.tile_x(-97, 12) and stripes[2][0] <= basemap.tile_x(-56, 12) < stripes[2][1]


def test_one_column_over_the_limit_says_what_to_do():
    with pytest.raises(SystemExit, match="basemap_bands"):
        basemap.plan_stripes(box(-100, 50, -99.99, 50.01), 3, 13, lambda region, lo, hi: 10**10, limit=LIMIT)


def test_plan_band():
    geom = box(*CANADA)
    assert basemap.plan_band(geom, 12, 12, fake_size, limit=10**12) == [(12, 12, None)]  # fits: as before
    pieces = basemap.plan_band(geom, 13, 13, fake_size, limit=LIMIT)
    assert {(a, b) for a, b, _ in pieces} == {(13, 13)} and len(pieces) == 8
    # the first band can't be striped at z0 (one tile): its low zooms stay whole, the rest striped
    pieces = basemap.plan_band(geom, 0, 12, fake_size, limit=LIMIT)
    assert pieces[0] == (0, 11, None) and fake_size(basemap._feature(geom), 0, 11) <= LIMIT
    assert all(a == 12 and b == 12 and x for a, b, x in pieces[1:]) and len(pieces) == 3
    stripes_ok([(x[0], x[1], 0) for _, _, x in pieces[1:]], geom, 12)


@pytest.fixture
def fake_build(tmp_path, monkeypatch):
    monkeypatch.setenv("HAH_CACHE", str(tmp_path / "cache"))
    cut = []

    def fake_extract(bbox, maxzoom, key, *, outline=None, minzoom=0, x=None, **_):
        cut.append((minzoom, maxzoom, x, outline))
        f = tmp_path / "cache" / "basemap" / f"{basemap._cache_name(key, minzoom, maxzoom, x)}.pmtiles"
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(b"x" * 10)
        return f

    monkeypatch.setattr(basemap, "extract_basemap", fake_extract)
    monkeypatch.setattr(basemap, "extract_size", lambda build, region, lo, hi: fake_size(region, lo, hi))
    monkeypatch.setattr(basemap, "latest_build", lambda: "20261207.pmtiles")
    monkeypatch.setattr(basemap, "install_assets", lambda out: {"fonts": 0, "sprites": 0})
    return cut


def test_build_basemap_writes_stripes_and_lists_them(tmp_path, fake_build, monkeypatch):
    out = tmp_path / "out"
    outline = basemap._feature(box(*CANADA))
    meta = basemap.build_basemap(out, CANADA, "ca", maxzoom=13, outline=outline, bands=(12, 13))
    names = sorted(p.name for p in (out / "basemap").glob("*.pmtiles"))
    # z0-7 the uncut context; z8-11 fits whole; z12 (550 MB) in two stripes; z13 (2.2 GB) in eight
    assert names == sorted(["ca.pmtiles", "ca-z8.pmtiles", "ca-z12-0.pmtiles", "ca-z12-1.pmtiles", *(f"ca-z13-{n}.pmtiles" for n in range(8))])
    assert fake_build[0] == (0, 7, None, None)
    assert meta["file"] == "basemap/ca.pmtiles"
    z12 = [b for b in meta["more"] if b["minzoom"] == 12]
    assert [b["file"] for b in z12] == ["basemap/ca-z12-0.pmtiles", "basemap/ca-z12-1.pmtiles"]
    assert z12[0]["x"][1] == z12[1]["x"][0] and z12[0]["x"][0] == basemap.tile_x(CANADA[0], 12)
    assert meta["more"][0] == {"file": "basemap/ca-z8.pmtiles", "minzoom": 8, "maxzoom": 11}
    assert all(b["maxzoom"] == b["minzoom"] and len(b["x"]) == 2 for b in meta["more"][1:])
    assert basemap_problems(meta) == []
    # each stripe was cut to its own columns
    for lo, _, x, region in fake_build:
        if x:
            w, _, e, _ = shape(region["geometry"]).bounds
            assert basemap.column_lon(x[0], lo) < w and e < basemap.column_lon(x[1], lo)
    # the split is remembered: a rebuild doesn't measure again and gets the same files
    assert (tmp_path / "cache/basemap/ca-z13-13.plan.json").exists()
    monkeypatch.setattr(basemap, "extract_size", lambda *a: pytest.fail("measured again"))
    again = basemap.build_basemap(out, CANADA, "ca", maxzoom=13, outline=outline, bands=(12, 13))
    assert again["more"] == meta["more"]


def test_a_split_first_band(tmp_path, fake_build):
    out = tmp_path / "out"
    meta = basemap.build_basemap(out, CANADA, "ca", maxzoom=12)  # no bands, the box: z0-12 is 735 MB
    assert meta["file"] == "basemap/ca.pmtiles"
    assert [(b["file"], b["minzoom"], b["maxzoom"]) for b in meta["more"]] == [
        ("basemap/ca-z12-0.pmtiles", 12, 12), ("basemap/ca-z12-1.pmtiles", 12, 12)]
    assert fake_build[0][:3] == (0, 11, None) and fake_build[0][3] is None  # the head as a plain box extract
    assert basemap_problems(meta) == []


def test_small_regions_build_as_before(tmp_path, fake_build, monkeypatch):
    out = tmp_path / "out"
    meta = basemap.build_basemap(out, [5.59, 49.36, 6.67, 50.27], "lu", maxzoom=14)
    assert "more" not in meta and [p.name for p in (out / "basemap").glob("*.pmtiles")] == ["lu.pmtiles"]
    assert fake_build == [(0, 14, None, None)]
    assert not list((tmp_path / "cache/basemap").glob("*.plan.json"))
    # cached and under the limit: not measured again
    monkeypatch.setattr(basemap, "extract_size", lambda *a: pytest.fail("measured a cached file"))
    basemap.build_basemap(out, [5.59, 49.36, 6.67, 50.27], "lu", maxzoom=14)


def test_a_stripe_has_its_own_cache_name(tmp_path, monkeypatch):
    monkeypatch.setenv("HAH_CACHE", str(tmp_path / "cache"))
    ran = []

    def fake_run(cmd, check):
        open(cmd[3], "wb").write(b"PMTiles")
        ran.append(cmd)

    monkeypatch.setattr(basemap.subprocess, "run", fake_run)
    region = basemap.stripe_region(box(*CANADA), (600, 700), 12)
    p = basemap.extract_basemap(CANADA, 12, "ca", build="b.pmtiles", outline=region, minzoom=12, x=(600, 700))
    assert p.name == "ca-z12-12-x600-700.pmtiles"
    assert json.loads(p.with_suffix(".outline.geojson").read_text()) == region
    assert basemap.extract_basemap(CANADA, 12, "ca", build="b.pmtiles", minzoom=12).name == "ca-z12-12.pmtiles"


def test_validation_of_stripes():
    good = {"file": "basemap/ca.pmtiles", "maxzoom": 13, "more": [
        {"file": "a", "minzoom": 12, "maxzoom": 12, "x": [600, 900]},
        {"file": "b", "minzoom": 12, "maxzoom": 12, "x": [900, 1400]},
        {"file": "c", "minzoom": 13, "maxzoom": 13}]}
    assert basemap_problems(good) == []
    assert basemap_problems({"file": "x", "maxzoom": 13, "more": [{"file": "z12", "minzoom": 12, "maxzoom": 12},
                                                                  {"file": "z13", "minzoom": 13, "maxzoom": 13}]}) == []
    gap = json.loads(json.dumps(good))
    gap["more"][1]["x"] = [901, 1400]
    assert "contiguous" in basemap_problems(gap)[0]
    overlap = json.loads(json.dumps(good))
    overlap["more"][1]["x"] = [850, 1400]
    assert "contiguous" in basemap_problems(overlap)[0]
    mixed = json.loads(json.dumps(good))
    del mixed["more"][1]["x"]
    assert "mixes" in basemap_problems(mixed)[0]
    hole = json.loads(json.dumps(good))
    hole["more"][2].update(minzoom=14, maxzoom=14)
    assert any("follow on" in p for p in basemap_problems(hole))


def test_check_basemap_files(tmp_path):
    from hah.validate import Report, check_basemap_files

    (tmp_path / "basemap").mkdir()
    for f in ("ca.pmtiles", "ca-z12-0.pmtiles", "ca-z12-1.pmtiles"):
        (tmp_path / "basemap" / f).write_bytes(b"x" * 100)
    bm = {"file": "basemap/ca.pmtiles", "maxzoom": 12, "more": [
        {"file": "basemap/ca-z12-0.pmtiles", "minzoom": 12, "maxzoom": 12, "x": [600, 900]},
        {"file": "basemap/ca-z12-1.pmtiles", "minzoom": 12, "maxzoom": 12, "x": [900, 1400]}]}
    r = Report(echo=False)
    check_basemap_files(tmp_path, bm, r)
    assert not r.failed
    r = Report(echo=False)
    check_basemap_files(tmp_path, bm, r, limit=50)
    assert r.failed and "over" in r.failed[0][2]
    (tmp_path / "basemap/ca-z12-1.pmtiles").unlink()
    r = Report(echo=False)
    check_basemap_files(tmp_path, bm, r)
    assert "missing" in r.failed[0][2]
