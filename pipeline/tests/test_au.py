"""Australia: the region, its own index, G-NAF's CSV and the feeds. No network and no GDAL: every
source is stubbed (CI has neither)."""

import csv
import importlib.util
import io
import json
import re
import zipfile
from collections import Counter
from pathlib import Path

import jsonschema
import pytest

from hah import manifest as manifest_mod
from hah.regions import au
from hah.sources import ManualDownloadRequired
from hah.zones import au as zones

spec = importlib.util.spec_from_file_location("make_gnaf_csv", Path(__file__).parents[1] / "scripts/make_gnaf_csv.py")
gnaf = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gnaf)


@pytest.fixture
def cache(tmp_path, monkeypatch):
    c = tmp_path / "cache"
    monkeypatch.setenv("HAH_CACHE", str(c))
    return c


# ---- the region ------------------------------------------------------------------------------------
def test_region_config():
    r = au.REGION
    assert (r["id"], r["name"], r["units"]) == ("au", "Australia", "metric") and "area" not in r
    w, s, e, n = r["bbox"]
    inside = {"Sydney": (151.2093, -33.8688), "Melbourne": (144.9631, -37.8136), "University of Queensland": (153.0137, -27.4975),
              "Bright": (146.96, -36.729), "Perth": (115.8606, -31.9511), "Darwin": (130.842, -12.461),
              "Hobart": (147.33, -42.88), "South East Cape": (146.82, -43.64), "Cape Byron": (153.64, -28.63),
              "Steep Point": (113.16, -26.15), "Thursday Island": (142.22, -10.58), "Boigu": (142.22, -9.23)}
    for name, (lon, lat) in inside.items():
        assert w < lon < e and s < lat < n, name
    for name, (lon, lat) in {"Lord Howe Island": (159.08, -31.55), "Norfolk Island": (167.95, -29.03), "Christmas Island": (105.68, -10.45),
                             "Auckland": (174.76, -36.85)}.items():
        assert not (w < lon < e and s < lat < n), name
    c = au.COUNTRY
    assert (c.profile, c.admin_levels, c.show_level, c.home) == ("au", (4, 6), 4, "Australia")
    assert c.timezone is None and c.holidays == "AU" and c.basemap_max_zoom == 13 and c.locale == "en-GB"
    assert c.osm[0].key == "osm/australia-latest.osm.pbf" and c.osm[0].url.endswith("/australia-oceania/australia-latest.osm.pbf")
    assert c.country_names[:4] == ("Australia", "AU", "AUS", "NSW") and c.portals == [] and c.listings["source"] == "viewau"


def test_postcode_format_reads_four_digits_and_a_leading_zero():
    fmt = au.COUNTRY.postcode
    assert (fmt.shard, fmt.position, fmt.areas) == (2, "end", ())
    for text, want in {"Newtown NSW 2042": "2042", "Darwin NT 0800": "0800", "12 King Street": None, "20421": None}.items():
        m = re.search(rf"\b(?:{fmt.pattern})\b", text)
        assert (m.group(0) if m else None) == want, text


def test_address_points_hold_out_two_postcodes():
    ap = au.ADDRESS_POINTS
    assert ap.schema == "openaddresses" and ap.hold_out == {"POSTCODE": frozenset({"7250", "2671"})}
    assert ap.source.key == "au/gnaf-addresses.csv" and "make_gnaf_csv" in ap.source.manual and "G-NAF" in ap.source.licence
    from hah.address_points import parse_rows

    rows = [{"NUMBER": "12", "STREET": "King Street", "CITY": "Newtown", "POSTCODE": "2042", "LON": "151.18", "LAT": "-33.9", "STATE": "NSW"},
            {"NUMBER": "5", "STREET": "Brisbane Street", "CITY": "Launceston", "POSTCODE": "7250", "LON": "147.14", "LAT": "-41.44", "STATE": "TAS"},
            {"NUMBER": "1", "STREET": "Jetty Road", "CITY": "Lord Howe Island", "POSTCODE": "2898", "LON": "159.07", "LAT": "-31.52", "STATE": "NSW"}]
    points, held = parse_rows(rows, "openaddresses", au.BBOX, ap.hold_out)
    assert points == [("King Street", "12", "Newtown", "2042", 151.18, -33.9)] and held == 1


