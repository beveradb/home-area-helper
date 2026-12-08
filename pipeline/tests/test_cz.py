"""The Czechia adapter. No network and no GDAL: every source is stubbed (CI has neither)."""

import csv
import importlib.util
import json
import re
from collections import Counter
from pathlib import Path

import jsonschema
import pytest

from hah import manifest as manifest_mod
from hah.regions import cz
from hah.regions.country import PostcodeFormat
from hah.sources import ManualDownloadRequired
from hah.zones import build as zones_build
from hah.zones import cz as zones_cz
from hah.zones.canonical import CANONICAL


@pytest.fixture
def cache(tmp_path, monkeypatch):
    c = tmp_path / "cache"
    monkeypatch.setenv("HAH_CACHE", str(c))
    return c


# ---- a tiny census ---------------------------------------------------------------------------
# code: (level, name, people 15+, none, basic, degree, education not stated, labour force, unemployed,
#        employed by occupation group 1..9 (three numbers: groups 1-7 together, 8, 9), occupation not stated)
AREAS = {
    "567337": ("43", "Obrnice", 1100, 30, 420, 20, 100, 500, 120, (150, 90, 70), 60),     # the most hardship on every measure
    "588024": ("43", "Telč", 4000, 10, 500, 600, 200, 2000, 80, (1300, 250, 120), 200),
    "539139": ("43", "Černošice", 5000, 5, 400, 2100, 300, 3000, 60, (2500, 60, 40), 300),  # the least
    "500054": ("44", "Praha 1", 20000, 60, 1300, 7900, 2100, 14000, 640, (10800, 290, 270), 2300),  # a borough
    "546224": ("44", "Poruba", 50000, 100, 6500, 9500, 3000, 27000, 1800, (19000, 2000, 1700), 2500),  # a borough of Ostrava
    "554782": ("43", "Praha", 1100000, 3000, 110000, 360000, 90000, 640000, 30000, (480000, 30000, 25000), 80000),  # split: its boroughs stand for it
    "554821": ("43", "Ostrava", 240000, 900, 40000, 40000, 15000, 130000, 12000, (90000, 12000, 10000), 12000),     # split too
    "531111": ("43", "Vysoká Lhota", 15, 0, 4, 1, 1, 8, 1, (5, 1, 1), 1),                  # too few people for any rate
    "532222": ("43", "Malá Ves", 60, 1, 14, 5, 4, 12, 2, (15, 6, 4), 3),                   # no labour force to speak of
}
EDU_CODES = {"none": ("1294", "001", "Bez vzdělání"), "basic": ("5784", "117", "Základní vč. neukončeného"),
             "degree": ("5784", "109", "Vysokoškolské"), "not_stated": ("1294", "900", "Nezjištěno")}


def _table(path, dimension, rows, sexes=False):
    """A census table in ČSÚ's long form. ``rows``: (value, dimension list, dimension code, text, level, code, name[, sex])."""
    cols = ["idhod", "hodnota", "ukaz_kod", f"{dimension}_cis", f"{dimension}_kod"] + (["pohlavi_cis", "pohlavi_kod"] if sexes else []) + \
           ["uzemi_cis", "uzemi_kod", "sldb_rok", "sldb_datum", "ukaz_txt", f"{dimension}_txt"] + (["pohlavi_txt"] if sexes else []) + ["uzemi_txt"]
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, quoting=csv.QUOTE_ALL)
        w.writerow(cols)
        for i, (value, cis, kod, txt, level, code, name, *sex) in enumerate(rows):
            sex = sex[0] if sex else ""
            w.writerow([i, value, "3162", cis, kod] + (["102" if sex else "", sex] if sexes else []) +
                       [level, code, "2021", "2021-03-26", "Počet obyvatel", txt] + ([{"": "", "1": "muž", "2": "žena"}[sex]] if sexes else []) + [name])


