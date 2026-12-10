"""Agencies read from their own site when the catalogue's copy is stale, and the credit some
publishers' terms require (docs/handoff/2026-12-09-transit-gaps-handoff.md)."""

import datetime as dt

from hah import manifest, transit
from hah.regions import us_state
from hah.sources import Source
from tests.test_transit import make_feed

HEADER = ("id,data_type,location.country_code,redirect.id,status,provider,name,urls.latest,urls.direct_download,"
          "urls.license,location.bounding_box.minimum_latitude,location.bounding_box.maximum_latitude,"
          "location.bounding_box.minimum_longitude,location.bounding_box.maximum_longitude\n")


def test_a_region_meeting_an_agencys_box_reads_its_own_feed(tmp_path):
    cat = tmp_path / "feeds.csv"
    # MCTS's catalogue entry is inactive: dropped, as before
    cat.write_text(HEADER + "mdb-2127,gtfs,US,,inactive,MCTS,,https://mirror/x.zip,,,42.8,43.2,-88.1,-87.8\n")
    wisconsin = [-92.9, 42.5, -86.8, 47.1]
    ids = [f.id for f in us_state.us_feeds(wisconsin, catalogue=cat)]
    assert "mcts" in ids and "mdb-2127" not in ids
    mcts = next(f for f in us_state.us_feeds(wisconsin, catalogue=cat) if f.id == "mcts")
    assert mcts.source.url.startswith("https://kamino.mcts.org/") and "not sponsored" in mcts.credit
    # Illinois' ring reaches Milwaukee too; Maine's reaches none of them
    assert "mcts" in [f.id for f in us_state.us_feeds([-91.6, 36.9, -87.0, 42.9], catalogue=cat)]
    assert not {f.id for f in us_state.us_feeds([-71.1, 43.0, -66.9, 47.5], catalogue=cat)} & {p.id for p in us_state.PUBLISHER_FEEDS}


def test_a_feed_with_a_required_statement_carries_its_dates(tmp_path, monkeypatch):
    feed_zip = make_feed(tmp_path / "f.zip")
    monkeypatch.setattr(transit, "fetch", lambda src: feed_zip)
    monkeypatch.setattr(transit, "MIN_MODE_CONNECTIONS", 1)
    src = Source(key="x", url="https://x", licence="terms", attribution="Test Transit")
    tt = transit.build_timetable([transit.Feed("t", src, credit="Not sponsored by Test Transit.")],
                                 dt.date(2027, 1, 12), region_tz="Europe/Amsterdam")
    [f] = tt.feeds
    assert f["credit"] == "Not sponsored by Test Transit."
    assert f["validTo"] == "2027-12-31"
    assert dt.date.fromisoformat(f["updated"]) <= dt.date.today()


def test_its_credit_line_says_so_and_is_never_folded_away():
    def feed(name, n, **kw):
        return {"name": name, "url": f"https://{n}", "connections": n, "licence": "", **kw}

    feeds = [feed(f"Agency {i}", 1000 - i) for i in range(12)]
    feeds.append(feed("Milwaukee County Transit System", 1, credit="Not sponsored by MTS or MCTS.",
                      updated="2026-12-01", validTo="2027-03-06"))
    lines = [c["text"] for c in manifest._feed_credits(feeds)]
    assert "Timetables: Milwaukee County Transit System (updated 2026-12-01, valid to 2027-03-06). Not sponsored by MTS or MCTS." in lines
    assert lines[-1].startswith("Timetables: 4 more transit agencies")


def test_an_agencys_own_feed_replaces_its_stale_catalogue_entry(tmp_path):
    cat = tmp_path / "feeds.csv"
    cat.write_text(HEADER + "mdb-2261,gtfs,US,,active,Omaha Metro,,https://mirror/o.zip,,,41.14,41.35,-96.2,-95.8\n")
    feeds = {f.id: f for f in us_state.us_feeds([-104.1, 39.9, -95.3, 43.1], catalogue=cat)}  # Nebraska's box
    assert "mdb-2261" not in feeds and feeds["ometro"].same_weekday


def test_a_feed_made_from_another_file_is_never_downloaded_again(tmp_path, monkeypatch):
    # (EMT Madrid without frequencies is cached under the published file's URL: downloading that
    # would put the published file in its place)
    monkeypatch.setenv("HAH_CACHE", str(tmp_path))
    made = tmp_path / "transit/es/emt-made.zip"
    made.parent.mkdir(parents=True)
    made.write_bytes(b"PKmade")
    import os
    import time

    os.utime(made, (time.time() - 400 * 86400,) * 2)
    from hah import sources

    monkeypatch.setattr(sources.requests, "get", lambda *a, **k: (_ for _ in ()).throw(AssertionError("downloaded")))
    src = Source(key="transit/es/emt-made.zip", url="https://published/emt.zip", licence="", attribution="EMT")
    assert transit._path(transit.Feed("emt", src)) == made


def test_catalogue_and_publisher_feeds_are_refreshed(tmp_path):
    cat = tmp_path / "feeds.csv"
    cat.write_text(HEADER + "mdb-1,gtfs,US,,active,Some Transit,,https://mirror/1.zip,,,43.0,43.1,-88.0,-87.9\n")
    feeds = us_state.us_feeds([-92.9, 42.5, -86.8, 47.1], catalogue=cat)
    assert all(f.max_age_days == transit.FEED_MAX_AGE_DAYS for f in feeds)


def test_a_zip_without_dates_gives_no_updated_date(tmp_path, monkeypatch):
    import zipfile

    z = tmp_path / "f.zip"
    make_feed(z)
    rewritten = tmp_path / "g.zip"
    with zipfile.ZipFile(z) as a, zipfile.ZipFile(rewritten, "w") as b:
        for i in a.infolist():
            b.writestr(zipfile.ZipInfo(i.filename, (1980, 1, 1, 0, 0, 0)), a.read(i))
    monkeypatch.setattr(transit, "_last_modified", lambda url: dt.date(2026, 11, 6) if url == "https://mcts/x.zip" else None)
    got = transit._credit(transit.Feed("t", Source(key="x", url="u", licence="", attribution="T"), credit="S."), rewritten)
    assert got == {"credit": "S.", "validTo": "2027-12-31"}
    # (then the server's Last-Modified: MCTS's zip is dated 1980 throughout)
    got = transit._credit(transit.Feed("t", Source(key="x", url="https://mcts/x.zip", licence="", attribution="T"), credit="S."), rewritten)
    assert got == {"credit": "S.", "updated": "2026-11-06", "validTo": "2027-12-31"}
    line = manifest._feed_text({"name": "T", "credit": "S.", "validTo": "2027-12-31"})
    assert line == "Timetables: T (valid to 2027-12-31). S."