def test_home_links_are_boxes_north_west_then_south_east():
    assert [h["shape"] for h in au.HOME_LINKS] == ["box", "box"]
    rent, sale = (h["url"] for h in au.HOME_LINKS)
    assert rent == "https://view.com.au/for-rent/?topLeft={north},{west}&bottomRight={south},{east}"
    assert sale == rent.replace("/for-rent/", "/for-sale/")
    assert rent.format(north=-27.45, west=153.0, south=-27.49, east=153.05).endswith("topLeft=-27.45,153.0&bottomRight=-27.49,153.05")


def test_module_exposes_the_build_steps():
    from hah.cli import STEPS

    for step in STEPS:
        assert callable(getattr(au, f"build_{step}")), step


def test_build_manifest(tmp_path):
    (tmp_path / "roads").mkdir()
    (tmp_path / "basemap").mkdir()
    (tmp_path / "zones-meta.json").write_text(json.dumps(zones.meta(59295)))
    (tmp_path / "roads/roads-meta.json").write_text(json.dumps({
        "walk": {"z": 12, "maxSpeedMs": 1.34}, "cycle": {"z": 11, "maxSpeedMs": 4.4}, "drive": {"z": 10, "maxSpeedMs": 34.7}}))
    (tmp_path / "basemap/basemap-meta.json").write_text(json.dumps(
        {"file": "basemap/au.pmtiles", "glyphs": "basemap/fonts/{fontstack}/{range}.pbf", "sprite": "basemap/sprites/v4", "maxzoom": 12}))
    m = au.build_manifest(tmp_path)
    jsonschema.validate(m, manifest_mod.SCHEMA)
    assert (m["id"], m["name"], m["units"], m["locale"]) == ("au", "Australia", "metric", "en-GB")
    assert m["geocode"]["postcode"] == "pattern" and m["geocode"]["countryNames"][:4] == ["Australia", "AU", "AUS", "NSW"]
    assert m["geocode"]["postcodeFormat"] == {"pattern": r"\d{4}", "shard": 2, "position": "end", "label": "Postcode"}
    assert m["portals"] == [] and m["homeLinks"] == au.HOME_LINKS and m["listings"]["channels"] == ["rent", "buy"]
    inds = {i["id"]: i for i in m["zones"]["indicators"]}
    assert list(inds) == ["overall", "education", "income", "employment"]
    assert inds["overall"]["label"] == "Economic hardship" and inds["overall"]["words"]["chip"] == "Hardship"
    assert inds["overall"]["words"]["scale"] == ["Most hardship", "Least hardship"]
    assert inds["overall"]["words"]["levels"][1]["label"] == "Avoid the highest 30%"  # not "worst"
    assert inds["education"]["words"]["levels"][1]["label"] == "Avoid the worst 30%"
    assert [i for i, v in inds.items() if v["featured"]] == ["overall", "education", "income"]
    texts = " ".join(a["text"] for a in m["attribution"])
    assert "G-NAF © Geoscape Australia" in texts and "Australian Bureau of Statistics" in texts and "doesn't endorse" in texts


def test_words_never_give_our_index_seifas_name_or_use_jargon():
    overall = zones.INDICATORS[0]
    for text in (overall.label, overall.source, overall.help, zones.DECILE_NOTE):
        assert not re.search(r"SEIFA|IRSA?D|IER\b", text), text
    for ind in zones.INDICATORS:
        assert not re.search(r"decile|quintile|percentile", ind.help, re.I), ind.id


# ---- the index -------------------------------------------------------------------------------------
G01 = ["Tot_P_P", "High_yr_schl_comp_Yr_12_eq_P", *zones.LEFT_SCHOOL_EARLY, "Indigenous_P_Tot_P", "Lang_used_home_Oth_Lang_P"]


