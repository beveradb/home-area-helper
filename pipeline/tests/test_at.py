"""The Austria adapter. No network and no GDAL: every source is stubbed (CI has none)."""

import csv
import io
import json
import os
import zipfile
from collections import Counter

import pytest

from hah.regions import at
from hah.regions.country import PostcodeFormat
from hah.roads.profiles import parse_maxspeed
from hah.zones import at as zones_at
from hah.zones import build as zones_build
from hah.zones.acs import HARDSHIP_LEVELS


@pytest.fixture
def cache(tmp_path, monkeypatch):
    c = tmp_path / "cache"
    monkeypatch.setenv("HAH_CACHE", str(c))
    return c


# ---- the region ---------------------------------------------------------------------------------
def test_region_config():
    r = at.REGION
    assert r["id"] == "at" and r["name"] == "Austria" and r["bbox"] == [9.29, 46.18, 17.42, 49.21] and r["units"] == "metric"
    inside = {"Wien Stephansplatz": (16.3726, 48.2087), "Graz": (15.4395, 47.0707), "Innsbruck": (11.3840, 47.2632),
              "Bregenz": (9.7471, 47.5031), "Hallstatt": (13.6493, 47.5622), "Salzburg": (13.0550, 47.8095),
              "Klagenfurt": (14.3122, 46.6247), "Eisenstadt": (16.5245, 47.8457), "Linz": (14.2858, 48.3069),
              "Gmünd": (14.9844, 48.7690), "Bratislava (over the border)": (17.1077, 48.1486)}
    for name, (lon, lat) in inside.items():
        assert at.COUNTRY.within(lon, lat), name
    for name, (lon, lat) in {"München": (11.58, 48.14), "Zürich": (8.54, 47.37), "Ljubljana": (14.51, 46.06),
                             "Brno": (16.61, 49.20), "Bolzano": (11.35, 46.50)}.items():
        assert not at.COUNTRY.within(lon, lat), name
    c = at.COUNTRY
    assert (c.profile, c.locale, c.timezone, c.holidays, c.language) == ("at", "en-GB", "Europe/Vienna", "AT", "at")
    assert c.admin_levels == (2, 4, 6, 8) and c.show_level == 4 and c.home == "Österreich"
    for name in ("Austria", "Österreich", "AT"):
        assert name in c.country_names
    assert isinstance(c.postcode, PostcodeFormat)
    assert c.postcode.manifest() == {"pattern": r"\d{4}", "shard": 2, "position": "before-town", "label": "Postcode"}
    assert c.osm[0].url == "https://download.geofabrik.de/europe/austria-latest.osm.pbf"
    assert c.basemap_outline[0] == "AUT"


def test_module_exposes_the_build_steps_and_loads_by_its_id():
    from hah.cli import STEPS, _region

    for step in STEPS:
        assert callable(getattr(at, f"build_{step}")), step
    assert _region("at") is at


def test_feeds_are_vienna_obb_and_flixbus():
    feeds = at.feeds()
    assert [f.id for f in feeds] == ["wienerlinien", "oebb", "flix-eu"]
    assert feeds[0].source.url == "https://www.wienerlinien.at/ogd_realtime/doku/ogd/gtfs/gtfs.zip"
    assert feeds[1].source.url.endswith(f"GTFS_Fahrplan_{at.OEBB_YEAR}.zip") and str(at.OEBB_YEAR) in feeds[1].source.key
    assert feeds[2].coach and not feeds[0].coach and not feeds[1].coach


def test_transit_is_read_on_the_pinned_day_unless_told_otherwise(monkeypatch, tmp_path):
    seen = []
    monkeypatch.setattr(at, "_build_transit", lambda out: seen.append(os.environ.get("HAH_TRANSIT_DATE")) or {})
    monkeypatch.setenv("HAH_TRANSIT_DATE", "unset")  # restored to what it was afterwards: build_transit sets it
    monkeypatch.delenv("HAH_TRANSIT_DATE", raising=False)
    at.build_transit(tmp_path)
    monkeypatch.setenv("HAH_TRANSIT_DATE", "2027-01-12")
    at.build_transit(tmp_path)
    assert seen == [at.TRANSIT_DATE, "2027-01-12"]
    import datetime as dt

    assert dt.date.fromisoformat(at.TRANSIT_DATE).weekday() < 5  # a weekday


