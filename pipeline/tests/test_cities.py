"""City Finder's towns (hah/cities): which places are towns, what is in them, and the file."""

import numpy as np
import pytest

from hah.cities import towns as _towns
from hah.cities.towns import OsmPlace, find_towns, from_moll, split_cells, to_moll

KM = 1000.0


@pytest.fixture(autouse=True)
def _official_afresh():
    """A test that brings its own official places mustn't leave them for the next."""
    _towns._official_by_name.cache_clear()
    yield
    _towns._official_by_name.cache_clear()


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


def towns(smod, people, places, bbox=EVERYWHERE, within=None, abroad=None):
    r = FakeRasters(smod, people)
    return find_towns(bbox, within, [OsmPlace(n, k, *r.at(*rc), pop) for n, k, rc, pop in places], r, abroad)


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


def test_a_city_of_its_own_beside_a_giant_stays_a_city():
    """Jersey City, across the river from Manhattan and well inside the circle New York would need."""
    places = [("Giant", "city", (0, 0), 8_000_000), ("Jersey", "city", (0, 8), 290_000), ("Borough", "town", (0, 4), 300_000), ("Old City", "city", (0, 2), 8_000)]
    got, _ = towns(np.full((1, 40), 30), np.full((1, 40), 9000), places)
    by = {t.name: t.people for t in got}
    assert set(by) == {"Giant", "Jersey"}  # a borough, and the City of London, are the giant's
    assert 27_000 <= by["Jersey"] <= 90_000
    assert by["Giant"] > by["Jersey"]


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


def test_suburbs_belong_to_a_town_and_countryside_to_none():
    """Class 21 is where most Americans live: without it Charleston came out at a quarter of its size."""
    owner = split_cells(np.array([[23, 21, 13]]), (0.0, KM), KM, [OsmPlace("A", "town", 0, 0, 9000)], [(500.0, 500.0)], np.full((1, 3), 9000.0))
    assert owner.tolist() == [[0, 0, -1]]


def test_thin_suburbs_do_not_stretch_a_city_over_its_neighbours():
    """A city's reach is drawn at the density its people live at, not at the average of every cell."""
    people = np.array([[9000.0] * 10 + [300.0] * 30])
    smod = np.array([[30] * 10 + [21] * 30])
    got, _ = towns(smod, people, [("City", "city", (0, 4), 90_000), ("Next", "town", (0, 24), 10_000)])
    assert {t.name for t in got} == {"City", "Next"}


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


def test_a_border_town_does_not_take_in_the_city_across_the_border():
    """El Paso, joined to Ciudad Juárez: the extract has no Mexican places to share the cells with."""
    from shapely.geometry import box

    r = FakeRasters(np.full((1, 10), 30), np.full((1, 10), 9000))
    line = (r.at(0, 3)[0] + r.at(0, 4)[0]) / 2
    places = [("El Paso", "city", (0, 1), 30_000), ("Over There", "city", (0, 8), None)]
    got, cells = towns(np.full((1, 10), 30), np.full((1, 10), 9000), places, abroad=box(line, 50, 5, 54))
    assert [(t.name, t.people) for t in got] == [("El Paso", 36_000)]
    assert cells.lon.max() < line


def test_a_town_at_the_border_is_still_its_own_countrys(monkeypatch):
    """Nogales: the world map's border is drawn to a kilometre or so, and put its centre in Arizona."""
    from shapely.geometry import box

    from hah.cities import towns as T

    r = FakeRasters(np.full((1, 10), 30), np.full((1, 10), 9000))
    line = (r.at(0, 3)[0] + r.at(0, 4)[0]) / 2
    lon, lat = r.at(0, 3)
    monkeypatch.setattr(T, "official_places", lambda: [["Nogales", lon, lat, 200_000, "MX", "26"], ["Johor", lon, lat, 900_000, "MY", "01"]])
    for name, found in (("Nogales", [("Nogales", 54_000)]), ("Heroica Nogales", [("Heroica Nogales", 54_000)]), ("Johor", []), ("Unheard Of", [])):
        places = [OsmPlace(name, "city", lon, lat, 200_000)]
        got, _ = find_towns(EVERYWHERE, None, places, r, box(-5, 50, line, 54), "MX")
        assert [(t.name, t.people) for t in got] == found, name


