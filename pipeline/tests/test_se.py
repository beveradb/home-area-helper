"""The Sweden adapter. No network and no GDAL: every source is stubbed (CI has neither)."""

import json
import zipfile
from collections import Counter

import jsonschema
import pytest

from hah import manifest as manifest_mod
from hah.area import Area
from hah.regions import se
from hah.regions.country import PostcodeFormat
from hah.zones import build as zones_build
from hah.zones import se as zones_se
from hah.zones.canonical import CANONICAL


@pytest.fixture
def cache(tmp_path, monkeypatch):
    c = tmp_path / "cache"
    monkeypatch.setenv("HAH_CACHE", str(c))
    return c


def _square(lon, lat, d=0.01):
    return {"type": "MultiPolygon", "coordinates": [[[[lon, lat], [lon + d, lat], [lon + d, lat + d], [lon, lat + d], [lon, lat]]]]}


def _deso(code, regso, lon, lat):
    """A feature as ogr2ogr writes the DeSO_2025 layer with the two columns the reader selects."""
    return {"type": "Feature", "properties": {"desokod": code, "regsokod": regso}, "geometry": _square(lon, lat)}


# Five DeSO: Rinkeby (Stockholm) and Vivalla (Örebro) at the hard end, two of Djursholm's at the
# other (one RegSO), and one in Malmö whose unemployment figure is suppressed.
FEATURES = [
    _deso("0180C6070", "0180R114", 17.93, 59.39),
    _deso("1880C1570", "1880R030", 15.19, 59.30),
    _deso("0162C1030", "0162R003", 18.08, 59.40),
    _deso("0162C1120", "0162R003", 18.09, 59.40),
    _deso("1280C1890", "1280R058", 13.04, 55.58),
]
REGSO_CSV = ("FID,objectid,regsokod,regsonamn\n"
             "RegSO_2025.1,1,0180R114,Rinkeby\nRegSO_2025.2,2,1880R030,Vivalla\nRegSO_2025.3,3,0162R003,Djursholm södra\n"
             "RegSO_2025.4,4,1280R058,RegSO-Persborg-Törnrosen\n")

# SCB's CSVs as the API writes them: quoted text, a column per ContentsCode headed "<code> <year>".
LOW_CSV = ('"Region","Alder","000008AC 2024","000008AE 2024"\n'
           '"0180C6070_DeSO2025","tot",50,2000\n'
           '"0180C6070_DeSO2025","66+",5,200\n'  # an age band: never read, even when a file carries one
           '"1880C1570_DeSO2025","tot",60,1500\n'
           '"0162C1030_DeSO2025","tot",3,1000\n'
           '"0162C1120_DeSO2025","tot",2,3000\n'
           '"1280C1890_DeSO2025","tot",58,1800\n')


def _edu(code, pre, rest):
    return "".join(f'"{code}_DeSO2025","{level}",{n}\n' for level, n in (("21", pre), ("3+4", rest), ("5", 0), ("6", 0), ("US", 0)))


EDU_CSV = ('"Region","UtbildningsNiva","000007Z6 2024"\n' + _edu("0180C6070", 320, 680) + _edu("1880C1570", 360, 640)
           + _edu("0162C1030", 20, 980) + _edu("0162C1120", 16, 984) + _edu("1280C1890", 380, 620))
WORK_CSV = ('"Region","Kon","Alder","0000089W 2024","0000089Y 2024"\n'
            '"0180C6070_DeSO2025","1+2","20-65",174,1000\n'
            '"0180C6070_DeSO2025","2","20-65",100,500\n'  # one sex: never read
            '"1880C1570_DeSO2025","1+2","20-65",194,1000\n'
            '"0162C1030_DeSO2025","1+2","20-65",17,1000\n'
            '"0162C1120_DeSO2025","1+2","20-65",16,1000\n'
            '"1280C1890_DeSO2025","1+2","20-65",..,900\n')  # suppressed


def _rows(text, tmp_path, name="t.csv"):
    p = tmp_path / name
    p.write_text(text, encoding="iso-8859-1")
    return zones_se.read_table(p)


