"""Canada as one region: the provinces' address CSVs joined, every province a nation in the zones."""

import pytest

from hah.regions import ca
from hah.sources import ManualDownloadRequired
from hah.zones import ca as zones_ca


def test_the_provinces_csvs_join_with_one_header(tmp_path, monkeypatch):
    monkeypatch.setenv("HAH_CACHE", str(tmp_path))
    (tmp_path / "ca").mkdir()
    for i, code in enumerate(ca.PROVINCES):
        (tmp_path / f"ca/nar-{code}.csv").write_text(f"NUMBER,STREET\n{i},Main Street\n")
    out = ca.join_provinces()
    lines = out.read_text().splitlines()
    assert lines[0] == "NUMBER,STREET" and len(lines) == 11 and lines.count("NUMBER,STREET") == 1
    assert ca.join_provinces() == out  # made once


def test_a_missing_province_says_how_to_make_it(tmp_path, monkeypatch):
    monkeypatch.setenv("HAH_CACHE", str(tmp_path))
    with pytest.raises(ManualDownloadRequired, match="make_nar_csv.py"):
        ca.join_provinces()


def test_every_province_is_a_nation_with_its_own_name():
    assert sorted(zones_ca.NATIONS) == sorted(p for p in zones_ca.PROVINCES if int(p) < 60)
    assert set(zones_ca.NATIONS.values()) == set(ca.PROVINCES)
    meta = zones_ca.national_meta({"on": 3, "qc": 2})
    assert meta["nations"]["on"] == {"name": "Ontario", "zones": 3} and meta["nations"]["bc"]["zones"] == 0
    assert "Yukon" in meta["coverageNote"] and "same province" in meta["decileNote"]


def test_the_region_is_the_whole_country():
    r = ca.REGION
    assert r["id"] == "ca" and r["name"] == "Canada"
    assert ca.COUNTRY.home == "Canada" and 2 in ca.COUNTRY.admin_levels
    # held-out municipalities as the converter writes the CSD column (name and type in capitals)
    assert all(h == h.upper() and h.endswith(")") for h in ca.HOLD_OUT)
