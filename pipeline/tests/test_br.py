"""The Brazil adapter. No network and no GDAL: every source is stubbed (CI has neither)."""

import csv
import gzip
import importlib.util
import io
import json
import re
from collections import Counter
from pathlib import Path

import jsonschema
import pytest
from hah import manifest as manifest_mod
from hah.regions import br
from hah.regions.country import PostcodeFormat
from hah.roads.profiles import DRIVE_DEFAULTS_KMH, IMPLIED_KMH
from hah.zones import br as zones_br
from hah.zones import build as zones_build
from hah.zones.index import HARDSHIP_LEVELS
from shapely.geometry import box, mapping

spec = importlib.util.spec_from_file_location("make_br_addresses_csv", Path(__file__).parents[1] / "scripts/make_br_addresses_csv.py")
converter = importlib.util.module_from_spec(spec)
spec.loader.exec_module(converter)


@pytest.fixture
def cache(tmp_path, monkeypatch):
    c = tmp_path / "cache"
    monkeypatch.setenv("HAH_CACHE", str(c))
    monkeypatch.delenv("HAH_NO_ADDRESS_POINTS", raising=False)
    return c


def test_region_config():
    r = br.REGION
    assert (r["id"], r["name"], r["units"]) == ("br", "Brazil", "metric")
    assert r["bbox"] == br.BBOX and r["area"] == br.AREA
    inside = br.COUNTRY.within
    for name, (lon, lat) in {"São Paulo": (-46.633, -23.55), "Rio de Janeiro": (-43.173, -22.907), "Brasília": (-47.88, -15.79),
                             "Manaus": (-60.02, -3.12), "Belém": (-48.49, -1.46), "Fortaleza": (-38.54, -3.73), "Recife": (-34.88, -8.05),
                             "João Pessoa": (-34.86, -7.12), "Porto Alegre": (-51.23, -30.03), "Chuí": (-53.46, -33.69),
                             "Oiapoque": (-51.83, 3.84), "Rio Branco": (-67.81, -9.97), "Foz do Iguaçu": (-54.59, -25.52),
                             "Florianópolis": (-48.55, -27.6), "Paraty": (-44.713, -23.218)}.items():
        assert inside(lon, lat), name
    for name, (lon, lat) in {"Buenos Aires": (-58.38, -34.6), "Montevideo": (-56.16, -34.9), "Asunción": (-57.58, -25.26),
                             "La Paz": (-68.15, -16.5), "Lima": (-77.04, -12.05), "Caracas": (-66.9, 10.5), "Cayenne": (-52.33, 4.93),
                             "Fernando de Noronha": (-32.42, -3.85)}.items():
        assert not inside(lon, lat), name
    c = br.COUNTRY
    assert (c.profile, c.locale, c.timezone, c.holidays, c.language) == ("br", "en-GB", None, "BR", "pt")
    assert c.admin_levels == (2, 4, 8) and c.show_level == 4 and c.home == "Brasil"
    assert {"Brasil", "Brazil"} <= set(c.country_names)
    assert isinstance(c.postcode, PostcodeFormat)
    pattern = re.compile(f"^(?:{c.postcode.pattern})$")
    for code in ("01310-100", "01310100", "01.310-100", "01310 100", "01310"):
        assert pattern.match(code), code
    for code in ("1310-100", "0131-0100", "123"):
        assert not pattern.match(code), code
    assert c.postcode.manifest()["areas"] == [5] and c.postcode.position == "end" and c.postcode.label == "CEP"
    assert c.osm[0].url == "https://download.geofabrik.de/south-america/brazil-latest.osm.pbf"
    assert c.basemap_outline == ("BRA", (-74.2, -34.0, -34.5, 5.5)) and c.basemap_bands == (12, 13)
    assert c.listings["source"] == "quintoandar" and c.listings["channels"] == ["rent", "buy"]
    assert c.portals == [] and [h["shape"] for h in c.home_links] == ["box", "box", "box"]
    assert c.home_links[0]["url"] == "https://www.zapimoveis.com.br/aluguel/?transacao=aluguel&viewport={east},{north}%7C{west},{south}"
    assert "/venda/?transacao=venda" in c.home_links[1]["url"]


def test_module_exposes_the_build_steps():
    from hah.cli import STEPS

    for step in STEPS:
        assert callable(getattr(br, f"build_{step}")), step


