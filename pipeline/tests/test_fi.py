"""The Finland adapter. No network and no GDAL: every source is stubbed (CI has neither)."""

import json
from collections import Counter

import jsonschema
import pytest

from hah import manifest as manifest_mod
from hah.regions import fi
from hah.regions.country import PostcodeFormat
from hah.zones import build as zones_build
from hah.zones import fi as zones_fi
from hah.zones.acs import HARDSHIP_LEVELS
from hah.zones.canonical import CANONICAL


@pytest.fixture
def cache(tmp_path, monkeypatch):
    c = tmp_path / "cache"
    monkeypatch.setenv("HAH_CACHE", str(c))
    return c


def _square(lon, lat, d=0.01):
    return [[[lon, lat], [lon + d, lat], [lon + d, lat + d], [lon, lat + d], [lon, lat]]]


def _area(code, name, lon, lat, *, income, low=(200, 1000), jobs=(100, 900), basic=(200, 1000), degrees=(150, 150), **more):
    """A feature as the WFS writes ``pno_tilasto_2026``: counts and euros, ``-1`` where suppressed.
    ``low``: (households in the lowest income class, households); ``jobs``: (unemployed,
    employed); ``basic``: (basic education only, adults); ``degrees``: (lower, higher)."""
    props = {
        "postinumeroalue": code, "nimi": name, "namn": name, "kunta": "091", "vuosi": 2026, "he_vakiy": 1200,
        "hr_mtu": income, "hr_tuy": basic[1], "tr_pi_tul": low[0], "tr_kuty": low[1], "pt_tyott": jobs[0], "pt_tyoll": jobs[1],
        "ko_perus": basic[0], "ko_ika18y": basic[1], "ko_al_kork": degrees[0], "ko_yl_kork": degrees[1],
        # columns the reader must not touch: age, sex, pensioners, children, household types, students
        "he_naiset": 700, "he_miehet": 500, "he_kika": 71, "he_0_2": 3, "he_85_": 400, "pt_0_14": 10, "pt_elakel": 900,
        "pt_opisk": 5, "te_elak": 800, "te_laps": 4, "te_yks": 600, "te_yhlap": 99, "te_vuok_as": 300,
        **more,
    }
    return {"type": "Feature", "id": f"pno_tilasto_2026.{code}", "properties": props,
            "geometry": {"type": "MultiPolygon", "coordinates": [_square(lon, lat)]}}


SUPPRESSED = {"income": -1, "low": (-1, 12), "jobs": (-1, -1), "basic": (-1, 25), "degrees": (-1, -1)}
FIXTURE = [
    _area("02700", "Kauniainen", 24.72, 60.21, income=38714, low=(100, 1000), jobs=(70, 930), basic=(127, 1000), degrees=(300, 354)),
    _area("00940", "Kontula - Vesala - Kivikko", 25.08, 60.23, income=23045, low=(357, 1000), jobs=(226, 774), basic=(407, 1000),
          degrees=(126, 100)),
    _area("33100", "Tampere Keskus", 23.76, 61.49, income=27000),
    # households suppressed (fewer than 30 of them): four measures left, still scored
    _area("22100", "Maarianhamina", 19.94, 60.09, income=29938, low=(-1, -1), jobs=(67, 933), basic=(251, 1000), degrees=(200, 173)),
    # households and the labour force suppressed: three measures, so no index (income and education alone)
    _area("99980", "Utsjoki Keskus", 27.02, 69.9, income=24927, low=(-1, -1), jobs=(-1, -1)),
    _area("99999", "Too few people", 26.0, 68.0, **SUPPRESSED),
    _area("00001", "Nobody", 25.0, 60.0, income=0, low=(0, 0), jobs=(0, 0), basic=(0, 0), degrees=(0, 0)),
]


