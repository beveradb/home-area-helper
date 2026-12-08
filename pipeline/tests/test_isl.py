"""The Iceland adapter. No network and no GDAL: every source is stubbed (CI has neither)."""

import importlib.util
import itertools
import json
from collections import Counter
from pathlib import Path

import jsonschema
import pytest

from hah import manifest as manifest_mod
from hah.regions import isl
from hah.regions.country import PostcodeFormat
from hah.sources import ManualDownloadRequired
from hah.zones import build as zones_build
from hah.zones import isl as zones_isl
from hah.zones.canonical import CANONICAL
from hah.zones.index import HARDSHIP_LEVELS, INCOME_LEVELS


@pytest.fixture
def cache(tmp_path, monkeypatch):
    c = tmp_path / "cache"
    monkeypatch.setenv("HAH_CACHE", str(c))
    return c


AREAS = {"IS": "Landið allt", "s0101": "Reykjavík: Vesturbær norður - 0101", "s0801": "Reykjavík: Efra og neðra Breiðholt - 0801",
         "s1811": "Garðabær - 1811", "s3002": "Reykjanesbær: Njarðvíkur, Ásbrú og Hafnir - 3002", "s4201": "Vestfirðir - 4201",
         "s9999": "Óstaðsett í smásvæði"}


def _px(matrix, stub, heading, dims, cell):
    """A PC-Axis file as Statistics Iceland writes them (ISO-8859-15, Icelandic first, the
    stub's dimensions outermost). ``dims``: name -> codes; ``cell(codes)``: the value or None."""
    def quoted(xs):
        return ", ".join(f'"{x}"' for x in xs)

    lines = ['CHARSET="ANSI";', 'AXIS-VERSION="2008";', 'CODEPAGE="iso-8859-15";', 'LANGUAGE="is";', 'LANGUAGES="is","en";',
             f'MATRIX="{matrix}";', f"STUB={quoted(stub)};", f"STUB[en]={quoted('en ' + s for s in stub)};",
             f"HEADING={quoted(heading)};"]
    for name, codes in dims.items():
        labels = [AREAS[c] for c in codes] if name == "Smásvæði" else [f"{c} (heiti)" for c in codes]
        lines += [f'VALUES("{name}")={quoted(labels)};', f'VALUES[en]("en {name}")={quoted("en " + x for x in labels)};',
                  f'CODES("{name}")={quoted(codes)};', f'CODES[en]("en {name}")={quoted(codes)};']
    # a note with a semicolon and an apostrophe inside its quotes, and a string broken over two lines
    lines += ['NOTE("Smásvæði")="Skipting mannfjöldans í 205 smásvæði; sjá lýsigögn.\';"', '"Framhald athugasemdar.";']
    order = [*stub, *heading]
    cells = []
    for combo in itertools.product(*[dims[n] for n in order]):
        v = cell(dict(zip(order, combo)))
        cells.append('".."' if v is None else f"{float(v)}")
    return ("\n".join(lines) + "\nDATA=\n" + " ".join(cells) + ";\n").encode("iso-8859-15")


#: per area: households, households in the lowest fifth, mean income, employed, unemployed,
#: people 25+, basic education only, degree, education unknown
FIGURES = {
    "IS": (130849, 26170, 702528.6, 185266, 14554, 244727, 72109, 84770, 73),
    "s1811": (600, 54, 1133126.0, 900, 40, 1100, 154, 605, 0),
    "s0101": (612, 171, 622116.9, 1000, 60, 1200, 180, 700, 4),
    "s0801": (700, 196, 570370.0, 800, 108, 1300, 559, 247, 0),
    "s3002": (500, 212, 490631.3, 600, 458, 900, 396, 198, 0),
    "s4201": (400, 80, 650000.0, None, None, 800, 280, 240, 0),   # no activity figures: no employment, no overall
    "s9999": (300, 150, 300000.0, 100, 90, 400, 300, 20, 50),     # people who could not be placed
}
CODES = list(AREAS)