def test_brazilian_speed_limits():
    d = DRIVE_DEFAULTS_KMH["br"]
    assert (d["motorway"], d["trunk"], d["primary"], d["residential"]) == (110, 100, 70, 30)
    assert IMPLIED_KMH["br"]["br:urban"] == 60 and IMPLIED_KMH["br"]["br:rural"] == 100


# ---- the index ---------------------------------------------------------------------------------
def test_parse_table_reads_counts_and_suppressed_cells():
    text = '"setor";"V00111";"V00309";"V00495"\n"355030801000001";"120";"X";""\n"355030801000002";".";"8";"3"\n'
    got = zones_br.parse_table(io.StringIO(text), {"water": "V00111", "s0": "V00309", "no_bath": "V00495"})
    assert got["355030801000001"] == {"water": 120.0, "s0": 1.0}  # X: one or two, read as 1
    assert got["355030801000002"] == {"s0": 8.0, "no_bath": 3.0}
    assert zones_br.count("2453.03") == 2453.03 and zones_br.count("2,8") == 2.8 and zones_br.count(".") is None


def _homes(n: float, *, water: float, sewer: float, rubbish: float, bath: float) -> dict:
    """Counts for ``n`` homes with these shares served."""
    return {"water": n * water, "s0": n * sewer, "s3": n * (1 - sewer), "r0": n * rubbish, "r2": n * (1 - rubbish),
            "bath": n * bath, "no_bath": n * (1 - bath)}


def test_measures_from_summed_counts():
    a = {"heads": 100, "income_sum": 100 * 2000, "literate": 180, "illiterate": 20, **_homes(100, water=1, sewer=0.5, rubbish=1, bath=1)}
    b = {"heads": 300, "income_sum": 300 * 6000, "literate": 600, "illiterate": 0, **_homes(300, water=1, sewer=1, rubbish=1, bath=1)}
    m = zones_br.measures(zones_br.summed([a, b]))
    assert m["income"] == pytest.approx(5000)  # weighted by heads
    assert m["illiterate"] == pytest.approx(20 / 800)
    assert m["no_sewer"] == pytest.approx(50 / 400) and m["no_water"] == 0 and m["no_rubbish"] == 0 and m["no_bath"] == 0
    # too few homes or readers for a share: left out
    assert zones_br.measures({"heads": 12, "income_sum": 12000, "literate": 10, "illiterate": 1}) == {"income": 1000.0}


def test_ranked_puts_the_least_hardship_top():
    rich = {"income": 9000, "illiterate": 0.0, "no_water": 0, "no_sewer": 0, "no_rubbish": 0, "no_bath": 0}
    poor = {"income": 900, "illiterate": 0.2, "no_water": 0.4, "no_sewer": 0.9, "no_rubbish": 0.5, "no_bath": 0.1}
    mid = {"income": 2500, "illiterate": 0.05, "no_water": 0.05, "no_sewer": 0.3, "no_rubbish": 0.02, "no_bath": 0.01}
    r = zones_br.ranked({"35a": rich, "35b": poor, "35c": mid})
    assert set(r) == {"overall", "income", "education", "housing"}
    assert r["overall"]["35a"] > r["overall"]["35c"] > r["overall"]["35b"]
    assert r["income"]["35a"] > r["income"]["35b"] and r["housing"]["35b"] == 1


def test_each_state_is_ranked_on_its_own():
    # São Paulo's poorest zone is better off than Maranhão's best, yet each is the bottom or top of its own state
    sp = {f"35{i}": {"income": 3000 + 100 * i, "illiterate": 0.02} for i in range(10)}
    ma = {f"21{i}": {"income": 800 + 100 * i, "illiterate": 0.2} for i in range(10)}
    r = zones_br.ranked({**sp, **ma})["overall"]
    assert r["350"] == 1 and r["359"] == 10 and r["210"] == 1 and r["219"] == 10


def test_indicators_are_hardship_words_and_name_no_protected_ingredient():
    ids = [i.id for i in zones_br.INDICATORS]
    assert ids == ["overall", "income", "education", "housing"]
    overall = zones_br.INDICATORS[0]
    assert overall.levels == tuple(HARDSHIP_LEVELS) and overall.caution is None
    text = " ".join(i.help + i.source for i in zones_br.INDICATORS).lower()
    for word in ("race", "colour", "cor ou raça", "indígena", "sex", "elderly", "family"):
        assert word not in text, word


