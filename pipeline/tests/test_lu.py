"""The Luxembourg adapter. No network and no GDAL: every source is stubbed (CI has neither)."""

import json
from collections import Counter

import jsonschema
import pytest

from hah import manifest as manifest_mod
from hah.regions import lu
from hah.regions.country import PostcodeFormat
from hah.zones import build as zones_build
from hah.zones import lu as zones_lu
from hah.zones.canonical import CANONICAL
from hah.zones.index import HARDSHIP_LEVELS, INCOME_LEVELS


@pytest.fixture
def cache(tmp_path, monkeypatch):
    c = tmp_path / "cache"
    monkeypatch.setenv("HAH_CACHE", str(c))
    return c


@pytest.fixture
def few_communes(monkeypatch):
    """The fixtures have six communes, not a hundred."""
    monkeypatch.setattr(zones_lu, "MIN_COMMUNES", 4)
    monkeypatch.setattr(zones_lu, "MIN_JOINED", 5)


def _commune(name, lau2, canton, lon, lat, d=0.02):
    return {"type": "Feature", "properties": {"COMMUNE": name, "CANTON": canton, "DISTRICT": "Luxembourg", "LAU2": lau2},
            "geometry": {"type": "MultiPolygon", "coordinates": [[[[lon, lat], [lon + d, lat], [lon + d, lat + d], [lon, lat + d], [lon, lat]]]]}}


COMMUNES = [_commune("Luxembourg", "0304", "Luxembourg", 6.12, 49.60), _commune("Esch-sur-Alzette", "0204", "Esch-sur-Alzette", 5.97, 49.49),
            _commune("Niederanven", "0306", "Luxembourg", 6.24, 49.65), _commune("Redange/Attert", "0706", "Redange", 5.88, 49.76),
            _commune("Wiltz", "0807", "Wiltz", 5.93, 49.96), _commune("Käerjeng", "0104", "Capellen", 5.89, 49.58)]
# ACT's file: one object, a collection per level
LIMADMIN = {"cantons": {"type": "FeatureCollection", "features": [{"type": "Feature", "properties": {"CANTON": "Wiltz"}, "geometry": None}]},
            "communes": {"type": "FeatureCollection", "features": COMMUNES},
            "districts": {"type": "FeatureCollection", "features": []}, "pays": {"type": "FeatureCollection", "features": []}}

SALARY_HEAD = ("STRUCTURE,STRUCTURE_ID,STRUCTURE_NAME,ACTION,INDICATOR,Indicator,MUNICIPALITY,Municipality,FREQ,Frequency,"
               "TIME_PERIOD,Time period,OBS_VALUE,Observation value,NOTE_INDICATOR,Note,OBS_STATUS,Observation status,DECIMALS,Decimals")
RATE_HEAD = ("STRUCTURE,STRUCTURE_ID,STRUCTURE_NAME,ACTION,VARIABLE,Variable,SPECIFICATION,Specification,FREQ,Frequency,"
             "TIME_PERIOD,Time period,OBS_VALUE,Observation value,NOTE_SPECIFICATION_1,Note specification 1,OBS_STATUS,Observation status")


def _salaries(rows, indicator="M030"):
    """lustat's SDMX-CSV for DF_C1600: ``rows`` are (code, name, year, value)."""
    return SALARY_HEAD + "\n" + "".join(
        f"DATAFLOW,LU1:DF_C1600(1.1),Monthly salaries by municipality,I,{indicator},Median,{c},{n},A,Annual,{y},,{v},,,,,,0,Zero\n"
        for c, n, y, v in rows)


def _rates(rows, variable="C6"):
    return RATE_HEAD + "\n" + "".join(
        f'DATAFLOW,LU1:DF_X026(1.1),Employment and unemployment,I,{variable},Unemployment rate (in %),{c},{n},A,Annual,{y},,{v},,spec,"a, note",,\n'
        for c, n, y, v in rows)