def _income(figures=FIGURES):
    def cell(c):
        h, low, mean = figures[c["Smásvæði"]][:3]
        if c["Eining"] == "HHOLD":
            return {"TOTAL": h, "QUINT1": low}.get(c["Tekjufimmtungur"], 7)
        if c["Eining"] == "INC":
            return mean if c["Tekjufimmtungur"] == "TOTAL" else 123456
        return None  # LIM: the lower limit, ".." on totals
    return _px("CEN1604", ["Smásvæði", "Tekjufimmtungur"], ["Ár", "Eining"],
               {"Smásvæði": CODES, "Tekjufimmtungur": ["TOTAL", "QUINT1", "QUINT2", "QUINT3", "QUINT4", "QUINT5"], "Ár": ["A2021"],
                "Eining": ["HHOLD", "INC", "LIM"]}, cell)


def _activity(figures=FIGURES, other=5000):
    """``other``: what every cell that must never be read holds (the splits by sex and by age)."""
    def cell(c):
        emp, une = figures[c["Smásvæði"]][3:5]
        if c["Aldursflokkar"] == "Y16-74" and c["Kyn"] == "T":
            return {"EMP": emp, "UNE": une}.get(c["Staða á vinnumarkaði"], 11)
        return other
    return _px("CEN1402", ["Smásvæði", "Staða á vinnumarkaði"], ["Ár", "Aldursflokkar", "Kyn"],
               {"Smásvæði": CODES, "Staða á vinnumarkaði": ["POP", "EMP", "UNE", "LT_MWA", "INC", "EDUC", "INAC_OTH"], "Ár": ["A2021"],
                "Aldursflokkar": ["TOTAL", "Y0-15", "Y16-74", "YGE75"], "Kyn": ["T", "M", "F"]}, cell)


def _attainment(figures=FIGURES, other=5000):
    def cell(c):
        total, basic, degree, unknown = figures[c["Smásvæði"]][5:9]
        if c["Aldursflokkar"] == "Y_GE25" and c["Kyn"] == "T":
            return {"TOTAL": total, "PRIMARY": basic, "TERTIARY": degree, "UNK": unknown}.get(c["Menntunarstaða"], 13)
        return other
    return _px("CEN1304", ["Smásvæði", "Aldursflokkar"], ["Ár", "Menntunarstaða", "Kyn"],
               {"Smásvæði": CODES, "Aldursflokkar": ["Y_GE25", "Y25-34", "Y35-44", "Y45-54", "Y55-64", "Y65-74", "Y_GE75"], "Ár": ["A2021"],
                "Menntunarstaða": ["TOTAL", "PRIMARY", "SECONDARY", "TERTIARY", "UNK"], "Kyn": ["T", "M", "F"]}, cell)


def _tables(**kw):
    return (zones_isl.parse_px(_income()), zones_isl.parse_px(_activity(**kw)), zones_isl.parse_px(_attainment(**kw)))


def _square(lon, lat, d=0.01):
    return {"type": "MultiPolygon", "coordinates": [[[[lon, lat], [lon + d, lat], [lon + d, lat + d], [lon, lat + d], [lon, lat]]]]}


def _area(code, lon, lat):
    return {"type": "Feature", "properties": {"smsv": code, "smsv_label": AREAS[code], "tlsv": code[1:3]}, "geometry": _square(lon, lat)}


BOUNDARIES = [_area("s0101", -21.96, 64.15), _area("s0801", -21.82, 64.10), _area("s1811", -21.92, 64.08),
              _area("s3002", -22.55, 63.97), _area("s4201", -23.13, 66.07)]


