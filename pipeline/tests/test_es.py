"""The Spain adapter. No network and no GDAL: every source is stubbed (CI has neither)."""

import csv
import gzip
import importlib.util
import io
import json
import zipfile
from collections import Counter
from pathlib import Path

import jsonschema
import pytest

from hah import manifest as manifest_mod
from hah.regions import es
from hah.regions.country import PostcodeFormat
from hah.sources import ManualDownloadRequired
from hah.zones import build as zones_build
from hah.zones import es as zones_es
from hah.zones.acs import HARDSHIP_LEVELS
from hah.zones.canonical import CANONICAL

spec = importlib.util.spec_from_file_location("make_cartociudad_csv", Path(__file__).parents[1] / "scripts/make_cartociudad_csv.py")
cartociudad = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cartociudad)


@pytest.fixture
def cache(tmp_path, monkeypatch):
    c = tmp_path / "cache"
    monkeypatch.setenv("HAH_CACHE", str(c))
    return c


# ---- INE's JSON service, as it answers DATOS_TABLA?nult=1&tip=AM ---------------------------------------
def _series(place, code, value_id, value, *, variable="Secciones", sex=None, year=2024):
    meta = [{"Id": 1, "T3_Variable": variable, "Nombre": place, "Codigo": code}]
    if sex is not None:
        meta.append({"Id": sex, "T3_Variable": "Sexo", "Nombre": {451: "Total", 452: "Hombres", 453: "Mujeres"}[sex], "Codigo": ""})
    meta += [{"Id": value_id, "T3_Variable": "x", "Nombre": "…", "Codigo": ""}, {"Id": 72, "T3_Variable": "Tipo de dato", "Nombre": "Dato base", "Codigo": ""}]
    return {"COD": f"ADRH{code}{value_id}", "Nombre": place, "MetaData": meta,
            "Data": [{"Anyo": year, "Valor": value, "T3_Periodo": "A"}]}


NET, MEDIAN, POOR = zones_es.NET_INCOME_PER_PERSON, zones_es.MEDIAN_INCOME_PER_UNIT, zones_es.BELOW_60_OF_MEDIAN
#: section -> (net income per person, median income per unit, % below 60% of the median)
ADRH = {
    "0200301001": (21000.0, 27000.0, 8.0),    # well off
    "0200301002": (7000.0, 9500.0, 48.0),     # the poorest
    "0200301003": (13000.0, 17500.0, 20.0),
    "0200301004": (14000.0, 18500.0, 18.0),
    "0200301005": (None, None, None),          # withheld: too few people
    "0200301006": (12000.0, 16000.0, 22.0),   # no census figures (under 50 inhabitants there)
}
INCOME_ANSWER = [
    _series("Albacete", "02003", NET, 13500.0, variable="Municipios"),
    _series("Albacete distrito 01", "0200301", NET, 13400.0, variable="Distritos"),
    *[_series(f"Albacete sección {c[5:]}", c, NET, v[0]) for c, v in ADRH.items()],
    *[_series(f"Albacete sección {c[5:]}", c, MEDIAN, v[1]) for c, v in ADRH.items()],
    _series("Albacete sección 01001", "0200301001", 382444, 99999.0),  # gross income per household: not asked for, not read
    _series("Albacete sección 01003", "0200301003", NET, 5.0, year=2023),  # another year's
]
POVERTY_ANSWER = [
    _series("Albacete", "02003", POOR, 19.0, variable="Municipios", sex=451),
    *[_series(f"Albacete sección {c[5:]}", c, POOR, v[2], sex=451) for c, v in ADRH.items()],
    _series("Albacete sección 01001", "0200301001", POOR, 99.0, sex=453),  # women: never read
    _series("Albacete sección 01002", "0200301002", POOR, 1.0, sex=452),   # men: never read
]


class Answer:
    def __init__(self, body, status=200):
        self.content, self.status_code = json.dumps(body).encode("utf-8"), status


