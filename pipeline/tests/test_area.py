"""A region's clip area, and the steps that keep only what is inside it."""

import json
import zipfile

import pytest

from hah import tiger
from hah.area import Area
from hah.roads import extract

SQUARE = [[0, 0], [4, 0], [4, 4], [0, 4]]
# an L: the square with its top-right quarter cut out
ELL = [[0, 0], [4, 0], [4, 2], [2, 2], [2, 4], [0, 4]]


def test_bounds_and_containment():
    a = Area(ELL)
    assert a.bbox == [0.0, 0.0, 4.0, 4.0]
    assert a.contains(1, 1) and a.contains(3, 1) and a.contains(1, 3)
    assert not a.contains(3, 3)  # in the bounds, outside the shape
    assert not a.contains(5, 1) and not a.contains(-1, 1) and not a.contains(1, 5)
    assert Area([*SQUARE, SQUARE[0]]).ring == Area(SQUARE).ring  # a closed ring is the same ring
    with pytest.raises(ValueError):
        Area([[0, 0], [1, 1]])


def test_written_once_so_caches_made_from_it_stay_fresh(tmp_path):
    a = Area(ELL)
    path = a.write(tmp_path / "us" / "area.geojson")
    ring = json.loads(path.read_text())["geometry"]["coordinates"][0]
    assert ring[0] == ring[-1] == [0.0, 0.0] and len(ring) == 7
    before = path.stat().st_mtime_ns
    assert a.write(path) == path and path.stat().st_mtime_ns == before
    Area(SQUARE).write(path)
    assert len(json.loads(path.read_text())["geometry"]["coordinates"][0]) == 5


def test_merge_and_clip_to_a_polygon(tmp_path, monkeypatch):
    a, b = tmp_path / "a.osm.pbf", tmp_path / "b.osm.pbf"
    a.write_bytes(b"a")
    b.write_bytes(b"b")
    poly = Area(ELL).write(tmp_path / "area.geojson")
    calls = []

    def run(cmd, check):
        calls.append(cmd)
        out = cmd[cmd.index("-o") + 1]
        open(out, "wb").write(b"pbf")

    monkeypatch.setattr(extract.shutil, "which", lambda _: "/usr/bin/osmium")
    monkeypatch.setattr(extract.subprocess, "run", run)
    monkeypatch.setattr(extract, "snapshot", lambda p: "2026-12-03T23:00:51Z")
    out = tmp_path / "region.osm.pbf"
    assert extract.merge_and_clip([a, b], [0, 0, 4, 4], out, polygon=poly) == out
    merge, clip = calls
    assert merge[:2] == ["osmium", "merge"] and merge[-2:] == [str(a), str(b)]
    assert clip[:2] == ["osmium", "extract"] and "--bbox" not in clip
    assert clip[clip.index("--polygon") + 1] == str(poly)
    # boundaries that cross the shape's edge are kept whole, so a neighbouring state can be named
    assert clip[clip.index("--strategy") + 1] == "smart" and clip[clip.index("-S") + 1] == "types=boundary"
    assert not list(tmp_path.glob("*.tmp.osm.pbf"))  # the merged intermediate is removed
    # cached; without a polygon the clip is to the box, as before
    assert extract.merge_and_clip([a, b], [0, 0, 4, 4], out, polygon=poly) == out and len(calls) == 2
    extract.merge_and_clip([a, b], [0, 0, 4, 4], tmp_path / "box.osm.pbf")
    assert calls[-1][calls[-1].index("--bbox") + 1] == "0,0,4,4" and "--polygon" not in calls[-1] and "--strategy" not in calls[-1]
    with pytest.raises(FileNotFoundError):
        extract.merge_and_clip([a, b], [0, 0, 4, 4], tmp_path / "x.osm.pbf", polygon=tmp_path / "missing.geojson")


def test_counties_inside_the_area_only(tmp_path, monkeypatch):
    gaz = tmp_path / "gaz.zip"
    with zipfile.ZipFile(gaz, "w") as zf:
        zf.writestr("2025_Gaz_counties_national.txt",
                    "USPS|GEOID|NAME|INTPTLAT|INTPTLONG\n"
                    "NC|37183|Wake County|1.0|1.0\n"
                    "GA|13121|Fulton County|3.0|3.0\n"  # in the bounds, outside the shape
                    "TX|48453|Travis County|9.0|9.0\n")
    monkeypatch.setattr(tiger, "fetch", lambda src: gaz)
    assert tiger.counties_in([0, 0, 4, 4]) == ["13121", "37183"]
    assert tiger.counties_in([0, 0, 4, 4], Area(ELL).contains) == ["37183"]
    read = []
    monkeypatch.setattr(tiger, "read_county", lambda path: read.append(path) or [("Main St", "27601", 1, 99, 1.0, 1.0, 1.1, 1.0)])
    monkeypatch.setattr(tiger, "county_source", lambda fips: fips)
    assert len(tiger.read_ranges([0, 0, 4, 4], within=Area(ELL).contains)) == 1 and read == [gaz]


def test_extracts_from_different_days_are_refused_before_osmium_fails(tmp_path, monkeypatch):
    a, b = tmp_path / "a.osm.pbf", tmp_path / "b.osm.pbf"
    a.write_bytes(b"a")
    b.write_bytes(b"b")
    monkeypatch.setattr(extract.shutil, "which", lambda _: "/usr/bin/osmium")
    monkeypatch.setattr(extract.subprocess, "run", lambda *a, **k: pytest.fail("osmium was run"))
    monkeypatch.setattr(extract, "snapshot", lambda p: {"a.osm.pbf": "2026-11-29T21:21:19Z", "b.osm.pbf": "2026-12-03T23:00:51Z"}[p.name])
    with pytest.raises(RuntimeError, match=r"different days.*a\.osm\.pbf \(2026-11-29T21:21:19Z\)"):
        extract.merge_and_clip([a, b], [0, 0, 4, 4], tmp_path / "out.osm.pbf")
    assert not (tmp_path / "out.osm.pbf").exists()
