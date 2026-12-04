"""scripts/make_home_outline.py: the coarse state outlines in the app's region table."""

import importlib.util
from pathlib import Path

from shapely.geometry import Point, box

spec = importlib.util.spec_from_file_location("make_home_outline", Path(__file__).parents[1] / "scripts/make_home_outline.py")
mho = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mho)

# Two states that are regions, one above the other, a third state to their east, sea to the west
# and south. The lower one's coast has an island off it.
STATES = {
    "A": box(0, 0, 2, 2).union(box(-0.12, 0.9, -0.08, 1.1)),
    "B": box(0, 2, 2, 4),
    "C": box(2, 0, 4, 4),
}


def test_an_outline_contains_its_state_and_keeps_to_the_vertex_budget():
    for fips, neighbours in (("A", ["B"]), ("B", ["A"]), ("A", [])):
        ring = mho.outline(fips, STATES, neighbours)
        assert ring.contains(STATES[fips])
        assert len(ring.exterior.coords) - 1 <= mho.MAX_VERTICES and not ring.interiors


def test_two_regions_outlines_overlap_only_in_a_sliver_along_their_line():
    a, b = mho.outline("A", STATES, ["B"]), mho.outline("B", STATES, ["A"])
    both = a.intersection(b)
    # a strip along the 2-degree line, each outline at most 2.5 x FINE over it
    assert 0 < both.area < 2.2 * 5 * mho.FINE
    assert a.contains(Point(1, 1.99)) and not a.contains(Point(1, 2 + 3 * mho.FINE))
    assert b.contains(Point(1, 2.01)) and not b.contains(Point(1, 2 - 3 * mho.FINE))


def test_the_coast_is_pushed_out_to_sea_but_not_into_a_neighbours_waters():
    a = mho.outline("A", STATES, ["B"])
    assert a.contains(Point(-0.2, 1)) and a.contains(Point(1, -0.2))  # beyond the island; off the south coast
    assert not a.contains(Point(-0.2, 2.1))  # the sea off B
    assert not a.contains(Point(2.2, 1))  # C's land