def test_a_town_swallowed_by_a_bigger_one_leaves_no_sliver():
    """West Bromwich, whose centre is inside Birmingham's circle, came out as 10,000 people at its rim."""
    places = [("Big", "city", (0, 0), 1_000_000), ("Inside", "town", (0, 9), 150_000)]
    got, _ = towns(np.full((1, 16), 30), np.full((1, 16), 5000), places)
    centre = next(t for t in got if t.name == "Big")
    assert centre.people == 80_000 or {t.name: t.people for t in got}["Inside"] >= 25_000


@pytest.mark.parametrize("apart", [2, 5, 8])
def test_a_city_across_the_river_from_a_giant_keeps_its_own_side(apart):
    """Gatineau's middle is 2 km from Ottawa's, Jersey City's 6 km from New York's: each was once a
    sliver of itself, or gone."""
    grid = np.full((20, 20), 30), np.full((20, 20), 3000)  # 1.2 million people, about what the two have
    got, _ = towns(*grid, [("Giant", "city", (10, 10), 1_000_000), ("Across", "city", (10 - apart, 10), 290_000)])
    by = {t.name: t.people for t in got}
    assert 0.5 * 290_000 <= by["Across"] <= 1.5 * 290_000
    assert by["Giant"] > 1.5 * by["Across"]


def test_a_town_mostly_inside_bigger_ones_is_counted_with_them():
    grid = np.full((40, 40), 30), np.full((40, 40), 3000)
    got, _ = towns(*grid, [("Giant", "city", (20, 20), 1_000_000), ("District", "town", (14, 20), 290_000)])
    assert [t.name for t in got] == ["Giant"]


def test_the_biggest_place_is_never_the_one_swallowed():
    """Canberra, mapped as a small middle among districts that are towns: still listed."""
    places = [("Capital", "city", (0, 10), 450_000), ("North", "town", (0, 6), 100_000), ("South", "town", (0, 14), 100_000)]
    got, _ = towns(np.full((1, 24), 30), np.full((1, 24), 9000), places)
    assert "Capital" in {t.name for t in got}


def test_a_place_with_no_population_on_the_map_takes_the_official_one(monkeypatch):
    """Gatineau, 290,000 people and no population tag, counted as 10,000 beside Ottawa."""
    from hah.cities import towns as T

    monkeypatch.setattr(T, "official_places", lambda: [["Gatineau", 0.5, 45.5, 290_000, "CA", "10"], ["Elsewhere", 9.0, 45.5, 50_000, "CA", "10"]])
    tagged = T.with_official([OsmPlace("Gatineau", "city", 0.51, 45.49, None), OsmPlace("Gatineau", "city", 0.51, 45.49, 5), OsmPlace("Elsewhere", "town", 0.5, 45.5, None)])
    assert [p.people for p in tagged] == [290_000, 5, None]


def test_a_citys_districts_mapped_as_towns_are_the_city():
    """Canberra is mapped as a small middle and half a dozen towns; some stand apart from it."""
    smod = [[30, 30, 30, 11, 23, 23]]
    people = [[9000, 9000, 9000, 0, 9000, 9000]]
    places = [("Canberra", "city", (0, 0), 60_000), ("Belconnen", "town", (0, 2), 30_000), ("Tuggeranong", "town", (0, 4), 30_000)]
    r = FakeRasters(smod, people)
    ps = [OsmPlace(n, k, *r.at(*rc), pop) for n, k, rc, pop in places]
    got, cells = find_towns(EVERYWHERE, None, ps, r, parts={"Canberra": ("Belconnen", "Tuggeranong")})
    assert [(t.name, t.people) for t in got] == [("Canberra", 45_000)]
    assert len(cells.lon) == 500
    # a district of that name by another city is its own town
    assert len(find_towns(EVERYWHERE, None, ps, r, parts={"Darwin": ("Belconnen",)})[0]) == 3


