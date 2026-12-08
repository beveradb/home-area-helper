"""The Denmark adapter. No network, no GDAL and no API key: every source is stubbed (CI has none)."""

import csv
import importlib.util
import io
import json
import zipfile
from collections import Counter
from pathlib import Path

import pytest

from hah.regions import dk
from hah.regions.country import PostcodeFormat
from hah.sources import ManualDownloadRequired
from hah.zones import build as zones_build
from hah.zones import dk as zones_dk
from hah.zones.canonical import CANONICAL
from hah.zones.index import LEVELS


@pytest.fixture
def cache(tmp_path, monkeypatch):
    c = tmp_path / "cache"
    monkeypatch.setenv("HAH_CACHE", str(c))
    monkeypatch.delenv("DATAFORDELER_API_KEY", raising=False)
    return c


# ---- the region ---------------------------------------------------------------------------------
def test_region_config():
    r = dk.REGION
    assert r["id"] == "dk" and r["name"] == "Denmark" and r["bbox"] == [7.66, 54.3, 15.59, 58.02] and r["units"] == "metric"
    inside = {"København": (12.5686, 55.6761), "Aarhus": (10.2134, 56.1496), "DTU, Kongens Lyngby": (12.5202, 55.7854),
              "Skagen": (10.5845, 57.726), "Odense C (5000)": (10.3852, 55.3997), "Gedser": (11.93, 54.57),
              "Blåvand": (8.08, 55.56), "Rønne, Bornholm": (14.70, 55.10), "Christiansø": (15.19, 55.32), "Esbjerg": (8.45, 55.47)}
    for name, (lon, lat) in inside.items():
        assert dk.COUNTRY.within(lon, lat), name
    # the rectangle's far corners are not: Göteborg's shore, Rügen, Hamburg
    for name, (lon, lat) in {"Göteborg": (11.97, 57.71), "Rügen": (13.4, 54.45), "Hamburg": (10.0, 53.55)}.items():
        assert not dk.COUNTRY.within(lon, lat), name
    c = dk.COUNTRY
    assert (c.profile, c.locale, c.timezone, c.holidays, c.language) == ("dk", "en-GB", "Europe/Copenhagen", "DK", "da")
    assert c.admin_levels == (2, 4, 7) and c.show_level == 7 and c.home == "Danmark"
    assert c.country_names == ("Denmark", "Danmark", "DK")
    assert isinstance(c.postcode, PostcodeFormat)
    assert c.postcode.manifest() == {"pattern": r"\d{4}", "shard": 2, "position": "before-town", "label": "Postcode"}
    assert c.listings == {"url": "https://listings.homearea.info", "channels": ["rent", "buy"], "source": "boligsiden"}
    assert c.portals == ["boligsiden"] and c.home_links[0]["shape"] == "box"
    assert c.osm[0].url == "https://download.geofabrik.de/europe/denmark-latest.osm.pbf" and c.osm[0].key == "osm/denmark-latest.osm.pbf"
    assert c.basemap_outline == ("DNK", (7.9, 54.5, 15.3, 57.8))


def test_module_exposes_the_build_steps_and_loads_by_its_id():
    from hah.cli import STEPS, _region

    for step in STEPS:
        assert callable(getattr(dk, f"build_{step}")), step
    assert _region("dk") is dk


def test_feeds_are_rejseplanen_alone():
    feeds = dk.feeds()
    assert len(feeds) == 1 and feeds[0].source.url == "https://www.rejseplanen.info/labs/GTFS.zip"
    assert feeds[0].source.licence == "CC BY 4.0"


def test_attribution_credits_every_source():
    text = " ".join(a["text"] for a in dk.ATTRIBUTION)
    for word in ("OpenStreetMap", "Statistics Denmark", "own calculations", "Danmarks Meteorologiske Institut, Kort og Grunddata",
                 "Rejseplanen", "Walkability"):
        assert word in text, word