def _write_census(cache):
    edu, act, occ = [], [], []
    for code, (level, name, adults, none, basic, degree, edu_ns, force, jobless, (skilled, operators, elementary), occ_ns) in AREAS.items():
        edu.append((adults, "", "", "", level, code, name))
        for key, value in (("none", none), ("basic", basic), ("degree", degree), ("not_stated", edu_ns)):
            edu.append((value, *EDU_CODES[key], level, code, name))
        edu.append((adults - none - basic - degree - edu_ns, "5784", "105", "Střední vč. vyučení (bez maturity)", level, code, name))
        for sex, share in (("", 1), ("1", 0.5), ("2", 0.5)):  # both sexes, then each: only the first is read
            act.append((int(force * share), "3249", "53", "Pracovní síla", level, code, name, sex))
            act.append((int(jobless * share), "3249", "52", "Nezaměstnaní", level, code, name, sex))
            act.append((int((force - jobless) * share), "3249", "51", "Zaměstnaní", level, code, name, sex))
            act.append((999, "3072", "6", "Nepracující důchodci", level, code, name, sex))  # pensioners: age, never read
            occ.append((int(skilled * share), "5705", "2", "Specialisté", level, code, name, sex))
            occ.append((int(operators * share), "5705", "8", "Obsluha strojů a zařízení, montéři", level, code, name, sex))
            occ.append((int(elementary * share), "5705", "9", "Pomocní a nekvalifikovaní pracovníci", level, code, name, sex))
            occ.append((int(occ_ns * share), "5705", "9999", "nezjištěno", level, code, name, sex))
    edu.append((8000000, "", "", "", "97", "19", "Česko"))  # the state, a region, a district: other levels
    edu.append((90000, "", "", "", "101", "40428", "Jihlava"))
    act.append((5000000, "3249", "53", "Pracovní síla", "100", "3018", "Hlavní město Praha", ""))
    _table(cache / zones_cz.EDUCATION.key, "vzdelani", edu)
    _table(cache / zones_cz.ACTIVITY.key, "aktivita", act, sexes=True)
    _table(cache / zones_cz.OCCUPATION.key, "klasif", occ, sexes=True)


def _square(lon, lat, d=0.01):
    return {"type": "MultiPolygon", "coordinates": [[[[lon, lat], [lon + d, lat], [lon + d, lat + d], [lon, lat + d], [lon, lat]]]]}


def _boundary(code, name, lon, lat):
    return {"type": "Feature", "properties": {"KOD": code, "NAZEV": name}, "geometry": _square(lon, lat)}


BOUNDARIES = [
    _boundary("567337", "Obrnice", 13.69, 50.50),
    _boundary("588024", "Telč", 15.45, 49.18),
    _boundary("539139", "Černošice", 14.32, 49.96),
    _boundary("500054", "Praha 1", 14.42, 50.09),
    _boundary("546224", "Poruba (Ostrava)", 18.17, 49.83),
    _boundary("531111", "Vysoká Lhota", 15.0, 49.4),
    _boundary("532222", "Malá Ves", 15.1, 49.5),
    _boundary("555555", "Hradiště", 13.1, 50.2),  # a military area: a boundary with no census row
]


def _rates(cache):
    _write_census(cache)
    return zones_cz.census_rates()


# ---- the region ------------------------------------------------------------------------------
def test_region_config():
    r = cz.REGION
    assert (r["id"], r["name"], r["units"]) == ("cz", "Czechia", "metric") and r["defaultView"] == {"center": [15.4, 49.8], "zoom": 7}
    assert r["bbox"] == [11.71, 48.29, 19.23, 51.31] == cz.BBOX and r["area"] == cz.AREA and len(cz.AREA) == 48
    inside = cz.COUNTRY.within
    for name, (lon, lat) in {"Prague": (14.421, 50.088), "Brno": (16.608, 49.195), "Masaryk University": (16.605, 49.199),
                             "Telč": (15.453, 49.184), "Ostrava": (18.29, 49.84), "Plzeň": (13.38, 49.75), "Aš": (12.19, 50.22),
                             "Jablunkov": (18.76, 49.58), "Šluknov": (14.45, 51.0), "Vyšší Brod": (14.31, 48.62),
                             "Břeclav": (16.88, 48.76), "Petrov nad Desnou 788 14": (17.04, 50.0),
                             # just over the border: people commute across it
                             "Zittau": (14.81, 50.9), "Cieszyn": (18.63, 49.75), "Gmünd": (14.98, 48.77),
                             "Linz": (14.29, 48.31)}.items():
        assert inside(lon, lat), name
    for name, (lon, lat) in {"Vienna": (16.37, 48.21), "Dresden": (13.74, 51.05), "Munich": (11.58, 48.14), "Wrocław": (17.03, 51.11),
                             "Kraków": (19.94, 50.06), "Bratislava": (17.11, 48.15), "Nuremberg": (11.08, 49.45), "Katowice": (19.02, 50.26),
                             "Passau": (13.43, 48.57), "Regensburg": (12.1, 49.02)}.items():
        assert not inside(lon, lat), name
    c = cz.COUNTRY
    assert (c.profile, c.locale, c.units, c.timezone, c.holidays, c.basemap_max_zoom) == ("cz", "en-GB", "metric", "Europe/Prague", "CZ", 13)
    assert c.basemap_outline == ("CZE", (12.0, 48.4, 19.0, 51.2)) and c.basemap_bands == ()
    # the country's own level is among them, or every place would count as abroad
    assert c.admin_levels == (2, 4, 5, 8) and c.show_level == 5 and c.home == "Česko"
    assert c.country_names == ("Czechia", "Czech Republic", "Česko", "Cesko", "Česká republika", "CZ")
    assert c.language == "cs"
    assert c.osm[0].url == "https://download.geofabrik.de/europe/czech-republic-latest.osm.pbf"
    assert c.osm[0].key == "osm/czech-republic-latest.osm.pbf"
    assert c.mode_labels == {"train": "Train, metro & tram"}
    ap = c.address_points
    assert ap.schema == "csv" and ap.source.key == "cz/ruian-addresses.csv" and ap.source.licence == "CC BY 4.0"
    assert ap.hold_out == {"OBEC": frozenset({"549240", "546615"})} and "make_ruian_csv.py" in ap.source.manual


