"""hah refresh: what each live region's data age is, and what is due."""

import datetime as dt

from hah.refresh import Freshness, due, region_freshness

TODAY = dt.date(2027, 1, 12)


def _f(**kw) -> Freshness:
    base = dict(id="lu", version="2026-12-09", built="2026-12-09", transit_date="2027-01-12", transit_built="2026-12-09",
                transit_oldest_feed=None, osm_fetched=None, full_built="2026-12-09")
    return Freshness(**{**base, **kw})


def test_nothing_due_when_recent():
    assert due(_f(transit_built="2027-01-01", full_built="2026-12-20"), TODAY) is None


def test_timetables_due_after_a_month():
    assert due(_f(transit_built="2026-12-09"), TODAY) == "transit"


def test_a_version_without_its_metadata_is_rebuilt_whole():
    assert due(_f(transit_built="2026-12-09", restorable=False), TODAY) == "full"


def test_whole_rebuild_due_after_a_quarter_and_covers_timetables():
    assert due(_f(full_built="2026-10-01", transit_built="2026-10-01"), TODAY) == "full"


def test_region_without_timetables_never_needs_a_transit_refresh():
    assert due(_f(transit_date=None, transit_built=None), TODAY) is None


class _Resp:
    def __init__(self, body, status=None):
        self.body = body
        self.status_code = status or (200 if body is not None else 404)

    def json(self):
        return self.body


class _Session:
    def __init__(self, files):
        self.files = files

    def get(self, url, timeout=0):
        name = url.rsplit("/", 1)[1]
        if self.files.get(name) == "500":
            return _Resp(None, 500)
        return _Resp(self.files.get(name))


def test_freshness_reads_sources_json():
    files = {
        "manifest.json": {"builtAt": "2027-01-05T10:00:00+00:00", "transit": {"date": "2027-01-12"}},
        "zones-meta.json": {},
        "sources.json": {"steps": {
            "roads": {"built": "2027-01-05T09:00:00+00:00",
                      "sources": {"osm/luxembourg-latest.osm.pbf": {"fetched": "2027-01-05T08:00:00+00:00"}}},
            "transit": {"built": "2027-01-05T09:30:00+00:00",
                        "sources": {"transit/lu/a.zip": {"fetched": "2027-01-04T00:00:00+00:00"},
                                    "transit/lu/b.zip": {"fetched": "2027-01-05T00:00:00+00:00"}}}}},
    }
    f = region_freshness({"id": "lu", "version": "2027-01-05", "path": "lu/2027-01-05"}, _Session(files))
    assert (f.full_built, f.transit_built, f.transit_oldest_feed, f.osm_fetched) == (
        "2027-01-05", "2027-01-05", "2027-01-04", "2027-01-05")


def test_freshness_falls_back_to_built_at_for_old_versions():
    files = {"manifest.json": {"builtAt": "2026-12-09T10:00:00+00:00", "transit": {"date": "2027-01-12"}}}
    f = region_freshness({"id": "lu", "version": "2026-12-09", "path": "lu/2026-12-09"}, _Session(files))
    assert (f.full_built, f.transit_built, f.osm_fetched, f.restorable) == ("2026-12-09", "2026-12-09", None, False)


def test_plan_takes_the_oldest_first_within_the_daily_limit_and_holds_failures():
    from hah.refresh import plan

    rows = [_f(id=f"r{i}", transit_built=f"2026-12-{10 + i:02d}") for i in range(5)]
    state = {"failed": {"r0": {"date": "2027-01-10"}}}
    got = plan(rows, TODAY, state, limit={"transit": 2, "full": 1})
    assert [(g["region"], g["kind"], g["runner"]) for g in got] == [("r1", "transit", "actions"), ("r2", "transit", "actions")]


def test_a_failure_holds_a_region_a_week_then_lets_it_go():
    from hah.refresh import plan

    rows = [_f(id="r0")]
    assert plan(rows, TODAY, {"failed": {"r0": {"date": "2027-01-06"}}}) == []
    assert plan(rows, TODAY, {"failed": {"r0": {"date": "2027-01-05"}}})[0]["region"] == "r0"


