"""The Switzerland adapter. No network and no GDAL: every source is stubbed (CI has none)."""

import csv
import io
import json
import zipfile
from collections import Counter

import pytest

from hah.regions import ch
from hah.regions.country import PostcodeFormat
from hah.roads.profiles import parse_maxspeed
from hah.zones import build as zones_build
from hah.zones import ch as zones_ch
from hah.zones.index import INCOME_LEVELS


@pytest.fixture
def cache(tmp_path, monkeypatch):
    c = tmp_path / "cache"
    monkeypatch.setenv("HAH_CACHE", str(c))
    return c


# ---- the region ---------------------------------------------------------------------------------
def test_region_config():
    r = ch.REGION
    assert r["id"] == "ch" and r["name"] == "Switzerland" and r["bbox"] == [5.71, 45.64, 10.71, 47.99] and r["units"] == "metric"
    inside = {"Zürich HB": (8.5402, 47.3782), "Genève": (6.1432, 46.2044), "Lugano": (8.9511, 46.0037),
              "Basel": (7.5886, 47.5596), "Chur": (9.5320, 46.8508), "St. Moritz": (9.8355, 46.4908),
              "Schaffhausen": (8.6345, 47.6960), "Porrentruy": (7.0757, 47.4153), "Chiasso": (9.0313, 45.8325),
              "Müstair": (10.4485, 46.6290), "Appenzell": (9.4086, 47.3310), "Annemasse (over the border)": (6.2343, 46.1934)}
    for name, (lon, lat) in inside.items():
        assert ch.COUNTRY.within(lon, lat), name
    # the rectangle's far corners are not: Milan, Freiburg im Breisgau's hinterland, Innsbruck, Lyon's side
    for name, (lon, lat) in {"Milano": (9.19, 45.46), "Innsbruck": (11.39, 47.27), "Annecy (south)": (6.13, 45.75),
                             "Ulm": (9.99, 48.40)}.items():
        assert not ch.COUNTRY.within(lon, lat), name
    c = ch.COUNTRY
    assert (c.profile, c.locale, c.timezone, c.holidays, c.language) == ("ch", "en-GB", "Europe/Zurich", "CH", "ch")
    assert c.admin_levels == (2, 4, 6, 8) and c.show_level == 4 and c.home == "Schweiz / Suisse / Svizzera / Svizra"
    for name in ("Switzerland", "Schweiz", "Suisse", "Svizzera", "CH"):
        assert name in c.country_names
    assert isinstance(c.postcode, PostcodeFormat)
    assert c.postcode.manifest() == {"pattern": r"\d{4}", "shard": 2, "position": "before-town", "label": "Postcode"}
    assert c.osm[0].url == "https://download.geofabrik.de/europe/switzerland-latest.osm.pbf"
    assert c.basemap_outline[0] == "CHE"


def test_module_exposes_the_build_steps_and_loads_by_its_id():
    from hah.cli import STEPS, _region

    for step in STEPS:
        assert callable(getattr(ch, f"build_{step}")), step
    assert _region("ch") is ch


def test_feeds_are_the_national_feed_of_the_timetable_year_and_flixbus():
    feeds = ch.feeds()
    assert [f.source.url for f in feeds] == [f"https://data.opentransportdata.swiss/dataset/timetable-{ch.GTFS_YEAR}-gtfs2020/permalink",
                                             "https://gtfs.gis.flix.tech/gtfs_generic_eu.zip"]
    assert str(ch.GTFS_YEAR) in feeds[0].source.key and feeds[1].coach and not feeds[0].coach


def test_attribution_credits_every_source():
    text = " ".join(a["text"] for a in ch.ATTRIBUTION)
    for word in ("OpenStreetMap", "Federal Tax Administration", "©swisstopo", "opentransportdata.swiss", "FlixBus", "Walkability"):
        assert word in text, word


def test_swiss_speed_limits():
    assert parse_maxspeed("CH:urban", "primary", "ch") == 50
    assert parse_maxspeed("CH:rural", "secondary", "ch") == 80
    assert parse_maxspeed("CH:motorway", "motorway", "ch") == 120
    assert parse_maxspeed("CH:trunk", "trunk", "ch") == 100
    assert parse_maxspeed("CH:zone30", "residential", "ch") == 30


