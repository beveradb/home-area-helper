"""The Northern Ireland adapter. No network and no GDAL: every source is stubbed (CI has neither)."""

import json
import zipfile
from collections import Counter

import jsonschema
import pytest

from hah import manifest as manifest_mod
from hah.regions import nir
from hah.zones import build as zones_build
from hah.zones import nir as zones_nir
from hah.zones.build import GB_LEVELS
from hah.zones.canonical import CANONICAL, NATION_SOURCES

HEADER = ("LGD2014code,LGD2014name,UR2015,SA2011,SOA2001name,MDM_rank,D1_Income_rank,Income_perc,D2_Empl_rank,Empl_perc,"
          "D3_Health_rank,P4_Education_rank,P5_Access_rank,D6_LivEnv_rank,D7_CD_rank,Income_65_rank,Adapt_rank")
# a pretend Northern Ireland of 20 Small Areas: ranks run 1 (most deprived) to 20
ROWS = [
    # overall, income, %, employment, %, health, education, access, environment, crime, then two columns never read
    "N09000003,Belfast,Urban,N00001000,Water Works_2,1,2,45,1,40,1,3,20,2,1,1,1",
    "N09000007,Lisburn and Castlereagh,Urban,N00003000,Wallace Park_1,20,19,3,20,2,20,20,11,18,10,20,20",
    "N09000006,Fermanagh and Omagh,Rural,N00002000,Belleek and Boa_1,10,11,12,9,14,12,,1,6,19,5,5",  # no education rank
    "N09000003,Belfast,Urban,N00001001,Botanic_3,15,14,8,16,6,x,21,18,0,4,3,3",  # a letter, and ranks outside 1..20
]


@pytest.fixture
def cache(tmp_path, monkeypatch):
    c = tmp_path / "cache"
    monkeypatch.setenv("HAH_CACHE", str(c))
    return c


def _csv(path, rows=ROWS):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("﻿" + HEADER + "\n" + "\n".join(rows) + "\n", encoding="utf-8")
    return path


def _square(code, lon, lat, d=0.01):
    return {"type": "Feature", "properties": {"SA2011": code},
            "geometry": {"type": "MultiPolygon", "coordinates": [[[[lon, lat], [lon + d, lat], [lon + d, lat + d], [lon, lat + d], [lon, lat]]]]}}


def test_region_config():
    assert nir.REGION == {"id": "nir", "name": "Northern Ireland", "bbox": [-8.3, 53.9, -5.3, 55.4],
                          "defaultView": {"center": [-6.7, 54.65], "zoom": 7.3}, "units": "imperial"}
    w, s, e, n = nir.REGION["bbox"]
    for name, (lon, lat) in {"Belfast": (-5.93, 54.597), "Derry": (-7.309, 54.997), "Enniskillen": (-7.64, 54.344),
                             "Newry": (-6.337, 54.175), "Ballycastle": (-6.239, 55.205), "Rathlin Island": (-6.2, 55.295),
                             "Belleek (the westernmost village)": (-8.09, 54.48), "Portaferry": (-5.545, 54.38),
                             "Kilkeel": (-5.997, 54.06), "Queen's University Belfast": (-5.934, 54.584),
                             "Letterkenny, over the border": (-7.73, 54.95), "Dundalk, over the border": (-6.4, 54.0)}.items():
        assert w < lon < e and s < lat < n, name
    for name, (lon, lat) in {"Dublin": (-6.26, 53.35), "Sligo": (-8.47, 54.27), "Stranraer": (-5.03, 54.9)}.items():
        assert not (w < lon < e and s < lat < n), name
    c = nir.COUNTRY
    assert (c.profile, c.units, c.locale, c.timezone, c.basemap_max_zoom) == ("gb", "imperial", "en-GB", "Europe/London", 14)
    assert (c.holidays, c.holidays_subdiv) == ("GB", "NIR")
    assert c.admin_levels == (4, 6, 7) and c.show_level == 7 and c.home == "Northern Ireland / Tuaisceart Éireann"
    assert c.country_names == ("Northern Ireland", "N. Ireland", "NI", "UK", "United Kingdom")
    assert c.postcode == "uk" and c.address_points is None and c.language is None
    assert c.portals == [] and c.home_links == [] and c.listings["source"] == "propertypal"
    assert c.osm[0].url == "https://download.geofabrik.de/europe/ireland-and-northern-ireland-latest.osm.pbf"
    assert c.osm[0].key == "osm/ireland-and-northern-ireland-latest.osm.pbf"
    assert c.mode_labels == {"train": "Train"}


