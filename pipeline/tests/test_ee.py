"""The Estonia adapter. No network and no GDAL: every source is stubbed (CI has none)."""

import csv
import io
import json
import zipfile
from collections import Counter

import pytest

from hah.regions import ee
from hah.regions.country import PostcodeFormat
from hah.roads.profiles import parse_maxspeed
from hah.zones import build as zones_build
from hah.zones import ee as zones_ee


@pytest.fixture
def cache(tmp_path, monkeypatch):
    c = tmp_path / "cache"
    monkeypatch.setenv("HAH_CACHE", str(c))
    return c


# ---- the region ---------------------------------------------------------------------------------
def test_region_config():
    r = ee.REGION
    assert r["id"] == "ee" and r["name"] == "Estonia" and r["bbox"] == [21.55, 57.36, 28.48, 59.83] and r["units"] == "metric"
    inside = {"Tallinn": (24.745, 59.437), "Tartu": (26.729, 58.378), "Narva": (28.19, 59.377), "Kuressaare": (22.485, 58.252),
              "Kärdla": (22.75, 58.998), "Ruhnu": (23.25, 57.80), "Valga": (26.05, 57.777), "Otepää": (26.497, 58.058),
              "Vilsandi": (21.84, 58.38), "Naissaar": (24.53, 59.56)}
    for name, (lon, lat) in inside.items():
        assert ee.COUNTRY.within(lon, lat), name
    for name, (lon, lat) in {"Riga": (24.11, 56.95), "Helsinki (over the gulf)": (24.94, 60.17), "Pskov": (28.33, 57.82)}.items():
        assert not ee.COUNTRY.within(lon, lat), name
    c = ee.COUNTRY
    assert (c.profile, c.locale, c.timezone, c.holidays, c.language) == ("ee", "en-GB", "Europe/Tallinn", "EE", "et")
    assert c.admin_levels == (2, 6, 7, 9) and c.show_level == 6 and c.home == "Eesti"
    assert set(c.country_names) == {"Estonia", "Eesti", "EE"}
    assert isinstance(c.postcode, PostcodeFormat)
    assert c.postcode.manifest() == {"pattern": r"\d{5}", "shard": 2, "position": "before-town", "label": "Postcode"}
    assert c.osm[0].url == "https://download.geofabrik.de/europe/estonia-latest.osm.pbf"
    assert c.basemap_outline[0] == "EST"


def test_module_exposes_the_build_steps_and_loads_by_its_id():
    from hah.cli import STEPS, _region

    for step in STEPS:
        assert callable(getattr(ee, f"build_{step}")), step
    assert _region("ee") is ee


def test_feeds_are_the_national_feed_and_flixbus():
    feeds = ee.feeds()
    assert [f.source.url for f in feeds] == ["https://eu-gtfs.remix.com/estonia_unified_gtfs.zip",
                                             "https://gtfs.gis.flix.tech/gtfs_generic_eu.zip"]
    assert feeds[1].coach and not feeds[0].coach


def test_attribution_credits_every_source():
    text = " ".join(a["text"] for a in ee.ATTRIBUTION)
    for word in ("OpenStreetMap", "Eurostat", "Statistics Estonia", "Maa- ja Ruumiamet", "peatus.ee", "FlixBus", "Walkability"):
        assert word in text, word


def test_estonian_speed_limits():
    assert parse_maxspeed("EE:urban", "primary", "ee") == 50
    assert parse_maxspeed("EE:rural", "secondary", "ee") == 90
    assert parse_maxspeed("EE:living_street", "living_street", "ee") == 20


def test_homes_city24_on_the_map():
    assert ee.LISTINGS == {"url": "https://listings.homearea.info", "channels": ["rent", "buy"], "source": "city24"}
    assert ee.PORTALS == [] and ee.HOME_LINKS == []