def test_region_config():
    r = isl.REGION
    assert r == {"id": "isl", "name": "Iceland", "bbox": [-24.7, 63.2, -13.3, 66.7], "defaultView": {"center": [-19.0, 64.95], "zoom": 6},
                 "units": "metric"}
    w, s, e, n = r["bbox"]
    inside = {"Reykjavík, Laugavegur 26": (-21.92825, 64.14538), "Akureyri": (-18.1012, 65.6766),
              "Háskóli Íslands": (-21.9493, 64.14052), "Vík í Mýrdal": (-19.01259, 63.42189), "Húsavík 640": (-17.3397, 66.0424),
              "Heimaey, Vestmannaeyjar": (-20.27, 63.44), "Surtsey": (-20.60, 63.30), "Grímsey": (-18.00, 66.55),
              "Bjargtangar": (-24.53, 65.50), "Gerpir": (-13.50, 65.08), "Ísafjörður": (-23.12, 66.07), "Keflavík airport": (-22.63, 63.99),
              "Seyðisfjörður": (-14.01, 65.26), "Höfn": (-15.21, 64.25)}
    for name, (lon, lat) in inside.items():
        assert w <= lon <= e and s <= lat <= n, name
    for name, (lon, lat) in {"Tórshavn": (-6.77, 62.01), "Jan Mayen": (-8.29, 70.98), "Kulusuk": (-37.18, 65.57)}.items():
        assert not (w <= lon <= e and s <= lat <= n), name
    c = isl.COUNTRY
    assert (c.profile, c.locale, c.timezone, c.holidays, c.basemap_max_zoom, c.language) == ("is", "en-GB", "Atlantic/Reykjavik", "IS", 13, "is")
    assert c.admin_levels == (2, 5, 6) and c.show_level == 6 and c.home == "Ísland" and c.area is None
    assert c.country_names == ("Iceland", "Ísland", "Island", "IS")
    assert isinstance(c.postcode, PostcodeFormat)
    assert c.postcode.manifest() == {"pattern": r"\d{3}", "shard": 1, "position": "before-town", "label": "Postcode"}
    assert c.portals == [] and c.listings is None and c.mode_labels == {}
    assert c.home_links == [{"name": "Igloo: homes to rent", "shape": "box",
                             "url": "https://myigloo.is/listings?sw_lat={south}&sw_lng={west}&ne_lat={north}&ne_lng={east}"}]
    assert c.osm[0].url == "https://download.geofabrik.de/europe/iceland-latest.osm.pbf" and c.osm[0].key == "osm/iceland-latest.osm.pbf"


def test_module_exposes_the_build_steps_and_loads_by_its_id():
    from hah.cli import STEPS, _region

    for step in STEPS:
        assert callable(getattr(isl, f"build_{step}")), step
    assert _region("isl") is isl  # "is" is a keyword: the id is "isl"


def test_indicators_plainly_worded():
    inds = {i.id: i for i in zones_isl.INDICATORS}
    assert list(inds) == ["overall", "income", "education", "employment"] and set(inds) <= set(CANONICAL)
    assert [i.id for i in zones_isl.INDICATORS if i.featured] == ["overall", "income", "education"]
    o = inds["overall"]
    assert (o.label, o.chip, o.scale, o.ends) == ("Economic hardship", "Hardship", ("Most hardship", "Least hardship"),
                                                  ("Anywhere", "Only the lowest-hardship areas"))
    assert o.levels == tuple(HARDSHIP_LEVELS) and inds["income"].levels == tuple(INCOME_LEVELS)
    assert inds["income"].scale == ("Lowest incomes", "Highest incomes")
    for i in zones_isl.INDICATORS:
        low = i.help.lower()
        assert "Statistics Iceland" in i.help and not any(w in low for w in ("decile", "quintile", "equivalised", "tertiary")), i.id
    assert "pandemic" in inds["employment"].help
    assert "1 is the tenth with the most economic hardship, 10 the least" in zones_isl.DECILE_NOTE and "205" in zones_isl.DECILE_NOTE
    assert "stops at its shores" in zones_isl.COVERAGE_NOTE and "1 January 2021" in zones_isl.COVERAGE_NOTE
    for src in (zones_isl.INCOME, zones_isl.ACTIVITY, zones_isl.ATTAINMENT):
        assert src.licence == "CC BY 4.0" and src.url.startswith("https://px.hagstofa.is/pxen/Resources/PX/Databases/Ibuar/manntal/2021/")
        assert src.url.endswith(".px") and src.key.startswith("isl/CEN1")
    assert "typeName=Hagstofan:smasvaedi_2021" in zones_isl.BOUNDARIES.url and "srsName=EPSG:4326" in zones_isl.BOUNDARIES.url


def test_no_table_of_a_protected_characteristic_is_a_source():
    read = {s.key.split("/")[1].removesuffix(".px") for s in (zones_isl.INCOME, zones_isl.ACTIVITY, zones_isl.ATTAINMENT)}
    assert read == {"CEN1604", "CEN1402", "CEN1304"}
    # age and sex, immigrants and background, family and household type; and tenure, left out by judgement
    assert not read & {"CEN1104", "CEN1204", "CEN1410", "CEN1501", "CEN1502", "CEN1510", "CEN1515", "CEN1608", "CEN1612", "CEN1616"}
    doc = zones_isl.__doc__
    for word in ("Tenure", "Protected characteristics, never read", "CEN1204", "family and household type", "age and sex"):
        assert word in doc, word


