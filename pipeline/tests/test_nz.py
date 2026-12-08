"""The New Zealand adapter. No network and no GDAL: every source is stubbed (CI has neither)."""

import json
import zipfile
from collections import Counter

import jsonschema
import pytest

from hah import manifest as manifest_mod
from hah.regions import nz
from hah.regions.country import PostcodeFormat
from hah.zones import build as zones_build
from hah.zones import nz as zones_nz
from hah.zones.canonical import CANONICAL


@pytest.fixture
def cache(tmp_path, monkeypatch):
    c = tmp_path / "cache"
    monkeypatch.setenv("HAH_CACHE", str(c))
    return c


def _square(lon, lat, d=0.01):
    return {"type": "MultiPolygon", "coordinates": [[[[lon, lat], [lon + d, lat], [lon + d, lat + d], [lon, lat + d], [lon, lat]]]]}


def _area(code, name, lon, lat, overall, **domains):
    """A feature as ogr2ogr writes the IMD2023 layer: IMD23's own deciles (10 = most deprived)."""
    props = {"SA22023_V1": code, "SA22023__1": name, "Decile_Overall": overall,
             **{f"Decile_{d}": domains.get(d.lower(), overall) for d in ("Employment", "Income", "Crime", "Housing", "Health", "Education", "Access")},
             # columns the reader must not carry: ranks, fifths, and anything it doesn't know
             "Rank_Overall": 1, "Quintile_Crime": 5, "Decile_Ethnicity": 3, "CURPop_2023": 2000}
    return {"type": "Feature", "properties": props, "geometry": _square(lon, lat)}


FIXTURE = [
    _area("154400", "Ōtara Central", 174.87, -36.96, 10, access=3),
    _area("250000", "Khandallah North", 174.79, -41.24, 1, crime=4),
    _area("321500", "Fendalton", 172.59, -43.52, "1", crime=None),  # text deciles are read; a blank domain is no figure
    _area("346500", "Inland water Lake Wakatipu", 168.5, -45.1, None, employment=None, income=None, crime=None, housing=None,
          health=None, education=None, access=None),
    _area("258100", "Chatham Islands", -176.5, -44.0, 7),  # has an index, but outside the box
]


def test_region_config():
    assert nz.REGION == {"id": "nz", "name": "New Zealand", "bbox": [166.3, -47.4, 178.7, -34.3],
                         "defaultView": {"center": [173.0, -41.0], "zoom": 5}, "units": "metric"}
    w, s, e, n = nz.REGION["bbox"]
    for name, (lon, lat) in {"Auckland": (174.76, -36.85), "Christchurch": (172.63, -43.53), "University of Otago": (170.514, -45.865),
                             "Wānaka": (169.15, -44.70), "Wellington 6011": (174.794, -41.297), "Cape Reinga": (172.68, -34.43),
                             "Oban, Stewart Island": (168.13, -46.90), "East Cape": (178.55, -37.69), "Milford Sound": (167.93, -44.67)}.items():
        assert w < lon < e and s < lat < n, name
    assert not (w < -176.5 < e)  # the Chatham Islands are outside
    c = nz.COUNTRY
    assert (c.profile, c.locale, c.timezone, c.holidays, c.basemap_max_zoom) == ("nz", "en-GB", "Pacific/Auckland", "NZ", 13)
    assert c.admin_levels == (2, 4, 6) and c.show_level == 4 and c.home == "New Zealand / Aotearoa"
    assert c.country_names == ("New Zealand", "NZ", "Aotearoa")
    assert isinstance(c.postcode, PostcodeFormat) and c.postcode.manifest() == {"pattern": r"\d{4}", "shard": 2, "position": "end", "label": "Postcode"}
    assert c.address_points is None and c.portals == [] and c.home_links == [] and c.listings["source"] == "homesnz"
    assert c.osm[0].url == "https://download.geofabrik.de/australia-oceania/new-zealand-latest.osm.pbf"
    assert c.osm[0].key == "osm/new-zealand-latest.osm.pbf"
    assert c.mode_labels == {"train": "Train"}


