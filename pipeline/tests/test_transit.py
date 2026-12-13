import datetime as dt
import json
import struct
import zipfile
from pathlib import Path

import numpy as np
import pytest

from hah import transit
from hah.sources import Source

TUESDAY = dt.date(2027, 2, 9)


def make_feed(path: Path, *, tz: str = "Europe/Amsterdam", extra: dict[str, str] | None = None) -> Path:
    files = {
        "agency.txt": f"agency_id,agency_name,agency_url,agency_timezone\nA,Test,https://x,{tz}\n",
        "stops.txt": "stop_id,stop_name,stop_lat,stop_lon\nS1,One,52.00,5.00\nS2,Two,52.01,5.01\nS3,Three,52.30,4.90\nS4,Four,52.02,5.02\n",
        "routes.txt": "route_id,agency_id,route_short_name,route_type\nRB,A,1,3\nRT,A,IC,2\nRX,A,taxi,1500\n",
        "trips.txt": "route_id,service_id,trip_id\nRB,WK,B1\nRT,WK,T1\nRB,SUN,B2\nRX,WK,X1\nRB,WK,F1\n",
        "calendar.txt": "service_id,monday,tuesday,wednesday,thursday,friday,saturday,sunday,start_date,end_date\n"
                        "WK,1,1,1,1,1,0,0,20270101,20271231\nSUN,0,0,0,0,0,0,1,20270101,20271231\n",
        "calendar_dates.txt": "service_id,date,exception_type\n",
        "stop_times.txt": (
            "trip_id,arrival_time,departure_time,stop_id,stop_sequence\n"
            # a bus with an untimed middle stop, then one arriving after 09:00 (dropped)
            "B1,08:10:00,08:10:00,S1,1\nB1,,,S4,2\nB1,08:20:00,08:21:00,S2,3\nB1,09:05:00,09:05:00,S3,4\n"
            "T1,06:30:00,06:30:00,S3,1\nT1,07:10:00,07:12:00,S2,2\n"  # starts before the window
            "B2,08:00:00,08:00:00,S1,1\nB2,08:10:00,08:10:00,S2,2\n"  # Sundays only
            "X1,08:00:00,08:00:00,S1,1\nX1,08:10:00,08:10:00,S2,2\n"  # a taxi: not planned on
            "F1,00:00:00,00:00:00,S2,1\nF1,00:05:00,00:05:00,S4,2\n"  # a frequency pattern
        ),
        "frequencies.txt": "trip_id,start_time,end_time,headway_secs\nF1,08:30:00,08:50:00,600\n",
    }
    files.update(extra or {})
    with zipfile.ZipFile(path, "w") as z:
        for name, body in files.items():
            z.writestr(name, body)
    return path


def test_route_categories():
    assert transit.route_category(3) == transit.BUS
    assert transit.route_category(2) == transit.RAIL
    assert transit.route_category(109) == transit.RAIL
    assert transit.route_category(200) == transit.COACH
    assert transit.route_category(401) == transit.METRO
    assert transit.route_category(900) == transit.TRAM
    assert transit.route_category(1000) == transit.FERRY
    assert transit.route_category(715) is None
    assert transit.route_category(1500) is None


def test_read_feed_window_calendar_untimed_and_frequencies(tmp_path):
    f = transit.read_feed(make_feed(tmp_path / "f.zip"), TUESDAY, 7 * 3600, 9 * 3600, region_tz="Europe/Amsterdam")
    got = sorted(zip(f["trip"], f["dep_stop"], f["arr_stop"], f["dep"].tolist(), f["arr"].tolist(), strict=True))
    assert got == [
        # the untimed S4, halfway along: timed halfway between S1 (08:10) and S2 (08:20)
        ("B1", "S1", "S4", 8 * 3600 + 600, 8 * 3600 + 900),
        ("B1", "S4", "S2", 8 * 3600 + 900, 8 * 3600 + 1200),
        ("F1#30600#0", "S2", "S4", 8 * 3600 + 1800, 8 * 3600 + 2100),
        ("F1#30600#1", "S2", "S4", 8 * 3600 + 2400, 8 * 3600 + 2700),
    ]  # end_time (08:50) is exclusive, as GTFS says


def test_feed_in_another_timezone_is_shifted(tmp_path):
    # times written in UTC (FlixBus does this): Amsterdam is UTC+1 in February
    f = transit.read_feed(make_feed(tmp_path / "f.zip", tz="UTC"), TUESDAY, 7 * 3600, 9 * 3600, region_tz="Europe/Amsterdam")
    assert f["shift_s"] == 3600
    assert (f["dep"] >= 7 * 3600).all()
    assert (f["arr"] <= 9 * 3600).all()