SALARIES = _salaries([
    ("C580", "Luxembourg", 2024, 5800), ("C580", "Luxembourg", 2025, 6000.5),
    ("C290", "Esch-sur-Alzette", 2024, 3900), ("C290", "Esch-sur-Alzette", 2025, 4000),
    ("C700", "Niederanven", 2025, 7000), ("C760", "Redange-sur-Attert", 2025, 5000),
    ("C990", "Wiltz", 2025, 3500), ("C471", "Käerjeng", 2025, 5200),
    ("C050", "Bascharage", 2024, 4800), ("C050", "Bascharage", 2025, ""),   # merged into Käerjeng: no figure now
    ("C999", "Not specified", 2025, 4000),                                   # no such commune in the boundaries
])
RATES = _rates([
    ("CM11004", "Luxembourg", 2025, 6.5), ("CM03004", "Esch-sur-Alzette", 2025, 10.8), ("CM11006", "Niederanven", 2025, 3.0),
    ("CM08006", "Redange-sur-Attert", 2025, 4.5), ("CM06007", "Wiltz", 2025, 9.0), ("CM02004", "Käerjeng", 2025, 5.0),
    ("CM11004", "Luxembourg", 2024, 6.0),
    ("CT11", "Canton Luxembourg", 2025, 6.0), ("LU", "Grand Duchy of Luxembourg", 2025, 6.2),  # not communes
    ("CM99999", "Not specified", 2025, 50.0),
])


def _cached(cache, salaries=SALARIES, rates=RATES, boundaries=LIMADMIN):
    (cache / "lu").mkdir(parents=True, exist_ok=True)
    (cache / zones_lu.SALARIES.key).write_text("﻿" + salaries, encoding="utf-8")
    (cache / zones_lu.UNEMPLOYMENT.key).write_text(rates, encoding="utf-8")
    (cache / zones_lu.BOUNDARIES.key).write_text(json.dumps(boundaries), encoding="utf-8")


def test_region_config():
    r = lu.REGION
    assert (r["id"], r["name"], r["units"]) == ("lu", "Luxembourg", "metric") and "area" not in r
    w, s, e, n = r["bbox"]
    assert r["bbox"] == lu.BBOX == [5.59, 49.36, 6.67, 50.27]
    inside = {"Luxembourg": (6.1307, 49.6113), "Esch-sur-Alzette": (5.9779, 49.4999), "University of Luxembourg, Belval": (5.9490, 49.5044),
              "Vianden": (6.2098, 49.9346), "Clervaux": (6.0268, 50.0561), "L-1468 Kirchberg": (6.1499, 49.6238),
              "Schengen": (6.3667, 49.4700), "Troisvierges": (6.0010, 50.1210), "Echternach": (6.4217, 49.8117),
              "Rodange": (5.8400, 49.5470), "Rumelange (the south edge)": (6.0310, 49.4600),
              # the margin, about 10 km: where people commute in from
              "Arlon": (5.8160, 49.6830), "Trier Hbf": (6.6520, 49.7570), "Thionville": (6.1690, 49.3600),
              "Bastogne": (5.7160, 50.0030), "Bitburg": (6.5250, 49.9670)}
    for name, (lon, lat) in inside.items():
        assert w <= lon <= e and s <= lat <= n, name
    outside = {"Metz": (6.1757, 49.1193), "Saarbrücken": (6.9969, 49.2402), "Saarlouis": (6.7500, 49.3130), "Liège": (5.5797, 50.6326)}
    for name, (lon, lat) in outside.items():
        assert not (w <= lon <= e and s <= lat <= n), name
    c = lu.COUNTRY
    assert (c.profile, c.locale, c.timezone, c.holidays, c.basemap_max_zoom, c.language) == ("lu", "en-GB", "Europe/Luxembourg", "LU", 14, "fr")
    assert c.admin_levels == (2, 6, 8) and c.show_level == 8 and c.home == "Lëtzebuerg"
    assert c.country_names == ("Grand Duchy of Luxembourg", "Grand-Duché de Luxembourg", "LU")
    assert isinstance(c.postcode, PostcodeFormat)
    assert c.postcode.manifest() == {"pattern": r"(?:L[-\s]?)?\d{4}", "shard": 2, "position": "before-town", "label": "Postcode"}
    assert c.portals == ["athome"] and c.home_links == [] and c.listings is None
    assert c.osm[0].url == "https://download.geofabrik.de/europe/luxembourg-latest.osm.pbf" and c.osm[0].key == "osm/luxembourg-latest.osm.pbf"
    assert c.mode_labels == {"train": "Train & tram"}
    assert c.default_view["center"][0] > w and c.default_view["center"][1] < n


def test_module_exposes_the_build_steps():
    from hah.cli import STEPS

    for step in STEPS:
        assert callable(getattr(lu, f"build_{step}")), step