def test_module_exposes_the_build_steps():
    from hah.cli import STEPS

    for step in STEPS:
        assert callable(getattr(cz, f"build_{step}")), step


def test_postcode_format():
    fmt = cz.COUNTRY.postcode
    assert isinstance(fmt, PostcodeFormat)
    assert fmt.manifest() == {"pattern": r"\d{3}\s?\d{2}", "shard": 2, "position": "before-town", "label": "Postcode"}
    whole = re.compile(fmt.pattern)
    for good in ("110 00", "11000", "602 00", "788 14"):
        assert whole.fullmatch(good), good
    for bad in ("1100", "110 000", "11 000", "AB1 2CD"):
        assert not whole.fullmatch(bad), bad


def test_homes_are_sreality_box_links():
    c = cz.COUNTRY
    assert c.portals == [] and c.listings["source"] == "sreality"
    assert [h["name"] for h in c.home_links] == ["Sreality: flats to rent", "Sreality: houses to rent", "Sreality: flats for sale",
                                                 "Sreality: houses for sale"]
    assert all(h["shape"] == "box" for h in c.home_links)
    assert c.home_links[0]["url"] == ("https://www.sreality.cz/hledani/pronajem/byty?lat-min={south}&lat-max={north}"
                                      "&lon-min={west}&lon-max={east}")
    assert [h["url"].split("?")[0].split("/hledani/")[1] for h in c.home_links] == ["pronajem/byty", "pronajem/domy", "prodej/byty", "prodej/domy"]
    for h in c.home_links:  # only placeholders the app fills in (roughLink in engine/src/portals.ts)
        assert set(re.findall(r"\{(\w+)\}", h["url"])) == {"south", "north", "west", "east"}
        assert "lat_min" not in h["url"]  # with underscores the page ignores the box


# ---- timetables ------------------------------------------------------------------------------
CATALOGUE_COLUMNS = ["id", "data_type", "location.country_code", "redirect.id", "status", "provider", "name",
                     "location.bounding_box.minimum_latitude", "location.bounding_box.maximum_latitude",
                     "location.bounding_box.minimum_longitude", "location.bounding_box.maximum_longitude",
                     "urls.latest", "urls.direct_download", "urls.license", "urls.authentication_type"]


def _catalogue(cache, rows):
    path = cache / "transit/feeds_v2.csv"
    path.parent.mkdir(parents=True)
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(CATALOGUE_COLUMNS)
        for fid, country, status, provider, (s, n, we, e) in rows:
            w.writerow([fid, "gtfs", country, "", status, provider, "", s, n, we, e, f"https://files.mobilitydatabase.org/{fid}/latest.zip",
                        "https://example.org/gtfs.zip", "", "0"])


