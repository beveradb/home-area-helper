"""Ontario, and what Canadian provinces share: the region, the CIMD and the Census Profile, the
address register's converter and the feeds. No network and no GDAL: every source is stubbed (CI
has neither)."""

import csv
import importlib.util
import json
import re
from collections import Counter
from pathlib import Path

import jsonschema
import pytest

from hah import manifest as manifest_mod
from hah.address_points import parse_csv_rows
from hah.regions import ca_on, ca_province
from hah.sources import ManualDownloadRequired
from hah.zones import ca as zones

spec = importlib.util.spec_from_file_location("make_nar_csv", Path(__file__).parents[1] / "scripts/make_nar_csv.py")
nar = importlib.util.module_from_spec(spec)
spec.loader.exec_module(nar)


@pytest.fixture
def cache(tmp_path, monkeypatch):
    c = tmp_path / "cache"
    monkeypatch.setenv("HAH_CACHE", str(c))
    return c


# ---- the region ------------------------------------------------------------------------------------
def test_region_config():
    r = ca_on.REGION
    assert (r["id"], r["name"], r["units"]) == ("ca-on", "Ontario", "metric") and "area" not in r
    w, s, e, n = r["bbox"]
    inside = {"Toronto": (-79.3841, 43.6534), "Ottawa": (-75.6972, 45.4215), "University of Waterloo": (-80.5449, 43.4723),
              "Windsor": (-83.0364, 42.3149), "Thunder Bay": (-89.2477, 48.3809), "Kenora": (-94.4894, 49.7670),
              "Moosonee": (-80.6417, 51.2742), "Fort Severn": (-87.63, 55.99), "Point Pelee": (-82.51, 41.91),
              "Cornwall": (-74.73, 45.02), "Gatineau": (-75.70, 45.48), "Detroit": (-83.05, 42.33)}
    for name, (lon, lat) in inside.items():
        assert w < lon < e and s < lat < n, name
    for name, (lon, lat) in {"Montréal": (-73.5674, 45.5019), "Winnipeg": (-97.1384, 49.8951), "Cleveland": (-81.69, 41.38)}.items():
        assert not (w < lon < e and s < lat < n), name
    c = ca_on.COUNTRY
    assert isinstance(c, ca_province.Province) and c.code == "on"
    assert (c.profile, c.admin_levels, c.show_level, c.home) == ("ca", (4, 6, 8), 6, "Ontario")
    assert c.timezone is None and (c.holidays, c.holidays_subdiv) == ("CA", "ON") and c.locale == "en-GB" and c.language is None
    assert c.osm[0].key == "osm/ontario-latest.osm.pbf" and c.osm[0].url.endswith("/north-america/canada/ontario-latest.osm.pbf")
    assert c.country_names == ("Canada", "CA", "ON", "Ont.", "Ontario")
    assert c.mode_labels == {"train": "Train, subway & streetcar"}
    assert (c.basemap_max_zoom, c.basemap_bands) == (13, (13,)) and callable(c.basemap_outline)
    assert c.portals == [] and c.listings == {"url": "https://listings.homearea.info", "channels": ["buy"], "source": "redfin"}


def test_the_next_province_is_a_few_lines():
    qc = ca_province.province("QC", "Quebec", bbox=[-79.8, 44.9, -57.0, 62.6], default_view={"center": [-72.5, 46.5], "zoom": 5.5},
                              osm="north-america/canada/quebec", hold_out=frozenset({"Rimouski (V)"}), home="Québec",
                              names=("Qc", "Québec"), language="fr")
    assert (qc.id, qc.name, qc.home, qc.holidays_subdiv, qc.language) == ("ca-qc", "Quebec", "Québec", "QC", "fr")
    assert qc.country_names == ("Canada", "CA", "QC", "Qc", "Québec", "Quebec")
    assert qc.address_points.source.key == "ca/nar-qc.csv" and "make_nar_csv.py qc" in qc.address_points.source.manual
    assert qc.address_points.hold_out == {"CSD": frozenset({"RIMOUSKI (V)"})}
    assert qc.osm[0].key == "osm/quebec-latest.osm.pbf"
    with pytest.raises(KeyError):
        ca_province.province("yt", "Yukon", bbox=[0, 0, 1, 1], default_view={}, osm="x", hold_out=frozenset())  # no index for the territories