def test_region_config():
    r = es.REGION
    assert (r["id"], r["name"], r["units"]) == ("es", "Spain", "metric")
    assert r["bbox"] == [-9.77, 35.91, 4.77, 44.17] == es.BBOX and r["area"] == es.AREA and len(es.AREA) == 44
    inside = es.COUNTRY.within
    for name, (lon, lat) in {"Madrid, Puerta del Sol": (-3.7035, 40.4169), "Barcelona": (2.17, 41.387),
                             "Universidad de Salamanca": (-5.6667, 40.9614), "Albarracín": (-1.444, 40.408),
                             "Sevilla 41004": (-5.9905, 37.3877), "Tarifa's tip": (-5.61, 36.0005), "Palma": (2.65, 39.57),
                             "Maó (Menorca's east)": (4.32, 39.875), "Eivissa": (1.43, 38.91), "Formentera's south": (1.39, 38.645),
                             "Fisterra": (-9.27, 42.88), "Estaca de Bares": (-7.685, 43.79), "Cap de Creus": (3.32, 42.32),
                             "Cabo de Gata": (-2.19, 36.72), "Ayamonte": (-7.4, 37.21), "Irun": (-1.79, 43.34), "Vigo": (-8.72, 42.24),
                             "Badajoz": (-6.97, 38.88), "Cádiz": (-6.29, 36.53), "Llívia": (1.98, 42.465), "Logroño": (-2.445, 42.465),
                             "Cangas de Onís": (-5.13, 43.35)}.items():
        assert inside(lon, lat), name
    for name, (lon, lat) in {"Ceuta": (-5.316, 35.889), "Ceuta's north tip": (-5.285, 35.918), "Melilla": (-2.94, 35.29),
                             "Tangier": (-5.8, 35.77), "Lisbon": (-9.14, 38.72), "Porto": (-8.61, 41.15), "Toulouse": (1.44, 43.6),
                             "Bordeaux": (-0.58, 44.84), "Las Palmas de Gran Canaria": (-15.43, 28.12),
                             "Santa Cruz de Tenerife": (-16.25, 28.47), "Oran": (-0.63, 35.7)}.items():
        assert not inside(lon, lat), name
    c = es.COUNTRY
    assert (c.profile, c.locale, c.timezone, c.holidays, c.basemap_max_zoom, c.language) == ("es", "en-GB", "Europe/Madrid", "ES", 13, "es")
    assert c.admin_levels == (4, 6, 8) and c.show_level == 6 and c.home == "España"
    assert c.country_names == ("Spain", "España", "Espana", "ES")
    assert isinstance(c.postcode, PostcodeFormat)
    assert c.postcode.manifest() == {"pattern": r"\d{5}", "shard": 2, "position": "before-town", "label": "Postcode"}
    assert c.portals == ["fotocasa"] and c.home_links == [] and c.listings == {"url": "https://listings.homearea.info", "channels": ["rent", "buy"], "source": "fotocasa"}
    assert c.osm[0].url == "https://download.geofabrik.de/europe/spain-latest.osm.pbf" and c.osm[0].key == "osm/spain-latest.osm.pbf"
    assert c.mode_labels == {"train": "Train, metro & tram"}


def test_module_exposes_the_build_steps():
    from hah.cli import STEPS

    for step in STEPS:
        assert callable(getattr(es, f"build_{step}")), step


def test_indicators_are_canonical_and_plainly_worded():
    ids = [i.id for i in zones_es.INDICATORS]
    assert ids == ["overall", "income", "education", "employment"] and set(ids) <= set(CANONICAL)
    assert [i.id for i in zones_es.INDICATORS if i.featured] == ["overall", "income", "education"]
    overall = zones_es.INDICATORS[0]
    assert (overall.label, overall.chip, overall.scale, overall.ends) == (
        "Economic hardship", "Hardship", ("Most hardship", "Least hardship"), ("Anywhere", "Only the lowest-hardship areas"))
    for i in zones_es.INDICATORS:
        assert "decile" not in i.help.lower() and "quintile" not in i.help.lower(), i.id
        assert "INE" in i.help, i.id
    assert "not an official index" in overall.help
    assert "1 is the tenth with the most economic hardship, 10 the least" in zones_es.DECILE_NOTE
    for word in ("Canary Islands", "Ceuta", "Melilla", "Portugal"):
        assert word in zones_es.COVERAGE_NOTE
    for src in (zones_es.CENSO_ACTIVITY, zones_es.CENSO_EDUCATION, zones_es.SECTIONS):
        assert src.licence == "CC BY 4.0" and src.url.startswith("https://www.ine.es/") and "INE" in src.attribution
    assert set(m for m, _up in zones_es.SINGLE.values()) - set(zones_es.MEASURES) == {"net_income"} and len(zones_es.MEASURES) == 5


def test_every_province_has_its_tables_and_four_are_left_out():
    t = zones_es.ADRH_TABLES
    assert sorted(t) == [f"{n:02d}" for n in range(1, 53)]
    assert zones_es.LEFT_OUT == {"35", "38", "51", "52"}
    assert t["02"] == (30656, 30661) and t["28"] == (31097, 31102) and t["08"] == (30896, 30901)
    assert t["20"] == (31007, 37742)  # Gipuzkoa's thresholds table is not its income table plus 5
    ids = [i for pair in t.values() for i in pair]
    assert len(set(ids)) == 104
    # only both sexes together, and only the three figures: nothing by nationality or age can be asked for
    assert zones_es.INCOME_FILTERS == "tv=482:284048&tv=482:382441" and zones_es.POVERTY_FILTERS == "tv=18:451&tv=848:322972"


def test_parse_adrh_reads_sections_totals_and_this_year_only():
    got = zones_es.parse_adrh(INCOME_ANSWER)
    assert set(got) == {"net_income", "median_income"}
    assert got["net_income"] == {c: v[0] for c, v in ADRH.items() if v[0] is not None}  # no municipality, district or 2023
    assert got["median_income"]["0200301002"] == 9500.0 and "0200301005" not in got["median_income"]  # withheld: missing
    poor = zones_es.parse_adrh(POVERTY_ANSWER)
    assert poor == {"poverty": {c: v[2] for c, v in ADRH.items() if v[2] is not None}}  # the rows for men and women change nothing
    assert zones_es.parse_adrh([_series("s", "0200301009", POOR, 0.0, sex=451)])["poverty"] == {"0200301009": 0.0}  # 0% is a figure
    assert zones_es.parse_adrh([_series("s", "0200301009", NET, 0.0)]) == {}  # a zero income is not