def test_region_config():
    r = se.REGION
    assert (r["id"], r["name"], r["units"]) == ("se", "Sweden", "metric")
    assert r["bbox"] == se.BBOX == [10.58, 55.0, 24.88, 69.42] and r["area"] == se.AREA and len(se.AREA) == 48
    ring = Area(se.AREA)
    inside = {"Stockholm": (18.0711, 59.3251), "Göteborg": (11.967, 57.7072), "Malmö": (13.0, 55.605), "Lunds universitet": (13.194, 55.706),
              "Trosa": (17.55, 58.895), "Uppsala 752 37": (17.639, 59.8449), "Kiruna": (20.3063, 67.8496), "Visby, Gotland": (18.29, 57.64),
              "Öland": (16.65, 56.66), "Strömstad": (11.17, 58.94), "Haparanda": (24.14, 65.84), "Treriksröset": (20.55, 69.06),
              "Smygehuk": (13.36, 55.34), "Åre": (13.08, 63.4)}
    for name, (lon, lat) in inside.items():
        assert ring.contains(lon, lat), name
    for name, (lon, lat) in {"Oslo": (10.75, 59.91), "Helsinki": (24.94, 60.17), "Trondheim": (10.4, 63.43), "Tromsø": (18.96, 69.65),
                             "Oulu": (25.47, 65.01), "Aarhus": (10.2, 56.16), "Mariehamn": (19.94, 60.1)}.items():
        assert not ring.contains(lon, lat), name
    c = se.COUNTRY
    assert (c.profile, c.locale, c.timezone, c.holidays, c.language, c.basemap_max_zoom) == ("se", "en-GB", "Europe/Stockholm", "SE", "sv", 13)
    assert c.admin_levels == (2, 4, 7) and c.show_level == 4 and c.home == "Sverige"
    assert c.country_names == ("Sweden", "Sverige", "SE")
    assert isinstance(c.postcode, PostcodeFormat)
    assert c.postcode.manifest() == {"pattern": r"\d{3}\s?\d{2}", "shard": 2, "position": "before-town", "label": "Postcode"}
    assert c.address_points is None and c.portals == [] and c.listings == {"url": "https://listings.homearea.info", "channels": ["rent"], "source": "homeq"}
    assert c.osm[0].url == "https://download.geofabrik.de/europe/sweden-latest.osm.pbf" and c.osm[0].key == "osm/sweden-latest.osm.pbf"
    assert c.mode_labels == {"train": "Train, metro & tram"}


def test_home_link_is_a_box_on_homeq():
    (link,) = se.COUNTRY.home_links
    assert link["shape"] == "box" and link["name"] == "HomeQ: homes to rent"
    assert link["url"] == "https://www.homeq.se/search?min_lat={south}&max_lat={north}&min_lng={west}&max_lng={east}"
    assert "zoom" not in link["url"]


def test_module_exposes_the_build_steps():
    from hah.cli import STEPS

    for step in STEPS:
        assert callable(getattr(se, f"build_{step}")), step


def test_indicators_are_canonical_and_plainly_worded():
    ids = [i.id for i in zones_se.INDICATORS]
    assert ids == ["overall", "income", "education", "employment"] and set(ids) <= set(CANONICAL)
    assert [i.id for i in zones_se.INDICATORS if i.featured] == ["overall", "income", "education"]
    overall = zones_se.INDICATORS[0]
    assert (overall.label, overall.chip, overall.scale) == ("Socio-economic conditions", "Conditions", ("Greatest challenges", "Best conditions"))
    for i in zones_se.INDICATORS:
        assert "decile" not in i.help.lower() and "quintile" not in i.help.lower() and "Statistics Sweden" in i.help, i.id
    assert "1 is the tenth with the greatest challenges, 10 the tenth with the best conditions" in zones_se.DECILE_NOTE
    assert "stops at its border" in zones_se.COVERAGE_NOTE


