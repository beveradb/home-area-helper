"""The Chile adapter. No network and no GDAL: every source is stubbed (CI has neither)."""

import csv
import gzip
import importlib.util
import io
import json
from collections import Counter
from pathlib import Path

import jsonschema
import pytest

from hah import manifest as manifest_mod
from hah.regions import cl
from hah.roads.profiles import DRIVE_DEFAULTS_KMH, IMPLIED_KMH
from hah.zones import build as zones_build
from hah.zones import cl as zones_cl
from hah.zones.canonical import CANONICAL
from hah.zones.index import HARDSHIP_LEVELS

spec = importlib.util.spec_from_file_location("make_cl_addresses_csv", Path(__file__).parents[1] / "scripts/make_cl_addresses_csv.py")
converter = importlib.util.module_from_spec(spec)
spec.loader.exec_module(converter)


@pytest.fixture
def cache(tmp_path, monkeypatch):
    c = tmp_path / "cache"
    monkeypatch.setenv("HAH_CACHE", str(c))
    monkeypatch.delenv("HAH_NO_ADDRESS_POINTS", raising=False)
    return c


def test_region_config():
    r = cl.REGION
    assert (r["id"], r["name"], r["units"]) == ("cl", "Chile", "metric")
    assert r["bbox"] == cl.BBOX and r["area"] == cl.AREA
    inside = cl.COUNTRY.within
    for name, (lon, lat) in {"Santiago": (-70.669, -33.449), "Valparaíso": (-71.613, -33.047), "Arica": (-70.3126, -18.4783),
                             "Iquique": (-70.1357, -20.2141), "Antofagasta": (-70.4, -23.65), "Concepción": (-73.05, -36.827),
                             "Pucón": (-71.977, -39.272), "Castro, Chiloé": (-73.762, -42.48), "Puerto Natales": (-72.507, -51.728),
                             "Punta Arenas": (-70.917, -53.163), "Puerto Williams": (-67.616, -54.934), "San Pedro de Atacama": (-68.2, -22.91),
                             "Coyhaique": (-72.066, -45.571)}.items():
        assert inside(lon, lat), name
    for name, (lon, lat) in {"Mendoza": (-68.83, -32.89), "Neuquén": (-68.06, -38.95), "La Paz": (-68.15, -16.5),
                             "Easter Island": (-109.35, -27.12), "Bariloche": (-71.31, -41.13)}.items():
        assert not inside(lon, lat), name
    c = cl.COUNTRY
    assert (c.profile, c.locale, c.timezone, c.holidays, c.language) == ("cl", "en-GB", "America/Santiago", "CL", "es")
    assert c.admin_levels == (2, 4, 6, 8) and c.show_level == 4 and c.home == "Chile"
    assert "Chile" in c.country_names and c.postcode is None and c.postcodes is None
    assert c.osm[0].url == "https://download.geofabrik.de/south-america/chile-latest.osm.pbf"
    assert c.basemap_outline == ("CHL", (-76.0, -56.1, -66.3, -17.4))
    assert c.listings == {"url": "https://listings.homearea.info", "channels": ["rent", "buy"], "source": "goplaceit"}
    assert c.portals == [] and [h["shape"] for h in c.home_links] == ["box", "box", "box"]
    assert c.home_links[0]["url"] == ("https://www.portalinmobiliario.com/arriendo/departamento/_DisplayType_M_item*"
                                      "location_lat:{south}*{north},lon:{west}*{east}")
    assert "/venta/casa/" in c.home_links[2]["url"]
    # opens on Santiago, not the whole 4,300 km
    assert c.default_view["zoom"] >= 9 and inside(*c.default_view["center"])


def test_module_exposes_the_build_steps():
    from hah.cli import STEPS

    for step in STEPS:
        assert callable(getattr(cl, f"build_{step}")), step


def test_chilean_speed_limits():
    d = DRIVE_DEFAULTS_KMH["cl"]
    assert (d["motorway"], d["trunk"], d["primary"], d["residential"]) == (120, 100, 70, 40)
    assert IMPLIED_KMH["cl"]["cl:urban"] == 50 and IMPLIED_KMH["cl"]["cl:rural"] == 100