def test_with_an_account_the_verbuende_files_are_read_on_a_day_of_their_year(cache, monkeypatch, tmp_path):
    monkeypatch.delenv("MOBILITAETSVERBUENDE_EMAIL", raising=False)
    assert at.mvo_account() is None and [f.id for f in at.feeds()][0] == "wienerlinien"
    monkeypatch.setenv("MOBILITAETSVERBUENDE_EMAIL", "someone@example.com")
    monkeypatch.setenv("MOBILITAETSVERBUENDE_PASSWORD", "pw")
    feeds = at.feeds()
    assert [f.id for f in feeds] == [f"mvo-{n}" for n in at.MVO_DATASETS.values()] + ["flix-eu"]
    assert feeds[0].source.url == f"{at.MVO_API}/data-sets/52/{at.MVO_YEAR}/file"

    class Resp:
        def __init__(self, status, body=b"", data=None):
            self.status_code, self.body, self.data = status, body, data

        def json(self):
            return self.data

        def iter_content(self, _n):
            yield self.body

    logins, asked = [], []
    post = lambda url, data: logins.append((url, data)) or Resp(200, data={"access_token": "tok"})  # noqa: E731
    get = lambda url, headers: asked.append((url, headers["Authorization"])) or Resp(200, b"PK\x03\x04zip")  # noqa: E731
    paths = at.mvo_download(("someone@example.com", "pw"), post=post, get=get)
    assert len(paths) == len(at.MVO_DATASETS) and all(p.read_bytes().startswith(b"PK") for p in paths)
    assert logins[0][1]["grant_type"] == "password" and logins[0][1]["client_id"] == "dbp-public-ui"
    assert {a for _, a in asked} == {"Bearer tok"}
    # a token lasts five minutes: a fresh one for each file
    assert len(logins) == len(at.MVO_DATASETS)
    # cached: no second login
    at.mvo_download(("someone@example.com", "pw"), post=lambda *_: pytest.fail("logged in with every file cached"), get=get)
    # a licence not yet accepted says so
    for p in paths:
        p.unlink()
    with pytest.raises(RuntimeError, match="accept the data licence"):
        at.mvo_download(("a", "b"), post=post, get=lambda url, headers: Resp(403))
    # the step reads them on a day of the platform's year
    seen = []
    monkeypatch.setattr(at, "mvo_download", lambda account: seen.append(account))
    monkeypatch.setattr(at, "_build_transit", lambda out: seen.append(os.environ.get("HAH_TRANSIT_DATE")) or {})
    monkeypatch.setenv("HAH_TRANSIT_DATE", "unset")
    monkeypatch.delenv("HAH_TRANSIT_DATE")
    at.build_transit(tmp_path)
    assert seen == [("someone@example.com", "pw"), at.MVO_TRANSIT_DATE]


def test_attribution_credits_every_source():
    text = " ".join(a["text"] for a in at.ATTRIBUTION)
    for word in ("OpenStreetMap", "Statistik Austria", "Österreichisches Adressregister", "Wiener Linien", "ÖBB", "FlixBus",
                 "Walkability"):
        assert word in text, word


def test_austrian_speed_limits():
    assert parse_maxspeed("AT:urban", "primary", "at") == 50
    assert parse_maxspeed("AT:rural", "secondary", "at") == 100
    assert parse_maxspeed("AT:motorway", "motorway", "at") == 130
    assert parse_maxspeed("AT:zone:30", "residential", "at") == 30


def test_homes_willhaben_on_the_map_and_nearest_first_links():
    assert at.LISTINGS == {"url": "https://listings.homearea.info", "channels": ["rent", "buy"], "source": "willhaben"}
    for link in at.HOME_LINKS:
        assert link["shape"] == "circle" and link["url"].startswith("https://www.willhaben.at/iad/immobilien/")
        assert "sort=2" in link["url"] and "lat={lat}" in link["url"] and "lon={lon}" in link["url"]


# ---- the measure ----------------------------------------------------------------------------------
GEMTAB = """﻿JAHR;GCD;GEM_NAME;BEV_ABSOLUT;BEV_UNTER15;BEV_UEBER65;AUSL_STAATSB;EWTQ_15BIS64;ALQ_15PLUS;EDU_15_SEK;EDU_15_TER;AUSPENDLER;PHH;HH_SIZE;FAMILIEN;UNT;AST;BESCH_AST
2023;90101;Wien-Innere Stadt;16000;10,0;20,0;30,0;64,0;5,0;40,0;47,0;1;1;1;1;1;1;1
2024;90101;Wien-Innere Stadt;16264;10,0;20,0;30,0;64,4;4,8;40,5;47,2;1;1;1;1;1;1;1
2024;91001;Wien-Favoriten;221973;10,0;20,0;30,0;62,8;16,9;48,0;15,0;1;1;1;1;1;1;1
2024;60101;Graz;300000;10,0;20,0;30,0;68,0;8,0;50,0;28,0;1;1;1;1;1;1;1
2024;10201;Rust;1896;10,0;20,0;30,0;74,9;3,2;61,4;7,6;1;1;1;1;1;1;1
2024;99999;Nowhere;0;;;;;;;;;;;;;;
"""


