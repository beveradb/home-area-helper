import pytest

from hah_listings.config import REGIONS, Settings
from hah_listings.geo import BadPolygon, cell_bbox, cell_ring, cells_for, filters_key, trim, validate_polygon
from hah_listings.models import Filters, Listing

S = Settings()
SC = REGIONS["us-sc"]


def gj(shell, *holes):
    return {"type": "Polygon", "coordinates": [shell, *holes]}


def box(w, s, e, n):
    return [[w, s], [e, s], [e, n], [w, n], [w, s]]


def home(i, lon, lat):
    return Listing(id=f"t:{i}", lat=lat, lon=lon, url="https://example.test/h", source="t")


def test_trim_respects_holes():
    poly = validate_polygon(gj(box(-80.0, 32.7, -79.9, 32.8), box(-79.96, 32.74, -79.94, 32.76)), SC, S)
    inside, in_hole, outside = home(1, -79.92, 32.75), home(2, -79.95, 32.75), home(3, -79.85, 32.75)
    assert [h.id for h in trim([inside, in_hole, outside], poly)] == ["t:1"]


def test_trim_drops_duplicates():
    poly = validate_polygon(gj(box(-80.0, 32.7, -79.9, 32.8)), SC, S)
    a = home(1, -79.92, 32.75)
    assert [h.id for h in trim([a, a.model_copy(), home(2, -79.93, 32.75)], poly)] == ["t:1", "t:2"]


def test_cells_only_intersecting():
    # An L covering three of the four cells in a 2 x 2 block; the north-east cell is empty.
    ell = [[-80.0, 32.7], [-79.9, 32.7], [-79.9, 32.75], [-79.95, 32.75], [-79.95, 32.8], [-80.0, 32.8], [-80.0, 32.7]]
    cells = cells_for(validate_polygon(gj(ell), SC, S), S)
    assert sorted(cells) == [(-1600, 654), (-1600, 655), (-1599, 654)]
    assert (-1599, 655) not in cells


def test_cells_nearest_centroid_first():
    strip = box(-80.0, 32.71, -79.80, 32.74)  # four cells in a row
    cells = cells_for(validate_polygon(gj(strip), SC, S), S)
    assert len(cells) == 4
    assert set(cells[:2]) == {(-1599, 654), (-1598, 654)}


def test_cell_exactly_on_grid_is_one_cell():
    cells = cells_for(validate_polygon(gj(box(-79.95, 32.75, -79.90, 32.80)), SC, S), S)
    assert cells == [(-1599, 655)]


def test_cell_ring_and_bbox():
    assert cell_bbox((-1599, 655), S) == (-79.95, 32.75, -79.9, 32.8)
    ring = cell_ring((-1599, 655), S)
    assert len(ring) == 5 and ring[0] == ring[-1]
    assert set(ring) == {(-79.95, 32.75), (-79.9, 32.75), (-79.9, 32.8), (-79.95, 32.8)}


def test_too_wide():
    poly = validate_polygon(gj(box(-80.5, 32.5, -80.0, 33.0)), SC, S)  # 10 x 10 cells
    with pytest.raises(BadPolygon) as e:
        cells_for(poly, S)
    assert e.value.code == "too_wide"


def test_outside_region():
    with pytest.raises(BadPolygon) as e:
        validate_polygon(gj(box(-0.2, 51.4, -0.1, 51.5)), SC, S)
    assert e.value.code == "outside_region"
    with pytest.raises(BadPolygon) as e:  # straddling the edge is outside too
        validate_polygon(gj(box(-78.05, 33.0, -77.95, 33.1)), SC, S)
    assert e.value.code == "outside_region"


def test_too_many_vertices():
    shell = [[-80.0 + i * 1e-5, 32.7] for i in range(2001)] + [[-80.0, 32.8], [-80.0, 32.7]]
    with pytest.raises(BadPolygon) as e:
        validate_polygon(gj(shell), SC, S)
    assert e.value.code == "too_many_vertices"