def test_module_exposes_the_build_steps():
    from hah.cli import STEPS

    for step in STEPS:
        assert callable(getattr(nir, f"build_{step}")), step


def test_indicators_are_worded_as_great_britains():
    ids = [i.id for i in zones_nir.INDICATORS]
    assert ids == ["overall", "crime", "education", "income", "employment", "health", "access", "environment"]
    assert set(ids) == set(zones_nir.COLUMNS) and set(ids) <= set(CANONICAL)
    assert [i.id for i in zones_nir.INDICATORS if i.featured] == ["overall", "crime", "education"]
    by_id = {i.id: i for i in zones_nir.INDICATORS}
    assert by_id["overall"].chip == "Deprivation" and by_id["overall"].label == "Overall deprivation"
    # the domains England's index shares are called what England's are
    for ind in ("income", "employment", "education", "health", "environment"):
        assert by_id[ind].source == NATION_SOURCES["eng"][ind], ind
    assert by_id["crime"].source == "Crime and Disorder" and by_id["access"].source == "Access to Services"
    for i in zones_nir.INDICATORS:
        assert "decile" not in i.help.lower() and "quintile" not in i.help.lower() and "NISRA" in i.help, i.id
    meta = zones_nir.nimdm_meta(4537)
    assert all(i["words"]["levels"] == GB_LEVELS for i in meta["indicators"])
    assert meta["nations"] == {"nir": {"name": "Northern Ireland", "zones": 4537}}
    assert "1 is the most deprived tenth, 10 the least" in meta["decileNote"] and "stops at the border" in meta["coverageNote"]
    assert [s["licence"] for s in meta["sources"]] == ["OGL v3", "OGL v3"]
    assert zones_nir.BOUNDARY_CRS == "EPSG:29902" and zones_nir.SMALL_AREAS == 4537
    # the five whose scores count disability carry a caution, as Great Britain's do
    assert [i["id"] for i in meta["indicators"] if "caution" in i["words"]] == ["overall", "education", "employment", "health", "environment"]
    assert "special educational needs" in by_id["education"].caution


def test_reader_ranks_into_tenths_with_ten_the_least_deprived(tmp_path):
    names, ranked = zones_nir.read_nimdm(_csv(tmp_path / "sa.csv"), total=20)
    assert set(ranked) == set(zones_nir.COLUMNS)  # the mapped columns only: no percentages, age cuts or ingredients
    # rank 1 (the most deprived) is 1; the last rank is 10
    assert ranked["overall"] == {"N00001000": 1, "N00003000": 10, "N00002000": 5, "N00001001": 8}
    assert ranked["access"]["N00001000"] == 10 and ranked["access"]["N00002000"] == 1  # the rural area is furthest
    assert ranked["crime"] == {"N00001000": 1, "N00003000": 5, "N00002000": 10, "N00001001": 2}
    # a blank, a letter, a zero and a rank past the last are no figure for that indicator alone
    assert "N00002000" not in ranked["education"] and ranked["income"]["N00002000"] == 6
    assert all("N00001001" not in ranked[i] for i in ("health", "education", "environment"))
    assert ranked["employment"]["N00001001"] == 8
    assert names == {"N00001000": "Water Works 2", "N00003000": "Wallace Park 1", "N00002000": "Belleek and Boa 1",
                     "N00001001": "Botanic 3"}