# ---- the neighbourhood measure -------------------------------------------------------------------
def _zone(code, commune, *, people=3000, school="12,5", top=300, low=200, employed=1200, unemployed=80, crowded=20, homes=900,
          area="1", container="0"):
    r = {"CONTENEDOR_COMUNAL": container, "AREA_C": area, "COMUNA": commune, "ID_ZONA": code, "n_per": str(people),
         "prom_escolaridad18": school, "n_ocupado": str(employed), "n_desocupado": str(unemployed), "n_vp_ocupada": str(homes),
         "n_hog": str(homes + 20), "n_viv_hacinadas": str(crowded), "n_viv_irrecuperables": "5", "n_hog_allegados": "20",
         "n_pueblos_orig": "999", "n_inmigrantes": "999"}
    # managers, professionals and technicians (1-3) against the rest (4-9); armed forces (0) apart
    for i in range(1, 10):
        r[f"n_ciuo_{i}"] = str(top // 3 if i <= 3 else low // 6)
    r["n_ciuo_0"] = "500"
    return r


ROWS = [
    _zone("1311401001", "LAS CONDES", school="16,1", top=900, low=120, unemployed=40, crowded=5),
    _zone("1312601004", "LA PINTANA", school="9,8", top=90, low=900, unemployed=160, crowded=120),
    _zone("1310101001", "SANTIAGO", school="13,4", top=450, low=450, unemployed=90, crowded=60),
    _zone("5109002003", "VIÑA DEL MAR", school="13,9", top=500, low=400, unemployed=70, crowded=30),
    _zone("1310199999", "SANTIAGO", container="1"),  # people the census couldn't place: no boundary
    _zone("1310102009", "SANTIAGO", people=40),  # too few to rank
    _zone("9101123456", "TEMUCO", area="2"),  # a rural locality
    _zone("1310102010", "SANTIAGO", school="*"),  # suppressed schooling: not in the index
]


def _table(monkeypatch):
    monkeypatch.setattr(zones_cl, "MIN_ZONES", 1)
    return zones_cl.read_table(iter(ROWS))


def test_the_table_reader_keeps_urban_zones_of_enough_people(monkeypatch):
    values, communes = _table(monkeypatch)
    assert set(communes) == {"1311401001", "1312601004", "1310101001", "5109002003", "1310102010"}
    assert communes["5109002003"] == "Viña del Mar" and communes["1311401001"] == "Las Condes"
    assert values["schooling"]["1311401001"] == 16.1 and "1310102010" not in values["schooling"]
    assert values["skilled"]["1311401001"] == pytest.approx(900 / (900 + 120))  # the armed forces in neither
    assert values["unemployment"]["1312601004"] == pytest.approx(160 / 1360)
    assert values["crowded"]["1312601004"] == pytest.approx(120 / 900)
    # nothing protected is read
    assert set(values) == {"schooling", "skilled", "unemployment", "crowded", "beyond_repair", "allegados"}


def test_the_table_reader_refuses_a_short_file():
    with pytest.raises(RuntimeError, match="only 5 urban zones"):
        zones_cl.read_table(iter(ROWS))


def test_ranked_puts_the_least_hardship_top(monkeypatch):
    values, _ = _table(monkeypatch)
    r = zones_cl.ranked(values)
    assert set(r) == {"overall", "education", "employment", "housing"} and all(i in CANONICAL for i in r)
    o = r["overall"]
    assert o["1311401001"] > o["5109002003"] > o["1310101001"] > o["1312601004"] == 1
    assert "1310102010" not in o  # three measures needed
    assert r["housing"]["1311401001"] > r["housing"]["1312601004"]
    assert r["employment"]["1311401001"] > r["employment"]["1312601004"]


def test_commune_names_and_zone_codes():
    n = zones_cl.commune_name
    assert n("ESTACIÓN CENTRAL") == "Estación Central" and n("PEDRO AGUIRRE CERDA") == "Pedro Aguirre Cerda"
    assert n("LLAY-LLAY") == "Llay-Llay" and n("O'HIGGINS") == "O'Higgins" and n("TORRES DEL PAINE") == "Torres del Paine"
    assert n("LOS ÁNGELES") == "Los Ángeles"
    z = zones_cl.zone_code
    assert z(1340206001.0) == "1340206001" and z("110101002") == "110101002" and z("1340206001.0") == "1340206001"


def test_indicators_are_plainly_worded_without_a_caution():
    ids = [i.id for i in zones_cl.INDICATORS]
    assert ids == ["overall", "education", "employment", "housing"]
    assert all(i.caution is None for i in zones_cl.INDICATORS)
    assert zones_cl.INDICATORS[0].levels == tuple(HARDSHIP_LEVELS)
    assert "not an official index" in zones_cl.INDICATORS[0].help


def _square(code, x, y):
    return {"type": "Feature", "properties": {"ID_ZONA": code},
            "geometry": {"type": "Polygon", "coordinates": [[[x, y], [x + 0.01, y], [x + 0.01, y + 0.01], [x, y + 0.01], [x, y]]]}}


def test_build_zones_names_zones_after_the_nearest_neighbourhood(cache, tmp_path, monkeypatch):
    monkeypatch.setattr(zones_cl, "MIN_ZONES", 1)
    monkeypatch.setattr(zones_cl, "table_rows", lambda path: iter(ROWS))
    monkeypatch.setattr(zones_cl, "fetch", lambda src: tmp_path / src.key)
    feats = [_square("1311401001", -70.57, -33.41), _square("1312601004", -70.63, -33.58), _square("1310101001", -70.65, -33.44),
             _square("5109002003", -71.55, -33.02), _square("9999999999", -70.0, -30.0)]  # the last: no score
    monkeypatch.setattr(zones_cl, "boundaries", lambda path: iter(feats))
    written = []

    def fake_pmtiles(features, out):
        f = list(features)
        written.extend(f)
        return Counter(x["properties"]["nat"] for x in f)

    monkeypatch.setattr(zones_build, "write_pmtiles", fake_pmtiles)
    places = [("El Golf", -70.565, -33.405), ("Santiago", -70.645, -33.435)]
    meta = zones_cl.build_zones(tmp_path, places=lambda: places)
    by = {f["properties"]["c"]: f["properties"] for f in written}
    assert set(by) == {"1311401001", "1312601004", "1310101001", "5109002003"}
    assert by["1311401001"]["n"] == "El Golf, Las Condes"
    assert by["1310101001"]["n"] == "Santiago"  # the place is the commune: said once
    assert by["5109002003"]["n"] == "Viña del Mar"  # no neighbourhood near: the commune
    assert set(by["1311401001"]) == {"c", "n", "nat", "overall", "education", "employment", "housing"}
    assert meta["nations"] == {"cl": {"name": "Chile", "zones": 4}}


# ---- addresses -------------------------------------------------------------------------------------
def test_street_names_and_numbers_from_ine():
    s = converter.street_name
    assert s("LOS NOTROS") == "Los Notros"
    assert s("PJE.GOLDA MEIR") == "Pasaje Golda Meir" and s("PJE. AUCAMAN SUR") == "Pasaje Aucaman Sur"
    assert s("AV. LIBERTADOR BERNARDO O'HIGGINS") == "Avenida Libertador Bernardo O'Higgins"
    assert s("AVDA PROVIDENCIA") == "Avenida Providencia" and s("PASAJE NUEVO 1") == "Pasaje Nuevo 1"
    assert s("Luis Binder") == "Luis Binder" and s("PROF. MANUEL GUERRERO") == "Prof. Manuel Guerrero"
    assert s("CALLE DE LA SIERRA") == "Calle de la Sierra"
    for nothing in ("SIN NOMBRE", "6", "PASAJE", "PJE.", "", "  "):
        assert s(nothing) == "", nothing
    n = converter.number_of
    assert [n(x) for x in ("3530", "0623", "1234 B", "999-A", "SN", "S/N", "0", "12-14", "123456")] == \
        ["3530", "623", "1234B", "999A", "", "", "", "", ""]


def _oa(number, street, city, lon=-70.6, lat=-33.45):
    return json.dumps({"type": "Feature", "properties": {"number": number, "street": street, "unit": "", "city": city, "district": "",
                                                         "region": "METROPOLITANA DE SANTIAGO", "postcode": "", "id": "1"},
                       "geometry": {"type": "Point", "coordinates": [lon, lat]}})


def test_the_converter_keeps_one_row_per_door():
    lines = [_oa("3701", "IRARRAZAVAL", "ÑUÑOA"), _oa("3701", "IRARRAZAVAL", "ÑUÑOA"),  # another dwelling at the door
             _oa("SN", "PASAJE 1", "PUERTO MONTT"), _oa("12", "SIN NOMBRE", "TEMUCO"), _oa("7", "FALSA", "NOWHERE", lon=10.0, lat=50.0),
             _oa("15", "PJE.GOLDA MEIR", "ESTACIÓN CENTRAL")]
    out = io.StringIO()
    stats = Counter()
    converter.convert(lines, csv.writer(out), stats)
    rows = list(csv.reader(io.StringIO(out.getvalue())))
    assert rows == [["Irarrazaval", "3701", "Ñuñoa", "-70.600000", "-33.450000", "ÑUÑOA"],
                    ["Pasaje Golda Meir", "15", "Estación Central", "-70.600000", "-33.450000", "ESTACIÓN CENTRAL"]]
    assert (stats["more at a door"], stats["no number"], stats["no street"], stats["outside Chile"]) == (1, 1, 1, 1)


def test_addresses_read_the_converted_file_and_hold_out_two_communes(cache):
    path = cache / cl.INE_ADDRESSES.key
    path.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(path, "wt", encoding="utf-8", newline="") as g:
        w = csv.writer(g)
        w.writerow(converter.COLUMNS)
        w.writerow(["Avenida Providencia", "1234", "Providencia", "-70.61", "-33.43", "PROVIDENCIA"])
        w.writerow(["Irarrazaval", "3701", "Ñuñoa", "-70.59", "-33.455", "ÑUÑOA"])  # held out
    from hah import address_points

    points, held = address_points.read_points(cl.ADDRESS_FILE, cl.BBOX)
    assert ("Avenida Providencia", "1234", "Providencia", "", -70.61, -33.43) in points and held == 1
    assert cl.HELD_OUT and all(m == m.upper() for m in cl.HELD_OUT)
    assert cl.ADDRESS_POINTS.schema == "rows" and cl.ADDRESS_POINTS.hold_out == cl.ADDRESS_FILE.hold_out


def test_streets_take_openstreetmap_s_spelling_nearby():
    core = cl.street_core
    assert core("Avenida Irarrázaval") == core("IRARRAZAVAL") == "irarrazaval"
    assert core("Pasaje Golda Meir") == core("Golda Meir") == "golda meir"
    assert core("Avenida") == "avenida"  # a kind alone stays itself
    streets = {"irarrazaval": [("Avenida Irarrázaval", -70.60, -33.454), ("Avenida Irarrázaval", -70.58, -33.455)],
               "jose ignacio vergara": [("José Ignacio Vergara", -70.595, -33.4575)],
               "los aromos": [("Los Aromos", -70.70, -33.50), ("Pasaje Los Aromos", -72.9, -41.47)]}
    rows = [{"street": "Irarrazaval", "lon": "-70.5918", "lat": "-33.4555"},
            {"street": "Jose Ignacio Vergara", "lon": "-70.5951", "lat": "-33.4576"},
            {"street": "Los Aromos", "lon": "-72.901", "lat": "-41.471"},  # the one in Puerto Montt, not Santiago's
            {"street": "Irarrazaval", "lon": "-71.6", "lat": "-35.4"},  # none near: INE's spelling stays
            {"street": "Calle Sin Par", "lon": "-70.6", "lat": "-33.45"}]
    tally = {}
    out = [r["street"] for r in cl.osm_spelling(iter(rows), streets, tally)]
    assert out == ["Avenida Irarrázaval", "José Ignacio Vergara", "Pasaje Los Aromos", "Irarrazaval", "Calle Sin Par"]
    assert tally == {"osmSpelling": 3}


def test_the_address_file_is_made_when_missing(cache, monkeypatch):
    made = []

    def fake_main():
        path = cache / cl.INE_ADDRESSES.key
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"x")
        made.append(path)

    import importlib.util as iu

    real = iu.module_from_spec

    def module_from_spec(spec):
        m = real(spec)
        if spec.name == "make_cl_addresses_csv":
            m.__dict__["main"] = fake_main
            spec.loader.exec_module = lambda module: None  # don't run the real script
        return m

    monkeypatch.setattr(iu, "module_from_spec", module_from_spec)
    assert cl._addresses_made() == cache / cl.INE_ADDRESSES.key and len(made) == 1
    assert cl._addresses_made() and len(made) == 1  # once


