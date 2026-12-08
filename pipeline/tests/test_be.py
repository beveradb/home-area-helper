"""The Belgium adapter. No network and no GDAL: every source is stubbed (CI has neither)."""

import importlib.util
import json
import zipfile
from collections import Counter
from pathlib import Path

import jsonschema
import pytest

from hah import manifest as manifest_mod
from hah.regions import be
from hah.regions.country import PostcodeFormat
from hah.sources import ManualDownloadRequired
from hah.zones import be as zones_be
from hah.zones import build as zones_build
from hah.zones.canonical import CANONICAL


@pytest.fixture
def cache(tmp_path, monkeypatch):
    c = tmp_path / "cache"
    monkeypatch.setenv("HAH_CACHE", str(c))
    return c


def _sector(code, name_nl, name_fr, munty, m_nl, m_fr, m_de, region, lon=4.35, lat=50.85, d=0.01):
    """A feature as ogr2ogr writes the 2026 sector layer (the selected columns)."""
    return {"type": "Feature",
            "properties": {"cd_sector": code, "tx_sector_descr_nl": name_nl, "tx_sector_descr_fr": name_fr, "cd_munty_refnis": munty,
                           "tx_munty_descr_nl": m_nl, "tx_munty_descr_fr": m_fr, "tx_munty_descr_de": m_de, "cd_rgn_refnis": region},
            "geometry": {"type": "MultiPolygon", "coordinates": [[[[lon, lat], [lon + d, lat], [lon + d, lat + d], [lon, lat + d], [lon, lat]]]]}}


SECTORS = [
    _sector("21012A00-", "CENTRUM", "CENTRE", "21012", "Sint-Jans-Molenbeek", "Molenbeek-Saint-Jean", "Molenbeek-Saint-Jean", "04000", 4.33, 50.85),
    _sector("21004A001", "GROTE MARKT", "GRAND-PLACE", "21004", "Brussel", "Bruxelles", "Brüssel", "04000", 4.35, 50.84),
    _sector("44021A00-", "KUIP", "KUIP", "44021", "Gent", "Gand", "Gent", "02000", 3.72, 51.05),
    _sector("24086A01-", "OUD-HEVERLEE-CENTRUM", "OUD-HEVERLEE-CENTRUM", "24086", "Oud-Heverlee", "Oud-Heverlee", "Oud-Heverlee", "02000", 4.66, 50.83),
    _sector("62063A00K", "BATTE", "BATTE", "62063", "Luik", "Liège", "Lüttich", "03000", 5.57, 50.64),
    _sector("63067A00K", "SANKT-VITH-ZENTRUM", "SANKT-VITH-ZENTRUM", "63067", "Sankt Vith", "Saint-Vith", "Sankt Vith", "03000", 6.12, 50.28),
    _sector("11001A074", "BRUINEN BAARD", "BRUINEN BAARD", "11001", "Aartselaar", "Aartselaar", "Aartselaar", "02000", 4.38, 51.13),
    _sector("11002J901", "HAVEN", "HAVEN", "11002", "Antwerpen", "Anvers", "Antwerpen", "02000", 4.30, 51.30),  # nobody lives there
]

HEAD = ("CD_YEAR|CD_MUNTY_REFNIS|CD_SECTOR|MS_NBR_NON_ZERO_INC|MS_TOT_NET_TAXABLE_INC|MS_AVG_TOT_NET_TAXABLE_INC|"
        "MS_MEDIAN_NET_TAXABLE_INC|MS_INT_QUART_DIFF|MS_INT_QUART_COEFF|MS_INT_QUART_ASSYM|TX_SECTOR_DESCR_NL|TX_SECTOR_DESCR_FR")


def _row(year, code, declarations, median, name="X"):
    v = "." if median is None else str(median)
    return f"{year}|{code[:5]}|{code}|{declarations}|{v}|{v}|{v}|{v}|{v}|{v}|{name}|{name}"