def test_the_published_total_sets_the_tenths(tmp_path):
    rows = [f"N09000003,Belfast,Urban,N{i:08d},Area_{i},{i},{i},1,{i},1,{i},{i},{i},{i},{i},1,1" for i in (1, 453, 454, 4083, 4084, 4537)]
    _, ranked = zones_nir.read_nimdm(_csv(tmp_path / "sa.csv", rows))
    assert list(ranked["overall"].values()) == [1, 1, 2, 9, 10, 10]


def _twenty(cache):
    """The four areas above and sixteen more, so that the ranks out of 20 are a whole measure."""
    used = {int(r.split(",")[5]) for r in ROWS}
    spare = [i for i in range(1, 21) if i not in used]
    more = [f"N09000003,Belfast,Urban,N000050{i:02d},Filler_{i},{i},{i},1,{i},1,{i},{i},{i},{i},{i},1,1" for i in spare]
    _csv(cache / zones_nir.NIMDM.key, ROWS + more)
    return [_square(f"N000050{i:02d}", -6.5 + i / 100, 54.7) for i in spare]


def test_build_zones_joins_the_measure_to_the_small_areas(cache, tmp_path, monkeypatch):
    lines = cache / "nir/sa2011.geojsonseq"  # as ogr2ogr leaves them, already in WGS84
    feats = [_square("N00001000", -5.94, 54.61), _square("N00003000", -6.05, 54.52), _square("N00002000", -8.09, 54.48),
             _square("N00001001", -5.93, 54.58), _square("N00009999", -6.0, 54.6),  # the last has no row in the measure
             *_twenty(cache)]
    lines.write_text("\n".join(json.dumps(f) for f in feats) + "\n", encoding="utf-8")
    monkeypatch.setattr(zones_nir, "fetch", lambda src: cache / src.key if src is zones_nir.NIMDM else pytest.fail("the cached lines are enough"))
    written = []

    def fake_pmtiles(features, out):
        got = list(features)
        written.extend(got)
        return Counter(f["properties"]["nat"] for f in got)

    monkeypatch.setattr(zones_build, "write_pmtiles", fake_pmtiles)
    with pytest.raises(ValueError, match="expected 4537 Small Areas"):
        nir.build_zones(tmp_path)  # twenty rows: not the whole file
    monkeypatch.setattr(zones_nir, "SMALL_AREAS", 20)
    meta = nir.build_zones(tmp_path)
    by_code = {f["properties"]["c"]: f["properties"] for f in written}
    assert len(by_code) == 20 and "N00009999" not in by_code
    assert by_code["N00001000"] == {"c": "N00001000", "n": "Water Works 2", "nat": "nir", "overall": 1, "income": 1, "employment": 1,
                                    "health": 1, "education": 2, "access": 10, "environment": 1, "crime": 1}
    assert "education" not in by_code["N00002000"] and by_code["N00003000"]["overall"] == 10
    assert meta["nations"] == {"nir": {"name": "Northern Ireland", "zones": 20}}
    saved = json.loads((tmp_path / "zones-meta.json").read_text())
    assert saved == meta and [i["id"] for i in saved["indicators"]][:3] == ["overall", "crime", "education"]


def test_a_small_area_without_a_boundary_stops_the_build(cache, tmp_path, monkeypatch):
    feats = _twenty(cache)  # the four named areas have no boundary
    (cache / "nir/sa2011.geojsonseq").write_text("\n".join(json.dumps(f) for f in feats) + "\n", encoding="utf-8")
    monkeypatch.setattr(zones_nir, "fetch", lambda src: cache / src.key)
    monkeypatch.setattr(zones_nir, "SMALL_AREAS", 20)
    monkeypatch.setattr(zones_build, "write_pmtiles", lambda features, out: Counter(f["properties"]["nat"] for f in features))
    with pytest.raises(RuntimeError, match="zones missing boundaries"):
        nir.build_zones(tmp_path)


def test_boundaries_are_read_as_irish_grid(cache, monkeypatch):
    asked = {}

    def fake_features(path, **kw):
        asked.update(path=path, **kw)
        return iter(())

    monkeypatch.setattr(zones_nir, "fetch", lambda src: asked.setdefault("fetched", src.key))
    monkeypatch.setattr(zones_nir, "geojson_features", fake_features)
    list(zones_nir.boundary_features())
    assert asked["fetched"] == "nir/sa2011.json" and asked["s_srs"] == "EPSG:29902" and asked["select"] == ("SA2011",)
    assert asked["path"] == cache / "nir/sa2011.json" and asked["cache"] == cache / "nir/sa2011.geojsonseq"