def test_px_parser_reads_dimensions_in_data_order():
    px = zones_isl.parse_px(_activity())
    assert [(n, len(c)) for n, c in px.dims] == [("Smásvæði", 7), ("Staða á vinnumarkaði", 7), ("Ár", 1), ("Aldursflokkar", 4), ("Kyn", 3)]
    assert len(px.cells) == 7 * 7 * 4 * 3 and px.area_axis == 0
    # names are the Icelandic labels; the country's row and the unplaced are not areas
    assert px.names() == {c: n for c, n in AREAS.items() if c not in ("IS", "s9999")}
    assert px.series("EMP", "Y16-74", "T") == {"s0101": 1000.0, "s0801": 800.0, "s1811": 900.0, "s3002": 600.0}  # s4201 is ".."
    assert px.series("UNE", "Y16-74", "T")["s3002"] == 458.0
    assert zones_isl.parse_px(_income()).series("TOTAL", "INC")["s1811"] == 1133126.0  # the year needs no code: one value
    assert zones_isl._strings('"abc"\n"def", "g;h"') == ["abcdef", "g;h"]
    with pytest.raises(ValueError, match="no DATA"):
        zones_isl.parse_px(b'CODEPAGE="iso-8859-15";\nSTUB="a";')


def test_px_series_refuses_an_open_split():
    px = zones_isl.parse_px(_activity())
    with pytest.raises(ValueError, match="Kyn"):
        px.series("EMP", "Y16-74")  # sex left open
    with pytest.raises(ValueError, match="Aldursflokkar"):
        px.series("EMP", "T")  # age left open
    with pytest.raises(ValueError, match="Kyn"):
        px.series("EMP", "Y16-74", "M", "F")  # two of one dimension
    with pytest.raises(ValueError, match="no such code"):
        px.series("EMP", "Y16-74", "T", "QUINT1")
    short = zones_isl.Px(dims=px.dims, labels=px.labels, cells=px.cells[:-1])
    with pytest.raises(ValueError, match="cells"):
        short.series("EMP", "Y16-74", "T")


def test_measures_and_the_direction_of_the_ranks():
    m = zones_isl.measures(*_tables())
    assert set(m) == {"mean_income", "low_income", "unemployment", "basic_education", "degree"}
    assert m["low_income"]["s3002"] == pytest.approx(212 / 500) and m["mean_income"]["s3002"] == pytest.approx(490631.3)
    assert m["unemployment"]["s3002"] == pytest.approx(458 / 1058) and "s4201" not in m["unemployment"]
    assert m["basic_education"]["s0101"] == pytest.approx(180 / 1196) and m["degree"]["s0101"] == pytest.approx(700 / 1196)  # unknown left out
    for values in m.values():
        assert "IS" not in values and "s9999" not in values
    ranked = zones_isl.rank(*_tables())
    assert set(ranked) == {"overall", "income", "education", "employment"}
    # 10 = least hardship: Garðabær above Vesturbær above Breiðholt above Ásbrú, on every indicator
    for ind in ("overall", "income", "employment"):
        assert ranked[ind]["s1811"] > ranked[ind]["s0101"] > ranked[ind]["s0801"] > ranked[ind]["s3002"] == 1, ind
    assert ranked["education"]["s3002"] < ranked["education"]["s1811"] and ranked["education"]["s0801"] == 1
    # an area without a domain has no overall figure, and keeps the indicators it has
    assert "s4201" not in ranked["overall"] and "s4201" not in ranked["employment"]
    assert "s4201" in ranked["income"] and "s4201" in ranked["education"]


def test_splits_by_sex_and_age_never_reach_the_index():
    assert zones_isl.rank(*_tables(other=5000)) == zones_isl.rank(*_tables(other=1))
    assert zones_isl.measures(*_tables(other=5000)) == zones_isl.measures(*_tables(other=987654))