def _sector(code, mun, x, y, people, *, fcu="", situ="Urbana", bairro="Centro", mun_name="São Paulo"):
    return {"type": "Feature", "geometry": mapping(box(x, y, x + 1, y + 1)),
            "properties": {"CD_SETOR": code, "CD_MUN": mun, "NM_MUN": mun_name, "SITUACAO": situ, "NM_BAIRRO": bairro,
                           "CD_FCU": fcu, "NM_FCU": "Paraisópolis" if fcu else "", "v0001": people}}


def test_merge_groups_small_sectors_with_neighbours_but_not_across_a_favela_or_a_municipality():
    from shapely.geometry import shape

    feats = [
        _sector("1", "A", 0, 0, 300), _sector("2", "A", 1, 0, 400), _sector("3", "A", 2, 0, 500),  # a row of three small ones
        _sector("4", "A", 3, 0, 200, fcu="F1"),  # a favela beside them: stays its own
        _sector("5", "B", 4, 0, 900),  # another municipality beside the favela
        _sector("6", "A", 0, 1, 0),  # no one lives there
        _sector("7", "A", 1, 1, 1500),  # big enough alone
    ]
    sectors = [{"code": f["properties"]["CD_SETOR"], "mun": f["properties"]["CD_MUN"], "kind": zones_br.sector_kind(f["properties"]),
                "people": f["properties"]["v0001"]} for f in feats]
    groups = zones_br.merge_groups(sectors, [shape(f["geometry"]) for f in feats])
    by = sorted(sorted(sectors[i]["code"] for i in g) for g in groups)
    assert ["4"] in by and ["5"] in by and ["6"] in by
    # 1, 2 and 3 end in groups of at least 1,000 people with their neighbours (7 is a neighbour of 1 and 2)
    merged = [g for g in by if "1" in g or "2" in g or "3" in g]
    people = {s["code"]: s["people"] for s in sectors}
    assert all(sum(people[c] for c in g) >= 1000 or "7" in g for g in merged)
    assert not any(("4" in g or "5" in g or "6" in g) and len(g) > 1 for g in by)


def test_zone_names():
    assert zones_br.zone_name({"NM_MUN": "São Paulo", "NM_BAIRRO": "Consolação"}) == "Consolação, São Paulo"
    assert zones_br.zone_name({"NM_MUN": "São Paulo", "NM_FCU": "Paraisópolis", "NM_BAIRRO": "Vila Andrade"}) == "Paraisópolis, São Paulo"
    assert zones_br.zone_name({"NM_MUN": "Paraty", "NM_BAIRRO": ".", "NM_DIST": "Paraty"}) == "Paraty"
    assert zones_br.zone_name({"NM_MUN": "Paraty", "NM_DIST": "Tarituba"}) == "Tarituba, Paraty"


def test_build_zones_merges_and_ranks(cache, tmp_path, monkeypatch):
    feats = [_sector(f"35503080100000{i}", "3550308", i, 0, 400 + i * 50, bairro=f"B{i}") for i in range(8)]
    counts = {f["properties"]["CD_SETOR"]: {"heads": 100, "income_sum": 100 * (1000 + 900 * i), "literate": 300, "illiterate": 30 - 3 * i,
                                             **_homes(100, water=1, sewer=0.1 * i + 0.2, rubbish=1, bath=1)}
              for i, f in enumerate(feats)}
    monkeypatch.setattr(zones_br, "counts", lambda: counts)
    monkeypatch.setattr(zones_br, "fetch", lambda src, **kw: tmp_path / "x.gpkg")
    monkeypatch.setattr(zones_br, "geojson_features", lambda *a, **kw: iter(feats))
    written = []

    def fake_pmtiles(features, out):
        f = list(features)
        written.extend(f)
        return Counter(x["properties"]["nat"] for x in f)

    monkeypatch.setattr(zones_build, "write_pmtiles", fake_pmtiles)
    meta = zones_br.build_zones(tmp_path, states=["SP"])
    assert 2 <= len(written) <= 4  # eight sectors of 400 to 750 people, merged in twos and threes
    props = written[0]["properties"]
    assert set(props) == {"c", "n", "nat", "overall", "income", "education", "housing"}
    assert props["n"].endswith(", São Paulo")
    assert meta["nations"] == {"br": {"name": "Brazil", "zones": len(written)}}
    assert [i["id"] for i in meta["indicators"]] == ["overall", "income", "education", "housing"]


