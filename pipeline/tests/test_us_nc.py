"""The North Carolina adapter: its configuration, its clip area, and that every source is the
state's own. No network and no GDAL: every source is stubbed (CI has neither)."""

import json
import zipfile
from pathlib import Path

import jsonschema
import pytest

from hah import manifest as manifest_mod
from hah.regions import us_nc, us_sc, us_state
from hah.zones import acs

BBOX = [-84.9, 33.4, -75.2, 37.05]


@pytest.fixture
def cache(tmp_path, monkeypatch):
    c = tmp_path / "cache"
    monkeypatch.setenv("HAH_CACHE", str(c))
    return c


def test_region_config():
    assert us_nc.REGION == {
        "id": "us-nc", "name": "North Carolina", "bbox": BBOX, "area": us_nc.STATE.area,
        "defaultView": {"center": [-79.8, 35.4], "zoom": 6}, "units": "imperial",
    }
    assert us_nc.STATE.fips == "37" and us_nc.STATE.code == "nc"
    assert us_nc.STATE.portals == [] and us_nc.STATE.listings == us_sc.STATE.listings
    assert [s.url for s in us_nc.STATE.osm_extracts] == [
        f"https://download.geofabrik.de/north-america/us/{n}-latest.osm.pbf"
        for n in ("north-carolina", "south-carolina", "georgia", "tennessee", "virginia")
    ]
    assert us_nc.STATE.osm_extracts[0].key == "us/north-carolina-latest.osm.pbf"
    assert acs.boundary_source(us_nc.STATE.fips).url.endswith("/cb_2024_37_bg_500k.zip")
    # South Carolina is untouched by its neighbour
    assert us_sc.REGION["bbox"] == [-83.9, 31.6, -78.0, 35.7] and us_sc.STATE.fips == "45"


# (lon, lat): inside the ring, or not
INSIDE = {
    "Raleigh": (-78.64, 35.78), "Charlotte": (-80.84, 35.23), "Asheville": (-82.55, 35.6), "Wilmington": (-77.95, 34.23),
    "Murphy, the western tip": (-84.03, 35.09), "Nags Head": (-75.62, 35.96), "Elizabeth City": (-76.25, 36.3),
    # within about 30 miles over the line
    "Rock Hill SC": (-81.03, 34.92), "Greenville SC": (-82.4, 34.85), "Myrtle Beach SC": (-78.89, 33.69),
    "Johnson City TN": (-82.35, 36.31), "Danville VA": (-79.4, 36.59), "Norfolk VA": (-76.29, 36.85),
}
OUTSIDE = {
    # in the rectangle, far from the state
    "Atlanta GA": (-84.39, 33.75), "Columbia SC": (-81.03, 34.0), "Athens GA": (-83.38, 33.96), "Sumter SC": (-80.34, 33.92),
    "Middlesboro KY": (-83.72, 36.61),
    # outside the rectangle
    "Richmond VA": (-77.44, 37.54), "Charleston SC": (-79.93, 32.78), "Chattanooga TN": (-85.31, 35.05),
}


@pytest.mark.parametrize("name", sorted(INSIDE))
def test_the_area_holds_the_state_and_its_margin(name):
    assert us_nc.STATE.clip.contains(*INSIDE[name])


@pytest.mark.parametrize("name", sorted(OUTSIDE))
def test_the_area_leaves_out_what_is_far_from_the_state(name):
    assert not us_nc.STATE.clip.contains(*OUTSIDE[name])


def test_the_bbox_is_the_areas_bounds():
    assert us_nc.STATE.bbox == us_nc.STATE.clip.bbox == BBOX


def test_address_points_are_the_states_own_with_two_counties_held_out():
    ap = us_nc.ADDRESS_POINTS
    assert ap.schema == "nena" and (ap.gdb, ap.layer) == ("AddressNC.gdb", "AddressNC")
    assert ap.source.url.startswith("https://s3.amazonaws.com/dit-cgia-gis-data/NCOM-data/addresses/AddressNC-addresses-")
    assert ap.hold_out == {"County": frozenset({"WAYNE", "ASHE"})}
    assert ap.city_fields == ("Post_Comm", "Inc_Muni", "Uninc_Comm")  # the NENA order: AddressNC fills Post_Comm
    assert "solicitation" not in ap.source.licence  # that is South Carolina's condition, not this state's
    assert ap.source.key != us_sc.ADDRESS_POINTS.source.key


