"""The Ireland adapter. No network and no GDAL: every source is stubbed (CI has neither)."""

import json
import re
import zipfile
from collections import Counter

import jsonschema
import pytest

from hah import manifest as manifest_mod
from hah.geocode import build_pattern_postcodes
from hah.regions import ie
from hah.regions.country import PostcodeFormat
from hah.zones import build as zones_build
from hah.zones import ie as zones_ie
from hah.zones.canonical import CANONICAL


@pytest.fixture
def cache(tmp_path, monkeypatch):
    c = tmp_path / "cache"
    monkeypatch.setenv("HAH_CACHE", str(c))
    return c


def _row(code, *, work=100, jobless=5, early=20, degree=40, adults=110, not_stated=10, manual=15, classed=120, other=20,
         council=5, households=60, tenure_ns=0, **extra):
    """A SAPS row: counts for the columns the index reads, plus columns it must never read."""
    return {
        "GUID": f"g-{code}", "GEOGID": code, "GEOGDESC": code,
        "T8_1_WT": work, "T8_1_LFFJT": 0, "T8_1_STUT": jobless, "T8_1_LTUT": 0, "T8_1_TT": work + jobless + 50,
        "T10_4_NFT": 0, "T10_4_PT": early // 2, "T10_4_LST": early - early // 2,
        "T10_4_ODNDT": 0, "T10_4_HDPQT": degree, "T10_4_PDT": 0, "T10_4_DT": 0, "T10_4_NST": not_stated, "T10_4_TT": adults,
        "T9_1_SST": manual, "T9_1_UST": 0, "T9_1_OTHGEUT": other, "T9_1_TT": classed + other,
        "T6_3_RLAH": council, "T6_3_NSH": tenure_ns, "T6_3_TH": households,
        # protected or dropped: age, lone parents, ethnicity, religion, Irish speakers, disability, health, cars
        "T1_1AGETT": 300, "T4_3_FTLPT": 99, "T2_2_BBI": 99, "T2_4_CA": 99, "T3_1YES": 99, "T12_1_T": 99, "T12_3_VBT": 99,
        "T15_1_NC": 99, "T15_1_TC": 100, **extra,
    }


SAPS_ROWS = [
    _row("268001001", jobless=40, early=70, degree=5, manual=60, council=40),  # the most hardship on every measure
    _row("268001002", jobless=12, early=35, degree=25, manual=30, council=12),
    _row("267001003/01", jobless=2, early=5, degree=85, manual=4, council=0),  # the least; an id with a suffix
    _row("267001004", work=8, jobless=1, adults=14, not_stated=2, early=3, degree=5, classed=12, other=3, manual=1,
         households=6, council=1),  # a hall of residence: too few people for any rate
    _row("267001005", work=10, jobless=2, early=20, degree=50, manual=10, council=3),  # no labour force to speak of
    {**_row("Ireland"), "GEOGID": "Ireland"},  # the national total row
]


