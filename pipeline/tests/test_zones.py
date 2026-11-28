import json
import shutil
import subprocess
from pathlib import Path

import pytest

from hah.zones.build import join_features, write_pmtiles, zones_meta
from hah.zones.canonical import ZoneData, rank_to_decile
from hah.zones.readers import read_england_iod2025, read_scotland_simd2020v2, read_wales_wimd2025

FIX = Path(__file__).parent / "fixtures" / "zones"


def test_england_columns_by_header_text():
    zones = read_england_iod2025(FIX / "iod2025_sample.csv")
    assert len(zones) == 5
    z = zones["E01000001"]
    assert z.nation == "eng" and z.name == "City of London 001A"
    assert z.deciles["overall"] == 8
    assert set(z.deciles) == {"overall", "income", "employment", "education", "health", "crime", "access", "environment"}


def test_wales_long_to_wide():
    zones = read_wales_wimd2025(FIX / "wimd2025_sample.csv")
    z = zones["W01000003"]
    assert z.name == "Amlwch Port"
    assert z.deciles == {
        "overall": 3, "income": 3, "employment": 4, "health": 3, "education": 4,
        "access": 7, "housing": 4, "safety": 4, "environment": 5,
    }


def test_scotland_rank_to_decile():
    assert rank_to_decile(1, 6976) == 1
    assert rank_to_decile(697, 6976) == 1
    assert rank_to_decile(698, 6976) == 2
    assert rank_to_decile(6976, 6976) == 10
    with pytest.raises(ValueError):
        rank_to_decile(0, 6976)


def test_scotland_reader():
    zones = read_scotland_simd2020v2(FIX / "simd2020v2_sample.xlsx", expect_all=False)
    z = zones["S01006506"]  # overall rank 4691 -> decile 7; housing rank 3248 -> 5
    assert z.deciles["overall"] == 7
    assert z.deciles["housing"] == 5
    assert "environment" not in z.deciles


def test_zone_validate_rejects_bad_values():
    with pytest.raises(ValueError):
        ZoneData("X", "x", "eng", {"overall": 11}).validate()
    with pytest.raises(ValueError):
        ZoneData("X", "x", "eng", {"vibes": 5}).validate()


def _square(x, y, d=0.01):
    return {"type": "Polygon", "coordinates": [[[x, y], [x + d, y], [x + d, y + d], [x, y + d], [x, y]]]}


def test_join_repairs_invalid_and_skips_unknown():
    bowtie = {"type": "Polygon", "coordinates": [[[0, 0], [1, 1], [1, 0], [0, 1], [0, 0]]]}
    feats = [
        {"properties": {"code": "A"}, "geometry": bowtie},
        {"properties": {"code": "B"}, "geometry": _square(0, 0)},
    ]
    data = {"A": ZoneData("A", "A", "eng", {"overall": 5})}
    out = list(join_features(feats, data, "code"))
    assert len(out) == 1
    assert out[0]["properties"] == {"c": "A", "n": "A", "nat": "eng", "overall": 5}
    assert out[0]["geometry"]["type"] in ("Polygon", "MultiPolygon")


@pytest.mark.skipif(shutil.which("tippecanoe") is None, reason="tippecanoe not installed")
def test_write_pmtiles_and_meta(tmp_path):
    feats = [
        {"type": "Feature", "properties": {"c": "E1", "n": "e", "nat": "eng", "overall": 3}, "geometry": _square(-1.0, 52.0)},
        {"type": "Feature", "properties": {"c": "S1", "n": "s", "nat": "sco", "overall": 9, "housing": 2}, "geometry": _square(-3.0, 56.0)},
    ]
    out = tmp_path / "zones.pmtiles"
    counts = write_pmtiles(feats, out)
    assert counts == {"eng": 1, "sco": 1}
    assert out.stat().st_size > 0
    info = subprocess.run(["pmtiles", "show", str(out)], capture_output=True, text=True, check=True).stdout
    assert "max zoom: 12" in info
    meta = zones_meta(counts, [])
    ids = [i["id"] for i in meta["indicators"]]
    assert "housing" in ids and "safety" not in ids
    assert json.dumps(meta)