def gcp_row(code, *, pop=400, income=1800, low=20, unemployed=10, early=100, degree=120, no_car=10, protected=0):
    """One SA1 across the five tables, from a few dials (households 150, labour force 200, adults 300)."""
    return {
        "G01": {"SA1_CODE_2021": code, "Tot_P_P": pop, "High_yr_schl_comp_Yr_12_eq_P": 300 - early,
                **{c: (early if i == 0 else 0) for i, c in enumerate(zones.LEFT_SCHOOL_EARLY)},
                "Indigenous_P_Tot_P": protected, "Lang_used_home_Oth_Lang_P": protected},
        "G02": {"SA1_CODE_2021": code, "Median_age_persons": 20 + protected, "Median_tot_hhd_inc_weekly": income,
                "Average_num_psns_per_bedroom": 0.8},
        "G33": {"SA1_CODE_2021": code, **{c: (low if i == 0 else 0) for i, c in enumerate(zones.LOW_INCOME)},
                "Tot_Tot": 160, "Partial_income_stated_Tot": 6, "All_incomes_not_stated_Tot": 4},
        "G34": {"SA1_CODE_2021": code, "Num_MVs_per_dweling_0_MVs": no_car, "Num_MVs_per_dweling_Tot": 150},
        "G43": {"SA1_CODE_2021": code, "P_15_yrs_over_P": 300, "lfs_Unmplyed_lookng_for_wrk_P": unemployed, "lfs_Tot_LF_P": 200,
                **{c: (degree if i == 0 else 0) for i, c in enumerate(zones.DEGREE)}},
    }