INCOME_TXT = "\n".join([
    "﻿" + HEAD,
    _row(2023, "21012A00-", 900, 46000),   # an older year, the other way round: must not be read
    _row(2023, "44021A00-", 800, 19000),
    _row(2024, "21012A00-", 944, 19845),
    _row(2024, "21004A001", 637, 22989),
    _row(2024, "44021A00-", 812, 30314.5),
    _row(2024, "24086A01-", 510, 46914),
    _row(2024, "62063A00K", 420, 21400),
    _row(2024, "63067A00K", 388, 33100),
    _row(2024, "11001A074", 19, None),     # too few declarations: Statbel prints "."
    _row(2024, "11001ZZZZ", 4, 25000),     # "sector unknown": no place on the map
    _row(2024, "99999A00-", 300, 28000),   # a code with no boundary
]) + "\n"


def _write_sources(cache):
    (cache / "be").mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(cache / zones_be.INCOME.key, "w") as z:
        z.writestr("TF_PSNL_INC_TAX_SECTOR.txt", INCOME_TXT.encode("utf-8"))
    (cache / "be/statistical-sectors-2026.geojsonseq").write_text("\n".join(json.dumps(f) for f in SECTORS) + "\n", encoding="utf-8")


def test_region_config():
    assert be.REGION == {"id": "be", "name": "Belgium", "bbox": [2.4, 49.4, 6.5, 51.6],
                         "defaultView": {"center": [4.5, 50.55], "zoom": 7}, "units": "metric"}
    w, s, e, n = be.REGION["bbox"]
    for name, (lon, lat) in {"Antwerp": (4.4025, 51.2194), "Liège": (5.5797, 50.6326), "KU Leuven": (4.700, 50.878),
                             "Durbuy": (5.4563, 50.3529), "Gent 9000": (3.7167, 51.05), "De Panne": (2.59, 51.10),
                             "Ouren": (6.14, 50.14), "Kelmis": (6.01, 50.72), "Torgny": (5.47, 49.51), "Meersel-Dreef": (4.77, 51.50),
                             "Arlon": (5.81, 49.68), "Brussels": (4.3517, 50.8466)}.items():
        assert w < lon < e and s < lat < n, name
    c = be.COUNTRY
    assert (c.profile, c.locale, c.timezone, c.holidays, c.basemap_max_zoom, c.language) == ("be", "en-GB", "Europe/Brussels", "BE", 13, "be")
    # the country's own level is among them, or every place would count as abroad
    assert c.admin_levels == (2, 4, 6, 8) and c.show_level == 6 and c.home == "België / Belgique / Belgien"
    assert c.country_names == ("Belgium", "België", "Belgie", "Belgique", "Belgien", "BE")
    assert isinstance(c.postcode, PostcodeFormat)
    assert c.postcode.manifest() == {"pattern": r"\d{4}", "shard": 2, "position": "before-town", "label": "Postcode"}
    assert c.portals == ["immoweb"] and c.home_links == [] and c.listings is None
    assert c.osm[0].url == "https://download.geofabrik.de/europe/belgium-latest.osm.pbf" and c.osm[0].key == "osm/belgium-latest.osm.pbf"
    assert c.mode_labels == {"train": "Train, metro & tram"}
    ap = c.address_points
    assert ap.schema == "csv" and ap.source.key == "be/best-addresses.csv" and ap.source.licence == "CC BY 4.0"
    assert ap.hold_out == {"NIS": frozenset({"12025", "82032"})} and "make_best_csv.py" in ap.source.manual


def test_module_exposes_the_build_steps():
    from hah.cli import STEPS

    for step in STEPS:
        assert callable(getattr(be, f"build_{step}")), step