def test_homes_flatfox_on_the_map_and_box_links():
    assert ch.LISTINGS == {"url": "https://listings.homearea.info", "channels": ["rent", "buy"], "source": "flatfox"}
    assert [link["shape"] for link in ch.HOME_LINKS] == ["box", "box"]
    for link in ch.HOME_LINKS:
        for part in ("{west}", "{south}", "{east}", "{north}"):
            assert part in link["url"]


# ---- the measure ----------------------------------------------------------------------------------
HEADER = ("Kantonsnummer\nCode canton", "Kanton\nCanton", "Gemeindenummer\nCode commune", "Gemeinde\nCommune",
          "Einheit ID\nCode unité", "Einheit\nUnité", "stpf", "mean_reinka", "median_reinka")
ROWS = [
    HEADER,
    (1, "Zürich", 261, "Zürich", "T", "Total", 269617, 66184.79, 55400),
    (5, "Schwyz", 1323, "Wollerau", "T", "Total", 4729, 208450.87, 80200),
    (21, "Ticino", 5250, "Chiasso", "T", "Total", 5156, 38460.58, 31250),
    (26, "Jura", 6711, "Delémont", "T", "Total", 8062, 42449.59, 40700),
    (26, "Jura", 6712, "Nowhere", "T", "Total", 0, None, None),  # no figure
    (None, None, None, None, None, None, None, None, None),  # a blank line
]


def test_reads_the_median_equivalised_net_income_per_commune():
    got = zones_ch.read_estv(iter(ROWS))
    assert got == {"261": ("Zürich", 55400.0), "1323": ("Wollerau", 80200.0), "5250": ("Chiasso", 31250.0),
                   "6711": ("Delémont", 40700.0)}
    ranked = zones_ch.ranked(got)["income"]
    assert ranked["1323"] > ranked["261"] > ranked["6711"] > ranked["5250"]


def _square(lon, lat, d=0.01, z=False):
    pt = (lambda x, y: [x, y, 400.0]) if z else (lambda x, y: [x, y])
    return {"type": "MultiPolygon", "coordinates": [[[pt(lon, lat), pt(lon + d, lat), pt(lon + d, lat + d), pt(lon, lat + d), pt(lon, lat)]]]}


def test_communes_are_flat_and_one_feature_each():
    feats = [{"type": "Feature", "properties": {"bfs_nummer": 261, "name": "Zürich"}, "geometry": _square(8.5, 47.37, z=True)},
             {"type": "Feature", "properties": {"bfs_nummer": 261, "name": "Zürich"}, "geometry": _square(8.6, 47.37, z=True)},
             {"type": "Feature", "properties": {"bfs_nummer": 5250, "name": "Chiasso"}, "geometry": _square(9.03, 45.83, z=True)}]
    got = list(zones_ch.communes(feats))
    assert [f["properties"] for f in got] == [{"bfs_nummer": "261", "name": "Zürich"}, {"bfs_nummer": "5250", "name": "Chiasso"}]
    assert got[0]["geometry"]["type"] == "MultiPolygon" and len(got[0]["geometry"]["coordinates"]) == 2
    assert len(got[1]["geometry"]["coordinates"][0][0][0]) == 2  # no heights