def test_sources_are_scbs_open_tables_and_nothing_about_who_people_are():
    built_from = (zones_se.LOW_STANDARD, zones_se.EDUCATION, zones_se.WORK, zones_se.DESO, zones_se.REGSO_NAMES)
    for src in (*built_from, zones_se.OFFICIAL):
        assert src.licence == "CC0 1.0" and src.key.startswith("se/") and "scb.se/" in src.url and "key=" not in src.url
        # background, birthplace, citizenship, age, civil status, household type, disability benefit
        assert not any(table in src.url for table in zones_se.NOT_READ), src.key
    assert "TAB6685" in zones_se.LOW_STANDARD.url and "valueCodes[Alder]=tot" in zones_se.LOW_STANDARD.url
    assert "TAB6534" in zones_se.EDUCATION.url
    assert "TAB6680" in zones_se.WORK.url and "valueCodes[Kon]=1%2B2" in zones_se.WORK.url and "valueCodes[Alder]=20-65" in zones_se.WORK.url
    for src in (zones_se.LOW_STANDARD, zones_se.EDUCATION, zones_se.WORK):
        assert "vs_DeSO2025" in src.url and "valueCodes[Tid]=2024" in src.url and src.url.endswith("outputFormat=csv")
    assert "vs_RegSO2025" in zones_se.OFFICIAL.url and "TAB6586" in zones_se.OFFICIAL.url
    assert "stat:DeSO_2025" in zones_se.DESO.url and "stat:RegSO_2025" in zones_se.REGSO_NAMES.url


def test_the_three_ingredients(tmp_path):
    v1 = zones_se.low_standard(_rows(LOW_CSV, tmp_path))
    assert v1 == {"0180C6070": 50.0, "1880C1570": 60.0, "0162C1030": 3.0, "0162C1120": 2.0, "1280C1890": 58.0}  # the 66+ row is ignored
    v2 = zones_se.pre_secondary(_rows(EDU_CSV, tmp_path))
    assert v2["0180C6070"] == pytest.approx(32.0) and v2["0162C1120"] == pytest.approx(1.6)
    v3 = zones_se.unemployed(_rows(WORK_CSV, tmp_path))
    assert v3["0180C6070"] == pytest.approx(17.4)  # both sexes together, not the women's row
    assert "1280C1890" not in v3  # suppressed: no figure
    # SCB's formula: the plain mean of the three percentages, for the areas that have all three
    idx = zones_se.index(v1, v2, v3)
    assert idx["1880C1570"] == pytest.approx((60 + 36 + 19.4) / 3) and idx["0162C1120"] == pytest.approx((2 + 1.6 + 1.6) / 3)
    assert set(idx) == {"0180C6070", "1880C1570", "0162C1030", "0162C1120"}


def test_education_needs_every_level_and_counts_the_unknown(tmp_path):
    text = ('"Region","UtbildningsNiva","000007Z6 2024"\n'
            '"A_DeSO2025","21",10\n"A_DeSO2025","3+4",40\n"A_DeSO2025","5",20\n"A_DeSO2025","6",20\n"A_DeSO2025","US",10\n'
            '"B_DeSO2025","21",10\n"B_DeSO2025","3+4",..\n'
            '"C_DeSO2025","21",0\n"C_DeSO2025","3+4",0\n')
    assert zones_se.pre_secondary(_rows(text, tmp_path)) == {"A": 10.0}  # of 100 with the unknown, not of 90


def test_ranking_puts_the_best_conditions_at_ten():
    values = {"overall": {str(i): float(i) for i in range(20)}, "income": {"a": 1.0, "b": 9.0}}
    ranked = zones_se.rank(values)
    assert ranked["overall"]["0"] == 10 and ranked["overall"]["19"] == 1  # the lowest score is the best tenth
    assert ranked["income"]["a"] > ranked["income"]["b"] == 1


def test_names_come_from_the_regso(tmp_path):
    p = tmp_path / "names.csv"
    p.write_text(REGSO_CSV, encoding="utf-8")
    regso = zones_se.regso_names(p)
    assert regso["0162R003"] == "Djursholm södra" and regso["1280R058"] == "Persborg-Törnrosen"  # Malmö's prefix is dropped
    names = zones_se.deso_names([*FEATURES, _deso("2584C1010", "2584R001", 20.2, 67.85)], regso)
    assert names["0162C1030"] == names["0162C1120"] == "Djursholm södra"
    assert names["2584C1010"] == "2584C1010"  # no name for its RegSO: its own code
    assert zones_se.area_code("0114A0010_DeSO2025") == "0114A0010" and zones_se.area_code("0114R001_RegSO2025") == "0114R001"


