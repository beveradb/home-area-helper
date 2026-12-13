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
    def __init__(self, body):
        self.body = body
        self.status_code = 200 if body is not None else 404

    def json(self):
        return self.body


class _Session:
    def __init__(self, files):
        self.files = files

    def get(self, url, timeout=0):
        return _Resp(self.files.get(url.rsplit("/", 1)[1]))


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
    assert got == [{"region": "r1", "kind": "transit", "runner": "actions"},
                   {"region": "r2", "kind": "transit", "runner": "actions"}]


def test_a_failure_holds_a_region_a_week_then_lets_it_go():
    from hah.refresh import plan

    rows = [_f(id="r0")]
    assert plan(rows, TODAY, {"failed": {"r0": {"date": "2027-01-06"}}}) == []
    assert plan(rows, TODAY, {"failed": {"r0": {"date": "2027-01-05"}}})[0]["region"] == "r0"


def test_whole_rebuilds_go_to_aws():
    from hah.refresh import plan

    assert plan([_f(full_built="2026-09-01")], TODAY, {}) == [{"region": "lu", "kind": "full", "runner": "aws", "size": "small"}]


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