def test_build_zones_joins_the_income_to_the_communes(cache, tmp_path, monkeypatch):
    monkeypatch.setattr(zones_ch, "fetch", lambda src, **_kw: tmp_path / src.key)
    monkeypatch.setattr(zones_ch, "estv_rows", lambda _path: iter(ROWS))
    feats = [{"type": "Feature", "properties": {"bfs_nummer": code, "name": name}, "geometry": _square(lon, lat)}
             for code, name, lon, lat in [("261", "Zürich", 8.54, 47.37), ("1323", "Wollerau", 8.72, 47.19),
                                          ("5250", "Chiasso", 9.03, 45.83), ("6711", "Delémont", 7.34, 47.36),
                                          ("9999", "Lake", 8.4, 47.2)]]
    monkeypatch.setattr(zones_ch, "boundaries", lambda: iter(feats))
    written = []

    def fake_pmtiles(features, out):
        written.extend(features)
        return Counter(f["properties"]["nat"] for f in written)

    monkeypatch.setattr(zones_build, "write_pmtiles", fake_pmtiles)
    meta = ch.build_zones(tmp_path)
    by_code = {f["properties"]["c"]: f["properties"] for f in written}
    assert set(by_code) == {"261", "1323", "5250", "6711"}
    assert by_code["1323"]["income"] > by_code["5250"]["income"] and by_code["261"]["n"] == "Zürich"
    saved = json.loads((tmp_path / "zones-meta.json").read_text())
    assert saved == meta and meta["nations"] == {"ch": {"name": "Switzerland", "zones": 4}}
    [ind] = saved["indicators"]
    assert ind["id"] == "income" and ind["featured"] and ind["words"]["levels"] == INCOME_LEVELS
    assert "caution" not in ind["words"]  # incomes only
    # the help says plainly that a town is one figure
    assert "one value per commune" in ind["words"]["help"] and "Zürich" in ind["words"]["help"]
    assert "one value per commune" in saved["coverageNote"].lower()
    assert "swisstopo" in saved["sources"][1]["name"]


# ---- addresses ------------------------------------------------------------------------------------
ADDRESS_HEADER = ("ADR_EGAID;STR_ESID;BDG_EGID;ADR_EDID;STN_LABEL;ADR_NUMBER;BDG_CATEGORY;BDG_NAME;ZIP_LABEL;COM_FOSNR;"
                  "COM_NAME;COM_CANTON;ADR_STATUS;ADR_OFFICIAL;ADR_MODIFIED;ADR_EASTING;ADR_NORTHING")
ADDRESS_LINES = [
    "1;1;1;0;Bahnhofstrasse;12;residential;;8001 Zürich;261;Zürich;ZH;real;true;01.01.2024;2683217.5;1247446.6",
    "2;2;2;0;Grellingerstrasse;31.1;non_residential;;4052 Basel;2701;Basel;BS;real;false;23.07.2024;2612677.9;1266615.2",
    "3;3;3;0;Rue du Rhône;8A;residential;;1204 Genève;6621;Genève;GE;real;true;01.01.2024;2500420.0;1117740.0",
    "4;4;4;0;Neuweg;3;residential;;3000 Bern;351;Bern;BE;planned;true;01.01.2024;2600000.0;1200000.0",
    "5;5;5;0;Bahnhofstrasse/Rue de la Gare;4;residential;;2502 Biel/Bienne;371;Biel/Bienne;BE;real;true;01.01.2024;2585400.0;1220800.0",
    "6;6;6;0;Rue de la Maltière;10;residential;;2800 Delémont;6711;Delémont;JU;real;true;01.01.2024;2593200.0;1245000.0",
    "7;7;7;0;Im langen Loh;;residential;;4054 Basel;2701;Basel;BS;real;true;01.01.2024;2609441.5;1267258.7",
]