def test_one_place_mapped_twice_is_one_town():
    got, _ = towns([[23]], [[9000]], [("A", "town", (0, 0), None), ("A", "town", (0, 0), 9000)])
    assert [(t.id, t.people) for t in got] == [("a", 9000)]


def test_every_region_knows_its_own_country():
    import importlib
    import pkgutil

    import hah.regions
    from hah.area import home_countries

    for m in pkgutil.iter_modules(hah.regions.__path__):
        region = getattr(importlib.import_module(f"hah.regions.{m.name}"), "REGION", None)
        if region:
            assert home_countries(region["id"]), m.name
    assert home_countries("us-tx") == {"USA"}
    assert home_countries("nir") == home_countries("gb") == {"GBR"}
    assert home_countries("fi") == {"FIN", "ALD"}
    with pytest.raises(ValueError, match="xx"):
        home_countries("xx")


def test_outline_covers_the_town():
    from shapely.geometry import Point

    got, _ = towns([[23, 23]], [[5000, 5000]], [("A", "town", (0, 0), None)])
    assert got[0].outline.contains(Point(got[0].lon, got[0].lat))


# ---- what is in a town ----------------------------------------------------------------------------


def write_osm(path, nodes=(), ways=(), first=0):
    """``nodes``: (lon, lat, tags); ``ways``: (ring of lon/lat, tags), closed here."""
    import osmium
    from osmium.osm import mutable

    with osmium.SimpleWriter(str(path)) as w:
        n = first  # two files to be merged need ids of their own
        rings = []
        for lon, lat, tags in nodes:
            n += 1
            w.add_node(mutable.Node(id=n, location=(lon, lat), tags=tags))
        for ring, tags in ways:
            ids = []
            for lon, lat in ring:
                n += 1
                w.add_node(mutable.Node(id=n, location=(lon, lat)))
                ids.append(n)
            rings.append(([*ids, ids[0]], tags))
        for i, (ids, tags) in enumerate(rings, 1):
            w.add_way(mutable.Way(id=i, nodes=ids, tags=tags))
    return path


def square_town(name, west, south, size=0.1):
    from shapely.geometry import box

    from hah.cities.towns import Town

    return Town(name.lower(), name, west + size / 2, south + size / 2, 9000, box(west, south, west + size, south + size))


def test_counts_fall_in_the_right_town(tmp_path):
    from hah.cities.counts import count_places

    ring = [(0.02, 52.02), (0.04, 52.02), (0.04, 52.04), (0.02, 52.04)]
    pbf = write_osm(tmp_path / "x.osm.pbf", [
        (0.05, 52.05, {"amenity": "cafe", "name": "Bean There"}),
        (0.05, 52.06, {"amenity": "doctors", "healthcare": "doctor", "name": "Surgery"}),
        (0.05, 52.07, {"healthcare": "pharmacy"}),
        (0.06, 52.05, {"amenity": "school"}),
        (0.06, 52.06, {"shop": "supermarket"}),
        (0.06, 52.07, {"railway": "station", "name": "Central"}),
        (0.0601, 52.0701, {"railway": "station", "name": "Central"}),  # the same one, mapped twice
        (0.07, 52.07, {"railway": "station", "name": "Old", "disused": "yes"}),
        (1.05, 52.05, {"amenity": "pub"}),
        (5.0, 52.05, {"amenity": "cafe", "name": "Nowhere"}),
    ], [(ring, {"leisure": "park"})])
    a, b = count_places(pbf, [square_town("A", 0, 52), square_town("B", 1, 52)])
    assert a == {"cafes": 1, "coffee": 1, "food": 1, "health": 2, "schools": 1, "parks": 1, "eating": 0, "stations": 1}
    assert b == {"cafes": 0, "coffee": 0, "food": 0, "health": 0, "schools": 0, "parks": 0, "eating": 1, "stations": 0}


