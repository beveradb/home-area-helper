"""The homearea.info economic-hardship index from ACS 5-year tables (hah/zones/acs.py).

The fixture is a made-up state "99" written as real table-based summary files: one
pipe-delimited file per table, estimate and margin columns interleaved, national rows mixed in.
"""

import csv
import gzip
import math
import shutil
import subprocess
from pathlib import Path

import numpy as np
import pytest

from hah.zones import acs

FIX = Path(__file__).parent / "fixtures" / "acs"
JAM = -666666666  # the Census "no estimate" value


def block_group(**over) -> dict[str, float]:
    """An ordinary block group (1,000 people, 400 households); override any estimate cell."""
    cells = {
        "B01003_E001": 1000, "B25003_E001": 400,
        "C17002_E001": 1000, "C17002_E002": 50, "C17002_E003": 50, "C17002_E004": 50, "C17002_E005": 50,
        "B19013_E001": 60000,
        "B23025_E003": 500, "B23025_E005": 25,
        "B15003_E001": 700, **{f"B15003_E{i:03d}": 5 for i in range(2, 17)}, **{f"B15003_E{i:03d}": 50 for i in range(22, 26)},
        "B22010_E001": 400, "B22010_E002": 40,
        "B25014_E001": 400, **{f"B25014_E{i:03d}": 2 for i in (5, 6, 7, 11, 12, 13)},
        "B25044_E001": 400, "B25044_E003": 10, "B25044_E010": 10,
        "B28002_E001": 400, "B28002_E002": 360,
        "B27010_E018": 300, "B27010_E034": 300, "B27010_E033": 30, "B27010_E050": 30,
    }
    cells.update(over)
    return cells


def write_acs(cache: Path, rows: dict[str, dict[str, float]]) -> None:
    """Write ``rows`` (GEO_ID -> estimate cells) as table files in the pipeline's source cache."""
    out = cache / "us" / "acs"
    out.mkdir(parents=True, exist_ok=True)
    for table in acs.TABLES:
        prefix = table.upper() + "_E"
        cols = sorted({c for r in rows.values() for c in r if c.startswith(prefix)})
        header = ["GEO_ID"] + [x for c in cols for x in (c, c.replace("_E", "_M"))]
        lines = ["|".join(header), "|".join(["0100000US"] + ["1"] * (len(header) - 1))]  # a national row to skip
        for geo_id, r in rows.items():
            lines.append("|".join([geo_id] + [x for c in cols for x in (str(r.get(c, 0)), "7")]))
        (out / f"acsdt5y{acs.VINTAGE}-{table}.dat").write_text("\n".join(lines) + "\n")


@pytest.fixture
def cache(tmp_path, monkeypatch):
    c = tmp_path / "cache"
    monkeypatch.setenv("HAH_CACHE", str(c))
    return c


def bg(geoid: str) -> str:
    return "1500000US" + geoid


def tract(geoid: str) -> str:
    return "1400000US" + geoid


def varied(n: int, tract_id: str = "99001000100") -> dict[str, dict[str, float]]:
    """``n`` block groups of one tract with steadily rising hardship (so every input varies)."""
    return {
        bg(f"{tract_id}{i}"): block_group(
            B19013_E001=90000 - 5000 * i, C17002_E002=20 + 10 * i, B23025_E005=10 + 5 * i, B22010_E002=20 + 10 * i,
            B25044_E003=5 + 3 * i, B28002_E002=380 - 10 * i, B27010_E033=10 + 5 * i, B15003_E002=5 + 4 * i,
            B15003_E022=80 - 6 * i, B25014_E005=1 + i)
        for i in range(n)
    }