def test_reads_one_year_of_the_commune_table():
    values, names = zones_at.read_gemtab(csv.DictReader(io.StringIO(GEMTAB.lstrip("﻿")), delimiter=";"))
    assert names["90101"] == "Wien-Innere Stadt" and "99999" in names
    assert values["unemployment"]["90101"] == 4.8 and values["tertiary"]["91001"] == 15.0
    assert values["compulsory_only"]["10201"] == pytest.approx(100 - 61.4 - 7.6)
    assert "99999" not in values["unemployment"]  # no figures: no score
    with pytest.raises(RuntimeError):
        zones_at.read_gemtab([], year="2024")


def test_the_index_ranks_hardship_and_leaves_out_age_and_nationality():
    values, _ = zones_at.read_gemtab(csv.DictReader(io.StringIO(GEMTAB.lstrip("﻿")), delimiter=";"))
    ranked = zones_at.ranked(values)
    assert ranked["overall"]["90101"] > ranked["overall"]["91001"]  # the 1st district over Favoriten
    assert ranked["employment"]["10201"] > ranked["employment"]["91001"]
    assert set(zones_at.MEASURES) == {"unemployment", "tertiary", "compulsory_only"}


def _square(lon, lat, d=0.01):
    return {"type": "MultiPolygon", "coordinates": [[[[lon, lat], [lon + d, lat], [lon + d, lat + d], [lon, lat + d], [lon, lat]]]]}


def test_build_zones_joins_the_index_to_the_communes(cache, tmp_path, monkeypatch):
    src = tmp_path / "gemtab.csv"
    src.write_text(GEMTAB, encoding="utf-8")
    monkeypatch.setattr(zones_at, "fetch", lambda s, **_kw: src if s is zones_at.GEMTAB else pytest.fail(s.key))
    feats = [{"type": "Feature", "properties": {"g_id": code, "g_name": name}, "geometry": _square(lon, lat)}
             for code, name, lon, lat in [("90101", "Wien-Innere Stadt", 16.37, 48.21), ("91001", "Wien-Favoriten", 16.38, 48.16),
                                          ("60101", "Graz", 15.44, 47.07), ("10201", "Rust", 16.67, 47.8)]]
    monkeypatch.setattr(zones_at, "boundaries", lambda: iter(feats))
    written = []

    def fake_pmtiles(features, out):
        written.extend(features)
        return Counter(f["properties"]["nat"] for f in written)

    monkeypatch.setattr(zones_build, "write_pmtiles", fake_pmtiles)
    meta = at.build_zones(tmp_path)
    by_code = {f["properties"]["c"]: f["properties"] for f in written}
    assert set(by_code) == {"90101", "91001", "60101", "10201"} and by_code["91001"]["n"] == "Wien-Favoriten"
    saved = json.loads((tmp_path / "zones-meta.json").read_text())
    assert saved == meta and meta["nations"] == {"at": {"name": "Austria", "zones": 4}}
    assert [i["id"] for i in saved["indicators"]] == ["overall", "education", "employment"]
    overall = saved["indicators"][0]
    assert overall["words"]["levels"] == HARDSHIP_LEVELS and "caution" not in overall["words"]
    assert "not an official index" in overall["words"]["help"] and "one value per commune" in overall["words"]["help"]
    assert "Statistik Austria" in saved["sources"][0]["name"]


# ---- addresses ------------------------------------------------------------------------------------
ADRESSE = ('﻿ADRCD;GKZ;OKZ;PLZ;SKZ;ZAEHLSPRENGEL;HAUSNRTEXT;HAUSNRZAHL1;HAUSNRBUCHSTABE1;HAUSNRVERBINDUNG1;HAUSNRZAHL2;'
           'HAUSNRBUCHSTABE2;HAUSNRBEREICH;HNR_ADR_ZUSAMMEN;GNRADRESSE;HOFNAME;RW;HW;EPSG;QUELLADRESSE;BESTIMMUNGSART\n'
           # Stephansplatz 1, 1010 Wien (GK East)
           '"1";"90001";"01";"1010";"000001";"90101010";"";1;"";"";;"";"keine Angabe";"1";0;"";3007.82;341148.29;31256;"G";"Q"\n'
           # Innrain 52a, 6020 Innsbruck (GK West)
           '"2";"70101";"01";"6020";"000002";"70101010";"";52;"A";"";;"";"keine Angabe";"52a";0;"";79545.51;236437.50;31254;"G";"Q"\n'
           # a plot-number address: left out
           '"3";"70101";"01";"6020";"000002";"70101010";"";;"";"";;"";"keine Angabe";"GNR 1512";1;"";78900.0;236800.0;31254;"G";"Q"\n'
           # a range, 16-18, in Dornbirn (held out)
           '"4";"80301";"01";"6850";"000003";"80301010";"";16;"";"-";18;"";"keine Angabe";"16-18";0;"";-44596.88;252766.62;31254;"G";"Q"\n'
           # a rural address on its locality's name
           '"5";"31235";"02";"2201";"000004";"31235010";"";9;"";"";;"";"keine Angabe";"9";0;"";10000.0;357000.0;31256;"G";"Q"\n')
