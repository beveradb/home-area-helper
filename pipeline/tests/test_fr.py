"""France. No network and no GDAL: every source is stubbed (CI has neither)."""

import csv
import datetime as dt
import gzip
import io
import json
import zipfile
from collections import Counter

import jsonschema
import numpy as np
import pytest

from hah import manifest as manifest_mod
from hah.regions import fr
from hah.zones import fr as zones


@pytest.fixture
def cache(tmp_path, monkeypatch):
    c = tmp_path / "cache"
    monkeypatch.setenv("HAH_CACHE", str(c))
    return c


def test_region_config():
    c = fr.COUNTRY
    assert fr.REGION["id"] == "fr" and fr.REGION["units"] == "metric" and fr.REGION["area"] == fr.AREA
    assert c.bbox == fr.BBOX
    for name, (lon, lat) in {"Paris": (2.35, 48.86), "Brest": (-4.49, 48.39), "Ouessant": (-5.1, 48.46), "Dunkerque": (2.38, 51.03),
                             "Strasbourg": (7.75, 48.58), "Menton": (7.5, 43.78), "Perpignan": (2.9, 42.7),
                             "Biarritz": (-1.56, 43.48), "Ajaccio": (8.74, 41.93), "Bastia": (9.45, 42.7),
                             "Bonifacio": (9.16, 41.39)}.items():
        assert c.within(lon, lat), name
    for name, (lon, lat) in {"London": (-0.13, 51.5), "Madrid": (-3.7, 40.4), "Rome": (12.5, 41.9), "Frankfurt": (8.68, 50.11)}.items():
        assert not c.within(lon, lat), name
    assert c.profile == "fr" and c.admin_levels == (3, 4, 6, 8) and c.show_level == 6 and c.home == "France métropolitaine"
    assert c.language == "fr" and c.country_names == ("France", "FR") and c.timezone == "Europe/Paris" and c.holidays == "FR"
    assert c.portals == ["bienici"] and c.listings["source"] == "bienici" and c.home_links == [] and c.basemap_max_zoom == 12
    assert c.osm[0].key == "osm/france-latest.osm.pbf"
    assert c.postcode.manifest() == {"pattern": r"\d{5}", "shard": 2, "position": "before-town", "label": "Postcode"}
    ap = fr.ADDRESS_POINTS
    assert ap.schema == "csv" and ap.delimiter == ";" and ap.hold_out == {"code_insee": frozenset({"68066", "48061"})}
    for s in (fr.BAN, zones.FEDI, zones.GRID, zones.ACTIVITY, zones.DIPLOMAS, zones.CONTOURS):
        assert s.licence.startswith("Licence Ouverte")


def test_module_exposes_the_build_steps():
    from hah.cli import STEPS

    for step in STEPS:
        assert callable(getattr(fr, f"build_{step}")), step


BAN_TEXT = ("id;id_fantoir;numero;rep;nom_voie;code_postal;code_insee;nom_commune;x;y;lon;lat\n"
            "a;;12;bis;Rue de la Paix;75002;75102;Paris 2e Arrondissement;1;1;2.3315;48.8690\n"
            "b;;14;;Rue de la Paix;75002;75102;Paris 2e Arrondissement;1;1;2.3317;48.8694\n"
            "c;;3;;Rue des Clefs;68000;68066;Colmar;1;1;7.3550;48.0780\n"          # held out
            "d;;1;;Rue du Père Chaptal;97400;97411;Saint-Denis;1;1;55.45;-20.88\n"  # La Réunion: outside the box
            "e;;;;Le Bourg;48400;48061;Florac Trois Rivières;1;1;3.59;44.32\n")       # held out (and no number)


def test_addresses_read_from_the_register_as_published(cache):
    (cache / "fr").mkdir(parents=True)
    # one byte that is not UTF-8, as the file of 2026-12-08 has: the row is still read
    raw = BAN_TEXT.encode("utf-8").replace("Père".encode(), b"P\xa8re")
    with gzip.open(cache / fr.BAN.key, "wb") as f:
        f.write(raw)
    from hah import address_points

    points, held = address_points.read_points(fr.ADDRESS_POINTS, fr.BBOX)
    assert held == 2
    assert points == [("Rue de la Paix", "12bis", "Paris 2e Arrondissement", "75002", 2.3315, 48.869),
                      ("Rue de la Paix", "14", "Paris 2e Arrondissement", "75002", 2.3317, 48.8694)]