def test_decile_rule_and_tie_break():
    # 25 scored areas: 10 - floor(10 * i / n), i counted from the least hardship
    scores = {f"99001000100{i:02d}": float(i) for i in range(25)}
    d = acs.deciles(scores)
    assert [d[f"99001000100{i:02d}"] for i in range(25)] == [10 - (10 * i) // 25 for i in range(25)]
    assert d["9900100010000"] == 10 and d["9900100010024"] == 1  # 10 = least hardship
    # equal scores are split by GEOID, lower GEOID first (so it takes the better decile)
    tied = acs.deciles({"B": 0.0, "A": 0.0, "C": -1.0, "D": 0.0, "E": 2.0})
    assert tied == {"C": 10, "A": 8, "B": 6, "D": 4, "E": 2}
    assert acs.deciles({}) == {}


def test_small_population_or_few_households_gets_no_score(cache):
    rows = varied(6)
    rows[bg("990010002001")] = block_group(B01003_E001=99)
    rows[bg("990010002002")] = block_group(B25003_E001=29)
    rows[bg("990010002003")] = block_group(B01003_E001=100, B25003_E001=30)
    write_acs(cache, rows)
    scores = acs.acs_scores("99")
    assert "990010002001" not in scores and "990010002002" not in scores
    assert "990010002003" in scores
    assert len(scores) == 7


def test_missing_median_income_is_imputed_from_its_tract(cache):
    rows = varied(6)
    rows[bg("990020001001")] = block_group(B19013_E001=150000)  # stated
    rows[bg("990030001001")] = block_group(B19013_E001=JAM)  # suppressed; its tract says 150,000
    rows[tract("99003000100")] = block_group(B19013_E001=150000)
    rows[bg("990040001001")] = block_group(B19013_E001=JAM)  # suppressed and no tract row: state median
    write_acs(cache, rows)
    scores = acs.acs_scores("99")
    assert scores["990030001001"] == pytest.approx(scores["990020001001"], abs=1e-12)
    assert scores["990040001001"] > scores["990020001001"]  # the median income is lower, so more hardship
    # a top-coded or bottom-coded income is a value, not missing
    x = acs.indicators({"B19013_E001": np.array([250001.0, 2499.0, JAM, 0.0])})
    assert x["medinc"][0] == pytest.approx(-math.log(250001)) and x["medinc"][1] == pytest.approx(-math.log(2499))
    assert np.isnan(x["medinc"][2]) and np.isnan(x["medinc"][3])


def test_zero_denominator_is_missing_not_zero(cache):
    d = {k: np.array([float(v)]) for k, v in block_group(B23025_E003=0, B23025_E005=0, B27010_E018=0, B27010_E034=0).items()}
    x = acs.indicators(d)
    assert np.isnan(x["unemp"][0]) and np.isnan(x["unins"][0])  # nobody in the labour force: unknown, not 0%
    assert x["snap"][0] == pytest.approx(0.1) and x["pov150"][0] == pytest.approx(0.2)
    assert x["nointernet"][0] == pytest.approx(0.1) and x["noba"][0] == pytest.approx(1 - 200 / 700)

    # in the index: the gap is filled from the tract, so it scores as its neighbour with that rate
    rows = varied(6)
    rows[bg("990050001001")] = block_group(B23025_E003=0, B23025_E005=0)
    rows[bg("990050001002")] = block_group(B23025_E003=500, B23025_E005=100)
    rows[tract("99005000100")] = block_group(B23025_E003=500, B23025_E005=100)
    write_acs(cache, rows)
    scores = acs.acs_scores("99")
    assert scores["990050001001"] == pytest.approx(scores["990050001002"], abs=1e-12)


def test_more_than_two_missing_inputs_gets_no_score(cache):
    rows = varied(6)
    two = dict(B23025_E003=0, B23025_E005=0, B19013_E001=JAM)
    rows[bg("990060001001")] = block_group(**two)
    rows[bg("990060001002")] = block_group(**two, B22010_E001=0, B22010_E002=0)
    write_acs(cache, rows)
    scores = acs.acs_scores("99")
    assert "990060001001" in scores
    assert "990060001002" not in scores


def test_scores_are_clipped_equal_weight_z_means(cache):
    rows = varied(10)
    write_acs(cache, rows)
    scores = acs.acs_scores("99")
    ids = sorted(scores)
    vals = [scores[i] for i in ids]
    assert vals == sorted(vals)  # hardship rises with i in the fixture
    assert abs(sum(vals)) < 1e-9  # z-scores centre on zero
    assert max(abs(v) for v in vals) <= acs.WINSOR


def test_acs_index_returns_zone_data(cache):
    write_acs(cache, {**varied(10), bg("990010002001"): block_group(B01003_E001=10)})
    zones = acs.acs_index("99", "zz")
    assert len(zones) == 10 and "990010002001" not in zones
    z = zones["990010001000"]
    assert z.code == "990010001000" and z.nation == "zz" and z.deciles == {"overall": 10}
    assert zones["990010001009"].deciles == {"overall": 1}
    for zone in zones.values():
        zone.validate()
    assert sorted(z.deciles["overall"] for z in zones.values()) == list(range(1, 11))


def test_block_group_name():
    assert acs.block_group_name("450190021031") == "Block group 1, tract 21.03"
    assert acs.block_group_name("450059705002") == "Block group 2, tract 9705"


def test_only_estimates_of_the_state_are_read(cache):
    rows = varied(3)
    rows["1500000US980010001001"] = block_group()  # another state
    rows["0500000US99001"] = block_group()  # a county row of this state
    write_acs(cache, rows)
    ids, cols = acs.load("99")
    assert len(ids) == 3 and all(i.startswith("1500000US99") for i in ids)
    assert not any("_M" in c for c in cols)
    assert cols["B01003_E001"].tolist() == [1000.0] * 3


@pytest.mark.skipif(shutil.which("ogr2ogr") is None, reason="GDAL not installed")
def test_iter_block_groups_reads_the_boundary_zip(cache, tmp_path):
    src = tmp_path / "cb_2024_99_bg_500k.geojson"
    src.write_text(
        '{"type":"FeatureCollection","crs":{"type":"name","properties":{"name":"urn:ogc:def:crs:EPSG::4269"}},"features":['
        '{"type":"Feature","properties":{"GEOID":"990010001001","ALAND":5},'
        '"geometry":{"type":"Polygon","coordinates":[[[-80,33],[-79.9,33],[-79.9,33.1],[-80,33.1],[-80,33]]]}}]}'
    )
    shp_dir = tmp_path / "shp"
    shp_dir.mkdir()
    subprocess.run(["ogr2ogr", "-f", "ESRI Shapefile", str(shp_dir / "cb_2024_99_bg_500k.shp"), str(src)], check=True)
    (cache / "us").mkdir(parents=True)
    shutil.make_archive(str(cache / "us" / "cb_2024_99_bg_500k"), "zip", shp_dir)
    feats = list(acs.iter_block_groups("99"))
    assert len(feats) == 1
    assert feats[0]["properties"] == {"GEOID": "990010001001"}
    assert feats[0]["geometry"]["type"] == "Polygon"
    assert feats[0]["geometry"]["coordinates"][0][0] == pytest.approx([-80, 33], abs=1e-4)


@pytest.mark.network
def test_south_carolina_reproduces_the_prototype():
    """Needs the ACS 2020-2024 table files (about 680 MB, downloaded once into the source cache)."""
    with gzip.open(FIX / "sc_bg_deprivation.csv.gz", "rt") as f:
        expected = {r["GEOID"]: int(float(r["decile"])) for r in csv.DictReader(f) if r["decile"]}
    zones = acs.acs_index("45", "sc")
    assert len(expected) == 3371 and len(zones) == 3371
    assert set(zones) == set(expected)
    same = sum(zones[g].deciles["overall"] == d for g, d in expected.items())
    assert same / len(expected) >= 0.99, f"only {same} of {len(expected)} deciles match the prototype"
    counts = np.bincount([z.deciles["overall"] for z in zones.values()], minlength=11)[1:]
    assert counts.min() >= 337 and counts.max() <= 338