def _cached(cache, boundaries=BOUNDARIES):
    (cache / "isl").mkdir(parents=True, exist_ok=True)
    for src, raw in ((zones_isl.INCOME, _income()), (zones_isl.ACTIVITY, _activity()), (zones_isl.ATTAINMENT, _attainment())):
        (cache / src.key).write_bytes(raw)
    (cache / zones_isl.BOUNDARIES.key).write_text(json.dumps({"type": "FeatureCollection", "features": boundaries}), encoding="utf-8")


def _no_network(cache, monkeypatch):
    monkeypatch.setattr(zones_isl, "fetch", lambda src: cache / src.key if (cache / src.key).exists() else pytest.fail(f"no network: {src.key}"))


def test_build_zones_joins_the_index_to_the_small_areas(cache, tmp_path, monkeypatch):
    _cached(cache)
    _no_network(cache, monkeypatch)
    written = []

    def fake_pmtiles(features, out):
        feats = list(features)
        written.extend(feats)
        return Counter(f["properties"]["nat"] for f in feats)

    monkeypatch.setattr(zones_build, "write_pmtiles", fake_pmtiles)
    meta = isl.build_zones(tmp_path)
    by_code = {f["properties"]["c"]: f["properties"] for f in written}
    assert set(by_code) == {"s0101", "s0801", "s1811", "s3002"}  # s4201 has a boundary but no overall figure
    for props in by_code.values():
        assert set(props) == {"c", "n", "nat", "overall", "income", "education", "employment"} and props["nat"] == "isl"
    assert by_code["s3002"]["n"] == "Reykjanesbær: Njarðvíkur, Ásbrú og Hafnir - 3002" and by_code["s3002"]["overall"] == 1
    assert by_code["s1811"]["overall"] == max(p["overall"] for p in by_code.values())
    assert meta["nations"] == {"isl": {"name": "Iceland", "zones": 4}}
    saved = json.loads((tmp_path / "zones-meta.json").read_text())
    assert saved == meta and [i["id"] for i in saved["indicators"]] == ["overall", "income", "education", "employment"]
    assert [i["featured"] for i in saved["indicators"]] == [True, True, True, False]
    assert saved["indicators"][0]["words"]["levels"] == HARDSHIP_LEVELS and saved["indicators"][1]["words"]["levels"] == INCOME_LEVELS
    assert saved["indicators"][0]["words"]["scale"] == ["Most hardship", "Least hardship"]
    assert saved["decileNote"].startswith("Ranked among Iceland's neighbourhoods")
    assert len(saved["sources"]) == 4 and all(s["licence"].startswith("CC BY 4.0") for s in saved["sources"])
    assert all("Statistics Iceland" in s["name"] for s in saved["sources"])


def test_build_zones_fails_when_boundaries_are_missing(cache, tmp_path, monkeypatch):
    monkeypatch.setattr(zones_build, "write_pmtiles", lambda features, out: Counter(f["properties"]["nat"] for f in features))
    _cached(cache, BOUNDARIES[:1] + [{"type": "Feature", "properties": {"smsv": "s0801"}, "geometry": None}])
    _no_network(cache, monkeypatch)
    with pytest.raises(RuntimeError, match="missing boundaries"):
        isl.build_zones(tmp_path)


def test_address_register_config():
    ap = isl.ADDRESS_POINTS
    assert ap.schema == "csv" and ap.source.key == "isl/stadfangaskra.csv" and "make_isl_addresses_csv.py" in ap.source.manual
    assert ap.hold_out == {"SVFNR": frozenset({"3000", "3811"})} and "state the source" in ap.source.licence
    assert ap.source.attribution.startswith("Byggir á upplýsingum frá HMS")


def test_postcodes_need_the_converted_register(cache):
    with pytest.raises(ManualDownloadRequired, match="make_isl_addresses_csv.py"):
        isl.postcodes()