def test_region_config():
    assert fi.REGION["id"] == "fi" and fi.REGION["name"] == "Finland" and fi.REGION["units"] == "metric"
    assert fi.REGION["bbox"] == fi.BBOX == [18.93, 59.42, 32.23, 70.46] and fi.REGION["area"] == fi.AREA
    inside = fi.COUNTRY.within
    for name, (lon, lat) in {"Helsinki": (24.933, 60.1726), "Tampere": (23.7817, 61.4942), "Aalto University": (24.8283, 60.1861),
                             "University of Oulu": (25.468, 65.057), "Mariehamn (Åland)": (19.9438, 60.1007),
                             "Eckerö (Åland's west)": (19.55, 60.22), "Rovaniemi": (25.6993, 66.5317), "Utsjoki": (27.02, 69.91),
                             "Hanko": (22.97, 59.82), "Ilomantsi": (30.93, 62.67), "Kilpisjärvi": (20.79, 69.05),
                             "Turku": (22.27, 60.45), "Vaasa": (21.62, 63.1)}.items():
        assert inside(lon, lat), name
    for name, (lon, lat) in {"Stockholm": (18.07, 59.33), "Tallinn": (24.75, 59.44), "St Petersburg": (30.31, 59.94),
                             "Umeå": (20.26, 63.83), "Tromsø": (18.96, 69.65)}.items():
        assert not inside(lon, lat), name
    c = fi.COUNTRY
    assert (c.profile, c.locale, c.timezone, c.holidays, c.basemap_max_zoom, c.language) == ("fi", "en-GB", "Europe/Helsinki", "FI", 13, "fi")
    assert c.admin_levels == (2, 4, 8) and c.show_level == 8 and c.home == "Suomi / Finland"
    assert c.country_names == ("Finland", "Suomi", "FI")
    assert isinstance(c.postcode, PostcodeFormat)
    assert c.postcode.manifest() == {"pattern": r"\d{5}", "shard": 2, "position": "before-town", "label": "Postcode"}
    assert c.address_points is None and c.portals == [] and c.home_links == [] and c.listings["source"] == "oikotie"
    assert c.osm[0].url == "https://download.geofabrik.de/europe/finland-latest.osm.pbf"
    assert c.osm[0].key == "osm/finland-latest.osm.pbf"
    assert c.mode_labels == {"train": "Train, metro & tram"}


def test_module_exposes_the_build_steps():
    from hah.cli import STEPS

    for step in STEPS:
        assert callable(getattr(fi, f"build_{step}")), step


def test_indicators_are_canonical_and_plainly_worded():
    ids = [i.id for i in zones_fi.INDICATORS]
    assert ids == ["overall", "income", "education", "employment"] and set(ids) <= set(CANONICAL)
    assert [i.id for i in zones_fi.INDICATORS if i.featured] == ["overall", "income", "education"]
    overall = zones_fi.INDICATORS[0]
    assert (overall.label, overall.chip, overall.scale, overall.ends) == (
        "Economic hardship", "Hardship", ("Most hardship", "Least hardship"), ("Anywhere", "Only the lowest-hardship areas"))
    for i in zones_fi.INDICATORS:
        assert "decile" not in i.help.lower() and "quintile" not in i.help.lower(), i.id
        assert "Statistics Finland" in i.help, i.id
    assert "not an official index" in overall.help
    assert zones_fi.PAAVO.licence == "CC BY 4.0" and "Statistics Finland" in zones_fi.PAAVO.attribution
    assert "srsName=EPSG:4326" in zones_fi.PAAVO.url and "pno_tilasto_2026" in zones_fi.PAAVO.url
    assert "1 is the tenth with the most economic hardship, 10 the least" in zones_fi.DECILE_NOTE
    assert "coarse in the cities" in zones_fi.DECILE_NOTE and "7,600" in zones_fi.DECILE_NOTE
    assert set(zones_fi.SINGLE.values()) <= set(zones_fi.MEASURES) and len(zones_fi.MEASURES) == 5


def test_measures_of_one_area():
    m = zones_fi.area_measures(FIXTURE[0]["properties"])
    assert m == {"median_income": 38714.0, "low_income": 0.1, "unemployment": 0.07, "basic_only": 0.127,
                 "no_degree": pytest.approx(0.346)}
    # suppressed figures (-1), zeros where nobody lives, and rates over fewer than 30 are missing, not zero
    assert zones_fi.area_measures(FIXTURE[5]["properties"]) == {}
    assert zones_fi.area_measures(FIXTURE[6]["properties"]) == {}
    assert set(zones_fi.area_measures(FIXTURE[3]["properties"])) == {"median_income", "unemployment", "basic_only", "no_degree"}
    few = _area("1", "x", 0, 0, income=20000, jobs=(9, 20), basic=(10, 29))["properties"]
    assert set(zones_fi.area_measures(few)) == {"median_income", "low_income"}
    assert zones_fi.area_measures({"hr_mtu": "25201.5", "ko_perus": None}) == {"median_income": 25201.5}