def test_feeds_are_the_national_registers_the_integrated_systems_the_catalogue_and_flixbus(cache):
    _catalogue(cache, [
        ("mdb-767", "CZ", "active", "Prazska integrovana doprava (PID)", (49.5, 50.6, 13.4, 15.6)),      # read from pid.cz
        ("mdb-2155", "CZ", "active", "Integrated Transit System of the South Moravian Region", (48.6, 49.6, 15.5, 17.6)),
        ("mdb-2904", "CZ", "active", "Czech national bus feed JDF", (48.5, 51.1, 12.0, 18.9)),            # a dead link's old copy
        ("mdb-1901", "CZ", "active", "Dopravní podnik města Olomouce, a. s.", (49.5, 49.7, 17.1, 17.4)),
        ("tld-7926", "CZ", "active", "Plzeňské městské dopravní podniky a.s.", (49.6, 49.8, 13.2, 13.5)),
        ("mdb-1902", "CZ", "inactive", "Dopravní podnik měst Liberce a Jablonce nad Nisou", (50.6, 50.8, 14.9, 15.2)),
        ("mdb-1078", "CZ", "active", "Entur", (48.9, 71.2, 4.5, 31.1)),      # all Norway, filed under CZ: 570 MB, nothing here
        ("mdb-999", "SK", "active", "Bratislava", (48.0, 48.3, 16.9, 17.3)),
    ])
    feeds = cz.feeds()
    assert [f.id for f in feeds] == ["czptt", "jdf", "pid", "idsjmk", "idzk", "mdb-1901", "tld-7926", "flix-eu"]
    by_id = {f.id: f for f in feeds}
    assert [f.id for f in feeds if f.coach] == ["flix-eu"] and all(f.timezone is None for f in feeds)
    assert by_id["czptt"].source.url == "https://motis.obehy.cz/get-feeds/cz-czptt-gtfs.zip"
    assert by_id["jdf"].source.url == "https://motis.obehy.cz/get-feeds/cz-jdf-filtered-gtfs.zip"
    assert "CC0-1.0 as catalogued by Transitous" in by_id["czptt"].source.licence and "states no licence" in by_id["jdf"].source.licence
    assert by_id["pid"].source.url == "https://data.pid.cz/PID_GTFS.zip" and by_id["pid"].source.licence.startswith("CC BY")
    assert by_id["idsjmk"].source.url.startswith("https://www.arcgis.com/sharing/rest/content/items/379d2e9a")
    assert by_id["idzk"].source.licence.startswith("not stated")
    assert by_id["idzk"].source.url == "https://dataportal-files.bileto.net/id-zk-all.zip"  # not the copy cut to a week
    assert by_id["tld-7926"].source.url == "https://files.mobilitydatabase.org/tld-7926/latest.zip"
    assert by_id["tld-7926"].source.key == "transit/cz/tld-7926.zip" and by_id["czptt"].source.key == "transit/cz/czptt.zip"
    # FlixBus has no Czech file (403): its Europe-wide one, shared with the other countries' builds
    assert by_id["flix-eu"].source.url == "https://gtfs.gis.flix.tech/gtfs_generic_eu.zip"
    assert cz.COUNTRY.feeds is cz.feeds


# ---- the neighbourhood measure ---------------------------------------------------------------
def test_indicators_are_canonical_and_plainly_worded():
    ids = [i.id for i in zones_cz.INDICATORS]
    assert ids == ["overall", "education", "employment"] and set(ids) <= set(CANONICAL)
    assert all(i.featured for i in zones_cz.INDICATORS)
    overall = zones_cz.INDICATORS[0]
    assert (overall.label, overall.chip) == ("Economic hardship", "Hardship")
    assert overall.scale == ("Most hardship", "Least hardship") and overall.ends == ("Anywhere", "Only the lowest-hardship areas")
    assert [lv["label"] for lv in overall.levels] == ["Any", "Avoid the highest 30%", "Lower half", "Lowest 30%", "Lowest 10%"]
    for i in zones_cz.INDICATORS:
        text = i.help.lower()
        assert "decile" not in text and "quintile" not in text and "social exclusion" not in text, i.id
        assert "czech statistical office" in text, i.id
    assert zones_cz.EDUCATION.licence == zones_cz.ACTIVITY.licence == zones_cz.OCCUPATION.licence == zones_cz.BOUNDARIES.licence == "CC BY 4.0"
    assert "1 is the tenth with the most economic hardship, 10 the least" in zones_cz.DECILE_NOTE
    assert "every other town or city is one area" in zones_cz.DECILE_NOTE  # said plainly: Olomouc is one area
    assert "only measured in Czechia" in zones_cz.COVERAGE_NOTE and "border" in zones_cz.COVERAGE_NOTE