def test_one_plainly_worded_income_indicator_and_no_overall():
    assert [i.id for i in zones_be.INDICATORS] == ["income"] and set(CANONICAL) >= {"income"}
    ind = zones_be.INDICATORS[0]
    assert ind.featured and (ind.label, ind.chip) == ("Income", "Income")
    assert ind.scale == ("Lowest incomes", "Highest incomes") and ind.ends == ("Anywhere", "Only the highest-income areas")
    low = ind.help.lower()
    assert "decile" not in low and "quintile" not in low and "statbel" in low
    assert "per declaration, not per household" in ind.help and "too few declarations" in ind.help
    assert zones_be.INCOME.licence == zones_be.SECTORS.licence == "CC BY 4.0"
    note = zones_be.decile_note(2024)
    assert note.startswith("Ranked among Belgium's neighbourhoods") and "for 2024" in note
    assert "1 is the tenth with the lowest incomes, 10 the highest" in note
    assert "border" in zones_be.COVERAGE_NOTE


def test_income_is_read_for_the_latest_year_without_suppressed_or_unknown_sectors(cache):
    _write_sources(cache)
    year, medians = zones_be.read_income(zones_be.income_rows())
    assert year == 2024
    assert medians == {"21012A00-": 19845.0, "21004A001": 22989.0, "44021A00-": 30314.5, "24086A01-": 46914.0,
                       "62063A00K": 21400.0, "63067A00K": 33100.0, "99999A00-": 28000.0}
    assert "11001A074" not in medians and "11001ZZZZ" not in medians  # "." and "sector unknown"
    assert zones_be.read_income(zones_be.income_rows(), 2023) == (2023, {"21012A00-": 46000.0, "44021A00-": 19000.0})
    with pytest.raises(RuntimeError):
        zones_be.read_income([])


def test_higher_income_is_the_higher_tenth_among_sectors_with_a_boundary():
    medians = {f"S{i:02d}": 20000.0 + 1000 * i for i in range(20)} | {"NOWHERE": 5000.0}
    names = {f"S{i:02d}": f"Sector {i}" for i in range(20)}
    ranked = zones_be.rank_income(medians, names)
    assert set(ranked) == {"income"} and "NOWHERE" not in ranked["income"]  # it would have taken the lowest place
    assert ranked["income"]["S00"] == 1 and ranked["income"]["S19"] == 10 and ranked["income"]["S10"] == 6
    assert Counter(ranked["income"].values()) == {d: 2 for d in range(1, 11)}


def test_names_follow_the_language_of_the_place():
    names = {f["properties"]["cd_sector"]: zones_be.sector_name(f["properties"]) for f in SECTORS}
    assert names["44021A00-"] == "Kuip, Gent"  # Flanders: Dutch
    assert names["62063A00K"] == "Batte, Liège"  # Wallonia: French
    assert names["63067A00K"] == "Sankt-Vith-Zentrum, Sankt Vith"  # a German-speaking municipality
    assert names["21004A001"] == "Grand-Place / Grote Markt, Bruxelles / Brussel"  # Brussels: both, French first
    assert names["21012A00-"] == "Centre / Centrum, Molenbeek-Saint-Jean / Sint-Jans-Molenbeek"
    assert zones_be.sector_name({"cd_sector": "21004X", "tx_sector_descr_nl": "RANSFORT", "tx_sector_descr_fr": "RANSFORT",
                                 "tx_munty_descr_nl": "Elsene", "tx_munty_descr_fr": "Ixelles", "cd_rgn_refnis": "04000"}) \
        == "Ransfort, Ixelles / Elsene"  # one name in both languages is written once
    assert zones_be.sector_name({"cd_sector": "12345A00-"}) == "12345A00-"
    assert [zones_be.proper(s) for s in ("VIEILLE HALLE AUX BLES", "BIJSTAND - ZUID PALEIS", "PLACE D'ARMES", "MARIE-JOSÉ",
                                         "4F", "DE LEEUWERIK", "VILVOORDE LEUVENSESTR.(CENTR.)", "BOIS DE L'ABBAYE")] == [
        "Vieille Halle aux Bles", "Bijstand - Zuid Paleis", "Place d'Armes", "Marie-José", "4F", "De Leeuwerik",
        "Vilvoorde Leuvensestr.(Centr.)", "Bois de l'Abbaye"]