# ---- addresses ------------------------------------------------------------------------------------
ADS_HEADER = "adr_id;sihtnumber;lahiaadress;taisaadress;viitepunkt_x;viitepunkt_y"
ADS_LINES = [
    # x is the northing, y the easting (L-EST97)
    '1;10111;"Uus tn 15";"Harju maakond, Tallinn, Kesklinna linnaosa, Uus tn 15";6589698.00;542868.00',
    '2;10111;"Uus tn 15-3";"Harju maakond, Tallinn, Kesklinna linnaosa, Uus tn 15-3";6589698.00;542868.00',
    '3;10111;"Uus tn 15-4";"Harju maakond, Tallinn, Kesklinna linnaosa, Uus tn 15-4";6589698.00;542868.00',
    '4;10117;"Narva mnt 5";"Harju maakond, Tallinn, Kesklinna linnaosa, Narva mnt 5";6589470.00;543850.00',
    '5;51003;"Riia tn 5a";"Tartu maakond, Tartu linn, Tartu linn, Riia tn 5a";6474250.00;659400.00',
    '6;73007;"Mastialuse";"Järva maakond, Järva vald, Kapu küla, Mastialuse";6539088.53;618253.73',
    '7;73007;"25 Mäeküla-Koeru-Kapu tee L9";"Järva maakond, Järva vald, Koeru alevik, 25 Mäeküla-Koeru-Kapu tee L9";6538307.18;616876.52',
    '8;71004;"Posti tn 6";"Viljandi maakond, Viljandi linn, Viljandi linn, Posti tn 6";6467000.00;588000.00',
]