def test_adrh_is_fetched_once_politely_and_refusals_are_not_kept(cache):
    asked = []

    def get(url, **kw):
        asked.append((url, kw["headers"]["User-Agent"]))
        return Answer(INCOME_ANSWER)

    first = zones_es.adrh_series(30656, "income", zones_es.INCOME_FILTERS, get=get, pause=0)
    again = zones_es.adrh_series(30656, "income", zones_es.INCOME_FILTERS, get=get, pause=0)
    assert first == again == INCOME_ANSWER and len(asked) == 1  # the second came from the cache
    assert asked[0][0] == "https://servicios.ine.es/wstempus/js/ES/DATOS_TABLA/30656?nult=1&tip=AM&tv=482:284048&tv=482:382441"
    assert "homearea.info" in asked[0][1]
    assert (cache / "es/adrh/30656-income-2024.json").exists()

    def refuse(url, **kw):
        asked.append((url, ""))
        return Answer({"status": "No puede mostrarse por restricciones de volumen"})

    with pytest.raises(RuntimeError, match="restricciones de volumen"):
        zones_es.adrh_series(30661, "poverty", zones_es.POVERTY_FILTERS, get=refuse, pause=0)
    assert len(asked) == 3 and not (cache / "es/adrh/30661-poverty-2024.json").exists()  # tried twice, kept nothing


def test_read_adrh_asks_two_tables_a_province_and_skips_the_left_out(cache):
    asked = []

    def get(url, **kw):
        asked.append(url)
        return Answer(INCOME_ANSWER if "tv=482" in url else POVERTY_ANSWER)

    values = zones_es.read_adrh(["02"], get=get, pause=0)
    assert len(asked) == 2 and "/30656?" in asked[0] and "/30661?" in asked[1]
    assert set(values) == {"net_income", "median_income", "poverty"} and len(values["poverty"]) == 5
    # the default: every province but the Canaries, Ceuta and Melilla, in order; a table that
    # holds another province's sections (a wrong table id) stops the build
    seen = []

    def albacete_again(url, **kw):
        seen.append(url)
        return Answer(INCOME_ANSWER)

    with pytest.raises(RuntimeError, match="0 of 10 section figures for 2024 are province 01's"):
        zones_es.read_adrh(get=albacete_again, pause=0)
    assert len(seen) == 1 and "/30851?" in seen[0]  # Araba (01) first


def test_a_stray_section_of_another_province_fills_a_gap_only(cache):
    """Balears' income table carries a section of Alicante's: its own province's figure wins."""
    stray = [_series("Xàbia sección 02006", "0308202006", NET, 1.0), _series("Xàbia sección 02007", "0308202007", NET, 15000.0),
             _series("Las Palmas sección 01001", "3501601001", NET, 9000.0)]

    def get(url, **kw):
        table = int(url.split("DATOS_TABLA/")[1].split("?")[0])
        if table in zones_es.ADRH_TABLES["07"]:
            body = [_series(f"Palma sección 010{i:02d}", f"07040010{i:02d}", POOR if "tv=848" in url else NET, 20.0 + i, sex=451) for i in range(1, 41)]
            return Answer(body + (stray if "tv=482" in url else []))
        body = [_series(f"Xàbia sección 0200{i}", f"030820200{i}", POOR if "tv=848" in url else NET, 30.0 + i, sex=451) for i in (1, 6)]
        return Answer(body)

    values = zones_es.read_adrh(["07", "03"], get=get, pause=0)
    assert values["net_income"]["0308202006"] == 36.0  # Alicante's own table, not the stray
    assert values["net_income"]["0308202007"] == 15000.0  # only the stray has it
    assert "3501601001" not in values["net_income"] and values["net_income"]["0704001001"] == 21.0