def test_only_the_three_clean_tables_are_sources():
    """Nothing about age, nationality, citizenship, religion, language, birthplace, marital status
    or households is downloaded: the reader's sources are education, activity and occupation."""
    names = [s.url.rsplit("/", 1)[-1].split(".csv")[0] for s in (zones_cz.EDUCATION, zones_cz.ACTIVITY, zones_cz.OCCUPATION)]
    assert names == ["sldb2021_vzdelani", "sldb2021_aktivita_pohlavi", "sldb2021_klasif_pohlavi"]
    module = Path(zones_cz.__file__).read_text(encoding="utf-8")
    urls = re.findall(r'_census\("(sldb2021_\w+)"', module)
    assert sorted(urls) == sorted(names)
    for protected in ("narodnost", "obcanstvi", "vira", "jazyk", "stav", "vek", "pocetdeti", "domacnosti", "bydlnaroz"):
        assert not any(protected in u for u in urls), protected
    assert set(zones_cz.OVERALL) == {"unemployment", "basic_schooling", "no_degree", "routine_work"}  # no tenure, no overcrowding


def test_tables_are_read_for_both_sexes_and_the_two_levels_only(cache):
    _write_census(cache)
    act = zones_cz.read_table(cache / zones_cz.ACTIVITY.key, "aktivita", {"52", "53"})
    assert act["567337"] == {"53": 500.0, "52": 120.0}  # the both-sexes rows, not the men's or women's 250 and 60
    assert "3018" not in act and set(act) == set(AREAS)  # a region's row is not an area
    assert all(set(v) <= {"52", "53"} for v in act.values())  # pensioners ("6") are never read
    edu = zones_cz.read_table(cache / zones_cz.EDUCATION.key, "vzdelani", {"", "001", "117", "109", "900"})
    assert edu["588024"] == {"": 4000.0, "001": 10.0, "117": 500.0, "109": 600.0, "900": 200.0}
    assert "19" not in edu and "40428" not in edu


def test_rates_leave_out_not_stated_small_denominators_and_the_split_cities(cache):
    r = _rates(cache)
    a = "567337"
    assert r["unemployment"][a] == pytest.approx(120 / 500)  # of the labour force
    assert r["basic_schooling"][a] == pytest.approx(450 / 1000)  # none and basic; "not stated" is out of the denominator
    assert r["no_degree"][a] == pytest.approx(980 / 1000)
    assert r["routine_work"][a] == pytest.approx(160 / 310)  # of those whose occupation is known
    assert all("531111" not in v for v in r.values())  # every denominator under 20: missing, not zero
    assert "532222" not in r["unemployment"] and "532222" in r["no_degree"] and "532222" in r["routine_work"]
    for city in ("554782", "554821"):  # Prague and Ostrava: their boroughs stand for them
        assert all(city not in v for v in r.values())
    assert "500054" in r["unemployment"] and "546224" in r["routine_work"]
    assert set(r) == set(zones_cz.OVERALL)


def test_ranking_puts_the_least_hardship_at_ten(cache):
    ranked = zones_cz.rank(_rates(cache))
    assert set(ranked) == {"overall", "education", "employment"}
    o = ranked["overall"]
    # six areas are ranked, so the top one is in the ninth tenth: what matters is the direction
    assert o["567337"] == 1 and o["539139"] == max(o.values()) == 9
    assert o["567337"] < o["588024"] < o["539139"] and o["567337"] < o["546224"] < o["500054"]
    assert ranked["education"]["567337"] == 1 and ranked["employment"]["567337"] == 1
    assert ranked["employment"]["539139"] == max(ranked["employment"].values())
    assert all("531111" not in v for v in ranked.values())  # no figure at all
    assert "532222" in o and "532222" not in ranked["employment"]  # three of four measures
    assert all("554782" not in v for v in ranked.values())
    assert all(1 <= d <= 10 for v in ranked.values() for d in v.values())