# ---- addresses -------------------------------------------------------------------------------------
def test_street_names_numbers_and_ceps_from_cnefe():
    s = converter.street_name
    assert s("RUA", "DOUTOR", "JOAO DE BARROS") == "Rua Doutor Joao de Barros"
    assert s("AVENIDA", "", "PAULISTA") == "Avenida Paulista"
    assert s("RUA", "", "XV DE NOVEMBRO") == "Rua XV de Novembro"
    assert s("EDF", "", "SQS 308") == "Sqs 308"
    assert s("RUA", "", "SEM NOME") == "" and s("RUA", "", "") == ""
    n = converter.number_of
    assert n("123", "") == "123" and n("0", "SN") == "" and n("45", "A") == "45A" and n("007", "") == "7" and n("12", "KM") == "12"
    assert converter.postcode("01310100") == "01310-100" and converter.postcode("123") == ""


CNEFE_HEAD = ("COD_UNICO_ENDERECO;COD_UF;COD_MUNICIPIO;COD_DISTRITO;COD_SUBDISTRITO;COD_SETOR;NUM_QUADRA;NUM_FACE;CEP;DSC_LOCALIDADE;"
              "NOM_TIPO_SEGLOGR;NOM_TITULO_SEGLOGR;NOM_SEGLOGR;NUM_ENDERECO;DSC_MODIFICADOR;NOM_COMP_ELEM1;VAL_COMP_ELEM1;LATITUDE;"
              "LONGITUDE;NV_GEO_COORD;COD_ESPECIE")


def test_the_converter_keeps_one_row_per_door():
    rows = [
        "1;35;3550308;;;;;;01305000;CONSOLACAO;RUA;;AUGUSTA;123;;APARTAMENTO;11;-23.55;-46.65;1;1",
        "2;35;3550308;;;;;;01305000;CONSOLACAO;RUA;;AUGUSTA;123;;APARTAMENTO;12;-23.55;-46.65;2;1",  # another flat
        "3;35;3550308;;;;;;01305000;CONSOLACAO;RUA;;AUGUSTA;0;SN;;;-23.55;-46.65;1;1",  # no number
        "4;35;3550308;;;;;;01305000;CONSOLACAO;RUA;;AUGUSTA;125;;;;-23.55;-46.65;6;1",  # the sector's point
        "5;35;3509502;;;;;;13010000;CENTRO;AVENIDA;;FRANCISCO GLICERIO;1000;;;;-22.9;-47.06;1;6",
    ]
    reader = csv.DictReader(io.StringIO("\n".join([CNEFE_HEAD, *rows]) + "\n"), delimiter=";")
    out = io.StringIO()
    stats = Counter()
    converter.convert(reader, csv.writer(out), {"3550308": "São Paulo", "3509502": "Campinas"}, stats)
    got = list(csv.reader(io.StringIO(out.getvalue())))
    assert got == [["Rua Augusta", "123", "São Paulo", "01305-000", "-46.650000", "-23.550000", "Consolacao", "3550308"],
                   ["Avenida Francisco Glicerio", "1000", "Campinas", "13010-000", "-47.060000", "-22.900000", "Centro", "3509502"]]
    assert (stats["more at a door"], stats["no number or street"], stats["coarse point"]) == (1, 1, 1)