def test_service_date_skips_holiday_weeks():
    # 2027-04-27 is King's Day (a Tuesday): that week is skipped
    d = transit.service_date(dt.date(2027, 4, 13), "NL")
    assert d.weekday() == 1 and d >= dt.date(2027, 4, 20)
    assert d != dt.date(2027, 4, 27)
    # Christmas weeks are skipped too
    d = transit.service_date(dt.date(2027, 12, 10), "NL")
    assert not (d.month == 12 and d.day >= 20) and not (d.month == 1 and d.day <= 6)


def test_service_date_prefers_dates_every_feed_covers():
    d = transit.service_date(dt.date(2027, 2, 1), "NL", ranges=[(dt.date(2027, 3, 1), dt.date(2027, 3, 31))])
    assert dt.date(2027, 3, 1) <= d <= dt.date(2027, 3, 31)


def test_write_transit_round_trip(tmp_path, monkeypatch):
    feed_zip = make_feed(tmp_path / "f.zip")
    monkeypatch.setattr(transit, "fetch", lambda src: feed_zip)
    feed = transit.Feed("t", Source(key="x", url="https://x", licence="CC0", attribution="Test"))
    monkeypatch.setattr(transit, "MIN_MODE_CONNECTIONS", 1)
    meta = transit.build_transit(tmp_path / "out", [feed], country="NL", region_tz="Europe/Amsterdam", date=TUESDAY)
    assert meta["connections"] == 4  # B1 by its untimed S4 (two), F1 twice
    assert meta["windowStartS"] == 7 * 3600
    assert set(meta["modes"]) == {"bus", "transit"}
    root = tmp_path / "out" / "transit"
    raw = (root / "stops.bin").read_bytes()
    magic, ver, n = struct.unpack_from("<4sB3xI", raw)
    assert magic == b"HAHS" and ver == 1 and n == meta["stops"]
    tiles = list((root / "local").rglob("*.bin"))
    total = 0
    for p in tiles:
        b = p.read_bytes()
        magic, ver, layer, z, _, x, y, m = struct.unpack_from("<4sBBBBIII", b)
        assert magic == b"HAHT" and layer == 0 and z == 10
        assert len(b) == 20 + m * (4 * 3 + 2 * 2 + 1)
        arr = np.frombuffer(b, "<u2", m, 20 + 12 * m + 2 * m)
        dep = np.frombuffer(b, "<u2", m, 20 + 12 * m)
        assert (np.diff(arr.astype(int)) <= 0).all()  # latest arrival first
        assert (dep <= arr).all()
        total += m
    assert total == 4
    assert not (root / "fast").exists()  # no rail inside the window


@pytest.mark.parametrize("bad", ["stops.txt"])
def test_missing_core_file_fails(tmp_path, bad):
    p = make_feed(tmp_path / "f.zip")
    q = tmp_path / "g.zip"
    with zipfile.ZipFile(p) as zin, zipfile.ZipFile(q, "w") as zout:
        for item in zin.infolist():
            if item.filename != bad:
                zout.writestr(item, zin.read(item.filename))
    with pytest.raises(RuntimeError, match=bad):
        transit.read_feed(q, TUESDAY, 0, 86400, region_tz="Europe/Amsterdam")


def test_coach_feed_and_untidy_times(tmp_path, monkeypatch):
    # Flix's trip ids carry a '#'
    times = ("trip_id,arrival_time,departure_time,stop_id,stop_sequence\n"
             "B#1,08:10:00,08:10:00,S1,1\nB#1,*,*,S4,2\nB#1,08:20:00,08:21:00,S2,3\n")
    trips = "route_id,service_id,trip_id\nRB,WK,B#1\n"
    feed_zip = make_feed(tmp_path / "f.zip", extra={"stop_times.txt": times, "trips.txt": trips, "frequencies.txt": ""})
    monkeypatch.setattr(transit, "fetch", lambda src: feed_zip)
    feed = transit.Feed("flix", Source(key="x", url="https://x", licence="ODbL", attribution="Flix"), coach=True)
    tt = transit.build_timetable([feed], TUESDAY, region_tz="Europe/Amsterdam")
    # a '*' time is untimed, not an error: timed between its neighbours (S1, S4, S2: two hops)
    assert len(tt.cat) == 2 and (tt.cat == transit.COACH).all()


def test_read_back_and_clip(tmp_path, monkeypatch):
    feed_zip = make_feed(tmp_path / "f.zip")
    monkeypatch.setattr(transit, "fetch", lambda src: feed_zip)
    feed = transit.Feed("t", Source(key="x", url="https://x", licence="CC0", attribution="Test"))
    transit.build_transit(tmp_path / "out", [feed], country="NL", region_tz="Europe/Amsterdam", date=TUESDAY)
    tt = transit.read_transit(tmp_path / "out")
    assert len(tt.cat) == 4 and tt.arrive_by_s == 9 * 3600
    assert sorted(tt.dep.tolist())[0] == 8 * 3600 + 600
    small = transit.clip_timetable(tt, (5.005, 52.005, 5.025, 52.025))  # S2 and S4 only
    # B1's S4 to S2, and F1's two runs from S2 to S4
    assert len(small.cat) == 3 and len(small.stop_lon) == 2 and small.n_trips == 3