@pytest.mark.parametrize(
    "poly",
    [
        {"type": "Point", "coordinates": [-80, 32.7]},
        {"type": "Polygon"},
        {"type": "Polygon", "coordinates": []},
        {"type": "Polygon", "coordinates": [[[-80, 32.7], [-79.9, 32.7]]]},
        {"type": "Polygon", "coordinates": [[[-80, 32.7], ["x", 32.7], [-79.9, 32.8], [-80, 32.7]]]},
        {"type": "Polygon", "coordinates": [[[-80, 32.7], [-79.9, 32.7], [-79.8, 32.7], [-80, 32.7]]]},
        {"type": "Polygon", "coordinates": [[[-80, 32.7], [float("nan"), 32.7], [-79.9, 32.8], [-80, 32.7]]]},
        {"type": "Polygon", "coordinates": "nope"},
    ],
)
def test_invalid(poly):
    with pytest.raises(BadPolygon) as e:
        validate_polygon(poly, SC, S)
    assert e.value.code == "invalid"


def test_self_touching_polygon_is_repaired():
    bow = [[-80.0, 32.7], [-79.9, 32.8], [-79.9, 32.7], [-80.0, 32.8], [-80.0, 32.7]]
    with pytest.raises(BadPolygon):  # a bow-tie repairs to two pieces, which is not one area
        validate_polygon(gj(bow), SC, S)
    spike = [[-80.0, 32.7], [-79.9, 32.7], [-79.9, 32.8], [-79.9, 32.85], [-79.9, 32.8], [-80.0, 32.8], [-80.0, 32.7]]
    assert validate_polygon(gj(spike), SC, S).is_valid


def test_filters_key_stable():
    assert filters_key("buy", Filters()) == "f2:buy|"
    assert filters_key("rent", Filters(type="any")) == "f2:rent|"
    a = filters_key("buy", Filters(minPrice=100000, maxBeds=3))
    b = filters_key("buy", Filters(maxBeds=3, minPrice=100000.0))
    assert a == b == "f2:buy|maxBeds=3,minPrice=100000"
    assert filters_key("rent", Filters(minPrice=100000, maxBeds=3)) != a
    assert filters_key("buy", Filters(type="flats")) == "f2:buy|type=flats"


def test_bbox_alone_too_wide_is_refused_before_any_intersection(monkeypatch):
    from dataclasses import replace

    import hah_listings.geo as geo

    # A thin diagonal sliver: its bounding box spans 21 x 21 = 441 cells though it touches far fewer.
    sliver = gj([[-81.0, 33.0], [-80.0, 34.0], [-80.0, 34.001], [-81.0, 33.001], [-81.0, 33.0]])
    roomy = replace(S, max_cells=1000)
    poly = validate_polygon(sliver, SC, roomy)
    assert S.max_bbox_cells == 256
    made = []
    monkeypatch.setattr(geo, "box", lambda *a: made.append(a) or box_shape(*a))
    with pytest.raises(BadPolygon) as e:
        cells_for(poly, roomy)
    assert e.value.code == "too_wide" and made == []
    assert len(cells_for(poly, replace(roomy, max_bbox_cells=441))) < 100 and made


def box_shape(*a):
    from shapely.geometry import box as shapely_box

    return shapely_box(*a)


def test_huge_integer_coordinate_is_invalid():
    with pytest.raises(BadPolygon) as e:
        validate_polygon(gj([[-79.95, 32.75], [10**400, 32.75], [-79.9, 32.8], [-79.95, 32.75]]), SC, S)
    assert e.value.code == "invalid"


def test_filters_key_keeps_every_digit():
    assert filters_key("buy", Filters(minPrice=1234567.5)) != filters_key("buy", Filters(minPrice=1234568.25))
    assert filters_key("buy", Filters(minPrice=1500.5)) == "f2:buy|minPrice=1500.5"
