"""The Norway adapter. No network and no GDAL: every source is stubbed (CI has neither)."""

import json
import zipfile
from collections import Counter

import jsonschema
import pytest

from hah import manifest as manifest_mod
from hah.regions import no
from hah.regions.country import PostcodeFormat
from hah.zones import build as zones_build
from hah.zones import no as zones_no
from hah.zones.canonical import CANONICAL
from hah.zones.index import deciles


@pytest.fixture
def cache(tmp_path, monkeypatch):
    c = tmp_path / "cache"
    monkeypatch.setenv("HAH_CACHE", str(c))
    return c


def _stat(rows, household_types=("0000",), years=("2024",)):
    """SSB's JSON-stat 2 answer for table 06944: ``rows`` are (region code, label, income, households)."""
    values = []
    for _code, _label, income, households in rows:
        for _t in household_types:
            for v in (income, households):
                values.extend([v] * len(years))
    return {
        "class": "dataset",
        "id": ["Region", "HusholdType", "ContentsCode", "Tid"],
        "size": [len(rows), len(household_types), 2, len(years)],
        "dimension": {
            "Region": {"category": {"index": {r[0]: i for i, r in enumerate(rows)}, "label": {r[0]: r[1] for r in rows}}},
            "HusholdType": {"category": {"index": {t: i for i, t in enumerate(household_types)}}},
            "ContentsCode": {"category": {"index": {"InntSkatt": 0, "AntallHushold": 1}}},
            "Tid": {"category": {"index": {y: i for i, y in enumerate(years)}}},
        },
        "value": values,
    }


ROWS = [
    ("0", "Hele landet", 676100, 2616826),         # the country
    ("0301", "Oslo - Oslove", 648000, 372000),     # a kommune
    ("030101", "Gamle Oslo", 560000, 30000),       # a city district (six digits)
    ("03010100", "Sentrum 1", 466000, 841),
    ("03010400", "Filipstad", None, None),         # too few households: no figure
    ("03015000", "Holmenkollen", 1010000, 2100),
    ("32010300", "Voll", 1202600, 2147),
    ("50011200", "Midtbyen", 459600, 3013),
    ("02190300", "Voll (-2019)", None, 0),         # an old code
    ("03010101", "not a delområde", 999999, 10),   # eight digits, but a grunnkrets' ending
]
STAT = _stat(ROWS)


def _square(lon, lat, d=0.01):
    return {"type": "MultiPolygon", "coordinates": [[[[lon, lat], [lon + d, lat], [lon + d, lat + d], [lon, lat + d], [lon, lat]]]]}


def _delomrade(code, lon, lat):
    return {"type": "Feature", "properties": {"delomrade": code}, "geometry": _square(lon, lat)}


BOUNDARIES = [_delomrade("030101", 10.74, 59.91), _delomrade("030104", 10.71, 59.90), _delomrade("030150", 10.66, 59.96),
              _delomrade("320103", 10.58, 59.93), _delomrade("500112", 10.39, 63.43)]


def test_region_config():
    r = no.REGION
    assert (r["id"], r["name"], r["units"]) == ("no", "Norway", "metric")
    assert r["bbox"] == [3.92, 57.63, 31.97, 71.59] == no.BBOX and r["area"] == no.AREA and len(no.AREA) == 47
    c = no.COUNTRY
    inside = {"Oslo": (10.7522, 59.9139), "Bergen": (5.3221, 60.3913), "NTNU Gløshaugen": (10.4021, 63.4195),
              "Røros": (11.3842, 62.5747), "Tromsø 9008": (18.955, 69.649), "Stavanger": (5.733, 58.970),
              "Kristiansand": (7.996, 58.147), "Nordkapp": (25.784, 71.170), "Kirkenes": (30.045, 69.727),
              "Lindesnes": (7.047, 57.983), "Å i Lofoten": (12.98, 67.88), "Ålesund": (6.155, 62.472), "Halden": (11.387, 59.123)}
    for name, (lon, lat) in inside.items():
        assert c.within(lon, lat), name
    outside = {"Longyearbyen": (15.63, 78.22), "Stockholm": (18.07, 59.33), "Göteborg": (11.97, 57.71), "Rovaniemi": (25.72, 66.50),
               "København": (12.57, 55.68)}
    for name, (lon, lat) in outside.items():
        assert not c.within(lon, lat), name
    assert (c.profile, c.locale, c.timezone, c.holidays, c.basemap_max_zoom, c.language) == ("no", "en-GB", "Europe/Oslo", "NO", 13, "nb")
    assert c.admin_levels == (2, 4, 7) and c.show_level == 4 and c.home == "Norge"
    assert c.country_names == ("Norway", "Norge", "Noreg", "NO")
    assert isinstance(c.postcode, PostcodeFormat)
    assert c.postcode.manifest() == {"pattern": r"\d{4}", "shard": 2, "position": "before-town", "label": "Postcode"}
    assert c.portals == ["finn"] and c.home_links == [] and c.listings is None
    assert c.osm[0].url == "https://download.geofabrik.de/europe/norway-latest.osm.pbf" and c.osm[0].key == "osm/norway-latest.osm.pbf"
    assert c.mode_labels == {"train": "Train, metro & tram"}


