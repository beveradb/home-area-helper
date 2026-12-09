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


POI_OSM = """<?xml version="1.0" encoding="UTF-8"?>
<osm version="0.6" generator="test">
  <node id="1" lat="52.570" lon="-0.250" version="1"><tag k="shop" v="supermarket"/></node>
  <node id="2" lat="52.571" lon="-0.250" version="1"><tag k="amenity" v="cafe"/></node>
  <node id="3" lat="52.572" lon="-0.250" version="1"><tag k="amenity" v="parking"/></node>
  <node id="4" lat="52.573" lon="-0.250" version="1"><tag k="leisure" v="park"/><tag k="access" v="private"/></node>
  <node id="10" lat="52.560" lon="-0.260" version="1"/>
  <node id="11" lat="52.560" lon="-0.240" version="1"/>
  <node id="12" lat="52.565" lon="-0.240" version="1"/>
  <node id="13" lat="52.565" lon="-0.260" version="1"/>
  <way id="100" version="1">
    <nd ref="10"/><nd ref="11"/><nd ref="12"/><nd ref="13"/><nd ref="10"/>
    <tag k="leisure" v="park"/><tag k="name" v="Big Park"/>
  </way>
</osm>
"""


def test_extract_pois_nodes_areas_and_park_edges(tmp_path):
    from hah.walkability.pois import PARK_EDGE_STEP_M, extract_pois

    src = tmp_path / "tiny.osm"
    src.write_text(POI_OSM)
    pois = extract_pois(src)
    assert len(pois["grocery"]) == 1 and len(pois["coffee"]) == 1
    assert sum(len(v) for c, v in pois.items() if c not in {"grocery", "coffee", "parks"}) == 0  # parking isn't a destination
    # the private park node is skipped; the 1.4 x 0.56 km park counts inside and along its edge
    perimeter_m = 2 * (1360 + 556)
    assert len(pois["parks"]) >= 1 + perimeter_m // PARK_EDGE_STEP_M - 2
    lon, lat = pois["parks"][:, 0], pois["parks"][:, 1]
    assert lon.min() >= -0.2601 and lon.max() <= -0.2399 and lat.min() >= 52.5599 and lat.max() <= 52.5651


def test_band_polygons_and_clip():
    from hah.walkability.build import ScoreGrid, band_polygons, clip_grid, utm_crs

    crs = utm_crs(-0.25, 52.57)
    from pyproj import Transformer

    x, y = Transformer.from_crs("EPSG:4326", crs, always_xy=True).transform(-0.25, 52.57)
    score = np.full((20, 30), 5.0, dtype=np.float32)  # under 10: no polygon
    score[2:8, 3:9] = 75  # band 70, near the south-west corner (row 0 = south)
    score[10:12, 20:25] = 99.5  # band 90 (capped: 90 means 90-100)
    score[15, 0] = np.nan
    g = ScoreGrid(crs, x, y, 100.0, score)
    bands = sorted(band_polygons(g), key=lambda b: b[0])
    assert [b for b, _ in bands] == [70, 90]
    p70 = bands[0][1]
    assert p70.area > 0
    # the 70 block sits 300-900 m east and 200-800 m north of the origin
    c = Transformer.from_crs("EPSG:4326", crs, always_xy=True).transform(*p70.centroid.coords[0])
    assert abs(c[0] - (x + 600)) < 60 and abs(c[1] - (y + 500)) < 60
    sub = clip_grid(g, (p70.bounds[0], p70.bounds[1], p70.bounds[2], p70.bounds[3]))
    assert sub.score.shape[0] <= 8 and sub.score.shape[1] <= 8
    assert np.nanmax(sub.score) == 75
    assert g.sample(np.array([p70.centroid.x]), np.array([p70.centroid.y]))[0] == 75


# ---- a region too big for one grid is built in chunks (Canada, 2026-12-08) -----------------------
from hah.walkability import build as B  # noqa: E402


def test_chunk_boxes_cover_the_region_exactly():
    boxes = B.chunk_boxes((-141.0, 41.7, -52.6, 83.1))
    assert boxes[0][:2] == (-141.0, 41.7) and boxes[-1][2:] == (-52.6, 83.1)
    area = sum((b[2] - b[0]) * (b[3] - b[1]) for b in boxes)
    assert abs(area - (141.0 - 52.6) * (83.1 - 41.7)) < 1e-6
    assert B.grid_cells((-141.0, 41.7, -52.6, 83.1)) > B.MAX_CELLS > B.grid_cells((5.6, 49.4, 6.7, 50.3))  # Canada, Luxembourg


def test_subgraph_keeps_only_edges_between_kept_nodes():
    g = line_graph(5, 100.0)
    keep = np.array([False, True, True, True, False])
    sub = B.subgraph(g, keep)
    assert sub.n_nodes == 3 and set(zip(sub.src.tolist(), sub.dst.tolist())) <= {(a, b) for a in range(3) for b in range(3)}
    assert sub.n_edges == sum(1 for s, d in zip(g.src, g.dst) if keep[s] and keep[d])


def test_chunks_give_the_same_bands_as_one_grid(monkeypatch):
    """A 3 km street with its shops at the west end, cut by chunk edges: the clipped chunks'
    polygons cover what one grid's do, and never cross their own chunk."""
    import shapely
    from shapely.geometry import box, shape

    g = line_graph(31, 100.0)
    west = np.array([[g.lon[0], g.lat[0]]] * 10)
    pois = {c: west[: len(w)] for c, w in S.WEIGHTS.items()}
    bbox = (float(g.lon.min()) - 0.01, float(g.lat.min()) - 0.01, float(g.lon.max()) + 0.01, float(g.lat.max()) + 0.01)
    whole = shapely.union_all([poly for v, poly in B.band_polygons(score_grid(g, pois, bbox)[0]) if v >= 50])
    monkeypatch.setattr(B, "CHUNK_LON", 0.012)
    monkeypatch.setattr(B, "CHUNK_LAT", 0.02)
    feats, stats = B.chunked_band_features(g, pois, bbox)
    feats = list(feats)
    assert stats["chunks"] >= 2 and feats
    boxes = [box(*b) for b in B.chunk_boxes(bbox, B.CHUNK_LON, B.CHUNK_LAT)]
    for f in feats:
        geom = shape(f["geometry"])
        assert any(b.buffer(1e-9).contains(geom) for b in boxes)  # clipped to one chunk
    chunked = shapely.union_all([shape(f["geometry"]) for f in feats if f["properties"]["s"] >= 50])
    # the same walkable area, give or take the grid's alignment
    assert abs(chunked.area - whole.area) / whole.area < 0.15
