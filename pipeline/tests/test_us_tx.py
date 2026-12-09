"""The Texas adapter, and what every US state shares (``us_state.py``). No network and no GDAL:
every source is stubbed (CI has neither)."""

import json
from pathlib import Path

import jsonschema
import pytest

from hah import manifest as manifest_mod
from hah.regions import us_ca, us_nc, us_ny, us_sc, us_state, us_tx
from hah.regions.us_state import UsState
from hah.zones import acs

BBOX = [-107.23, 25.24, -92.87, 37.06]


@pytest.fixture
def cache(tmp_path, monkeypatch):
    c = tmp_path / "cache"
    monkeypatch.setenv("HAH_CACHE", str(c))
    return c


def test_region_config():
    assert us_tx.REGION == {
        "id": "us-tx", "name": "Texas", "bbox": BBOX, "area": us_tx.STATE.area,
        "defaultView": {"center": [-99.3, 31.3], "zoom": 5.3}, "units": "imperial",
    }
    assert us_tx.STATE.fips == "48" and us_tx.STATE.code == "tx"
    assert us_tx.STATE.portals == [] and us_tx.STATE.listings == us_sc.STATE.listings
    assert [s.url for s in us_tx.STATE.osm_extracts] == [
        f"https://download.geofabrik.de/north-america/us/{n}-latest.osm.pbf"
        for n in ("texas", "oklahoma", "new-mexico", "louisiana", "arkansas")
    ]
    assert acs.boundary_source("48").url.endswith("/cb_2024_48_bg_500k.zip")


# (lon, lat): inside the ring, or not
INSIDE = {
    "Houston": (-95.37, 29.76), "Dallas": (-96.8, 32.78), "Austin": (-97.74, 30.27), "San Antonio": (-98.49, 29.42),
    "El Paso": (-106.49, 31.76), "Amarillo": (-101.83, 35.22), "Brownsville": (-97.5, 25.9), "Laredo": (-99.49, 27.53),
    "South Padre Island": (-97.17, 26.1), "Galveston": (-94.8, 29.3), "Dalhart, the panhandle's corner": (-102.52, 36.06),
    # the Rio Grande, where the ring runs close to the state (checked against the Census outline:
    # the whole state is inside the ring, 2026-12-04)
    "Big Bend": (-102.95, 29.19), "Boquillas": (-102.94, 29.18), "Presidio": (-104.37, 29.56), "Del Rio": (-100.9, 29.36),
    "Eagle Pass": (-100.5, 28.71), "Rio Grande City": (-98.82, 26.38),
    # within about 30 miles over the line
    "Texarkana AR": (-94.04, 33.44), "Shreveport LA": (-93.75, 32.52), "Lake Charles LA": (-93.22, 30.23),
    "Las Cruces NM": (-106.78, 32.32), "Hobbs NM": (-103.14, 32.7), "Lawton OK": (-98.39, 34.6),
    "Durant OK": (-96.37, 33.99), "Guymon OK": (-101.48, 36.68),
}
OUTSIDE = {
    # in the rectangle, far from the state
    "Oklahoma City": (-97.52, 35.47), "Albuquerque NM": (-106.65, 35.08), "Monterrey MX": (-100.32, 25.69),
    "Chihuahua MX": (-106.09, 28.63), "Little Rock AR": (-92.29, 34.75), "Hot Springs AR": (-93.06, 34.5),
    "Lafayette LA": (-92.02, 30.22), "Piedras Negras MX, 40 km over": (-100.83, 28.33),
    # outside the rectangle
    "Tulsa OK": (-95.99, 36.15), "Wichita KS": (-97.34, 37.69), "Baton Rouge LA": (-91.19, 30.45),
}


@pytest.mark.parametrize("name", sorted(INSIDE))
def test_the_area_holds_the_state_and_its_margin(name):
    assert us_tx.STATE.clip.contains(*INSIDE[name])


@pytest.mark.parametrize("name", sorted(OUTSIDE))
def test_the_area_leaves_out_what_is_far_from_the_state(name):
    assert not us_tx.STATE.clip.contains(*OUTSIDE[name])


def test_address_points_are_the_states_own_with_two_counties_held_out():
    ap = us_tx.ADDRESS_POINTS
    assert ap.schema == "nena" and ap.layer == "stratmap_2026_address_points_48"
    assert ap.source.url.startswith("https://data.geographic.texas.gov/") and ap.source.manual  # refuses scripts
    assert ap.hold_out == {"County": frozenset({"MCLENNAN", "MILAM"})}  # upper case: compared that way
    assert ap.source.key not in {us_sc.ADDRESS_POINTS.source.key, us_nc.ADDRESS_POINTS.source.key}


