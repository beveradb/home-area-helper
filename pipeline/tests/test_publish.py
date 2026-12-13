import gzip
import json

from hah.publish import stage
from hah.serve import write_local_index


def test_stage_splits_compressed_and_raw(tmp_path):
    region = tmp_path / "out" / "gb"
    (region / "roads/walk/12/1").mkdir(parents=True)
    (region / "roads/walk/12/1/2.bin").write_bytes(b"HAHR" + b"\0" * 100)
    (region / "manifest.json").write_text(json.dumps({"id": "gb"}))
    (region / "zones-meta.json").write_text("{}")  # published: a refresh restores from it
    (region / "roads/graph.npz").write_bytes(b"x")  # build-only: not published
    big = tmp_path / "big.pmtiles"
    big.write_bytes(b"PMTiles" + b"\1" * 50)
    (region / "basemap").mkdir()
    (region / "basemap/gb.pmtiles").symlink_to(big)
    staging = tmp_path / "stage"
    staging.mkdir()
    assert stage(region, staging) == (3, 1)
    assert gzip.decompress((staging / "gz/roads/walk/12/1/2.bin").read_bytes()).startswith(b"HAHR")
    assert (staging / "raw/basemap/gb.pmtiles").read_bytes().startswith(b"PMTiles")
    assert (staging / "gz/zones-meta.json").exists()
    assert not (staging / "raw/roads/graph.npz").exists()


def test_local_index(tmp_path):
    (tmp_path / "gb").mkdir()
    (tmp_path / "gb/manifest.json").write_text(json.dumps({"id": "gb", "name": "Great Britain", "version": "dev", "bbox": [0, 0, 1, 1]}))
    (tmp_path / "empty").mkdir()
    idx = write_local_index(tmp_path)
    assert idx == {"regions": [{"id": "gb", "name": "Great Britain", "version": "dev", "path": "gb", "bbox": [0, 0, 1, 1]}]}


def test_local_index_carries_a_regions_area(tmp_path):
    ring = [[0, 0], [1, 0], [1, 1], [0, 0]]
    for name, extra in (("gb", {}), ("us-nc", {"area": ring})):
        (tmp_path / name).mkdir()
        (tmp_path / name / "manifest.json").write_text(json.dumps({"id": name, "name": name, "version": "dev", "bbox": [0, 0, 1, 1], **extra}))
    idx = write_local_index(tmp_path)
    assert idx["regions"] == [{"id": "gb", "name": "gb", "version": "dev", "path": "gb", "bbox": [0, 0, 1, 1]},
                              {"id": "us-nc", "name": "us-nc", "version": "dev", "path": "us-nc", "bbox": [0, 0, 1, 1], "area": ring}]


import subprocess
import types

import pytest

from hah import plausible
from hah import publish as pub

REAL_PLAUSIBLE_BUILD = plausible.plausible_build


class FakeR2:
    """Stands in for `rclone` against an in-memory bucket."""

    def __init__(self, objects=None, fail_cat=False):
        self.objects = dict(objects or {})
        self.fail_cat = fail_cat
        self.copies = []
        self.before_put = None  # a callable run just before a put lands: another publisher
        self.plausible = []  # (region, accepted) per `hah plausible` run

    # regions.json goes through R2's S3 API (conditional writes), the rest through rclone
    @staticmethod
    def _err(code):
        e = Exception(code)
        e.response = {"Error": {"Code": code}}
        return e

    def _etag(self, key):
        import hashlib

        return '"%s"' % hashlib.md5(self.objects[key].encode()).hexdigest()

    def get_object(self, Bucket, Key):
        if self.fail_cat:
            raise self._err("InternalError")
        if Key not in self.objects:
            raise self._err("NoSuchKey")
        return {"Body": types.SimpleNamespace(read=lambda: self.objects[Key].encode()), "ETag": self._etag(Key)}

    def put_object(self, Bucket, Key, Body, IfMatch=None, IfNoneMatch=None, **kw):
        if self.before_put:
            hook, self.before_put = self.before_put, None
            hook()
        if IfNoneMatch == "*" and Key in self.objects:
            raise self._err("PreconditionFailed")
        if IfMatch and (Key not in self.objects or self._etag(Key) != IfMatch):
            raise self._err("PreconditionFailed")
        self.objects[Key] = Body.decode()
        return {"ETag": self._etag(Key)}

    def run(self, cmd, capture_output=False, text=False, env=None, check=False):
        op = cmd[1]
        ok = types.SimpleNamespace(returncode=0, stdout="", stderr="")
        if op == "cat":
            key = cmd[2].split(":", 1)[1].split("/", 1)[1]
            if self.fail_cat or key not in self.objects:
                return types.SimpleNamespace(returncode=1, stdout="", stderr="boom" if self.fail_cat else "not found")
            ok.stdout = self.objects[key]
            return ok
        if op == "lsf":
            target = next(a for a in cmd if a.startswith("hahr2:"))
            prefix = target.split(":", 1)[1].split("/", 1)[1]
            names = [k[len(prefix):] for k in self.objects if k.startswith(prefix)]
            if "--include" in cmd:
                names = [n for n in names if n == cmd[cmd.index("--include") + 1]]
            ok.stdout = "\n".join(sorted({n.split("/")[0] + ("/" if "/" in n else "") for n in names}))
            return ok
        if op == "copyto":
            self.objects[cmd[3].split(":", 1)[1].split("/", 1)[1]] = open(cmd[2]).read()
            return ok
        if op == "copy":
            self.copies.append(cmd[3])
            return ok
        if op == "purge":
            prefix = cmd[2].split(":", 1)[1].split("/", 1)[1] + "/"
            self.objects = {k: v for k, v in self.objects.items() if not k.startswith(prefix)}
            return ok
        raise AssertionError(cmd)