def test_postcodes_are_the_middle_of_their_addresses(cache):
    rows = csv.reader(io.StringIO(BAN_TEXT), delimiter=";")
    middles = fr.postcode_middles(rows, fr.BBOX)
    assert middles["75002"] == (2.3316, 48.8692, 2)
    assert set(middles) == {"75002", "68000", "48400"}  # the held-out communes' too; not La Réunion's
    with pytest.raises(RuntimeError):
        fr.postcode_middles(iter([["nope"]]), fr.BBOX)
    # the pass is made once and kept
    (cache / "fr").mkdir(parents=True)
    with gzip.open(cache / fr.BAN.key, "wb") as f:
        f.write(BAN_TEXT.encode("utf-8"))
    got = sorted(fr.postcodes())
    assert got == [("48400", 3.59, 44.32), ("68000", 7.355, 48.078), ("75002", 2.3316, 48.8692)]
    assert (cache / "fr/ban-postcodes.csv").exists()


# ---- timetables -------------------------------------------------------------------------------

def _resource(rid, networks, *, end="2027-06-01", available=True, title="GTFS", by=None, url=None, updated="2026-12-01"):
    r = {"id": rid, "format": "GTFS", "is_available": available, "title": title, "updated": updated,
         "url": f"https://www.data.gouv.fr/api/1/datasets/r/{rid}", "original_url": url or f"https://example.test/{rid}.zip",
         "metadata": {"end_date": end, "networks": networks}}
    if by:
        r["community_resource_publisher"] = by
    return r


def _dataset(slug, area, resources, *, tags=(), licence="lov2", kind="public-transit"):
    return {"slug": slug, "title": slug.title(), "type": kind, "licence": licence, "tags": list(tags),
            "publisher": {"name": "Publisher"}, "covered_area": [{"type": t, "insee": c, "nom": c} for t, c in area],
            "resources": resources}


CATALOGUE = [
    _dataset("horaires-sncf", [("pays", "FR")], [_resource(1, ["SNCF VOYAGEURS", "SNCF Voyageurs EA"])], licence="odc-odbl"),
    _dataset("reseau-urbain-et-interurbain-dile-de-france-mobilites", [("region", "11")],
             [_resource(2, ["Paris Saclay", "RATP"]), _resource(3, [], by="Someone", end=None)], licence="mobility-licence"),
    _dataset("horaires-des-lignes-transilien-1", [("region", "11")], [_resource(4, ["Transilien"])]),
    _dataset("flixbus-horaires-theoriques-du-reseau-europeen-1", [("pays", "FR")], [_resource(5, ["FlixBus-eu"])]),
    _dataset("blablacar-bus-horaires-theoriques-et-temps-reel-du-reseau-europeen", [("pays", "FR")], [_resource(6, ["BlaBlaCar Bus"])]),
    _dataset("agregat-normandie", [("region", "28")], [_resource(7, ["Twisto (Caen la Mer)", "Astuce"])], tags=["agrégat_region"]),
    _dataset("twisto-caen", [("epci", "200065597")], [_resource(8, ["Twisto"])]),            # inside the aggregate
    _dataset("keolis-bordeaux", [("commune", "33063")], [_resource(9, ["Astuce"])]),        # the same name, another région
    _dataset("ter-hauts-de-france", [("region", "32")], [_resource(10, ["SNCF Voyageurs", "SNCF VOYAGEURS EA"])]),
    _dataset("car-jaune-reunion", [("region", "04")], [_resource(11, ["Car Jaune"])]),
    _dataset("taneo-noumea", [("commune", "98818")], [_resource(12, ["Tanéo"])]),
    _dataset("lyon-tcl", [("epci", "200046977")],
             [_resource(13, ["TCL"], available=False, end="2022-07-12"), _resource(14, [], by="A planner", end=None)]),
    _dataset("marseille", [("epci", "200054807")],
             [_resource(15, ["RTM"]), _resource(16, ["RTM", "Aixenbus"]), _resource(17, ["Old"], end="2026-01-01"),
              _resource(18, ["Flex"], title="GTFS Flex TAD")]),
    _dataset("velos", [("commune", "75056")], [_resource(19, ["Vélib"])], kind="vehicles-sharing"),
    _dataset("no-gtfs", [("commune", "75056")], [{"id": 20, "format": "NeTEx", "is_available": True}]),
    _dataset("toulouse", [("commune", "31555")], [_resource(21, ["Tisséo"])], licence="odc-odbl"),
]
EPCI_REGIONS = {"200065597": {"28"}, "200046977": {"84"}, "200054807": {"93"}}
DEPARTEMENT_REGION = {"33": "75", "31": "76", "75": "11"}