def test_the_bbox_is_the_areas_bounds():
    assert us_tx.STATE.bbox == us_tx.STATE.clip.bbox == BBOX


def test_osm_pbf_merges_the_neighbours_once_and_clips_to_the_ring(cache, monkeypatch):
    monkeypatch.delenv("HAH_OSM_PBF", raising=False)
    calls = []

    def fake_merge(pbfs, bbox, out, polygon=None):
        calls.append(([p.name for p in pbfs], bbox, Path(polygon).name))
        out.write_bytes(b"x")
        return out

    for s in us_tx.STATE.osm_extracts:
        (cache / s.key).parent.mkdir(parents=True, exist_ok=True)
        (cache / s.key).write_bytes(b"pbf")
    monkeypatch.setattr(us_state, "merge_and_clip", fake_merge)
    # the file of every state's boundary is merged in after the extracts (made with osmium: stubbed)
    whole = cache / "us/us-state-boundaries-2026-12-07.osm.pbf"
    monkeypatch.setattr(us_state, "state_boundaries", lambda same_day_as: whole)
    assert us_tx.STATE.osm_pbf() == cache / "us/us-tx-buffered.osm.pbf"
    assert us_tx.STATE.osm_pbf() == cache / "us/us-tx-buffered.osm.pbf"
    assert calls == [(["texas-latest.osm.pbf", "oklahoma-latest.osm.pbf", "new-mexico-latest.osm.pbf",
                       "louisiana-latest.osm.pbf", "arkansas-latest.osm.pbf", "us-state-boundaries-2026-12-07.osm.pbf"], BBOX, "us-tx-area.geojson")]


def _manifest_inputs(tmp_path: Path, code: str, name: str) -> None:
    (tmp_path / "roads").mkdir()
    (tmp_path / "basemap").mkdir()
    (tmp_path / "geocode" / "near").mkdir(parents=True)
    (tmp_path / "zones-meta.json").write_text(json.dumps(acs.hardship_meta(code, name, 16000, [])))
    (tmp_path / "roads/roads-meta.json").write_text(json.dumps({
        "walk": {"z": 12, "maxSpeedMs": 1.34}, "cycle": {"z": 11, "maxSpeedMs": 4.4}, "drive": {"z": 10, "maxSpeedMs": 29.2}}))
    (tmp_path / "basemap/basemap-meta.json").write_text(json.dumps(
        {"file": "basemap/us-tx.pmtiles", "glyphs": "basemap/fonts/{fontstack}/{range}.pbf", "sprite": "basemap/sprites/v4", "maxzoom": 13}))


def test_build_manifest(tmp_path):
    _manifest_inputs(tmp_path, "tx", "Texas")
    m = us_tx.build_manifest(tmp_path)
    jsonschema.validate(m, manifest_mod.SCHEMA)
    assert (m["id"], m["name"], m["units"], m["locale"]) == ("us-tx", "Texas", "imperial", "en-US")
    assert m["bbox"] == BBOX and m["area"][0] == m["area"][-1] and len(m["area"]) == len(us_tx.STATE.area) + 1
    assert m["portals"] == [] and m["listings"] == {"url": "https://listings.homearea.info", "channels": ["buy", "rent"]}
    assert m["geocode"]["postcode"] == "us-zip" and m["geocode"]["state"] == {"name": "Texas", "abbr": "TX"}
    assert m["zones"]["nations"] == {"tx": {"name": "Texas", "zones": 16000}}
    assert m["zones"]["coverageNote"].startswith("Economic hardship is only measured inside Texas.")
    text = json.dumps(m)
    assert "Carolina" not in text and "30-2-50" not in text
    texts = [a["text"] for a in m["attribution"]]
    assert texts[:2] == ["© OpenStreetMap contributors", "Protomaps"]
    assert any(t.startswith("Address ranges: U.S. Census Bureau") for t in texts)
    assert any(t.startswith("Address points: StratMap Address Points, TxGIO") for t in texts)
    # the fallback's rough links: Redfin's box on the state's page (tested 2026-12-06)
    assert [h["url"] for h in m["homeLinks"]] == [
        "https://www.redfin.com/state/Texas/rentals/filter/viewport={north}:{south}:{east}:{west}",
        "https://www.redfin.com/state/Texas/filter/viewport={north}:{south}:{east}:{west}"]
    assert {h["shape"] for h in m["homeLinks"]} == {"box"}
    from hah.regions.us_state import home_links
    assert home_links("North Carolina")[0]["url"].startswith("https://www.redfin.com/state/North-Carolina/rentals/")