def test_the_filtered_extract_is_made_once_and_whole(tmp_path, monkeypatch):
    from hah.cities import counts

    pbf = write_osm(tmp_path / "x.osm.pbf", [(0.05, 52.05, {"amenity": "cafe"})])
    out = counts.prefilter(pbf)
    assert counts.prefilter(out) == out  # already filtered

    def killed(cmd, **kw):
        tmp_path.joinpath(cmd[cmd.index("-o") + 1]).write_bytes(b"half")
        raise counts.subprocess.CalledProcessError(137, cmd)

    out.unlink()
    monkeypatch.setattr(counts.subprocess, "run", killed)
    with pytest.raises(counts.subprocess.CalledProcessError):
        counts.prefilter(pbf)
    assert not out.exists()


def test_independent_leaves_out_chains_and_the_unnamed(tmp_path):
    from hah.cities.counts import count_places

    def cafe(i, **tags):
        return (0.01 + i / 1000, 52.05, {"amenity": "cafe", **tags})

    cafes = [cafe(0, name="Costa", brand="Costa"), cafe(1, name="Starbucks", **{"brand:wikidata": "Q37158"}), cafe(2)]
    cafes += [cafe(3 + i, name="Esquires") for i in range(4)] + [cafe(9, name="ESQUIRES ")]  # five of a name: a chain
    cafes += [cafe(10 + i, name="The Coffee House") for i in range(4)]  # four: a common name
    got, = count_places(write_osm(tmp_path / "x.osm.pbf", cafes), [square_town("A", 0, 52)])
    assert (got["cafes"], got["coffee"]) == (12, 4)


def band_dir(tmp_path, indicators):
    import json

    (tmp_path / "walkability-meta.json").write_text(json.dumps({"file": "w.pmtiles", "maxzoom": 12}))
    (tmp_path / "zones-meta.json").write_text(json.dumps({"layer": "zones", "maxzoom": 12, "indicators": [{"id": i} for i in indicators]}))
    return tmp_path


def bands(monkeypatch, walk, zones):
    from shapely.geometry import box, mapping

    from hah.cities import counts

    feats = {"w.pmtiles": walk, "zones.pmtiles": zones}
    monkeypatch.setattr(counts, "tile_features", lambda p, z: iter((props, mapping(box(*b))) for props, b in feats[p.name]))


CELLS = (np.array([0.01, 0.03, 1.01]), np.full(3, 52.0), np.array([300.0, 100.0, 50.0]), np.array([0, 0, 1]))


def test_shares_are_of_people_not_of_land(tmp_path, monkeypatch):
    from hah.cities.counts import band_shares
    from hah.cities.towns import Cells

    west, east, both = (0, 51, 0.02, 53), (0.02, 51, 0.05, 53), (0, 51, 0.05, 53)
    # tiles overlap at their edges, so one cell can be in two copies of a band
    bands(monkeypatch, [({"s": 70}, west), ({"s": 90}, west), ({"s": 60}, both)], [({"overall": 6}, west), ({"overall": 5}, east)])
    walkable, better, covered = band_shares(band_dir(tmp_path, ["overall"]), 2, Cells(*CELLS))
    assert walkable == [0.75, 0.0]
    assert better == [0.75, None]  # town 1 has no neighbourhood data at all
    assert covered == [1.0, 0.0]


def test_a_region_without_the_overall_measure_has_no_share(tmp_path, monkeypatch):
    from hah.cities.counts import band_shares
    from hah.cities.towns import Cells

    bands(monkeypatch, [], [({"crime": 9}, (0, 51, 2, 53))])
    assert band_shares(band_dir(tmp_path, ["crime"]), 2, Cells(*CELLS))[1] == [None, None]


def test_a_region_without_walkability_has_no_share(tmp_path, monkeypatch):
    from hah.cities.counts import band_shares
    from hah.cities.towns import Cells

    bands(monkeypatch, [], [])
    d = band_dir(tmp_path, ["overall"])
    (d / "walkability-meta.json").unlink()
    assert band_shares(d, 2, Cells(*CELLS))[0] == [None, None]


# ---- the file, the step, the manifest -------------------------------------------------------------


