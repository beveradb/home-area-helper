"""The Italy adapter. No network and no GDAL: every source is stubbed (CI has none)."""

import csv
import io
import os
import zipfile

import pytest

from hah.regions import it
from hah.regions.country import PostcodeFormat
from hah.roads.profiles import parse_maxspeed
from hah.zones import it as zones_it


@pytest.fixture
def cache(tmp_path, monkeypatch):
    c = tmp_path / "cache"
    monkeypatch.setenv("HAH_CACHE", str(c))
    return c


# ---- the region ---------------------------------------------------------------------------------
def test_region_config():
    r = it.REGION
    assert r["id"] == "it" and r["name"] == "Italy" and r["bbox"] == it.BBOX and r["units"] == "metric"
    inside = {"Roma": (12.4964, 41.9028), "Milano": (9.19, 45.464), "Napoli": (14.268, 40.852), "Palermo": (13.3615, 38.1157),
              "Cagliari": (9.1217, 39.2238), "Lampedusa": (12.6, 35.5), "Bolzano": (11.354, 46.498), "Trieste": (13.776, 45.65),
              "Aosta": (7.32, 45.737), "Lecce": (18.17, 40.35), "Pantelleria": (11.95, 36.83), "Orvieto": (12.11, 42.718)}
    for name, (lon, lat) in inside.items():
        assert it.COUNTRY.within(lon, lat), name
    for name, (lon, lat) in {"Munich": (11.58, 48.14), "Zagreb": (15.98, 45.81), "Tunis": (10.18, 36.8), "Lyon": (4.83, 45.76)}.items():
        assert not it.COUNTRY.within(lon, lat), name
    c = it.COUNTRY
    assert (c.profile, c.locale, c.timezone, c.holidays, c.language) == ("it", "en-GB", "Europe/Rome", "IT", "it")
    assert c.admin_levels == (2, 4, 6, 8) and c.show_level == 6 and c.home == "Italia"
    assert {"Italy", "Italia"} <= set(c.country_names)
    assert isinstance(c.postcode, PostcodeFormat)
    assert c.postcode.manifest() == {"pattern": r"\d{5}", "shard": 2, "position": "before-town", "label": "Postcode"}
    assert c.osm[0].url == "https://download.geofabrik.de/europe/italy-latest.osm.pbf"
    assert c.basemap_outline[0] == "ITA"


def test_module_exposes_the_build_steps_and_loads_by_its_id():
    from hah.cli import STEPS, _region

    for step in STEPS:
        assert callable(getattr(it, f"build_{step}")), step
    assert _region("it") is it


def test_italian_speed_limits():
    assert parse_maxspeed("IT:urban", "primary", "it") == 50
    assert parse_maxspeed("IT:rural", "secondary", "it") == 90
    assert parse_maxspeed("IT:trunk", "trunk", "it") == 110
    assert parse_maxspeed("IT:motorway", "motorway", "it") == 130


def test_attribution_credits_every_source():
    text = " ".join(a["text"] for a in it.ATTRIBUTION)
    for word in ("OpenStreetMap", "ISTAT", "MEF", "ANNCSU", "GeoNames", "BusOne", "FlixBus"):
        assert word in text, word


# ---- timetables ----------------------------------------------------------------------------------
def _catalogue(path, rows):
    cols = ["id", "data_type", "status", "location.country_code", "redirect.id", "provider", "name", "urls.latest",
            "urls.direct_download", "urls.license", "location.bounding_box.minimum_latitude",
            "location.bounding_box.maximum_latitude", "location.bounding_box.minimum_longitude",
            "location.bounding_box.maximum_longitude"]
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, cols)
        w.writeheader()
        for r in rows:
            w.writerow({**{c: "" for c in cols}, "data_type": "gtfs", "status": "active", "location.country_code": "IT",
                        "location.bounding_box.minimum_latitude": "41.8", "location.bounding_box.maximum_latitude": "42",
                        "location.bounding_box.minimum_longitude": "12.3", "location.bounding_box.maximum_longitude": "12.6",
                        "urls.latest": f"https://files.mobilitydatabase.org/{r['id']}/latest.zip", **r})


