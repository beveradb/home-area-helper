"""The Germany adapter. No network, no GDAL and no API key: every source is stubbed (CI has none)."""

import gzip
import importlib.util
import json
from collections import Counter
from pathlib import Path

import pytest

from hah.regions import de
from hah.regions.country import PostcodeFormat
from hah.roads.profiles import parse_maxspeed
from hah.sources import ManualDownloadRequired
from hah.zones import build as zones_build
from hah.zones import de as zones_de
from hah.zones.index import HARDSHIP_LEVELS


@pytest.fixture
def cache(tmp_path, monkeypatch):
    c = tmp_path / "cache"
    monkeypatch.setenv("HAH_CACHE", str(c))
    monkeypatch.delenv("OPENADDRESSES_API_KEY", raising=False)
    return c


# ---- the region ---------------------------------------------------------------------------------
def test_region_config():
    r = de.REGION
    assert r["id"] == "de" and r["name"] == "Germany" and r["bbox"] == [5.47, 46.99, 15.43, 55.35] and r["units"] == "metric"
    inside = {"Berlin": (13.405, 52.52), "München": (11.575, 48.137), "Universität Heidelberg": (8.706, 49.41),
              "Quedlinburg": (11.142, 51.789), "List auf Sylt": (8.43, 55.02), "Görlitz": (14.99, 51.15),
              "Aachen": (6.08, 50.78), "Oberstdorf": (10.28, 47.41), "Sassnitz, Rügen": (13.64, 54.52),
              "Helgoland": (7.88, 54.18), "Lindau": (9.68, 47.55)}
    for name, (lon, lat) in inside.items():
        assert de.COUNTRY.within(lon, lat), name
    # the rectangle's far corners are not: Copenhagen's side of the Baltic, Vienna, Lucerne, Amsterdam
    for name, (lon, lat) in {"Malmö": (13.0, 55.6), "Wien": (16.37, 48.21), "Luzern": (8.31, 47.05), "Amsterdam": (4.9, 52.37)}.items():
        assert not de.COUNTRY.within(lon, lat), name
    c = de.COUNTRY
    assert (c.profile, c.locale, c.timezone, c.holidays, c.language) == ("de", "en-GB", "Europe/Berlin", "DE", "de")
    assert c.admin_levels == (2, 4, 6, 8) and c.show_level == 4 and c.home == "Deutschland"
    assert "Germany" in c.country_names and "Deutschland" in c.country_names
    assert isinstance(c.postcode, PostcodeFormat)
    assert c.postcode.manifest() == {"pattern": r"\d{5}", "shard": 2, "position": "before-town", "label": "Postcode"}
    assert c.osm[0].url == "https://download.geofabrik.de/europe/germany-latest.osm.pbf"
    assert c.basemap_max_zoom == 12 and c.basemap_bands == (12,) and c.basemap_outline[0] == "DEU"


def test_module_exposes_the_build_steps_and_loads_by_its_id():
    from hah.cli import STEPS, _region

    for step in STEPS:
        assert callable(getattr(de, f"build_{step}")), step
    assert _region("de") is de


def test_feeds_are_the_national_feed_and_flixbus():
    feeds = de.feeds()
    assert [f.source.url for f in feeds] == ["https://download.gtfs.de/germany/free/latest.zip",
                                             "https://gtfs.gis.flix.tech/gtfs_generic_eu.zip"]
    assert feeds[0].source.licence.startswith("CC BY 4.0") and feeds[1].coach


def test_attribution_credits_every_source():
    text = " ".join(a["text"] for a in de.ATTRIBUTION)
    for word in ("OpenStreetMap", "Robert Koch-Institut", "GeoBasis-DE / BKG", "house coordinates", "GeoNames", "DELFI", "Walkability"):
        assert word in text, word


def test_german_speed_limits():
    assert parse_maxspeed("DE:urban", "primary", "de") == 50
    assert parse_maxspeed("DE:rural", "secondary", "de") == 100
    assert parse_maxspeed("none", "motorway", "de") == 130
    assert parse_maxspeed("DE:zone30", "residential", "de") == 30
    assert parse_maxspeed("none", "motorway", "gb") is None