def test_build_geocode_keeps_to_the_area(cache, tmp_path, monkeypatch):
    import zipfile

    gaz = cache / us_state.ZCTA_GAZETTEER.key
    gaz.parent.mkdir(parents=True)
    with zipfile.ZipFile(gaz, "w") as zf:
        zf.writestr("gaz.txt", "GEOID|INTPTLAT|INTPTLONG\n"
                               "78701|30.271129|-97.743699\n"    # Austin
                               "71101|32.505|-93.75\n"           # Shreveport LA: within the margin
                               "73102|35.47|-97.52\n"            # Oklahoma City: in the rectangle, outside the ring
                               "99501|61.2|-149.9\n")
    monkeypatch.setenv("HAH_OSM_PBF", str(Path(__file__).parent / "fixtures/e2e/peterborough.osm.pbf"))
    # the fixture is Peterborough: the area is stretched to take it in as well
    ring = us_tx.STATE.clip
    monkeypatch.setattr(us_tx.STATE, "clip", type("Stretched", (), {
        "contains": staticmethod(lambda lon, lat: ring.contains(lon, lat) or (-1 < lon < 1 and 52 < lat < 53))}))
    from hah import address_points, tiger

    seen = []
    monkeypatch.setattr(tiger, "read_ranges", lambda bbox, within=None: seen.append((bbox, within is not None)) or [])
    asked = []
    monkeypatch.setattr(address_points, "read_points",
                        lambda ap, bbox, tally=None: asked.append((ap, bbox)) or ([("Congress Avenue", "100", "Austin", "78701", -0.245, 52.57)], 5))
    meta = us_tx.build_geocode(tmp_path)
    assert seen == [(BBOX, True)] and asked == [(us_tx.ADDRESS_POINTS, BBOX)]
    assert meta["postcodes"] == 2 and meta["addressPoints"] == 1 and meta["addressPointsHeldOut"] == 5
    assert not (tmp_path / "geocode/pc/731.json").exists()



# ---- what every state shares ------------------------------------------------------------------
def test_a_state_needs_a_bbox_or_an_area_but_not_both():
    kw = dict(id="us-xx", name="X", fips="99", code="xx", default_view={"center": [0, 0], "zoom": 5}, extracts=["x"])
    with pytest.raises(ValueError, match="needs a bbox or an area"):
        UsState(**kw)
    with pytest.raises(ValueError, match="not both"):
        UsState(**kw, bbox=[0, 0, 1, 1], area=[[0, 0], [1, 0], [1, 1]])
    assert UsState(**kw, area=[[0, 0], [2, 0], [2, 1]]).bbox == [0, 0, 2, 1]
    assert "area" not in UsState(**kw, bbox=[0, 0, 1, 1]).region


def test_address_points_need_their_credit_line():
    kw = dict(id="us-xx", name="X", fips="99", code="xx", default_view={"center": [0, 0], "zoom": 5}, extracts=["x"],
              bbox=[0, 0, 1, 1])
    with pytest.raises(ValueError, match="credit"):
        UsState(**kw, address_points=us_nc.ADDRESS_POINTS)
    with pytest.raises(ValueError, match="credit"):
        UsState(**kw, address_points_credit={"text": "Address points: X"})


@pytest.mark.parametrize("mod", [us_sc, us_nc, us_tx, us_ny, us_ca], ids=lambda m: m.REGION["id"])
def test_every_state_module_exposes_the_build_steps(mod):
    from hah.cli import STEPS

    for step in STEPS:
        assert callable(getattr(mod, f"build_{step}")), step
    assert mod.REGION["id"] == mod.STATE.id and mod.ADDRESS_POINTS is mod.STATE.address_points


def test_states_dont_share_their_own_things():
    states = [us_sc.STATE, us_nc.STATE, us_tx.STATE, us_ny.STATE, us_ca.STATE]
    assert len({s.fips for s in states}) == len({s.code for s in states}) == len({s.id for s in states}) == len(states)
    assert len({s.extracts[0] for s in states}) == len(states)  # each state's own extract first
    # the defaults are copies: changing one state's listings can't change another's
    us_tx.STATE.listings["x"] = 1
    try:
        assert "x" not in us_nc.STATE.listings and "x" not in us_state.LISTINGS
    finally:
        del us_tx.STATE.listings["x"]
