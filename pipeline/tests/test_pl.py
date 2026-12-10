"""The Poland adapter. No network and no GDAL: every source is stubbed (CI has none)."""

import json
import os
from collections import Counter

import pytest

from hah.regions import pl
from hah.regions.country import PostcodeFormat
from hah.roads.profiles import parse_maxspeed
from hah.zones import build as zones_build
from hah.zones import pl as zones_pl


@pytest.fixture
def cache(tmp_path, monkeypatch):
    c = tmp_path / "cache"
    monkeypatch.setenv("HAH_CACHE", str(c))
    return c


# ---- the region ---------------------------------------------------------------------------------
def test_region_config():
    r = pl.REGION
    assert r["id"] == "pl" and r["name"] == "Poland" and r["bbox"] == [13.83, 48.79, 24.43, 55.05] and r["units"] == "metric"
    inside = {"Warszawa": (21.011, 52.23), "Kraków": (19.938, 50.062), "Gdańsk": (18.646, 54.352), "Szczecin": (14.553, 53.428),
              "Białystok": (23.169, 53.133), "Zakopane": (19.949, 49.299), "Przemyśl": (22.767, 49.784), "Hel": (18.8, 54.608),
              "Słubice": (14.56, 52.35), "Ustrzyki Górne": (22.65, 49.105)}
    for name, (lon, lat) in inside.items():
        assert pl.COUNTRY.within(lon, lat), name
    for name, (lon, lat) in {"Berlin": (13.405, 52.52), "Vilnius": (25.28, 54.687), "Lviv": (24.03, 49.84),
                             "Kaliningrad": (20.51, 54.71)}.items():
        assert not pl.COUNTRY.within(lon, lat), name
    c = pl.COUNTRY
    assert (c.profile, c.locale, c.timezone, c.holidays, c.language) == ("pl", "en-GB", "Europe/Warsaw", "PL", "pl")
    assert c.admin_levels == (2, 4, 6, 7) and c.show_level == 4 and c.home == "Polska"
    assert set(c.country_names) == {"Poland", "Polska", "PL"}
    assert isinstance(c.postcode, PostcodeFormat) and c.postcode.position == "before-town" and c.postcode.shard == 2
    import re

    assert all(re.fullmatch(c.postcode.pattern, code) for code in ("00-950", "31-008", "97300"))
    assert c.osm[0].url == "https://download.geofabrik.de/europe/poland-latest.osm.pbf"
    assert c.basemap_outline[0] == "POL"


def test_module_exposes_the_build_steps_and_loads_by_its_id():
    from hah.cli import STEPS, _region

    for step in STEPS:
        assert callable(getattr(pl, f"build_{step}")), step
    assert _region("pl") is pl


def test_feeds_every_train_the_cities_and_flixbus():
    feeds = pl.feeds()
    ids = [f.id for f in feeds]
    assert ids[0] == "rail" and ids[-1] == "flix-eu" and len(ids) == len(set(ids))
    for big in ("warsaw", "gzm", "krakow-bus", "krakow-tram", "lodz", "wroclaw", "poznan", "gdansk", "gdynia", "szczecin"):
        assert big in ids, big
    by = {f.id: f for f in feeds}
    assert by["rail"].source.url == "https://mkuran.pl/gtfs/polish_trains.zip" and not by["rail"].coach
    assert by["flix-eu"].coach and by["flix-eu"].max_age_days is None
    assert by["wkd"].same_weekday and not by["warsaw"].same_weekday
    # rolling files are fetched again when a week old
    assert by["poznan"].max_age_days == 7 and by["wroclaw"].max_age_days == 7
    assert all(f.source.key.startswith("transit/pl/") for f in feeds[:-1])


def test_transit_is_read_on_the_pinned_day_unless_told_otherwise(monkeypatch, tmp_path):
    seen = []
    monkeypatch.setattr(pl, "_build_transit", lambda out: seen.append(os.environ.get("HAH_TRANSIT_DATE")) or {})
    monkeypatch.setenv("HAH_TRANSIT_DATE", "unset")
    monkeypatch.delenv("HAH_TRANSIT_DATE")
    pl.build_transit(tmp_path)
    monkeypatch.setenv("HAH_TRANSIT_DATE", "2027-01-12")
    pl.build_transit(tmp_path)
    assert seen == [pl.TRANSIT_DATE, "2027-01-12"]
    import datetime as dt

    assert dt.date.fromisoformat(pl.TRANSIT_DATE).weekday() == 1  # a Tuesday, after the timetable change of 12-13