def test_census_counts():
    assert zones_es.es_count("1.344") == 1344.0 and zones_es.es_count("58") == 58.0 and zones_es.es_count("41.645.105") == 41645105.0
    assert zones_es.es_count("12,5") == 12.5 and zones_es.es_count("") is None and zones_es.es_count(".") is None and zones_es.es_count("..") is None
    text = """Total Nacional;Provincias;Municipios;Secciones;Sexo;Relación con la actividad;Periodo;Total
Total Nacional;;;;Total;Parado/a;2024;2.648.306
Total Nacional;02 Albacete;;;Total;Parado/a;2024;20.000
Total Nacional;02 Albacete;02003 Albacete;;Total;Parado/a;2024;9.000
Total Nacional;02 Albacete;02003 Albacete;0200301001 Albacete sección 01001;Total;Ocupado/a;2024;1.200
Total Nacional;02 Albacete;02003 Albacete;0200301001 Albacete sección 01001;Total;Ocupado/a;2023;1
Total Nacional;02 Albacete;02003 Albacete;0200301001 Albacete sección 01001;Total;Parado/a;2024;60
Total Nacional;02 Albacete;02003 Albacete;0200301001 Albacete sección 01001;Total;Estudiante;2024;77
Total Nacional;02 Albacete;02003 Albacete;0200301001 Albacete sección 01001;Total;Perceptor/a pensión de incapacidad, jubilación, prejubilación;2024;500
Total Nacional;02 Albacete;02003 Albacete;0200301001 Albacete sección 01001;Mujeres;Parado/a;2024;999
Total Nacional;02 Albacete;02003 Albacete;0200301001 Albacete sección 01001;Hombres;Ocupado/a;2024;1
Total Nacional;02 Albacete;02003 Albacete;0200301002 Albacete sección 01002;Total;Ocupado/a;2024;.
Total Nacional;35 Palmas, Las;35016 Palmas de Gran Canaria, Las;3501601001 Palmas de Gran Canaria, Las sección 01001;Total;Parado/a;2024;90
Total Nacional;51 Ceuta;51001 Ceuta;5100101001 Ceuta sección 01001;Total;Parado/a;2024;90
"""
    counts = zones_es.parse_censo(csv.reader(io.StringIO(text), delimiter=";"), (zones_es.EMPLOYED, zones_es.UNEMPLOYED))
    # sections only, both sexes together, 2024, the two categories asked for; no Canaries or Ceuta; "." is missing
    assert counts == {"0200301001": {"Ocupado/a": 1200.0, "Parado/a": 60.0}}


#: section -> (employed, unemployed), (aged 15+, primary or less, lower secondary, higher)
CENSO = {
    "0200301001": ((950, 50), (1000, 60, 140, 520)),
    "0200301002": ((600, 400), (1000, 420, 330, 60)),
    "0200301003": ((850, 150), (1000, 200, 300, 250)),
    "0200301004": ((860, 140), (1000, 190, 290, 260)),
    "0200301005": ((30, 5), (40, 10, 10, 5)),      # under 50 people: no rates
}
ACTIVITY = {c: {"Ocupado/a": float(a[0]), "Parado/a": float(a[1])} for c, (a, _e) in CENSO.items()}
EDUCATION = {c: {"Total": float(e[0]), zones_es.PRIMARY: float(e[1]), zones_es.LOWER_SECONDARY: float(e[2]), zones_es.HIGHER: float(e[3])}
             for c, (_a, e) in CENSO.items()}


def test_census_measures():
    m = zones_es.censo_measures(ACTIVITY, EDUCATION)
    assert m["unemployment"]["0200301001"] == 0.05 and m["unemployment"]["0200301002"] == 0.4
    assert m["low_education"]["0200301001"] == 0.2 and m["no_degree"]["0200301001"] == pytest.approx(0.48)
    for values in m.values():
        assert "0200301005" not in values  # a rate over fewer than 50 people is missing, not zero
    assert zones_es.censo_measures({"x": {"Ocupado/a": 500.0}}, {"x": {"Total": 900.0, zones_es.HIGHER: 90.0}}) == {
        "unemployment": {}, "low_education": {}, "no_degree": {"x": 0.9}}


def _values():
    values = {"net_income": {}, "median_income": {}, "poverty": {}}
    for figure, got in {**zones_es.parse_adrh(INCOME_ANSWER), **zones_es.parse_adrh(POVERTY_ANSWER)}.items():
        values[figure].update(got)
    values.update(zones_es.censo_measures(ACTIVITY, EDUCATION))
    return values


def test_ranking_puts_the_least_hardship_at_ten():
    ranked = zones_es.ranked(_values())
    assert set(ranked) == {"overall", "income", "education", "employment"}
    overall = ranked["overall"]
    # 01005 has no figures at all; 01006 has income and poverty only: two measures of five, so no index
    assert set(overall) == {"0200301001", "0200301002", "0200301003", "0200301004"}
    assert overall["0200301002"] == 1 and overall["0200301001"] == max(overall.values())
    assert overall["0200301001"] > overall["0200301004"] > overall["0200301003"] > overall["0200301002"]
    # each single figure the right way up: high income, few who left school early, low unemployment
    assert ranked["income"]["0200301001"] > ranked["income"]["0200301006"] > ranked["income"]["0200301002"]
    assert ranked["education"]["0200301001"] > ranked["education"]["0200301002"]
    assert ranked["employment"]["0200301001"] > ranked["employment"]["0200301002"] and "0200301006" not in ranked["employment"]
    for v in ranked.values():
        assert "0200301005" not in v and all(1 <= d <= 10 for d in v.values())