# ---- the measure ----------------------------------------------------------------------------------
GISD_ROWS = [
    # region_type, region_id, region_name, year, score, gisd_5, gisd_10, gisd_k
    ("Gemeinde", "09162000", "München, Landeshauptstadt", "2023", "0.07114", "1", "1", "1"),
    ("Gemeinde", "05112000", "Duisburg, Stadt", "2023", "0.87815", "5", "10", "3"),
    ("Gemeinde", "11000000", "Berlin, Stadt", "2023", "0.49524", "3", "5", "2"),
    ("Gemeinde", "11000000", "Berlin, Stadt", "2022", "0.5", "3", "6", "2"),  # another year
    ("Kreis", "05112", "Duisburg", "2023", "0.88", "5", "10", "3"),  # another level
    ("PLZ_5", "10115", "10115", "2023", "0.49", "3", "5", "2"),
]


def _gisd_tsv() -> str:
    head = "region_type\tregion_id\tregion_name\tyear\tgisd_score\tgisd_5\tgisd_10\tgisd_k"
    return "\n".join([head, *["\t".join(r) for r in GISD_ROWS]]) + "\n"


def test_reads_2023_municipalities_and_turns_the_deciles_round(tmp_path):
    p = tmp_path / "gisd.tsv"
    p.write_text(_gisd_tsv(), encoding="utf-8")
    got = zones_de.read_gisd(p)
    assert got == {"09162000": ("München, Landeshauptstadt", 1), "05112000": ("Duisburg, Stadt", 10), "11000000": ("Berlin, Stadt", 5)}
    assert zones_de.ranked(got) == {"overall": {"09162000": 10, "05112000": 1, "11000000": 6}}
    assert zones_de.short_name("Hamburg, Freie und Hansestadt") == "Hamburg"


def _square(lon, lat, d=0.01):
    return {"type": "MultiPolygon", "coordinates": [[[[lon, lat], [lon + d, lat], [lon + d, lat + d], [lon, lat + d], [lon, lat]]]]}


def test_build_zones_joins_gisd_to_the_municipalities(cache, tmp_path, monkeypatch):
    (cache / "de").mkdir(parents=True)
    (cache / zones_de.GISD.key).write_text(_gisd_tsv(), encoding="utf-8")
    monkeypatch.setattr(zones_de, "fetch", lambda src, **_kw: cache / src.key if (cache / src.key).exists() else pytest.fail(src.key))
    feats = [{"type": "Feature", "properties": {"AGS": code, "GEN": name}, "geometry": _square(lon, lat)}
             for code, name, lon, lat in [("09162000", "München", 11.5, 48.1), ("05112000", "Duisburg", 6.7, 51.4),
                                          ("11000000", "Berlin", 13.4, 52.5), ("03153504", "Harz (Landkreis Goslar)", 10.5, 51.8)]]
    monkeypatch.setattr(zones_de, "boundaries", lambda: iter(feats))
    written = []

    def fake_pmtiles(features, out):
        written.extend(features)
        return Counter(f["properties"]["nat"] for f in written)

    monkeypatch.setattr(zones_build, "write_pmtiles", fake_pmtiles)
    meta = de.build_zones(tmp_path)
    by_code = {f["properties"]["c"]: f["properties"] for f in written}
    assert set(by_code) == {"09162000", "05112000", "11000000"}  # the unpopulated forest has no figure
    assert by_code["09162000"] == {"c": "09162000", "n": "München", "nat": "de", "overall": 10}
    assert by_code["05112000"]["overall"] == 1
    saved = json.loads((tmp_path / "zones-meta.json").read_text())
    assert saved == meta and meta["nations"] == {"de": {"name": "Germany", "zones": 3}}
    ind = saved["indicators"][0]
    assert ind["id"] == "overall" and ind["featured"] and ind["words"]["levels"] == HARDSHIP_LEVELS
    assert "caution" not in ind["words"]  # no protected characteristic among GISD's ingredients
    # the help says plainly that a city is one figure
    assert "one value per municipality" in ind["words"]["help"] and "Berlin" in ind["words"]["help"]
    assert "one value per municipality" in saved["coverageNote"].lower()
    assert [s["licence"] for s in saved["sources"]][0] == "CC BY 4.0" and "dl-de/by-2-0" in saved["sources"][1]["licence"]


# ---- addresses ----------------------------------------------------------------------------------
def test_address_config():
    ap = de.ADDRESS_POINTS
    assert ap.schema == "csv" and ap.source.key == "de/de-addresses.csv" and "make_de_csv.py" in ap.source.manual
    assert ap.hold_out == {"CITY": frozenset({"QUEDLINBURG"}), "POSTCODE": frozenset({"24937"})}