def test_attribution_credits_every_source():
    text = " ".join(a["text"] for a in pl.ATTRIBUTION)
    for word in ("OpenStreetMap", "GUS", "Eurostat", "GUGiK", "PKP PLK", "ZTM Warszawa", "FlixBus", "Walkability"):
        assert word in text, word


def test_polish_speed_limits():
    assert parse_maxspeed("PL:urban", "primary", "pl") == 50
    assert parse_maxspeed("PL:rural", "secondary", "pl") == 90
    assert parse_maxspeed("PL:motorway", "motorway", "pl") == 140


def test_homes_otodom_on_the_map_and_in_area_links():
    assert pl.LISTINGS == {"url": "https://listings.homearea.info", "channels": ["rent", "buy"], "source": "otodom"}
    assert pl.PORTALS == ["otodom"] and pl.HOME_LINKS == []


# ---- addresses ------------------------------------------------------------------------------------
def test_house_numbers():
    assert pl.house_number("4") == "4"
    assert pl.house_number("12A") == "12a"
    assert pl.house_number("012b") == "12b"
    assert pl.house_number("10/12") == "10"  # a building on two plots: filed under its first
    assert pl.house_number("10-12") == "10"
    assert pl.house_number("9ł") == "9"
    assert pl.house_number("12ab") is None or pl.house_number("12ab") == "12"
    assert pl.house_number("") is None and pl.house_number("0") is None and pl.house_number("bn") is None


def test_address_rows_village_is_the_street_and_postcodes_checked():
    row = {"NUMER_PORZ": "4", "KOD_POCZT": "97-300", "NAZWA_ULC": "Rodzinna", "NAZWA_MSC": "Piotrków Trybunalski",
           "TERYT_GMI": "1062011", "X": "19.70123456", "Y": "51.40567891"}
    assert pl.address_row(row) == ["4", "Rodzinna", "Piotrków Trybunalski", "97-300", 19.701235, 51.405679, "1062011"]
    village = {**row, "NAZWA_ULC": "", "NAZWA_MSC": "Wierzbiec", "KOD_POCZT": "bad"}
    assert pl.address_row(village)[1:4] == ["Wierzbiec", "Wierzbiec", ""]
    assert pl.address_row({**row, "NAZWA_ULC": "Aleja  3 Maja"})[1] == "Aleja 3 Maja"
    assert pl.address_row({**row, "NUMER_PORZ": ""}) is None
    assert pl.address_row({**row, "X": ""}) is None


def test_addresses_hold_out_two_gminy_and_postcodes_keep_them(cache, monkeypatch):
    dest = cache / pl.ADDRESSES.key
    dest.parent.mkdir(parents=True)
    dest.write_text("NUMBER,STREET,CITY,POSTCODE,LON,LAT,GMINA\n"
                    "4,Rodzinna,Piotrków Trybunalski,97-300,19.70,51.40,1062011\n"
                    "10,Marszałkowska,Warszawa,00-590,21.01,52.22,1465011\n"
                    "3,Łódzka,Konstantynów Łódzki,95-050,19.33,51.75,1008011\n")
    from hah import address_points as ap

    kept = [r for r in ap.csv_rows(pl.ADDRESS_POINTS) if not ap._held(r, pl.ADDRESS_POINTS.hold_out)]
    assert [r["STREET"] for r in kept] == ["Marszałkowska"]
    assert sorted(c for c, _, _ in pl.postcodes()) == ["00-590", "95-050", "97-300"]
    assert list(pl.homes()) == [(19.70, 51.40, 1.0), (21.01, 52.22, 1.0), (19.33, 51.75, 1.0)]


def test_build_geocode_makes_the_addresses_first(monkeypatch, tmp_path):
    seen = []
    monkeypatch.setattr(pl, "make_addresses", lambda: seen.append("addresses"))
    monkeypatch.setattr(pl, "_build_geocode", lambda out: seen.append("geocode") or {})
    pl.build_geocode(tmp_path)
    assert seen == ["addresses", "geocode"]


def test_polish_street_words_match_the_app():
    from hah.find import LANGUAGE_GENERIC

    words = LANGUAGE_GENERIC["pl"]
    for w in ("ulica", "ul", "aleja", "al", "plac", "pl", "osiedle", "os"):
        assert w in words, w