def test_section_names():
    assert zones_es.municipality_name("Acebeda, La") == "La Acebeda" and zones_es.municipality_name("Coruña, A") == "A Coruña"
    assert zones_es.municipality_name("Atzúbia, l'") == "l'Atzúbia" and zones_es.municipality_name("Elx/Elche") == "Elx/Elche"
    assert zones_es.municipality_name("Alqueries, les/Alquerías del Niño Perdido") == "les Alqueries/Alquerías del Niño Perdido"
    assert zones_es.municipality_name("Madrid") == "Madrid" and zones_es.municipality_name("Cabezas de San Juan, Las") == "Las Cabezas de San Juan"
    assert zones_es.section_name({"CUSEC": "2807901001", "NMUN": "Madrid"}) == "Madrid (01-001)"
    assert zones_es.section_name({"CUSEC": "2800101001", "NMUN": "Acebeda, La"}) == "La Acebeda (01-001)"


def test_ip2011_is_read_for_validation_only(tmp_path, monkeypatch):
    import openpyxl

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["CUSEC", "manuales", "desempleo", "eventuales", "instr_insuf", "instr_insuf_jov", "sin_internet", "IP2011"])
    for code, ip in (("0200301001", -1.4), ("0200301002", 2.3), ("0200301003", 0.4), ("0200301004", 0.1), (200301099, 0.0),
                     ("3501601001", 1.0), ("0200301007", None)):
        ws.append([code, 1, 2, 3, 4, 5, 6, ip])
    path = tmp_path / "ip.xlsx"
    wb.save(path)
    ip = zones_es.read_ip2011(path)
    assert ip == {"0200301001": -1.4, "0200301002": 2.3, "0200301003": 0.4, "0200301004": 0.1, "0200301099": 0.0}  # no Canaries
    monkeypatch.setattr(zones_es, "fetch", lambda src, **kw: path)
    rho, n = zones_es.correlation_with_ip2011(_values())
    assert n == 4 and rho == pytest.approx(1.0)  # ours is turned so that agreement is positive
    assert "not published" in zones_es.IP2011.licence
    assert all("IP2011" not in s["name"] and "Epidemiología" not in s["name"] for s in zones_es.meta(1)["sources"])


def _square(lon, lat, d=0.01):
    return {"type": "MultiPolygon", "coordinates": [[[[lon, lat], [lon + d, lat], [lon + d, lat + d], [lon, lat + d], [lon, lat]]]]}


SECTIONS = [{"type": "Feature", "properties": {"CUSEC": f"020030100{i}", "NMUN": "Albacete"}, "geometry": _square(-1.86 + i / 100, 38.99)}
            for i in range(1, 8)]


def test_build_zones_from_cached_answers(cache, tmp_path, monkeypatch):
    # what a finished fetch leaves in the cache: two answers a province, and each census file's small JSON
    (cache / "es/adrh").mkdir(parents=True)
    (cache / "es/censo").mkdir(parents=True)
    (cache / "es/adrh/30656-income-2024.json").write_text(json.dumps(INCOME_ANSWER), encoding="utf-8")
    (cache / "es/adrh/30661-poverty-2024.json").write_text(json.dumps(POVERTY_ANSWER), encoding="utf-8")
    (cache / "es/censo/66594-2024.json").write_text(json.dumps(ACTIVITY), encoding="utf-8")
    (cache / "es/censo/66592-2024.json").write_text(json.dumps(EDUCATION), encoding="utf-8")
    monkeypatch.setattr(zones_es, "ADRH_TABLES", {"02": zones_es.ADRH_TABLES["02"], "35": zones_es.ADRH_TABLES["35"]})
    monkeypatch.setattr(zones_es.requests, "get", lambda *a, **k: pytest.fail("nothing should be downloaded"))
    monkeypatch.setattr(zones_es, "section_features", lambda: iter(SECTIONS))
    written = []

    def fake_pmtiles(features, out):
        feats = list(features)
        written.extend(feats)
        return Counter(f["properties"]["nat"] for f in feats)

    monkeypatch.setattr(zones_build, "write_pmtiles", fake_pmtiles)
    meta = es.build_zones(tmp_path)
    by_code = {f["properties"]["c"]: f["properties"] for f in written}
    assert set(by_code) == {"0200301001", "0200301002", "0200301003", "0200301004"}  # no index, no zone
    assert by_code["0200301002"] == {"c": "0200301002", "n": "Albacete (01-002)", "nat": "es", "overall": 1, "income": 1,
                                     "education": 1, "employment": 1}
    assert set(by_code["0200301001"]) == {"c", "n", "nat", "overall", "income", "education", "employment"}  # nothing else carried
    assert meta["nations"] == {"es": {"name": "Spain", "zones": 4}}
    saved = json.loads((tmp_path / "zones-meta.json").read_text())
    assert saved == meta and [i["id"] for i in saved["indicators"]] == ["overall", "income", "education", "employment"]
    assert saved["indicators"][0]["words"]["levels"] == HARDSHIP_LEVELS
    assert saved["indicators"][0]["words"]["scale"] == ["Most hardship", "Least hardship"]
    assert saved["indicators"][0]["nations"] == {"es": "homearea.info index from INE figures for 2024"}
    assert len(saved["sources"]) == 4 and all(s["licence"] == "CC BY 4.0" and s["name"].startswith("INE") for s in saved["sources"])