@pytest.fixture
def built(tmp_path, monkeypatch):
    """towns.json for a made-up region: towns A and B, as the step writes it."""
    import json

    from hah.cities import build
    from hah.cities.towns import Cells

    a, b = square_town("A", 0, 52), square_town("B", 1, 52)
    monkeypatch.setattr(build, "prefilter", lambda pbf: pbf)
    monkeypatch.setattr(build, "land_abroad", lambda region: None)
    monkeypatch.setattr(build, "read_town_places", lambda pbf: [])
    monkeypatch.setattr(build, "find_towns", lambda *args: ([a, b], Cells(*CELLS)))
    monkeypatch.setattr(build, "count_places", lambda pbf, towns: [dict.fromkeys(build.COUNTED, 3), dict.fromkeys(build.COUNTED, 0)])
    monkeypatch.setattr(build, "band_shares", lambda d, n, cells: ([0.5, 0.25], [0.7, None], [1.0, 0.9]))
    band_dir(tmp_path, ["overall"])

    def make(extras=(), region="ca"):
        build.build_cities({"id": region, "bbox": EVERYWHERE}, tmp_path / "x.osm.pbf", tmp_path, extras=extras)
        return json.loads((tmp_path / "towns.json").read_text(), parse_constant=lambda c: pytest.fail(f"{c} isn't JSON"))

    make.dir = tmp_path
    return make


def test_the_file_names_each_town_and_what_it_holds(built):
    doc = built()
    a, b = doc["towns"]
    assert (a["id"], a["name"], a["people"], a["point"]) == ("a", "A", 9000, [0.05, 52.05])
    assert a["values"] == {"cafes": 3, "coffee": 3, "food": 3, "health": 3, "schools": 3, "parks": 3, "eating": 3, "stations": 3,
                           "walkable": 0.5, "better": 0.7}
    assert "better" not in b["values"]  # no figure, not a zero
    assert b["values"]["cafes"] == 0
    assert a["outline"][0][0] == a["outline"][0][-1]
    assert [m["id"] for m in doc["missing"]] == ["price", "gigabit"]
    assert any("Global Human Settlement Layer" in s["text"] for s in doc["attribution"])
    assert all(c["how"] and c["levels"] for c in doc["criteria"])


def test_a_regions_own_figures_join_the_file(built):
    from hah.cities.build import Extra

    price = Extra("price", "Typical house price", "money", "GBP", "The middle price.", {"text": "Registry"}, [200_000, 300_000],
                  lambda towns: [250_000, None])
    doc = built([price])
    assert doc["towns"][0]["values"]["price"] == 250_000
    assert "price" not in doc["towns"][1]["values"]
    assert [m["id"] for m in doc["missing"]] == ["gigabit"]
    assert next(c for c in doc["criteria"] if c["id"] == "price")["unit"] == "GBP"
    assert {"text": "Registry"} in doc["attribution"]


def test_a_states_towns_are_the_ones_inside_it(built, monkeypatch):
    """By where the town itself is: Louisville isn't Indiana's though a fifth of its people are, and
    a town whose small areas have no figures (Brentwood, New York) is its state's all the same."""
    from shapely.geometry import box

    from hah.cities import build

    monkeypatch.setattr(build, "state_land", lambda region: box(0.9, 51, 1.2, 53))  # B's state
    monkeypatch.setattr(build, "band_shares", lambda d, n, cells: ([0.5, 0.25], [0.7, 0.4], [0.9, 0.1]))
    doc = built(region="us-xx")
    assert [t["name"] for t in doc["towns"]] == ["B"]
    assert "better" not in doc["towns"][0]["values"]  # a tenth of its people is no basis for a share


def test_a_country_keeps_every_town_not_abroad(built, monkeypatch):
    """Whitehorse: no neighbourhood data in the territories, and still Canada."""
    from hah.cities import build

    monkeypatch.setattr(build, "band_shares", lambda d, n, cells: ([0.5, 0.25], [0.7, None], [1.0, 0.0]))
    assert [t["name"] for t in built(region="ca")["towns"]] == ["A", "B"]