def test_addresses_and_postcodes_from_the_converted_register(cache):
    from hah import address_points

    (cache / "isl").mkdir(parents=True)
    (cache / "isl/stadfangaskra.csv").write_text(
        "NUMBER,STREET,CITY,POSTCODE,LON,LAT,SVFNR,FORM\n"
        "26,Laugavegur,Reykjavík,101,-21.928248,64.145378,0000,nf\n"
        "26,Laugavegi,Reykjavík,101,-21.928248,64.145378,0000,tgf\n"
        "34B,Bragagata,Reykjavík,101,-21.9341,64.1418,0000,nf\n"
        "1,Austurvegur,Vík,870,-19.01259,63.42189,8508,nf\n"
        "5,Kirkjubraut,Akranes,300,-22.0760,64.3190,3000,nf\n"       # held out
        "5,Kirkjubraut,Akranes,300,-22.0760,64.3190,3000,tgf\n"      # (not written by the converter: the forms are the same)
        "2,Miðbraut,Búðardalur,370,-21.7650,65.1090,3811,nf\n"       # held out
        "1,Niels Finsens gøta,Tórshavn,100,-6.7720,62.0110,9999,nf\n",  # outside the box
        encoding="utf-8")
    points, held = address_points.read_points(isl.ADDRESS_POINTS, isl.BBOX)
    assert held == 3
    assert points == [("Laugavegur", "26", "Reykjavík", "101", -21.92825, 64.14538), ("Laugavegi", "26", "Reykjavík", "101", -21.92825, 64.14538),
                      ("Bragagata", "34B", "Reykjavík", "101", -21.9341, 64.1418), ("Austurvegur", "1", "Vík", "870", -19.01259, 63.42189)]
    # postcodes come from every address, the held-out municipalities' too
    assert sorted(c for c, _, _ in isl.postcodes()) == ["101", "101", "101", "300", "300", "370", "870"]