def test_feeds_from_the_national_catalogue():
    feeds, skipped = fr.plan_feeds(CATALOGUE, dt.date(2026, 12, 8), EPCI_REGIONS, DEPARTEMENT_REGION)
    ids = [f.id for f in feeds]
    assert ids[:2] == ["sncf", "idfm"]
    assert sorted(ids) == sorted(["sncf", "idfm", "flixbus", "blablacar", "tdg-7", "tdg-9", "tdg-14", "tdg-16", "tdg-21"])
    assert {f.id for f in feeds if f.coach} == {"flixbus", "blablacar"}
    by_id = {f.id: f for f in feeds}
    assert by_id["sncf"].source.key == "transit/fr/sncf.zip" and by_id["sncf"].source.licence == "ODbL 1.0"
    assert by_id["tdg-21"].source.url == "https://www.data.gouv.fr/api/1/datasets/r/21"
    assert by_id["tdg-21"].source.attribution == "Publisher: Toulouse"
    why = {s["resource"] or s["dataset"]: s["why"] for s in skipped}
    assert why[8].startswith("inside the regional aggregate agregat-normandie")
    assert why[10] == "its networks are in SNCF's national file"
    assert why[3].startswith("a copy by someone else")          # IDFM's own file is usable
    assert why[13] == "marked unavailable"                       # ... Lyon's isn't: the copy is read
    assert why[15].startswith("its networks are in another file") and why[17] == "validity has passed"
    assert why[18].startswith("GTFS-Flex") and why["car-jaune-reunion"] == "overseas" and why["taneo-noumea"] == "overseas"
    assert "Transilien" in why["horaires-des-lignes-transilien-1"]
    assert 9 not in why  # "Astuce" in Bordeaux is not Normandie's


def test_regions_of_a_covered_area():
    d = _dataset("x", [("commune", "2A004"), ("departement", "33")], [])
    assert fr.regions_of(d, {}, {"2A": "94", "33": "75"}) == {"94", "75"}
    assert fr.regions_of(_dataset("x", [("pays", "FR")], []), {}, {}) is None
    assert fr.regions_of(_dataset("x", [("epci", "1")], []), {}, {}) == {"?"}  # unknown: never matched, never overseas


# ---- neighbourhoods ---------------------------------------------------------------------------

def test_grid_cells_and_names():
    assert zones.cell_centre("CRS3035RES200mN2029400E4259000") == (4259100.0, 2029500.0)
    with pytest.raises(ValueError):
        zones.cell_centre("75101")
    assert zones.iris_name("Pézenas", "Centre Ville", "H") == "Pézenas (Centre Ville)"
    assert zones.iris_name("Lodève", "Lodève", "Z") == "Lodève" and zones.iris_name("Alata", "Alata", "H") == "Alata"
    xs, ys, counts = zones.read_grid([
        {"idcar_200m": "CRS3035RES200mN2029400E4259000", "ind": "12.5", "men": "5", "men_pauv": "1", "ind_snv": "300000.5",
         "ind_80p": "9", "men_fmp": "2"},
        {"idcar_200m": "bad", "ind": "1", "men": "1", "men_pauv": "0", "ind_snv": "1"},
        {"idcar_200m": "CRS3035RES200mN2029600E4259000", "ind": "0", "men": "0", "men_pauv": "0", "ind_snv": "0"}])
    assert xs.tolist() == [4259100.0] and ys.tolist() == [2029500.0] and counts.tolist() == [[12.5, 5.0, 1.0, 300000.5]]


def _square(code, x, y, *, commune="Ville", name=None, kind="H", size=1.0):
    return {"type": "Feature", "properties": {"code_iris": code, "nom_commune": commune, "nom_iris": name or code, "type_iris": kind},
            "geometry": {"type": "Polygon", "coordinates": [[[x, y], [x + size, y], [x + size, y + size], [x, y + size], [x, y]]]}}