def test_borough_names_say_their_city():
    assert zones_cz.borough_name("Praha 1", "Praha") == "Praha 1"
    assert zones_cz.borough_name("Brno-střed", "Brno") == "Brno-střed"
    assert zones_cz.borough_name("Poruba", "Ostrava") == "Poruba (Ostrava)"
    assert zones_cz.borough_name("Slezská Ostrava", "Ostrava") == "Slezská Ostrava"
    assert zones_cz.borough_name("Liberec (nečleněné město)", "Liberec") == "Liberec (nečleněné město)"
    assert len(zones_cz.SPLIT_CITIES) == 8 and zones_cz.SPLIT_CITIES["554782"] == "Praha"
    assert zones_cz.AREAS == 6254 - len(zones_cz.SPLIT_CITIES) + zones_cz.BOROUGHS == 6388


def test_a_layer_is_cached_once(cache, monkeypatch):
    """A layer already in the cache is not asked for again (and nothing is read from the network)."""
    shp = cache / "cz/ruian-shp/554782/MOMC_P.shp"
    shp.parent.mkdir(parents=True)
    shp.write_bytes(b"shp")
    monkeypatch.setattr(zones_cz, "_Ranged", lambda url: pytest.fail("the network was asked"))
    assert zones_cz.fetch_layer(f"{zones_cz.RUIAN_SHP}/obec/epsg-5514/554782.zip", "MOMC_P") == shp
    assert zones_cz.BOUNDARIES.url == "https://services.cuzk.gov.cz/shp/stat/epsg-5514/1.zip"


def test_build_zones_joins_the_index_to_municipalities_and_boroughs(cache, tmp_path, monkeypatch):
    _write_census(cache)
    lines = cache / "cz/zone-boundaries.geojsonseq"  # cached: nothing is downloaded, and ogr2ogr isn't run
    lines.write_text("\n".join(json.dumps(f, ensure_ascii=False) for f in BOUNDARIES) + "\n", encoding="utf-8")
    monkeypatch.setattr(zones_cz, "fetch_layer", lambda *a, **k: pytest.fail("the network was asked"))
    written = []

    def fake_pmtiles(features, out):
        feats = list(features)
        written.extend(feats)
        return Counter(f["properties"]["nat"] for f in feats)

    monkeypatch.setattr(zones_build, "write_pmtiles", fake_pmtiles)
    meta = cz.build_zones(tmp_path)
    by_code = {f["properties"]["c"]: f["properties"] for f in written}
    # not the tiny village, the military area, nor the split cities
    assert set(by_code) == {"567337", "588024", "539139", "500054", "546224", "532222"}
    assert by_code["567337"] == {"c": "567337", "n": "Obrnice", "nat": "cz", "overall": 1, "education": 1, "employment": 1}
    assert by_code["539139"]["overall"] == 9 and by_code["546224"]["n"] == "Poruba (Ostrava)"
    assert "employment" not in by_code["532222"]
    assert set().union(*by_code.values()) == {"c", "n", "nat", "overall", "education", "employment"}
    assert meta["nations"] == {"cz": {"name": "Czechia", "zones": 6}}
    saved = json.loads((tmp_path / "zones-meta.json").read_text())
    assert saved == meta and [i["id"] for i in saved["indicators"]] == ["overall", "education", "employment"]
    words = saved["indicators"][0]["words"]
    assert words["chip"] == "Hardship" and words["scale"] == ["Most hardship", "Least hardship"]
    assert [lv["label"] for lv in words["levels"]] == ["Any", "Avoid the highest 30%", "Lower half", "Lowest 30%", "Lowest 10%"]
    assert saved["indicators"][1]["words"]["levels"][3]["label"] == "Best 30%"
    assert [s["licence"] for s in saved["sources"]] == ["CC BY 4.0", "CC BY 4.0"]
    assert "Olomouc" not in saved["decileNote"] and "one area" in saved["decileNote"]


# ---- addresses and postcodes -----------------------------------------------------------------
def test_postcodes_need_the_converted_register(cache):
    with pytest.raises(ManualDownloadRequired, match="make_ruian_csv.py"):
        cz.postcodes()