def test_osm_override(monkeypatch, tmp_path):
    monkeypatch.setenv("HAH_OSM_PBF", str(tmp_path / "dev.osm.pbf"))
    assert us_nc.STATE.osm_pbf() == tmp_path / "dev.osm.pbf"


def test_osm_pbf_merges_the_neighbours_once_and_clips_to_the_ring(cache, monkeypatch):
    monkeypatch.delenv("HAH_OSM_PBF", raising=False)
    calls = []

    def fake_merge(pbfs, bbox, out, polygon=None):
        ring = json.loads(Path(polygon).read_text())["geometry"]["coordinates"][0]
        calls.append(([p.name for p in pbfs], bbox, Path(polygon).name, len(ring)))
        out.write_bytes(b"x")
        return out

    for s in us_nc.STATE.osm_extracts:
        (cache / s.key).parent.mkdir(parents=True, exist_ok=True)
        (cache / s.key).write_bytes(b"pbf")
    monkeypatch.setattr(us_state, "merge_and_clip", fake_merge)
    p = us_nc.STATE.osm_pbf()
    assert p == cache / "us/us-nc-buffered.osm.pbf"
    assert us_nc.STATE.osm_pbf() == p
    assert calls == [(["north-carolina-latest.osm.pbf", "south-carolina-latest.osm.pbf", "georgia-latest.osm.pbf",
                       "tennessee-latest.osm.pbf", "virginia-latest.osm.pbf"], BBOX, "us-nc-area.geojson",
                      len(us_nc.STATE.area) + 1)]


def test_build_manifest(tmp_path):
    (tmp_path / "roads").mkdir()
    (tmp_path / "basemap").mkdir()
    (tmp_path / "geocode" / "near").mkdir(parents=True)
    (tmp_path / "zones-meta.json").write_text(json.dumps(acs.hardship_meta("nc", "North Carolina", 7000, [])))
    (tmp_path / "roads/roads-meta.json").write_text(json.dumps({
        "walk": {"z": 12, "maxSpeedMs": 1.34}, "cycle": {"z": 11, "maxSpeedMs": 4.4}, "drive": {"z": 10, "maxSpeedMs": 29.2}}))
    (tmp_path / "basemap/basemap-meta.json").write_text(json.dumps(
        {"file": "basemap/us-nc.pmtiles", "glyphs": "basemap/fonts/{fontstack}/{range}.pbf", "sprite": "basemap/sprites/v4", "maxzoom": 13}))
    m = us_nc.build_manifest(tmp_path)
    jsonschema.validate(m, manifest_mod.SCHEMA)
    assert (m["id"], m["name"], m["units"], m["locale"]) == ("us-nc", "North Carolina", "imperial", "en-US")
    assert m["bbox"] == BBOX and m["defaultView"] == {"center": [-79.8, 35.4], "zoom": 6}
    # the clip ring, closed: the app accepts a place only inside it (Atlanta is in the bbox)
    assert m["area"] == [*us_nc.STATE.area, us_nc.STATE.area[0]] and len(m["area"]) == 15
    assert us_nc.STATE.clip.contains(-80.84, 35.23) and not us_nc.STATE.clip.contains(-84.39, 33.75)
    assert m["portals"] == []
    assert m["listings"] == {"url": "https://listings.homearea.info", "channels": ["buy", "rent"]}
    assert m["geocode"]["postcode"] == "us-zip"
    # the app drops the state from the end of what's typed, and reads "NC 54" as a road, from this
    assert m["geocode"]["state"] == {"name": "North Carolina", "abbr": "NC"}
    assert m["tuning"] == {}
    assert m["zones"]["nations"] == {"nc": {"name": "North Carolina", "zones": 7000}}
    assert m["zones"]["decileNote"].startswith("Ranked among North Carolina census block groups")
    assert m["zones"]["coverageNote"].startswith("Economic hardship is only measured inside North Carolina.")
    text = json.dumps(m)
    assert "South Carolina" not in text and "30-2-50" not in text
    texts = [a["text"] for a in m["attribution"]]
    assert texts[0] == "© OpenStreetMap contributors" and texts[1] == "Protomaps"
    assert any(t.startswith("Address points: AddressNC, NC OneMap") for t in texts)
    assert any(t.startswith("Address ranges: U.S. Census Bureau") for t in texts)


