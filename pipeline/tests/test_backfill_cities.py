"""scripts/backfill_cities.py: cities.json into versions already live, and nothing else."""

import gzip
import importlib.util
import json
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location("backfill_cities", Path(__file__).resolve().parents[1] / "scripts/backfill_cities.py")
bf = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bf)

MANIFEST = {"version": "v1", "zones": {"file": "zones.pmtiles", "maxzoom": 12, "indicators": [{"id": "overall", "label": "Hardship"}]},
            "walkability": {"file": "walkability.pmtiles", "maxzoom": 12}}


class Site:
    """The live site: files by path, and the uploads made to it."""

    def __init__(self, files):
        self.files = {"regions.json": {"regions": [{"id": "lu", "version": "v1", "path": "lu/v1"}, {"id": "gb", "version": "v1", "path": "gb/v1"}]}, **files}
        self.uploads = []
        self.replaced = []

    def get(self, path):
        f = self.files.get(path)
        return None if f is None else f if isinstance(f, bytes) else json.dumps(f).encode()

    def upload(self, folder, dest):
        self.uploads.append((dest, {p.name: p.read_bytes() for p in Path(folder).rglob("*") if p.is_file()}))

    def replace(self, folder, dest):
        assert [p.name for p in Path(folder).iterdir()] == ["cities.json"]
        self.replaced.append(dest)


def site(**extra):
    files = {}
    for r in ("lu", "gb"):
        files |= {f"{r}/v1/manifest.json": MANIFEST, f"{r}/v1/zones.pmtiles": b"Z", f"{r}/v1/walkability.pmtiles": b"W"}
    return Site({**files, **extra})


@pytest.fixture
def step(monkeypatch):
    """The cities step, recording what it was given."""
    seen = {}

    def build(mod, out):
        seen[out.name] = {p.name: p.read_bytes() for p in out.iterdir()}
        doc = {"version": 1, "towns": [{"id": "a", "name": "A", "people": 5000}]}
        (out / "cities.json").write_text(json.dumps(doc))
        return doc

    monkeypatch.setattr(bf, "build_step", build)
    return seen


def test_only_the_towns_go_up_gzipped(tmp_path, step):
    s = site()
    assert bf.backfill(["lu"], s, tmp_path, upload=True) == {"lu": "added: 1 towns"}
    (dest, files), = s.uploads
    assert dest == "lu/v1" and list(files) == ["cities.json"]
    assert json.loads(gzip.decompress(files["cities.json"]))["towns"][0]["id"] == "a"


def test_the_step_reads_the_live_versions_own_tiles(tmp_path, step):
    """Versions older than 2026-12-13 have no *-meta.json: what the step needs is in the manifest."""
    bf.backfill(["lu"], site(), tmp_path, upload=False)
    got = step["lu"]
    assert got["zones.pmtiles"] == b"Z" and got["walkability.pmtiles"] == b"W"
    assert json.loads(got["zones-meta.json"])["indicators"][0]["label"] == "Hardship"
    assert json.loads(got["walkability-meta.json"])["maxzoom"] == 12


def test_a_dry_run_uploads_nothing(tmp_path, step):
    s = site()
    assert bf.backfill(["lu"], s, tmp_path, upload=False) == {"lu": "would add lu/v1/cities.json: 1 towns"}
    assert s.uploads == []


def test_a_version_that_has_towns_is_left_alone(tmp_path, step):
    s = site(**{"lu/v1/cities.json": {"towns": []}})
    assert bf.backfill(["lu"], s, tmp_path, upload=True) == {"lu": "has towns already"}
    assert s.uploads == [] and step == {}


def test_a_region_published_again_meanwhile_is_skipped(tmp_path, step, monkeypatch):
    s = site()
    build = bf.build_step

    def slow(mod, out):
        s.files["regions.json"]["regions"][0] = {"id": "lu", "version": "v2", "path": "lu/v2"}
        return build(mod, out)

    monkeypatch.setattr(bf, "build_step", slow)
    assert "v2 is live now" in bf.backfill(["lu"], s, tmp_path, upload=True)["lu"]
    assert s.uploads == []


def test_one_regions_failure_does_not_stop_the_rest(tmp_path, step, monkeypatch):
    build = bf.build_step

    def broken(mod, out):
        if out.name == "lu":
            raise RuntimeError("no extract")
        return build(mod, out)

    monkeypatch.setattr(bf, "build_step", broken)
    s = site()
    assert bf.backfill(["lu", "gb"], s, tmp_path, upload=True) == {"lu": "FAILED: no extract", "gb": "added: 1 towns"}
    assert [d for d, _ in s.uploads] == ["gb/v1"]


def test_a_region_with_no_towns_is_a_failure_not_an_empty_file(tmp_path, monkeypatch):
    def empty(mod, out):
        (out / "cities.json").write_text('{"towns": []}')
        return {"towns": []}

    monkeypatch.setattr(bf, "build_step", empty)
    s = site()
    assert bf.backfill(["lu"], s, tmp_path, upload=True)["lu"].startswith("FAILED: no towns")
    assert s.uploads == []


