"""The Portugal adapter. No network and no GDAL: every source is stubbed (CI has neither)."""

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
from hah.find import group_streets, street_group_key
from hah.regions import pt
from hah.regions.country import PostcodeFormat
from hah.roads.profiles import DRIVE_DEFAULTS_KMH, IMPLIED_KMH
from hah.sources import ManualDownloadRequired
from hah.zones import build as zones_build
from hah.zones import pt as zones_pt
from hah.zones.acs import HARDSHIP_LEVELS
from hah.zones.canonical import CANONICAL

spec = importlib.util.spec_from_file_location("make_pt_addresses_csv", Path(__file__).parents[1] / "scripts/make_pt_addresses_csv.py")
converter = importlib.util.module_from_spec(spec)
spec.loader.exec_module(converter)


@pytest.fixture
def cache(tmp_path, monkeypatch):
    c = tmp_path / "cache"
    monkeypatch.setenv("HAH_CACHE", str(c))
    return c


def test_region_config():
    r = pt.REGION
    assert (r["id"], r["name"], r["units"]) == ("pt", "Portugal", "metric")
    assert r["bbox"] == pt.BBOX == [-9.86, 36.66, -5.88, 42.46] and r["area"] == pt.AREA and len(pt.AREA) == 40
    inside = pt.COUNTRY.within
    for name, (lon, lat) in {"Lisboa, Rossio": (-9.1394, 38.7139), "Porto, Aliados": (-8.611, 41.148), "Coimbra": (-8.426, 40.207),
                             "Óbidos": (-9.157, 39.361), "Cabo da Roca": (-9.50, 38.78), "Berlenga": (-9.507, 39.415),
                             "Sagres": (-8.94, 37.0), "Vila Real de Santo António": (-7.415, 37.195), "Bragança": (-6.757, 41.806),
                             "Melgaço": (-8.26, 42.11), "Faro": (-7.93, 37.02), "Vigo": (-8.72, 42.24), "Badajoz": (-6.97, 38.88)}.items():
        assert inside(lon, lat), name
    for name, (lon, lat) in {"Funchal": (-16.91, 32.65), "Ponta Delgada": (-25.67, 37.74), "Madrid": (-3.70, 40.42),
                             "Sevilla": (-5.99, 37.39), "Salamanca": (-5.66, 40.96), "Santiago de Compostela": (-8.54, 42.88)}.items():
        assert not inside(lon, lat), name
    c = pt.COUNTRY
    assert (c.profile, c.locale, c.timezone, c.holidays, c.basemap_max_zoom, c.language) == ("pt", "en-GB", "Europe/Lisbon", "PT", 13, "pt")
    assert c.admin_levels == (6, 7, 8) and c.show_level == 7 and c.home == "Portugal"
    assert c.country_names == ("Portugal", "PT")
    assert isinstance(c.postcode, PostcodeFormat)
    assert c.postcode.manifest() == {"pattern": r"\d{4}(?:[-\s]?\d{3})?", "shard": 4, "position": "before-town", "label": "Código postal",
                                     "areaLabel": "Postcode area", "areas": [4]}
    assert c.portals == ["imovirtual"] and c.home_links == []
    assert c.listings == {"url": "https://listings.homearea.info", "channels": ["rent", "buy"], "source": "casasapo"}
    assert c.osm[0].url == "https://download.geofabrik.de/europe/portugal-latest.osm.pbf"
    assert c.basemap_outline == ("PRT", (-9.6, 36.9, -6.1, 42.2))


def test_module_exposes_the_build_steps():
    from hah.cli import STEPS

    for step in STEPS:
        assert callable(getattr(pt, f"build_{step}")), step


def test_portuguese_speed_limits():
    d = DRIVE_DEFAULTS_KMH["pt"]
    assert (d["motorway"], d["trunk"], d["primary"], d["residential"]) == (120, 100, 80, 40)
    assert IMPLIED_KMH["pt"]["pt:urban"] == 50 and IMPLIED_KMH["pt"]["pt:rural"] == 90 and IMPLIED_KMH["pt"]["pt:motorway"] == 120


# ---- the neighbourhood measure -------------------------------------------------------------------
def _answer(code, rows):
    return {"IndicadorCod": code, "Dados": {"2021": rows}}


def _row(geo, name, value):
    return {"geocod": geo, "geodsg": name, "valor": None if value is None else str(value)}


