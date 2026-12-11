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


def test_zero_maxspeed_ignored():
    """maxspeed=0 (seen in South Carolina) gave a zero speed and a divide-by-zero in the drive graph."""
    for value in ("0", "0 mph", "0.0", "00"):
        assert parse_maxspeed(value, "residential") is None
        assert parse_maxspeed(value, "residential", "us") is None
    for profile, default in (("gb", 30), ("us", 40)):
        r = rule("drive", {"highway": "residential", "maxspeed": "0"}, profile)
        assert r.speed_ms == pytest.approx(default / 3.6)  # the class default, as if untagged
        assert r.road_class == CLASSES["residential"]  # and not marked as a low-limit street


def test_us_profile_drive_defaults():
    expected = {"motorway": 105, "trunk": 90, "primary": 72, "secondary": 64, "tertiary": 56, "unclassified": 48,
                "road": 40, "residential": 40, "living_street": 16, "service": 16, "motorway_link": 64,
                "trunk_link": 56, "primary_link": 48, "secondary_link": 40, "tertiary_link": 32}
    for hw, kmh in expected.items():
        assert rule("drive", {"highway": hw}, "us").speed_ms == pytest.approx(kmh / 3.6), hw
    # the GB defaults are untouched, and remain the default profile
    assert rule("drive", {"highway": "residential"}).speed_ms == pytest.approx(30 / 3.6)
    assert rule("drive", {"highway": "motorway"}, "gb").speed_ms == pytest.approx(112 / 3.6)
    with pytest.raises(ValueError, match="profile"):
        rule("drive", {"highway": "residential"}, "mars")


def test_us_profile_maxspeed():
    assert parse_maxspeed("35 mph", "primary", "us") == pytest.approx(56.33, abs=0.01)
    assert parse_maxspeed("national", "primary", "us") is None  # UK national limits mean nothing here
    assert parse_maxspeed("gb:nsl_dual", "primary", "us") is None
    assert parse_maxspeed("national", "primary", "gb") == pytest.approx(96.56, abs=0.01)
    # a posted limit applies, capped at 1.25x the class default as in GB
    assert rule("drive", {"highway": "primary", "maxspeed": "45 mph"}, "us").speed_ms == pytest.approx(45 * 1.609344 / 3.6)
    assert rule("drive", {"highway": "residential", "maxspeed": "70 mph"}, "us").speed_ms == pytest.approx(40 * 1.25 / 3.6)
    r = rule("drive", {"highway": "residential", "maxspeed": "25 mph"}, "us")
    assert r.road_class == CLASSES["residential"] | URBAN_BIT
    # walking and cycling don't depend on the profile
    assert rule("walk", {"highway": "residential"}, "us") == rule("walk", {"highway": "residential"}, "gb")
    assert rule("cycle", {"highway": "residential"}, "us") == rule("cycle", {"highway": "residential"}, "gb")


def test_read_ways_uses_the_profile():
    gb, us = read_ways(FIX), read_ways(FIX, profile="us")
    assert gb.n_ways == us.n_ways
    assert np.array_equal(gb.modes["walk"].speed, us.modes["walk"].speed)
    assert not np.array_equal(gb.modes["drive"].speed, us.modes["drive"].speed)
    assert us.modes["drive"].speed[us.modes["drive"].usable].min() > 0
    from hah.roads.profiles import drive_max_ms

    assert us.modes["drive"].speed.max() <= drive_max_ms("us") + 1e-6
    assert drive_max_ms() == pytest.approx(112 / 3.6)  # GB publishes what it always has
    assert rule("drive", {"highway": "motorway", "maxspeed": "85 mph"}, "us").speed_ms == pytest.approx(drive_max_ms("us"))


def test_nl_profile_drive_defaults_and_implied_limits():
    """The Netherlands: km/h, 100 on motorways by day, 30 in residential streets, walking pace in a woonerf."""
    expected = {"motorway": 100, "trunk": 85, "primary": 80, "secondary": 70, "tertiary": 60, "unclassified": 60,
                "road": 50, "residential": 30, "living_street": 15, "service": 15, "motorway_link": 70,
                "trunk_link": 60, "primary_link": 50, "secondary_link": 45, "tertiary_link": 40}
    for hw, kmh in expected.items():
        assert rule("drive", {"highway": hw}, "nl").speed_ms == pytest.approx(kmh / 3.6), hw
    # Dutch implied limits (OSM wiki "Default speed limits", NL)
    assert parse_maxspeed("NL:urban", "residential", "nl") == 50
    assert parse_maxspeed("NL:rural", "secondary", "nl") == 80
    assert parse_maxspeed("NL:trunk", "trunk", "nl") == 100
    assert parse_maxspeed("NL:motorway", "motorway", "nl") == 100  # the daytime limit since 2020
    assert parse_maxspeed("NL:zone30", "residential", "nl") == 30
    assert parse_maxspeed("NL:zone60", "unclassified", "nl") == 60
    assert parse_maxspeed("NL:living_street", "living_street", "nl") == 15
    assert parse_maxspeed("NL:urban", "residential", "gb") is None  # other countries' codes mean nothing in GB
    assert parse_maxspeed("national", "primary", "nl") is None
    r = rule("drive", {"highway": "residential", "maxspeed": "NL:zone30"}, "nl")
    assert r.road_class == CLASSES["residential"] | URBAN_BIT
    # a road with a cycle path beside it is no place to cycle ("use_sidepath"): the path is mapped on its own
    assert rule("cycle", {"highway": "secondary", "bicycle": "use_sidepath"}, "nl") is None
    assert rule("cycle", {"highway": "cycleway"}, "nl") is not None


def test_pl_profile_drive_defaults_and_implied_limits():
    """Poland: 140 on motorways, 120 on expressways, 90 on open roads, 50 built-up (OSM wiki "Default speed limits", PL)."""
    expected = {"motorway": 140, "trunk": 110, "primary": 80, "secondary": 70, "tertiary": 60, "unclassified": 50,
                "residential": 40, "living_street": 15}
    for hw, kmh in expected.items():
        assert rule("drive", {"highway": hw}, "pl").speed_ms == pytest.approx(kmh / 3.6), hw
    assert parse_maxspeed("PL:urban", "residential", "pl") == 50
    assert parse_maxspeed("PL:rural", "secondary", "pl") == 90
    assert parse_maxspeed("PL:expressway", "trunk", "pl") == 120
    assert parse_maxspeed("PL:motorway", "motorway", "pl") == 140
    assert parse_maxspeed("PL:living_street", "living_street", "pl") == 20
    assert parse_maxspeed("PL:zone30", "residential", "pl") == 30
    assert parse_maxspeed("PL:urban", "residential", "cz") is None