def test_validate_checks_the_timetables(tmp_path, monkeypatch):
    from hah.manifest import MODES
    from hah.validate import Report, check_transit

    feed_zip = make_feed(tmp_path / "f.zip")
    monkeypatch.setattr(transit, "fetch", lambda src: feed_zip)
    monkeypatch.setattr(transit, "MIN_MODE_CONNECTIONS", 1)
    feed = transit.Feed("t", Source(key="x", url="https://x", licence="CC0", attribution="Test"))
    meta = transit.build_transit(tmp_path, [feed], country="NL", region_tz="Europe/Amsterdam", date=TUESDAY)
    modes = {k: dict(v) for k, v in MODES.items()}
    for k in ("bus", "transit"):
        modes[k]["enabled"] = True
    m = {"modes": modes, "transit": {"stops": "transit/stops.bin", "date": meta["date"], "trips": meta["trips"],
                                     "modes": meta["modes"], "layers": meta["layers"]}}
    r = Report(echo=False)
    check_transit(tmp_path, m, r, today=dt.date(2027, 1, 1))
    assert [x[0] for x in r.lines] == ["PASS"]
    r = Report(echo=False)
    check_transit(tmp_path, m, r, today=dt.date(2027, 4, 1))  # long past: rebuild
    assert [x[0] for x in r.lines] == ["WARN", "PASS"]
    r = Report(echo=False)
    # a recent Tuesday, chosen on purpose when no future one suits every feed: no warning
    check_transit(tmp_path, m, r, today=dt.date.fromisoformat(meta["date"]) + dt.timedelta(days=10))
    assert [x[0] for x in r.lines] == ["PASS"]
    modes["train"]["enabled"] = True  # offered, but no trains in the timetables
    r = Report(echo=False)
    check_transit(tmp_path, m, r, today=dt.date(2027, 1, 1))
    assert r.failed
    r = Report(echo=False)
    check_transit(tmp_path, {"modes": modes}, r)
    assert [x[0] for x in r.lines] == ["WARN"]


def test_feed_credits_stay_short():
    from hah.manifest import _feed_credits

    feeds = [{"name": f"Agency {i}", "url": f"https://files.mobilitydatabase.org/mdb-{i}/latest.zip", "licence": "not stated",
              "connections": 100 - i} for i in range(20)]
    feeds.append({"name": "Flix", "url": "https://flix", "licence": "ODbL 1.0", "connections": 3})
    feeds.append({"name": "Broken", "url": "https://b", "licence": "x", "connections": 0, "error": "no stops.txt"})
    credits = _feed_credits(feeds)
    assert [c["text"] for c in credits[:2]] == ["Timetables: Agency 0", "Timetables: Agency 1"]
    assert "Timetables: Flix" in [c["text"] for c in credits]
    assert credits[-1]["text"] == "Timetables: 12 more transit agencies' published GTFS, via the Mobility Database"
    assert len(credits) == 10
    two = _feed_credits(feeds[:2] + feeds[:1])  # BODS's regions share one name: one credit
    assert len(two) == 2


def test_frequency_bands_are_separate_vehicles(tmp_path):
    freq = "trip_id,start_time,end_time,headway_secs\nF1,07:00:00,08:00:00,1800\nF1,08:00:00,08:40:00,1200\n"
    f = transit.read_feed(make_feed(tmp_path / "f.zip", extra={"frequencies.txt": freq}), TUESDAY, 7 * 3600, 9 * 3600,
                          region_tz="Europe/Amsterdam")
    trips = sorted(t for t in f["trip"] if t.startswith("F1"))
    assert trips == ["F1#25200#0", "F1#25200#1", "F1#28800#0", "F1#28800#1"]  # 07:00, 07:30, 08:00, 08:20
    assert len(set(trips)) == 4


def test_stops_without_coordinates_are_dropped(tmp_path):
    stops = "stop_id,stop_name,stop_lat,stop_lon\nS1,One,52.00,5.00\nS2,Two,,5.01\nS3,Three,0,0\nS4,Four,52.02,5.02\n"
    f = transit.read_feed(make_feed(tmp_path / "f.zip", extra={"stops.txt": stops}), TUESDAY, 7 * 3600, 9 * 3600,
                          region_tz="Europe/Amsterdam")
    assert sorted(f["stop_id"]) == ["S1", "S4"]