def test_build_geocode_keeps_to_the_area(cache, tmp_path, monkeypatch):
    gaz = cache / us_state.ZCTA_GAZETTEER.key
    gaz.parent.mkdir(parents=True)
    with zipfile.ZipFile(gaz, "w") as zf:
        zf.writestr("gaz.txt", "GEOID|INTPTLAT|INTPTLONG\n"
                               "27601|35.774451|-78.632750\n"   # Raleigh
                               "29730|34.924867|-81.025078\n"   # Rock Hill SC: within the margin
                               "30303|33.752856|-84.390142\n"   # Atlanta: in the rectangle, outside the ring
                               "99501|61.2|-149.9\n")
    monkeypatch.setenv("HAH_OSM_PBF", str(Path(__file__).parent / "fixtures/e2e/peterborough.osm.pbf"))
    from hah import address_points, tiger

    # the fixture is Peterborough: stretch the area to it, less its northern half (beyond 52.575)
    ring = us_nc.STATE.clip
    asked_of_area = []

    class Stretched:
        @staticmethod
        def contains(lon, lat):
            asked_of_area.append((lon, lat))
            return ring.contains(lon, lat) or (-1 < lon < 1 and 52 < lat < 52.575)

    monkeypatch.setattr(us_nc.STATE, "clip", Stretched)
    seen = []

    def ranges(bbox, within=None):
        seen.append((bbox, within(-78.64, 35.78), within(-84.39, 33.75)))
        return [("Fayetteville St", "27601", 101, 199, -0.25, 52.57, -0.24, 52.57)]

    monkeypatch.setattr(tiger, "read_ranges", ranges)
    asked = []
    monkeypatch.setattr(address_points, "read_points",
                        lambda ap, bbox, tally=None: asked.append((ap, bbox)) or ([("Fayetteville Street", "150", "Raleigh", "27601", -0.245, 52.57)], 9))
    meta = us_nc.build_geocode(tmp_path)
    assert seen == [(BBOX, True, False)]
    assert asked == [(us_nc.ADDRESS_POINTS, BBOX)]
    assert meta["addressRanges"] == 1
    assert meta["addressPoints"] == 1 and meta["addressPointsHeldOut"] == 9
    assert meta["postcodes"] == 2 and meta["outwards"] == 2 and meta["names"] > 0
    assert json.loads((tmp_path / "geocode/pc/276.json").read_text()) == {"27601": [-78.63275, 35.77445]}
    assert not (tmp_path / "geocode/pc/303.json").exists()
    assert json.loads((tmp_path / "geocode/geocode-meta.json").read_text()) == meta
    # the places and named things are kept by the same test: nothing north of the line is indexed
    names = [e for f in (tmp_path / "geocode/names").glob("*.json") for e in json.loads(f.read_text())]
    assert names and all(e[3] < 52.575 for e in names)
    assert any(lat > 52.575 for _, lat in asked_of_area)  # the fixture does reach north of it


def test_build_geocode_without_address_points(cache, tmp_path, monkeypatch):
    gaz = cache / us_state.ZCTA_GAZETTEER.key
    gaz.parent.mkdir(parents=True)
    with zipfile.ZipFile(gaz, "w") as zf:
        zf.writestr("gaz.txt", "GEOID|INTPTLAT|INTPTLONG\n27601|35.774451|-78.632750\n")
    monkeypatch.setenv("HAH_OSM_PBF", str(Path(__file__).parent / "fixtures/e2e/peterborough.osm.pbf"))
    monkeypatch.setenv("HAH_NO_ADDRESS_POINTS", "1")
    from hah import address_points, tiger

    monkeypatch.setattr(us_nc.STATE, "clip", type("Everywhere", (), {"contains": staticmethod(lambda lon, lat: True)}))

    monkeypatch.setattr(tiger, "read_ranges", lambda bbox, within=None: [])
    monkeypatch.setattr(address_points, "read_points", lambda ap, bbox, tally=None: pytest.fail("the points were read"))
    meta = us_nc.build_geocode(tmp_path)
    assert meta["addressPoints"] == 0 and meta["addressPointsHeldOut"] == 0
