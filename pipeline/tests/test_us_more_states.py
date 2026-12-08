"""Every state scaffolded by ``scripts/make_us_state.py`` (all but the first five, which have their
own test files): one set of checks, run for each module found. No network and no GDAL."""

import importlib
import json
import re
from pathlib import Path

import jsonschema
import pytest
from test_us_tx import _manifest_inputs

from hah import manifest as manifest_mod
from hah.regions import us_ca, us_nc, us_ny, us_sc, us_state, us_tx
from hah.zones import acs

OWN_TESTS = {"sc", "nc", "tx", "ny", "ca"}
REGIONS_DIR = Path(us_state.__file__).parent
CODES = sorted(m.group(1) for p in REGIONS_DIR.glob("us_??.py") if (m := re.fullmatch(r"us_([a-z]{2})", p.stem))
               and m.group(1) not in OWN_TESTS)
PLACES = json.loads((Path(__file__).parent / "us_state_places.json").read_text())
FIRST_FIVE = [us_sc, us_nc, us_tx, us_ny, us_ca]


def mod(code: str):
    return importlib.import_module(f"hah.regions.us_{code}")


def cases(kind: str) -> list:
    return [pytest.param(c, name, id=f"{c}: {name}") for c in CODES for name in sorted(PLACES.get(c, {}).get(kind, {}))]


@pytest.mark.parametrize("code", CODES)
def test_region_config(code):
    m = mod(code)
    s = m.STATE
    assert m.REGION == {"id": f"us-{code}", "name": s.name, "bbox": s.bbox, "area": s.area,
                        "defaultView": s.default_view, "units": "imperial"}
    assert s.code == code and re.fullmatch(r"\d\d", s.fips)
    assert s.bbox == s.clip.bbox and len(s.area) <= 64
    assert s.portals == [] and s.listings == us_sc.STATE.listings
    assert acs.boundary_source(s.fips).url.endswith(f"/cb_2024_{s.fips}_bg_500k.zip")
    # the view the map opens on is inside the region, at a zoom that shows a state
    w, south, e, n = s.bbox
    lon, lat = s.default_view["center"]
    assert w < lon < e and south < lat < n and 3 <= s.default_view["zoom"] <= 11.5  # Alaska whole; the District of Columbia is 10 miles across
    assert s.basemap_max_zoom in (12, 13)
    assert m.ADDRESS_POINTS is s.address_points and callable(m.build_transit)


@pytest.mark.parametrize("code", CODES)
def test_every_scaffolded_state_has_places_to_check(code):
    assert len(PLACES[code]["in"]) >= 4 and len(PLACES[code]["out"]) >= 3


@pytest.mark.parametrize("code,name", cases("in"))
def test_the_area_holds_the_state_and_its_margin(code, name):
    assert mod(code).STATE.clip.contains(*PLACES[code]["in"][name])


@pytest.mark.parametrize("code,name", cases("out"))
def test_the_area_leaves_out_what_is_far_from_the_state(code, name):
    assert not mod(code).STATE.clip.contains(*PLACES[code]["out"][name])


@pytest.mark.parametrize("code", CODES)
def test_address_points_are_openaddresses_merged_with_two_areas_held_out(code):
    m = mod(code)
    ap = m.ADDRESS_POINTS
    assert ap.schema == "nena-csv" and ap.source.key == f"us/oa-{code}-addresses.csv"
    assert ap.source.manual and f"make_openaddresses_csv.py {code} {m.STATE.fips}" in ap.source.manual
    (column, held), = ap.hold_out.items()
    assert len(held) == 2 and all(v == v.upper() for v in held)  # upper case: compared that way
    assert column in ("County", "Post_Code")
    assert m.STATE.address_points_credit["text"].startswith(f"Address points: {m.STATE.name}")


@pytest.mark.parametrize("code", CODES)
def test_build_manifest(code, tmp_path):
    m = mod(code)
    name = m.STATE.name
    _manifest_inputs(tmp_path, code, name)
    out = m.build_manifest(tmp_path)
    jsonschema.validate(out, manifest_mod.SCHEMA)
    assert (out["id"], out["name"], out["units"], out["locale"]) == (f"us-{code}", name, "imperial", "en-US")
    assert out["geocode"]["postcode"] == "us-zip" and out["geocode"]["state"] == {"name": name, "abbr": code.upper()}
    assert out["zones"]["nations"] == {code: {"name": name, "zones": 16000}}
    assert out["portals"] == [] and out["listings"]["url"] == "https://listings.homearea.info"
    slug = name.replace(" ", "-")
    assert [h["url"] for h in out["homeLinks"]] == [
        f"https://www.redfin.com/state/{slug}/rentals/filter/viewport={{north}}:{{south}}:{{east}}:{{west}}",
        f"https://www.redfin.com/state/{slug}/filter/viewport={{north}}:{{south}}:{{east}}:{{west}}"]
    # no other state's wording (a state whose name is inside another's, "Virginia" in "West Virginia", aside)
    text = json.dumps(out)
    for other in FIRST_FIVE:
        assert other.STATE.name not in text or other.STATE.name in name
    assert any(a["text"].startswith(f"Address points: {name}") for a in out["attribution"])


def test_states_dont_share_their_own_things():
    states = [m.STATE for m in FIRST_FIVE] + [mod(c).STATE for c in CODES]
    assert len({s.fips for s in states}) == len({s.code for s in states}) == len({s.id for s in states}) == len(states)
    assert len({s.extracts[0] for s in states}) == len(states)  # each state's own extract first
    assert len({s.address_points.source.key for s in states}) == len(states)


@pytest.mark.parametrize("code", CODES)
def test_every_state_module_exposes_the_build_steps(code):
    from hah.cli import STEPS

    m = mod(code)
    for step in STEPS:
        assert callable(getattr(m, f"build_{step}")), step
    assert m.REGION["id"] == m.STATE.id


def test_zip_prefixes_for_the_corpus_cover_every_scaffolded_state():
    import sys

    sys.path.insert(0, str(Path(__file__).parents[1]))
    from scripts.make_search_corpus import ZIP3

    assert set(CODES) <= set(ZIP3)
    seen: dict[int, str] = {}
    for st, ranges in ZIP3.items():
        for p in (p for r in ranges for p in r):
            assert p not in seen, f"{p:03d} is listed for {seen.get(p)} and {st}"
            seen[p] = st


def test_validate_fails_a_state_whose_neighbour_has_no_admin_area(tmp_path):
    from hah import validate

    region = tmp_path / "us-al"
    (region / "geocode").mkdir(parents=True)
    areas = [{"names": ["Madison County", "Alabama"]}, {"names": ["Escambia County", "Florida"]}, {"names": ["Hamilton County", "Tennessee"]}, {"names": []}]
    (region / "geocode/admin.json").write_text(json.dumps({"areas": areas}))
    report = validate.Report(echo=False)
    validate.check_neighbours(region, "us-al", report)
    assert report.failed and "mississippi, georgia" in str(report.lines[-1])
    areas += [{"names": ["Lowndes County", "Mississippi"]}, {"names": ["Muscogee County", "Georgia"]}]
    (region / "geocode/admin.json").write_text(json.dumps({"areas": areas}))
    report = validate.Report(echo=False)
    validate.check_neighbours(region, "us-al", report)
    assert not report.failed
    validate.check_neighbours(tmp_path / "gb", "gb", report)  # not a US state: nothing to check
    assert not report.failed