# ---- the tables ---------------------------------------------------------------------------------
#: parish -> (employed, unemployed, outside the labour force, primary only, higher, other known, not stated)
FIGURES = {
    "7001": (0, 0, 0, 0, 0, 0, 0),                 # Vor Frue: nobody lives there
    "7100": (4000, 60, 1500, 500, 3200, 1800, 50),    # well off: few unemployed, many graduates
    "8200": (3000, 300, 2000, 1900, 800, 2500, 100),  # the opposite
    "8300": (2500, 80, 1200, 1100, 1200, 1400, 0),    # middling
    "7729": (300, 20, 200, 180, 80, 240, 0),          # Skellerup, merged into 9360 Skellerup-Ellinge
    "7730": (200, 10, 150, 120, 60, 170, 0),          # Ellinge, the same
    "0000": (500, 400, 300, 900, 10, 100, 0),         # no placeable address: not a parish
    "9999": (100, 200, 100, 300, 0, 0, 0),            # no fixed abode: not a parish
}
OLD_NAMES = {"7001": "Vor Frue (Københavns Kommune)", "7100": "Hellerup (Gentofte Kommune)", "8200": "Gellerup (Aarhus Kommune)",
             "8300": "Ribe Domsogn (Esbjerg Kommune)", "7729": "Skellerup (Nyborg Kommune)", "7730": "Ellinge (Nyborg Kommune)",
             "0000": "Uden placerbar adresse", "9999": "Uden fast bopæl"}
BOUNDARIES = {"7001": "Vor Frue", "7100": "Hellerup", "8200": "Gellerup", "8300": "Ribe Domsogn", "9360": "Skellerup-Ellinge"}


def _work_csv(figures=FIGURES) -> str:
    rows = ["SOGN;SOCIO;TID;INDHOLD"]
    for code, (emp, une, out, *_rest) in figures.items():
        rows += [f"{code};001;2025;{emp}", f"{code};002;2025;{une}", f"{code};003;2025;{out}", f"{code};004;2025;.."]
    return "﻿" + "\n".join(rows) + "\n"