def test_a_trips_simultaneous_hops_are_written_earlier_stop_first(tmp_path, monkeypatch):
    # B1 runs S1 -> S2 -> S4 with no time between (both hops 08:10 -> 08:10)
    times = ("trip_id,arrival_time,departure_time,stop_id,stop_sequence\n"
             "B1,08:10:00,08:10:00,S1,1\nB1,08:10:00,08:10:00,S2,2\nB1,08:10:00,08:10:00,S4,3\n")
    feed_zip = make_feed(tmp_path / "f.zip", extra={"stop_times.txt": times, "frequencies.txt": ""})
    monkeypatch.setattr(transit, "fetch", lambda src: feed_zip)
    feed = transit.Feed("t", Source(key="x", url="https://x", licence="CC0", attribution="Test"))
    transit.build_transit(tmp_path / "out", [feed], country="NL", region_tz="Europe/Amsterdam", date=TUESDAY)
    (tile,) = list((tmp_path / "out" / "transit" / "local").rglob("*.bin"))
    b = tile.read_bytes()
    m = 2
    dep_stops = np.frombuffer(b, "<u4", m, 20).tolist()
    tt = transit.read_transit(tmp_path / "out")
    lons = [round(tt.stop_lon[i], 2) for i in dep_stops]
    assert lons == [5.0, 5.01]  # S1's hop, then S2's: the engine scans S2's first


def test_no_pickup_and_no_drop_off_are_kept(tmp_path, monkeypatch):
    # a coach that only picks up at S1 and only sets down at S2
    times = ("trip_id,arrival_time,departure_time,stop_id,stop_sequence,pickup_type,drop_off_type\n"
             "B1,08:10:00,08:10:00,S1,1,0,1\nB1,08:20:00,08:20:00,S2,2,1,0\nB1,08:30:00,08:30:00,S4,3,1,1\n")
    feed_zip = make_feed(tmp_path / "f.zip", extra={"stop_times.txt": times, "frequencies.txt": ""})
    f = transit.read_feed(feed_zip, TUESDAY, 7 * 3600, 9 * 3600, region_tz="Europe/Amsterdam")
    by_dep = dict(zip(f["dep_stop"], f["flags"].tolist(), strict=True))
    assert by_dep == {"S1": 0, "S2": transit.NO_BOARD | transit.NO_ALIGHT}
    monkeypatch.setattr(transit, "fetch", lambda src: feed_zip)
    feed = transit.Feed("t", Source(key="x", url="https://x", licence="CC0", attribution="Test"))
    transit.build_transit(tmp_path / "out", [feed], country="NL", region_tz="Europe/Amsterdam", date=TUESDAY)
    tt = transit.read_transit(tmp_path / "out")
    assert sorted(tt.cat.tolist()) == [transit.BUS, transit.BUS]  # the flags don't change the category
    assert sorted(tt.flags.tolist()) == [0, transit.NO_BOARD | transit.NO_ALIGHT]


def test_a_route_without_a_type_is_dropped(tmp_path):
    routes = "route_id,agency_id,route_short_name,route_type\nRB,A,1,\nRT,A,IC,2\nRX,A,taxi,1500\n"
    f = transit.read_feed(make_feed(tmp_path / "f.zip", extra={"routes.txt": routes}), TUESDAY, 7 * 3600, 9 * 3600,
                          region_tz="Europe/Amsterdam")
    assert len(f["cat"]) == 0  # not read as a tram (route type 0)


def test_an_empty_timetable_reads_back(tmp_path):
    tt = transit.Timetable(date=TUESDAY, arrive_by_s=9 * 3600)
    transit.write_transit(tt, tmp_path)
    back = transit.read_transit(tmp_path)
    assert len(back.cat) == 0 and len(back.stop_lon) == 0


def test_a_stale_feed_is_read_on_the_same_weekday_inside_its_dates(tmp_path, monkeypatch):
    # Metro de Madrid's last file ended months before the service date; its timetable is a pattern
    feed_zip = make_feed(tmp_path / "f.zip")  # 2027 only
    monkeypatch.setattr(transit, "fetch", lambda src: feed_zip)
    late = dt.date(2028, 2, 8)  # a Tuesday after the feed's end
    src = Source(key="x", url="https://x", licence="x", attribution="Metro")
    assert len(transit.build_timetable([transit.Feed("m", src)], late, region_tz="Europe/Amsterdam").cat) == 0
    tt = transit.build_timetable([transit.Feed("m", src, same_weekday=True)], late, region_tz="Europe/Amsterdam")
    assert len(tt.cat) == 4 and tt.feeds[0]["readOn"] == "2027-12-28"
    assert transit.same_weekday_inside(dt.date(2026, 12, 15), dt.date(2026, 12, 8), dt.date(2026, 12, 14)) == dt.date(2026, 12, 8)
    assert transit.same_weekday_inside(dt.date(2026, 12, 1), dt.date(2026, 12, 8), dt.date(2026, 12, 14)) == dt.date(2026, 12, 8)
    assert transit.same_weekday_inside(dt.date(2026, 12, 10), dt.date(2026, 12, 8), dt.date(2026, 12, 14)) == dt.date(2026, 12, 10)