def test_no_protected_column_is_read():
    class Watched(dict):
        seen = set()

        def get(self, key, default=None):
            Watched.seen.add(key)
            return super().get(key, default)

        def __getitem__(self, key):
            Watched.seen.add(key)
            return super().__getitem__(key)

    for f in FIXTURE:
        zones_fi.read_paavo([{**f, "properties": Watched(f["properties"])}])
    assert Watched.seen == {"postinumeroalue", "nimi", "hr_mtu", "tr_pi_tul", "tr_kuty", "pt_tyott", "pt_tyoll", "ko_perus",
                            "ko_ika18y", "ko_al_kork", "ko_yl_kork"}
    # and so the figures don't move when the age, sex and household columns do
    changed = [{**f, "properties": {**f["properties"], "he_kika": 20, "he_naiset": 1, "pt_elakel": 0, "te_elak": 0, "te_yhlap": 0,
                                    "te_laps": 900, "pt_opisk": 800}} for f in FIXTURE]
    assert zones_fi.read_paavo(changed) == zones_fi.read_paavo(FIXTURE)


def test_ranking_puts_the_least_hardship_at_ten():
    names, values = zones_fi.read_paavo(FIXTURE)
    assert names["02700"] == "Kauniainen" and set(names) == {f["properties"]["postinumeroalue"] for f in FIXTURE}
    ranked = zones_fi.ranked(values)
    assert set(ranked) == {"overall", "income", "education", "employment"}
    overall = ranked["overall"]
    assert set(overall) == {"02700", "00940", "33100", "22100"}  # four measures or more
    assert overall["00940"] == 1 and overall["02700"] == max(overall.values()) and overall["02700"] > overall["33100"] > overall["00940"]
    # each single measure the right way up: high income, few with basic education only, low unemployment
    assert ranked["income"]["02700"] > ranked["income"]["99980"] > ranked["income"]["00940"]
    assert ranked["education"]["02700"] > ranked["education"]["00940"]
    assert ranked["employment"]["22100"] > ranked["employment"]["00940"] and "99980" not in ranked["employment"]
    assert "99980" in ranked["income"] and "99980" in ranked["education"]
    for v in ranked.values():
        assert "99999" not in v and "00001" not in v and all(1 <= d <= 10 for d in v.values())


def test_postcode_points_are_inside_their_areas():
    # two islands: the middle of the pair is in the sea between them
    islands = {"type": "Feature", "properties": {"postinumeroalue": "21760"},
               "geometry": {"type": "MultiPolygon", "coordinates": [_square(21.0, 60.0, 0.1), _square(21.5, 60.0, 0.2)]}}
    points = dict((code, (lon, lat)) for code, lon, lat in zones_fi.postcode_points([*FIXTURE, islands,
                                                                                    {"type": "Feature", "properties": {}, "geometry": None}]))
    assert len(points) == len(FIXTURE) + 1  # unpopulated and suppressed areas have postcodes too
    assert points["02700"] == (pytest.approx(24.725), pytest.approx(60.215))
    lon, lat = points["21760"]
    assert (21.0 <= lon <= 21.1 and 60.0 <= lat <= 60.1) or (21.5 <= lon <= 21.7 and 60.0 <= lat <= 60.2)


def _cached(cache):
    path = cache / zones_fi.PAAVO.key
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps({"type": "FeatureCollection", "features": FIXTURE}), encoding="utf-8")


def test_postcodes_come_from_paavos_areas(cache):
    _cached(cache)  # the cached file is enough: nothing is downloaded
    rows = list(fi.postcodes())
    assert [r[0] for r in rows] == ["02700", "00940", "33100", "22100", "99980", "99999", "00001"]
    assert all(fi.COUNTRY.within(lon, lat) for _c, lon, lat in rows)