def test_a_census_file_cut_short_is_refused(cache, monkeypatch):
    path = cache / "es/censo/66594.csv"
    path.parent.mkdir(parents=True)
    path.write_text("Total Nacional;Provincias;Municipios;Secciones;Sexo;Relación con la actividad;Periodo;Total\n"
                    "Total Nacional;02 Albacete;02003 Albacete;0200301001 Albacete sección 01001;Total;Parado/a;2024;60\n", encoding="utf-8-sig")
    with pytest.raises(RuntimeError, match="cut short"):
        zones_es.read_censo(zones_es.CENSO_ACTIVITY, (zones_es.EMPLOYED, zones_es.UNEMPLOYED))
    assert not (cache / "es/censo/66594-2024.json").exists()


# ---- addresses and postcodes ---------------------------------------------------------------------------
def test_street_names_from_cartociudad():
    name = cartociudad.street_name
    assert name("CALLE", "EMBUDOS LOS") == "Calle los Embudos" and name("CALLE", "CARMEN DEL") == "Calle del Carmen"
    assert name("CALLE", "MAR DE LA") == "Calle de la Mar" and name("CALLE", "ALBIR L'") == "Calle l'Albir"
    assert name("AVENIDA", "JAUME I") == "Avenida Jaume I" and name("CALLE", "PAPA PIO XII") == "Calle Papa Pio XII"
    assert name("PLAZA", "MAYOR") == "Plaza Mayor" and name("CALLE", "MADRE DE DIOS") == "Calle Madre de Dios"
    assert name("URBANIZACION", "PINOS LOS") == "Urbanización los Pinos" and name("TRAVESIA", "IGLESIA") == "Travesía Iglesia"
    assert name("CALLEJA, CALLEJON", "CAMPICO") == "Calleja Campico"  # two kinds for one code: the first
    assert name("KALEA", "ELEXONDO") == "Elexondo kalea" and name("ETORBIDEA", "VITORIA") == "Vitoria etorbidea"  # Basque: after the name
    assert name("DISEMINADOS", "SOL DEL CAMP") == "Sol del Camp" and name("", "LUGAR NUEVO") == "Lugar Nuevo"
    assert name("CALLE", "SANT JOAN D'ALACANT") == "Calle Sant Joan d'Alacant" and name("CALLE", "2 DE MAYO") == "Calle 2 de Mayo"


CARTOCIUDAD_ROWS = [
    # X, Y, tipo, tipo_vial, nombre_via, numero, extension, poblacion, cod_postal, ine_mun, municipio
    ("-2.5016", "42.8362", "PK", "CARRETERA", "A-3110", "15", "", "", "01240", "01001", "Alegría-Dulantzi"),  # a kilometre post
    ("-1.8581", "38.9943", "Portal", "CALLE", "MAYOR", "12", "", "Albacete", "02001", "02003", "Albacete"),
    ("-1.8582", "38.9944", "Portal", "CALLE", "MAYOR", "12", "A", "Albacete", "02001", "02003", "Albacete"),  # a second door of 12
    ("-1.8590", "38.9950", "Portal", "CALLE", "EMBUDOS LOS", "3", "", "", "02001", "02003", "Albacete"),
    ("-1.8600", "38.9960", "Portal", "CALLE", "MAYOR", "S-N", "", "Albacete", "02001", "02003", "Albacete"),  # no number
    ("-2.4450", "42.4650", "Portal", "CALLE", "PORTALES", "1", "", "Valladolid", "47001", "47186", "Valladolid"),
    ("-15.43", "28.12", "Portal", "CALLE", "TRIANA", "1", "", "Las Palmas", "35002", "35016", "Las Palmas de Gran Canaria"),
    ("-5.316", "35.889", "Portal", "CALLE", "REAL", "1", "", "Ceuta", "51001", "51001", "Ceuta"),
]


def _converted():
    cols = ["X", "Y", "tipo", "tipo_vial", "nombre_via", "numero", "extension", "poblacion", "cod_postal", "ine_mun", "municipio"]
    buf = io.StringIO()
    stats, lons, lats = Counter(), {}, {}
    cartociudad.convert((dict(zip(cols, r, strict=True)) for r in CARTOCIUDAD_ROWS), csv.writer(buf), stats, lons, lats)
    return buf.getvalue(), stats, lons, lats


def test_the_converter_keeps_doors_once_and_drops_kilometre_posts():
    text, stats, lons, _lats = _converted()
    rows = list(csv.reader(io.StringIO(text)))
    assert rows == [["Calle Mayor", "12", "Albacete", "02001", "-1.858100", "38.994300", "02003"],
                    ["Calle los Embudos", "3", "Albacete", "02001", "-1.859000", "38.995000", "02003"],  # no locality: the municipality
                    ["Calle Portales", "1", "Valladolid", "47001", "-2.445000", "42.465000", "47186"]]
    assert stats["rows"] == 8 and stats["kilometre posts"] == 1 and stats["outside the region"] == 2
    assert stats["no number or street"] == 1 and stats["doors"] == 4 and stats["second doors of a number"] == 1 and stats["written"] == 3
    assert sorted(lons) == ["02001", "47001"] and len(lons["02001"]) == 3  # postcodes count every door