def test_a_feed_not_in_utf8_is_read(tmp_path):
    # Andalusia's consortia write stops.txt in Windows-1252 ("Estación" with a lone 0xF3)
    stops = "stop_id,stop_name,stop_lat,stop_lon\nS1,Estación,52.00,5.00\nS2,Two,52.01,5.01\nS3,Three,52.30,4.90\nS4,Four,52.02,5.02\n"
    path = tmp_path / "f.zip"
    make_feed(path)
    with zipfile.ZipFile(path) as z:
        files = {n: z.read(n) for n in z.namelist()}
    files["stops.txt"] = stops.encode("cp1252")
    with zipfile.ZipFile(path, "w") as z:
        for n, b in files.items():
            z.writestr(n, b)
    f = transit.read_feed(path, TUESDAY, 7 * 3600, 9 * 3600, region_tz="Europe/Amsterdam")
    assert "S1" in list(f["stop_id"]) and len(f["dep"]) == 4


def test_quotes_left_undoubled_inside_a_name(tmp_path):
    # Andalusia's consortia: `"Oasis " Viveros "",…` (DuckDB's sniffer gave up on the whole file)
    stops = ('stop_id,stop_name,stop_lat,stop_lon\nS1,"Oasis " Viveros "",52.00,5.00\nS2,"Polígono "La Rosa"",52.01,5.01\n'
             "S3,Three,52.30,4.90\nS4,Four,52.02,5.02\n")
    f = transit.read_feed(make_feed(tmp_path / "f.zip", extra={"stops.txt": stops}), TUESDAY, 7 * 3600, 9 * 3600, region_tz="Europe/Amsterdam")
    assert {"S1", "S2"} <= set(f["stop_id"]) and len(f["dep"]) == 4

def test_service_date_built_before_christmas_uses_a_recent_tuesday_the_feeds_still_cover():
    """Canada, built 2026-12-09: every Tuesday a week or more ahead was festive or past the end of
    most feeds (their winter timetables weren't out), and 2027-01-12 had no TTC, STM or TransLink.
    A recent ordinary Tuesday the feeds still cover is as real a timetable."""
    today = dt.date(2026, 12, 9)
    current = (dt.date(2026, 9, 1), dt.date(2027, 1, 3))  # most feeds: this autumn to early January
    ranges = [current] * 50 + [(dt.date(2026, 9, 1), dt.date(2027, 6, 30))] * 5
    d = transit.service_date(today, "CA", ranges=ranges)
    assert d.weekday() == 1 and current[0] <= d <= current[1]
    assert not (d.month == 12 and d.day >= 20)
    assert today - dt.timedelta(days=21) <= d <= today + dt.timedelta(days=7)


def test_service_date_still_looks_ahead_when_a_future_tuesday_suits_every_feed():
    d = transit.service_date(dt.date(2027, 2, 1), "NL", ranges=[(dt.date(2027, 1, 1), dt.date(2027, 6, 30))])
    assert d >= dt.date(2027, 2, 8)  # at least a week ahead, as before


def test_each_feed_records_its_stops_in_the_region_whatever_runs_on_the_day(tmp_path, monkeypatch):
    """validate.check_transit_feeds weighs feeds by stops: a feed with no service on the day still
    says how big it is (TTC on 2027-01-12)."""
    monkeypatch.setattr(transit, "fetch", lambda src: make_feed(tmp_path / f"{src.key}.zip"))
    src = lambda k: Source(key=k, url="https://x", licence="x", attribution=k)  # noqa: E731
    saturday = TUESDAY + dt.timedelta(days=4)
    bbox = (4.95, 51.9, 5.1, 52.1)  # S1, S2, S4 inside; S3 outside
    tt = transit.build_timetable([transit.Feed("a", src("a"))], saturday, region_tz="Europe/Amsterdam", bbox=bbox)
    assert tt.feeds[0]["connections"] == 0 and tt.feeds[0]["stops"] == 3
    tt = transit.build_timetable([transit.Feed("a", src("a"))], TUESDAY, region_tz="Europe/Amsterdam")
    assert tt.feeds[0]["connections"] > 0 and tt.feeds[0]["stops"] == 4