def test_addresses_and_postcodes_from_the_converted_register(cache):
    from hah import address_points

    (cache / "cz").mkdir(parents=True)
    (cache / "cz/ruian-addresses.csv").write_text(
        "NUMBER,STREET,CITY,POSTCODE,LON,LAT,OBEC,CP\n"
        "46,Vinohradská,Praha,120 00,14.4419,50.0763,554782,1896\n"
        "9a,Na Příkopě,Praha,110 00,14.4262,50.0853,554782,860\n"
        "1,Petrov nad Desnou,Petrov nad Desnou,788 14,17.0434,50.0043,500020,\n"
        "12,Lhota,Velká Ves,123 45,15.0,49.5,599999,\n"
        "5,Velké náměstí,Písek,397 01,14.1470,49.3088,549240,114\n"   # held out
        "20,Mosty,Kunžak,378 62,15.1900,49.1200,546615,\n"            # held out
        "3,Hauptstraße,Wien,1010,16.37,48.21,000000,\n",              # outside the box
        encoding="utf-8")
    points, held = address_points.read_points(cz.ADDRESS_POINTS, cz.BBOX)
    assert held == 2
    assert points == [("Vinohradská", "46", "Praha", "120 00", 14.4419, 50.0763), ("Na Příkopě", "9a", "Praha", "110 00", 14.4262, 50.0853),
                      ("Petrov nad Desnou", "1", "Petrov nad Desnou", "788 14", 17.0434, 50.0043), ("Lhota", "12", "Velká Ves", "123 45", 15.0, 49.5)]
    # postcodes come from every address, the held-out municipalities' too
    assert sorted(c for c, _, _ in cz.postcodes()) == ["110 00", "120 00", "123 45", "378 62", "397 01", "788 14"]


