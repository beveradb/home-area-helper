"""The Mexico adapter. No network and no GDAL: every source is stubbed (CI has neither)."""

import csv
import datetime as dt
import gzip
import importlib.util
import io
import json
from collections import Counter
from pathlib import Path

import jsonschema
import pytest

from hah import manifest as manifest_mod
from hah.regions import mx
from hah.regions.country import PostcodeFormat
from hah.roads.profiles import DRIVE_DEFAULTS_KMH, IMPLIED_KMH
from hah.sources import ManualDownloadRequired
from hah.transit import Feed, same_weekday_inside
from hah.zones import build as zones_build
from hah.zones import mx as zones_mx
from hah.zones.canonical import CANONICAL
from hah.zones.index import HARDSHIP_LEVELS

spec = importlib.util.spec_from_file_location("make_mx_addresses_csv", Path(__file__).parents[1] / "scripts/make_mx_addresses_csv.py")
converter = importlib.util.module_from_spec(spec)
spec.loader.exec_module(converter)


@pytest.fixture
def cache(tmp_path, monkeypatch):
    c = tmp_path / "cache"
    monkeypatch.setenv("HAH_CACHE", str(c))
    monkeypatch.delenv("HAH_NO_ADDRESS_POINTS", raising=False)
    return c


def test_region_config():
    r = mx.REGION
    assert (r["id"], r["name"], r["units"]) == ("mx", "Mexico", "metric")
    assert r["bbox"] == mx.BBOX and r["area"] == mx.AREA
    inside = mx.COUNTRY.within
    for name, (lon, lat) in {"Zócalo": (-99.1332, 19.4326), "Guadalajara": (-103.3496, 20.6597), "Monterrey": (-100.3161, 25.6866),
                             "Tijuana": (-117.0382, 32.5149), "Mexicali": (-115.4545, 32.6245), "Ciudad Juárez": (-106.4245, 31.6904),
                             "Cancún": (-86.8515, 21.1619), "Cozumel": (-86.9223, 20.5083), "Tapachula": (-92.2617, 14.9039),
                             "Cabo San Lucas": (-109.9167, 22.8905), "Mérida": (-89.5926, 20.9674), "Nuevo Laredo": (-99.5075, 27.4763),
                             "Matamoros": (-97.5042, 25.8697)}.items():
        assert inside(lon, lat), name
    for name, (lon, lat) in {"Los Angeles": (-118.24, 34.05), "Phoenix": (-112.07, 33.45), "San Antonio": (-98.49, 29.42),
                             "Havana": (-82.38, 23.13), "Guatemala City": (-90.51, 14.63)}.items():
        assert not inside(lon, lat), name
    c = mx.COUNTRY
    assert (c.profile, c.locale, c.timezone, c.holidays, c.language) == ("mx", "en-GB", None, "MX", "es")
    assert c.admin_levels == (2, 4, 6) and c.show_level == 4 and c.home == "México"
    assert "México" in c.country_names and "Mexico" in c.country_names
    assert isinstance(c.postcode, PostcodeFormat)
    assert c.postcode.manifest() == {"pattern": r"\d{5}", "shard": 2, "position": "before-town", "label": "Postcode"}
    assert c.osm[0].url == "https://download.geofabrik.de/north-america/mexico-latest.osm.pbf"
    assert c.basemap_outline == ("MEX", (-118.6, 14.3, -86.5, 32.8))
    assert c.listings == {"url": "https://listings.homearea.info", "channels": ["rent", "buy"], "source": "inmuebles24"}
    assert c.portals == [] and [h["shape"] for h in c.home_links] == ["box", "box"]
    assert c.home_links[0]["url"] == ("https://inmuebles.mercadolibre.com.mx/renta/_DisplayType_M_item*location_lat:{south}*{north},"
                                      "lon:{west}*{east}")
    assert "/venta/" in c.home_links[1]["url"]


def test_module_exposes_the_build_steps():
    from hah.cli import STEPS

    for step in STEPS:
        assert callable(getattr(mx, f"build_{step}")), step


def test_mexican_speed_limits():
    d = DRIVE_DEFAULTS_KMH["mx"]
    assert (d["motorway"], d["trunk"], d["primary"], d["residential"]) == (110, 90, 70, 30)
    assert IMPLIED_KMH["mx"]["mx:urban"] == 50 and IMPLIED_KMH["mx"]["mx:motorway"] == 110