def test_module_exposes_the_build_steps():
    from hah.cli import STEPS

    for step in STEPS:
        assert callable(getattr(no, f"build_{step}")), step


def test_one_indicator_plainly_worded():
    assert [i.id for i in zones_no.INDICATORS] == ["income"] and set(i.id for i in zones_no.INDICATORS) <= set(CANONICAL)
    ind = zones_no.INDICATORS[0]
    assert (ind.label, ind.chip, ind.featured) == ("Household income", "Income", True)
    assert ind.scale == ("Lowest incomes", "Highest incomes") and ind.ends == ("Anywhere", "Only the highest-income areas")
    assert "decile" not in ind.help.lower() and "median" not in ind.help.lower()
    assert "middle household" in ind.help and "after tax" in ind.help and "Statistics Norway" in ind.help
    assert "isn't adjusted for household size" in ind.help and "rank lower than they are" in ind.help
    assert "1 is the lowest-income tenth, 10 the highest" in zones_no.decile_note("2024") and "in 2024" in zones_no.decile_note("2024")
    assert zones_no.SSB_LICENCE == "CC BY 4.0" and zones_no.GRUNNKRETSER.licence == "CC BY 4.0"


def test_the_query_asks_for_all_households_only():
    by_code = {q["code"]: q["selection"] for q in zones_no.SSB_QUERY["query"]}
    assert by_code["HusholdType"] == {"filter": "item", "values": ["0000"]}  # never the split by family
    assert by_code["ContentsCode"]["values"] == ["InntSkatt", "AntallHushold"]
    assert by_code["Tid"] == {"filter": "top", "values": ["1"]}  # the latest year
    assert zones_no.SSB_QUERY["response"] == {"format": "json-stat2"}


def test_reader_keeps_delomrader_with_a_figure():
    names, income, households, year = zones_no.read_income(STAT)
    assert year == "2024"
    # the country, the kommune, the city district, the old code, the area without a figure and
    # the grunnkrets-like code are all left out
    assert income == {"030101": 466000.0, "030150": 1010000.0, "320103": 1202600.0, "500112": 459600.0}
    assert names == {"030101": "Sentrum 1", "030150": "Holmenkollen", "320103": "Voll", "500112": "Midtbyen"}
    assert households["320103"] == 2147 and "030104" not in households
    ranked = deciles(income)
    # 10 is the highest income, 1 the lowest
    assert ranked["320103"] == max(ranked.values()) and ranked["500112"] == 1
    assert ranked["500112"] < ranked["030101"] < ranked["030150"] < ranked["320103"]


def test_reader_refuses_the_split_by_household_type_and_more_than_one_year():
    with pytest.raises(ValueError, match="all households"):
        zones_no.read_income(_stat(ROWS, household_types=("0000", "0004")))  # single parents: family status
    with pytest.raises(ValueError, match="all households"):
        zones_no.read_income(_stat(ROWS, household_types=("0001",)))
    with pytest.raises(ValueError, match="one year"):
        zones_no.read_income(_stat(ROWS, years=("2023", "2024")))


def test_reader_takes_a_list_index_and_sparse_values():
    stat = json.loads(json.dumps(STAT))
    stat["dimension"]["Region"]["category"]["index"] = [r[0] for r in ROWS]
    stat["value"] = {str(i): v for i, v in enumerate(STAT["value"]) if v is not None}
    assert zones_no.read_income(stat)[1] == zones_no.read_income(STAT)[1]