def test_address_points_read_the_converted_file_and_hold_two_municipalities_out(cache, monkeypatch):
    from hah import address_points

    ap = es.ADDRESS_POINTS
    assert ap.schema == "csv" and ap.hold_out == {"ine_mun": frozenset({"47186", "25217"})} and not ap.title_case
    assert ap.source.key == "es/cartociudad-addresses.csv.gz" and "CC BY 4.0" in ap.source.licence and "scne.es" in ap.source.licence
    path = cache / ap.source.key
    path.parent.mkdir(parents=True)
    with gzip.open(path, "wt", encoding="utf-8", newline="") as g:
        g.write("street,number,city,postcode,lon,lat,ine_mun\n" + _converted()[0])
    points, held = address_points.read_points(ap, es.BBOX)
    assert held == 1  # Valladolid's
    assert points == [("Calle Mayor", "12", "Albacete", "02001", -1.8581, 38.9943), ("Calle los Embudos", "3", "Albacete", "02001", -1.859, 38.995)]


def test_build_geocode_says_how_to_make_the_file(cache, tmp_path, monkeypatch):
    monkeypatch.delenv("HAH_NO_ADDRESS_POINTS", raising=False)
    with pytest.raises(ManualDownloadRequired, match="make_cartociudad_csv.py"):
        es.build_geocode(tmp_path)


def test_postcodes_from_cartociudad_else_geonames(cache):
    z = cache / es.GEONAMES_ES.key
    z.parent.mkdir(parents=True)
    with zipfile.ZipFile(z, "w") as f:
        f.writestr("ES.txt", "ES\t28013\tMadrid\tMadrid\tMD\tMadrid\tM\tMadrid\t28079\t40.4165\t-3.7026\t4\n"
                             "ES\t35001\tLas Palmas\tCanarias\tCN\tLas Palmas\tGC\t\t\t28.1\t-15.41\t4\n")
        f.writestr("readme.txt", "x")
    assert list(es.postcodes()) == [("28013", -3.7026, 40.4165)]  # no file yet: GeoNames, inside the box
    made = cache / es.CARTOCIUDAD_POSTCODES
    made.parent.mkdir(parents=True, exist_ok=True)
    made.write_text("POSTCODE,LON,LAT,N\n28013,-3.70712,40.41831,2400\n07001,2.64810,39.57010,900\n35001,-15.41500,28.10000,700\nbad,x,y,1\n")
    rows = list(es.postcodes())
    assert rows == [("28013", -3.70712, 40.41831), ("07001", 2.6481, 39.5701), ("35001", -15.415, 28.1)]
    assert [r[0] for r in rows if es.COUNTRY.within(r[1], r[2])] == ["28013", "07001"]  # the build drops the Canaries'


# ---- timetables ----------------------------------------------------------------------------------------
CATALOGUE_COLUMNS = ["id", "data_type", "location.country_code", "redirect.id", "status", "provider", "name",
                     "location.bounding_box.minimum_latitude", "location.bounding_box.maximum_latitude",
                     "location.bounding_box.minimum_longitude", "location.bounding_box.maximum_longitude",
                     "urls.latest", "urls.direct_download", "urls.license", "urls.authentication_type"]


def _catalogue(cache, rows):
    path = cache / "transit/feeds_v2.csv"
    path.parent.mkdir(parents=True)
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(CATALOGUE_COLUMNS)
        for fid, provider, box, kind in rows:
            s, n, we, e = box
            w.writerow([fid, kind, "ES", "", "active", provider, "", s, n, we, e, f"https://files.mobilitydatabase.org/{fid}/latest.zip",
                        "https://nap.transportes.gob.es/api/Fichero/download/1", "https://nap.transportes.gob.es/licencia-datos", "2"])