def test_the_transit_step_records_how_many_feeds_dates_hold_the_day(tmp_path, monkeypatch):
    monkeypatch.setattr(transit, "fetch", lambda src: make_feed(tmp_path / f"{src.key}.zip"))
    monkeypatch.setattr(transit, "service_date", lambda *a, **k: TUESDAY)
    feeds = [transit.Feed(k, Source(key=k, url="https://x", licence="x", attribution=k)) for k in ("a", "b")]
    meta = transit.build_transit(tmp_path / "out", feeds, country="NL", region_tz="Europe/Amsterdam")
    assert meta["dateCoverage"] == {"suits": 2, "of": 2}
    # a day given (HAH_TRANSIT_DATE) chose nothing: no coverage said
    meta = transit.build_transit(tmp_path / "out2", feeds, country="NL", region_tz="Europe/Amsterdam", date=TUESDAY)
    assert "dateCoverage" not in meta


def test_untimed_stops_are_timed_by_distance_and_the_ends_dropped(tmp_path):
    # S4 is 1 km along a 4 km run from S1 (08:00) to S2 (08:20): 08:05, not halfway. S3, untimed
    # after the trip's last time, has nothing to be timed between, and is dropped.
    times = ("trip_id,arrival_time,departure_time,stop_id,stop_sequence,shape_dist_traveled\n"
             "B1,08:00:00,08:00:00,S1,1,0\nB1,,,S4,2,1000\nB1,08:20:00,08:20:00,S2,3,4000\nB1,,,S3,4,6000\n")
    feed = make_feed(tmp_path / "f.zip", extra={"stop_times.txt": times, "trips.txt": "route_id,service_id,trip_id\nRB,WK,B1\n",
                                                 "frequencies.txt": ""})
    f = transit.read_feed(feed, TUESDAY, 7 * 3600, 9 * 3600, region_tz="Europe/Amsterdam")
    got = sorted(zip(f["dep_stop"], f["arr_stop"], f["dep"].tolist(), f["arr"].tolist(), strict=True))
    assert got == [("S1", "S4", 8 * 3600, 8 * 3600 + 300), ("S4", "S2", 8 * 3600 + 300, 8 * 3600 + 1200)]


def test_an_untimed_stop_uses_distance_only_when_its_timed_neighbours_both_have_one(tmp_path):
    # B, the timed stop before C, has no distance: C is timed by its place (halfway, 08:01:40...),
    # not by A's distance two stops back
    times = ("trip_id,arrival_time,departure_time,stop_id,stop_sequence,shape_dist_traveled\n"
             "B1,08:00:00,08:00:00,S1,1,0\nB1,08:01:40,08:01:40,S2,2,\nB1,,,S4,3,150\nB1,08:03:20,08:03:20,S3,4,200\n")
    feed = make_feed(tmp_path / "f.zip", extra={"stop_times.txt": times, "trips.txt": "route_id,service_id,trip_id\nRB,WK,B1\n",
                                                 "frequencies.txt": ""})
    f = transit.read_feed(feed, TUESDAY, 7 * 3600, 9 * 3600, region_tz="Europe/Amsterdam")
    at_s4 = [d for s, d in zip(f["dep_stop"], f["dep"].tolist(), strict=True) if s == "S4"]
    assert at_s4 == [8 * 3600 + 150]


def test_a_legacy_zone_name_is_read_whatever_the_system_holds(monkeypatch):
    real = transit.ZoneInfo

    def no_legacy(name):
        if name.startswith("US/"):
            raise KeyError(f"No time zone found with key {name}")
        return real(name)

    monkeypatch.setattr(transit, "ZoneInfo", no_legacy)
    assert str(transit._zone("US/Central")) == "America/Chicago"



def test_a_refreshable_feed_with_nothing_on_the_day_is_downloaded_again(tmp_path, monkeypatch):
    old = make_feed(tmp_path / "old.zip", extra={"calendar.txt": (
        "service_id,monday,tuesday,wednesday,thursday,friday,saturday,sunday,start_date,end_date\n"
        "WK,1,1,1,1,1,0,0,20260101,20260131\n")})
    new = make_feed(tmp_path / "new.zip")
    asked = []

    def fake_fetch(src, *, refresh=False, max_age_days=None):
        asked.append(refresh)
        return new if refresh else old

    monkeypatch.setattr(transit, "fetch", fake_fetch)
    src = Source(key="x", url="https://x", licence="", attribution="T")
    monkeypatch.setattr(transit, "_refetched", set())
    tt = transit.build_timetable([transit.Feed("t", src, max_age_days=7)], TUESDAY, region_tz="Europe/Amsterdam")
    assert asked == [False, True] and len(tt.cat) == 4
    # once a run
    asked.clear()
    transit.build_timetable([transit.Feed("t", src, max_age_days=7)], TUESDAY, region_tz="Europe/Amsterdam")
    assert asked == [False]
    # a feed read as cached is left as it is
    asked.clear()
    tt = transit.build_timetable([transit.Feed("t", src)], TUESDAY, region_tz="Europe/Amsterdam")
    assert asked == [False] and len(tt.cat) == 0