#: parish -> (unemployment %, degree %, lower secondary %, overcrowded households, households, income or None)
PARISHES = {
    "110658": ("Belém", 5.7, 57.0, 86.0, 400, 4000, 24743),     # well off
    "110621": ("Marvila", 13.7, 14.9, 55.7, 900, 4800, 12404),   # the most hardship
    "110656": ("Arroios", 8.0, 46.5, 80.9, 700, 4500, 12422),
    "110601": ("Ajuda", 9.0, 30.0, 70.0, 500, 4000, None),       # no income of its own: Lisboa's
    "310101": ("Funchal (Sé)", 7.0, 30.0, 70.0, 100, 1000, 14000),  # Madeira: outside the region
}


def _cache_answers(cache):
    d = cache / "pt/ine"
    d.mkdir(parents=True)
    muni = [_row("1106", "Lisboa", 0)]
    cols = {"0012328": 0, "0012316": 1, "0012315": 2, "0012480": 3, "0012470": 4}
    for code, i in cols.items():
        rows = [_row("PT", "Portugal", 1), *muni] + [_row(c, v[0], v[1 + i]) for c, v in PARISHES.items()]
        (d / f"{code}-2021.json").write_text(json.dumps(_answer(code, rows)))
    income = [_row("1A01106", "Lisboa", 15000)] + [_row("1A0" + c, v[0], v[6] if v[6] else None) for c, v in PARISHES.items()]
    (d / "0012749-2024.json").write_text(json.dumps(_answer("0012749", income)))


def test_indicators_are_canonical_and_plainly_worded():
    ids = [i.id for i in zones_pt.INDICATORS]
    assert ids == ["overall", "income", "education", "employment", "housing"] and all(i in CANONICAL for i in ids)
    for ind in zones_pt.INDICATORS:
        assert "INE" in ind.help and ind.caution is None
    assert "not an official index" in zones_pt.INDICATORS[0].help and "Lisbon has 24" in zones_pt.INDICATORS[0].help


def test_parse_series_reads_parishes_and_municipalities_of_both_code_shapes():
    parish, mun, pn, mn = zones_pt.parse_series([_row("110656", "Arroios", "8.03"), _row("1106", "Lisboa", 7), _row("1A0110656", "Arroios", 12422),
                                                 _row("1A01106", "Lisboa", 15000), _row("11", "Norte", 1), _row("1A0110601", "Ajuda", None)])
    assert parish == {"110656": 12422.0} and mun == {"1106": 15000.0}
    assert pn == {"110656": "Arroios", "110601": "Ajuda"} and mn == {"1106": "Lisboa"}


def test_figures_fill_income_from_the_municipality_and_leave_the_islands_out(cache, monkeypatch):
    _cache_answers(cache)
    monkeypatch.setattr(zones_pt.requests, "get", lambda *a, **k: pytest.fail("nothing should be downloaded"))
    values, names = zones_pt.figures()
    assert set(names) == {"110658", "110621", "110656", "110601"} and names["110656"] == "Arroios, Lisboa"
    assert values["median_income"]["110601"] == 15000.0 and values["median_income"]["110658"] == 24743.0
    assert values["overcrowding"]["110621"] == pytest.approx(100 * 900 / 4800)
    ranked = zones_pt.ranked(values)
    assert ranked["overall"]["110658"] == 8 and ranked["overall"]["110621"] == 1  # four parishes: tenths 1, 3, 6, 8
    assert ranked["housing"]["110658"] == 8 and ranked["employment"]["110621"] == 1


def test_ine_is_asked_once_and_a_refusal_is_not_kept(cache):
    calls = []

    class R:
        def __init__(self, status, body=None):
            self.status_code, self._body = status, body

        def json(self):
            return self._body

    answers = iter([R(503), R(200, [_answer("0012328", [_row("110656", "Arroios", 8)])])])
    rows = zones_pt.ine_series("0012328", get=lambda u: (calls.append(u), next(answers))[1], pause=0)
    assert rows == [_row("110656", "Arroios", 8)] and len(calls) == 2
    assert "varcd=0012328&Dim1=S7A2021&Dim3=T&lang=PT" in calls[0]
    assert zones_pt.ine_series("0012328", get=lambda u: pytest.fail("cached"), pause=0) == rows