def test_fetch_income_posts_once_and_caches(cache):
    calls = []

    class Reply:
        def raise_for_status(self):
            pass

        def json(self):
            return STAT

    class Session:
        def post(self, url, json=None, headers=None, timeout=None):
            calls.append((url, json))
            return Reply()

    path = zones_no.fetch_income(session=Session())
    assert path == cache / "no/ssb-06944-income.json" and json.loads(path.read_text()) == STAT
    assert calls == [("https://data.ssb.no/api/v0/no/table/06944", zones_no.SSB_QUERY)]
    assert zones_no.fetch_income(session=Session()) == path and len(calls) == 1  # the cache answers

    class Wrong(Session):
        def post(self, *a, **k):
            r = Reply()
            r.json = lambda: {"error": "Parameter error"}
            return r

    with pytest.raises(RuntimeError):
        zones_no.fetch_income(refresh=True, session=Wrong())
    assert json.loads(path.read_text()) == STAT  # a bad answer doesn't replace a good one


def _cached(cache, boundaries=BOUNDARIES):
    (cache / "no").mkdir(parents=True)
    (cache / "no/ssb-06944-income.json").write_text(json.dumps(STAT), encoding="utf-8")
    (cache / "no/delomrader.geojsonseq").write_text("\n".join(json.dumps(f) for f in boundaries) + "\n", encoding="utf-8")


def test_build_zones_joins_income_to_the_delomrader(cache, tmp_path, monkeypatch):
    _cached(cache)
    monkeypatch.setattr(zones_no, "fetch", lambda src: pytest.fail("the cached lines are enough"))
    written = []

    def fake_pmtiles(features, out):
        feats = list(features)
        written.extend(feats)
        return Counter(f["properties"]["nat"] for f in feats)

    monkeypatch.setattr(zones_build, "write_pmtiles", fake_pmtiles)
    meta = no.build_zones(tmp_path)
    by_code = {f["properties"]["c"]: f["properties"] for f in written}
    assert set(by_code) == {"030101", "030150", "320103", "500112"}  # Filipstad has a boundary but no figure
    # four areas ranked into tenths: 1, 3, 6 and 8, the highest income highest
    assert by_code["320103"] == {"c": "320103", "n": "Voll", "nat": "no", "income": 8}
    assert [by_code[c]["income"] for c in ("500112", "030101", "030150", "320103")] == [1, 3, 6, 8]
    assert by_code["500112"] == {"c": "500112", "n": "Midtbyen", "nat": "no", "income": 1}
    for props in by_code.values():
        assert set(props) == {"c", "n", "nat", "income"}  # no overall, nothing else
    assert meta["nations"] == {"no": {"name": "Norway", "zones": 4}}
    saved = json.loads((tmp_path / "zones-meta.json").read_text())
    assert saved == meta and [i["id"] for i in saved["indicators"]] == ["income"] and saved["indicators"][0]["featured"]
    assert saved["decileNote"].startswith("Ranked among Norway's neighbourhoods") and "in 2024" in saved["decileNote"]
    assert "stop at the border" in saved["coverageNote"]
    assert [s["licence"] for s in saved["sources"]] == ["CC BY 4.0", "CC BY 4.0"] and saved["sources"][0]["name"].endswith(", 2024")


def test_build_zones_fails_when_boundaries_are_missing_or_empty(cache, tmp_path, monkeypatch):
    monkeypatch.setattr(zones_build, "write_pmtiles", lambda features, out: Counter(f["properties"]["nat"] for f in features))
    _cached(cache, BOUNDARIES[:1])
    with pytest.raises(RuntimeError, match="missing boundaries"):
        no.build_zones(tmp_path)
    (cache / "no/delomrader.geojsonseq").write_text(json.dumps({"type": "Feature", "properties": {"delomrade": "030101"}, "geometry": None}) + "\n")
    with pytest.raises(RuntimeError, match="has no outline"):
        no.build_zones(tmp_path)


REGISTER = ("﻿lokalid;kommunenummer;kommunenavn;adressetype;adressenavn;nummer;bokstav;EPSG-kode;Nord;Øst;postnummer;poststed\n"
            "1;0301;OSLO;vegadresse;Storgata;5;B;4258;59.914000;10.752000;0184;OSLO\n"
            "2;0301;OSLO;vegadresse;Henriks vei;7;;4258;59.915000;10.753000;0184;OSLO\n"
            "3;2100;SVALBARD;vegadresse;Vei 500;1;;4258;78.220000;15.630000;9170;LONGYEARBYEN\n"   # outside the area's box
            "4;1119;HÅ;matrikkeladresse;;;;4258;58.538031;5.905859;4375;HELLVIK\n"                  # a farm: no street
            "5;1508;ÅLESUND;vegadresse;Kongens gate;3;;4258;62.472000;6.155000;6002;ÅLESUND\n"      # held out
            "6;3434;LOM;vegadresse;Prestgardsvegen;1;;4258;61.838000;8.567000;2686;LOM\n"            # held out
            "7;1833;RANA;vegadresse;Fridtjof Nansens gate;2;;4258;66.313000;14.142000;8622;MO I RANA\n")