def test_whole_rebuilds_go_to_aws():
    from hah.refresh import plan

    assert plan([_f(full_built="2026-09-01")], TODAY, {}) == [{"region": "lu", "kind": "full", "live": "2026-12-09", "runner": "aws", "size": "small"}]


def test_a_run_by_hand_takes_named_regions_whatever_is_due():
    from hah.refresh import plan

    rows = [_f(transit_built="2027-01-11", full_built="2027-01-11")]
    assert plan(rows, TODAY, {"failed": {"lu": {"date": "2027-01-11"}}}, only=["lu"], kind="full")[0]["kind"] == "full"
    assert plan(rows, TODAY, {}, only=["lu"])[0]["kind"] == "transit"
    assert plan([_f(transit_built="2027-01-11", full_built="2027-01-11", restorable=False)], TODAY, {}, only=["lu"])[0]["kind"] == "full"


def test_record_keeps_failures_and_clears_successes():
    from hah.refresh import record

    state = {"failed": {"a": {"date": "2027-01-01"}, "b": {"date": "2027-01-01"}}}
    got = record([{"region": "a", "ok": True}, {"region": "c", "kind": "transit", "ok": False, "detail": "FAIL transit"}],
                 state, TODAY)
    assert set(got["failed"]) == {"b", "c"} and got["failed"]["c"]["date"] == "2027-01-12"


def test_an_unreadable_file_skips_the_region_rather_than_planning_a_rebuild():
    files = {"manifest.json": {"builtAt": "2026-12-09T10:00:00+00:00", "transit": {"date": "2027-01-12"}},
             "zones-meta.json": "500"}
    f = region_freshness({"id": "lu", "version": "2026-12-09", "path": "lu/2026-12-09"}, _Session(files))
    assert f.error and due(f, TODAY) is None


def test_a_hand_run_names_each_region_once():
    from hah.refresh import plan

    assert len(plan([_f()], TODAY, {}, only=["lu", "lu"])) == 1


def test_a_timetable_rebuild_of_an_old_version_keeps_its_whole_build_date(tmp_path):
    """Restoring a version without sources.json notes its builtAt for every step: after the
    transit and manifest steps run again, the whole build still dates from the old version, so
    the quarterly whole refresh comes due (review, 2026-12-13)."""
    import json

    from hah.cli import record_sources
    from hah.refresh import keep_build_dates

    (tmp_path / "manifest.json").write_text(json.dumps({"builtAt": "2026-12-09T10:00:00+00:00"}))
    keep_build_dates(tmp_path)
    record_sources(tmp_path, "transit", {})
    record_sources(tmp_path, "manifest", {})
    files = {"manifest.json": {"builtAt": "2027-01-12T10:00:00+00:00", "transit": {"date": "2027-01-19"}},
             "sources.json": json.loads((tmp_path / "sources.json").read_text()), "zones-meta.json": {}}
    f = region_freshness({"id": "lu", "version": "2027-01-12", "path": "lu/2027-01-12"}, _Session(files))
    assert f.full_built == "2026-12-09" and f.transit_built != "2026-12-09"
    assert due(f, dt.date(2027, 3, 10)) == "full"


def test_failure_details_lose_credentials():
    from hah.refresh import scrub

    assert scrub("HTTP 403 for https://x/api?api_key=abc123&q=1 token=zz") == "HTTP 403 for https://x/api?api_key=…&q=1 token=…"


def test_a_refresh_that_kept_old_towns_says_so():
    import importlib.util
    from pathlib import Path

    f = Path(__file__).resolve().parents[2] / ".github/scripts/refresh_result.py"
    spec = importlib.util.spec_from_file_location("refresh_result", f)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    log = "x\n2026-12-16 1 ERROR DEGRADED cities: the grids didn't answer; kept the live version's\nlive: br -> br/2027-01-06\n"
    r = mod.result("br", "full", 0, log)
    assert r["ok"] and r["version"] == "2027-01-06"
    assert r["degraded"] == "cities: the grids didn't answer; kept the live version's"
    assert mod.result("br", "full", 0, "live: br -> br/1")["degraded"] == ""