@pytest.fixture
def r2(monkeypatch):
    fake = FakeR2()
    monkeypatch.setattr(pub.subprocess, "run", fake.run)
    monkeypatch.setattr(pub, "rclone_env", lambda: {})
    monkeypatch.setattr(pub, "_s3", lambda env: fake)
    monkeypatch.setattr(pub.time, "sleep", lambda s: None)
    monkeypatch.setattr(pub, "purge", lambda urls: None)
    monkeypatch.setattr(pub, "validate", lambda url, m: None)
    monkeypatch.setattr(pub, "validate_build", lambda out, region: None)  # tests/test_validate.py
    monkeypatch.setattr(plausible, "plausible_build", lambda out, region, accept=None: fake.plausible.append((region, accept)))
    monkeypatch.setattr(pub, "start_live_checks", lambda reason: None)
    return fake


def _built(tmp_path, version="2026-11-28"):
    region = tmp_path / "out" / "gb"
    region.mkdir(parents=True)
    (region / "manifest.json").write_text(json.dumps({"id": "gb", "name": "GB", "version": version, "bbox": [0, 0, 1, 1]}))
    return tmp_path / "out"


def test_read_index_missing_is_first_publish_but_errors_abort(r2):
    assert pub.read_index({}) == {"regions": []}
    r2.objects["regions.json"] = "<html>oops"
    with pytest.raises(pub.IndexReadError, match="not valid JSON"):
        pub.read_index({})
    r2.objects["regions.json"] = '{"regions": []}'
    r2.fail_cat = True
    with pytest.raises(pub.IndexReadError, match="could not read"):
        pub.read_index({})


def test_publish_flips_pointer_keeps_other_regions_and_records_previous(r2, tmp_path):
    r2.objects["regions.json"] = json.dumps({"regions": [
        {"id": "us-sc", "path": "us-sc/v1"}, {"id": "gb", "path": "gb/2026-10-01"}]})
    r2.objects["gb/2026-10-01/manifest.json"] = "{}"
    pub.publish(_built(tmp_path), "gb", None, prune=False)
    idx = json.loads(r2.objects["regions.json"])
    assert {r["id"] for r in idx["regions"]} == {"us-sc", "gb"}
    gb = next(r for r in idx["regions"] if r["id"] == "gb")
    assert gb["path"] == "gb/2026-11-28" and gb["previous"] == "gb/2026-10-01"
    assert r2.copies == ["hahr2:homearea-data/gb/2026-11-28"] * 2
    # republishing keeps the region's place in the list (the app falls back to the first one)
    assert [r["id"] for r in idx["regions"]] == ["us-sc", "gb"]


def test_a_republished_region_stays_first_and_a_new_one_goes_last(r2, tmp_path):
    r2.objects["regions.json"] = json.dumps({"regions": [{"id": "gb", "path": "gb/2026-10-01"}, {"id": "us-sc", "path": "us-sc/v1"}]})
    r2.objects["gb/2026-10-01/manifest.json"] = "{}"
    pub.publish(_built(tmp_path), "gb", None, prune=False)
    assert [r["id"] for r in json.loads(r2.objects["regions.json"])["regions"]] == ["gb", "us-sc"]


