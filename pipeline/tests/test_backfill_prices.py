"""scripts/backfill_prices.py: prices.json beside a live version's towns.json, and nothing else."""

import gzip
import importlib.util
import json
from pathlib import Path

spec = importlib.util.spec_from_file_location("backfill_prices", Path(__file__).resolve().parents[1] / "scripts/backfill_prices.py")
bp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bp)

SQUARE = [[[0, 52], [0.1, 52], [0.1, 52.1], [0, 52.1], [0, 52]]]
TOWNS = {"criteria": [{"id": "price"}], "towns": [{"id": "a", "outline": SQUARE}, {"id": "b", "outline": [[[1, 52], [1.1, 52], [1.1, 52.1], [1, 52]]]}]}


class Site:
    def __init__(self, files):
        self.files = {"regions.json": {"regions": [{"id": "gb", "version": "v1", "path": "gb/v1"}]}, **files}
        self.uploads = []

    def get(self, path):
        f = self.files.get(path)
        return None if f is None else json.dumps(f).encode()

    def upload(self, folder, dest):
        self.uploads.append((dest, {p.name: p.read_bytes() for p in Path(folder).rglob("*") if p.is_file()}))


def side(seen):
    from hah.cities.build import Side

    def values(towns):
        seen.extend(towns)
        return [{"flat": 150_000}, {}]

    return Side("prices.json", {"of": "price", "types": [{"id": "flat"}]}, values)


def test_the_live_versions_towns_get_their_prices_by_type(tmp_path):
    seen = []
    s = Site({"gb/v1/towns.json": TOWNS})
    assert bp.one(s, side(seen), tmp_path, upload=True) == "added: 1 of 2 towns"
    # the towns are the live file's own, with their outlines
    assert [t.id for t in seen] == ["a", "b"]
    assert seen[0].outline.contains(__import__("shapely").Point(0.05, 52.05))
    dest, files = s.uploads[0]
    assert dest == "gb/v1"
    doc = json.loads(gzip.decompress(files["prices.json"]))
    assert doc["towns"] == {"a": {"flat": 150_000}} and doc["of"] == "price"


def test_nothing_is_sent_where_the_file_is_there_or_without_upload(tmp_path):
    there = Site({"gb/v1/towns.json": TOWNS, "gb/v1/prices.json": {}})
    assert bp.one(there, side([]), tmp_path, upload=True) == "skipped: gb/v1 has prices.json"
    dry = Site({"gb/v1/towns.json": TOWNS})
    assert bp.one(dry, side([]), tmp_path, upload=False).startswith("would add gb/v1/prices.json")
    assert not there.uploads and not dry.uploads


def test_no_upload_while_the_nightly_refresh_may_run():
    """03:15 to 06:30 UTC, by the clock itself: a misread time sent a file at 04:24 (2026-12-19)."""
    import datetime as dt

    import pytest

    at = lambda h, m: dt.datetime(2026, 12, 19, h, m, tzinfo=dt.UTC)
    for h, m in [(3, 15), (4, 24), (6, 29)]:
        with pytest.raises(SystemExit, match="03:15"):
            bp.Live(now=lambda h=h, m=m: at(h, m)).upload(Path("."), "gb/v1")
    calls = []
    for h, m, force in [(3, 14, False), (6, 30, False), (4, 24, True)]:
        live = bp.Live(now=lambda h=h, m=m: at(h, m), force_window=force)
        live._copy = lambda folder, dest: calls.append(dest)
        live.upload(Path("."), "gb/v1")
    assert calls == ["gb/v1"] * 3