# ---- the neighbourhood measure -------------------------------------------------------------------
HEADER = ["CVE_AGEB", "ENT", "NOM_ENT", "MUN", "NOM_MUN", "LOC", "NOM_LOC", "AGEB", "POB_TOTAL", "P6A14NAE", "SBASC", "PSDSS",
          "OVSDE", "OVSEE", "OVSAE", "OVPT", "OVSREF", "OVSINT", "OVSCEL", "OVHAC", "IM_2020", "GM_2020", "IMN_2020"]


def _ageb(code, state, mun, loc, score, school=(1.0, 5.0), housing=(0.0, 0.0, 0.0, 0.0, 5.0)):
    p6, sbasc = school
    ovsde, ovsee, ovsae, ovpt, ovhac = housing
    return [code, code[:2], state, code[2:5], mun, code[5:9], loc, code[9:], 1500.0, p6, sbasc, 20.0, ovsde, ovsee, ovsae, ovpt,
            1.0, 10.0, 1.0, ovhac, score, "Bajo", score / 128]


ROWS = [
    HEADER,
    _ageb("0901500010236", "Ciudad de México", "Cuauhtémoc", "Cuauhtémoc", 126.5),  # Roma: least marginalised
    _ageb("0900700010849", "Ciudad de México", "Iztapalapa", "Iztapalapa", 117.0, (6.0, 30.0), (1.0, 0.5, 2.0, 1.5, 35.0)),
    _ageb("140980001006A", "Jalisco", "San Pedro Tlaquepaque", "Tlaquepaque", 121.0),  # the code ends in a letter
    _ageb("0700100010017", "Chiapas", "Acacoyagua", "Acacoyagua", 90.0, (15.0, 60.0), (10.0, 5.0, 20.0, 15.0, 50.0)),
    ["", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", ""],  # a blank row
]


def test_imu_reader_refuses_a_short_file():
    with pytest.raises(RuntimeError, match="only 4 urban AGEBs"):
        zones_mx.read_imu(iter(ROWS))


def _imu(monkeypatch):
    monkeypatch.setattr(zones_mx, "read_imu", _read_small)
    return _read_small(iter(ROWS))


def _read_small(rows):
    import hah.zones.mx as m

    # the real reader with its floor lowered: four AGEBs
    it = list(rows)
    out = {}
    header = it[0]
    col = {h: i for i, h in enumerate(header)}
    for r in it[1:]:
        code = str(r[col["CVE_AGEB"]]).strip().upper()
        if len(code) != 13:
            continue
        out[code] = {"name": m.zone_name(r[col["NOM_LOC"]], r[col["NOM_MUN"]], r[col["NOM_ENT"]]), "score": float(r[col["IM_2020"]]),
                     **{k: float(r[col[k]]) for k in (*m.EDUCATION, *m.HOUSING)}}
    return out


def test_read_imu_against_its_own_floor(monkeypatch):
    many = [HEADER] + [_ageb(f"09015{i:08d}", "Ciudad de México", "Cuauhtémoc", "Cuauhtémoc", 100 + i % 28) for i in range(40_000)]
    imu = zones_mx.read_imu(iter(many))
    assert len(imu) == 40_000 and imu["0901500000007"]["score"] == 107.0
    assert imu["0901500000007"]["name"] == "Cuauhtémoc, Ciudad de México" and imu["0901500000007"]["SBASC"] == 5.0


def test_zone_names():
    assert zones_mx.zone_name("Iztapalapa", "Iztapalapa", "Ciudad de México") == "Iztapalapa, Ciudad de México"
    assert zones_mx.zone_name("Tlaquepaque", "San Pedro Tlaquepaque", "Jalisco") == "Tlaquepaque, San Pedro Tlaquepaque, Jalisco"
    assert zones_mx.zone_name("Aguascalientes", "Aguascalientes", "Aguascalientes") == "Aguascalientes"


def test_ranked_puts_the_least_marginalised_top_and_combines_the_sub_measures(monkeypatch):
    imu = _imu(monkeypatch)
    r = zones_mx.ranked(imu)
    assert set(r) == {"overall", "education", "housing"} and all(i in CANONICAL for i in r)
    assert r["overall"]["0901500010236"] > r["overall"]["0900700010849"] > r["overall"]["0700100010017"]
    assert r["overall"]["0700100010017"] == 1
    assert r["housing"]["0700100010017"] == 1 and r["education"]["0700100010017"] == 1
    assert r["housing"]["0901500010236"] > r["housing"]["0900700010849"]


def test_indicators_are_plainly_worded_without_a_caution():
    ids = [i.id for i in zones_mx.INDICATORS]
    assert ids == ["overall", "education", "housing"]
    assert zones_mx.INDICATORS[0].caution is None  # no protected characteristic among the eleven
    assert zones_mx.INDICATORS[0].levels == tuple(HARDSHIP_LEVELS)
    assert "CONAPO" in zones_mx.INDICATORS[0].help and "Rural areas aren't scored" in zones_mx.INDICATORS[0].help


def _square(code, x, y):
    return {"type": "Feature", "properties": {"CVEGEO": code},
            "geometry": {"type": "Polygon", "coordinates": [[[x, y], [x + 0.01, y], [x + 0.01, y + 0.01], [x, y + 0.01], [x, y]]]}}


def test_build_zones_names_tracts_after_the_nearest_colonia(cache, tmp_path, monkeypatch):
    _imu(monkeypatch)
    monkeypatch.setattr(zones_mx, "imu_rows", lambda path: iter(ROWS))
    monkeypatch.setattr(zones_mx, "fetch", lambda src: tmp_path / src.key)
    feats = [_square("0901500010236", -99.165, 19.415), _square("0900700010849", -99.06, 19.35), _square("140980001006A", -103.31, 20.64),
             _square("0700100010017", -92.68, 15.4), _square("2800100010001", -97.0, 25.0)]  # the last: no score
    monkeypatch.setattr(zones_mx, "boundaries", lambda path: iter(feats))
    written = []

    def fake_pmtiles(features, out):
        f = list(features)
        written.extend(f)
        return Counter(x["properties"]["nat"] for x in f)

    monkeypatch.setattr(zones_build, "write_pmtiles", fake_pmtiles)
    places = [("Roma Norte", -99.16, 19.42), ("Colonia San Miguel", -99.055, 19.355)]
    meta = zones_mx.build_zones(tmp_path, places=lambda: places)
    by = {f["properties"]["c"]: f["properties"] for f in written}
    assert set(by) == {"0901500010236", "0900700010849", "140980001006A", "0700100010017"}
    assert by["0901500010236"]["n"] == "Roma Norte, Cuauhtémoc"
    assert by["0900700010849"]["n"] == "San Miguel, Iztapalapa"  # "Colonia" dropped
    assert by["140980001006A"]["n"] == "Tlaquepaque, San Pedro Tlaquepaque, Jalisco"  # no colonia near: CONAPO's names
    assert set(by["0901500010236"]) == {"c", "n", "nat", "overall", "education", "housing"}
    assert meta["nations"] == {"mx": {"name": "Mexico", "zones": 4}}
    assert [i["id"] for i in meta["indicators"]] == ["overall", "education", "housing"]


# ---- addresses -------------------------------------------------------------------------------------
def test_street_names_and_numbers_from_inegi():
    s = converter.street_name
    assert s("AVENIDA INDEPENDENCIA") == "Avenida Independencia"
    assert s("CALLE 3 DE MAYO") == "Calle 3 de Mayo"
    assert s("AVENIDA ABELARDO L. RODRÍGUEZ") == "Avenida Abelardo L. Rodríguez"
    assert s("CALLE 1O. DE MAYO") == "Calle 1o. de Mayo"
    assert s("PRIVADA DEL GAROBOCHE") == "Privada del Garoboche"
    assert s("CALZADA DE LOS MISTERIOS") == "Calzada de los Misterios"
    assert s("EJE CENTRAL LÁZARO CÁRDENAS") == "Eje Central Lázaro Cárdenas"
    assert s("CALLE PÍO XII") == "Calle Pío XII"
    # a date's day in figures, as people and OpenStreetMap write it
    assert s("CALLE VEINTISIETE DE OCTUBRE") == "Calle 27 de Octubre"
    assert s("CALLE DIECISÉIS DE SEPTIEMBRE") == "Calle 16 de Septiembre"
    assert s("AVENIDA TREINTA Y UNO DE MARZO") == "Avenida 31 de Marzo"
    assert s("CALLE CINCO DE MAYO") == "Calle 5 de Mayo" and s("CALLE CINCO HERMANOS") == "Calle Cinco Hermanos"
    for nothing in ("CALLE NINGUNO", "OTRO SIN REFERENCIA", "SIN REFERENCIA SIN REFERENCIA", "RASGO MONTE", "PRIVADA NINGUNO", "CALLE", ""):
        assert s(nothing) == "", nothing
    n = converter.number_of
    assert [n(x) for x in ("2003", "2003B", "999-A", "12 a", "SN", "S/N", "5006L12", "999(99)", "0", "007", "1234567")] == \
        ["2003", "2003B", "999A", "12A", "", "", "", "", "", "7", ""]
    assert converter.colonia_name("ROMA NORTE") == "Roma Norte" and converter.colonia_name("NINGUNO") == "" and converter.colonia_name("ND") == ""


def _oa(number, street, city, region, code, district="ROMA NORTE", lon=-99.16, lat=19.42):
    return json.dumps({"type": "Feature", "properties": {"number": number, "street": street, "unit": "", "city": city, "district": district,
                                                         "region": region, "postcode": code, "id": "1"},
                       "geometry": {"type": "Point", "coordinates": [lon, lat]}})


def test_the_converter_keeps_one_row_per_door():
    lines = [_oa("123", "AVENIDA ÁLVARO OBREGÓN", "Cuauhtémoc", "Ciudad de México", "06700"),
             _oa("123", "AVENIDA ÁLVARO OBREGÓN", "Cuauhtémoc", "Ciudad de México", "06700"),  # another dwelling at the door
             _oa("SN", "CALLE TONALÁ", "Cuauhtémoc", "Ciudad de México", "06700"),
             _oa("12", "CALLE NINGUNO", "Tijuana", "Baja California", "22000"),
             _oa("45", "CALLE ORIZABA", "Cuauhtémoc", "Ciudad de México", "06700", district="NINGUNO"),
             _oa("7", "CALLE FALSA", "Nowhere", "", "0", lon=10.0, lat=50.0)]
    out = io.StringIO()
    stats = Counter()
    converter.convert(lines, csv.writer(out), stats)
    rows = list(csv.reader(io.StringIO(out.getvalue())))
    # Mexico City's are the city's (OpenStreetMap's town for them), held out by alcaldía
    assert rows == [["Avenida Álvaro Obregón", "123", "Ciudad de México", "06700", "-99.160000", "19.420000", "Roma Norte", "Ciudad de México/Cuauhtémoc"],
                    ["Calle Orizaba", "45", "Ciudad de México", "06700", "-99.160000", "19.420000", "", "Ciudad de México/Cuauhtémoc"]]
    assert (stats["more at a door"], stats["no number"], stats["no street"], stats["outside Mexico"]) == (1, 1, 1, 1)


def _write_addresses(cache):
    path = cache / mx.INEGI_ADDRESSES.key
    path.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(path, "wt", encoding="utf-8", newline="") as g:
        w = csv.writer(g)
        w.writerow(converter.COLUMNS)
        w.writerow(["Avenida Álvaro Obregón", "123", "Cuauhtémoc", "06700", "-99.16", "19.42", "Roma Norte", "Ciudad de México/Cuauhtémoc"])
        w.writerow(["Avenida Álvaro Obregón", "125", "Cuauhtémoc", "06700", "-99.1602", "19.4202", "Roma Norte", "Ciudad de México/Cuauhtémoc"])
        w.writerow(["Calle Juárez", "10", "Irapuato", "36500", "-101.35", "20.67", "Centro", "Guanajuato/Irapuato"])  # held out
    return path


def _geonames(cache):
    path = cache / mx.GEONAMES_MX.key
    path.parent.mkdir(parents=True, exist_ok=True)
    import zipfile

    with zipfile.ZipFile(path, "w") as z:
        z.writestr("MX.txt", "MX\t06700\tRoma Norte\tCiudad de México\tCMX\tCuauhtémoc\t015\t\t\t19.4181\t-99.1634\t4\n"
                             "MX\t44100\tCentro\tJalisco\tJAL\tGuadalajara\t039\t\t\t20.6767\t-103.3475\t4\n")


def test_addresses_and_postcodes_read_the_converted_file(cache):
    with pytest.raises(ManualDownloadRequired, match="make_mx_addresses_csv"):
        list(mx.postcodes())
    _write_addresses(cache)
    _geonames(cache)
    from hah import address_points

    points, held = address_points.read_points(mx.ADDRESS_POINTS, mx.BBOX)
    assert ("Avenida Álvaro Obregón", "123", "Cuauhtémoc", "06700", -99.16, 19.42) in points and held == 1
    codes = list(mx.postcodes())
    # the register's code at its addresses; GeoNames only for a code no address has
    assert sorted(c for c, _, _ in codes) == ["06700", "06700", "36500", "44100"]
    assert ("44100", -103.3475, 20.6767) in codes


def test_build_geocode_says_how_to_make_the_file(cache, tmp_path):
    with pytest.raises(ManualDownloadRequired, match="make_mx_addresses_csv"):
        mx.build_geocode(tmp_path)


def test_held_out_municipalities_are_in_the_file_s_form():
    for m in mx.HELD_OUT:
        state, _, mun = m.partition("/")
        assert state and mun and m == m.upper()
    assert mx.ADDRESS_POINTS.hold_out == ({"mun": mx.HELD_OUT} if mx.HELD_OUT else {})


# ---- timetables ------------------------------------------------------------------------------------
def test_feeds_are_the_hub_s_with_mexico_city_read_inside_its_2025_services():
    feeds = mx.feeds()
    by = {f.id: f for f in feeds}
    assert feeds[0].id == "cdmx-cdmx" and by["cdmx-cdmx"].within == (dt.date(2025, 1, 7), dt.date(2025, 12, 16))
    assert {"cdmx-cdmx-metrobus", "cdmx-elinsurgente", "jal-jalisco-setran", "yuc-yucatan-vayven", "qro-queretaro-qrobus"} <= set(by)
    assert all(f.same_weekday for f in feeds) and not any(f.coach for f in feeds)
    assert "mex-toluca" not in by and "mex-mex-toluca" in mx.LEFT_OUT
    assert not {"oax-oaxaca-transporteconcesionado", "oax-puertoescondido", "mich-uruapan", "mich-zitacuaro"} & set(by)
    # whole-state files, not their parts too (the hub lists both)
    assert "jal-guadalajara-setran" not in by and "yuc-merida-vayven" not in by
    assert by["jal-jalisco-setran"].source.url == "https://hdtp.codeandomexico.org/gtfs/mex-jal-jalisco-setran.zip"
    assert by["jal-jalisco-setran"].source.key == "transit/mx/mex-jal-jalisco-setran.zip"
    assert len({f.source.key for f in feeds}) == len(feeds)


def test_mexico_city_is_read_a_year_before_on_the_same_weekday():
    d = dt.date(2026, 12, 15)  # a Tuesday
    read = same_weekday_inside(d, *mx.CDMX_WITHIN)
    assert read == dt.date(2025, 12, 16) and read.weekday() == d.weekday()
    assert Feed("x", mx.feeds()[0].source).within is None


def test_build_manifest(tmp_path):
    (tmp_path / "roads").mkdir()
    (tmp_path / "basemap").mkdir()
    (tmp_path / "zones-meta.json").write_text(json.dumps(zones_mx.meta(50790)))
    (tmp_path / "roads/roads-meta.json").write_text(json.dumps({
        "walk": {"z": 12, "maxSpeedMs": 1.34}, "cycle": {"z": 11, "maxSpeedMs": 4.4}, "drive": {"z": 10, "maxSpeedMs": 30.6}}))
    (tmp_path / "basemap/basemap-meta.json").write_text(json.dumps(
        {"file": "basemap/mx.pmtiles", "glyphs": "basemap/fonts/{fontstack}/{range}.pbf", "sprite": "basemap/sprites/v4", "maxzoom": 13}))
    m = mx.build_manifest(tmp_path)
    jsonschema.validate(m, manifest_mod.SCHEMA)
    assert (m["id"], m["name"], m["units"], m["locale"]) == ("mx", "Mexico", "metric", "en-GB")
    assert m["geocode"]["postcode"] == "pattern" and m["geocode"]["language"] == "es"
    assert [i["id"] for i in m["zones"]["indicators"]] == ["overall", "education", "housing"]
    assert m["listings"]["source"] == "inmuebles24" and len(m["homeLinks"]) == 2
    texts = " ".join(a["text"] for a in m["attribution"])
    for word in ("CONAPO", "INEGI", "OpenAddresses", "GeoNames", "SEMOVI", "Codeando México", "OpenStreetMap"):
        assert word in texts, word