def _education_csv(figures=FIGURES) -> str:
    rows = ["SOGN;UDDANNELSEF;TID;INDHOLD"]
    for code, (*_w, primary, higher, other, unknown) in figures.items():
        cells = {"H10": primary, "H20": other // 2, "H30": other - other // 2, "H35": 0,
                 "H40": higher // 4, "H50": higher // 4, "H60": higher // 4, "H70": higher - 3 * (higher // 4), "H80": 0, "H90": unknown}
        rows += [f"{code};{k};2025;{v}" for k, v in cells.items()]
    return "﻿" + "\n".join(rows) + "\n"


def _info() -> dict:
    return {"id": "KMSTA005", "variables": [
        {"id": "SOGN", "values": [{"id": c, "text": f"{c} {n}"} for c, n in OLD_NAMES.items()]},
        {"id": "SOCIO", "values": [{"id": "001", "text": "Beskæftigede"}]}]}


def _read(text: str) -> list[dict]:
    return list(csv.DictReader(io.StringIO(text.lstrip("﻿")), delimiter=";"))


def test_queries_never_ask_for_church_membership():
    # FKMED (member of the National Church: religion) is left out of every query, so StatBank sums it away
    for src in (zones_dk.WORK, zones_dk.EDUCATION, zones_dk.PARISH_NAMES, zones_dk.INCOME, zones_dk.POVERTY):
        assert "FKMED" not in src.url and src.url.startswith("https://api.statbank.dk/v1/"), src.key
    assert {zones_dk.WORK.url.split("/data/")[1].split("/")[0], zones_dk.EDUCATION.url.split("/data/")[1].split("/")[0]} == {"KMSTA005", "KMST007A"}
    assert "valuePresentation=Code" in zones_dk.WORK.url and "Tid=2025" in zones_dk.WORK.url
    doc = zones_dk.__doc__
    for word in ("Protected characteristics, never read", "religion", "KMSTA001", "Outside the labour force"):
        assert word in doc, word


def test_counts_skip_the_non_parishes_and_suppressed_cells():
    work = zones_dk.counts(_read(_work_csv()), "SOCIO")
    assert "0000" not in work and "9999" not in work and "7001" not in work  # nobody: no cells
    assert work["7100"] == {"001": 4000.0, "002": 60.0, "003": 1500.0}  # 004 is ".."


def test_parish_names_and_municipalities_from_the_metadata():
    assert zones_dk.parish_names(_info())["7729"] == "Skellerup"
    info = {"variables": [{"id": "SOGN", "values": [{"id": "9268", "text": "9268 Sankt Peders (Vejen Kommune)"},
                                                     {"id": "7380", "text": "7380 Ølsemagle (Køge Kommune, Roskilde)"}]}]}
    assert zones_dk.parish_names(info) == {"9268": "Sankt Peders", "7380": "Ølsemagle"}
    assert zones_dk.municipalities(info) == {"9268": "Vejen Kommune", "7380": "Køge Kommune"}
    assert zones_dk.municipality_key("Københavns Kommune") == zones_dk.municipality_key("København") == zones_dk.municipality_key("Copenhagen")
    assert zones_dk.municipality_key("Vejen Kommune") == zones_dk.municipality_key("Vejen")


def test_merged_parishes_are_added_into_the_new_one():
    names = zones_dk.parish_names(_info())
    merges = zones_dk.merged_into(names, BOUNDARIES, set(FIGURES))
    assert merges == {"7729": "9360", "7730": "9360"}
    work = zones_dk.regroup(zones_dk.counts(_read(_work_csv()), "SOCIO"), merges)
    assert work["9360"]["001"] == 500 and work["9360"]["002"] == 30 and "7729" not in work
    # "Sankt" and "Skt." are one name; a name two orphans share is not guessed
    assert zones_dk.merged_into({"9268": "Sankt Peders", "8927": "Holsted"}, {"9363": "Holsted-Skt. Peders"}, {"9268", "8927"}) == \
        {"9268": "9363", "8927": "9363"}
    assert zones_dk.merged_into({"1": "Nørre", "2": "Nørre"}, {"9": "Nørre-Sønder"}, {"1", "2"}) == {}


def test_small_parishes_are_pulled_towards_the_national_rate():
    rate = zones_dk.shrunk_rate({"big": 500.0, "tiny": 3.0}, {"big": 10000.0, "tiny": 10.0}, 100)
    national = 503 / 10010
    assert rate["big"] == pytest.approx((500 + 100 * national) / 10100)
    assert abs(rate["tiny"] - national) < abs(0.3 - national) / 5  # 30% raw, pulled most of the way in
    assert zones_dk.shrunk_rate({}, {"empty": 0.0}, 100) == {}


def _measures():
    names = zones_dk.parish_names(_info())
    work = zones_dk.counts(_read(_work_csv()), "SOCIO")
    edu = zones_dk.counts(_read(_education_csv()), "UDDANNELSEF")
    merges = zones_dk.merged_into(names, BOUNDARIES, set(work) | set(edu))
    return zones_dk.measures(zones_dk.regroup(work, merges), zones_dk.regroup(edu, merges))


def test_measures_and_the_direction_of_the_ranks():
    m = _measures()
    assert set(m) == {"unemployment", "primary_only", "higher"}
    assert set(m["unemployment"]) == {"7100", "8200", "8300", "9360"}  # Vor Frue has nobody
    # "not stated" is left out of education's denominator
    p = zones_dk.PRIOR_ADULTS
    known = {c: 500 + 3200 + 1800 for c in ["7100"]}["7100"]
    national = sum(v[3] for c, v in FIGURES.items() if c not in ("0000", "9999")) / sum(
        v[3] + v[4] + v[5] for c, v in FIGURES.items() if c not in ("0000", "9999"))
    assert m["primary_only"]["7100"] == pytest.approx((500 + p * national) / (known + p))
    ranked = zones_dk.rank(m)
    assert set(ranked) == {"overall", "education", "employment"}
    for ind in ranked:
        assert ranked[ind]["7100"] > ranked[ind]["8300"] > ranked[ind]["8200"], ind


def test_indicators_plainly_worded():
    inds = {i.id: i for i in zones_dk.INDICATORS}
    assert list(inds) == ["overall", "education", "employment"] and set(inds) <= set(CANONICAL)
    o = inds["overall"]
    assert (o.label, o.chip, o.scale) == ("Work and education", "Work & education", ("Greatest challenges", "Best conditions"))
    assert o.levels is None and "income is not part of it" in o.help
    for i in zones_dk.INDICATORS:
        low = i.help.lower()
        assert "Statistics Denmark" in i.help and not any(w in low for w in ("decile", "z-score", "fkmed", "church")), i.id
    assert "1 is the tenth with the greatest challenges, 10 the tenth with the best conditions" in zones_dk.DECILE_NOTE
    assert "Greenland and the Faroe Islands" in zones_dk.COVERAGE_NOTE


# ---- the key and the boundaries -----------------------------------------------------------------
def test_parishes_need_the_api_key(cache):
    with pytest.raises(ManualDownloadRequired, match="DATAFORDELER_API_KEY"):
        zones_dk.fetch_parishes()


def test_the_key_never_reaches_an_error_or_the_cache_key(cache, monkeypatch):
    monkeypatch.setenv("DATAFORDELER_API_KEY", "sekret-key-123")
    seen = []

    def failing(src, **_kw):
        seen.append(src)
        raise OSError(f"Max retries exceeded with url: {src.url}")

    monkeypatch.setattr(zones_dk, "fetch", failing)
    with pytest.raises(RuntimeError) as e:
        zones_dk.fetch_parishes()
    assert "sekret-key-123" not in str(e.value) and "***" in str(e.value)
    assert seen[0].url.endswith("&apikey=sekret-key-123") and "sekret" not in seen[0].key
    assert "apikey" not in zones_dk.PARISHES.url.lower()


def test_parish_geopackage_comes_out_of_its_zip(cache, monkeypatch):
    monkeypatch.setenv("DATAFORDELER_API_KEY", "k")
    zipped = cache / zones_dk.PARISHES.key
    zipped.parent.mkdir(parents=True)
    with zipfile.ZipFile(zipped, "w") as z:
        z.writestr("DAGI_V4_Sogneinddeling_TotalDownload_gpkg_Current_285.gpkg", b"GPKG bytes")
    monkeypatch.setattr(zones_dk, "fetch", lambda src, **_kw: pytest.fail("cached: no download"))
    gpkg = zones_dk.fetch_parishes()
    assert gpkg.read_bytes() == b"GPKG bytes" and gpkg.name == "dagi-sogneinddeling.gpkg"


def test_heights_are_dropped_from_the_polygons():
    assert zones_dk._flat([[[[1.0, 2.0, 0.0], [3.0, 4.0, 0.0]]]]) == [[[[1.0, 2.0], [3.0, 4.0]]]]


def _square(lon, lat, d=0.01):
    return {"type": "MultiPolygon", "coordinates": [[[[lon, lat], [lon + d, lat], [lon + d, lat + d], [lon, lat + d], [lon, lat]]]]}


def _parish(code, lon, lat):
    return {"type": "Feature", "properties": {"sognekode": code, "navn": BOUNDARIES[code]}, "geometry": _square(lon, lat)}


def test_build_zones_joins_the_index_to_the_parishes(cache, tmp_path, monkeypatch):
    (cache / "dk").mkdir(parents=True)
    (cache / zones_dk.WORK.key).write_text(_work_csv(), encoding="utf-8")
    (cache / zones_dk.EDUCATION.key).write_text(_education_csv(), encoding="utf-8")
    (cache / zones_dk.PARISH_NAMES.key).write_text(json.dumps(_info()), encoding="utf-8")
    monkeypatch.setattr(zones_dk, "fetch", lambda src, **_kw: cache / src.key if (cache / src.key).exists() else pytest.fail(src.key))
    feats = [_parish("7001", 12.57, 55.68), _parish("7100", 12.57, 55.73), _parish("8200", 10.13, 56.15),
             _parish("8300", 8.76, 55.33), _parish("9360", 10.70, 55.28)]
    monkeypatch.setattr(zones_dk, "parish_features", lambda gpkg=None: iter(feats))
    written = []

    def fake_pmtiles(features, out):
        written.extend(features)
        return Counter(f["properties"]["nat"] for f in written)

    monkeypatch.setattr(zones_build, "write_pmtiles", fake_pmtiles)
    meta = dk.build_zones(tmp_path)
    by_code = {f["properties"]["c"]: f["properties"] for f in written}
    assert set(by_code) == {"7100", "8200", "8300", "9360"}  # Vor Frue has nobody: no figure
    assert by_code["9360"]["n"] == "Skellerup-Ellinge Sogn" and by_code["7100"]["n"] == "Hellerup Sogn"
    for props in by_code.values():
        assert set(props) == {"c", "n", "nat", "overall", "education", "employment"} and props["nat"] == "dk"
    assert by_code["7100"]["overall"] > by_code["8200"]["overall"]
    saved = json.loads((tmp_path / "zones-meta.json").read_text())
    assert saved == meta and meta["nations"] == {"dk": {"name": "Denmark", "zones": 4}}
    assert [i["id"] for i in saved["indicators"]] == ["overall", "education", "employment"]
    assert [i["featured"] for i in saved["indicators"]] == [True, True, False]
    assert saved["indicators"][0]["words"]["levels"] == LEVELS
    assert len(saved["sources"]) == 3 and all(s["licence"] == "CC BY 4.0" for s in saved["sources"])
    assert "own calculations" in saved["sources"][0]["name"] and "Kort og Grunddata" in saved["sources"][2]["name"]


def test_validation_compares_municipal_means():
    score = {"a": 1.0, "b": 0.0, "c": -1.0, "d": 0.8}
    weights = {"a": 100, "b": 100, "c": 100, "d": 300}
    to_muni = {"a": "x", "b": "x", "c": "y", "d": "z"}
    got = zones_dk.compare(score, weights, to_muni, {"x": 300.0, "y": 200.0, "z": 400.0})
    assert got == {"municipalities": 3, "pearson": pytest.approx(got["pearson"]), "spearman": 1.0} and got["pearson"] > 0.9


# ---- addresses ----------------------------------------------------------------------------------
def test_address_register_config():
    ap = dk.ADDRESS_POINTS
    assert ap.schema == "csv" and ap.source.key == "dk/dar-addresses.csv" and "make_dar_csv.py" in ap.source.manual
    assert ap.hold_out == {"POSTCODE": frozenset({"6760", "7800"})} and ap.source.licence.startswith("CC BY 4.0")


def test_postcodes_need_the_converted_register(cache):
    with pytest.raises(ManualDownloadRequired, match="make_dar_csv.py"):
        dk.postcodes()


def test_addresses_and_postcodes_from_the_converted_register(cache):
    from hah import address_points

    (cache / "dk").mkdir(parents=True)
    (cache / "dk/dar-addresses.csv").write_text(
        "NUMBER,STREET,CITY,POSTCODE,LON,LAT\n"
        "26,Nørrebrogade,København N,2200,12.551234,55.689876\n"
        "667B,Åsumvej,Odense NØ,5240,10.452,55.4101\n"
        "3,Grønnegade,Ribe,6760,8.7631,55.3283\n"        # held out
        "12,Hovedgaden,Skive,7800,9.0251,56.5662\n",     # held out
        encoding="utf-8")
    points, held = address_points.read_points(dk.ADDRESS_POINTS, dk.BBOX)
    assert held == 2
    assert points[:2] == [("Nørrebrogade", "26", "København N", "2200", 12.55123, 55.68988), ("Åsumvej", "667B", "Odense NØ", "5240", 10.452, 55.4101)]
    assert sorted(c for c, _, _ in dk.postcodes()) == ["2200", "5240", "6760", "7800"]


def _converter():
    spec = importlib.util.spec_from_file_location("make_dar_csv", Path(__file__).parent.parent / "scripts/make_dar_csv.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_converter_splits_the_written_address():
    m = _converter()
    assert m.split_address("Pragtstjernevej 2, Tørring, 7620 Lemvig", "2") == ("Pragtstjernevej", "7620", "Lemvig")
    assert m.split_address("Åsumvej 667B, 5240 Odense NØ", "667B") == ("Åsumvej", "5240", "Odense NØ")
    assert m.split_address("Dalumgårds Allé 4, 5250 Odense SV", "4") == ("Dalumgårds Allé", "5250", "Odense SV")
    assert m.split_address("Hovedgaden 1", "1") is None  # no postcode
    assert m.split_address("Hovedgaden 1, 8000 Aarhus C", "2") is None  # the number isn't the one written
    assert m.split_address("Hovedgaden, 8000 Aarhus C", "") is None


def test_converter_joins_house_numbers_to_their_points():
    m = _converter()
    houses_rows = [
        {"status": "3", "husnummertekst": "26", "adgangsadressebetegnelse": "Nørrebrogade 26, 2200 København N", "adgangspunkt": "p1"},
        {"status": "2", "husnummertekst": "667 B", "adgangsadressebetegnelse": "Åsumvej 667B, 5240 Odense NØ", "adgangspunkt": "p2"},
        {"status": "4", "husnummertekst": "1", "adgangsadressebetegnelse": "Gammelvej 1, 8000 Aarhus C", "adgangspunkt": "p3"},  # closed
        {"status": "3", "husnummertekst": "5", "adgangsadressebetegnelse": "Torvet 5, 6760 Ribe", "adgangspunkt": ""},  # no point
        {"status": "3", "husnummertekst": "26", "adgangsadressebetegnelse": "Nørrebrogade 26, 2200 København N", "adgangspunkt": "p4"},  # repeat
    ]
    stats = Counter()
    houses = m.wanted_points(houses_rows, stats)
    assert set(houses) == {"p1", "p2", "p4"} and houses["p2"] == ("667B", "Åsumvej", "5240", "Odense NØ")
    assert stats["closed or withdrawn"] == 1 and stats["no number, street or point"] == 1
    points = [
        {"id_lokalId": "p1", "position": "POINT (723456.1 6176789.2)"},
        {"id_lokalId": "p2", "position": "POINT (591000.0 6142000.0)"},
        {"id_lokalId": "p4", "position": "POINT (723456.1 6176789.2)"},
        {"id_lokalId": "vejpunkt", "position": "POINT (500000 6200000)"},  # a road point nobody asked for
    ]
    rows = list(m.convert(houses, points, stats, batch=2))
    assert [r[:4] for r in rows] == [["26", "Nørrebrogade", "København N", "2200"], ["667B", "Åsumvej", "Odense NØ", "5240"]]
    lon, lat = rows[0][4:]
    assert 12.5 < lon < 12.6 and 55.6 < lat < 55.8  # UTM 32N metres to degrees: Nørrebro
    assert stats["written"] == 2 and stats["repeats dropped"] == 1 and stats["house numbers without their point"] == 0