def test_postcode_format_reads_whole_codes_and_areas():
    fmt = ca_on.COUNTRY.postcode
    assert (fmt.shard, fmt.areas, fmt.position, fmt.label, fmt.area_label) == (3, (3,), "end", "Postal code", "Postal code area")
    cases = {"CN Tower, Toronto, ON M5V 3L9": "M5V 3L9", "k1a0a6": "k1a0a6", "homes in M5V": "M5V", "12 King Street West": None,
             "Highway 7": None, "M5V 3L": "M5V"}
    for text, want in cases.items():
        m = re.search(rf"\b(?:{fmt.pattern})\b", text, re.I)
        assert (m.group(0) if m else None) == want, text
    assert fmt.manifest() == {"pattern": fmt.pattern, "shard": 3, "position": "end", "label": "Postal code",
                              "areaLabel": "Postal code area", "areas": [3]}


def test_address_points_hold_out_a_city_and_a_township():
    ap = ca_on.COUNTRY.address_points
    assert ap.schema == "csv" and ap.hold_out == {"CSD": frozenset({"PETERBOROUGH (CY)", "CHATSWORTH (TP)"})}
    assert ap.source.key == "ca/nar-on.csv" and "Statistics Canada Open Licence" in ap.source.licence
    rows = [{"NUMBER": "290", "STREET": "Bremner Boulevard", "CITY": "Toronto", "POSTCODE": "M5V 3L9", "LON": "-79.3871", "LAT": "43.6426", "CSD": "Toronto (C)"},
            {"NUMBER": "500", "STREET": "George Street North", "CITY": "Peterborough", "POSTCODE": "K9H 3R9", "LON": "-78.3197", "LAT": "44.3091", "CSD": "Peterborough (CY)"},
            {"NUMBER": "12A", "STREET": "McCowan Road", "CITY": "Scarborough", "POSTCODE": "", "LON": "-79.24", "LAT": "43.74", "CSD": "Toronto (C)"},
            {"NUMBER": "1", "STREET": "Rue Sherbrooke Ouest", "CITY": "Montréal", "POSTCODE": "H2X 1X2", "LON": "-73.57", "LAT": "45.51", "CSD": "Montréal (V)"}]
    points, held = parse_csv_rows(rows, ap, ca_on.BBOX)
    assert held == 1 and points == [("Bremner Boulevard", "290", "Toronto", "M5V 3L9", -79.3871, 43.6426),
                                    ("McCowan Road", "12A", "Scarborough", "", -79.24, 43.74)]  # the register's capitals kept


def test_postcodes_come_from_the_register_and_geonames_fills_the_rest(cache):
    import zipfile

    c = ca_on.COUNTRY
    z = cache / ca_province.GEONAMES_CA.key
    z.parent.mkdir(parents=True)
    with zipfile.ZipFile(z, "w") as f:
        f.writestr("CA_full.txt", "CA\tM5V 3L9\tToronto\tOntario\tON\t\t\t\t\t43.642\t-79.386\t6\n"
                                  "CA\tK1A 0A6\tOttawa\tOntario\tON\t\t\t\t\t45.4238\t-75.6974\t6\n"
                                  "CA\tJ8X 1A1\tGatineau\tQuebec\tQC\t\t\t\t\t45.43\t-75.72\t6\n"  # in the box, not the province
                                  "CA\tV6T 1Z4\tVancouver\tBritish Columbia\tBC\t\t\t\t\t49.2611\t-123.2502\t6\n")
    assert list(c.postcodes()) == [("M5V 3L9", -79.386, 43.642), ("K1A 0A6", -75.6974, 45.4238)]  # no CSV: GeoNames alone
    path = cache / c.address_points.source.key
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(nar.COLUMNS)
        w.writerows([["222", "Bremner Boulevard", "Toronto", "M5V 3L9", -79.3851, 43.6426, "Toronto (C)"],
                     ["500", "George Street North", "Peterborough", "K9H 3R9", -78.3197, 44.3091, "Peterborough (CY)"],
                     ["9", "Nowhere Line", "Somewhere", "", -80.0, 44.0, "Somewhere (TP)"]])
    # the held-out city's codes too (postcodes are their own search); GeoNames only for a code with no address
    assert list(c.postcodes()) == [("M5V 3L9", -79.3851, 43.6426), ("K9H 3R9", -78.3197, 44.3091), ("K1A 0A6", -75.6974, 45.4238)]
    assert set(ca_province.POSTAL_LETTERS) == set(ca_province.PRUID)