def test_postcodes_need_the_converted_file(cache):
    with pytest.raises(ManualDownloadRequired, match="make_de_csv.py"):
        list(de.postcodes())


def test_addresses_and_postcodes(cache, monkeypatch):
    import zipfile

    from hah import address_points

    (cache / "de").mkdir(parents=True)
    (cache / "de/de-addresses.csv").write_text(
        "NUMBER,STREET,CITY,POSTCODE,LON,LAT,LAND\n"
        "12a,Hauptstraße,Heidelberg,69117,8.7001,49.4119,BW\n"
        "50,Obertor,Bochum,,7.131745,51.484275,NW\n"            # NRW: no postcodes in its file
        "3,Markt,Quedlinburg,,11.1416,51.7892,ST\n"         # held out
        "1,Holm,Flensburg,24937,9.4337,54.7836,SH\n",            # held out
        encoding="utf-8")
    geonames = cache / "geonames.zip"
    with zipfile.ZipFile(geonames, "w") as z:
        z.writestr("DE.txt", "DE\t69117\tHeidelberg\tBW\t\t\t\t\t\t49.41\t8.69\t4\n"
                             "DE\t44787\tBochum\tNW\t\t\t\t\t\t51.48\t7.21\t4\n")
    monkeypatch.setattr(de, "fetch", lambda src, **_kw: geonames)
    points, held = address_points.read_points(de.ADDRESS_POINTS, de.BBOX)
    assert held == 2
    assert points[0] == ("Hauptstraße", "12a", "Heidelberg", "69117", 8.7001, 49.4119)
    got = list(de.postcodes())
    # the register's codes, held-out ones too, then GeoNames' for codes the register lacks
    assert [c for c, _, _ in got] == ["69117", "24937", "44787"]


def _converter():
    spec = importlib.util.spec_from_file_location("make_de_csv", Path(__file__).parent.parent / "scripts/make_de_csv.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_converter_joins_the_addition_and_skips_what_it_cant_place(tmp_path):
    m = _converter()
    assert m.house_number("16", "a") == "16a"
    assert m.house_number("16", "A") == "16a"
    assert m.house_number("1a", "") == "1a"
    assert m.house_number("12", ".2") == "12 .2"
    assert m.house_number("7a", "a") == "7a"
    assert m.town("Flensburg, Stadt") == "Flensburg" and m.town("Halle (Saale)") == "Halle (Saale)"
    f = tmp_path / "x.geojson.gz"
    feats = [
        {"properties": {"number": "16", "street": "Schulstraße", "unit": "a", "city": "St. Ingbert", "postcode": "66386"},
         "geometry": {"type": "Point", "coordinates": [7.1672271, 49.2625487]}},
        {"properties": {"number": "", "street": "Schulstraße", "unit": "", "city": "St. Ingbert", "postcode": "66386"},
         "geometry": {"type": "Point", "coordinates": [7.16, 49.26]}},  # no number
        {"properties": {"number": "4", "street": "Akazienweg", "unit": "", "city": "Kassel", "postcode": ""},
         "geometry": {"type": "Point", "coordinates": [9.4904618, 51.3162015]}},
        {"properties": {"number": "1", "street": "Rue X", "unit": "", "city": "Paris", "postcode": "75001"},
         "geometry": {"type": "Point", "coordinates": [2.35, 48.85]}},  # outside the box
    ]
    with gzip.open(f, "wt", encoding="utf-8") as fh:
        for x in feats:
            fh.write(json.dumps({"type": "Feature", **x}) + "\n")
    assert list(m.rows(f, "SL")) == [["16a", "Schulstraße", "St. Ingbert", "66386", 7.167227, 49.262549, "SL"],
                                     ["4", "Akazienweg", "Kassel", "", 9.490462, 51.316201, "SL"]]
    assert set(m.STATEWIDE.values()) == {"BE", "BB", "BW", "HB", "HE", "HH", "MV", "NI", "NW", "RP", "SH", "SL", "SN", "ST", "TH"}


def test_a_name_with_umlauts_is_also_found_written_out():
    from hah.geocode import alt_names

    assert alt_names({"name": "Köln", "name:en": "Cologne"}) == "Cologne; Koeln"
    assert alt_names({"name": "Düsseldorf"}) == "Duesseldorf"
    assert alt_names({"name": "Berlin"}) == ""