def test_indicators_are_canonical_and_plainly_worded():
    ids = [i.id for i in zones_lu.INDICATORS]
    assert ids == ["overall", "income", "employment"] and set(ids) <= set(CANONICAL)
    assert all(i.featured for i in zones_lu.INDICATORS)
    overall, income, employment = zones_lu.INDICATORS
    assert (overall.label, overall.chip) == ("Economic hardship", "Hardship")
    assert overall.scale == ("Most hardship", "Least hardship") and overall.ends == ("Anywhere", "Only the lowest-hardship areas")
    assert overall.levels == tuple(HARDSHIP_LEVELS) and income.levels == tuple(INCOME_LEVELS) and employment.levels is None
    assert "not an official index" in overall.help and "STATEC" in overall.help
    for ind in zones_lu.INDICATORS:
        assert "decile" not in ind.help.lower() and "median" not in ind.help.lower() and "quintile" not in ind.help.lower()
        assert "Luxembourg City counts as one area" in ind.help  # how coarse it is, said where it is read
    note = zones_lu.decile_note("2025")
    assert note.startswith("Ranked among Luxembourg's 100 communes") and "(2025)" in note
    assert "1 is the tenth with the most economic hardship, 10 the least" in note
    assert "Nothing finer is published" in note and "Luxembourg City (about 130,000 people) is a single area" in note
    assert "only measured inside Luxembourg" in zones_lu.COVERAGE_NOTE and "over the border" in zones_lu.COVERAGE_NOTE


def test_only_clean_measures_are_asked_for():
    """The salary and the unemployment rate, each one indicator of its table: nothing by age,
    sex, nationality or household type (the census tables), and not the 2017 official index,
    which counts single-parent households."""
    assert set(zones_lu.MEASURES) == {"median_salary", "unemployment"}
    assert zones_lu.MEASURES == {"median_salary": True, "unemployment": False}
    assert "DF_C1600,1.1/M030..A" in zones_lu.SALARIES.url and "DF_X026,1.1/C6..A" in zones_lu.UNEMPLOYMENT.url
    for src in (zones_lu.SALARIES, zones_lu.UNEMPLOYMENT, zones_lu.BOUNDARIES):
        assert "CENSUS" not in src.url and src.licence.startswith("CC0")
    text = json.dumps(zones_lu.meta(100, "2025")).lower()
    for word in ("single-parent", "single parent", "nationalit", "foreign", "household type", "age "):
        assert word not in text, word


def test_names_fold_and_alias():
    assert zones_lu.fold("Redange-sur-Attert") == "redange sur attert" and zones_lu.fold("Redange/Attert") == "redange attert"
    assert zones_lu.fold("Käerjeng") == "kaerjeng" and zones_lu.fold(" Esch-sur-Sûre ") == "esch sur sure"
    assert zones_lu.ALIASES[zones_lu.fold("Redange-sur-Attert")] == zones_lu.fold("Redange/Attert")


def test_readers_take_the_latest_full_year(cache, few_communes):
    _cached(cache)
    salaries, year = zones_lu.read_salaries()
    assert year == "2025"
    # 2024's figures, the merged commune without one, and nothing else, are left out
    assert salaries == {"luxembourg": 6000.5, "esch sur alzette": 4000.0, "niederanven": 7000.0, "redange attert": 5000.0,
                        "wiltz": 3500.0, "kaerjeng": 5200.0, "not specified": 4000.0}
    rates, year = zones_lu.read_unemployment()
    assert year == "2025" and "canton luxembourg" not in rates and "grand duchy of luxembourg" not in rates
    assert rates["esch sur alzette"] == 10.8 and rates["redange attert"] == 4.5 and len(rates) == 7
    by_code = zones_lu.by_code(rates, zones_lu.commune_features())
    assert by_code == {"0304": 6.5, "0204": 10.8, "0306": 3.0, "0706": 4.5, "0807": 9.0, "0104": 5.0}  # "Not specified" has no commune


def test_readers_refuse_another_indicator_and_a_thin_year(cache, few_communes):
    _cached(cache, salaries=_salaries([("C580", "Luxembourg", 2025, 9000)], indicator="M040"))  # the ninth decile, not the median
    with pytest.raises(ValueError, match="INDICATOR=M030"):
        zones_lu.read_salaries()
    _cached(cache, rates=_rates([("CM11004", "Luxembourg", 2025, 60000)], variable="C5"))  # the active population, not the rate
    with pytest.raises(ValueError, match="VARIABLE=C6"):
        zones_lu.read_unemployment()
    _cached(cache, salaries=_salaries([("C580", "Luxembourg", 2025, 6000), ("C290", "Esch-sur-Alzette", 2025, 4000)]))
    with pytest.raises(RuntimeError, match="no year with figures"):
        zones_lu.read_salaries()