def _write_addresses(cache):
    p = cache / br.CNEFE_ADDRESSES.key
    p.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(p, "wt", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(converter.COLUMNS)
        w.writerow(["Rua Augusta", "123", "São Paulo", "01305-000", "-46.65", "-23.55", "Consolacao", "3550308"])
        w.writerow(["Rua Augusta", "125", "São Paulo", "01305-000", "-46.6502", "-23.5502", "Consolacao", "3550308"])
        w.writerow(["Avenida Francisco Glicerio", "1000", "Campinas", "13010-000", "-47.06", "-22.9", "Centro", "3509502"])


def test_addresses_and_postcodes_read_the_converted_file(cache, monkeypatch):
    monkeypatch.setenv("HAH_NO_MAKE_ADDRESSES", "1")
    from hah.sources import ManualDownloadRequired

    with pytest.raises(ManualDownloadRequired, match="make_br_addresses_csv"):
        list(br.postcodes())
    _write_addresses(cache)
    from hah import address_points

    points, _ = address_points.read_points(br.ADDRESS_POINTS, br.BBOX)
    assert ("Rua Augusta", "123", "São Paulo", "01305-000", -46.65, -23.55) in points
    codes = sorted(c for c, _, _ in br.postcodes())
    assert codes == ["01305-000", "01305-000", "13010-000"]


def test_held_out_municipalities_are_ibge_codes():
    for m in br.HELD_OUT:
        assert len(m) == 7 and m.isdigit()
    assert br.ADDRESS_POINTS.hold_out == ({"mun": br.HELD_OUT} if br.HELD_OUT else {})


def test_brazilian_street_words_match_the_app():
    from hah.find import LANGUAGE_GENERIC, PT_KEY_DROP

    ts = (Path(__file__).parents[2] / "app/src/geocode.ts").read_text(encoding="utf-8")
    block = ts[ts.index("  pt: {"):]
    articles = set(re.search(r'streetArticles: words\(\s*"([^"]+)"', block).group(1).split())
    start = set(re.search(r'streetStart: words\(\s*"([^"]+)"', block).group(1).split())
    assert start == set(LANGUAGE_GENERIC["pt"])
    for word in ("marechal", "governador", "deputado", "vereador", "senador"):
        assert word in articles and word in PT_KEY_DROP, word
    for word in ("rodovia", "servidao", "quadra"):
        assert word in start, word


# ---- timetables ------------------------------------------------------------------------------------
def test_feeds():
    feeds = br.feeds()
    by = {f.id: f for f in feeds}
    assert {"sptrans", "rio-smtr", "bhtrans", "curitiba-urbs", "grande-recife", "metrofor"} <= set(by)
    assert by["sptrans"].source.url.startswith("https://www.sptrans.com.br/")
    assert all(f.source.key == f"transit/br/{f.id}.zip" for f in feeds)
    assert len({f.source.key for f in feeds}) == len(feeds)
    # files whose dates have passed are read on the same weekday inside them
    assert by["eptc"].same_weekday and by["etufor"].same_weekday


def test_transit_is_read_on_the_pinned_day_unless_told_otherwise(monkeypatch, tmp_path):
    seen = {}

    def fake(out_dir):
        import os

        seen["date"] = os.environ.get("HAH_TRANSIT_DATE")

    monkeypatch.setattr(br, "_build_transit", fake)
    monkeypatch.setenv("HAH_TRANSIT_DATE", "unset")  # restored to what it was afterwards: build_transit sets it
    monkeypatch.delenv("HAH_TRANSIT_DATE", raising=False)
    import datetime as dt

    class Day(dt.date):
        @classmethod
        def today(cls):
            return cls(2026, 12, 10)

    monkeypatch.setattr(br.dt, "date", Day)
    br.build_transit(tmp_path)
    assert seen["date"] == br.TRANSIT_DATE == "2026-12-15"
    monkeypatch.setenv("HAH_TRANSIT_DATE", "2027-01-12")
    br.build_transit(tmp_path)
    assert seen["date"] == "2027-01-12"


def test_build_manifest(tmp_path):
    (tmp_path / "roads").mkdir()
    (tmp_path / "basemap").mkdir()
    (tmp_path / "zones-meta.json").write_text(json.dumps(zones_br.meta(140000)))
    (tmp_path / "roads/roads-meta.json").write_text(json.dumps({
        "walk": {"z": 12, "maxSpeedMs": 1.34}, "cycle": {"z": 11, "maxSpeedMs": 4.4}, "drive": {"z": 10, "maxSpeedMs": 30.6}}))
    (tmp_path / "basemap/basemap-meta.json").write_text(json.dumps(
        {"file": "basemap/br.pmtiles", "glyphs": "basemap/fonts/{fontstack}/{range}.pbf", "sprite": "basemap/sprites/v4", "maxzoom": 13}))
    m = br.build_manifest(tmp_path)
    jsonschema.validate(m, manifest_mod.SCHEMA)
    assert (m["id"], m["name"], m["units"], m["locale"]) == ("br", "Brazil", "metric", "en-GB")
    assert m["geocode"]["postcode"] == "pattern" and m["geocode"]["language"] == "pt"
    assert m["geocode"]["postcodeFormat"]["label"] == "CEP"
    assert [i["id"] for i in m["zones"]["indicators"]] == ["overall", "income", "education", "housing"]
    texts = " ".join(a["text"] for a in m["attribution"])
    for word in ("IBGE", "CNEFE", "SPTrans", "OpenStreetMap"):
        assert word in texts, word


def test_a_withheld_mean_income_is_unknown_not_one_real():
    from hah.zones import br as zbr
    rows = ["CD_SETOR;V06001;V06004", "1;X;X", "2;10;2500,5"]
    t = zbr.parse_table(rows, {"heads": "V06001", "mean_income": "V06004"})
    assert t["1"] == {"heads": 1.0}
    assert t["2"] == {"heads": 10.0, "mean_income": 2500.5}