def test_module_exposes_the_build_steps():
    from hah.cli import STEPS

    for step in STEPS:
        assert callable(getattr(nz, f"build_{step}")), step


def test_indicators_are_canonical_and_plainly_worded():
    ids = [i.id for i in zones_nz.INDICATORS]
    assert ids == ["overall", "crime", "education", "income", "employment", "health", "housing", "access"]
    assert set(ids) == set(zones_nz.COLUMNS) and set(ids) <= set(CANONICAL)
    assert [i.id for i in zones_nz.INDICATORS if i.featured] == ["overall", "crime", "education"]
    for i in zones_nz.INDICATORS:
        assert "decile" not in i.help.lower() and "quintile" not in i.help.lower(), i.id
    assert zones_nz.IMD23.licence == "CC BY 4.0 NZ" and "University of Auckland" in zones_nz.IMD23.attribution
    assert "1 is the most deprived tenth, 10 the least" in zones_nz.DECILE_NOTE


def test_reader_turns_the_deciles_round_and_leaves_out_blanks_and_the_chathams():
    names, ranked = zones_nz.read_imd23(FIXTURE, nz.BBOX)
    assert set(ranked) == set(zones_nz.COLUMNS)  # nothing but the mapped columns: no ranks, fifths or unknown columns
    # IMD23's 10 (most deprived) is the app's 1; its 1 is the app's 10
    assert ranked["overall"] == {"154400": 1, "250000": 10, "321500": 10}
    assert ranked["access"]["154400"] == 8 and ranked["crime"]["250000"] == 7
    assert "321500" not in ranked["crime"] and ranked["income"]["321500"] == 10  # one blank domain
    assert "346500" in names and all("346500" not in v for v in ranked.values())  # a lake: no figures at all
    assert "258100" not in names  # outside the box
    assert names["154400"] == "Ōtara Central"
    assert "258100" in zones_nz.read_imd23(FIXTURE)[1]["overall"]  # no box: everything with an index


def test_decile_values():
    assert [zones_nz._decile(v) for v in (1, 10, "7", 3.0, None, "", 0, 11, 2.5, "x")] == [1, 10, 7, 3, None, None, None, None, None, None]


def test_build_zones_joins_the_index_to_its_own_boundaries(cache, tmp_path, monkeypatch):
    lines = cache / "nz/imd2023-sa2.geojsonseq"
    lines.parent.mkdir(parents=True)
    lines.write_text("\n".join(json.dumps(f) for f in FIXTURE) + "\n", encoding="utf-8")
    monkeypatch.setattr(zones_nz, "fetch", lambda src: pytest.fail("the cached lines are enough"))
    written = []

    def fake_pmtiles(features, out):
        feats = list(features)
        written.extend(feats)
        return Counter(f["properties"]["nat"] for f in feats)

    monkeypatch.setattr(zones_build, "write_pmtiles", fake_pmtiles)
    meta = nz.build_zones(tmp_path)
    by_code = {f["properties"]["c"]: f["properties"] for f in written}
    assert set(by_code) == {"154400", "250000", "321500"}  # the lake and the Chathams are left out
    assert by_code["154400"] == {"c": "154400", "n": "Ōtara Central", "nat": "nz", "overall": 1, "employment": 1, "income": 1,
                                 "crime": 1, "housing": 1, "health": 1, "education": 1, "access": 8}
    assert "crime" not in by_code["321500"] and by_code["321500"]["overall"] == 10
    assert meta["nations"] == {"nz": {"name": "New Zealand", "zones": 3}}
    saved = json.loads((tmp_path / "zones-meta.json").read_text())
    assert saved == meta and saved["decileNote"].startswith("Ranked among New Zealand's neighbourhoods")
    assert [i["id"] for i in saved["indicators"]][:3] == ["overall", "crime", "education"]
    assert saved["sources"][0]["licence"] == "CC BY 4.0 NZ"