def test_feeds_are_the_publishers_then_the_catalogue_then_flixbus(cache):
    _catalogue(cache, [
        ("mdb-2770", "TUSSAM (Seville bus and tram)", (37.3, 37.5, -6.0, -5.8), "gtfs"),    # the access point's, from the mirror
        ("mdb-2653", "Renfe commuter trains (Cercanias)", (36.4, 43.7, -8.2, 3.2), "gtfs"),  # read from Renfe: not twice
        ("mdb-791", "Consorcio Regional de Transportes de Madrid", (39.6, 41.1, -4.6, -2.8), "gtfs"),
        ("mdb-2830", "FGV - Metro de Valencia", (39.1, 39.6, -0.6, -0.3), "gtfs"),           # a second copy of Metrovalencia
        ("mdb-2359", "Transports Metropolitans de Barcelona (TMB)", (41.3, 41.5, 2.0, 2.2), "gtfs"),  # inside the ATM's feed
        ("mdb-787", "Transportes interurbanos de Tenerife", (28.0, 28.6, -16.9, -16.2), "gtfs"),  # the Canaries: outside
        ("mdb-9999", "Renfe realtime", (36.4, 43.7, -8.2, 3.2), "gtfs_rt"),
    ])
    published = cache / es.EMT_MADRID_PUBLISHED.key  # as EMT publishes it: every run, and a headway for each as well
    published.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(published, "w") as z:
        z.writestr("agency.txt", "agency_id,agency_name\nEMT,Empresa Municipal de Transportes\n")
        z.writestr("stop_times.txt", "trip_id,arrival_time,departure_time,stop_id,stop_sequence\nLA0010011,06:30:00,06:30:00,4514,1\n")
        z.writestr("frequencies.txt", "trip_id,start_time,end_time,headway_secs\nLA0010011,6:00:00,6:59:59,1080\n")
    feeds = es.feeds()
    ids = [f.id for f in feeds]
    assert ids[:2] == ["renfe-cercanias", "renfe"] and ids[-3:] == ["emt-madrid", "mdb-2770", "flix-eu"] and len(ids) == len(es.PUBLISHERS) + 3
    with zipfile.ZipFile(cache / "transit/es/emt-madrid.zip") as z:  # the copy the build reads
        assert sorted(z.namelist()) == ["agency.txt", "stop_times.txt"] and b"LA0010011,06:30:00" in z.read("stop_times.txt")
    published.unlink()
    assert [f.id for f in es.feeds()] == ids  # made once: the copy is enough the next time
    assert len(set(ids)) == len(ids)
    by_id = {f.id: f for f in feeds}
    assert by_id["renfe"].source.url == "https://ssl.renfe.com/gtransit/Fichero_AV_LD/google_transit.zip"
    assert by_id["renfe"].source.licence.startswith("CC BY 4.0") and by_id["renfe"].source.key == "transit/es/renfe.zip"
    assert by_id["mdb-2770"].source.url == "https://files.mobilitydatabase.org/mdb-2770/latest.zip"  # no key needed there
    assert by_id["mdb-2770"].source.key == "transit/es/mdb-2770.zip"
    assert by_id["flix-eu"].coach and by_id["flix-eu"].source.url == "https://gtfs.gis.flix.tech/gtfs_generic_eu.zip"
    assert not any(f.coach for f in feeds[:-1]) and all(f.timezone is None for f in feeds)
    for must in ("crtm-interurbanos", "crtm-metro", "emt-madrid", "fgc", "emt-valencia", "metrovalencia", "gva-interbus", "bizkaibus",
                 "metro-bilbao", "emt-malaga", "tib-mallorca", "vitrasa-vigo"):
        assert must in by_id, must
    assert all(f.source.key.startswith("transit/es/") for f in feeds[:-1])
    assert not set(es.CATALOGUE_DUPLICATES) & set(es.CATALOGUE_SECOND_COPIES) and "mdb-2826" not in es.CATALONIA_IN_ATM
    assert by_id["emt-madrid"].source.key == "transit/es/emt-madrid.zip" and "8443/gtfs/transitemt.zip" in by_id["emt-madrid"].source.url
    assert es.COUNTRY.feeds is es.feeds


def test_build_manifest(tmp_path):
    (tmp_path / "roads").mkdir()
    (tmp_path / "basemap").mkdir()
    (tmp_path / "zones-meta.json").write_text(json.dumps(zones_es.meta(34400)))
    (tmp_path / "roads/roads-meta.json").write_text(json.dumps({
        "walk": {"z": 12, "maxSpeedMs": 1.34}, "cycle": {"z": 11, "maxSpeedMs": 4.4}, "drive": {"z": 10, "maxSpeedMs": 34.7}}))
    (tmp_path / "basemap/basemap-meta.json").write_text(json.dumps(
        {"file": "basemap/es.pmtiles", "glyphs": "basemap/fonts/{fontstack}/{range}.pbf", "sprite": "basemap/sprites/v4", "maxzoom": 12}))
    m = es.build_manifest(tmp_path)
    jsonschema.validate(m, manifest_mod.SCHEMA)
    assert (m["id"], m["name"], m["units"], m["locale"]) == ("es", "Spain", "metric", "en-GB")
    assert m["bbox"] == es.BBOX and m["area"][0] == m["area"][-1] == es.AREA[0]
    assert m["geocode"]["postcode"] == "pattern" and m["geocode"]["countryNames"] == ["Spain", "España", "Espana", "ES"]
    assert m["geocode"]["postcodeFormat"] == {"pattern": r"\d{5}", "shard": 2, "position": "before-town", "label": "Postcode"}
    assert m["geocode"]["language"] == "es"
    assert m["portals"] == ["fotocasa"] and "homeLinks" not in m and m["listings"]["source"] == "fotocasa"
    assert m["modes"]["train"]["label"] == "Train, metro & tram"
    assert [i["id"] for i in m["zones"]["indicators"]] == ["overall", "income", "education", "employment"]
    texts = " ".join(a["text"] for a in m["attribution"])
    for word in ("INE", "doesn't endorse", "CartoCiudad", "scne.es", "Renfe", "FlixBus", "OpenStreetMap", "GeoNames"):
        assert word in texts, word