def test_build_zones_joins_the_index_to_the_same_files_polygons(cache, tmp_path, monkeypatch):
    _cached(cache)
    written = []

    def fake_pmtiles(features, out):
        feats = list(features)
        written.extend(feats)
        return Counter(f["properties"]["nat"] for f in feats)

    monkeypatch.setattr(zones_build, "write_pmtiles", fake_pmtiles)
    meta = fi.build_zones(tmp_path)
    by_code = {f["properties"]["c"]: f["properties"] for f in written}
    assert set(by_code) == {"02700", "00940", "33100", "22100"}  # no index, no zone
    assert by_code["00940"] == {"c": "00940", "n": "Kontula - Vesala - Kivikko", "nat": "fi", "overall": 1, "income": 1,
                                "education": 1, "employment": 1}
    assert set(by_code["02700"]) == {"c", "n", "nat", "overall", "income", "education", "employment"}  # nothing else carried
    assert meta["nations"] == {"fi": {"name": "Finland", "zones": 4}}
    saved = json.loads((tmp_path / "zones-meta.json").read_text())
    assert saved == meta and [i["id"] for i in saved["indicators"]] == ["overall", "income", "education", "employment"]
    assert saved["indicators"][0]["words"]["levels"] == HARDSHIP_LEVELS
    assert saved["indicators"][0]["words"]["scale"] == ["Most hardship", "Least hardship"]
    assert saved["indicators"][0]["nations"] == {"fi": "homearea.info index from Paavo 2026"}
    assert saved["sources"] == [{"name": zones_fi.PAAVO.attribution, "licence": "CC BY 4.0", "url": zones_fi.PAAVO_URL}]
    assert "Åland" in saved["coverageNote"]


def test_feeds_are_fintraffics_national_file():
    feeds = fi.feeds()
    assert [f.id for f in feeds] == ["fintraffic"] and not feeds[0].coach and feeds[0].timezone is None
    assert feeds[0].source.url == "https://mobility.mobility-database.fintraffic.fi/static/finland_gtfs.zip"
    assert feeds[0].source.key == "transit/fi/fintraffic.zip" and feeds[0].source.licence == "CC BY 4.0"


def test_build_manifest(tmp_path):
    (tmp_path / "roads").mkdir()
    (tmp_path / "basemap").mkdir()
    (tmp_path / "zones-meta.json").write_text(json.dumps(zones_fi.meta(2817)))
    (tmp_path / "roads/roads-meta.json").write_text(json.dumps({
        "walk": {"z": 12, "maxSpeedMs": 1.34}, "cycle": {"z": 11, "maxSpeedMs": 4.4}, "drive": {"z": 10, "maxSpeedMs": 34.7}}))
    (tmp_path / "basemap/basemap-meta.json").write_text(json.dumps(
        {"file": "basemap/fi.pmtiles", "glyphs": "basemap/fonts/{fontstack}/{range}.pbf", "sprite": "basemap/sprites/v4", "maxzoom": 12}))
    m = fi.build_manifest(tmp_path)
    jsonschema.validate(m, manifest_mod.SCHEMA)
    assert (m["id"], m["name"], m["units"], m["locale"]) == ("fi", "Finland", "metric", "en-GB")
    assert m["geocode"]["postcode"] == "pattern" and m["geocode"]["countryNames"] == ["Finland", "Suomi", "FI"]
    assert m["geocode"]["postcodeFormat"] == {"pattern": r"\d{5}", "shard": 2, "position": "before-town", "label": "Postcode"}
    assert m["geocode"]["language"] == "fi"
    assert m["portals"] == [] and "homeLinks" not in m and m["listings"]["source"] == "oikotie"
    assert m["modes"]["train"]["label"] == "Train, metro & tram"
    assert [i["id"] for i in m["zones"]["indicators"]] == ["overall", "income", "education", "employment"]
    texts = " ".join(a["text"] for a in m["attribution"])
    assert "Statistics Finland" in texts and "doesn't endorse" in texts and "Fintraffic" in texts and "OpenStreetMap" in texts