def test_postcodes_come_from_geonames_inside_the_box(cache):
    z = cache / nz.POSTCODES.key
    z.parent.mkdir(parents=True)
    with zipfile.ZipFile(z, "w") as f:
        f.writestr("readme.txt", "about")
        f.writestr("NZ.txt", "NZ\t6011\tMount Victoria\tWellington\tG2\t\t\t\t\t-41.297\t174.794\t4\n"
                             "NZ\t1010\tAuckland\tAuckland\tE7\t\t\t\t\t-36.85\t174.76\t4\n"
                             "NZ\t8942\tWaitangi\tChatham Islands\tZ\t\t\t\t\t-43.95\t-176.56\t4\n")
    assert list(nz.postcodes()) == [("6011", 174.794, -41.297), ("1010", 174.76, -36.85)]


def test_feeds_are_the_publishers_then_the_rest_of_the_catalogue(monkeypatch):
    asked = {}

    def fake_mobility(bbox, countries, *, prefix, skip_ids=(), **kw):
        asked.update(bbox=bbox, countries=countries, prefix=prefix, skip_ids=skip_ids)
        return ["christchurch"]

    monkeypatch.setattr(nz, "mobility_feeds", fake_mobility)
    feeds = nz.feeds()
    assert [f.id for f in feeds[:-1]] == ["at", "metlink", "orc", "busit", "baybus", "gobay", "citylink", "ebus", "taranaki"]
    assert feeds[-1] == "christchurch"
    assert asked == {"bbox": nz.BBOX, "countries": ("NZ",), "prefix": "nz", "skip_ids": nz.FROM_PUBLISHER}
    for f in nz.PUBLISHERS:
        assert f.source.key == f"transit/nz/{f.id}.zip" and f.source.url.startswith("https://") and not f.coach
    assert "mdb-1313" not in nz.FROM_PUBLISHER  # Christchurch: only the mirror is keyless


def test_build_manifest(tmp_path):
    (tmp_path / "roads").mkdir()
    (tmp_path / "basemap").mkdir()
    (tmp_path / "zones-meta.json").write_text(json.dumps(zones_nz.imd23_meta(2285)))
    (tmp_path / "roads/roads-meta.json").write_text(json.dumps({
        "walk": {"z": 12, "maxSpeedMs": 1.34}, "cycle": {"z": 11, "maxSpeedMs": 4.4}, "drive": {"z": 10, "maxSpeedMs": 34.7}}))
    (tmp_path / "basemap/basemap-meta.json").write_text(json.dumps(
        {"file": "basemap/nz.pmtiles", "glyphs": "basemap/fonts/{fontstack}/{range}.pbf", "sprite": "basemap/sprites/v4", "maxzoom": 13}))
    m = nz.build_manifest(tmp_path)
    jsonschema.validate(m, manifest_mod.SCHEMA)
    assert (m["id"], m["name"], m["units"], m["locale"]) == ("nz", "New Zealand", "metric", "en-GB")
    assert m["geocode"]["postcode"] == "pattern" and m["geocode"]["countryNames"] == ["New Zealand", "NZ", "Aotearoa"]
    assert m["geocode"]["postcodeFormat"] == {"pattern": r"\d{4}", "shard": 2, "position": "end", "label": "Postcode"}
    assert m["portals"] == [] and "homeLinks" not in m
    assert m["listings"] == {"url": "https://listings.homearea.info", "channels": ["rent", "buy"], "source": "homesnz"}
    assert m["modes"]["train"]["label"] == "Train"
    assert [i["id"] for i in m["zones"]["indicators"]] == ["overall", "crime", "education", "income", "employment", "health", "housing", "access"]
    texts = " ".join(a["text"] for a in m["attribution"])
    assert "University of Auckland" in texts and "doesn't endorse" in texts and "Stats NZ" in texts and "GeoNames" in texts
    assert "NZDep" not in texts