def test_compare_adds_deso_up_to_regso():
    made = {"a1": 10.0, "a2": 20.0, "b1": 5.0, "c1": 30.0, "d1": 1.0}
    got = zones_se.compare(made, {"a1": 100, "a2": 300, "b1": 50, "c1": 10, "d1": 10},
                           {"a1": "A", "a2": "A", "b1": "B", "c1": "C", "d1": "D"}, {"A": 17.5, "B": 5.0, "C": 30.0})
    # A is (10*100 + 20*300) / 400 = 17.5; D has no published figure
    assert got == {"regso": 3, "pearson": 1.0, "spearman": 1.0, "meanDifference": 0.0}
    assert zones_se.compare({"a1": 1.0}, {"a1": 1}, {"a1": "A"}, {"A": 1.0}) == {"regso": 1}


def test_build_zones_from_stubbed_sources(cache, tmp_path, monkeypatch):
    (cache / "se").mkdir(parents=True)
    (cache / "se/deso-2025.geojsonseq").write_text("\n".join(json.dumps(f) for f in FEATURES) + "\n", encoding="utf-8")
    for src, text, enc in ((zones_se.LOW_STANDARD, LOW_CSV, "iso-8859-1"), (zones_se.EDUCATION, EDU_CSV, "iso-8859-1"),
                           (zones_se.WORK, WORK_CSV, "iso-8859-1"), (zones_se.REGSO_NAMES, REGSO_CSV, "utf-8")):
        (cache / src.key).write_text(text, encoding=enc)
    wanted = []

    def cached_only(src, **kw):
        wanted.append(src.key)
        path = cache / src.key
        assert path.exists(), f"{src.key} would be downloaded"
        return path

    monkeypatch.setattr(zones_se, "fetch", cached_only)
    written = []

    def fake_pmtiles(features, out):
        feats = list(features)
        written.extend(feats)
        return Counter(f["properties"]["nat"] for f in feats)

    monkeypatch.setattr(zones_build, "write_pmtiles", fake_pmtiles)
    meta = se.build_zones(tmp_path)
    assert zones_se.DESO.key not in wanted and zones_se.OFFICIAL.key not in wanted  # the cached lines are enough; no check on a build
    by_code = {f["properties"]["c"]: f["properties"] for f in written}
    # the Malmö area has no overall figure (its third ingredient is suppressed): left out
    assert set(by_code) == {"0180C6070", "1880C1570", "0162C1030", "0162C1120"}
    assert set(by_code["1880C1570"]) == {"c", "n", "nat", "overall", "income", "education", "employment"}
    assert by_code["1880C1570"]["overall"] == 1 and by_code["1880C1570"]["n"] == "Vivalla" and by_code["1880C1570"]["nat"] == "se"
    assert by_code["0162C1120"]["n"] == "Djursholm södra"
    assert by_code["0162C1120"]["overall"] > by_code["0162C1030"]["overall"] > by_code["0180C6070"]["overall"] > by_code["1880C1570"]["overall"]
    # the lowest share on a low income ranks highest; five areas have an income figure, four an overall one
    assert by_code["0162C1120"]["income"] > by_code["0162C1030"]["income"] > by_code["0180C6070"]["income"] > by_code["1880C1570"]["income"] == 1
    assert meta["nations"] == {"se": {"name": "Sweden", "zones": 4}}
    saved = json.loads((tmp_path / "zones-meta.json").read_text())
    assert saved == meta and saved["decileNote"].startswith("Ranked among Sweden's neighbourhoods")
    assert [i["id"] for i in saved["indicators"]] == ["overall", "income", "education", "employment"]
    assert saved["indicators"][0]["words"]["chip"] == "Conditions" and saved["indicators"][0]["words"]["scale"] == ["Greatest challenges", "Best conditions"]
    assert all(s["licence"] == "CC0 1.0" for s in saved["sources"]) and len(saved["sources"]) == 4