def test_postcodes_are_the_bt_ones_inside_the_box(cache):
    z = cache / nir.POSTCODES.key
    assert nir.POSTCODES.key == "geonames/GB_full.csv.zip" and nir.POSTCODES.url.endswith("/GB_full.csv.zip")
    z.parent.mkdir(parents=True)
    with zipfile.ZipFile(z, "w") as f:
        f.writestr("readme.txt", "about")
        f.writestr("GB_full.txt", "GB\tBT7 1NN\tBelfast\tNorthern Ireland\tNIR\t\t\t\t\t54.5844\t-5.9342\t6\n"
                                  "GB\tEH1 1YZ\tEdinburgh\tScotland\tSCT\t\t\t\t\t55.95\t-3.19\t6\n"
                                  "GB\tbt74 7ha\tEnniskillen\tNorthern Ireland\tNIR\t\t\t\t\t54.344\t-7.64\t6\n"
                                  "GB\tBT99 9ZZ\tNowhere\tNorthern Ireland\tNIR\t\t\t\t\t0.0\t0.0\t6\n")  # no real point
    assert list(nir.postcodes()) == [("BT7 1NN", -5.9342, 54.5844), ("bt74 7ha", -7.64, 54.344)]


def test_the_feed_is_the_republics_national_one_shared_with_ireland():
    # the Republic's feed is kept for when a converter adds Translink's; no timetables until then
    assert [f.id for f in nir.FEEDS] == ["nta"] and nir.COUNTRY.feeds is None
    src = nir.FEEDS[0].source
    assert src.key == "transit/ie/nta-all.zip" and src.licence == "CC BY 4.0"
    assert src.url == "https://www.transportforireland.ie/transitData/Data/GTFS_All.zip"
    assert src.attribution == "National Transport Authority (Transport for Ireland)"


def test_build_manifest(tmp_path):
    (tmp_path / "roads").mkdir()
    (tmp_path / "basemap").mkdir()
    (tmp_path / "zones-meta.json").write_text(json.dumps(zones_nir.nimdm_meta(4537)))
    (tmp_path / "roads/roads-meta.json").write_text(json.dumps({
        "walk": {"z": 12, "maxSpeedMs": 1.34}, "cycle": {"z": 11, "maxSpeedMs": 4.4}, "drive": {"z": 10, "maxSpeedMs": 34.7}}))
    (tmp_path / "basemap/basemap-meta.json").write_text(json.dumps(
        {"file": "basemap/nir.pmtiles", "glyphs": "basemap/fonts/{fontstack}/{range}.pbf", "sprite": "basemap/sprites/v4", "maxzoom": 14}))
    m = nir.build_manifest(tmp_path)
    jsonschema.validate(m, manifest_mod.SCHEMA)
    assert (m["id"], m["name"], m["units"], m["locale"]) == ("nir", "Northern Ireland", "imperial", "en-GB")
    assert m["geocode"]["postcode"] == "uk" and "postcodeFormat" not in m["geocode"] and "language" not in m["geocode"]
    assert m["geocode"]["countryNames"] == ["Northern Ireland", "N. Ireland", "NI", "UK", "United Kingdom"]
    assert m["portals"] == [] and "homeLinks" not in m and m["listings"]["source"] == "propertypal"
    assert m["modes"]["train"]["label"] == "Train"
    assert [i["id"] for i in m["zones"]["indicators"]] == ["overall", "crime", "education", "income", "employment", "health",
                                                           "access", "environment"]
    texts = " ".join(a["text"] for a in m["attribution"])
    assert "NISRA" in texts and "doesn't endorse" in texts and "GeoNames" in texts and "OpenStreetMap" in texts
    assert "Code-Point" not in texts and "Royal Mail" not in texts