def test_build_zones_joins_income_to_the_sectors(cache, tmp_path, monkeypatch):
    _write_sources(cache)
    monkeypatch.setattr(zones_be, "fetch", lambda src: cache / src.key if (cache / src.key).exists() else pytest.fail(f"no network: {src.key}"))
    written = []

    def fake_pmtiles(features, out):
        feats = list(features)
        written.extend(feats)
        return Counter(f["properties"]["nat"] for f in feats)

    monkeypatch.setattr(zones_build, "write_pmtiles", fake_pmtiles)
    meta = be.build_zones(tmp_path)
    by_code = {f["properties"]["c"]: f["properties"] for f in written}
    # the suppressed sector, the empty one, "sector unknown" and the code with no boundary are left out
    assert set(by_code) == {"21012A00-", "21004A001", "44021A00-", "24086A01-", "62063A00K", "63067A00K"}
    assert by_code["21012A00-"] == {"c": "21012A00-", "n": "Centre / Centrum, Molenbeek-Saint-Jean / Sint-Jans-Molenbeek",
                                    "nat": "be", "income": 1}  # the lowest median: the lowest tenth
    assert by_code["24086A01-"]["income"] == 9 and by_code["24086A01-"]["n"] == "Oud-Heverlee-Centrum, Oud-Heverlee"  # six areas: 1, 2, 4, 6, 7, 9
    order = sorted(by_code, key=lambda c: by_code[c]["income"])
    assert order == ["21012A00-", "62063A00K", "21004A001", "44021A00-", "63067A00K", "24086A01-"]
    assert all(set(p) == {"c", "n", "nat", "income"} for p in by_code.values())  # one indicator, no overall
    assert meta["nations"] == {"be": {"name": "Belgium", "zones": 6}}
    saved = json.loads((tmp_path / "zones-meta.json").read_text())
    assert saved == meta and "for 2024" in saved["decileNote"]
    assert [i["id"] for i in saved["indicators"]] == ["income"] and saved["indicators"][0]["featured"]
    assert saved["indicators"][0]["words"]["scale"] == ["Lowest incomes", "Highest incomes"]
    assert [s["licence"] for s in saved["sources"]] == ["CC BY 4.0", "CC BY 4.0"] and "income year 2024" in saved["sources"][0]["name"]


def test_one_national_feed_and_no_coach_feed():
    feeds = be.feeds()
    assert [f.id for f in feeds] == ["gtfs-be"] and not feeds[0].coach
    assert feeds[0].source.url == "https://data.gtfs.be/belgium/gtfs/be-gtfs.zip" and feeds[0].source.key == "transit/be/be-gtfs.zip"
    assert "journey planning" in feeds[0].source.licence


def test_postcodes_need_the_converted_register(cache):
    with pytest.raises(ManualDownloadRequired, match="make_best_csv.py"):
        be.postcodes()


def test_addresses_and_postcodes_from_the_converted_register(cache):
    from hah import address_points

    (cache / "be").mkdir(parents=True)
    (cache / "be/best-addresses.csv").write_text(
        "NUMBER,STREET,CITY,POSTCODE,LON,LAT,NIS,REGION,LANG\n"
        "16,Rue de la Loi,Bruxelles,1000,4.3665,50.8455,21004,bru,fr\n"
        "16,Wetstraat,Brussel,1000,4.3665,50.8455,21004,bru,nl\n"
        "20A,Bondgenotenlaan,Leuven,3000,4.7031,50.8797,24062,vlg,nl\n"
        "1,Gospertstraße,Eupen,4700,6.0336,50.6286,63023,wal,de\n"
        "5,Grote Markt,Mechelen,2800,4.4803,51.0281,12025,vlg,nl\n"       # held out
        "3,Rue du Vieux Marché,Vielsalm,6690,5.9153,50.2861,82032,wal,fr\n"  # held out
        "7,Hoofdstraat,Baarle-Nassau,5111,4.93,51.70,00000,vlg,nl\n",       # outside the box
        encoding="utf-8")
    points, held = address_points.read_points(be.ADDRESS_POINTS, be.BBOX)
    assert held == 2
    assert points == [("Rue de la Loi", "16", "Bruxelles", "1000", 4.3665, 50.8455), ("Wetstraat", "16", "Brussel", "1000", 4.3665, 50.8455),
                      ("Bondgenotenlaan", "20A", "Leuven", "3000", 4.7031, 50.8797), ("Gospertstraße", "1", "Eupen", "4700", 6.0336, 50.6286)]
    # postcodes come from every address, the held-out municipalities' too
    assert sorted(c for c, _, _ in be.postcodes()) == ["1000", "1000", "2800", "3000", "4700", "6690"]