def test_build_zones_from_cached_answers(cache, tmp_path, monkeypatch):
    _cache_answers(cache)
    feats = [{"type": "Feature", "properties": {"DTMNFR21": c, "people": 1000},
              "geometry": {"type": "Polygon", "coordinates": [[[-9.2, 38.7], [-9.1, 38.7], [-9.1, 38.8], [-9.2, 38.7]]]}}
             for c in ("110658", "110621", "110656", "110601")]
    monkeypatch.setattr(zones_pt, "parish_features", lambda: iter(feats))
    written = []

    def fake_pmtiles(features, out):
        f = list(features)
        written.extend(f)
        return Counter(x["properties"]["nat"] for x in f)

    monkeypatch.setattr(zones_build, "write_pmtiles", fake_pmtiles)
    meta = pt.build_zones(tmp_path)
    by = {f["properties"]["c"]: f["properties"] for f in written}
    assert by["110621"]["n"] == "Marvila, Lisboa" and by["110621"]["overall"] == 1 and by["110658"]["overall"] == 8
    assert set(by["110658"]) == {"c", "n", "nat", "overall", "income", "education", "employment", "housing"}
    assert meta["nations"] == {"pt": {"name": "mainland Portugal", "zones": 4}}
    assert meta["indicators"][0]["words"]["levels"] == HARDSHIP_LEVELS


# ---- addresses -------------------------------------------------------------------------------------
def test_street_names_from_the_register():
    s = converter.street_name
    assert s("R FLORES") == "Rua Flores"
    assert s("AV VISC DE VALMOR") == "Avenida Visconde de Valmor"
    assert s("R S PEDRO") == "Rua São Pedro"
    assert s("BR S JOÃO DO DESERTO") == "Bairro São João do Deserto"
    assert s("EN 228") == "Estrada Nacional 228"
    assert s("R D ANTÓNIO CASTRO MEIRELES") == "Rua D. António Castro Meireles"
    assert s("AV DR MIGUEL BOMBARDA") == "Avenida Doutor Miguel Bombarda"
    assert s("R 25 DE ABRIL") == "Rua 25 de Abril"
    assert s("CRC URBANA D LUIS I") == "Circular Urbana D. Luis I"
    assert s("TV D'EL-REI") == "Travessa d'El-Rei"
    assert s("R S") == "Rua S"  # a title is never the last word
    assert s("R S MARIA") == "Rua Santa Maria" and s("LG S CRUZ") == "Largo Santa Cruz" and s("R S TOMA") == "Rua São Toma"
    assert s("R BRIG CORREIA CARDOSO") == "Rua Brigadeiro Correia Cardoso"
    assert converter.title_pt("VILA NOVA DE GAIA") == "Vila Nova de Gaia"
    assert [converter.city_name(c) for c in ("FORNOS VFR", "VEIROS ETZ", "FIGUEIRA DA FOZ", "LISBOA", "PONTE DE SOR")] == \
        ["Fornos", "Veiros", "Figueira da Foz", "Lisboa", "Ponte de Sor"]
    assert [converter.number_of(x) for x in ("20", "1a", "", "SN", " 2 C")] == ["20", "1A", "", "", "2C"]


def test_the_converter_keeps_one_door_per_number_and_the_mainland_only():
    def f(i, number, street, city, code, unit="", region="PTCONT"):
        return json.dumps({"type": "Feature", "properties": {"number": number, "street": street, "unit": unit, "city": city, "postcode": code,
                                                             "id": f"pt.ine.add.{region}.{i}"}, "geometry": {"type": "Point", "coordinates": [-9.1, 38.7]}})

    lines = [f(1, "19", "R GERVASIO LOBATO", "LISBOA", "1350-151", "2 DTO"), f(2, "19", "R GERVASIO LOBATO", "LISBOA", "1350-151", "3 ESQ"),
             f(3, "", "R CIDADE", "LISBOA", "1800-131"), f(4, "123", "R VELHA AJUDA", "FUNCHAL", "9000-749", region="MAD"),
             f(5, "8", "R DR MÁRIO LIMA", "ANGRA DO HEROÍSMO", "9700-069", region="AC26"), f(6, "1", "R CASAL", "ARNEIRO DAS MILHARIÇAS", "2000-430")]
    out = io.StringIO()
    stats = Counter()
    converter.convert(lines, csv.writer(out), stats)
    rows = list(csv.reader(io.StringIO(out.getvalue())))
    assert rows == [["Rua Gervasio Lobato", "19", "Lisboa", "1350-151", "-9.100000", "38.700000", "1350"],
                    ["Rua Casal", "1", "Arneiro das Milhariças", "2000-430", "-9.100000", "38.700000", "2000"]]
    assert (stats["islands"], stats["no number or street"], stats["more dwellings at a door"]) == (2, 1, 1)