def _register(cache):
    z = cache / no.ADDRESS_POINTS.source.key
    z.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(z, "w") as f:
        f.writestr("Basisdata_0000_Norge_4258_MatrikkelenAdresse_CSV/", "")
        f.writestr("Basisdata_0000_Norge_4258_MatrikkelenAdresse_CSV/matrikkelenAdresse.csv", REGISTER.encode("utf-8"))


def test_address_register(cache):
    from hah import address_points

    ap = no.ADDRESS_POINTS
    assert ap.schema == "csv" and ap.delimiter == ";" and ap.source.licence == "CC BY 4.0" and ap.title_city and not ap.title_case
    assert ap.hold_out == {"kommunenummer": frozenset({"1508", "3434"})}
    _register(cache)
    points, held = address_points.read_points(ap, no.BBOX)
    assert held == 2
    assert points == [("Storgata", "5b", "Oslo", "0184", 10.752, 59.914), ("Henriks vei", "7", "Oslo", "0184", 10.753, 59.915),
                      ("Fridtjof Nansens gate", "2", "Mo I Rana", "8622", 14.142, 66.313)]


def test_postcodes_come_from_the_register_held_out_kommuner_too(cache):
    _register(cache)
    assert sorted(no.postcodes()) == [("0184", 10.752, 59.914), ("0184", 10.753, 59.915), ("2686", 8.567, 61.838),
                                      ("6002", 6.155, 62.472), ("8622", 14.142, 66.313)]


def test_feeds_are_enturs_national_file():
    feeds = no.feeds()
    assert [f.id for f in feeds] == ["entur"] and not feeds[0].coach and feeds[0].timezone is None
    src = feeds[0].source
    assert src.key == "transit/no/entur.zip" and src.url.endswith("/rb_norway-aggregated-gtfs-basic.zip") and src.licence.startswith("NLOD")


def test_build_manifest(tmp_path):
    (tmp_path / "roads").mkdir()
    (tmp_path / "basemap").mkdir()
    (tmp_path / "zones-meta.json").write_text(json.dumps(zones_no.income_meta(1545, "2024")))
    (tmp_path / "roads/roads-meta.json").write_text(json.dumps({
        "walk": {"z": 12, "maxSpeedMs": 1.34}, "cycle": {"z": 11, "maxSpeedMs": 4.4}, "drive": {"z": 10, "maxSpeedMs": 34.7}}))
    (tmp_path / "basemap/basemap-meta.json").write_text(json.dumps(
        {"file": "basemap/no.pmtiles", "glyphs": "basemap/fonts/{fontstack}/{range}.pbf", "sprite": "basemap/sprites/v4", "maxzoom": 12}))
    m = no.build_manifest(tmp_path)
    jsonschema.validate(m, manifest_mod.SCHEMA)
    assert (m["id"], m["name"], m["units"], m["locale"]) == ("no", "Norway", "metric", "en-GB")
    assert m["bbox"] == no.BBOX and m["area"][0] == m["area"][-1] == no.AREA[0]
    assert m["geocode"]["postcode"] == "pattern" and m["geocode"]["countryNames"] == ["Norway", "Norge", "Noreg", "NO"]
    assert m["geocode"]["postcodeFormat"] == {"pattern": r"\d{4}", "shard": 2, "position": "before-town", "label": "Postcode"}
    assert m["geocode"]["language"] == "nb"
    assert m["portals"] == ["finn"] and "homeLinks" not in m and "listings" not in m
    assert m["modes"]["train"]["label"] == "Train, metro & tram"
    assert [i["id"] for i in m["zones"]["indicators"]] == ["income"]
    texts = " ".join(a["text"] for a in m["attribution"])
    assert "Statistics Norway" in texts and "doesn't endorse" in texts and "Kartverket" in texts and "Matrikkelen" in texts
    assert "GeoNames" not in texts