def _write_saps(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    cols = list(SAPS_ROWS[0])
    lines = [",".join(cols)] + [",".join(f'"{r.get(c, "")}"' if "/" in str(r.get(c, "")) else str(r.get(c, "")) for c in cols) for r in SAPS_ROWS]
    path.write_text("﻿" + "\n".join(lines) + "\n", encoding="utf-8")


def _square(lon, lat, d=0.01):
    return {"type": "MultiPolygon", "coordinates": [[[[lon, lat], [lon + d, lat], [lon + d, lat + d], [lon, lat + d], [lon, lat]]]]}


def _boundary(code, ed, lon, lat):
    return {"type": "Feature", "properties": {"SA_PUB2022": code, "ED_ENGLISH": ed, "COUNTY_ENGLISH": "DUBLIN CITY"}, "geometry": _square(lon, lat)}


BOUNDARIES = [
    _boundary("268001001", "BALLYMUN B", -6.27, 53.39),
    _boundary("268001002", "ARRAN QUAY B", -6.28, 53.35),
    _boundary("267001003/01", "FOXROCK-CARRICKMINES", -6.18, 53.26),
    _boundary("267001004", "CLONSKEAGH-BELFIELD", -6.22, 53.31),
    _boundary("267001005", "ST. MARY'S (PART)", -6.35, 53.71),
    _boundary("999999999", "NOWHERE", -6.0, 53.0),  # a boundary with no census row
]


def test_region_config():
    assert ie.REGION == {"id": "ie", "name": "Ireland", "bbox": [-10.7, 51.3, -5.3, 55.5],
                         "defaultView": {"center": [-8.0, 53.4], "zoom": 6}, "units": "metric"}
    w, s, e, n = ie.REGION["bbox"]
    for name, (lon, lat) in {"Dublin": (-6.2603, 53.3498), "Cork": (-8.4756, 51.8985), "University of Galway": (-9.0605, 53.279),
                             "Clifden": (-10.019, 53.489), "Knock (F12)": (-8.9196, 53.7939), "Malin Head": (-7.37, 55.38),
                             "Mizen Head": (-9.82, 51.45), "Dingle": (-10.27, 52.14), "Rosslare": (-6.34, 52.25),
                             # the box is the whole island: people commute across the border
                             "Belfast": (-5.93, 54.6), "Derry": (-7.32, 55.0), "Newry": (-6.34, 54.18), "Bangor": (-5.67, 54.66)}.items():
        assert w < lon < e and s < lat < n, name
    for name, (lon, lat) in {"Stranraer": (-5.03, 54.9), "Holyhead": (-4.63, 53.31), "Isle of Man": (-4.5, 54.2)}.items():
        assert not (w < lon < e and s < lat < n), name
    c = ie.COUNTRY
    assert (c.profile, c.locale, c.units, c.timezone, c.holidays, c.basemap_max_zoom) == ("ie", "en-GB", "metric", "Europe/Dublin", "IE", 13)
    assert c.admin_levels == (2, 4, 6) and c.show_level == 6 and c.home == "Éire / Ireland"
    assert c.country_names == ("Ireland", "Éire", "Eire", "Republic of Ireland", "IE", "IRL", "Northern Ireland")
    assert c.address_points is None and c.language is None
    assert c.portals == [] and c.home_links == [] and c.listings is None  # no homes source was verified
    assert c.osm[0].url == "https://download.geofabrik.de/europe/ireland-and-northern-ireland-latest.osm.pbf"
    assert c.osm[0].key == "osm/ireland-and-northern-ireland-latest.osm.pbf"
    assert c.mode_labels == {"train": "Train, DART & Luas"}


def test_module_exposes_the_build_steps():
    from hah.cli import STEPS

    for step in STEPS:
        assert callable(getattr(ie, f"build_{step}")), step


def test_eircode_format():
    fmt = ie.COUNTRY.postcode
    assert isinstance(fmt, PostcodeFormat)
    assert fmt.manifest() == {"pattern": r"(?:[AC-FHKNPRTV-Y]\d{2}|D6W)(?:\s?[0-9AC-FHKNPRTV-Y]{4})?", "shard": 3, "position": "end",
                              "label": "Eircode", "areaLabel": "Eircode area", "areas": [3]}
    whole = re.compile(fmt.pattern, re.IGNORECASE)
    for good in ("D02 X285", "D02X285", "d6w f6p8", "A65 F4E2", "F12", "D6W", "T12 AC34"):
        assert whole.fullmatch(good), good
    for bad in ("BT1 5GS", "B12", "D02 X28", "12345", "SW1A 1AA", "G12 8QQ", "O12"):
        assert not whole.fullmatch(bad), bad


def test_postcodes_are_the_routing_keys_from_geonames(cache, tmp_path):
    z = cache / ie.POSTCODES.key
    z.parent.mkdir(parents=True)
    with zipfile.ZipFile(z, "w") as f:
        f.writestr("readme.txt", "about")
        f.writestr("IE.txt", "IE\tD02\tDublin 2\tLeinster\tL\tDublin City\tD\t\t\t53.3389\t-6.2525\t4\n"
                             "IE\tF12\tKnock\tConnacht\tC\tMayo\tMO\t\t\t53.7939\t-8.9196\t4\n"
                             "IE\tD6W\tDublin 6W\tLeinster\tL\tDublin City\tD\t\t\t53.3089\t-6.3019\t4\n"
                             "IE\tX99\tElsewhere\t\t\t\t\t\t\t40.0\t-3.0\t4\n")
    rows = list(ie.postcodes())
    assert rows == [("D02", -6.2525, 53.3389), ("F12", -8.9196, 53.7939), ("D6W", -6.3019, 53.3089)]
    meta = build_pattern_postcodes(rows, tmp_path, shard=3, areas=(3,))
    assert meta == {"postcodes": 3, "outwards": 3}
    assert json.loads((tmp_path / "geocode/pc/D02.json").read_text()) == {"D02": [-6.2525, 53.3389]}
    assert ie.POSTCODES.url == "https://download.geonames.org/export/zip/IE.zip"


def test_feeds_are_the_national_file_alone():
    feeds = ie.feeds()
    assert [f.id for f in feeds] == ["nta"] and not feeds[0].coach and feeds[0].timezone is None
    src = feeds[0].source
    assert src.url == "https://www.transportforireland.ie/transitData/Data/GTFS_All.zip" and src.licence == "CC BY 4.0"
    assert src.key == "transit/ie/nta-all.zip"
    assert ie.COUNTRY.feeds is ie.feeds


def test_indicators_are_canonical_and_plainly_worded():
    ids = [i.id for i in zones_ie.INDICATORS]
    assert ids == ["overall", "education", "employment"] and set(ids) <= set(CANONICAL)
    assert all(i.featured for i in zones_ie.INDICATORS)
    overall = zones_ie.INDICATORS[0]
    assert (overall.label, overall.chip, overall.source) == ("Deprivation", "Deprivation", "Pobal HP Deprivation Index 2022")
    assert overall.scale == ("Most disadvantaged", "Most affluent") and overall.ends == ("Anywhere", "Only the most affluent areas")
    assert "Pobal HP" in overall.help and "lone parents" in overall.help
    # the caution names the protected ingredients and why to be careful; the Census figures need none
    assert re.search(r"lone parents.*children and older people", overall.caution) and overall.caution.endswith("not to rule people out.")
    assert [i.id for i in zones_ie.INDICATORS if i.caution] == ["overall"]
    for i in zones_ie.INDICATORS:
        text = i.help.lower()
        assert "decile" not in text and "quintile" not in text and "homearea.info" not in text, i.id
    assert zones_ie.SAPS.licence == "CC BY 4.0" and zones_ie.BOUNDARIES.licence == "CC BY 4.0"
    assert zones_ie.POBAL.licence.startswith("none stated") and zones_ie.POBAL_ITEM in zones_ie.POBAL.url
    assert "1 is the most disadvantaged tenth on the Pobal HP index and 10 the most affluent" in zones_ie.DECILE_NOTE
    assert "Northern Ireland has its own map" in zones_ie.COVERAGE_NOTE


def test_the_census_indicators_read_no_protected_column(cache):
    """Every column the measures touch is a clean one: a row that has only those gives the same
    rates as one carrying age, families, ethnicity, religion, language and health."""
    seen = set()

    class Spy(dict):
        def get(self, key, default=None):
            seen.add(key)
            return super().get(key, default)

    rates = zones_ie.rates([Spy(r) for r in SAPS_ROWS[:3]])
    assert seen == {"T8_1_WT", "T8_1_LFFJT", "T8_1_STUT", "T8_1_LTUT", "T10_4_NFT", "T10_4_PT", "T10_4_LST", "T10_4_ODNDT",
                    "T10_4_HDPQT", "T10_4_PDT", "T10_4_DT", "T10_4_NST", "T10_4_TT"}
    assert not any(c.startswith(("T1_", "T2_", "T3_", "T4_", "T5_", "T12_", "T15_")) for c in seen)
    assert set(rates) == set(zones_ie.MEASURES) == {*zones_ie.EDUCATION, *zones_ie.EMPLOYMENT}


def test_rates_leave_out_not_stated_and_small_denominators():
    r = zones_ie.rates(SAPS_ROWS[:5])
    a = "268001001"
    assert r["unemployment"][a] == pytest.approx(40 / 140)  # of the labour force, not of everyone over 15
    assert r["little_schooling"][a] == pytest.approx(70 / 100)  # "not stated" is out of the denominator
    assert r["no_degree"][a] == pytest.approx(95 / 100)
    assert all("267001004" not in v for v in r.values())  # every denominator under 20: missing, not zero
    assert "267001005" not in r["unemployment"] and "267001005" in r["no_degree"]


#: Pobal's relative scores (higher is more affluent) for the SAPS sample, and one area SAPS lacks
POBAL_SCORES = {"268001001": -31.2, "268001002": -4.5, "267001003/01": 22.8, "267001004": 3.1, "267001005": 0.4}


def _write_pobal(path, scores=POBAL_SCORES):
    path.parent.mkdir(parents=True, exist_ok=True)
    head = ("OBJECTID,ed_english,county_eng,small_area_id,pobal_hp_index_2022,pobal_hp_description_2022,population,"
            "population_change__,age_dependacy_ratio_2022__,lone_parent_ratio_2022__")
    rows = [f'{i},Somewhere,Dublin,{code},{v},Label,300,1.0,30.0,{"" if v is None else 12.5}' for i, (code, v) in enumerate(scores.items())]
    path.write_text("\ufeff" + head + "\n" + "\n".join(rows) + "\n", encoding="utf-8")
    return path


def test_pobal_scores_are_read_by_small_area(tmp_path):
    got = zones_ie.read_pobal(_write_pobal(tmp_path / "p.csv", {**POBAL_SCORES, "267001006": None}))
    assert got == POBAL_SCORES  # a blank score is missing
    (tmp_path / "bad.csv").write_text("small_area_id,score\n1,2\n")
    with pytest.raises(RuntimeError, match="pobal_hp_index_2022"):
        zones_ie.read_pobal(tmp_path / "bad.csv")


def test_ranking_puts_the_most_affluent_at_ten(cache):
    ranked = zones_ie.rank(SAPS_ROWS[:5], POBAL_SCORES)
    assert set(ranked) == {"overall", "education", "employment"}
    # five areas are ranked, so the top one is in the ninth tenth: what matters is the direction
    assert ranked["overall"]["268001001"] == 1 and ranked["overall"]["267001003/01"] == max(ranked["overall"].values()) == 9
    assert ranked["overall"]["268001001"] < ranked["overall"]["268001002"] < ranked["overall"]["267001003/01"]
    assert "267001004" in ranked["overall"]  # Pobal scored the hall of residence; SAPS has too few people
    assert ranked["education"]["268001001"] == 1 and ranked["employment"]["267001003/01"] == max(ranked["employment"].values())
    assert "267001004" not in ranked["education"] and "267001005" not in ranked["employment"]
    assert all(1 <= d <= 10 for v in ranked.values() for d in v.values())


def test_read_saps_skips_the_national_row(cache, tmp_path):
    p = tmp_path / "saps.csv"
    _write_saps(p)
    rows = list(zones_ie.read_saps(p))
    assert [r["GEOGID"] for r in rows] == ["268001001", "268001002", "267001003/01", "267001004", "267001005"]
    assert rows[0]["GUID"] == "g-268001001"  # the byte-order mark is not part of the first column's name


def test_place_names():
    for raw, name in {"BALLYMUN B": "Ballymun B", "DÚN LAOGHAIRE-EAST CENTRAL": "Dún Laoghaire-East Central",
                      "ST. MARY'S (PART)": "St. Mary's (Part)", "CARRICK-ON-SUIR URBAN": "Carrick-on-Suir Urban",
                      "CARRIGALINE/MONKSTOWN": "Carrigaline/Monkstown", "DUNDALK NO. 1 URBAN": "Dundalk No. 1 Urban",
                      "O'BRIENSBRIDGE": "O'Briensbridge", "NEWCASTLE AND KILCOOLE": "Newcastle and Kilcoole", "": ""}.items():
        assert zones_ie.place_name(raw) == name


def test_build_zones_joins_the_index_to_the_small_areas(cache, tmp_path, monkeypatch):
    _write_saps(cache / zones_ie.SAPS.key)
    _write_pobal(cache / zones_ie.POBAL.key)
    lines = cache / "ie/small-areas-2022.geojsonseq"
    lines.write_text("\n".join(json.dumps(f) for f in BOUNDARIES) + "\n", encoding="utf-8")
    (cache / zones_ie.BOUNDARIES.key).write_text("{}")  # cached: nothing is downloaded, and ogr2ogr isn't run
    written = []

    def fake_pmtiles(features, out):
        feats = list(features)
        written.extend(feats)
        return Counter(f["properties"]["nat"] for f in feats)

    monkeypatch.setattr(zones_build, "write_pmtiles", fake_pmtiles)
    meta = ie.build_zones(tmp_path)
    by_code = {f["properties"]["c"]: f["properties"] for f in written}
    assert set(by_code) == {"268001001", "268001002", "267001003/01", "267001004", "267001005"}  # not the unknown boundary
    assert by_code["268001001"] == {"c": "268001001", "n": "Ballymun B", "nat": "ie", "overall": 1, "education": 1, "employment": 1}
    assert by_code["267001003/01"]["n"] == "Foxrock-Carrickmines" and by_code["267001003/01"]["overall"] == 9  # the top of five
    assert "employment" not in by_code["267001005"] and by_code["267001005"]["n"] == "St. Mary's (Part)"
    assert set(by_code["267001004"]) == {"c", "n", "nat", "overall"}  # the hall: Pobal's score alone
    assert set().union(*by_code.values()) == {"c", "n", "nat", "overall", "education", "employment"}
    assert meta["nations"] == {"ie": {"name": "Ireland", "zones": 5}}
    saved = json.loads((tmp_path / "zones-meta.json").read_text())
    assert saved == meta and [i["id"] for i in saved["indicators"]] == ["overall", "education", "employment"]
    words = saved["indicators"][0]["words"]
    assert words["chip"] == "Deprivation" and words["scale"] == ["Most disadvantaged", "Most affluent"]
    assert [lv["label"] for lv in words["levels"]] == ["Any", "Avoid the highest 30%", "Lower half", "Lowest 30%", "Lowest 10%"]
    assert words["caution"] == zones_ie.CAUTION and "caution" not in saved["indicators"][1]["words"]
    assert saved["indicators"][1]["words"]["levels"][3]["label"] == "Best 30%"
    assert [s["licence"] for s in saved["sources"]][1:] == ["CC BY 4.0", "CC BY 4.0"] and "Pobal" in saved["sources"][0]["name"]


def test_build_manifest(tmp_path):
    (tmp_path / "roads").mkdir()
    (tmp_path / "basemap").mkdir()
    (tmp_path / "zones-meta.json").write_text(json.dumps(zones_ie.zones_meta(18919)))
    (tmp_path / "roads/roads-meta.json").write_text(json.dumps({
        "walk": {"z": 12, "maxSpeedMs": 1.34}, "cycle": {"z": 11, "maxSpeedMs": 4.4}, "drive": {"z": 10, "maxSpeedMs": 34.7}}))
    (tmp_path / "basemap/basemap-meta.json").write_text(json.dumps(
        {"file": "basemap/ie.pmtiles", "glyphs": "basemap/fonts/{fontstack}/{range}.pbf", "sprite": "basemap/sprites/v4", "maxzoom": 13}))
    m = ie.build_manifest(tmp_path)
    jsonschema.validate(m, manifest_mod.SCHEMA)
    assert (m["id"], m["name"], m["units"], m["locale"]) == ("ie", "Ireland", "metric", "en-GB")
    assert m["geocode"]["postcode"] == "pattern" and m["geocode"]["postcodeFormat"]["label"] == "Eircode"
    assert m["geocode"]["postcodeFormat"]["areas"] == [3] and "language" not in m["geocode"]
    assert m["geocode"]["countryNames"] == ["Ireland", "Éire", "Eire", "Republic of Ireland", "IE", "IRL", "Northern Ireland"]
    assert m["portals"] == [] and "homeLinks" not in m and "listings" not in m
    assert m["modes"]["train"]["label"] == "Train, DART & Luas"
    assert [i["id"] for i in m["zones"]["indicators"]] == ["overall", "education", "employment"]
    texts = " ".join(a["text"] for a in m["attribution"])
    assert "Central Statistics Office" in texts and "doesn't endorse" in texts and "Tailte Éireann" in texts and "GeoNames" in texts
    assert "Pobal HP Deprivation Index 2022" in texts and "Haase" in texts and "own index" not in texts
    assert m["zones"]["indicators"][0]["words"]["caution"] == zones_ie.CAUTION