def test_addresses_and_postcodes_read_the_converted_file(cache, monkeypatch):
    with pytest.raises(ManualDownloadRequired):
        list(pt.postcodes())
    path = cache / pt.INE_ADDRESSES.key
    path.parent.mkdir(parents=True)
    with gzip.open(path, "wt", encoding="utf-8", newline="") as g:
        w = csv.writer(g)
        w.writerow(["street", "number", "city", "postcode", "lon", "lat", "cp4"])
        w.writerow(["Rua Augusta", "100", "Lisboa", "1100-053", "-9.1366", "38.7107", "1100"])
        w.writerow(["Avenida Sá da Bandeira", "1", "Coimbra", "3000-351", "-8.42", "40.21", "3000"])  # held out
        w.writerow(["Rua Direita", "5", "Estremoz", "7100-001", "-7.59", "38.84", "7100"])  # held out
    from hah import address_points

    points, held = address_points.read_points(pt.ADDRESS_POINTS, pt.BBOX)
    assert points == [("Rua Augusta", "100", "Lisboa", "1100-053", -9.1366, 38.7107)] and held == 2
    assert sorted(c for c, _, _ in pt.postcodes()) == ["1100-053", "3000-351", "7100-001"]


def test_build_geocode_says_how_to_make_the_file(cache, tmp_path, monkeypatch):
    monkeypatch.delenv("HAH_NO_ADDRESS_POINTS", raising=False)
    with pytest.raises(ManualDownloadRequired, match="make_pt_addresses_csv"):
        pt.build_geocode(tmp_path)


def test_streets_from_the_register_and_osm_are_one_with_osms_name():
    k = street_group_key
    for a, b in [("Rua Flores", "Rua das Flores"), ("Rua São Pedro", "Rua de São Pedro"),
                 ("Avenida Doutor Miguel Bombarda", "Avenida Dr. Miguel Bombarda"),
                 ("Rua D. António Castro Meireles", "Rua Dom António Castro Meireles"),
                 ("Rua Doutor António José de Almeida", "Rua António José de Almeida"), ("Rua Santa Maria", "Rua de Santa Maria")]:
        assert k(a, "pt") == k(b, "pt"), (a, b)
    assert k("Rua Flores") != k("Rua das Flores")  # only for Portuguese
    points = [("Rua Flores", "12", "Porto", "4050-262", -8.6125, 41.1430)]
    osm = [("Rua das Flores", "14", "Porto", "", -8.6124, 41.1432)]
    rows = group_streets(osm, [], points=points, language="pt")
    assert len(rows) == 1 and rows[0][0] == "Rua das Flores" and [n[0] for n in rows[0][2]] == ["12", "14"]
    assert len(group_streets(osm, [], points=points)) == 2


# ---- timetables ------------------------------------------------------------------------------------
CATALOGUE_COLUMNS = ["id", "data_type", "location.country_code", "redirect.id", "status", "provider", "name",
                     "location.bounding_box.minimum_latitude", "location.bounding_box.maximum_latitude",
                     "location.bounding_box.minimum_longitude", "location.bounding_box.maximum_longitude",
                     "urls.latest", "urls.direct_download", "urls.license", "urls.authentication_type"]