def test_postcodes_come_from_geonames_inside_the_box(cache):
    z = cache / se.POSTCODES.key
    z.parent.mkdir(parents=True)
    with zipfile.ZipFile(z, "w") as f:
        f.writestr("readme.txt", "about")
        f.writestr("SE.txt", "SE\t752 37\tUppsala\tUppsala\tC\t\t\t\t\t59.8449\t17.639\t4\n"
                             "SE\t111 22\tStockholm\tStockholm\tAB\t\t\t\t\t59.3326\t18.0649\t4\n"
                             "SE\t999 99\tNowhere\t\t\t\t\t\t\t50.0\t5.0\t1\n")
    assert list(se.postcodes()) == [("752 37", 17.639, 59.8449), ("111 22", 18.0649, 59.3326)]
    assert se.POSTCODES.url == "https://download.geonames.org/export/zip/SE.zip"


def test_postcodes_are_keyed_by_their_digits(tmp_path):
    from hah.geocode import build_pattern_postcodes

    build_pattern_postcodes([("752 37", 17.639, 59.8449), ("75237", 17.641, 59.8451)], tmp_path, shard=se.COUNTRY.postcode.shard)
    assert json.loads((tmp_path / "geocode/pc/75.json").read_text()) == {"75237": [17.64, 59.845]}


def test_the_national_feed_is_the_only_one():
    (feed,) = se.feeds()
    assert feed.id == "sverige" and not feed.coach and feed.timezone is None
    assert feed.source.url == "https://api.resrobot.se/gtfs/sweden.zip" and feed.source.key == "transit/se/gtfs-sverige-2.zip"
    assert feed.source.licence == "CC0 1.0" and "key" not in feed.source.url
    assert se.GTFS_MIRROR.startswith("https://files.mobilitydatabase.org/") and "samtrafiken.se" not in se.GTFS_MIRROR


def test_build_manifest(tmp_path):
    (tmp_path / "roads").mkdir()
    (tmp_path / "basemap").mkdir()
    (tmp_path / "zones-meta.json").write_text(json.dumps(zones_se.scb_meta(6160)))
    (tmp_path / "roads/roads-meta.json").write_text(json.dumps({
        "walk": {"z": 12, "maxSpeedMs": 1.34}, "cycle": {"z": 11, "maxSpeedMs": 4.4}, "drive": {"z": 10, "maxSpeedMs": 34.7}}))
    (tmp_path / "basemap/basemap-meta.json").write_text(json.dumps(
        {"file": "basemap/se.pmtiles", "glyphs": "basemap/fonts/{fontstack}/{range}.pbf", "sprite": "basemap/sprites/v4", "maxzoom": 12}))
    m = se.build_manifest(tmp_path)
    jsonschema.validate(m, manifest_mod.SCHEMA)
    assert (m["id"], m["name"], m["units"], m["locale"]) == ("se", "Sweden", "metric", "en-GB")
    assert m["bbox"] == se.BBOX and m["area"][:len(se.AREA)] == se.AREA
    assert m["geocode"]["postcode"] == "pattern" and m["geocode"]["language"] == "sv"
    assert m["geocode"]["countryNames"] == ["Sweden", "Sverige", "SE"]
    assert m["geocode"]["postcodeFormat"] == {"pattern": r"\d{3}\s?\d{2}", "shard": 2, "position": "before-town", "label": "Postcode"}
    assert m["portals"] == [] and m["listings"]["channels"] == ["rent"]
    assert m["homeLinks"] == [{"name": "HomeQ: homes to rent", "shape": "box",
                               "url": "https://www.homeq.se/search?min_lat={south}&max_lat={north}&min_lng={west}&max_lng={east}"}]
    assert m["modes"]["train"]["label"] == "Train, metro & tram"
    assert [i["id"] for i in m["zones"]["indicators"]] == ["overall", "income", "education", "employment"]
    texts = " ".join(a["text"] for a in m["attribution"])
    assert "Statistics Sweden" in texts and "doesn't endorse" in texts and "DeSO 2025" in texts and "GeoNames" in texts and "Samtrafiken" in texts