def test_a_newer_year_with_few_figures_is_not_read(cache, few_communes):
    _cached(cache, salaries=SALARIES + "DATAFLOW,LU1:DF_C1600(1.1),x,I,M030,Median,C580,Luxembourg,A,Annual,2026,,6100,,,,,,0,Zero\n")
    salaries, year = zones_lu.read_salaries()
    assert year == "2025" and salaries["luxembourg"] == 6000.5


def test_boundaries_are_the_communes_collection(cache):
    _cached(cache)
    assert [f["properties"]["LAU2"] for f in zones_lu.commune_features()] == ["0304", "0204", "0306", "0706", "0807", "0104"]
    # the older plain FeatureCollection of communes reads too
    (cache / zones_lu.BOUNDARIES.key).write_text(json.dumps({"type": "FeatureCollection", "features": COMMUNES[:2]}))
    assert len(zones_lu.commune_features()) == 2
    (cache / zones_lu.BOUNDARIES.key).write_text(json.dumps({"cantons": LIMADMIN["cantons"]}))
    with pytest.raises(RuntimeError, match="no communes"):
        zones_lu.commune_features()


def test_ranking_runs_from_most_to_least_hardship():
    values = {"median_salary": {"a": 7000.0, "b": 5000.0, "c": 3500.0, "d": 5200.0},
              "unemployment": {"a": 3.0, "b": 4.5, "c": 9.0}}  # d has no rate
    r = zones_lu.ranked(values)
    assert set(r) == {"overall", "income", "employment"}
    assert "d" not in r["overall"] and "d" in r["income"] and "d" not in r["employment"]  # both measures, or no index
    assert r["overall"]["a"] > r["overall"]["b"] > r["overall"]["c"] == 1   # 10 is the least hardship
    assert r["income"]["a"] > r["income"]["d"] > r["income"]["b"] > r["income"]["c"] == 1  # 10 is the highest salary
    assert r["employment"]["a"] > r["employment"]["b"] > r["employment"]["c"] == 1  # 10 is the least unemployment


def test_build_zones_joins_the_figures_to_the_communes_by_name(cache, tmp_path, monkeypatch, few_communes):
    _cached(cache)
    monkeypatch.setattr(zones_lu, "fetch", lambda src: cache / src.key)
    written = []

    def fake_pmtiles(features, out):
        feats = list(features)
        written.extend(feats)
        return Counter(f["properties"]["nat"] for f in feats)

    monkeypatch.setattr(zones_build, "write_pmtiles", fake_pmtiles)
    meta = lu.build_zones(tmp_path)
    by_code = {f["properties"]["c"]: f["properties"] for f in written}
    assert set(by_code) == {"0304", "0204", "0306", "0706", "0807", "0104"}
    for props in by_code.values():
        assert set(props) == {"c", "n", "nat", "overall", "income", "employment"} and props["nat"] == "lu"
    assert by_code["0706"]["n"] == "Redange/Attert"  # found through the alias, named as the boundary file names it
    # Niederanven: the highest salary and the lowest unemployment; Wiltz and Esch at the other end
    order = sorted(by_code, key=lambda c: by_code[c]["overall"])
    assert order[-1] == "0306" and set(order[:2]) == {"0204", "0807"}
    assert by_code["0306"]["income"] == max(p["income"] for p in by_code.values())
    assert by_code["0807"]["income"] == 1 and by_code["0204"]["employment"] == 1
    assert meta["nations"] == {"lu": {"name": "Luxembourg", "zones": 6}}
    saved = json.loads((tmp_path / "zones-meta.json").read_text())
    assert saved == meta and [i["id"] for i in saved["indicators"]] == ["overall", "income", "employment"]
    assert saved["indicators"][0]["words"]["levels"] == HARDSHIP_LEVELS and saved["indicators"][1]["words"]["levels"] == INCOME_LEVELS
    assert saved["indicators"][0]["words"]["chip"] == "Hardship" and all(i["featured"] for i in saved["indicators"])
    assert "(2025)" in saved["decileNote"] and "only measured inside Luxembourg" in saved["coverageNote"]
    assert [s["licence"] for s in saved["sources"]] == ["CC0 (as catalogued on data.public.lu)"] * 2 + ["CC0"]
    assert saved["sources"][0]["name"].endswith(", 2025")