def test_build_geocode_asks_for_the_register_csv_before_anything_is_fetched(cache, tmp_path, monkeypatch):
    monkeypatch.delenv("HAH_NO_ADDRESS_POINTS", raising=False)
    with pytest.raises(ManualDownloadRequired, match="make_nar_csv.py on"):
        ca_on.build_geocode(tmp_path)


def test_home_links_are_a_point_and_a_radius():
    assert ca_on.COUNTRY.home_links == [{"name": "Kijiji: homes to rent", "shape": "circle",
                                         "url": "https://www.kijiji.ca/b-apartments-condos/canada/c37l0?ll={lat}%2C{lon}&radius={km}"}]
    url = ca_on.COUNTRY.home_links[0]["url"].format(lat=43.5448, lon=-80.2482, km=3)
    assert url.endswith("c37l0?ll=43.5448%2C-80.2482&radius=3")


def test_module_exposes_the_build_steps():
    from hah.cli import STEPS, _region

    assert _region("ca-on") is ca_on
    for step in STEPS:
        assert callable(getattr(ca_on, f"build_{step}")), step


def test_feeds_keep_the_neighbours_that_come_in_and_mark_coaches(tmp_path, monkeypatch):
    cols = ["id", "data_type", "location.country_code", "provider", "name", "status", "redirect.id", "urls.latest", "urls.direct_download",
            "urls.license", "location.bounding_box.minimum_latitude", "location.bounding_box.maximum_latitude",
            "location.bounding_box.minimum_longitude", "location.bounding_box.maximum_longitude"]

    def row(id_, provider, country, s, n, w, e, status="active"):
        return [id_, "gtfs", country, provider, "", status, "", f"https://files.mobilitydatabase.org/{id_}/latest.zip",
                f"https://example.org/{id_}.zip", "", s, n, w, e]

    catalogue = tmp_path / "feeds_v2.csv"
    with open(catalogue, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(cols)
        w.writerows([row("mdb-732", "Toronto Transit Commission (TTC)", "CA", 43.59, 43.91, -79.65, -79.12),
                     row("mdb-728", "York Region Transit", "CA", 43.73, 44.32, -79.66, -79.21),
                     row("mdb-740", "Société de transport de l'Outaouais", "CA", 45.38, 45.59, -75.89, -75.39),
                     row("mdb-2126", "Société de transport de Montréal (STM)", "CA", 45.40, 45.70, -73.97, -73.48),
                     row("mdb-748", "Exo (Trains)", "CA", 45.36, 45.77, -74.14, -73.18),
                     row("tld-4817", "Ontario Northland", "CA", 43.64, 51.28, -97.15, -75.65),
                     row("mdb-735", "VIA Rail Canada", "CA", 40.75, 58.77, -130.35, -63.28),
                     row("mdb-2575", "BC Transit (Victoria)", "CA", 48.3, 48.7, -123.6, -123.3),
                     row("mdb-464", "Detroit Department of Transportation (DDOT)", "US", 42.26, 42.47, -83.33, -82.91),
                     row("mdb-3140", "Guelph Transit", "CA", 43.48, 43.6, -80.3, -80.2, status="inactive")])
    from hah.regions import country

    monkeypatch.setattr(country, "fetch", lambda src, **kw: catalogue)
    feeds = {f.id: f for f in ca_on.COUNTRY.feeds()}
    assert list(feeds) == ["mdb-732", "mdb-728", "mdb-740", "tld-4817", "mdb-735", "flix-ca"]  # not Montréal's, Victoria's or Detroit's
    # read from the database's mirror (York Region's own address is a 404), under transit/ca/
    assert feeds["mdb-728"].source.url == "https://files.mobilitydatabase.org/mdb-728/latest.zip"
    assert feeds["mdb-728"].source.key == "transit/ca/mdb-728.zip" and feeds["flix-ca"].source.key == "transit/ca/flix-na.zip"
    assert [i for i, f in feeds.items() if f.coach] == ["tld-4817", "flix-ca"]


def test_build_manifest(tmp_path):
    (tmp_path / "roads").mkdir()
    (tmp_path / "basemap").mkdir()
    (tmp_path / "zones-meta.json").write_text(json.dumps(zones.meta("on", "Ontario", 19732)))
    (tmp_path / "roads/roads-meta.json").write_text(json.dumps({
        "walk": {"z": 12, "maxSpeedMs": 1.34}, "cycle": {"z": 11, "maxSpeedMs": 4.4}, "drive": {"z": 10, "maxSpeedMs": 34.7}}))
    (tmp_path / "basemap/basemap-meta.json").write_text(json.dumps(
        {"file": "basemap/ca-on.pmtiles", "glyphs": "basemap/fonts/{fontstack}/{range}.pbf", "sprite": "basemap/sprites/v4", "maxzoom": 13}))
    m = ca_on.build_manifest(tmp_path)
    jsonschema.validate(m, manifest_mod.SCHEMA)
    assert (m["id"], m["name"], m["units"], m["locale"]) == ("ca-on", "Ontario", "metric", "en-GB")
    assert m["geocode"]["postcode"] == "pattern" and m["geocode"]["countryNames"] == ["Canada", "CA", "ON", "Ont.", "Ontario"]
    assert m["geocode"]["postcodeFormat"]["label"] == "Postal code" and m["geocode"]["postcodeFormat"]["areas"] == [3]
    assert m["portals"] == [] and m["homeLinks"] == ca_province.HOME_LINKS and m["listings"]["channels"] == ["buy"]
    inds = {i["id"]: i for i in m["zones"]["indicators"]}
    assert list(inds) == ["vulnerability", "income", "education", "dependency", "instability", "ethnocultural", "employment"]
    assert all(set(i["nations"]) == {"on"} for i in inds.values()) and m["zones"]["nations"] == {"on": {"name": "Ontario", "zones": 19732}}
    assert inds["vulnerability"]["label"] == "Situational vulnerability" and inds["vulnerability"]["words"]["chip"] == "Vulnerability"
    assert inds["vulnerability"]["words"]["scale"] == ["Most deprived", "Least deprived"]
    assert inds["vulnerability"]["words"]["levels"][1]["label"] == "Avoid the highest 30%"  # not "worst"
    assert inds["income"]["words"]["levels"][1]["label"] == "Avoid the lowest 30%"
    assert [i for i, v in inds.items() if v["featured"]] == ["vulnerability", "income", "education"]
    # every CIMD dimension carries its caution; the Census figures none
    assert [i for i, v in inds.items() if "caution" in v["words"]] == ["vulnerability", "dependency", "instability", "ethnocultural"]
    assert re.search(r"Indigenous.*single-parent", inds["vulnerability"]["words"]["caution"])
    assert re.search(r"aged 65", inds["dependency"]["words"]["caution"])
    texts = " ".join(a["text"] for a in m["attribution"])
    assert "Statistics Canada" in texts and "does not constitute an endorsement" in texts and "National Address Register" in texts
    assert "Canadian Index of Multiple Deprivation" in texts and "Open Government Licence - Canada" in texts


def test_words_name_the_published_index_and_use_no_jargon():
    inds = {i.id: i for i in zones.indicators("Ontario")}
    for dim in zones.DIMENSIONS:
        assert "Canadian Index of Multiple Deprivation 2021" in inds[dim].help and "Ontario" in inds[dim].help
        assert inds[dim].caution and len(inds[dim].caution) <= 200 and inds[dim].caution.endswith("not to rule people out.")
    for ind in inds.values():
        assert not re.search(r"decile|quintile|percentile|homearea\.info", ind.help, re.I), ind.id
    assert "Ontario" in zones.decile_note("Ontario") and "border" in zones.coverage_note("Ontario")


# ---- the index -------------------------------------------------------------------------------------
HEADER = ("DATAFLOW,FREQ,TIME_PERIOD,REF_AREA,GENDER,CHARACTERISTIC,STATISTIC,OBS_VALUE,DECIMALS,FLAG,TOPIC,NOTE,RELEASE_DATE,"
          "GEO_LEVEL,ALT_GEO_CODE,GEO_DESC,PROV_TERR,DATA_QUALITY_FLAG,TNR_LF,TNR_SF,CI_LOW,CI_HIGH")
IDS = {name: cid for cid, name in zones.CHARACTERISTICS.items()}
#: characteristics the Profile has and the index must never read: age 65 and over, Indigenous identity
PROTECTED = (24, 1403)


def area(code, *, pop=500, income=70000, low=10.0, unemployed=20, none=30, post=150, repairs=10, need=10, protected=0):
    """One DA's figures from a few dials (labour force 250, aged 25 to 64: 260, dwellings 200, households assessed 190)."""
    return {"code": code, "pop": pop, "income": income, "low_income": low, "labour_force": 250, "unemployed": unemployed, "adults": 260,
            "no_certificate": none, "postsecondary": post, "dwellings": 200, "major_repairs": repairs, "households_assessed": 190,
            "core_need": need, "protected": protected}


def api_lines(areas: list[dict]) -> list[str]:
    """The web service's answer: a row per DA per characteristic (a suppressed one has no value)."""
    lines = [HEADER]
    for a in areas:
        code = a["code"]
        values = {IDS[k]: v for k, v in a.items() if k in IDS} | {p: a["protected"] for p in PROTECTED}
        for cid, value in values.items():
            lines.append(f"STC_CP:DF_DA(1.3),A5,2021,2021S0512{code},1,{cid},1,{'' if value is None else value},0,,7,,2022-07-13,13,"
                         f"{code},2021S0512{code},{code[:2]},00000,5.0,6.0,,")
    return lines


def codes(n: int, province: str = "35") -> list[str]:
    return [f"{province}2000{i:02d}" for i in range(n)]


@pytest.fixture
def sample():
    """Ten ordinary Ontario DAs from the hardest-up (0) to the best-off (9), then the ones to leave out."""
    areas = [area(c, income=40000 + 9000 * i, low=30 - 3 * i, unemployed=50 - 5 * i, none=90 - 9 * i, post=60 + 15 * i,
                  repairs=40 - 4 * i, need=60 - 6 * i, protected=300 - 30 * i)
             for i, c in enumerate(codes(10))]
    areas.append(area("35200090", pop=60))  # too few people
    areas.append(area("35200091", income=None, low=None))  # no income figures published
    areas.append(area("24660001", income=20000, low=60))  # Quebec: its own ranking
    return areas


def test_profile_is_read_once_and_cached_per_province(cache, sample, monkeypatch):
    asked = []

    class Answer:
        encoding = None

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def raise_for_status(self):
            pass

        def iter_lines(self, decode_unicode=False):
            return iter(api_lines(sample))

    def get(url, **kw):
        asked.append((url, kw["headers"]["Accept"]))
        return Answer()

    monkeypatch.setattr(zones.requests, "get", get)
    path = zones.profile("35")
    assert path == cache / "ca/profile-da-35.csv" and (cache / "ca/profile-da-24.csv").exists()  # every province from one answer
    rows = zones.read_profile(path)
    assert len(rows) == 12 and rows["35200000"]["income"] == 40000.0 and rows["35200091"]["income"] is None
    assert list(next(csv.reader(open(path)))) == zones.COLUMNS
    zones.profile("35"), zones.profile("24")
    assert len(asked) == 1 and asked[0][1] == "text/csv"
    # one keyless request for every DA: all areas, total gender, the characteristics, the counts
    assert asked[0][0].endswith("/data/STC_CP,DF_DA/A5..1." + "+".join(str(c) for c in zones.CHARACTERISTICS) + ".1")
    with pytest.raises(RuntimeError, match="no dissemination areas for province 59"):
        (cache / "ca/profile-da-35.csv").unlink()
        zones.PROVINCES["59"] and zones.profile("59")


def test_nothing_about_who_lives_there_is_read_from_the_census(sample):
    names = " ".join(zones.CHARACTERISTICS.values())
    assert not re.search(r"age|indig|immig|minorit|language|married|parent|alone|religio|transfer", names, re.I)
    rows = zones.parse_profile(api_lines(sample))
    assert set(rows["35200000"]) == set(zones.CHARACTERISTICS.values())
    assert not set(PROTECTED) & set(zones.CHARACTERISTICS)


def cimd_csv(path: Path, areas: list[dict]) -> Path:
    """The CSV ogr2ogr makes from the CIMD's regional layer: a DA's scores rise with deprivation."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["DAUID", *(f"{stem}_S" for stem in zones.DIMENSIONS.values())])
        for i, a in enumerate(areas):
            w.writerow([a["code"], *[round(1.5 - 0.3 * i + 0.01 * k, 3) for k in range(len(zones.DIMENSIONS))]])
    return path


def test_cimd_is_read_from_the_provinces_regional_layer(cache, sample):
    assert {p: zones.REGIONAL_LAYERS[p] for p in ("35", "24", "59", "12", "48")} == {"35": "on", "24": "qc", "59": "bc", "12": "atl",
                                                                                   "48": "prairies"}
    assert zones.cimd_path("35") == cache / "ca/cimd-2021-on-35.csv"
    cimd_csv(zones.cimd_path("35"), sample[:10])
    scores = zones.cimd_scores("35")  # cached: no ogr2ogr
    assert set(scores) == set(zones.DIMENSIONS) and len(scores["vulnerability"]) == 10
    assert scores["vulnerability"]["35200000"] == 1.5
    with pytest.raises(ValueError, match="no regional layer"):
        zones.cimd_scores("62")


def test_every_indicator_runs_ten_for_the_best_off_within_the_province(cache, sample):
    rows = {c: {k: zones.number(v) for k, v in r.items()} for c, r in zones.parse_profile(api_lines(sample)).items()}
    ontario = {c: r for c, r in rows.items() if c.startswith("35")}
    ranked = zones.ranked(ontario, zones.read_cimd(cimd_csv(cache / "cimd.csv", sample[:10])))
    ten = codes(10)
    assert list(ranked) == ["vulnerability", "income", "education", "dependency", "instability", "ethnocultural", "employment"]
    assert set(ranked["income"]) == set(ten)  # not the tiny one, nor the one without income figures
    assert "35200090" not in ranked["education"] and "35200091" in ranked["education"]  # its other figures count
    for ind in ("vulnerability", "dependency", "instability", "ethnocultural", "income"):  # the highest CIMD score is 1
        assert [ranked[ind][c] for c in ten] == list(range(1, 11)), ind
    for ind in ("education", "employment"):  # eleven areas: still the hardest-up first
        got = [ranked[ind][c] for c in ten]
        assert got == sorted(got) and (got[0], got[-1]) == (1, 10), ind
    # a protected figure from the Census changes nothing: it is never read
    for a in sample:
        a["protected"] = 7
    again = {c: {k: zones.number(v) for k, v in r.items()} for c, r in zones.parse_profile(api_lines(sample)).items() if c.startswith("35")}
    assert zones.ranked(again, zones.read_cimd(cache / "cimd.csv")) == ranked


def test_census_divisions_name_the_zones():
    xml = ('<structure:Code id="2021A00033520"><common:Annotations><common:AnnotationText xml:lang="en">9</common:AnnotationText>'
           '</common:Annotations><common:Name xml:lang="en">Toronto</common:Name><common:Name xml:lang="fr">Toronto</common:Name></structure:Code>'
           '<structure:Code id="2021A00033501"><common:Name xml:lang="en">Stormont, Dundas &amp; Glengarry</common:Name></structure:Code>'
           '<structure:Code id="2021A000235"><common:Name xml:lang="en">Ontario</common:Name></structure:Code>')
    divisions = zones.census_division_names(xml)
    assert divisions == {"3520": "Toronto", "3501": "Stormont, Dundas & Glengarry"}
    assert zones.zone_names(["35204831", "35990001"], divisions) == {"35204831": "Dissemination area 35204831, Toronto",
                                                                     "35990001": "Dissemination area 35990001"}


def test_build_zones_joins_the_index_to_the_boundaries(cache, tmp_path, sample, monkeypatch):
    zones.write_profiles(zones.parse_profile(api_lines(sample)))
    cimd_csv(zones.cimd_path("35"), sample[:10])
    (cache / zones.CENSUS_DIVISIONS.key).write_text(
        '<structure:Code id="2021A00033520"><common:Name xml:lang="en">Toronto</common:Name></structure:Code>')
    lines = []
    for i, a in enumerate(sample[:9] + sample[10:]):  # the best-off DA has no polygon: the file lacks a few
        geometry = {"type": "MultiPolygon", "coordinates": [[[[-79.4 + i / 100, 43.6], [-79.395 + i / 100, 43.6], [-79.395 + i / 100, 43.605],
                                                              [-79.4 + i / 100, 43.6]]]]}
        lines.append(json.dumps({"type": "Feature", "properties": {"DAUID": a["code"]}, "geometry": geometry}))
    (cache / "ca/da-2021-35.geojsonseq").write_text("\n".join(lines) + "\n")
    written = []

    def fake_pmtiles(features, out):
        feats = list(features)
        written.extend(feats)
        return Counter(f["properties"]["nat"] for f in feats)

    from hah.zones import build

    monkeypatch.setattr(build, "write_pmtiles", fake_pmtiles)
    with pytest.raises(RuntimeError, match="wrote 10 of 11"):
        ca_on.build_zones(tmp_path / "out")  # nine of ten is under the share that must find a polygon
    meta = zones.zones_builder("35", "on", min_share=0.9)(tmp_path / "out")
    assert len(written) == 20 and meta["nations"] == {"on": {"name": "Ontario", "zones": 10}}
    worst = next(f for f in written if f["properties"]["c"] == "35200000")["properties"]
    assert worst == {"c": "35200000", "n": "Dissemination area 35200000, Toronto", "nat": "on", "vulnerability": 1, "income": 1,
                     "education": 1, "dependency": 1, "instability": 1, "ethnocultural": 1, "employment": 1}
    no_income = next(f for f in written if f["properties"]["c"] == "35200091")["properties"]
    assert "income" not in no_income and "vulnerability" not in no_income and 1 <= no_income["education"] <= 10
    saved = json.loads((tmp_path / "out/zones-meta.json").read_text())
    assert saved["decileNote"].startswith("Ranked among Ontario's neighbourhoods") and "left out" in saved["coverageNote"]
    assert {s["licence"] for s in saved["sources"]} == {"Statistics Canada Open Licence", "Open Government Licence - Canada"}
    assert {i["id"]: "caution" in i["words"] for i in saved["indicators"]}["ethnocultural"]


def test_outline_is_the_land_with_its_holes_filled(cache):
    ring = [[-80.0, 43.0], [-79.0, 43.0], [-79.0, 44.0], [-80.0, 44.0], [-80.0, 43.0]]
    lake = [[-79.6, 43.4], [-79.4, 43.4], [-79.4, 43.6], [-79.6, 43.6], [-79.6, 43.4]]
    islet = [[-78.0, 43.0], [-77.9995, 43.0], [-77.9995, 43.0005], [-78.0, 43.0]]
    features = [{"type": "Feature", "properties": {"DAUID": "35000001"}, "geometry": {"type": "MultiPolygon", "coordinates": [[ring, lake]]}},
                {"type": "Feature", "properties": {"DAUID": "35000002"}, "geometry": {"type": "MultiPolygon", "coordinates": [[islet]]}}]
    path = cache / "ca/da-2021-35.geojsonseq"
    path.parent.mkdir(parents=True)
    path.write_text("\n".join(json.dumps(f) for f in features) + "\n")
    from shapely.geometry import Point, shape

    outline = shape(zones.province_outline("35")["geometry"])
    assert outline.contains(Point(-79.5, 43.5)) and outline.contains(Point(-80.01, 43.5))  # the lake, and a margin past the edge
    assert not outline.contains(Point(-80.1, 43.5)) and not outline.contains(Point(-78.0, 43.0))  # an islet far from land is dropped
    assert (cache / "ca/outline-35.geojson").exists() and zones.province_outline("35")["properties"] == {"pruid": "35"}


# ---- the register's rows to the CSV ------------------------------------------------------------------
def test_streets_are_spelled_as_people_write_them():
    cases = {("King", "ST", "W"): "King Street West", ("McCowan", "RD", ""): "McCowan Road", ("Telegram", "MEWS", ""): "Telegram Mews",
             ("528", "HWY", ""): "Highway 528", ("21", "LINE", ""): "Line 21", ("91", "FRRTE", ""): "Fire Route 91",
             ("119", "RD", ""): "Road 119", ("10th", "CONC", ""): "10th Concession", ("15th", "SIDERD", ""): "15th Sideroad",
             ("14", "ST", "W"): "14th Street West", ("3", "AVE", "NE"): "3rd Avenue Northeast", ("112", "AVE", ""): "112th Avenue",
             ("Broadway", "", ""): "Broadway", ("5th Line Ehs", "", ""): "5th Line Ehs", ("Principale", "RUE", "E"): "Rue Principale Est",
             ("de la Montagne", "CH", ""): "Chemin de la Montagne", ("Saint-Joseph", "BOUL", "O"): "Boulevard Saint-Joseph Ouest",
             ("Oak", "ZZTOP", ""): "Oak Zztop", ("", "ST", ""): ""}
    for parts, want in cases.items():
        assert nar.street_name(*parts) == want, parts
    assert [nar.ordinal(n) for n in ("1", "2", "3", "4", "11", "12", "13", "21", "101", "111")] == [
        "1st", "2nd", "3rd", "4th", "11th", "12th", "13th", "21st", "101st", "111th"]
    assert (nar.civic_number("12", "a"), nar.civic_number("12", "1/2"), nar.civic_number("", "A")) == ("12A", "12", "")
    assert (nar.postal_code("m5v3l9"), nar.postal_code("K1A 0A6"), nar.postal_code("12345")) == ("M5V 3L9", "K1A 0A6", "")


def register_row(**kw) -> dict:
    row = {"APT_NO_LABEL": "", "CIVIC_NO": "25", "CIVIC_NO_SUFFIX": "", "OFFICIAL_STREET_NAME": "Telegram", "OFFICIAL_STREET_TYPE": "MEWS",
           "OFFICIAL_STREET_DIR": "", "CSD_ENG_NAME": "Toronto", "CSD_TYPE_ENG_CODE": "C", "MAIL_MUN_NAME": "TORONTO",
           "MAIL_POSTAL_CODE": "M5V3Z1", "BG_X": "7224158.1", "BG_Y": "927164.8", "BF_REPPOINT_X": "7224190.8", "BF_REPPOINT_Y": "927099.2"}
    return row | kw


def test_register_rows_become_one_point_per_number():
    def to_degrees(xs, ys):  # stands in for pyproj: the test needs no projection grid
        return [round(x / 1e5, 4) for x in xs], [round(y / 1e4, 4) for y in ys]

    rows = [register_row(APT_NO_LABEL="4502"), register_row(APT_NO_LABEL="4503"),
            register_row(CIVIC_NO="14", OFFICIAL_STREET_NAME="Huddleston", OFFICIAL_STREET_TYPE="CRT", MAIL_MUN_NAME="SCARBOROUGH"),
            register_row(CIVIC_NO="396272", OFFICIAL_STREET_NAME="5th Line Ehs", OFFICIAL_STREET_TYPE="", CSD_ENG_NAME="Melancthon",
                         CSD_TYPE_ENG_CODE="TP", MAIL_MUN_NAME="", BG_X="", BG_Y=""),  # no building point: its block face
            register_row(CIVIC_NO="", APT_NO_LABEL="1"), register_row(OFFICIAL_STREET_NAME=""),
            register_row(CIVIC_NO="9", BG_X="", BG_Y="", BF_REPPOINT_X="", BF_REPPOINT_Y="")]  # no number, no street, no point
    got = list(nar.address_rows(rows, to_degrees))
    assert [k for k, _ in got] == [("Toronto (C)", "Telegram Mews", "25")] * 2 + [("Toronto (C)", "Huddleston Court", "14"),
                                                                                  ("Melancthon (TP)", "5th Line Ehs", "396272")]
    assert got[0][1] == ["25", "Telegram Mews", "Toronto", "M5V 3Z1", 72.2416, 92.7165, "Toronto (C)"]
    assert got[2][1][:3] == ["14", "Huddleston Court", "Scarborough"]  # the mailing town, as on an envelope
    assert got[3][1] == ["396272", "5th Line Ehs", "Melancthon", "M5V 3Z1", 72.2419, 92.7099, "Melancthon (TP)"]
    assert len(nar.COLUMNS) == len(got[0][1]) and nar.COLUMNS[-1] == ca_province.HOLD_OUT_COLUMN