def _converter():
    spec = importlib.util.spec_from_file_location("make_best_csv", Path(__file__).parent.parent / "scripts/make_best_csv.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _best(number, box="", status="current", nis="21004", nl="", fr="", de="", pc="1000", lon="4.3665", lat="50.8455", m=("Brussel", "Bruxelles", "Brüssel"),
          post=("", "")):
    return {"EPSG:4326_lat": lat, "EPSG:4326_lon": lon, "box_number": box, "house_number": number, "municipality_id": nis,
            "municipality_name_nl": m[0], "municipality_name_fr": m[1], "municipality_name_de": m[2], "postcode": pc,
            "postname_nl": post[0], "postname_fr": post[1], "streetname_nl": nl, "streetname_fr": fr, "streetname_de": de, "status": status}


def test_converter_keeps_current_numbers_once_in_the_language_of_the_place():
    mk = _converter()
    seen, stats = set(), Counter()
    bru = [_best("16", nl="Wetstraat", fr="Rue de la Loi"),
           _best("16", box="3", nl="Wetstraat", fr="Rue de la Loi"),          # a box of the same number
           _best("2", nl="Maria-Louizasquare", fr="Square Marie-Louise", status="retired"),
           _best("1", nl="Ransfort", fr="Ransfort", nis="21012", pc="1080", m=("Sint-Jans-Molenbeek", "Molenbeek-Saint-Jean", ""))]
    out = list(mk.convert(bru, "bru", seen, stats))
    assert out == [["16", "Rue de la Loi", "Bruxelles", "1000", 4.3665, 50.8455, "21004", "bru", "fr"],
                   ["16", "Wetstraat", "Brussel", "1000", 4.3665, 50.8455, "21004", "bru", "nl"],
                   ["1", "Ransfort", "Molenbeek-Saint-Jean", "1080", 4.3665, 50.8455, "21012", "bru", "fr"]]  # one name: one row
    assert stats["bru not current"] == 1 and stats["bru boxes and repeats dropped"] == 1 and stats["bru addresses"] == 2
    vlg = [_best("20 A", nis="24062", nl="Bondgenotenlaan", pc="3000", lon="4.7031", lat="50.8797", m=("Leuven", "Louvain", "Löwen")),
           _best("7", nis="24062", nl="Naamsesteenweg", pc="3001", m=("Leuven", "Louvain", "Löwen"), post=("Heverlee", "")),
           _best("8", nis="24062", nl="Brusselsestraat", pc="3000", m=("Leuven", "Louvain", "Löwen"), post=("LEUVEN", "")),
           _best("2", nis="13013", nl="Goorbaan", pc="2230", m=("Herselt", "", ""), post=("HERSELT/Ramsel", "")),
           _best("4", nis="23077", nl="Dorp", pc="1600", m=("", "", ""), post=("SINT-PIETERS-LEEUW", "")),
           _best("", nis="24062", nl="Naamsestraat", pc="3000"), _best("9", nis="24062", nl="Naamsestraat", pc="3000", lon="")]
    out = list(mk.convert(vlg, "vlg", seen, stats))
    assert [r[:4] + r[6:] for r in out] == [["20A", "Bondgenotenlaan", "Leuven", "3000", "24062", "vlg", "nl"],
                                           ["7", "Naamsesteenweg", "Heverlee", "3001", "24062", "vlg", "nl"],  # the postal name
                                           ["8", "Brusselsestraat", "Leuven", "3000", "24062", "vlg", "nl"],
                                           ["2", "Goorbaan", "Herselt", "2230", "13013", "vlg", "nl"],  # several postal names: the municipality
                                           ["4", "Dorp", "Sint-Pieters-Leeuw", "1600", "23077", "vlg", "nl"]]
    assert stats["vlg no number, street or point"] == 2
    wal = [_best("1", nis="63023", fr="Rue Gospert", de="Gospertstraße", pc="4700", m=("Eupen", "Eupen", "Eupen")),
           _best("3", nis="63023", fr="Rue de Verviers", pc="4700", m=("Eupen", "Eupen", "Eupen")),  # no German name: the French one
           _best("5", nis="62063", fr="Rue Léopold", de="Leopoldstraße", pc="4000", m=("Luik", "Liège", "Lüttich")),
           _best("184A", nis="52018", fr="Rue du Louât", pc="6240", lon="-3.77998", lat="44.50415", m=("", "Farciennes", ""))]  # no position yet
    out = list(mk.convert(wal, "wal", seen, stats))
    assert [(r[1], r[2], r[8]) for r in out] == [("Gospertstraße", "Eupen", "de"), ("Rue de Verviers", "Eupen", "fr"), ("Rue Léopold", "Liège", "fr")]
    assert [mk.town(*x) for x in (("Liège_", "Liège"), ("Cuesmes (7033)", "Mons"), ("LEUVEN", "Leuven"), ("Kessel-Lo", "Leuven"),
                                  ("A/B", "Zulte"), ("", "Gent"), ("HEIST-OP-DEN-BERG", ""))] == [
        "Liège", "Cuesmes", "Leuven", "Kessel-Lo", "Zulte", "Gent", "Heist-op-den-Berg"]
    assert stats["wal no number, street or point"] == 1
    assert mk.HEADER[:6] == ["NUMBER", "STREET", "CITY", "POSTCODE", "LON", "LAT"] and all(s.licence == "CC BY 4.0" for s in mk.SOURCES.values())