def test_feeds_leave_out_duplicates_and_add_busone_palermo_and_flixbus(cache, monkeypatch):
    cat = cache / "transit/feeds_v2.csv"
    cat.parent.mkdir(parents=True)
    _catalogue(cat, [{"id": "mdb-3569", "provider": "TRENITALIA S.p.A."}, {"id": "mdb-1319", "provider": "Trenitalia"},
                     {"id": "mdb-1294", "provider": "Roma Servizi per la Mobilità"},
                     {"id": "mdb-3563", "provider": "Autolinee Toscane S.p.A."},
                     {"id": "tld-6990", "provider": "Autolinee Toscane - Urbano Empoli"}])
    ids = [f.id for f in it.feeds()]
    assert "mdb-3569" in ids and "mdb-1294" in ids and "mdb-3563" in ids
    assert "mdb-1319" not in ids and "tld-6990" not in ids
    assert {"busone-tper", "busone-amts", "amat-palermo", "eav", "flix-eu"} <= set(ids)
    feeds = {f.id: f for f in it.feeds()}
    tper = feeds["busone-tper"].source
    assert tper.url == "https://proxy.busone.app/tper/gtfs.zip"
    assert dict(tper.headers)["X-BusOne-Use"] in ("personal", "nonprofit", "commercial") and dict(tper.headers)["X-BusOne-Client"]
    assert feeds["flix-eu"].coach and not feeds["busone-tper"].coach
    assert feeds["busone-tper"].max_age_days and feeds["amat-palermo"].max_age_days
    assert feeds["busone-aosta"].same_weekday and not feeds["busone-tper"].same_weekday


def test_transit_is_read_on_the_pinned_day_unless_told_otherwise(monkeypatch, tmp_path):
    seen = []
    monkeypatch.setattr(it, "_build_transit", lambda out: seen.append(os.environ.get("HAH_TRANSIT_DATE")) or {})
    monkeypatch.setenv("HAH_TRANSIT_DATE", "unset")
    monkeypatch.delenv("HAH_TRANSIT_DATE", raising=False)
    it.build_transit(tmp_path)
    monkeypatch.setenv("HAH_TRANSIT_DATE", "2027-01-12")
    it.build_transit(tmp_path)
    assert seen == [it.TRANSIT_DATE, "2027-01-12"]
    import datetime as dt

    assert dt.date.fromisoformat(it.TRANSIT_DATE).weekday() < 5


def test_source_headers_are_sent(cache, monkeypatch):
    from hah import sources

    seen = {}

    class R:
        status_code = 200
        headers = {"content-length": "4"}

        def __init__(self):
            self.raw = io.BytesIO(b"PK\x03\x04")

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    def get(url, **kw):
        seen.update(kw["headers"])
        return R()

    monkeypatch.setattr(sources.requests, "get", get)
    sources.fetch(it.busone("tper", "TPER").source)
    assert seen["X-BusOne-Use"] and seen["X-BusOne-Client"] and seen["User-Agent"]


# ---- addresses -------------------------------------------------------------------------------------
@pytest.mark.parametrize("raw,want", [
    ("VIA SAN NICOLO'", "Via San Nicolò"),
    ("PIAZZA DELL'INDIPENDENZA", "Piazza dell'Indipendenza"),
    ("VIA DELL' ARTIGIANATO", "Via dell'Artigianato"),
    ("VIA XX SETTEMBRE", "Via XX Settembre"),
    ("CORSO VITTORIO EMANUELE II", "Corso Vittorio Emanuele II"),
    ("LOCALITA' ALBARD DI BARD", "Località Albard di Bard"),
    ("VIA MASSIMO D'AZEGLIO", "Via Massimo d'Azeglio"),
    ("VIA SANT'ANNA", "Via Sant'Anna"),
    ("VIA DEI MILLE", "Via dei Mille"),
    ("FRAZIONE CHEF-LIEU", "Frazione Chef-Lieu"),
])
def test_street_names_in_italian_title_case(raw, want):
    assert it.title_it(raw) == want


def test_house_numbers():
    assert it.house_number("12", "", "") == "12"
    assert it.house_number("12", "A", "") == "12a"
    assert it.house_number("12", "BIS", "") == "12bis"
    assert it.house_number("12", "", "ROSSO") == "12r"
    assert it.house_number("0", "", "") is None and it.house_number("", "", "") is None


ANNCSU_HEADER = ("CODICE_COMUNE;CODICE_ISTAT;PROGRESSIVO_NAZIONALE;CODICE_COMUNALE;ODONIMO;LOCALITA';DIZIONE_LINGUA1;"
                 "DIZIONE_LINGUA2;PROGRESSIVO_ACCESSO;CODICE_COMUNALE_ACCESSO;CIVICO;ESPONENTE;SPECIFICITA;METRICO;"
                 "PROGRESSIVO_SNC;COORD_X_COMUNE;COORD_Y_COMUNE;QUOTA;METODO")