# ---- the measure ----------------------------------------------------------------------------------
def test_codes():
    assert zones_pl.teryt("146505_8") == "1465058"
    assert zones_pl.bdl_teryt("071412865058") == "1465058"  # Mokotów
    assert zones_pl.bdl_teryt("bad") is None
    assert zones_pl.gmina_of("1465058") == "1465011"  # a Warsaw district -> Warsaw
    assert zones_pl.gmina_of("1261039") == "1261011"  # a Kraków delegatura -> Kraków
    assert zones_pl.gmina_of("2410054") == "2410053"  # a mixed gmina's town -> the gmina
    assert zones_pl.gmina_of("2410055") == "2410053"
    assert zones_pl.gmina_of("0415032") == "0415032"


def test_unit_names():
    assert zones_pl.unit_name("Czernikowo - gmina wiejska", "0415032") == "Czernikowo"
    assert zones_pl.unit_name("Mokotów - dzielnica", "1465058") == "Warszawa-Mokotów"
    assert zones_pl.unit_name("Kraków-Nowa Huta", "1261039") == "Kraków-Nowa Huta"
    assert zones_pl.unit_name("Pszczyna - obszar wiejski", "2410055") == "Pszczyna (rural)"


def test_education_shares_of_the_people_whose_education_is_known():
    m = zones_pl.measures_of({"edu_all": {"a": 1000.0, "b": 40.0}, "edu_unknown": {"a": 200.0}, "edu_higher": {"a": 200.0},
                              "edu_primary": {"a": 100.0}, "edu_none": {"a": 20.0}, "unemployed": {"a": 3.0}})
    assert m["higher_education"] == {"a": 0.25} and m["primary_or_less"] == {"a": 0.15} and m["unemployment"] == {"a": 3.0}
    # a city with powiat rights: only the gmina's part of its PIT share
    pit = zones_pl.measures_of({"pit": {"1465011": 1000.0, "1418043": 1000.0}})["pit_per_head"]
    assert pit["1418043"] == 1000.0 and pit["1465011"] == pytest.approx(1000.0 * 38.34 / 48.59)


def test_missing_values_left_out():
    rows = [{"id": "071412865058", "values": [{"year": "2024", "val": 0.0, "attrId": 0}]},
            {"id": "071412865011", "values": [{"year": "2024", "val": 1.7, "attrId": 1}]}]
    assert zones_pl.read_variable(rows, 2024) == {"1465011": 1.7}


def test_bdl_values_and_fallback_to_the_gmina():
    rows = [{"id": "071412865011", "values": [{"year": 2024, "val": 2.1}, {"year": 2023, "val": 2.4}]},
            {"id": "012412010053", "values": [{"year": 2024, "val": 5.0}]},
            {"id": "x", "values": [{"year": 2024, "val": 9.0}]}]
    v = zones_pl.read_variable(rows, 2024)
    assert v == {"1465011": 2.1, "2410053": 5.0}
    assert zones_pl.unit_values(v, ["1465058", "2410054", "2410055", "9999991"]) == {"1465058": 2.1, "2410054": 5.0, "2410055": 5.0}


def test_fetch_variable_pages_and_waits_on_429(cache, monkeypatch):
    monkeypatch.setattr(zones_pl.time, "sleep", lambda s: None)

    class R:
        def __init__(self, status, data=None, headers=None):
            self.status_code, self._data, self.headers = status, data, headers or {}

        def json(self):
            return self._data

        def raise_for_status(self):
            assert self.status_code == 200

    answers = [R(429, headers={"Retry-After": "30 sek"}),
               R(200, {"results": [{"id": "1"}], "links": {"next": "p1"}}),
               R(200, {"results": [{"id": "2"}], "links": {}})]
    asked = []
    path = zones_pl.fetch_variable(123, 2024, get=lambda url: asked.append(url) or answers.pop(0))
    assert [r["id"] for r in json.loads(path.read_text())] == ["1", "2"]
    assert "unit-level=6" in asked[0] and "page=1" in asked[-1]
    # cached
    assert zones_pl.fetch_variable(123, 2024, get=lambda url: pytest.fail("fetched again")) == path


def _square(lon, lat, d=0.05):
    return {"type": "Polygon", "coordinates": [[[lon, lat], [lon + d, lat], [lon + d, lat + d], [lon, lat + d], [lon, lat]]]}


