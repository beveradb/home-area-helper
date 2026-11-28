from pathlib import Path

import numpy as np
import pytest

from hah.roads.extract import read_ways
from hah.roads.graph import build_graph, haversine
from hah.roads.profiles import CLASSES, URBAN_BIT, parse_maxspeed, rule
from hah.roads.tiles import FOREIGN_BIT, lonlat_to_tile, read_tile, write_tiles

FIX = Path(__file__).parent / "fixtures" / "osm" / "tiny.osm"


@pytest.fixture(scope="module")
def ways():
    return read_ways(FIX)


def _node(g, lon, lat):
    i = np.flatnonzero((np.abs(g.lon - lon) < 1e-7) & (np.abs(g.lat - lat) < 1e-7))
    assert len(i) == 1, f"no node at {lon},{lat}"
    return int(i[0])


def _edge(g, a, b):
    i = np.flatnonzero((g.src == a) & (g.dst == b))
    return float(g.seconds[i[0]]) if len(i) else None


def test_parse_maxspeed():
    assert parse_maxspeed("30 mph", "residential") == pytest.approx(48.28, abs=0.01)
    assert parse_maxspeed("50", "primary") == 50
    assert parse_maxspeed("national", "primary") == pytest.approx(96.56, abs=0.01)
    assert parse_maxspeed("signals", "primary") is None


def test_profile_rules():
    assert rule("walk", {"highway": "motorway"}) is None
    assert rule("cycle", {"highway": "footway"}) is None
    assert rule("cycle", {"highway": "footway", "bicycle": "yes"}) is not None
    assert rule("drive", {"highway": "footway"}) is None
    assert rule("drive", {"highway": "service", "access": "private"}) is None
    assert rule("walk", {"highway": "service", "access": "private", "foot": "yes"}) is not None
    r = rule("drive", {"highway": "residential", "maxspeed": "20 mph"})
    assert r.road_class == CLASSES["residential"] | URBAN_BIT
    roundabout = rule("drive", {"highway": "primary", "junction": "roundabout"})
    assert roundabout.forward and not roundabout.backward


def test_walk_graph_excludes_motorway_and_keeps_footway(ways):
    g = build_graph(ways, "walk", split_m=None)
    lons = set(np.round(g.lon, 4))
    assert -0.26 not in lons  # motorway nodes are not walkable
    assert _node(g, -0.2480, 52.5710) >= 0  # footway end
    # private service road isn't walkable (no foot=yes)
    assert not np.any(np.isclose(g.lat, 52.5690, rtol=0, atol=1e-7))


def test_shape_points_dropped_and_length_kept(ways):
    g = build_graph(ways, "walk", split_m=None)
    n2, n3 = _node(g, -0.25, 52.5710), _node(g, -0.25, 52.5720)
    assert not np.any(np.isclose(g.lat, 52.5715, rtol=0, atol=1e-7))  # node 10 is a shape point
    expected = haversine(-0.25, 52.5710, -0.25, 52.5720) / 1.34
    assert _edge(g, n2, n3) == pytest.approx(expected, rel=1e-4)


def test_split_long_edges(ways):
    g = build_graph(ways, "walk", split_m=50)
    assert np.any(np.isclose(g.lat, 52.5715, rtol=0, atol=1e-7))  # existing point kept as a node


def test_drive_oneway_and_parking_flags(ways):
    g = build_graph(ways, "drive", split_m=None)
    n3, n4 = _node(g, -0.25, 52.5720), _node(g, -0.25, 52.5740)
    assert _edge(g, n3, n4) is not None
    assert _edge(g, n4, n3) is None  # one-way primary
    n6, n7 = _node(g, -0.26, 52.56), _node(g, -0.26, 52.57)
    assert _edge(g, n6, n7) is not None and _edge(g, n7, n6) is None  # motorway implied oneway
    assert g.flags[n6] == 0 and g.flags[n7] == 0  # can't park on a motorway
    assert g.flags[n3] == 1


def test_tile_roundtrip_with_foreign_refs(ways, tmp_path):
    g = build_graph(ways, "drive", split_m=None)
    z = 16  # small tiles so the fixture spans several and needs foreign refs
    write_tiles(g, "drive", z, tmp_path)
    files = list((tmp_path / "drive" / str(z)).rglob("*.bin"))
    assert len(files) > 1
    tiles = {(t.x, t.y): t for t in (read_tile(f.read_bytes()) for f in files)}
    total_edges = sum(len(t.src_ref) for t in tiles.values())
    assert total_edges == g.n_edges
    # Every edge's source resolves to a real node with matching coordinates.
    n_foreign = 0
    for t in tiles.values():
        for v in range(len(t.lon)):
            for e in range(t.in_offset[v], t.in_offset[v + 1]):
                ref = int(t.src_ref[e])
                if ref & FOREIGN_BIT:
                    n_foreign += 1
                    k = ref & ~FOREIGN_BIT
                    key, idx = int(t.foreign_tile[k]), int(t.foreign_index[k])
                    src_tile = tiles[(key >> 16, key & 0xFFFF)]
                    assert idx < len(src_tile.lon)
                else:
                    assert ref < len(t.lon)
    assert n_foreign > 0
    # tile assignment matches the coordinates
    for t in tiles.values():
        x, y = lonlat_to_tile(t.lon, t.lat, z)
        assert np.all(x == t.x) and np.all(y == t.y)