def _converter():
    spec = importlib.util.spec_from_file_location("make_ruian_csv", Path(__file__).parent.parent / "scripts/make_ruian_csv.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


RUIAN_HEADER = ("Kód ADM;Kód obce;Název obce;Kód MOMC;Název MOMC;Kód obvodu Prahy;Název obvodu Prahy;Kód části obce;Název části obce;"
                "Kód ulice;Název ulice;Typ SO;Číslo domovní;Číslo orientační;Znak čísla orientačního;PSČ;Souřadnice Y;Souřadnice X;Platí Od").split(";")


def _ruian(obec_kod, obec, cast, ulice, typ, domovni, orientacni="", znak="", psc="11000", y="742000.00", x="1043000.00"):
    values = ["1", obec_kod, obec, "", "", "", "", "400", cast, "", ulice, typ, domovni, orientacni, znak, psc, y, x, "2013-12-03T00:00:00"]
    return dict(zip(RUIAN_HEADER, values))


def test_the_converter_writes_the_number_people_write():
    conv = _converter()
    rows = [
        _ruian("554782", "Praha", "Vinohrady", "Vinohradská", "č.p.", "1896", "46", psc="12000"),
        _ruian("554782", "Praha", "Nové Město", "Na Příkopě", "č.p.", "860", "9", "A"),         # a letter on the orientation number
        _ruian("549240", "Písek", "Budějovické Předměstí", "Husova", "č.p.", "123"),             # a street, the building's number alone
        _ruian("500020", "Petrov nad Desnou", "Petrov nad Desnou", "", "č.p.", "1", psc="78814"),  # a village with no streets
        _ruian("546615", "Kunžak", "Mosty", "", "č.p.", "20", psc="37862"),                      # a hamlet of another municipality
        _ruian("546615", "Kunžak", "Mosty", "", "č.ev.", "20", psc="37862"),                     # a cottage's registration number
        _ruian("546615", "Kunžak", "Kunžak", "", "č.p.", ""),                                    # no number
        _ruian("546615", "Kunžak", "Kunžak", "", "č.p.", "7", y="", x=""),                       # no position yet
    ]
    seen = []

    def fake(es, ns):  # S-JTSK is asked for with negative eastings and northings
        seen.extend(zip(es, ns))
        return [14.44] * len(es), [50.08] * len(ns)

    stats = Counter()
    out = list(conv.convert(rows, stats, to_wgs84=fake))
    assert out == [
        ["46", "Vinohradská", "Praha", "120 00", 14.44, 50.08, "554782", "1896"],
        ["9a", "Na Příkopě", "Praha", "110 00", 14.44, 50.08, "554782", "860"],
        ["123", "Husova", "Písek", "110 00", 14.44, 50.08, "549240", ""],
        ["1", "Petrov nad Desnou", "Petrov nad Desnou", "788 14", 14.44, 50.08, "500020", ""],
        ["20", "Mosty", "Kunžak", "378 62", 14.44, 50.08, "546615", ""],
    ]
    assert seen[0] == (-742000.0, -1043000.0)
    assert stats["rows"] == 8 and stats["written"] == 5 and stats["registration number (č.ev.)"] == 1
    assert stats["no number"] == 1 and stats["no position"] == 1
    assert stats["with an orientation number"] == 2 and stats["no street: the village's name"] == 2
    assert conv.HEADER == ["NUMBER", "STREET", "CITY", "POSTCODE", "LON", "LAT", "OBEC", "CP"]


def test_the_converter_projects_s_jtsk_and_finds_the_month():
    import datetime as dt

    conv = _converter()
    assert conv.latest(dt.date(2026, 12, 8)) == "20261130" and conv.latest(dt.date(2027, 1, 1)) == "20261231"
    assert conv.source("20261130").url == "https://vdp.cuzk.gov.cz/vymenny_format/csv/20261130_OB_ADR_csv.zip"
    assert conv.source("20261130").key == "cz/ruian/20261130_OB_ADR_csv.zip" and conv.source("20261130").licence == "CC BY 4.0"
    assert conv.postcode("78814") == "788 14" and conv.postcode("788 14") == "788 14" and conv.postcode("7881") == ""
    # the register's own first row for Petrov nad Desnou: Y 559166.46, X 1075134.09
    out = list(conv.convert([_ruian("500020", "Petrov nad Desnou", "Petrov nad Desnou", "", "č.p.", "1", psc="78814",
                                    y="559166.46", x="1075134.09")], Counter()))
    assert len(out) == 1
    lon, lat = out[0][4], out[0][5]
    assert lon == pytest.approx(17.04, abs=0.03) and lat == pytest.approx(50.00, abs=0.03)
    # a point that lands outside the country (a wrong sign) is not written
    assert list(conv.convert([_ruian("1", "X", "X", "", "č.p.", "1", y="-559166.46", x="-1075134.09")], Counter())) == []


# ---- the manifest ----------------------------------------------------------------------------
def test_build_manifest(tmp_path):
    (tmp_path / "roads").mkdir()
    (tmp_path / "basemap").mkdir()
    (tmp_path / "zones-meta.json").write_text(json.dumps(zones_cz.hardship_meta(6356)))
    (tmp_path / "roads/roads-meta.json").write_text(json.dumps({
        "walk": {"z": 12, "maxSpeedMs": 1.34}, "cycle": {"z": 11, "maxSpeedMs": 4.4}, "drive": {"z": 10, "maxSpeedMs": 34.7}}))
    (tmp_path / "basemap/basemap-meta.json").write_text(json.dumps(
        {"file": "basemap/cz.pmtiles", "glyphs": "basemap/fonts/{fontstack}/{range}.pbf", "sprite": "basemap/sprites/v4", "maxzoom": 13}))
    m = cz.build_manifest(tmp_path)
    jsonschema.validate(m, manifest_mod.SCHEMA)
    assert (m["id"], m["name"], m["units"], m["locale"]) == ("cz", "Czechia", "metric", "en-GB")
    assert m["geocode"]["postcode"] == "pattern" and m["geocode"]["postcodeFormat"]["position"] == "before-town"
    assert m["geocode"]["postcodeFormat"]["pattern"] == r"\d{3}\s?\d{2}" and m["geocode"]["language"] == "cs"
    assert m["geocode"]["countryNames"] == ["Czechia", "Czech Republic", "Česko", "Cesko", "Česká republika", "CZ"]
    assert m["portals"] == [] and m["listings"]["source"] == "sreality"
    assert [h["shape"] for h in m["homeLinks"]] == ["box"] * 4 and m["homeLinks"][0]["name"] == "Sreality: flats to rent"
    assert m["modes"]["train"]["label"] == "Train, metro & tram"
    assert [i["id"] for i in m["zones"]["indicators"]] == ["overall", "education", "employment"]
    assert m["zones"]["indicators"][0]["words"]["levels"][1]["label"] == "Avoid the highest 30%"
    texts = " ".join(a["text"] for a in m["attribution"])
    assert "Czech Statistical Office" in texts and "doesn't endorse" in texts and "ČÚZK" in texts and "Oběhy" in texts
    assert "social exclusion" not in texts.lower()