def test_build_manifest(tmp_path):
    (tmp_path / "roads").mkdir()
    (tmp_path / "basemap").mkdir()
    (tmp_path / "zones-meta.json").write_text(json.dumps(zones_be.income_meta(18196, 2024)))
    (tmp_path / "roads/roads-meta.json").write_text(json.dumps({
        "walk": {"z": 12, "maxSpeedMs": 1.34}, "cycle": {"z": 11, "maxSpeedMs": 4.4}, "drive": {"z": 10, "maxSpeedMs": 34.7}}))
    (tmp_path / "basemap/basemap-meta.json").write_text(json.dumps(
        {"file": "basemap/be.pmtiles", "glyphs": "basemap/fonts/{fontstack}/{range}.pbf", "sprite": "basemap/sprites/v4", "maxzoom": 13}))
    m = be.build_manifest(tmp_path)
    jsonschema.validate(m, manifest_mod.SCHEMA)
    assert (m["id"], m["name"], m["units"], m["locale"]) == ("be", "Belgium", "metric", "en-GB")
    assert m["geocode"]["postcode"] == "pattern" and m["geocode"]["language"] == "be"
    assert m["geocode"]["countryNames"] == ["Belgium", "België", "Belgie", "Belgique", "Belgien", "BE"]
    assert m["geocode"]["postcodeFormat"] == {"pattern": r"\d{4}", "shard": 2, "position": "before-town", "label": "Postcode"}
    assert m["portals"] == ["immoweb"] and "homeLinks" not in m and "listings" not in m
    assert m["modes"]["train"]["label"] == "Train, metro & tram"
    assert [i["id"] for i in m["zones"]["indicators"]] == ["income"]
    texts = " ".join(a["text"] for a in m["attribution"])
    assert "Statbel" in texts and "doesn't endorse" in texts and "BeST" in texts and "GTFS.be" in texts and "OpenStreetMap" in texts
    assert "BIMD" not in texts and "GeoNames" not in texts
