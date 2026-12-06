"""The Netherlands' measure: the Leefbaarometer 2024 per buurt, as deciles among Dutch buurten."""

from hah.zones.build import MAX_ZOOM
from hah.zones.canonical import CANONICAL
from hah.zones.leefbaarometer import INDICATORS, deciles, leefbaarometer_meta, read_scores

HEADER = '"bu_code","bu_naam","jaar","lbm","afw","fys","onv","soc","vrz","won"\n'


def _csv(tmp_path, rows):
    p = tmp_path / "scores.csv"
    p.write_text(HEADER + "".join(rows))
    return p


def test_deciles_rank_higher_as_better():
    d = deciles({f"b{i}": float(i) for i in range(20)})
    assert d["b0"] == 1 and d["b1"] == 1 and d["b19"] == 10 and d["b10"] == 6
    assert deciles({"a": 1.0, "b": 1.0, "c": 2.0}) == {"a": 1, "b": 1, "c": 7}  # equal values, one decile


def test_read_scores_takes_the_year_and_ranks_each_dimension(tmp_path):
    rows = [
        '"BU1","Oud",2022,9,0,0,0,0,0,0\n',  # another year: ignored
        *[f'"BU{i}","Buurt {i}",2024,{4 + i / 100},0,{i},{-i},0.{i},{i},{i}\n' for i in range(1, 11)],
        '"BU99","Leeg",2024,NA,NA,NA,NA,NA,NA,NA\n',  # no score: no zone
        '"BU98","Half",2024,4.5,0.4,NA,NA,NA,NA,NA\n',  # a score, no dimensions (as before 2014)
    ]
    z = read_scores(_csv(tmp_path, rows))
    assert set(z) == {f"BU{i}" for i in range(1, 11)} | {"BU98"}
    assert z["BU1"].name == "Buurt 1" and z["BU1"].nation == "nl"
    assert z["BU98"].deciles == {"overall": 10}  # the highest score of the eleven
    assert z["BU10"].deciles["environment"] == 10 and z["BU10"].deciles["safety"] == 1  # onv = -10: the worst
    assert set(z["BU5"].deciles) == set(INDICATORS)


def test_every_indicator_is_canonical_and_the_meta_says_what_it_is():
    assert set(INDICATORS) <= set(CANONICAL)
    meta = leefbaarometer_meta(13987, [{"name": "x", "licence": "CC0"}])
    assert meta["maxzoom"] == MAX_ZOOM and meta["nations"] == {"nl": {"name": "the Netherlands", "zones": 13987}}
    ids = [i["id"] for i in meta["indicators"]]
    assert ids[0] == "overall" and "cohesion" in ids
    overall = meta["indicators"][0]
    assert overall["label"] == "Liveability" and overall["featured"] and overall["words"]["chip"] == "Liveability"
    assert "origin" in overall["words"]["help"]  # says what it leaves out
    assert all(i["words"]["levels"][0]["value"] == 0 for i in meta["indicators"])


def test_the_real_2024_file_when_cached():
    """Against the published file, when it's in the cache (not in CI)."""
    import pytest

    from hah.sources import cache_dir

    p = cache_dir() / "nl/lbm-buurten-2002-2024.csv"
    if not p.exists():
        pytest.skip("Leefbaarometer scores not cached")
    z = read_scores(p)
    assert 13_900 <= len(z) <= 14_574
    tops = sum(1 for v in z.values() if v.deciles["overall"] == 10)
    assert abs(tops - len(z) / 10) < 50