def write_gcp(path: Path, areas: list[dict]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("Readme/CreativeCommons_Licensing_readme.txt", "CC BY 4.0")
        for table in zones.TABLES:
            buf = io.StringIO()
            w = csv.DictWriter(buf, fieldnames=list(areas[0][table]))
            w.writeheader()
            w.writerows(a[table] for a in areas)
            z.writestr(f"2021 Census GCP Statistical Area 1 for AUS/2021Census_{table}_AUST_SA1.csv", buf.getvalue())
    return path


def write_seifa(path: Path, rows: dict[str, tuple]) -> Path:
    """The workbook's Table 1 as the ABS lays it out: titles, the index names, then Score and Decile pairs."""
    import openpyxl

    wb = openpyxl.Workbook()
    wb.active.title = "Contents"
    ws = wb.create_sheet("Table 1")
    ws.append(["                Australian Bureau of Statistics"])
    ws.append(["Socio-Economic Indexes for Areas"])
    ws.append(["Released 27 April 2023"])
    ws.append(["Table 1 Statistical Area Level 1 (SA1) SEIFA Summary, 2021 "])
    ws.append([None, "Index of Relative Socio-economic Disadvantage", None, "Index of Relative Socio-economic Advantage and Disadvantage",
               None, "Index of Economic Resources", None, "Index of Education and Occupation"])
    ws.append(["2021 Statistical Area Level 1 (SA1)", "Score", "Decile", "Score", "Decile", "Score", "Decile", "Score", "Decile",
               "Usual Resident Population"])
    for code, (irsad, ieo_decile, pop) in rows.items():
        ws.append([int(code), 1000.5, 5, irsad, 5, 990.1, 5, 1001.2, ieo_decile, pop])
    ws.append(["© Commonwealth of Australia 2023"])
    path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(path)
    return path


def codes(n: int, state: str = "1") -> list[str]:
    return [f"{state}01021007{i:02d}" for i in range(n)]


@pytest.fixture
def sample():
    """Ten ordinary SA1s from the hardest-up (0) to the best-off (9), then the ones to leave out."""
    areas = [gcp_row(c, income=600 + 300 * i, low=80 - 8 * i, unemployed=40 - 4 * i, early=250 - 25 * i, degree=10 + 20 * i,
                     no_car=60 - 6 * i, protected=300 - 30 * i)
             for i, c in enumerate(codes(10))]
    areas.append(gcp_row("10102100790", pop=12))  # too few people
    areas.append(gcp_row("10102100791"))  # the ABS gave it no score
    areas.append(gcp_row("90101100101"))  # Jervis Bay: an other territory
    return areas


def seifa_for(areas: list[dict]) -> dict[str, tuple]:
    keep = [a["G01"]["SA1_CODE_2021"] for a in areas if a["G01"]["SA1_CODE_2021"] != "10102100791"]
    return {c: (900.0 + 10 * i, min(10, i + 1), 400) for i, c in enumerate(keep)}


def test_readers(tmp_path, sample):
    rows = zones.read_gcp(write_gcp(tmp_path / "gcp.zip", sample))
    assert len(rows) == 13 and rows["10102100700"]["Median_tot_hhd_inc_weekly"] == 600.0
    # nothing about who lives there is read, only their circumstances
    read = {c for cols in zones.TABLES.values() for c in cols}
    assert not [c for c in read if re.search(r"Indig|Lang|Birthplace|Age_|Median_age|citizen|bedroom", c)]
    assert "Indigenous_P_Tot_P" not in rows["10102100700"]
    seifa = zones.read_seifa(write_seifa(tmp_path / "seifa.xlsx", seifa_for(sample)))
    assert len(seifa) == 12 and seifa["10102100703"] == {"irsad": 930.0, "ieo": 4.0, "pop": 400.0}
    with pytest.raises(RuntimeError, match="no column"):
        zones.gcp_table(tmp_path / "gcp.zip", "G02", ["Median_rent_monthly"])


def test_measures_and_missing_values():
    m = zones.measures({k: v for t in gcp_row("x").values() for k, v in t.items() if k != "SA1_CODE_2021"})
    assert set(m) == set(zones.MEASURES)
    assert m["low_income"] == pytest.approx(20 / 150) and m["unemployment"] == 0.05 and m["left_school_early"] == pytest.approx(1 / 3)
    assert m["no_degree"] == pytest.approx(0.6) and m["no_vehicle"] == pytest.approx(10 / 150)
    # no median published (0), a blank cell, and a labour force too small for a rate: missing, not zero
    r = {k: v for t in gcp_row("x", income=0).values() for k, v in t.items()}
    r |= {"Num_MVs_per_dweling_0_MVs": None, "lfs_Tot_LF_P": 6.0, "lfs_Unmplyed_lookng_for_wrk_P": 3.0}
    assert set(zones.measures(r)) == {"low_income", "left_school_early", "no_degree"}


def test_index_runs_ten_for_the_best_off_and_leaves_out_who_it_should(tmp_path, sample):
    rows = zones.read_gcp(write_gcp(tmp_path / "gcp.zip", sample))
    seifa = zones.read_seifa(write_seifa(tmp_path / "seifa.xlsx", seifa_for(sample)))
    ranked = zones.ranked(rows, seifa)
    ten = codes(10)
    assert set(ranked["overall"]) == set(ten)  # not the tiny one, the ABS's exclusion or the other territory
    assert [ranked["overall"][c] for c in ten] == list(range(1, 11))
    assert [ranked["income"][c] for c in ten] == list(range(1, 11))
    assert [ranked["employment"][c] for c in ten] == list(range(1, 11))  # least unemployment is 10
    assert [ranked["education"][c] for c in ten] == list(range(1, 11))  # the ABS's own deciles, as published
    # our score follows the ABS's broad index here, and a protected column changes nothing
    rho, n = zones.spearman(zones.hardship_scores(rows, seifa), {c: r["irsad"] for c, r in seifa.items()})
    assert rho == pytest.approx(1.0) and n == 10
    for a in sample:
        a["G01"]["Indigenous_P_Tot_P"] = 7
        a["G02"]["Median_age_persons"] = 99
    assert zones.ranked(zones.read_gcp(write_gcp(tmp_path / "gcp2.zip", sample)), seifa) == ranked


def test_an_area_short_of_measures_has_no_overall_score(tmp_path):
    areas = [gcp_row(c, income=600 + 300 * i) for i, c in enumerate(codes(6))]
    thin = areas[2]  # two of the six measures gone: four left, under MIN_MEASURES
    thin["G02"]["Median_tot_hhd_inc_weekly"] = 0
    thin["G34"]["Num_MVs_per_dweling_Tot"] = 0
    bare = areas[4]  # three gone
    for table, col in (("G02", "Median_tot_hhd_inc_weekly"), ("G34", "Num_MVs_per_dweling_Tot"), ("G43", "lfs_Tot_LF_P")):
        bare[table][col] = 0
    one = areas[5]
    one["G02"]["Median_tot_hhd_inc_weekly"] = ""  # one gone: still scored
    scores = zones.hardship_scores(zones.read_gcp(write_gcp(tmp_path / "gcp.zip", areas)))
    assert zones.MIN_MEASURES == 5 and set(scores) == {c for i, c in enumerate(codes(6)) if i not in (2, 4)}


def test_spearman_shares_ranks_between_ties():
    assert zones.spearman({"a": 1, "b": 2, "c": 3}, {"a": 30, "b": 20, "c": 10, "d": 0}) == (pytest.approx(-1.0), 3)
    rho, n = zones.spearman({"a": 1, "b": 1, "c": 2, "d": 3}, {"a": 1, "b": 2, "c": 3, "d": 4})
    assert n == 4 and 0.9 < rho < 1


def test_build_zones_joins_the_index_to_the_boundaries(cache, tmp_path, sample, monkeypatch):
    write_gcp(cache / zones.GCP.key, sample)
    write_seifa(cache / zones.SEIFA.key, seifa_for(sample))
    lines = []
    for i, a in enumerate(sample):
        code = a["G01"]["SA1_CODE_2021"]
        geometry = {"type": "MultiPolygon", "coordinates": [[[[151 + i / 100, -33.9], [151.005 + i / 100, -33.9], [151.005 + i / 100, -33.895],
                                                              [151 + i / 100, -33.9]]]]}
        lines.append(json.dumps({"type": "Feature", "properties": {"SA1_CODE21": code, "SA2_NAME21": f"Suburb {i // 5}"}, "geometry": geometry}))
    lines.append(json.dumps({"type": "Feature", "properties": {"SA1_CODE21": "19999949999", "SA2_NAME21": "No usual address (NSW)"}, "geometry": None}))
    (cache / "au/sa1-2021.geojsonseq").write_text("\n".join(lines) + "\n")
    written = []

    def fake_pmtiles(features, out):
        feats = list(features)
        written.extend(feats)
        return Counter(f["properties"]["nat"] for f in feats)

    from hah.zones import build

    monkeypatch.setattr(build, "write_pmtiles", fake_pmtiles)
    meta = au.build_zones(tmp_path / "out")
    assert len(written) == 10 and meta["nations"] == {"au": {"name": "Australia", "zones": 10}}
    best = next(f for f in written if f["properties"]["c"] == "10102100709")["properties"]
    assert best == {"c": "10102100709", "n": "Suburb 1", "nat": "au", "overall": 10, "education": 10, "income": 10, "employment": 10}
    saved = json.loads((tmp_path / "out/zones-meta.json").read_text())
    assert saved["decileNote"].startswith("Ranked among Australia's neighbourhoods") and "left out" in saved["coverageNote"]
    assert {s["licence"] for s in saved["sources"]} == {"CC BY 4.0"}


# ---- postcodes ---------------------------------------------------------------------------------------
def test_postcodes_are_the_middle_of_their_addresses(cache):
    path = cache / au.GNAF.key
    path.parent.mkdir(parents=True)
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(gnaf.COLUMNS)
        w.writerows([["1", "King Street", "Newtown", "2042", 151.17, -33.90, "NSW"], ["3", "King Street", "Newtown", "2042", 151.18, -33.89, "NSW"],
                     ["5", "King Street", "Newtown", "2042", 151.50, -33.50, "NSW"], ["1", "Smith Street", "Darwin City", "0800", 130.84, -12.46, "NT"],
                     ["9", "Nowhere Road", "Somewhere", "", 140.0, -30.0, "SA"]])
    assert list(au.postcodes()) == [("0800", 130.84, -12.46), ("2042", 151.18, -33.89)]
    made = cache / au.GNAF_POSTCODES
    assert made.read_text().splitlines()[2] == "2042,151.18,-33.89,3"
    path.unlink()  # the small file answers without the big one
    assert len(list(au.postcodes())) == 2


def test_postcodes_fall_back_to_geonames(cache):
    z = cache / au.GEONAMES_AU.key
    z.parent.mkdir(parents=True)
    with zipfile.ZipFile(z, "w") as f:
        f.writestr("AU.txt", "AU\t6000\tPerth\tWestern Australia\tWA\t\t\t\t\t-31.9511\t115.8606\t4\n"
                             "AU\t2899\tNorfolk Island\tNorfolk Island\t\t\t\t\t\t-29.03\t167.95\t4\n")
    assert list(au.postcodes()) == [("6000", 115.8606, -31.9511)]


def test_build_geocode_asks_for_the_gnaf_csv_before_anything_is_fetched(cache, tmp_path, monkeypatch):
    monkeypatch.delenv("HAH_NO_ADDRESS_POINTS", raising=False)
    with pytest.raises(ManualDownloadRequired, match="make_gnaf_csv"):
        au.build_geocode(tmp_path)


# ---- G-NAF's tables to the CSV ---------------------------------------------------------------------------
def psv(header: str, rows: list[dict]) -> str:
    cols = header.split("|")
    return "\n".join([header, *["|".join(str(r.get(c, "")) for c in cols) for r in rows]]) + "\n"


DETAIL = ("ADDRESS_DETAIL_PID|DATE_CREATED|DATE_LAST_MODIFIED|DATE_RETIRED|BUILDING_NAME|LOT_NUMBER_PREFIX|LOT_NUMBER|LOT_NUMBER_SUFFIX|"
          "FLAT_TYPE_CODE|FLAT_NUMBER_PREFIX|FLAT_NUMBER|FLAT_NUMBER_SUFFIX|LEVEL_TYPE_CODE|LEVEL_NUMBER_PREFIX|LEVEL_NUMBER|"
          "LEVEL_NUMBER_SUFFIX|NUMBER_FIRST_PREFIX|NUMBER_FIRST|NUMBER_FIRST_SUFFIX|NUMBER_LAST_PREFIX|NUMBER_LAST|NUMBER_LAST_SUFFIX|"
          "STREET_LOCALITY_PID|LOCATION_DESCRIPTION|LOCALITY_PID|ALIAS_PRINCIPAL|POSTCODE|PRIVATE_STREET|LEGAL_PARCEL_ID|CONFIDENCE|"
          "ADDRESS_SITE_PID|LEVEL_GEOCODED_CODE|PROPERTY_PID|GNAF_PROPERTY_PID|PRIMARY_SECONDARY")


def detail(pid, number, *, street="S1", **kw):
    return {"ADDRESS_DETAIL_PID": pid, "NUMBER_FIRST": number, "STREET_LOCALITY_PID": street, "LOCALITY_PID": "L1",
            "ALIAS_PRINCIPAL": "P", "POSTCODE": "2042", "CONFIDENCE": "2", **kw}


def test_gnaf_rows_keep_one_principal_address_per_number(tmp_path):
    z = tmp_path / "g-naf.zip"
    base = "G-NAF/G-NAF NOVEMBER 2026/"
    rows = [
        detail("A1", "12", FLAT_NUMBER="1", PRIMARY_SECONDARY="S"), detail("A2", "12", PRIMARY_SECONDARY="P"),  # the building, not its flat
        detail("A3", "14", FLAT_NUMBER="3"), detail("A4", "14", FLAT_NUMBER="4"),  # flats only: one of them
        detail("A5", "16", NUMBER_FIRST_SUFFIX="A", NUMBER_LAST="18"),  # a range
        detail("A6", "20", ALIAS_PRINCIPAL="A"), detail("A7", "22", DATE_RETIRED="2020-01-01"), detail("A8", "24", CONFIDENCE="-1"),
        detail("A9", "", LOT_NUMBER="5"),  # a lot with no number
        detail("B1", "3", street="S2"), detail("B2", "7", street="S9"),  # S9: a retired street
        detail("B3", "9", street="S2"),  # no geocode
    ]
    with zipfile.ZipFile(z, "w") as f:
        f.writestr(base + "Authority Code/Authority_Code_STREET_SUFFIX_AUT_psv.psv", "CODE|NAME|DESCRIPTION\nN|NORTH|NORTH\n")
        f.writestr(base + "Standard/NSW_LOCALITY_psv.psv", psv("LOCALITY_PID|DATE_CREATED|DATE_RETIRED|LOCALITY_NAME|PRIMARY_POSTCODE",
                                                               [{"LOCALITY_PID": "L1", "LOCALITY_NAME": "NEWTOWN"}]))
        f.writestr(base + "Standard/NSW_STREET_LOCALITY_psv.psv", psv(
            "STREET_LOCALITY_PID|DATE_CREATED|DATE_RETIRED|STREET_CLASS_CODE|STREET_NAME|STREET_TYPE_CODE|STREET_SUFFIX_CODE|LOCALITY_PID",
            [{"STREET_LOCALITY_PID": "S1", "STREET_NAME": "KING", "STREET_TYPE_CODE": "STREET"},
             {"STREET_LOCALITY_PID": "S2", "STREET_NAME": "O'CONNELL", "STREET_TYPE_CODE": "LANE", "STREET_SUFFIX_CODE": "N"},
             {"STREET_LOCALITY_PID": "S9", "STREET_NAME": "OLD", "STREET_TYPE_CODE": "ROAD", "DATE_RETIRED": "2019-05-05"}]))
        f.writestr(base + "Standard/NSW_ADDRESS_DETAIL_psv.psv", psv(DETAIL, rows))
        f.writestr(base + "Standard/NSW_ADDRESS_DEFAULT_GEOCODE_psv.psv", psv(
            "ADDRESS_DEFAULT_GEOCODE_PID|DATE_CREATED|DATE_RETIRED|ADDRESS_DETAIL_PID|GEOCODE_TYPE_CODE|LONGITUDE|LATITUDE",
            [{"ADDRESS_DETAIL_PID": pid, "LONGITUDE": f"151.1{i}00000049", "LATITUDE": "-33.89765432"}
             for i, pid in enumerate(["A1", "A2", "A3", "A4", "A5", "A6", "A7", "A8", "A9", "B1", "B2"])]))
    with zipfile.ZipFile(z) as f:
        got = sorted(gnaf.state_rows(f, "NSW", {"N": "NORTH"}))
    assert got == [["12", "King Street", "Newtown", "2042", 151.11, -33.897654, "NSW"],
                   ["14", "King Street", "Newtown", "2042", 151.12, -33.897654, "NSW"],
                   ["16A-18", "King Street", "Newtown", "2042", 151.14, -33.897654, "NSW"],
                   ["3", "O'Connell Lane North", "Newtown", "2042", 151.19, -33.897654, "NSW"]]


def test_gnaf_finds_the_current_zip_among_the_datasets_files():
    package = {"result": {"resources": [
        {"url": "https://data.gov.au/x/g-naf_aug26_allstates_gda2020_psv_120.zip", "last_modified": "2026-08-20"},
        {"url": "https://data.gov.au/x/g-naf_nov26_allstates_gda94_psv_121.zip", "last_modified": "2026-12-01"},
        {"url": "https://data.gov.au/x/g-naf_nov26_allstates_gda2020_psv_121.zip", "last_modified": "2026-12-01"},
        {"url": "https://data.gov.au/x/eula.pdf", "last_modified": "2016-02-26"}]}}
    assert gnaf.current_zip_url(package).endswith("g-naf_nov26_allstates_gda2020_psv_121.zip")
    with pytest.raises(RuntimeError):
        gnaf.current_zip_url({"result": {"resources": []}})


# ---- timetables ----------------------------------------------------------------------------------------
def test_victorias_zip_of_zips_becomes_a_feed_per_folder(cache):
    outer = cache / au.GTFS_VIC.key
    outer.parent.mkdir(parents=True)
    with zipfile.ZipFile(outer, "w") as z:
        for part in ("1", "2", "5", "10"):
            z.writestr(f"{part}/google_transit.zip", f"feed {part}")
        z.writestr("readme.txt", "about")
    feeds = au.victoria_feeds()
    assert [f.id for f in feeds] == ["vic-1", "vic-2", "vic-5", "vic-10"] and [f.coach for f in feeds] == [False, False, True, False]
    assert (cache / feeds[3].source.key).read_text() == "feed 10" and feeds[0].source.attribution == "Transport Victoria (regional trains)"
    assert not outer.exists()  # unpacked once; the parts are what the build reads
    assert [f.id for f in au.victoria_feeds()] == ["vic-1", "vic-2", "vic-5", "vic-10"]


def test_feeds_come_from_publishers_and_the_rest_from_the_catalogue(cache, monkeypatch):
    monkeypatch.setattr(au, "victoria_feeds", lambda: [])
    cat = cache / "transit/feeds_v2.csv"
    cat.parent.mkdir(parents=True)
    head = ("id,data_type,location.country_code,redirect.id,status,provider,name,urls.latest,urls.direct_download,urls.license,"
            "location.bounding_box.minimum_latitude,location.bounding_box.maximum_latitude,"
            "location.bounding_box.minimum_longitude,location.bounding_box.maximum_longitude")
    rows = ["mdb-935,gtfs,AU,,active,Canberra Metro Operations,Light Rail,https://m/935.zip,,CC BY 4.0,-35.3,-35.18,149.1,149.15",
            "mdb-2449,gtfs,AU,,active,Transport for New South Wales,,https://m/2449.zip,,,-37.8,-28,140,154",
            "mdb-1086,gtfs,AU,,active,Transperth,,https://m/1086.zip,,,-35.07,-31,113.65,117",
            "mdb-674,gtfs,AU,,active,TransLink Sunbus Cairns,,https://m/674.zip,,,-17.1,-16.7,145.66,145.8",
            "mdb-2675,gtfs,AU,,active,Transport Canberra,,https://m/2675.zip,,,-35.5,-35.1,149,149.3",
            "mdb-3691,gtfs,AU,,active,Bruny Island Ferry,,https://m/3691.zip,,,-43.14,-43.1,147.25,147.36",
            "mdb-9,gtfs,NZ,,active,Auckland Transport,,https://m/9.zip,,,-37,-36,174,175"]
    cat.write_text(head + "\n" + "\n".join(rows) + "\n")
    feeds = au.feeds()
    ids = [f.id for f in feeds]
    assert ids[:2] == ["nsw", "qld-seq"] and {"qld-cns", "qld-rky", "wa-transperth", "sa-adelaide", "tas-hobart", "nt-darwin"} <= set(ids)
    assert ids[-2:] == ["mdb-935", "mdb-3691"] and len(ids) == len(set(ids)) == 2 + 18 + 2 + 3 + 1 + 2
    by_id = {f.id: f for f in feeds}
    assert by_id["qld-seq"].source.url == "https://gtfsrt.api.translink.com.au/GTFS/SEQ_GTFS.zip"
    assert all(f.timezone is None for f in feeds)  # each read on its own clock
    assert all(f.source.key.startswith("transit/au/") for f in feeds)