ANNCSU_ROWS = [
    "H501;058091;1;;VIA DEL CORSO;;;;1;;12;;;;;12,4801;41,9009;;1",
    "H501;058091;1;;VIA DEL CORSO;;;;2;;14;A;;;;12,4802;41,9010;;1",
    "H501;058091;2;;VIA SENZA COORDINATE;;;;3;;5;;;;;;;;",
    "L781;023091;3;;VIA MAZZINI;;;;4;;3;;;;;10,9952;45,4410;;1",
    "D969;010025;4;;VIA GARIBALDI;;;;5;;8;;ROSSO;;;8,9311;44,4100;;2",
    "H501;058091;5;;STRADA SNC;;;;6;;;;;;1;12,5;41,9;;1",
]


def _stub_anncsu(cache):
    (cache / "it/anncsu").mkdir(parents=True)
    with zipfile.ZipFile(cache / it.ANNCSU.key, "w") as z:
        z.writestr("INDIR_ITA_20261201.csv", "\n".join([ANNCSU_HEADER, *ANNCSU_ROWS]) + "\n")
    (cache / "it/istat").mkdir(parents=True)
    header = ("Codice Regione;\"Codice dell'Unità territoriale sovracomunale \n(valida a fini statistici)\";"
              "Codice Provincia (Storico)(1);Progressivo del Comune (2);Codice Comune formato alfanumerico;"
              "Denominazione (Italiana e straniera);Denominazione in italiano;Sigla automobilistica")
    rows = ["12;258;058;091;058091;Roma;Roma;RM", "05;023;023;091;023091;Verona;Verona;VR",
            "07;210;010;025;010025;Genova;Genova;GE"]
    (cache / it.COMUNI.key).write_bytes(("\r\n".join([header, *rows]) + "\r\n").encode("latin-1"))