def test_cells_go_to_the_iris_their_centre_is_in():
    features = [_square("A", 0, 0), _square("B", 1, 0)]
    codes = zones.assign(np.array([0.5, 1.5, 2.001, 5.0]), np.array([0.5, 0.5, 0.5, 5.0]), features)
    assert codes == ["A", "B", "B", None]  # just outside B: the nearest; far away: none
    sums = zones.sum_by_iris(codes, np.array([[10, 4, 1, 200.0], [20, 8, 4, 300.0], [5, 2, 0, 100.0], [9, 9, 9, 9.0]]))
    assert sums == {"A": [10, 4, 1, 200.0], "B": [25, 10, 4, 400.0]}


def _values():
    """Twenty IRIS, "I00" the hardest pressed and "I19" the best-off; "I20" has too few people."""
    sums = {f"I{i:02d}": [1000.0, 400.0, 200.0 - 9 * i, 1000 * (15000.0 + 1000 * i)] for i in range(20)}
    sums["I20"] = [12.0, 5.0, 5.0, 12 * 9000.0]
    values = zones.grid_measures(sums)
    activity = [{"IRIS": f"I{i:02d}", "P22_ACT1564": "500", "P22_CHOM1564": str(100 - 4 * i), "P22_HCHOM1564": "999"} for i in range(20)]
    activity += [{"IRIS": "I20", "P22_ACT1564": "8", "P22_CHOM1564": "8"}, {"IRIS": "971010000", "P22_ACT1564": "500", "P22_CHOM1564": "400"}]
    diplomas = [{"IRIS": f"I{i:02d}", "P22_NSCOL15P": "800", "P22_NSCOL15P_DIPLMIN": str(400 - 15 * i)} for i in range(19)]
    diplomas.append({"IRIS": "I19", "P22_NSCOL15P": "", "P22_NSCOL15P_DIPLMIN": ""})  # no figure
    values["unemployment"] = zones.census_rate(activity, "P22_CHOM1564", "P22_ACT1564")
    values["no_diploma"] = zones.census_rate(diplomas, "P22_NSCOL15P_DIPLMIN", "P22_NSCOL15P")
    return values


def _fedi():
    """F-EDI's scores for the same IRIS: higher is more deprived ("I00" the most); an overseas row is left out."""
    rows = [{"iris": f"I{i:02d}", "edi": str(5.0 - 0.5 * i)} for i in range(20)]
    rows += [{"iris": "971010000", "edi": "9.9"}, {"iris": "I21", "edi": ""}]
    return zones.read_fedi(rows)


def test_fedi_as_published_beside_insee_figures():
    fedi = _fedi()
    assert len(fedi) == 20 and "971010000" not in fedi and "I21" not in fedi and fedi["I00"] == 5.0
    values = _values()
    assert "I20" not in values["living_standard"] and "I20" not in values["unemployment"]  # fewer than MIN_BASE
    assert "I19" not in values["no_diploma"] and values["unemployment"]["I00"] == 0.2
    ranked = zones.ranked(values, fedi)
    # F-EDI turned: its most deprived score is the first tenth
    assert ranked["overall"]["I00"] == 1 and ranked["overall"]["I19"] == 10 and "I20" not in ranked["overall"]
    assert ranked["income"]["I19"] == 10 and ranked["employment"]["I00"] == 1 and ranked["education"]["I18"] == 10
    assert "I19" not in ranked["education"]
    # the old own index is kept only as a check, and still runs the right way round
    own = zones.own_index(values)
    assert own["I19"] > own["I00"] and "I20" not in own
    assert {i.id for i in zones.INDICATORS} == {"overall", "income", "employment", "education"}
    assert [i.id for i in zones.INDICATORS if i.featured] == ["overall", "income", "education"]
    # the published index carries the caution naming its protected ingredients; INSEE's figures read totals only
    overall = zones.INDICATORS[0]
    assert overall.caution and "single parents" in overall.caution and "foreign nationality" in overall.caution
    assert all(i.caution is None for i in zones.INDICATORS[1:])
    assert zones.GRID_COLUMNS == ("ind", "men", "men_pauv", "ind_snv")