def test_big_towns_divided_into_their_grid_squares():
    from pyproj import Transformer

    # a town of about 4 by 4 km round a point; its squares, as the grid numbers them
    to_grid = Transformer.from_crs("EPSG:4326", "EPSG:3035", always_xy=True)
    x, y = to_grid.transform(19.0, 51.0)
    cell = (int(x // 1000), int(y // 1000))
    town = {"type": "Feature", "geometry": _square(18.98, 50.98, 0.04),
            "properties": {"code": "1001011", "name": "Town", "okood": "1001011"}}
    village = {"type": "Feature", "geometry": _square(19.5, 51.5), "properties": {"code": "1002032", "name": "Village", "okood": "1002032"}}
    grid = {cell: (600.0, 1000.0)}
    homes = {cell: {"1001011": 30.0, "1002032": 10.0}}
    out, rate, people, unit_of = zones_pl.split_units([town, village], homes, grid, {"1001011": 0.5}, {"1001011"})
    codes = [f["properties"]["code"] for f in out]
    assert codes[-1] == "1002032" or "1002032" in codes
    squares = [c for c in codes if c.startswith("1001011-")]
    assert len(squares) >= 9 and all(unit_of[c] == "1001011" for c in squares)
    own = f"1001011-{cell[0]}-{cell[1]}"
    assert rate[own] == pytest.approx(0.6) and people[own] == pytest.approx(750.0)
    # a square with no counts takes the town's rate
    assert {rate[c] for c in squares if c != own} == {0.5}


def test_build_zones_writes_the_index(cache, tmp_path, monkeypatch):
    feats = [{"type": "Feature", "geometry": _square(lon, 52.0), "properties": {"code": c, "name": n, "okood": zones_pl.gmina_of(c)}}
             for c, n, lon in [("1465058", "Warszawa-Mokotów", 21.0), ("1465088", "Warszawa-Praga-Północ", 21.1),
                               ("0415032", "Czernikowo", 18.9), ("2410054", "Pszczyna", 18.95)]]
    monkeypatch.setattr(zones_pl, "units", lambda: feats)
    monkeypatch.setattr(zones_pl, "RAW", {"unemployed": (1, 2024), "edu_all": (2, 2021), "edu_higher": (3, 2021),
                                          "edu_primary": (4, 2021), "edu_none": (5, 2021), "edu_unknown": (6, 2021), "pit": (7, 2024)})
    ids = {"mok": "071412865058", "pra": "071412865088", "cze": "010400015032", "psz": "012412010053"}
    values = {1: {ids["mok"]: 1.0, ids["pra"]: 4.0, ids["cze"]: 8.0, ids["psz"]: 3.0},
              2: {i: 1000.0 for i in ids.values()},
              3: {ids["mok"]: 500.0, ids["pra"]: 250.0, ids["cze"]: 100.0, ids["psz"]: 200.0},
              4: {ids["mok"]: 40.0, ids["pra"]: 120.0, ids["cze"]: 250.0, ids["psz"]: 180.0},
              5: {i: 10.0 for i in ids.values()},
              6: {i: 0.0 for i in ids.values()},
              7: {"071412865011": 4000.0, ids["cze"]: 900.0, ids["psz"]: 1500.0}}

    def fake_fetch(var, year):
        p = tmp_path / f"bdl-{var}.json"
        p.write_text(json.dumps([{"id": k, "values": [{"year": year, "val": v}]} for k, v in values[var].items()]))
        return p

    monkeypatch.setattr(zones_pl, "fetch_variable", fake_fetch)
    monkeypatch.setattr(zones_pl, "_grid_cache", lambda: tmp_path / "grid.json")
    (tmp_path / "grid.json").write_text(json.dumps({"1,1": [800, 1000], "2,2": [550, 1000], "3,3": [400, 1000], "4,4": [600, 1000]}))
    monkeypatch.setattr(zones_pl.ee, "homes_by_cell_and_area", lambda homes, f: {
        (1, 1): {"1465058": 1.0}, (2, 2): {"1465088": 1.0}, (3, 3): {"0415032": 1.0}, (4, 4): {"2410054": 1.0}})
    monkeypatch.setattr(zones_pl, "SPLIT_WORKING_AGE", 10**9)  # no squares here
    written = []

    def fake_pmtiles(features, out):
        written.extend(features)
        return Counter(f["properties"]["nat"] for f in written)

    monkeypatch.setattr(zones_build, "write_pmtiles", fake_pmtiles)
    meta = zones_pl.build_zones(tmp_path / "out", [])
    by = {f["properties"]["c"]: f["properties"] for f in written}
    assert set(by) == {"1465058", "1465088", "0415032", "2410054"}
    assert by["1465058"]["overall"] > by["1465088"]["overall"] > by["0415032"]["overall"]
    assert by["1465058"]["income"] == by["1465088"]["income"]  # one PIT figure for Warsaw
    assert meta["nations"] == {"pl": {"name": "Poland", "zones": 4}}
    assert [i["id"] for i in meta["indicators"]] == ["overall", "employment", "education", "income"]
    assert "our own index" in meta["indicators"][0]["words"]["help"].lower()