def _converter():
    spec = importlib.util.spec_from_file_location("make_isl_addresses_csv", Path(__file__).parent.parent / "scripts/make_isl_addresses_csv.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _stadfang(nf, tgf, number="", letter="", pc="101", svfnr="0000", lon="-21.92824802", lat="64.14537755", vidsk=""):
    return {"HEITI_NF": nf, "HEITI_TGF": tgf, "HUSNR": number, "BOKST": letter, "VIDSK": vidsk, "POSTNR": pc, "SVFNR": svfnr,
            "E_HNIT_WGS84": lon, "N_HNIT_WGS84": lat, "HNIT": "POINT (357482 408010)"}


def test_converter_writes_both_forms_of_a_street_and_the_postal_town():
    mk = _converter()
    towns = mk.read_towns([{"postnumer": "101", "stadur": "Reykjavík"}, {"postnumer": "603", "stadur": "Akureyri, utan Glerár"},
                           {"postnumer": "871", "stadur": "Vík, dreifbýli"}, {"postnumer": "", "stadur": "Hrísey"},
                           {"postnumer": "101", "stadur": "Reykjavík (eyjar)"}])
    assert towns == {"101": "Reykjavík", "603": "Akureyri", "871": "Vík"}
    stats = Counter()
    rows = [_stadfang("Laugavegur", "Laugavegi", "26"),
            _stadfang("Laugavegur", "Laugavegi", "26", lon="-21.9283", lat="64.1454"),     # another entrance of the same number
            _stadfang("Bragagata", "Bragagötu", "34", "B"),
            _stadfang("Dalsbraut", "Dalsbraut", "1", "K", pc="603", svfnr="6000", lon="-18.12", lat="65.68"),  # one form: one row
            _stadfang("Grensásvegur", "Grensásvegi", "10", "*"),                           # not a letter
            _stadfang("Höfði", "Höfða", pc="871", svfnr="8508", vidsk="frístundalóð"),     # a place with no number
            _stadfang("Berghóll", "Berghóli", "", "B"),
            _stadfang("Heiðarholt", "Heiðarholti", "1", pc="", svfnr="8614", lon="-20.318733", lat="63.928347"),  # no postcode
            _stadfang("Suðurgata", "Suðurgötu", "3", lon="", lat=""),
            _stadfang("Suðurgata", "Suðurgötu", "5", lon="-6.77", lat="62.01")]           # outside the box
    out = list(mk.convert(rows, towns, stats))
    assert out == [["26", "Laugavegur", "Reykjavík", "101", -21.928248, 64.145378, "0000", "nf"],
                   ["26", "Laugavegi", "Reykjavík", "101", -21.928248, 64.145378, "0000", "tgf"],
                   ["34B", "Bragagata", "Reykjavík", "101", -21.928248, 64.145378, "0000", "nf"],
                   ["34B", "Bragagötu", "Reykjavík", "101", -21.928248, 64.145378, "0000", "tgf"],
                   ["1K", "Dalsbraut", "Akureyri", "603", -18.12, 65.68, "6000", "nf"],
                   ["10", "Grensásvegur", "Reykjavík", "101", -21.928248, 64.145378, "0000", "nf"],
                   ["10", "Grensásvegi", "Reykjavík", "101", -21.928248, 64.145378, "0000", "tgf"],
                   ["1", "Heiðarholt", "", "", -20.318733, 63.928347, "8614", "nf"],
                   ["1", "Heiðarholti", "", "", -20.318733, 63.928347, "8614", "tgf"]]
    assert stats["rows"] == 10 and stats["addresses"] == 5 and stats["repeats dropped"] == 1 and stats["no number, name or point"] == 4
    assert stats["written nf"] == 5 and stats["written tgf"] == 4 and stats["written without a town"] == 2
    assert mk.HEADER == ["NUMBER", "STREET", "CITY", "POSTCODE", "LON", "LAT", "SVFNR", "FORM"] and mk.OUT_KEY == isl.STADFANGASKRA.key
    assert "typeNames=public:Stadfangaskra" in mk.REGISTER.url and "outputFormat=csv" in mk.REGISTER.url
    assert mk.REGISTER.licence == isl.STADFANGASKRA.licence and "Byggðastofnun" in mk.POSTCODE_TOWNS.attribution
    assert [mk.WEST, mk.SOUTH, mk.EAST, mk.NORTH] == isl.BBOX


def test_feeds_are_straetos_one_file():
    feeds = isl.feeds()
    assert [f.id for f in feeds] == ["straeto"] and not feeds[0].coach and feeds[0].timezone is None
    src = feeds[0].source
    assert src.key == "transit/isl/straeto.zip" and src.url == "https://opendata.straeto.is/data/gtfs/gtfs.zip"
    assert "credit the source" in src.licence


def test_build_manifest(tmp_path):
    (tmp_path / "roads").mkdir()
    (tmp_path / "basemap").mkdir()
    (tmp_path / "zones-meta.json").write_text(json.dumps(zones_isl.hardship_meta(205)))
    (tmp_path / "roads/roads-meta.json").write_text(json.dumps({
        "walk": {"z": 12, "maxSpeedMs": 1.34}, "cycle": {"z": 11, "maxSpeedMs": 4.4}, "drive": {"z": 10, "maxSpeedMs": 34.7}}))
    (tmp_path / "basemap/basemap-meta.json").write_text(json.dumps(
        {"file": "basemap/isl.pmtiles", "glyphs": "basemap/fonts/{fontstack}/{range}.pbf", "sprite": "basemap/sprites/v4", "maxzoom": 13}))
    m = isl.build_manifest(tmp_path)
    jsonschema.validate(m, manifest_mod.SCHEMA)
    assert (m["id"], m["name"], m["units"], m["locale"]) == ("isl", "Iceland", "metric", "en-GB")
    assert m["bbox"] == isl.BBOX and "area" not in m
    assert m["geocode"]["postcode"] == "pattern" and m["geocode"]["language"] == "is"
    assert m["geocode"]["countryNames"] == ["Iceland", "Ísland", "Island", "IS"]
    assert m["geocode"]["postcodeFormat"] == {"pattern": r"\d{3}", "shard": 1, "position": "before-town", "label": "Postcode"}
    assert m["portals"] == [] and "listings" not in m
    assert m["homeLinks"] == [{"name": "Igloo: homes to rent", "shape": "box",
                               "url": "https://myigloo.is/listings?sw_lat={south}&sw_lng={west}&ne_lat={north}&ne_lng={east}"}]
    assert [i["id"] for i in m["zones"]["indicators"]] == ["overall", "income", "education", "employment"]
    texts = " ".join(a["text"] for a in m["attribution"])
    assert "Statistics Iceland" in texts and "doesn't endorse" in texts and "HMS" in texts and "Byggðastofnun" in texts
    assert "Strætó" in texts and "OpenStreetMap" in texts and "GeoNames" not in texts