# ---- timetables ------------------------------------------------------------------------------------
def test_dtpm_s_current_file_is_read_from_its_page():
    page = '<a href="/descargas/gtfs/GTFS_20270110.zip">GTFS vigente</a> <a href="/descargas/otros/x.pdf">'
    assert cl.dtpm_file(page) == "GTFS_20270110.zip"
    assert cl.dtpm_file("<html>nothing</html>") == cl.DTPM_FILE
    f = cl.dtpm("GTFS_20261114_v2.zip")
    assert f.source.url == "https://www.dtpm.cl/descargas/gtfs/GTFS_20261114_v2.zip"
    assert f.source.key == "transit/cl/dtpm-GTFS_20261114_v2.zip"  # a new file is a new download


def test_feeds(monkeypatch):
    monkeypatch.setattr(cl, "dtpm_file", lambda page=None: "GTFS_20261114_v2.zip")
    feeds = cl.feeds()
    by = {f.id: f for f in feeds}
    assert feeds[0].id == "dtpm" and len(by) == len(feeds) == 21
    assert len({f.source.key for f in feeds}) == len(feeds)
    assert not by["dtpm"].same_weekday  # current: read on the day
    # the regions' files ended on 2025-12-31: each read on the same weekday inside its dates
    dtpr = [f for f in feeds if f.id.startswith("dtpr-")]
    assert len(dtpr) == 19 and all(f.same_weekday and not f.coach for f in dtpr)
    assert by["dtpr-valparaiso"].source.url == "https://dtpr.gob.cl/wp-content/uploads/2025/12/GranValparaiso.zip"
    assert by["dtpr-concepcion"].source.key == "transit/cl/dtpr-concepcion.zip"
    assert by["flix-chile"].coach and by["flix-chile"].source.url.endswith("gtfs_generic_chile.zip")