STRASSE = ('﻿SKZ;STRASSENNAME;STRASSENNAMENZUSATZ;SZUSADRBEST;GKZ;ZUSTELLORT;ZUSTELLORT_ID\n'
           '"000001";"Stephansplatz";"";0;"90001";"Wien";"1"\n'
           '"000002";"Innrain";"";0;"70101";"Innsbruck";"2"\n'
           '"000003";"Marktstraße";"";0;"80301";"Dornbirn";"3"\n'
           '"000004";"Seyring";"";0;"31235";"Gerasdorf";"4"\n')
GEMEINDE = ('﻿GKZ;GEMEINDENAME\n"90001";"Wien"\n"70101";"Innsbruck"\n"80301";"Dornbirn"\n"31235";"Gerasdorf bei Wien"\n')


def _register_zip(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("ADRESSE.csv", ADRESSE)
        z.writestr("STRASSE.csv", STRASSE)
        z.writestr("GEMEINDE.csv", GEMEINDE)


def test_house_numbers():
    assert at.house_number({"HAUSNRZAHL1": "12", "HAUSNRBUCHSTABE1": "A", "GNRADRESSE": "0"}) == "12a"
    assert at.house_number({"HAUSNRZAHL1": "16", "HAUSNRBUCHSTABE1": "", "GNRADRESSE": "0"}) == "16"
    assert at.house_number({"HAUSNRZAHL1": "", "GNRADRESSE": "1"}) is None
    assert at.house_number({"HAUSNRZAHL1": "5", "GNRADRESSE": "1"}) is None
    assert at.house_number({"HAUSNRZAHL1": "0"}) is None


def test_make_addresses_projects_each_row_from_its_own_zone(cache, monkeypatch):
    src = cache / "src.zip"
    _register_zip(src)
    monkeypatch.setattr(at, "fetch", lambda s, **_kw: src if s is at.ADRESSREGISTER else pytest.fail(s.key))
    path = at.make_addresses()
    rows = list(csv.DictReader(io.StringIO(path.read_text(encoding="utf-8"))))
    assert list(rows[0]) == at.COLUMNS
    got = sorted((r["STREET"], r["NUMBER"], r["CITY"], r["POSTCODE"], r["COMMUNE"]) for r in rows)
    assert got == [("Innrain", "52a", "Innsbruck", "6020", "70101"), ("Marktstraße", "16", "Dornbirn", "6850", "80301"),
                   ("Seyring", "9", "Gerasdorf bei Wien", "2201", "31235"), ("Stephansplatz", "1", "Wien", "1010", "90001")]
    by = {r["STREET"]: (float(r["LON"]), float(r["LAT"])) for r in rows}
    assert abs(by["Stephansplatz"][0] - 16.3726) < 0.002 and abs(by["Stephansplatz"][1] - 48.2087) < 0.002
    assert abs(by["Innrain"][0] - 11.385) < 0.01 and abs(by["Innrain"][1] - 47.263) < 0.01
    monkeypatch.setattr(at, "fetch", lambda s, **_kw: pytest.fail("fetched again"))
    assert at.make_addresses() == path


def test_addresses_hold_out_two_communes_and_postcodes_keep_them(cache, monkeypatch):
    from hah import address_points

    src = cache / "src.zip"
    _register_zip(src)
    monkeypatch.setattr(at, "fetch", lambda s, **_kw: src)
    at.make_addresses()
    points, held = address_points.read_points(at.ADDRESS_POINTS, at.BBOX)
    assert held == 1  # Dornbirn
    assert {p[0] for p in points} == {"Stephansplatz", "Innrain", "Seyring"}
    assert sorted(c for c, _, _ in at.postcodes()) == ["1010", "2201", "6020", "6850"]


def test_build_geocode_projects_the_addresses_first(monkeypatch, tmp_path):
    calls = []
    monkeypatch.setattr(at, "make_addresses", lambda: calls.append("addresses"))
    monkeypatch.setattr(at, "_build_geocode", lambda out: calls.append("geocode") or {})
    at.build_geocode(tmp_path)
    assert calls == ["addresses", "geocode"]


def test_austrian_street_words_match_the_app():
    import re
    from pathlib import Path

    from hah.find import LANGUAGE_GENERIC

    ts = (Path(__file__).parents[2] / "app/src/geocode.ts").read_text(encoding="utf-8")
    block = ts[ts.index("  at: {"):]
    ends = re.search(r"streetEnd: /\(\?:([a-z|]+)\)\$/", block).group(1).split("|")
    for word in LANGUAGE_GENERIC["at"]:
        assert word in ends, word