def test_publish_copies_the_area_into_the_index_when_the_manifest_has_one(r2, tmp_path):
    out = _built(tmp_path)
    pub.publish(out, "gb", None, prune=False)
    entry = json.loads(r2.objects["regions.json"])["regions"][0]
    assert set(entry) == {"id", "name", "version", "path", "bbox", "publishedAt"}  # no area: nothing new
    ring = [[0, 0], [1, 0], [1, 1], [0, 0]]
    m = json.loads((out / "gb/manifest.json").read_text())
    (out / "gb/manifest.json").write_text(json.dumps({**m, "version": "2026-12-04", "area": ring}))
    pub.publish(out, "gb", None, prune=False)
    entry = json.loads(r2.objects["regions.json"])["regions"][0]
    assert entry["area"] == ring and entry["bbox"] == [0, 0, 1, 1] and entry["previous"] == "gb/2026-11-28"
    assert list(entry)[:5] == ["id", "name", "version", "path", "bbox"]


def test_a_publish_elsewhere_during_the_switch_is_kept(r2, tmp_path):
    """A cloud builder and the Mac can't share a lock: the switch is a conditional write, and a
    lost race reads the list again instead of writing back a copy without the other region."""
    r2.objects["regions.json"] = json.dumps({"regions": [{"id": "us-sc", "path": "us-sc/v1"}]})

    def other_publisher():
        r2.objects["regions.json"] = json.dumps({"regions": [{"id": "us-sc", "path": "us-sc/v1"}, {"id": "ca", "path": "ca/v1"}]})

    r2.before_put = other_publisher
    pub.publish(_built(tmp_path), "gb", None, prune=False)
    assert [r["id"] for r in json.loads(r2.objects["regions.json"])["regions"]] == ["us-sc", "ca", "gb"]


def test_the_first_publish_wont_replace_a_list_made_meanwhile(r2, tmp_path):
    r2.before_put = lambda: r2.objects.__setitem__("regions.json", json.dumps({"regions": [{"id": "ca", "path": "ca/v1"}]}))
    pub.publish(_built(tmp_path), "gb", None, prune=False)
    assert [r["id"] for r in json.loads(r2.objects["regions.json"])["regions"]] == ["ca", "gb"]


def test_publish_refuses_to_overwrite_a_published_version(r2, tmp_path):
    r2.objects["gb/2026-11-28/manifest.json"] = "{}"
    with pytest.raises(SystemExit, match="already published"):
        pub.publish(_built(tmp_path), "gb", None, prune=False)
    assert r2.copies == []


def test_publish_aborts_before_upload_when_index_unreadable(r2, tmp_path):
    r2.objects["regions.json"] = "{}"
    with pytest.raises(pub.IndexReadError):
        pub.publish(_built(tmp_path), "gb", None)
    assert r2.copies == []


def test_rollback_swaps_and_checks_previous_exists(r2):
    r2.objects["regions.json"] = json.dumps({"regions": [{"id": "gb", "path": "gb/b", "version": "b", "previous": "gb/a"}]})
    with pytest.raises(SystemExit, match="no longer exists"):
        pub.rollback("gb")
    r2.objects["gb/a/manifest.json"] = "{}"
    pub.rollback("gb")
    gb = json.loads(r2.objects["regions.json"])["regions"][0]
    assert (gb["path"], gb["previous"], gb["version"]) == ("gb/a", "gb/b", "a")


def test_prune_keeps_live_and_previous(r2):
    for v in ("a", "b", "c", "d", "e"):
        r2.objects[f"gb/{v}/manifest.json"] = "{}"
    pub.prune_versions("gb", {}, keep={"gb/e", "gb/a"})
    left = sorted({k.split("/")[1] for k in r2.objects})
    assert left == ["a", "d", "e"]  # newest two + the protected one


def test_stage_refuses_objects_too_big_for_the_edge(tmp_path, monkeypatch):
    region = tmp_path / "out" / "gb"
    region.mkdir(parents=True)
    (region / "big.pmtiles").write_bytes(b"x" * 10)
    monkeypatch.setattr(pub, "MAX_OBJECT_BYTES", 5)
    staging = tmp_path / "stage"
    staging.mkdir()
    with pytest.raises(SystemExit, match="aren't edge-cached"):
        stage(region, staging)


