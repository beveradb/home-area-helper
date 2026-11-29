import numpy as np
import pytest

from hah.roads.graph import Graph
from hah.walkability import score as S
from hah.walkability.build import _box_sum, score_grid
from hah.walkability.pois import classify


def line_graph(n: int, step_m: float) -> Graph:
    """n nodes on a straight east-west line near Peterborough, step_m apart, both directions."""
    lat = 52.57
    dlon = step_m / (111_320 * np.cos(np.radians(lat)))
    lon = -0.24 + np.arange(n) * dlon
    a = np.arange(n - 1)
    src = np.concatenate([a, a + 1])
    dst = np.concatenate([a + 1, a])
    secs = np.full(len(src), step_m / S.WALK_MS, dtype=np.float32)
    return Graph(lon, np.full(n, lat), np.ones(n, np.uint8), src, dst, secs, np.zeros(len(src), np.uint8))


def test_k_nearest_distinct_sources_sorted():
    g = line_graph(10, 100.0)
    csr = S.reverse_csr(g)
    # sources at nodes 0 and 9, plus a duplicate path to node 0 must not count twice
    d = S.k_nearest(*csr, np.array([0, 9]), np.array([0.0, 50.0]), 3, 5000.0)
    assert d.shape == (10, 3)
    assert d[0, 0] == pytest.approx(0.0, abs=1e-3)
    assert d[0, 1] == pytest.approx(950.0, rel=1e-3)
    assert np.isinf(d[0, 2])  # only two distinct sources exist
    assert d[5, 0] == pytest.approx(450.0, rel=1e-3)  # 500 from node 0 vs 400 + 50 from node 9
    assert d[5, 1] == pytest.approx(500.0, rel=1e-3)
    assert np.all(np.diff(d[:, :2], axis=1) >= 0)


def test_k_nearest_respects_cutoff():
    g = line_graph(30, 100.0)
    d = S.k_nearest(*S.reverse_csr(g), np.array([0]), np.array([0.0]), 1, 1050.0)
    assert np.isfinite(d[10, 0]) and np.isinf(d[11, 0])


def test_decay_shape():
    v = S.decay(np.array([0, 300, 0.25 * S.MILE_M, S.MILE_M, 1.5 * S.MILE_M, 5000]))
    assert v[0] == v[1] == v[2] == 1.0
    assert v[3] == pytest.approx(0.125)
    assert v[4] == 0 and v[5] == 0
    assert np.all(np.diff(v) <= 0)


def test_weights_total_matches_walk_score():
    assert S.TOTAL_WEIGHT == pytest.approx(15.0)


@pytest.mark.parametrize(
    "tags,cats",
    [
        ({"shop": "supermarket"}, ["grocery"]),
        ({"shop": "convenience"}, ["grocery"]),
        ({"shop": "clothes"}, ["shopping"]),
        ({"shop": "vacant"}, []),
        ({"shop": "books"}, ["books"]),
        ({"amenity": "library"}, ["books"]),
        ({"amenity": "pub"}, ["restaurants"]),
        ({"amenity": "cafe"}, ["coffee"]),
        ({"amenity": "post_office"}, ["banks"]),
        ({"leisure": "park"}, ["parks"]),
        ({"leisure": "garden", "access": "private"}, []),
        ({"leisure": "park", "access": "private"}, []),
        ({"leisure": "park", "access": "permissive"}, ["parks"]),
        ({"amenity": "school", "access": "private"}, []),
        ({"leisure": "sports_centre"}, ["entertainment"]),
        ({"amenity": "parking"}, []),
    ],
)
def test_classify(tags, cats):
    assert classify(tags) == cats


def test_box_sum():
    a = np.zeros((5, 5))
    a[2, 2] = 1
    s = _box_sum(a, 1)
    assert s.shape == a.shape
    assert s[1:4, 1:4].sum() == 9 and s.sum() == 9


def test_score_grid_town_centre_beats_outskirts():
    # a 3 km street with every kind of destination clustered at its west end
    g = line_graph(31, 100.0)
    west = np.array([[g.lon[0], g.lat[0]]] * 10)
    pois = {c: west[: len(w)] for c, w in S.WEIGHTS.items()}
    grid, stats = score_grid(g, pois)
    near = grid.sample(np.array([g.lon[0]]), np.array([g.lat[0]]))[0]
    far = grid.sample(np.array([g.lon[-1]]), np.array([g.lat[-1]]))[0]
    assert near > 80
    assert far < 5
    assert stats["cellsWithData"] > 0