def test_build_zones_fails_when_names_stop_matching(cache, tmp_path, monkeypatch, few_communes):
    _cached(cache, rates=RATES.replace("Niederanven", "Nidderaanwen").replace("Wiltz", "Wolz"))
    monkeypatch.setattr(zones_lu, "fetch", lambda src: cache / src.key)
    monkeypatch.setattr(zones_build, "write_pmtiles", lambda features, out: pytest.fail("nothing should be written"))
    with pytest.raises(RuntimeError, match=r"only 4 of 6 communes.*Niederanven.*Wiltz.*ALIASES"):
        lu.build_zones(tmp_path)


REGISTER = ("﻿rue;numero;localite;code_postal;id_caclr_rue;id_caclr_bat;lat_wgs84;lon_wgs84;coord_est_luref;coord_nord_luref;id_geoportail;commune;lau2\n"
            "Rue Erasme;13;Luxembourg;1468;6802;1;49.6238;6.1499;78823.1;76381.9;a;Luxembourg;0304\n"
            "Place de l'Université;2A;Esch-sur-Alzette;4365;8032;2;49.504383910974475;5.949024513857065;64130.7;63317.3;b;Esch-sur-Alzette;0204\n"
            "Kaesfurterstrooss;20;Hupperdange;9755;7984;3;50.0949;6.0629;72473.0;128979.7;c;Clervaux;0501\n"
            "Maison;;Lieler;9972;1;4;50.1240;6.1100;1;1;d;Clervaux;0501\n"                      # no number
            "Grand-Rue;57;Ettelbruck;9050;2;5;49.8470;6.1040;1;1;e;Ettelbruck;0605\n"          # held out
            "Duarrefstrooss;4;Boevange;9740;3;6;50.0480;5.9280;1;1;f;Wincrange;0502\n"         # held out
            "Um Bierg;1-3;Schengen;5445;4;7;49.4700;6.3667;1;1;g;Schengen;0711\n"
            "Rue de Nulle Part;1;Ailleurs;9999;5;8;48.9000;6.1000;1;1;h;Nowhere;9999\n")       # outside the box


def _register(cache):
    path = cache / lu.ADDRESSES.key
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(REGISTER, encoding="utf-8")


def test_address_register(cache):
    from hah import address_points

    ap = lu.ADDRESS_POINTS
    assert ap.schema == "csv" and ap.delimiter == ";" and ap.source.licence == "CC0" and not ap.title_case and not ap.title_city
    assert ap.hold_out == {"lau2": frozenset({"0605", "0502"})}  # Ettelbruck and Wincrange
    assert ap.columns["city"] == "localite" and ap.columns["lon"] == "lon_wgs84" and ap.columns["lat"] == "lat_wgs84"
    _register(cache)
    points, held = address_points.read_points(ap, lu.BBOX)
    assert held == 2
    assert points == [("Rue Erasme", "13", "Luxembourg", "1468", 6.1499, 49.6238),
                      ("Place de l'Université", "2A", "Esch-sur-Alzette", "4365", 5.94902, 49.50438),
                      ("Kaesfurterstrooss", "20", "Hupperdange", "9755", 6.0629, 50.0949),
                      ("Um Bierg", "1-3", "Schengen", "5445", 6.3667, 49.47)]


def test_postcodes_come_from_the_register_held_out_communes_too(cache):
    from hah.geocode import pattern_key

    _register(cache)
    rows = sorted(lu.postcodes())
    digits = [r[0] for r in rows if not r[0].startswith("L")]
    assert digits == ["1468", "4365", "5445", "9050", "9740", "9755"]  # 9972 has no numbered address; 9999 is outside
    # each is filed again with its "L": "L-1468" is looked up as "L1468"
    assert sorted(r[0] for r in rows if r[0].startswith("L")) == [f"L{d}" for d in digits]
    assert all(code == pattern_key(code) for code, _, _ in rows)
    assert rows[0] == ("1468", 6.1499, 49.6238)