def test_uploads_never_replace_a_published_file(monkeypatch, tmp_path):
    calls = []
    monkeypatch.setattr(bf, "rclone_env", dict)
    monkeypatch.setattr(bf.subprocess, "run", lambda cmd, **kw: calls.append(cmd))
    bf.Live().upload(tmp_path, "lu/v1")
    cmd, = calls
    assert cmd[:2] == ["rclone", "copy"] and "--ignore-existing" in cmd and cmd[3].endswith("/lu/v1")


def test_the_biggest_towns_are_listed_to_be_looked_at(tmp_path, monkeypatch, capsys):
    """Files that parse can still be wrong: Charleston once came out at 38,000 people."""
    def build(mod, out):
        doc = {"towns": [{"id": str(i), "name": f"T{i}", "people": i * 1000} for i in range(5, 20)]}
        (out / "cities.json").write_text(json.dumps(doc))
        return doc

    monkeypatch.setattr(bf, "build_step", build)
    bf.backfill(["lu"], site(), tmp_path, upload=False)
    assert "TOWNS lu: T19 19,000; T18 18,000;" in capsys.readouterr().out


def test_populations_are_compared_with_official_ones():
    """GeoNames' figures, by name and place: the median, and the worst each way for someone to look at."""
    t = lambda name, lon, people: {"name": name, "point": [lon, 50.0], "people": people}  # noqa: E731
    towns = [t("Ayton", 1.0, 50_000), t("Beeton", 2.0, 20_000), t("Ceeton", 3.0, 300_000), t("Nowhere", 4.0, 9_000), t("Ayton", 9.0, 7)]
    official = [["Ayton", 1.01, 50.0, 100_000, "LU", "1"], ["Beeton", 2.0, 50.01, 20_000, "LU", "1"], ["Ceeton", 3.0, 50.0, 100_000, "LU", "1"],
                ["Tiny", 4.0, 50.0, 15_500, "LU", "1"], ["Deeton", 5.0, 50.0, 90_000, "LU", "1"]]
    got = bf.compare(towns, official, [0, 49, 8, 51])
    assert (got["matched"], got["median"], got["within"]) == (3, 1.0, 1)
    assert got["low"][0] == "Ayton 0.50" and got["high"][0] == "Ceeton 3.00"
    assert got["absent"] == ["Deeton 90,000"]


def test_only_the_regions_own_places_are_compared():
    """The box round Luxembourg holds Trier; round South Carolina, Charlotte."""
    rows = [["Trier", 6.6, 49.7, 100_000, "DE", "08"], ["Luxembourg", 6.1, 49.6, 76_000, "LU", "LU"], ["Charlotte", -80.8, 35.2, 9, "US", "NC"],
            ["Columbia", -81.0, 34.0, 9, "US", "SC"], ["Derry", -7.3, 55.0, 9, "GB", "NIR"], ["Leeds", -1.5, 53.8, 9, "GB", "ENG"]]
    names = lambda r: [x[0] for x in bf.own(r, rows)]  # noqa: E731
    assert (names("lu"), names("us-sc"), names("gb"), names("nir")) == (["Luxembourg"], ["Columbia"], ["Leeds"], ["Derry"])


def test_one_replacement_needs_its_exact_key_named(tmp_path, step):
    old = {"lu/v1/cities.json": {"towns": []}, "gb/v1/cities.json": {"towns": []}}
    s = site(**old)
    got = bf.backfill(["lu", "gb"], s, tmp_path, upload=True, replace={"lu/v1/cities.json"})
    assert got == {"lu": "replaced: 1 towns", "gb": "has towns already"}
    assert s.replaced == ["lu/v1"] and s.uploads == []


def test_replacing_names_one_file_and_no_other(monkeypatch, tmp_path):
    calls = []
    monkeypatch.setattr(bf, "rclone_env", dict)
    monkeypatch.setattr(bf.subprocess, "run", lambda cmd, **kw: calls.append(cmd))
    bf.Live().replace(tmp_path, "lu/v1")
    cmd, = calls
    assert cmd[:2] == ["rclone", "copyto"] and cmd[2].endswith("/cities.json") and cmd[3].endswith("/lu/v1/cities.json")


def test_the_biggest_countries_go_last():
    assert bf.in_order(["ca", "at", "us-tx", "de", "fr"]) == ["at", "us-tx", "de", "fr", "ca"]


def test_a_missing_file_is_asked_for_past_the_cdns_memory(monkeypatch):
    """An edge keeps a 404 for minutes: a check made before the upload would hide the file after it."""
    urls = []

    class R:
        status_code = 404

    monkeypatch.setattr(bf.requests, "get", lambda url, **kw: urls.append(url) or R())
    assert bf.Live().get("lu/v1/cities.json") is None
    bf.Live().get("lu/v1/cities.json")
    assert urls[0].startswith("https://data.homearea.info/lu/v1/cities.json?") and urls[0] != urls[1]