def test_great_britain_and_northern_ireland_share_a_country(built, monkeypatch):
    from hah.cities import build

    monkeypatch.setattr(build, "band_shares", lambda d, n, cells: ([0.5, 0.25], [0.7, None], [1.0, 0.0]))
    assert [t["name"] for t in built(region="gb")["towns"]] == ["A"]


def test_a_measure_no_town_has_is_missing_not_offered(built, monkeypatch):
    from hah.cities import build

    monkeypatch.setattr(build, "band_shares", lambda d, n, cells: ([None, None], [None, None], [1.0, 1.0]))
    doc = built()
    assert {"walkable", "better"} <= {m["id"] for m in doc["missing"]}
    assert not {"walkable", "better"} & {c["id"] for c in doc["criteria"]}


def test_every_region_has_an_extract_to_count_from():
    import importlib
    import pkgutil

    import hah.regions
    from hah.cities.build import region_inputs

    for m in pkgutil.iter_modules(hah.regions.__path__):
        mod = importlib.import_module(f"hah.regions.{m.name}")
        if not hasattr(mod, "REGION"):
            continue
        region, pbf, within = region_inputs(mod)
        assert region["bbox"] and callable(pbf), m.name
        assert (within is None) == ("area" not in region), m.name


# ---- house prices (England and Wales) -------------------------------------------------------------


def sale(price, date, postcode="AA1 1AA", category="A", status="A", kind="T"):
    return f'"{{id}}","{price}","{date} 00:00","{postcode}","{kind}","N","F","8","","STREET","","TOWN","D","C","{category}","{status}"\n'


def prices(tmp_path, rows, points=None):
    from hah.cities.extras import town_prices

    f = tmp_path / "pp.csv"
    f.write_text("".join([*rows, sale(1, "2026-10-20", "ZZ9 9ZZ")]))  # October 2026 is the newest month
    return town_prices([f], points or {"AA11AA": (0.05, 52.05), "BB11BB": (1.05, 52.05)}, [square_town("A", 0, 52), square_town("B", 1, 52)])


def test_typical_price_is_the_middle_one_and_needs_20_sales(tmp_path):
    rows = [sale(100_000 + 1000 * i, "2026-05-01") for i in range(21)] + [sale(500_000, "2026-05-01", "BB1 1BB")] * 19
    assert prices(tmp_path, rows) == [110_000, None]


def test_prices_are_of_the_last_twelve_whole_months(tmp_path):
    """The newest month is still filling up (sales are registered weeks late), so it isn't used."""
    old, good, new = [sale(1, "2025-09-30")] * 50, [sale(200_000, "2025-10-01")] * 20, [sale(9_000_000, "2026-10-02")] * 50
    assert prices(tmp_path, old + good + new)[0] == 200_000


def test_prices_leave_out_odd_sales_and_unknown_postcodes(tmp_path):
    """Category B is repossessions, buy-to-lets and sales to companies; D is a deleted record."""
    rows = [sale(250_000, "2026-05-01")] * 20 + [sale(1, "2026-05-01", category="B")] * 90 + [sale(1, "2026-05-01", status="D")] * 90
    rows += [sale(1, "2026-05-01", "ZZ9 9ZZ"), sale(1, "2026-05-01", "")] * 50
    assert prices(tmp_path, rows)[0] == 250_000


def test_each_type_of_home_has_its_own_typical_price_where_20_sold(tmp_path):
    from hah.cities.extras import town_prices_by_type

    f = tmp_path / "pp.csv"
    rows = [sale(150_000, "2026-05-01", kind="F")] * 20 + [sale(250_000, "2026-05-01", kind="T")] * 25
    rows += [sale(600_000, "2026-05-01", kind="D")] * 19 + [sale(9_000_000, "2026-05-01", kind="O")] * 30  # "other": offices, garages
    f.write_text("".join([*rows, sale(1, "2026-10-20", "ZZ9 9ZZ")]))
    a, b = town_prices_by_type([f], {"AA11AA": (0.05, 52.05)}, [square_town("A", 0, 52), square_town("B", 1, 52)])
    # every type together is the figure already in towns.json
    assert a == {"all": 600_000, "flat": 150_000, "terraced": 250_000}
    assert b == {}