DATASET = {"license": "cc-by", "resources": [
    {"title": "gtfs-20261125-20261231.zip", "format": "zip", "last_modified": "2026-11-26T05:49:27+00:00",
     "url": "https://download.data.public.lu/resources/horaires-et-arrets-des-transport-publics-gtfs/20261126-054921/gtfs-20261125-20261231.zip"},
    {"title": "gtfs-20261202-20270702.zip", "format": "zip", "last_modified": "2026-12-03T06:27:41+00:00", "filesize": 20453840,
     "url": "https://download.data.public.lu/resources/horaires-et-arrets-des-transport-publics-gtfs/20261203-062736/gtfs-20261202-20270702.zip"},
    {"title": "Documentation", "format": "pdf", "last_modified": "2026-12-05T00:00:00+00:00", "url": "https://example.org/doc.pdf"},
]}


class _Session:
    def __init__(self, answer=DATASET):
        self.calls, self.answer = [], answer

    def get(self, url, headers=None, timeout=None):
        self.calls.append(url)
        answer = self.answer

        class Reply:
            def raise_for_status(self):
                pass

            def json(self):
                return answer

        return Reply()


def test_the_feed_is_the_newest_weekly_file(cache):
    assert lu.newest_gtfs(DATASET)["title"] == "gtfs-20261202-20270702.zip"  # not the older file, not the newer PDF
    with pytest.raises(RuntimeError, match="no GTFS zip"):
        lu.newest_gtfs({"resources": [DATASET["resources"][2]]})
    s = _Session()
    src = lu.gtfs_source(session=s)
    assert s.calls == [lu.GTFS_DATASET] and src.key == "transit/lu/lu-gtfs.zip" and src.licence.startswith("CC BY")
    assert src.url.endswith("/20261203-062736/gtfs-20261202-20270702.zip")
    assert json.loads((cache / "transit/lu/lu-gtfs.json").read_text())["title"] == "gtfs-20261202-20270702.zip"


def test_a_cached_feed_asks_nobody(cache, monkeypatch):
    (cache / "transit/lu").mkdir(parents=True)
    (cache / lu.GTFS_KEY).write_bytes(b"PK")
    s = _Session()
    src = lu.gtfs_source(session=s)
    assert s.calls == [] and src.key == lu.GTFS_KEY
    monkeypatch.setattr(lu, "gtfs_source", lambda: src)
    got = lu.feeds()
    assert [f.id for f in got] == ["lu-gtfs"] and not got[0].coach and got[0].timezone is None and got[0].source is src


def test_build_manifest(tmp_path):
    (tmp_path / "roads").mkdir()
    (tmp_path / "basemap").mkdir()
    (tmp_path / "zones-meta.json").write_text(json.dumps(zones_lu.meta(100, "2025")))
    (tmp_path / "roads/roads-meta.json").write_text(json.dumps({
        "walk": {"z": 12, "maxSpeedMs": 1.34}, "cycle": {"z": 11, "maxSpeedMs": 4.4}, "drive": {"z": 10, "maxSpeedMs": 34.7}}))
    (tmp_path / "basemap/basemap-meta.json").write_text(json.dumps(
        {"file": "basemap/lu.pmtiles", "glyphs": "basemap/fonts/{fontstack}/{range}.pbf", "sprite": "basemap/sprites/v4", "maxzoom": 14}))
    m = lu.build_manifest(tmp_path)
    jsonschema.validate(m, manifest_mod.SCHEMA)
    assert (m["id"], m["name"], m["units"], m["locale"]) == ("lu", "Luxembourg", "metric", "en-GB")
    assert m["bbox"] == lu.BBOX and "area" not in m
    assert m["geocode"]["postcode"] == "pattern" and m["geocode"]["language"] == "fr"
    assert m["geocode"]["countryNames"] == ["Grand Duchy of Luxembourg", "Grand-Duché de Luxembourg", "LU"]
    assert m["geocode"]["postcodeFormat"] == {"pattern": r"(?:L[-\s]?)?\d{4}", "shard": 2, "position": "before-town", "label": "Postcode"}
    assert m["portals"] == ["athome"] and "homeLinks" not in m and "listings" not in m
    assert m["modes"]["train"]["label"] == "Train & tram"
    assert [i["id"] for i in m["zones"]["indicators"]] == ["overall", "income", "employment"]
    texts = " ".join(a["text"] for a in m["attribution"])
    assert "STATEC" in texts and "doesn't endorse" in texts and "BD-Adresses" in texts and "OpenStreetMap" in texts
    assert "Administration des transports publics" in texts and "GeoNames" not in texts