def _ads_zip(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("vv17_20261120_004740.csv", "﻿" + "\n".join([ADS_HEADER, *ADS_LINES]) + "\n")


def test_address_parts():
    assert ee.parse_short("Uus tn 15") == ("Uus", "15") and ee.parse_short("Uus tn 15-3") == ("Uus", "15")
    assert ee.parse_short("Narva mnt 5") == ("Narva mnt", "5") and ee.parse_short("Side tn 8A") == ("Side", "8a")
    assert ee.parse_short("Lille tn 2/3") == ("Lille", "2/3") and ee.parse_short("Kadaka tee 4-12") == ("Kadaka tee", "4")
    assert ee.parse_short("Lagle AÜ 9") == ("Lagle aiandusühistu", "9")
    assert ee.parse_short("Mastialuse") is None and ee.parse_short("Tähtvere tänav T27") is None
    assert ee.parse_short("25 Mäeküla-Koeru-Kapu tee L9") is None and ee.parse_short("Rava metskond 146") is None
    assert ee.town_of("Harju maakond, Tallinn, Kesklinna linnaosa, Uus tn 15") == ("Tallinn", "Tallinn")
    assert ee.town_of("Tartu maakond, Tartu linn, Tartu linn, Riia tn 5") == ("Tartu", "Tartu linn")
    assert ee.town_of("Järva maakond, Järva vald, Kapu küla, Mastialuse") == ("Kapu", "Järva vald")
    assert ee.town_of("Harju maakond, Viimsi vald, Haabneeme alevik, Kesk tee 1") == ("Haabneeme", "Viimsi vald")


def test_make_addresses_one_row_a_door_with_its_flats_counted(cache, monkeypatch):
    src = cache / "src.zip"
    _ads_zip(src)
    monkeypatch.setattr(ee, "fetch", lambda s, **_kw: src if s is ee.ADS else pytest.fail(s.key))
    path = ee.make_addresses()
    rows = list(csv.DictReader(io.StringIO(path.read_text(encoding="utf-8"))))
    assert list(rows[0]) == ee.COLUMNS
    assert [(r["STREET"], r["NUMBER"], r["CITY"], r["POSTCODE"], r["MUNI"], r["UNITS"]) for r in rows] == [
        ("Uus", "15", "Tallinn", "10111", "TALLINN", "3"),
        ("Narva mnt", "5", "Tallinn", "10117", "TALLINN", "1"),
        ("Riia", "5a", "Tartu", "51003", "TARTU LINN", "1"),
        ("Posti", "6", "Viljandi", "71004", "VILJANDI LINN", "1"),
    ]
    lon, lat = float(rows[0]["LON"]), float(rows[0]["LAT"])
    assert abs(lon - 24.748) < 0.01 and abs(lat - 59.438) < 0.01  # Uus 15, Tallinn: easting and northing the right way round
    other = list(csv.DictReader(open(cache / ee.OTHER_ADDRESSES_KEY, encoding="utf-8")))
    assert [(r["STREET"], r["CITY"], r["POSTCODE"]) for r in other] == [("", "Kapu", "73007"), ("", "Koeru", "73007")]
    monkeypatch.setattr(ee, "fetch", lambda s, **_kw: pytest.fail("fetched again"))
    assert ee.make_addresses() == path


def test_addresses_postcodes_and_homes(cache, monkeypatch):
    from hah import address_points

    src = cache / "src.zip"
    _ads_zip(src)
    monkeypatch.setattr(ee, "fetch", lambda s, **_kw: src)
    ee.make_addresses()
    points, held = address_points.read_points(ee.ADDRESS_POINTS, ee.BBOX)
    assert held == 1  # Viljandi
    assert [(p[0], p[1], p[2], p[3]) for p in points] == [("Uus", "15", "Tallinn", "10111"), ("Narva mnt", "5", "Tallinn", "10117"),
                                                         ("Riia", "5a", "Tartu", "51003")]
    assert [c for c, _, _ in ee.postcodes()] == ["10111", "10117", "51003", "71004", "73007", "73007"]
    assert [h[2] for h in ee.homes()] == [3, 1, 1, 1, 1, 1]


def test_build_geocode_makes_the_addresses_first(monkeypatch, tmp_path):
    calls = []
    monkeypatch.setattr(ee, "make_addresses", lambda: calls.append("addresses"))
    monkeypatch.setattr(ee, "_build_geocode", lambda out: calls.append("geocode") or {})
    ee.build_geocode(tmp_path)
    assert calls == ["addresses", "geocode"]


def test_estonian_street_words_match_the_app():
    from pathlib import Path

    from hah.find import LANGUAGE_GENERIC

    ts = (Path(__file__).parents[2] / "app/src/geocode.ts").read_text(encoding="utf-8")
    block = ts[ts.index("  et: {"):ts.index("  ch: {")]
    for word in ("tn", "maantee", "mnt", "puiestee", "pst"):
        assert word in block and word in LANGUAGE_GENERIC["et"], word
    assert "et" in json.loads((Path(__file__).parents[1] / "hah/manifest.schema.json").read_text())["properties"]["geocode"][
        "properties"]["language"]["enum"]


# ---- the measure ----------------------------------------------------------------------------------
def test_grid_squares():
    assert zones_ee.cell_key("CRS3035RES1000mN4285000E5160000") == (5160, 4285) and zones_ee.cell_key("x") is None
    rows = [{"GRD_ID": "CRS3035RES1000mN4000000E5000000", "EMP": "70", "Y_1564": "100", "CNTR_ID": "EE"},
            {"GRD_ID": "CRS3035RES1000mN4001000E5000000", "EMP": "-8888", "Y_1564": "10", "CNTR_ID": "EE"},
            {"GRD_ID": "CRS3035RES1000mN4002000E5000000", "EMP": "0", "Y_1564": "0", "CNTR_ID": "EE"},
            {"GRD_ID": "CRS3035RES1000mN4003000E5000000", "EMP": "5", "Y_1564": "8", "CNTR_ID": "EE-LV"},
            {"GRD_ID": "CRS3035RES1000mN4004000E5000000", "EMP": "5", "Y_1564": "8", "CNTR_ID": "LV"}]
    assert zones_ee.read_grid(rows) == {(5000, 4000): (70.0, 100.0), (5000, 4003): (5.0, 8.0)}


def _stat(dims: dict[str, list[str]], values: list, labels: dict[str, str] | None = None) -> dict:
    return {"class": "dataset", "id": list(dims), "size": [len(v) for v in dims.values()], "value": values,
            "dimension": {d: {"category": {"index": {c: i for i, c in enumerate(v)}, **({"label": labels} if d == "Elukoht" and labels else {})}}
                          for d, v in dims.items()}}


PLACES = ["1", "003707840000L4", "003707840176L6", "003707840387L6", "00370141000001", "003701412928M5", "4", "00790793000001"]
NAMES = {"1": "Whole country", "003707840000L4": "..Tallinn", "003707840176L6": "....Haabersti city district",
         "003707840387L6": "....Lasnamäe city district", "00370141000001": "..Anija rural municipality",
         "003701412928M5": "....Kehra city as a settlement unit", "4": "....Anija rural municipality, excl. Kehra city as a settlement unit",
         "00790793000001": "..Tartu city"}


def test_census_places_map_to_settlement_units():
    towns, munis, rest = zones_ee.census_units(PLACES, NAMES)
    assert towns == {"0176": "003707840176L6", "0387": "003707840387L6", "2928": "003701412928M5"}
    assert munis == {"0784": "003707840000L4", "0141": "00370141000001", "0793": "00790793000001"}
    assert rest == {"0141": "4"}
    assert zones_ee.unit_for("0176", "0784", towns, munis, rest) == "003707840176L6"  # a district of Tallinn
    assert zones_ee.unit_for("2928", "0141", towns, munis, rest) == "003701412928M5"  # Kehra, a town given apart
    assert zones_ee.unit_for("1234", "0141", towns, munis, rest) == "4"  # a village of Anija: the rest of Anija
    assert zones_ee.unit_for("8151", "0793", towns, munis, rest) == "00790793000001"  # Tartu: its municipality


def test_census_rates():
    act = _stat({"Sugu": ["1"], "Elukoht": ["A", "B", "C"], "Vanuserühm": ["3", "4"], "Tööhõiveseisund": ["2", "4"]},
                [100, 10, 300, 20, 200, 4, 200, 6, 10, 1, 10, 1])
    assert zones_ee.read_activity(act) == {"A": 30 / 400, "B": 10 / 400}  # C has too few people
    edu = _stat({"Elukoht": ["A"], "Vanuserühm": ["4", "5"], "Sugu": ["0"], "Haridustase": ["1", "2", "11", "16"]},
                [100, 10, 40, 10, 100, 20, 30, 0])
    basic, higher = zones_ee.read_education(edu)
    assert basic == {"A": 30 / 190} and higher == {"A": 70 / 190}  # "unknown" left out of the denominator


def _square(lon, lat, d=0.01):
    return {"type": "Polygon", "coordinates": [[[lon, lat], [lon + d, lat], [lon + d, lat + d], [lon, lat + d], [lon, lat]]]}


def test_towns_divided_into_their_asumid():
    units = [{"type": "Feature", "properties": {"AKOOD": "0176", "ANIMI": "Haabersti linnaosa", "OKOOD": "0784"}, "geometry": _square(24.6, 59.4, 0.02)},
             {"type": "Feature", "properties": {"AKOOD": "9999", "ANIMI": "Kapu küla", "OKOOD": "0255"}, "geometry": _square(25.8, 58.9)}]
    parts = [{"type": "Feature", "properties": {"tunnus": "A1", "nimi": "Õismäe asum", "liik_nimi": "mitteametlik asum"}, "geometry": _square(24.6, 59.4)},
             {"type": "Feature", "properties": {"tunnus": "A2", "nimi": "Väike-Õismäe asum", "liik_nimi": "mitteametlik asum"}, "geometry": _square(24.61, 59.4)},
             {"type": "Feature", "properties": {"tunnus": "A3", "nimi": "Mustjõe asum", "liik_nimi": "mitteametlik asum"}, "geometry": _square(24.6, 59.41)},
             # reaches a little over the edge: clipped to the district
             {"type": "Feature", "properties": {"tunnus": "A4", "nimi": "Pikaliiva asum", "liik_nimi": "mitteametlik asum"}, "geometry": _square(24.61, 59.41, 0.012)},
             # only half of Kapu: not enough to divide it
             {"type": "Feature", "properties": {"tunnus": "B1", "nimi": "Half", "liik_nimi": "mitteametlik asum"}, "geometry": _square(25.8, 58.9, 0.005)},
             {"type": "Feature", "properties": {"tunnus": "B2", "nimi": "Other half", "liik_nimi": "mitteametlik asum"}, "geometry": _square(25.805, 58.9, 0.005)}]
    got = zones_ee.split_towns(units, parts)
    assert [f["properties"]["code"] for f in got] == ["0176-A1", "0176-A2", "0176-A3", "0176-A4", "9999"]
    from shapely.geometry import shape

    assert shape(got[3]["geometry"]).bounds == pytest.approx((24.61, 59.41, 24.62, 59.42))
    assert got[0]["properties"] == {"code": "0176-A1", "name": "Õismäe asum", "akood": "0176", "okood": "0784"}
    assert got[4]["properties"]["name"] == "Kapu küla"


def test_employment_shared_by_homes_and_small_villages_pooled():
    feats = [{"properties": {"code": c, "okood": m}} for c, m in [("town", "M1"), ("v1", "M1"), ("v2", "M1"), ("lone", "M2")]]
    grid = {(1, 1): (300.0, 400.0), (1, 2): (30.0, 100.0), (2, 2): (10.0, 50.0)}
    homes = {(1, 1): {"town": 90.0, "v1": 10.0}, (1, 2): {"v2": 5.0, "v1": 5.0}, (2, 2): {"lone": 1.0}}
    rate, people = zones_ee.employment_by_area(grid, homes, feats)
    assert people == {"town": 360.0, "v1": 90.0, "v2": 50.0, "lone": 50.0}
    assert rate["town"] == pytest.approx(270 / 360)
    # v1 (90: 30 + 15 employed) and v2 (50: 15) are each under 100: they share the pool's rate
    assert rate["v1"] == rate["v2"] == pytest.approx((30 + 15 + 15) / 140)
    # alone in its municipality and too small: no pool, no municipality big enough
    assert "lone" not in rate


def test_tenths_of_people_not_of_areas():
    values = {"village1": 0.1, "village2": 0.2, "village3": 0.3, "city": 0.5, "suburb": 0.9}
    people = {"village1": 10, "village2": 10, "village3": 10, "city": 900, "suburb": 70}
    d = zones_ee.people_deciles(values, people)
    assert d["village1"] == d["village2"] == d["village3"] == 1 and d["city"] == 5 and d["suburb"] == 10


def test_build_zones_writes_the_index(cache, tmp_path, monkeypatch):
    feats = [{"type": "Feature", "properties": {"code": c, "name": n, "akood": a, "okood": "0784"}, "geometry": _square(lon, 59.4)}
             for c, n, a, lon in [("0176-A1", "Õismäe asum", "0176", 24.60), ("0387-B1", "Mustakivi asum", "0387", 24.85),
                                  ("0176-A2", "Väike-Õismäe asum", "0176", 24.62)]]
    monkeypatch.setattr(zones_ee, "areas", lambda: feats)
    monkeypatch.setattr(zones_ee, "grid_estonia", lambda: {(1, 1): (80.0, 100.0), (2, 2): (60.0, 100.0), (3, 3): (70.0, 100.0)})
    monkeypatch.setattr(zones_ee, "homes_by_cell_and_area", lambda homes, f: {(1, 1): {"0176-A1": 1.0}, (2, 2): {"0387-B1": 1.0},
                                                                               (3, 3): {"0176-A2": 1.0}})
    act = _stat({"Sugu": ["1"], "Elukoht": PLACES, "Vanuserühm": ["3"], "Tööhõiveseisund": ["2", "4"]},
                [1000, 50, 1000, 60, 1000, 30, 1000, 90, 1000, 50, 1000, 50, 1000, 50, 1000, 50], NAMES)
    edu = _stat({"Elukoht": PLACES, "Vanuserühm": ["4"], "Sugu": ["0"], "Haridustase": ["1", "2", "11", "16"]},
                [v for p in PLACES for v in ([1000, 100, 400, 0] if p != "003707840387L6" else [1000, 200, 200, 0])], NAMES)
    tables = {"activity": act, "education": edu}

    def fake_table(name, **_kw):
        path = tmp_path / f"{name}.json"
        path.write_text(json.dumps(tables[name]))
        return path

    monkeypatch.setattr(zones_ee, "fetch_table", fake_table)
    written = []

    def fake_pmtiles(features, out):
        written.extend(features)
        return Counter(f["properties"]["nat"] for f in written)

    monkeypatch.setattr(zones_build, "write_pmtiles", fake_pmtiles)
    meta = zones_ee.build_zones(tmp_path / "out", [])
    by_code = {f["properties"]["c"]: f["properties"] for f in written}
    assert set(by_code) == {"0176-A1", "0387-B1", "0176-A2"}
    # Haabersti's asumid beat Lasnamäe's on every count
    assert by_code["0176-A1"]["overall"] > by_code["0387-B1"]["overall"]
    assert by_code["0176-A1"]["education"] > by_code["0387-B1"]["education"]
    assert meta["nations"] == {"ee": {"name": "Estonia", "zones": 3}}
    ids = [i["id"] for i in meta["indicators"]]
    assert ids == ["overall", "employment", "education"] and meta["indicators"][0]["featured"]
    assert "our own index" in meta["indicators"][0]["words"]["help"].lower()
    assert "people" in meta["decileNote"]


def test_transit_is_read_for_a_day_the_trains_run(monkeypatch, tmp_path):
    import datetime as dt
    import os

    seen = []
    monkeypatch.setattr(ee, "_build_transit", lambda out: seen.append(os.environ.get("HAH_TRANSIT_DATE")) or {})
    # set, then removed, so that monkeypatch puts the environment back after the step sets it
    monkeypatch.setenv("HAH_TRANSIT_DATE", "x")
    monkeypatch.delenv("HAH_TRANSIT_DATE")
    ee.build_transit(tmp_path)
    assert seen == ([ee.TRANSIT_DATE] if dt.date.today() < dt.date(2026, 12, 31) else [None])
    monkeypatch.setenv("HAH_TRANSIT_DATE", "2027-02-02")
    ee.build_transit(tmp_path)
    assert seen[-1] == "2027-02-02"