def test_the_prices_of_each_type_are_a_file_of_their_own(built):
    """Beside towns.json, so a live version can have it added without its towns file changing."""
    import json

    from hah.cities.build import Extra, Side

    side = Side("prices.json", {"of": "price", "types": [{"id": "flat", "label": "Flat"}]}, lambda towns: [{"flat": 150_000}, {}])
    price = Extra("price", "Typical house price", "money", "GBP", "The middle price.", {"text": "Registry"}, [200_000],
                  lambda towns: [250_000, None], side)
    built([price])
    doc = json.loads((built.dir / "prices.json").read_text())
    # the towns name it, so the app asks only where it is there
    assert next(c for c in json.loads((built.dir / "towns.json").read_text())["criteria"] if c["id"] == "price")["byType"] == "prices.json"
    assert doc["of"] == "price" and doc["types"] == [{"id": "flat", "label": "Flat"}]
    assert doc["towns"] == {"a": {"flat": 150_000}}
    assert doc["version"] == 1 and doc["built"]


def test_great_britain_offers_prices_with_the_credit_they_ask_for(monkeypatch):
    from hah.regions import gb

    price, = [e for e in gb.city_extras() if e.id == "price"]
    assert (price.kind, price.unit) == ("money", "GBP")
    assert "HM Land Registry data © Crown copyright" in price.source["text"]
    assert "Scotland" in price.how
    assert price.side.name == "prices.json"
    assert [t["id"] for t in price.side.meta["types"]] == ["flat", "terraced", "semi", "detached"]


# ---- gigabit broadband (Great Britain) ------------------------------------------------------------


def ofcom_zip(path, rows):
    """Ofcom's download: a zip of CSVs by postcode area inside a zip, with a byte order mark."""
    import io
    import zipfile

    head = "\ufeffpostcode,postcode_space,postcode area,UFBB availability (% premises),Gigabit availability (% premises)\n"
    inner = io.BytesIO()
    with zipfile.ZipFile(inner, "w") as z:
        z.writestr("postcode_files/", "")
        for area in {r[0][:2] for r in rows}:
            z.writestr(f"postcode_files/202607_fixed_pc_coverage_r1_{area}.csv", head + "".join(f"{pc},{pc},{area},50.0,{v}\n" for pc, v in rows if pc[:2] == area))
            # the same postcodes again, counting homes alone: not to be averaged in
            z.writestr(f"postcode_res_files/202607_fixed_pc_res_coverage_r1_{area}.csv", head + "".join(f"{pc},{pc},{area},0.0,0.0\n" for pc, _ in rows if pc[:2] == area))
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("202607_fixed_laua_coverage_r1.csv", "x")
        z.writestr("202607_fixed_postcode_coverage_r1.zip", inner.getvalue())
    return path


def test_gigabit_is_the_share_of_a_towns_homes_that_can_have_it(tmp_path):
    from hah.cities.extras import town_gigabit

    f = ofcom_zip(tmp_path / "o.zip", [("AA11AA", "100.0"), ("AA11AB", "50.0"), ("BB11BB", "0.0"), ("ZZ99ZZ", "100.0"), ("AA11AC", "")])
    points = {"AA11AA": (0.05, 52.05), "AA11AB": (0.06, 52.05), "AA11AC": (0.06, 52.06), "BB11BB": (1.05, 52.05)}
    towns = [square_town("A", 0, 52), square_town("B", 1, 52), square_town("C", 2, 52)]
    assert town_gigabit(f, points, towns) == [0.75, 0.0, None]


def test_great_britain_calls_it_gigabit_not_full_fibre():
    """Ofcom's figures below a council count cable as well: "full fibre" would overstate it."""
    from hah.regions import gb

    g, = [e for e in gb.city_extras() if e.id == "gigabit"]
    assert (g.label, g.kind) == ("Gigabit broadband", "share")
    assert "cable" in g.how and "Ofcom" in g.source["text"] and "Connected Nations 2026" in g.source["text"]