def test_start_live_checks_is_best_effort(monkeypatch):
    calls = []
    monkeypatch.setattr(pub.shutil, "which", lambda name: "/usr/bin/gh")
    monkeypatch.setattr(pub.subprocess, "run", lambda args, **kw: calls.append(args) or type("R", (), {"returncode": 1, "stderr": "no auth"})())
    pub.start_live_checks("published gb/x")  # a failure is logged, never raised
    assert calls and calls[0][:4] == ["gh", "workflow", "run", "live-checks.yml"] and "reason=published gb/x" in calls[0]
    monkeypatch.setattr(pub.shutil, "which", lambda name: None)
    pub.start_live_checks("x")  # no gh: nothing to do


def test_live_checks_start_after_a_publish_unless_asked_not_to(r2, tmp_path, monkeypatch):
    started = []
    monkeypatch.setattr(pub, "start_live_checks", lambda reason: started.append(reason))
    out = _built(tmp_path)
    pub.publish(out, "gb", None, prune=False)
    assert started == ["published gb/2026-11-28"]
    # a new region's checks are in the app's pull request, not on main yet: the deploy starts them
    pub.publish(out, "gb", "2026-11-28b", prune=False, live_checks=False)
    assert started == ["published gb/2026-11-28"]


def test_stage_copies_when_a_hard_link_is_refused(tmp_path, monkeypatch):
    """In a container the cache and the build are two mounts of one disk: same device, but
    os.link fails with EXDEV (a cloud builder's first publish, 2026-12-08)."""
    region = tmp_path / "out" / "lu"
    (region / "basemap").mkdir(parents=True)
    big = tmp_path / "cache.pmtiles"
    big.write_bytes(b"PMTiles" + b"\1" * 50)
    (region / "basemap/lu.pmtiles").symlink_to(big)

    def refuse(a, b):
        raise OSError(18, "Invalid cross-device link")

    monkeypatch.setattr(pub.os, "link", refuse)
    staging = tmp_path / "stage"
    staging.mkdir()
    assert stage(region, staging) == (0, 1)
    assert (staging / "raw/basemap/lu.pmtiles").read_bytes().startswith(b"PMTiles")


def test_retire_takes_a_region_out_and_keeps_its_files(r2):
    r2.objects["regions.json"] = json.dumps({"regions": [{"id": "ca-on", "path": "ca-on/b", "previous": "ca-on/a"},
                                                         {"id": "ca", "path": "ca/v1"}]})
    r2.objects["ca-on/b/manifest.json"] = "{}"
    pub.retire("ca-on")
    assert [r["id"] for r in json.loads(r2.objects["regions.json"])["regions"]] == ["ca"]
    assert "ca-on/b/manifest.json" in r2.objects  # a tab opened before keeps working
    with pytest.raises(SystemExit, match="not in regions.json"):
        pub.retire("ca-on")



def test_publish_runs_plausible_with_the_warnings_accepted(r2, tmp_path):
    pub.publish(_built(tmp_path), "gb", "2026-12-09", prune=False, accept=["measure-varies=GISD is one value per municipality"])
    assert r2.plausible == [("gb", ["measure-varies=GISD is one value per municipality"])]
    pub.publish(_built(tmp_path / "b"), "gb", "2026-12-10", prune=False, skip_plausible=True)
    assert len(r2.plausible) == 1


def test_a_build_that_isnt_plausible_is_not_published(r2, tmp_path, monkeypatch):
    monkeypatch.setattr(plausible, "plausible_build", REAL_PLAUSIBLE_BUILD)
    monkeypatch.setattr(plausible, "plausible", lambda out, region, accept=None: 1)
    with pytest.raises(SystemExit, match="not published"):
        pub.publish(_built(tmp_path), "gb", "2026-12-09", prune=False)
    assert not r2.copies  # nothing uploaded


def test_next_free_version():
    from hah.publish import next_free_version

    taken = {"2027-01-12", "2027-01-12b"}
    assert next_free_version("2027-01-12", taken.__contains__) == "2027-01-12c"
    assert next_free_version("2027-01-13", taken.__contains__) == "2027-01-13"


def test_a_refresh_wont_undo_a_publish_made_meanwhile():
    import pytest

    from hah.publish import LiveChanged, check_live

    index = {"regions": [{"id": "lu", "version": "2027-01-12"}]}
    check_live(index, "lu", "2027-01-12")
    with pytest.raises(LiveChanged, match="live is 2027-01-12, not 2026-12-09"):
        check_live(index, "lu", "2026-12-09")