def test_feeds_are_the_publishers_then_the_catalogue_then_flixbus(cache, monkeypatch):
    path = cache / "transit/feeds_v2.csv"
    path.parent.mkdir(parents=True)
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(CATALOGUE_COLUMNS)
        for fid, provider, (s, n, we, e) in [("mdb-2929", "Carris", (38.66, 38.8, -9.25, -9.09)),
                                              ("mdb-2057", "CP - Comboios de Portugal", (37.0, 42.0, -9.4, -6.9)),  # read from CP
                                              ("mdb-3412", "Transportes Metropolitanos de Lisboa", (37.0, 39.0, -9.5, -8.5)),  # combined: twice
                                              ("mdb-3104", "Horários do Funchal", (32.6, 32.8, -17.0, -16.8))]:  # Madeira
            w.writerow([fid, "gtfs", "PT", "", "active", provider, "", s, n, we, e, f"https://files.mobilitydatabase.org/{fid}/latest.zip",
                        "", "", "0"])
    monkeypatch.setattr(pt, "stcp_url", lambda get=None: "https://example.org/stcp.zip")
    monkeypatch.setattr(pt, "metro_porto_url", lambda get=None: "https://example.org/metro.zip")
    feeds = pt.feeds()
    ids = [f.id for f in feeds]
    assert ids == ["cp", "metro-lisboa", "metro-porto", "stcp", "carris-metropolitana", "fertagus", "mdb-2929", "flix-eu"]
    by = {f.id: f for f in feeds}
    assert by["stcp"].same_weekday and not by["metro-lisboa"].same_weekday and by["flix-eu"].coach
    assert by["cp"].source.url == "https://publico.cp.pt/gtfs/gtfs.zip" and by["cp"].source.key == "transit/pt/cp.zip"
    assert pt.COUNTRY.feeds is pt.feeds


def test_stcp_and_metro_do_porto_are_found_where_they_move():
    class R:
        def __init__(self, body=None, text=""):
            self._body, self.text = body, text

        def json(self):
            return self._body

    ckan = {"result": {"results": [
        {"title": "Horários, paragens e rotas da Metro do Porto", "resources": [{"url": "https://x/metro.zip", "last_modified": "2026-12-01"}]},
        {"title": pt.STCP_DATASET, "resources": [{"url": "https://x/old.zip", "last_modified": "2026-09-04T11:10:20"},
                                                 {"url": "https://x/new.zip", "last_modified": "2026-11-16T16:47:12"},
                                                 {"url": "https://x/page.html", "last_modified": "2026-12-01"}]}]}}
    assert pt.stcp_url(get=lambda u: R(ckan)) == "https://x/new.zip"
    assert pt.stcp_url(get=lambda u: (_ for _ in ()).throw(OSError("down"))) == pt.STCP_LATEST
    page = '<a href="/metrodoporto/uploads/document/file/812/horarios.pdf"></a><a href="/metrodoporto/uploads/document/file/901/google_transit.zip">'
    assert pt.metro_porto_url(get=lambda u: R(text=page)) == "https://www.metrodoporto.pt/metrodoporto/uploads/document/file/901/google_transit.zip"
    assert pt.metro_porto_url(get=lambda u: R(text="nothing")) == pt.METRO_PORTO_LATEST


def test_build_manifest(tmp_path):
    (tmp_path / "roads").mkdir()
    (tmp_path / "basemap").mkdir()
    (tmp_path / "zones-meta.json").write_text(json.dumps(zones_pt.meta(2874)))
    (tmp_path / "roads/roads-meta.json").write_text(json.dumps({
        "walk": {"z": 12, "maxSpeedMs": 1.34}, "cycle": {"z": 11, "maxSpeedMs": 4.4}, "drive": {"z": 10, "maxSpeedMs": 33.4}}))
    (tmp_path / "basemap/basemap-meta.json").write_text(json.dumps(
        {"file": "basemap/pt.pmtiles", "glyphs": "basemap/fonts/{fontstack}/{range}.pbf", "sprite": "basemap/sprites/v4", "maxzoom": 13}))
    m = pt.build_manifest(tmp_path)
    jsonschema.validate(m, manifest_mod.SCHEMA)
    assert (m["id"], m["name"], m["units"], m["locale"]) == ("pt", "Portugal", "metric", "en-GB")
    assert m["geocode"]["postcode"] == "pattern" and m["geocode"]["language"] == "pt" and m["geocode"]["countryNames"] == ["Portugal", "PT"]
    assert m["portals"] == ["imovirtual"] and "homeLinks" not in m and m["listings"]["source"] == "casasapo"
    assert [i["id"] for i in m["zones"]["indicators"]] == ["overall", "income", "education", "employment", "housing"]
    texts = " ".join(a["text"] for a in m["attribution"])
    for word in ("INE", "doesn't endorse", "BGRI", "OpenAddresses", "CP", "Metro do Porto", "FlixBus", "OpenStreetMap"):
        assert word in texts, word