def _addresses_zip(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("amtliches-gebaeudeadressverzeichnis_ch_2056.csv", "﻿" + "\n".join([ADDRESS_HEADER, *ADDRESS_LINES]) + "\n")


def test_address_parts():
    assert ch.house_number("12") == "12" and ch.house_number("8A") == "8a" and ch.house_number("12 a") == "12a"
    assert ch.house_number("31.1") is None and ch.house_number("") is None
    assert ch.street_names("Bahnhofstrasse/Rue de la Gare") == ["Bahnhofstrasse", "Rue de la Gare"]
    assert ch.street_names("Rue du Rhône") == ["Rue du Rhône"] and ch.street_names("") == []
    assert ch.zip_label("4052 Basel") == ("4052", "Basel") and ch.zip_label("2502 Biel/Bienne") == ("2502", "Biel/Bienne")


def test_make_addresses_projects_to_wgs84_and_keeps_what_has_a_door(cache, monkeypatch):
    src = cache / "src.zip"
    _addresses_zip(src)
    monkeypatch.setattr(ch, "fetch", lambda s, **_kw: src if s is ch.GEBAEUDEADRESSEN else pytest.fail(s.key))
    path = ch.make_addresses()
    rows = list(csv.DictReader(io.StringIO(path.read_text(encoding="utf-8"))))
    assert list(rows[0]) == ch.COLUMNS
    assert [(r["STREET"], r["NUMBER"], r["CITY"], r["POSTCODE"], r["COMMUNE"]) for r in rows] == [
        ("Bahnhofstrasse", "12", "Zürich", "8001", "261"),
        ("Rue du Rhône", "8a", "Genève", "1204", "6621"),
        ("Bahnhofstrasse", "4", "Biel/Bienne", "2502", "371"),
        ("Rue de la Gare", "4", "Biel/Bienne", "2502", "371"),
        ("Rue de la Maltière", "10", "Delémont", "2800", "6711"),
    ]
    lon, lat = float(rows[0]["LON"]), float(rows[0]["LAT"])
    assert abs(lon - 8.5393) < 0.002 and abs(lat - 47.3721) < 0.002  # Bahnhofstrasse 12, Zürich
    # made once: a second call reads the cache
    monkeypatch.setattr(ch, "fetch", lambda s, **_kw: pytest.fail("fetched again"))
    assert ch.make_addresses() == path


def test_addresses_and_postcodes(cache, monkeypatch):
    from hah import address_points

    src = cache / "src.zip"
    _addresses_zip(src)
    plz = cache / "plz.zip"
    with zipfile.ZipFile(plz, "w") as z:
        z.writestr("AMTOVZ_CSV_WGS84/AMTOVZ_CSV_WGS84.csv",
                   "﻿Ortschaftsname;PLZ4;Zusatzziffer;ZIP_ID;Gemeindename;BFS-Nr;Kantonskürzel;Adressenanteil;E;N;Sprache;Validity\n"
                   "Zürich;8001;0;1;Zürich;261;ZH;100 %;8.54;47.37;de;2008-07-01\n"
                   "Zürich;8099;0;2;Zürich;261;ZH;0 %;8.55;47.38;de;2008-07-01\n")
    monkeypatch.setattr(ch, "fetch", lambda s, **_kw: {ch.GEBAEUDEADRESSEN.key: src, ch.ORTSCHAFTEN.key: plz}[s.key])
    ch.make_addresses()
    points, held = address_points.read_points(ch.ADDRESS_POINTS, ch.BBOX)
    assert held == 1  # Delémont
    assert [(p[0], p[1], p[2], p[3]) for p in points][:2] == [("Bahnhofstrasse", "12", "Zürich", "8001"), ("Rue du Rhône", "8a", "Genève", "1204")]
    codes = [c for c, _, _ in ch.postcodes()]
    # the directory's codes, the held-out commune's too, then the localities' for codes no address has
    assert codes == ["8001", "1204", "2502", "2502", "2800", "8099"]


def test_build_geocode_projects_the_addresses_first(monkeypatch, tmp_path):
    calls = []
    monkeypatch.setattr(ch, "make_addresses", lambda: calls.append("addresses"))
    monkeypatch.setattr(ch, "_build_geocode", lambda out: calls.append("geocode") or {})
    ch.build_geocode(tmp_path)
    assert calls == ["addresses", "geocode"]


def test_places_are_found_by_their_names_in_every_national_language():
    from hah.geocode import LANGUAGE_ALT_TAGS, _PlaceHandler

    h = _PlaceHandler(LANGUAGE_ALT_TAGS["ch"])
    h.add({"name": "Genève", "name:de": "Genf", "name:it": "Ginevra", "name:en": "Geneva", "place": "city"}, "city", 6.14, 46.2)
    alts = h.entries[0][5].split("; ")
    assert {"Geneva", "Genf", "Ginevra"} <= set(alts)
    plain = _PlaceHandler()
    plain.add({"name": "Genève", "name:de": "Genf", "name:en": "Geneva", "place": "city"}, "city", 6.14, 46.2)
    assert plain.entries[0][5] == "Geneva"  # other regions: as before


def test_swiss_street_words_match_the_app():
    from pathlib import Path

    from hah.find import LANGUAGE_GENERIC

    ts = (Path(__file__).parents[2] / "app/src/geocode.ts").read_text(encoding="utf-8")
    block = ts[ts.index("  ch: {"):]
    start = block[block.index('streetStart: words("') + len('streetStart: words("'):]
    for word in start[:start.index('")')].split():
        assert word in LANGUAGE_GENERIC["ch"], word