def test_build_zones(cache, tmp_path, monkeypatch):
    (cache / "fr").mkdir(parents=True)
    values = _values()
    features = [_square(f"I{i:02d}", i, 45, commune="Ville", name=f"Quartier {i}") for i in range(22)]
    features[5] = _square("I05", 5, 45, commune="Bourg", name="Bourg", kind="Z")
    monkeypatch.setattr(zones, "iris_features", lambda: iter(features))
    monkeypatch.setattr(zones, "read_measures", lambda known=None: {m: {c: v for c, v in vals.items() if c in known}
                                                                    for m, vals in values.items()})
    # I19's code changed after F-EDI's geography: it keeps INSEE's figures
    monkeypatch.setattr(zones, "fedi_scores", lambda: {c: v for c, v in _fedi().items() if c != "I19"})
    written = []

    def fake_pmtiles(feats, out):
        feats = list(feats)
        written.extend(feats)
        return Counter(f["properties"]["nat"] for f in feats)

    from hah.zones import build

    monkeypatch.setattr(build, "write_pmtiles", fake_pmtiles)
    meta = zones.build_zones(tmp_path)
    # I20 and I21 have no figure at all
    assert len(written) == 20 and meta["nations"] == {"fr": {"name": "France", "zones": 20}}
    props = {f["properties"]["c"]: f["properties"] for f in written}
    assert props["I00"]["overall"] == 1 and props["I18"]["overall"] == 10
    assert "overall" not in props["I19"] and props["I19"]["income"] == 10 and "I20" not in props and "I21" not in props
    assert props["I03"]["n"] == "Ville (Quartier 3)" and props["I05"]["n"] == "Bourg"
    saved = json.loads((tmp_path / "zones-meta.json").read_text())
    first = saved["indicators"][0]
    assert first["label"] == "Deprivation" and first["words"]["chip"] == "Deprivation"
    assert first["words"]["levels"][1]["label"] == "Avoid the highest 30%" and "single parents" in first["words"]["caution"]
    assert saved["decileNote"].startswith("Ranked among the neighbourhoods of mainland France and Corsica")
    assert len(saved["sources"]) == 5 and all(s["licence"].startswith("Licence Ouverte") for s in saved["sources"])
    assert "F-EDI" in saved["sources"][0]["name"]


def test_census_rows_come_out_of_insee_zips(tmp_path):
    z = tmp_path / "base.zip"
    with zipfile.ZipFile(z, "w") as f:
        f.writestr("base-ic-activite-residents-2022.CSV", "IRIS;P22_ACT1564;P22_CHOM1564\n751010101;100;10\n")
        f.writestr("meta_base-ic-activite-residents-2022.CSV", "COD_VAR;LIB_VAR\n")
    rows = list(zones._zip_csv(z, "2022.csv", delimiter=";"))
    assert rows == [{"IRIS": "751010101", "P22_ACT1564": "100", "P22_CHOM1564": "10"}]
    assert zones.census_rate(rows, "P22_CHOM1564", "P22_ACT1564") == {"751010101": 0.1}


def test_build_manifest(tmp_path):
    (tmp_path / "roads").mkdir()
    (tmp_path / "basemap").mkdir()
    (tmp_path / "zones-meta.json").write_text(json.dumps(zones.meta(47000)))
    (tmp_path / "roads/roads-meta.json").write_text(json.dumps({
        "walk": {"z": 12, "maxSpeedMs": 1.34}, "cycle": {"z": 11, "maxSpeedMs": 4.4}, "drive": {"z": 10, "maxSpeedMs": 34.7}}))
    (tmp_path / "basemap/basemap-meta.json").write_text(json.dumps(
        {"file": "basemap/fr.pmtiles", "glyphs": "basemap/fonts/{fontstack}/{range}.pbf", "sprite": "basemap/sprites/v4", "maxzoom": 11}))
    m = fr.build_manifest(tmp_path)
    jsonschema.validate(m, manifest_mod.SCHEMA)
    assert (m["id"], m["name"], m["units"], m["locale"]) == ("fr", "France", "metric", "en-GB")
    g = m["geocode"]
    assert g["postcode"] == "pattern" and g["language"] == "fr" and g["countryNames"] == ["France", "FR"]
    assert g["postcodeFormat"] == {"pattern": r"\d{5}", "shard": 2, "position": "before-town", "label": "Postcode"}
    assert m["portals"] == ["bienici"] and "homeLinks" not in m and m["listings"]["source"] == "bienici"
    assert [i["id"] for i in m["zones"]["indicators"]] == ["overall", "income", "education", "employment"]
    texts = " ".join(a["text"] for a in m["attribution"])
    assert "Insee" in texts and "Base Adresse Nationale" in texts and "IGN" in texts and "F-EDI" in texts