def test_a_feed_that_covers_the_day_but_runs_nothing_that_morning_isnt_downloaded_again(tmp_path, monkeypatch):
    # (a weekend service: its dates hold the Tuesday, it just runs nothing then)
    weekend = make_feed(tmp_path / "w.zip", extra={"calendar.txt": (
        "service_id,monday,tuesday,wednesday,thursday,friday,saturday,sunday,start_date,end_date\n"
        "WK,0,0,0,0,0,1,1,20270101,20271231\n")})
    asked = []
    monkeypatch.setattr(transit, "_refetched", set())
    monkeypatch.setattr(transit, "fetch", lambda src, *, refresh=False, max_age_days=None: asked.append(refresh) or weekend)
    src = Source(key="w", url="https://w", licence="", attribution="W")
    transit.build_timetable([transit.Feed("w", src, max_age_days=7)], TUESDAY, region_tz="Europe/Amsterdam")
    assert asked == [False]


def test_a_feed_read_by_its_calendar_dates_skips_days_only_calendar_dates_adds(tmp_path):
    # buses in calendar.txt to 2027-01-31; a tram's days in calendar_dates.txt to 2027-12-31: read
    # on a Tuesday inside the buses' dates
    feed = make_feed(tmp_path / "f.zip", extra={
        "calendar.txt": "service_id,monday,tuesday,wednesday,thursday,friday,saturday,sunday,start_date,end_date\n"
                        "WK,1,1,1,1,1,0,0,20270101,20270131\n",
        "calendar_dates.txt": "service_id,date,exception_type\nTRAM,20271228,1\n"})
    src = Source(key="z", url="https://z", licence="", attribution="Z")
    by_all = transit.Feed("z", src, same_weekday=True)
    by_calendar = transit.Feed("z", src, same_weekday=True, weekday_by_calendar=True)
    assert transit._weekday_range(by_all, feed) == (dt.date(2027, 1, 1), dt.date(2027, 12, 28))
    assert transit._weekday_range(by_calendar, feed) == (dt.date(2027, 1, 1), dt.date(2027, 1, 31))


def _feed(name, url, n, **kw):
    return {"id": name.lower().replace(" ", "-"), "name": name, "url": url, "licence": "not stated", "connections": n, **kw}


def test_folded_feeds_are_credited_to_where_they_came_from():
    from hah.manifest import _feed_credits

    big = [_feed(f"Big {i}", f"https://big{i}.example/gtfs.zip", 1000 - i) for i in range(8)]
    # France: every folded feed from transport.data.gouv.fr (its two hosts), none from the Mobility Database
    fr = big + [_feed(f"Réseau {i}", f"https://www.data.gouv.fr/api/1/datasets/r/{i}", 10) for i in range(3)]
    fr.append(_feed("Réseau T", "https://transport.data.gouv.fr/resources/1/download", 5))
    last = _feed_credits(fr)[-1]
    assert last == {"text": "Timetables: 4 more transit agencies' published GTFS, from transport.data.gouv.fr",
                    "url": "https://transport.data.gouv.fr"}
    # Mexico: Codeando México's hub
    mx = big + [_feed(f"Ciudad {i}", f"https://hdtp.codeandomexico.org/gtfs/{i}.zip", 10) for i in range(5)]
    assert _feed_credits(mx)[-1]["text"] == "Timetables: 5 more transit agencies' published GTFS, via Codeando México's transport data hub"
    # Chile: the publisher's own files, no hub
    cl = big + [_feed(f"City {i}", f"https://city{i}.example/gtfs.zip", 10) for i in range(3)]
    last = _feed_credits(cl)[-1]
    assert last == {"text": "Timetables: 3 more transit agencies' published GTFS, from their own sites"}
    # Poland: several hubs and own sites, the hubs first, the biggest first; never the Mobility Database
    pl = big + [_feed(f"M {i}", f"https://mkuran.pl/gtfs/m{i}.zip", 10) for i in range(3)]
    pl += [_feed("O 1", "https://data.odt.org.pl/gtfs/o.zip", 10), _feed("Own 1", "https://ztm.example.pl/gtfs.zip", 10)]
    last = _feed_credits(pl)[-1]
    assert last == {"text": "Timetables: 5 more transit agencies' published GTFS: 3 via mkuran.pl, 1 via ODT, 1 from their own sites",
                    "url": "https://mkuran.pl/gtfs/"}
    assert not any("Mobility Database" in c["text"] for c in _feed_credits(pl))
    # Brazil: the Mobility Database's mirror and a publisher's own file
    br = big + [_feed("Mirror", "https://files.mobilitydatabase.org/mdb-7/latest.zip", 10),
                _feed("Own", "https://www.example.com.br/gtfs.zip", 9)]
    assert _feed_credits(br)[-1]["text"] == ("Timetables: 2 more transit agencies' published GTFS: 1 via the Mobility Database, "
                                             "1 from their own sites")