def test_transit_is_read_on_the_pinned_day(monkeypatch, tmp_path):
    # set, then delete: monkeypatch then removes what build_transit sets, so the day doesn't leak
    monkeypatch.setenv("HAH_TRANSIT_DATE", "unset")
    monkeypatch.delenv("HAH_TRANSIT_DATE")
    seen = {}
    monkeypatch.setattr(cl, "_build_transit", lambda out: seen.setdefault("date", __import__("os").environ["HAH_TRANSIT_DATE"]))
    cl.build_transit(tmp_path)
    assert seen["date"] == cl.TRANSIT_DATE == "2026-12-15"


def test_build_manifest(tmp_path):
    (tmp_path / "roads").mkdir()
    (tmp_path / "basemap").mkdir()
    (tmp_path / "zones-meta.json").write_text(json.dumps(zones_cl.meta(4835)))
    (tmp_path / "roads/roads-meta.json").write_text(json.dumps({
        "walk": {"z": 12, "maxSpeedMs": 1.34}, "cycle": {"z": 11, "maxSpeedMs": 4.4}, "drive": {"z": 10, "maxSpeedMs": 33.4}}))
    (tmp_path / "basemap/basemap-meta.json").write_text(json.dumps(
        {"file": "basemap/cl.pmtiles", "glyphs": "basemap/fonts/{fontstack}/{range}.pbf", "sprite": "basemap/sprites/v4", "maxzoom": 13}))
    m = cl.build_manifest(tmp_path)
    jsonschema.validate(m, manifest_mod.SCHEMA)
    assert (m["id"], m["name"], m["units"], m["locale"]) == ("cl", "Chile", "metric", "en-GB")
    assert m["geocode"]["postcode"] == "none" and m["geocode"]["language"] == "es"
    assert [i["id"] for i in m["zones"]["indicators"]] == ["overall", "education", "employment", "housing"]
    assert m["listings"]["source"] == "goplaceit" and len(m["homeLinks"]) == 3
    texts = " ".join(a["text"] for a in m["attribution"])
    for word in ("INE", "CC BY-SA", "OpenAddresses", "Metro de Santiago", "Transporte Público Regional", "FlixBus", "OpenStreetMap"):
        assert word in texts, word
