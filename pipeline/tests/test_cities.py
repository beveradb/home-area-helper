"""City Finder's towns (hah/cities): which places are towns, what is in them, and the file."""

import numpy as np
import pytest

from hah.cities.towns import OsmPlace, find_towns, from_moll, split_cells, to_moll

KM = 1000.0


class FakeRasters:
    """Two rasters around one corner: 1 km settlement classes, and people per 1 km cell spread
    evenly over its hundred 100 m cells. Row 0 is the north."""

    def __init__(self, smod, people, lon=-0.5, lat=52.0):
        x, y = to_moll(lon, lat)
        self.x0, self.y1 = float(np.floor(x / KM) * KM), float(np.floor(y / KM) * KM)
        self.s = np.asarray(smod)
        self.p = np.kron(np.asarray(people, dtype=float) / 100, np.ones((10, 10)))

    def at(self, row, col):
        return from_moll(self.x0 + (col + 0.5) * KM, self.y1 - (row + 0.5) * KM)

    def smod(self, bounds):
        return self.s, self.x0, self.y1, KM

    def pop1k(self, bounds):
        return self.p.reshape(len(self.s), 10, -1, 10).sum((1, 3))

    def pop(self, bounds):
        w, s, e, n = bounds
        c0, c1 = int(round((w - self.x0) / 100)), int(round((e - self.x0) / 100))
        r0, r1 = int(round((self.y1 - n) / 100)), int(round((self.y1 - s) / 100))
        return self.p[r0:r1, c0:c1], w, n, 100.0


EVERYWHERE = (-1.5, 51.0, 2.0, 53.0)


def towns(smod, people, places, bbox=EVERYWHERE, within=None):
    r = FakeRasters(smod, people)
    return find_towns(bbox, within, [OsmPlace(n, k, *r.at(*rc), pop) for n, k, rc, pop in places], r)


def test_touching_towns_are_split_by_size():
    smod = np.full((1, 21), 30)
    got, _ = towns(smod, np.full((1, 21), 10_000), [("A", "city", (0, 0), 1_000_000), ("B", "town", (0, 20), 100_000)])
    by = {t.name: t.people for t in got}
    assert by["A"] > by["B"] >= 10_000
    assert by["A"] + by["B"] == 210_000


def test_a_district_well_inside_a_city_is_part_of_it():
    """Wimbledon is tagged as a town; nobody choosing a town means it rather than London."""
    places = [("City", "city", (0, 0), 2_000_000), ("District", "town", (0, 5), 60_000)]
    got, _ = towns(np.full((1, 30), 30), np.full((1, 30), 5000), places)
    assert [(t.name, t.people) for t in got] == [("City", 150_000)]


def test_a_commuter_town_keeps_its_own_outskirts():
    """Woking, 38 km from London and joined to it: the streets a few km round it are Woking's,
    even where the map gives it no population."""
    places = [("City", "city", (0, 0), 8_800_000), ("Woking", "town", (0, 38), None)]
    got, _ = towns(np.full((1, 42), 23), np.full((1, 42), 5000), places)
    woking = next(t for t in got if t.name == "Woking")
    assert 40_000 <= woking.people <= 60_000


def test_areas_that_touch_only_at_a_corner_are_separate():
    smod = np.array([[23, 11], [11, 23]])
    owner = split_cells(smod, (0.0, 2 * KM), KM, [OsmPlace("A", "town", 0, 0, 9000)], [(500.0, 1500.0)], np.full((2, 2), 9000.0))
    assert owner.tolist() == [[0, -1], [-1, -1]]


def test_sparse_cells_belong_to_no_town():
    owner = split_cells(np.array([[23, 21, 13]]), (0.0, KM), KM, [OsmPlace("A", "town", 0, 0, 9000)], [(500.0, 500.0)], np.full((1, 3), 9000.0))
    assert owner.tolist() == [[0, -1, -1]]


def test_a_village_names_an_area_with_no_town():
    got, _ = towns([[23, 23]], [[4000, 4000]], [("Small", "village", (0, 0), 900), ("Big", "village", (0, 1), 3000)])
    assert [(t.name, t.people) for t in got] == [("Big", 8000)]


def test_a_suburb_is_not_split_out_of_a_city():
    got, _ = towns([[30, 30]], [[9000, 9000]], [("City", "city", (0, 0), 18_000), ("Leafy", "suburb", (0, 1), 9000)])
    assert [(t.name, t.people) for t in got] == [("City", 18_000)]


@pytest.mark.parametrize("people,kept", [(4999, 0), (5000, 1)])
def test_towns_under_5000_people_are_left_out(people, kept):
    got, cells = towns([[23]], [[people]], [("A", "town", (0, 0), None)])
    assert len(got) == kept
    assert (cells.town >= 0).sum() == kept * 100


def test_a_town_without_a_population_counts_as_10000():
    places = [("A", "town", (0, 0), 10_000), ("B", "town", (0, 4), None)]
    got, _ = towns(np.full((1, 5), 23), np.full((1, 5), 6000), places)
    assert sorted(t.people for t in got) == [12_000, 18_000]  # the middle cell goes to one of them


def test_a_town_outside_the_region_is_left_out():
    places = [("In", "town", (0, 0), None), ("Out", "town", (0, 2), None)]
    edge = FakeRasters([[23, 11, 23]], [[9000, 0, 9000]]).at(0, 1)[0]
    got, cells = towns([[23, 11, 23]], [[9000, 0, 9000]], places, within=lambda lon, lat: lon < edge)
    assert [t.name for t in got] == ["In"]
    assert set(cells.town.tolist()) == {0}


def test_a_town_whose_point_is_just_off_its_streets_is_found():
    """A harbour town's point can sit on a water cell."""
    got, _ = towns([[10, 23]], [[0, 8000]], [("Port", "town", (0, 0), 8000)])
    assert [t.name for t in got] == ["Port"]


def test_ids_are_stable_whatever_order_places_come_in():
    places = [("Newport", "town", (0, 0), 9000), ("Newport", "town", (0, 2), 9000), ("東區", "town", (2, 0), 9000)]
    smod = [[23, 11, 23], [11, 11, 11], [23, 11, 11]]
    people = [[9000, 0, 7000], [0, 0, 0], [6000, 0, 0]]
    ids = lambda ps: {(t.id, t.people) for t in towns(smod, people, ps)[0]}  # noqa: E731
    assert ids(places) == ids(places[::-1]) == {("newport", 9000), ("newport-2", 7000), ("東區", 6000)}


def test_outline_covers_the_town():
    from shapely.geometry import Point

    got, _ = towns([[23, 23]], [[5000, 5000]], [("A", "town", (0, 0), None)])
    assert got[0].outline.contains(Point(got[0].lon, got[0].lat))