def test_make_addresses_keeps_numbered_rows_with_coordinates(cache):
    _stub_anncsu(cache)
    with open(it.make_addresses(), encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    assert [(r["STREET"], r["NUMBER"], r["CITY"], r["COMMUNE"]) for r in rows] == [
        ("Via del Corso", "12", "Roma", "058091"), ("Via del Corso", "14a", "Roma", "058091"),
        ("Via Mazzini", "3", "Verona", "023091"), ("Via Garibaldi", "8r", "Genova", "010025")]
    assert (float(rows[0]["LON"]), float(rows[0]["LAT"])) == (12.4801, 41.9009)


def test_addresses_hold_out_two_communes(cache):
    from hah import address_points

    _stub_anncsu(cache)
    it.make_addresses()
    points, held = address_points.read_points(it.ADDRESS_POINTS, it.BBOX)
    assert held == 1 and {p[2] for p in points} == {"Roma", "Genova"}
    assert len(it.HOLD_OUT["COMMUNE"]) == 2


def test_postcodes_from_osm_then_geonames(cache, monkeypatch):
    dest = cache / it.OSM_POSTCODES
    dest.parent.mkdir(parents=True)
    dest.write_text("20121,9.19,45.47\n00118,12.51,41.89\n")
    (cache / "geonames").mkdir()
    with zipfile.ZipFile(cache / it.GEONAMES_IT.key, "w") as z:
        z.writestr("IT.txt", "IT\t20121\tMilano\tLombardia\t09\tMilano\tMI\t\t\t45.46\t9.19\t4\n"
                             "IT\t05018\tOrvieto\tUmbria\t10\tTerni\tTR\t\t\t42.718\t12.11\t4\n")
    rows = list(it.postcodes())
    assert [r[0] for r in rows] == ["20121", "00118", "05018"]


def test_italian_street_words_match_the_app():
    import re
    from pathlib import Path

    from hah.find import LANGUAGE_GENERIC

    ts = (Path(__file__).parents[2] / "app/src/geocode.ts").read_text(encoding="utf-8")
    block = ts[ts.index("  it: {"):]
    start = set(re.search(r'streetStart: words\(\s*"([a-z ]+)"', block).group(1).split())
    assert set(LANGUAGE_GENERIC["it"]) == start


# ---- neighbourhoods --------------------------------------------------------------------------------
def test_hilbert_runs_keep_neighbours_together_and_reach_the_minimum():
    # a 10 x 10 grid of sections of 100 people: runs of 15 sections, the short last one joined to the one before
    secs = [(f"s{x}-{y}", x * 0.001, y * 0.001, 100.0) for x in range(10) for y in range(10)]
    groups = zones_it.runs(secs, min_pop=1500)
    assert sum(len(g) for g in groups) == 100
    assert all(len(g) * 100 >= 1500 for g in groups)
    assert len(groups) == 6
    # each run is compact: its sections lie within a small box
    pos = {s[0]: (s[1], s[2]) for s in secs}
    for g in groups:
        xs, ys = [pos[s][0] for s in g], [pos[s][1] for s in g]
        assert (max(xs) - min(xs)) * (max(ys) - min(ys)) <= 0.009 * 0.009


def test_assign_keeps_small_communes_whole_and_splits_by_sub_communal_area():
    rows = [("a1", "1001", "", 0.0, 0.0, 500.0), ("a2", "1001", "", 0.001, 0.0, 500.0)]  # 1,000 people: one area
    rows += [(f"b{i}", "2002", "2002001" if i < 20 else "2002002", i * 0.001, 0.0, 200.0) for i in range(40)]
    out = zones_it.assign(rows, min_pop=1500)
    assert out["a1"] == out["a2"] == "1001"
    b = {out[f"b{i}"] for i in range(40)}
    assert all(code.startswith("2002-2002001-") for code in (out[f"b{i}"] for i in range(20)))
    assert all(code.startswith("2002-2002002-") for code in (out[f"b{i}"] for i in range(20, 40)))
    assert len(b) == 4  # 4,000 people in each half: two areas each


def test_age_standardised_ratios_and_index():
    rows = [{"SEZ21_ID": "1", "P17": 100, "P18": 0, "P19": 100, "P20": 0, "P101": 80},
            {"SEZ21_ID": "2", "P17": 0, "P18": 0, "P19": 100, "P20": 100, "P101": 120}]
    rates = {"15-24": 0.2, "25-34": 0.6, "35-54": 0.7, "55-64": 0.5}
    got = zones_it.calibrated(rows, zones_it.employed, zones_it.WORK_BANDS, rates)
    # scaled together so the national total comes out: 200 in work against 100 x 0.2 + 300 x 0.6 = 200
    assert abs(got["25-34"] - 0.6) < 1e-9 and abs(got["15-24"] - 0.2) < 1e-9
    rows[1]["P101"] = 20  # 100 in work against 200 expected: every rate halved
    halved = zones_it.calibrated(rows, zones_it.employed, zones_it.WORK_BANDS, rates)
    assert abs(halved["25-34"] - 0.3) < 1e-9 and abs(halved["55-64"] - 0.25) < 1e-9
    # a rate of 1 (a child's schooling) is a definition and stays; the others are scaled
    edu_rows = [{"SEZ21_ID": "1", "P16": 10, "P29": 100, "P86": 0, "P87": 60, "P88": 20}]
    filled = zones_it.calibrated(edu_rows, zones_it.low_education, zones_it.AGE_BANDS, zones_it.NATIONAL_RATES["low_education"])
    assert abs(filled["75+"] - 0.7) < 1e-9 and filled["9-14"] == 1.0
    assert zones_it.ratio(110, 100) > 1 > zones_it.ratio(90, 100)
    assert zones_it.ratio(0, 0) == 1.0


def test_the_index_ranks_hardship_and_income_by_commune():
    measures = {"low_education": {"1-a-1": 1.4, "1-a-2": 0.8, "2": 1.0},
                "degree": {"1-a-1": 0.5, "1-a-2": 1.5, "2": 1.0},
                "employment": {"1-a-1": 0.8, "1-a-2": 1.1, "2": 1.0}}
    r = zones_it.ranked(measures, {"1": 30000.0, "2": 18000.0})
    assert r["overall"]["1-a-2"] > r["overall"]["2"] > r["overall"]["1-a-1"]
    assert r["education"]["1-a-2"] > r["education"]["1-a-1"]
    assert r["income"]["1-a-1"] == r["income"]["1-a-2"] > r["income"]["2"]


def test_index_leaves_out_citizenship_and_households():
    for col in zones_it.COLUMNS:
        assert not col.startswith(("ST", "IT", "PF")), col
    m = zones_it.meta(10)
    assert [i["id"] for i in m["indicators"]] == ["overall", "education", "employment", "income"]
    assert m["nations"] == {"it": {"name": "Italy", "zones": 10}}


def test_read_mef_mean_income(tmp_path):
    header = "Anno di imposta;Codice catastale;Codice Istat Comune;Denominazione Comune;Reddito complessivo - Frequenza;Reddito complessivo - Ammontare in euro"
    p = tmp_path / "mef.zip"
    with zipfile.ZipFile(p, "w") as z:
        z.writestr("x.csv", (header + "\n2024;A001;028001;ABANO TERME;100;2500000\n2024;A002;001002;X;;\n").encode("latin-1"))
    assert zones_it.read_mef(p) == {"28001": 25000.0}


def test_homes_subito_on_the_map_idealista_area_links():
    assert it.LISTINGS == {"url": "https://listings.homearea.info", "channels": ["rent", "buy"], "source": "subito"}
    assert it.PORTALS == ["idealista"]
    assert all("{lat}" in h["url"] and "{lon}" in h["url"] and h["shape"] == "circle" for h in it.HOME_LINKS)