def test_a_feed_the_region_already_credits_gets_no_second_line():
    from hah.manifest import _feed_credits

    feeds = [_feed("Samtrafiken, GTFS Sverige 2", "https://api.resrobot.se/gtfs/sweden.zip", 500) | {"id": "sverige"},
             _feed("FlixBus timetables (Flix)", "https://gtfs.gis.flix.tech/gtfs_generic_eu.zip", 5, licence="ODbL 1.0") | {"id": "flix-eu"}]
    assert [c["text"] for c in _feed_credits(feeds, {"sverige"})] == ["Timetables: FlixBus timetables (Flix)"]
    assert _feed_credits(feeds, {"sverige", "flix-eu"}) == []


@pytest.mark.parametrize("region", ["se", "fi", "dk", "isl", "be", "lu", "de", "ch", "ee", "hk", "sg", "es", "cz", "pt"])
def test_each_timetable_is_credited_once(region, tmp_path, monkeypatch):
    """Sweden, Finland, Denmark and Iceland credited their national feed twice until 2026-12-11:
    the region's own line and the feed's. The region's line now says which feeds it credits."""
    import importlib

    mod = importlib.import_module(f"hah.regions.{region}")
    if region == "sg":  # its feed is made from the OSM extract: no download in a test
        monkeypatch.setattr(mod.sg_transit, "build_network", lambda *a, **k: tmp_path / "network.zip")
        monkeypatch.setattr(mod.sg_transit, "train_feed", lambda *a, **k: None)
        monkeypatch.setattr(mod.COUNTRY, "osm_pbf", lambda *a, **k: tmp_path / "sg.osm.pbf", raising=False)
    own = {fid for a in mod.ATTRIBUTION for fid in a.get("feeds", ())}
    assert own, f"{region}: its own timetable line should say which feeds it credits"
    if region not in ("lu", "es", "cz", "pt"):  # (those read a catalogue or an API for their list)
        assert own <= {f.id for f in mod.COUNTRY.feeds()}
    feeds = [{"id": fid, "name": f"Feed {fid}", "url": f"https://{fid}.example/gtfs.zip", "licence": "", "connections": 100}
             for fid in sorted(own)]
    feeds.append({"id": "other", "name": "Another network", "url": "https://other.example/gtfs.zip", "licence": "", "connections": 5})
    (tmp_path / "roads").mkdir()
    (tmp_path / "basemap").mkdir()
    (tmp_path / "zones-meta.json").write_text(json.dumps({"layer": "zones", "minzoom": 8, "maxzoom": 12, "indicators": [],
                                                          "nations": {}, "decileNote": "n"}))
    (tmp_path / "roads/roads-meta.json").write_text(json.dumps({m: {"z": 10, "maxSpeedMs": 30.0} for m in ("walk", "cycle", "drive")}))
    (tmp_path / "basemap/basemap-meta.json").write_text(json.dumps(
        {"file": "basemap/x.pmtiles", "glyphs": "basemap/fonts/{fontstack}/{range}.pbf", "sprite": "basemap/sprites/v4", "maxzoom": 13}))
    (tmp_path / "transit-meta.json").write_text(json.dumps({"date": "2026-12-15", "windowStartS": 25200, "windowS": 7200, "trips": 1,
                                                            "layers": [], "modes": {"bus": [1]}, "feeds": feeds}))
    m = mod.build_manifest(tmp_path)
    assert all("feeds" not in a for a in m["attribution"])  # build-only: never published
    generated = [a["text"] for a in m["attribution"] if a.get("url", "").endswith(".example/gtfs.zip")]
    assert generated == ["Timetables: Another network"]


def test_a_pin_far_in_the_past_stops_the_build(monkeypatch):
    """A pinned service day outlives its reason: an old feed still runs on it, so every later check
    passes. Over three weeks old, the build stops (docs/REFRESH.md)."""
    import datetime as dt

    import pytest

    from hah.transit import check_pinned_date

    check_pinned_date(dt.date(2026, 12, 15), dt.date(2027, 1, 5))  # 21 days: still fine
    with pytest.raises(SystemExit, match="pinned to 2026-12-15"):
        check_pinned_date(dt.date(2026, 12, 15), dt.date(2027, 1, 12))
    monkeypatch.setenv("HAH_ALLOW_OLD_TRANSIT_DATE", "1")
    check_pinned_date(dt.date(2026, 12, 15), dt.date(2027, 1, 12))
