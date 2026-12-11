import pytest
import json

from hah.find import (FIND_META, build_find, classify_poi, collect, finish_pois, group_streets, key_words,
                      street_key_words, street_words, write_sharded)
from hah.geocode import normalise


def test_words_and_abbreviations():
    assert normalise("McDonald's") == "mcdonalds"  # an apostrophe joins
    assert street_words("N Main St") == ["north", "main", "street"]
    assert key_words("John R. Welsh Humanities Building") == ["building", "humanities", "john", "welsh"]
    assert key_words("The Bank of England") == ["bank", "england"]
    assert street_key_words("North Main Street") == ["main"]  # filed under what's distinctive
    assert street_key_words("Avenue Road") == ["avenue", "road"]  # nothing distinctive: all of it
    assert street_key_words("Highway 76") == ["76"]


def test_classify_poi():
    assert classify_poi({"amenity": "fast_food"}) == ("Fast food", 50)
    assert classify_poi({"building": "university"}) == ("University building", 150)
    assert classify_poi({"amenity": "university", "wikidata": "Q1"}) == ("University", 18_000)
    assert classify_poi({"amenity": "bench"}) is None
    assert classify_poi({"building": "house"}) is None
    assert classify_poi({"boundary": "administrative"}) is None
    assert classify_poi({"shop": "yes"}) == ("Shop", 60)
    assert classify_poi({"highway": "residential"}) is None


def test_finish_pois_dedupes_and_adds_town_and_street():
    places = [["Columbia", "city", -81.035, 34.0, 130_000], ["Forest Acres", "village", -80.97, 34.02, 1000]]
    pois = finish_pois([
        ["Welsh Building", "University building", -81.0245, 33.9988, 150, "1620 College Street"],
        ["Welsh Building", "University building", -81.0246, 33.9989, 150, ""],  # mapped twice
        ["Starbucks", "Cafe", -80.97, 34.02, 50, ""],
    ], places)
    assert [p[0] for p in pois] == ["Welsh Building", "Starbucks"]
    assert pois[0][5] == "1620 College Street, Columbia"
    # a city within reach is named before a nearer village
    assert pois[1][5] == "Columbia"


def test_group_streets_merges_spellings_and_takes_the_usual_code():
    places = [["Columbia", "city", -81.035, 34.0, 130_000]]
    rows = group_streets([
        ("College Street", "1620", "Columbia", "29201", -81.02447, 33.99882),
        ("College St", "1600", "", "29201", -81.0244, 33.9984),
        ("College Street", "12", "", "29208", -81.03, 33.99),
        ("College Street", "1620", "Columbia", "29201", -81.02447, 33.99882),  # repeated
    ], places)
    assert len(rows) == 1
    name, ctx, nums = rows[0]
    assert ctx == "Columbia, 29201"
    assert [n[0] for n in nums] == ["12", "1600", "1620"]  # in number order, once each


def test_write_sharded_splits_big_keys(tmp_path):
    rows = [[f"Starbucks {i}", "Cafe", 0, 0, i, ""] for i in range(40)] + [["Star Inn", "Pub", 0, 0, 5, ""], ["Sta", "x", 0, 0, 1, ""]]
    stats = write_sharded(rows, lambda r: key_words(r[0]), tmp_path / "find", sort_key=lambda r: -r[4], limit=600)
    keys = json.loads((tmp_path / "find/keys/s.json").read_text())
    assert keys["sta"] == -1  # too big: split
    assert keys["star"] == -1 or keys["star"] > 0
    assert keys["sta_"] == 1  # "Sta" itself, exactly
    leaf = next(k for k, v in keys.items() if k.startswith("star") and v > 0 and (tmp_path / f"find/{k}.json").exists())
    data = json.loads((tmp_path / f"find/{leaf}.json").read_text())
    assert data == sorted(data, key=lambda r: -r[4])  # best first
    assert stats["rows"] == 42


def test_build_find_from_osm(tmp_path):
    osm = tmp_path / "p.osm"
    osm.write_text(
        """<?xml version="1.0"?><osm version="0.6">
        <node id="1" lat="34.0" lon="-81.035"><tag k="place" v="city"/><tag k="name" v="Columbia"/><tag k="population" v="130000"/></node>
        <node id="2" lat="34.0093" lon="-81.0736"><tag k="tourism" v="zoo"/><tag k="name" v="Riverbanks Zoo"/></node>
        <node id="3" lat="33.998" lon="-81.025"/><node id="4" lat="33.998" lon="-81.024"/><node id="5" lat="33.999" lon="-81.024"/>
        <way id="9"><nd ref="3"/><nd ref="4"/><nd ref="5"/><nd ref="3"/><tag k="building" v="university"/>
          <tag k="name" v="John R. Welsh Humanities Building"/><tag k="addr:housenumber" v="1620"/><tag k="addr:street" v="College Street"/></way>
        <node id="6" lat="34.004" lon="-81.0345"><tag k="addr:housenumber" v="1400"/><tag k="addr:street" v="Main Street"/></node>
        <node id="10" lat="33.98" lon="-81.05"/><node id="11" lat="33.98" lon="-81.03"/><node id="12" lat="33.99" lon="-81.03"/><node id="13" lat="33.99" lon="-81.05"/>
        <way id="20"><nd ref="10"/><nd ref="11"/><nd ref="12"/><nd ref="13"/><nd ref="10"/></way>
        <relation id="30"><member type="way" ref="20" role="outer"/><tag k="type" v="multipolygon"/>
          <tag k="amenity" v="university"/><tag k="name" v="University of South Carolina"/></relation>
        </osm>"""
    )
    c = collect(osm)
    names = {p[0] for p in c.places}
    assert names == {"Columbia", "University of South Carolina"}  # the campus is a multipolygon
    assert {p[0] for p in c.pois} == {"Riverbanks Zoo", "John R. Welsh Humanities Building"}
    assert {(a[0], a[1]) for a in c.addresses} == {("College Street", "1620"), ("Main Street", "1400")}

    places, stats = build_find(osm, tmp_path / "out", tmp_path / "work", prefiltered=True)
    assert stats["findRows"] == 2 and stats["addresses"] == 2
    geo = tmp_path / "out/geocode"
    keys = json.loads((geo / "find/keys/w.json").read_text())
    shard = json.loads((geo / f"find/{next(iter(keys))}.json").read_text())
    assert shard[0][0] == "John R. Welsh Humanities Building"
    assert shard[0][5] == "1620 College Street, Columbia"
    addr = json.loads((geo / "addr/col.json").read_text())
    assert addr == [["College Street", "Columbia", [["1620", addr[0][2][0][1], addr[0][2][0][2]]]]]
    assert set(FIND_META) == {"find", "findKeys", "addr", "addrKeys"}

    # a region clipped to a shape keeps only what is inside it: here, east of the zoo and south of Main Street's number
    inside = lambda lon, lat: lon > -81.06 and lat < 34.002  # noqa: E731
    places, stats = build_find(osm, tmp_path / "in", tmp_path / "work", prefiltered=True, within=inside)
    assert {p[0] for p in places} == {"Columbia", "University of South Carolina"}
    assert stats["findRows"] == 1 and stats["addresses"] == 1  # no zoo, no 1400 Main Street
    geo = tmp_path / "in/geocode"
    assert not (geo / "find/keys/r.json").exists() and not (geo / "addr/keys/m.json").exists()
    assert json.loads((geo / "addr/col.json").read_text())[0][0] == "College Street"


def test_other_names_are_searchable():
    from hah.geocode import alt_names, write_gazetteer, add_context, _PlaceHandler
    assert alt_names({"name": "University of South Carolina", "short_name": "USC", "official_name": "University of South Carolina"}) == "USC"
    assert alt_names({"name": "X", "alt_name": "Y;Z"}) == "Y; Z"
    h = _PlaceHandler()
    h.add({"name": "University of South Carolina", "short_name": "USC"}, "university", -81.04, 33.99)
    h.add({"name": "Columbia", "place": "city"}, "city", -81.03, 34.0)
    add_context(h.entries)
    usc = h.entries[0]
    assert usc[5] == "Columbia" and usc[6] == "USC"  # context, then other names
    import tempfile, pathlib
    out = pathlib.Path(tempfile.mkdtemp())
    write_gazetteer(h.entries, out)
    assert json.loads((out / "geocode/names/us.json").read_text())[0][0] == "University of South Carolina"
    assert classify_poi({"amenity": "taxi"}) is None


def test_closed_way_marked_area_no_is_still_found(tmp_path):
    osm = tmp_path / "p.osm"
    osm.write_text(
        """<?xml version="1.0"?><osm version="0.6">
        <node id="1" lat="34.0" lon="-81.0"/><node id="2" lat="34.0" lon="-80.99"/><node id="3" lat="34.01" lon="-80.99"/>
        <way id="9"><nd ref="1"/><nd ref="2"/><nd ref="3"/><nd ref="1"/><tag k="leisure" v="track"/><tag k="area" v="no"/>
          <tag k="name" v="Oval Track"/></way>
        </osm>"""
    )
    assert [p[0] for p in collect(osm).pois] == ["Oval Track"]


def test_prefilter_leaves_no_partial_file_when_osmium_fails(tmp_path, monkeypatch):
    import subprocess
    import pytest
    from hah import find

    bad = tmp_path / "x.osm.pbf"
    bad.write_bytes(b"not a pbf")
    monkeypatch.setattr(find.shutil, "which", lambda _: "/usr/bin/osmium")

    def boom(cmd, check):
        open(cmd[cmd.index("-o") + 1], "wb").write(b"half")
        raise subprocess.CalledProcessError(1, cmd)

    monkeypatch.setattr(find.subprocess, "run", boom)
    with pytest.raises(subprocess.CalledProcessError):
        find.prefilter(bad, tmp_path / "work")
    assert list((tmp_path / "work").iterdir()) == []  # nothing a later build would trust


def test_two_streets_of_one_name_in_one_town_stay_two():
    places = [["London", "city", -0.12, 51.5, 9_000_000]]
    rows = group_streets([
        ("High Street", "10", "London", "", -0.2, 51.55),
        ("High Street", "10", "London", "", 0.05, 51.45),  # another High Street, 20 km away
        ("High Street", "10", "London", "", -0.20001, 51.55001),  # the first one mapped twice
        ("High Street", "12", "London", "", -0.2, 51.5502),
    ], places)
    assert len(rows) == 2
    assert sorted(len(r[2]) for r in rows) == [1, 2]


def test_town_context_reaches_its_full_distance_far_north():
    from hah.find import _nearest_town, _towns_grid
    grid, cell = _towns_grid([["Lerwick", "town", -1.145, 60.155, 7000]])
    # 14 km west at 60 degrees north is three 0.25-degree cells away in longitude
    assert _nearest_town(grid, cell, -1.40, 60.155) == "Lerwick"


def test_distant_streets_never_share_a_group_even_when_numbers_interleave():
    places = [["London", "city", -0.12, 51.5, 9_000_000]]
    a, b = (-0.2, 51.55), (0.05, 51.45)
    rows = group_streets([
        ("High Street", "10", "London", "N1", *a),
        ("High Street", "10", "London", "SE9", *b),
        ("High Street", "12", "London", "SE9", b[0] + 0.0003, b[1]),
        ("High Street", "12", "London", "N1", a[0] + 0.0003, a[1]),
    ], places)
    by_code = {r[1]: sorted(n[0] for n in r[2]) for r in rows}
    assert by_code == {"London, N1": ["10", "12"], "London, SE9": ["10", "12"]}


def test_a_duplicate_place_gives_its_other_names_to_the_one_kept():
    from hah.geocode import dedupe
    kept = dedupe([
        ["University of South Carolina", "university", -81.044, 33.986, 15000],
        ["University of South Carolina", "university", -81.040, 33.990, 15000, "USC"],  # the campus outline
    ])
    assert len(kept) == 1 and kept[0][2:4] == [-81.044, 33.986] and kept[0][5] == "USC"


def test_prefilter_cache_is_per_source_path(tmp_path, monkeypatch):
    from hah import find
    a, b = tmp_path / "a" / "x.osm.pbf", tmp_path / "b" / "x.osm.pbf"
    for p in (a, b):
        p.parent.mkdir()
        p.write_bytes(b"x")
    monkeypatch.setattr(find.shutil, "which", lambda _: "/usr/bin/osmium")
    monkeypatch.setattr(find.subprocess, "run", lambda cmd, check: open(cmd[cmd.index("-o") + 1], "wb").write(b"ok"))
    assert find.prefilter(a, tmp_path / "w") != find.prefilter(b, tmp_path / "w")


def test_osm_streets_and_census_ranges_join_the_same_street():
    places = [["Columbia", "city", -81.035, 34.0, 130_000]]
    rows = group_streets(
        [("College Street", "1620", "Columbia", "29201", -81.0245, 33.9988)],
        places,
        ways=[("Joan Street", -81.0445, 34.0447), ("College Street", -81.024, 33.999)],
        ranges=[("Joan St", "29203", 610, 698, -81.04422, 34.04471, -81.04277, 34.04455),
                ("Joan St", "29203", 609, 699, -81.04422, 34.04471, -81.04277, 34.04455),
                ("College St", "29201", 1600, 1698, -81.025, 33.998, -81.023, 33.9995)],
    )
    by = {r[0]: r for r in rows}
    assert set(by) == {"College Street", "Joan Street"}  # OSM's spelled-out name is kept
    joan = by["Joan Street"]
    assert joan[1] == "Columbia, 29203"
    assert joan[2] == [["", -81.0445, 34.0447]]  # no numbers: where the street is
    assert [r[:2] for r in joan[3]] == [[609, 699], [610, 698]]
    college = by["College Street"]
    assert [n[0] for n in college[2]] == ["1620"] and len(college[3]) == 1


def test_read_county_ranges(tmp_path, monkeypatch):
    import json as _json
    from hah import tiger

    feature = {"type": "Feature", "properties": {"FULLNAME": "Joan St", "LFROMHN": "609", "LTOHN": "699", "RFROMHN": "610", "RTOHN": "698",
                                                 "ZIPL": "29203", "ZIPR": "29203"},
               "geometry": {"type": "LineString", "coordinates": [[-81.04422, 34.04471], [-81.0435, 34.0446], [-81.04277, 34.04455]]}}
    odd = dict(feature, properties={**feature["properties"], "FULLNAME": "Queens Blvd", "LFROMHN": "4-10", "RFROMHN": ""})

    class Done:
        stdout = "\n".join(_json.dumps(f) for f in (feature, odd))

    monkeypatch.setattr(tiger.subprocess, "run", lambda *a, **k: Done())
    assert tiger.read_county(tmp_path / "tl_2025_45079_addrfeat.zip") == [
        ("Joan St", "29203", 609, 699, -81.04422, 34.04471, -81.04277, 34.04455),
        ("Joan St", "29203", 610, 698, -81.04422, 34.04471, -81.04277, 34.04455),
    ]


def test_a_heavy_street_word_keeps_only_streets_with_no_lighter_word(tmp_path):
    rows = [[f"Creek Road", f"Town {i}", [["1", 0, 0]] * 20] for i in range(30)]  # "creek" alone: kept
    rows += [["Bear Creek Road", "Sumter", [["1", 0, 0]] * 20], ["Church Creek Road", "Sumter", [["1", 0, 0]] * 20]]
    rows += [[f"Church Street", f"Town {i}", [["1", 0, 0]] * 20] for i in range(30)]
    from hah.find import street_key_words
    write_sharded(rows, lambda r: street_key_words(r[0]), tmp_path / "addr", trim=False, cap=5_000)
    shard = lambda k: {(r[0], r[1]) for r in json.loads((tmp_path / f"addr/{k}.json").read_text())}
    creek = shard(next(p.stem for p in (tmp_path / "addr").glob("cre*.json")))
    assert ("Bear Creek Road", "Sumter") not in creek  # found under "bear"
    assert ("Bear Creek Road", "Sumter") in shard("bea")
    # "church" and "creek" are both heavy: it stays in both rather than in neither
    assert ("Church Creek Road", "Sumter") in creek
    assert ("Creek Road", "Town 3") in creek


def test_a_stop_word_is_not_a_lighter_word(tmp_path):
    from hah.find import street_key_words
    rows = [["Creek Road", f"Town {i}", [["1", 0, 0]] * 20] for i in range(30)] + [["Creek and Road", "Sumter", [["1", 0, 0]] * 20]]
    write_sharded(rows, lambda r: street_key_words(r[0]), tmp_path / "addr", trim=False, cap=5_000)
    creek = next(p for p in (tmp_path / "addr").glob("cre*.json"))
    assert any(r[0] == "Creek and Road" for r in json.loads(creek.read_text()))


def test_an_areas_point_is_the_middle_of_its_largest_piece():
    from hah.find import middle_of_largest, ring_area

    campus = [(-97.74, 30.28), (-97.73, 30.28), (-97.73, 30.29), (-97.74, 30.29)]  # big
    tract = [(-97.78, 30.28), (-97.779, 30.28), (-97.779, 30.281)]  # small, listed first
    assert ring_area(campus) > ring_area(tract)
    lon, lat = middle_of_largest([tract, campus])
    assert (round(lon, 3), round(lat, 3)) == (-97.735, 30.285)
    assert middle_of_largest([[], tract]) == pytest.approx((-97.7793333, 30.2803333))
    assert middle_of_largest([]) is None


def test_a_town_over_the_state_line_is_not_given_first():
    """Central Park is New York (8 km from City Hall), not Guttenberg, New Jersey (3 km, over the Hudson)."""
    from hah.find import _nearest_town, _towns_grid

    places = [["New York", "city", -74.006, 40.7127, 90000, ""], ["Guttenberg", "town", -74.004, 40.792, 1000, ""]]
    grid, cell = _towns_grid(places, away=[False, True])
    assert _nearest_town(grid, cell, -73.9648, 40.7838, away=False) == "New York"
    # over the line, its own side's town still comes first; and with nothing on its side, the other
    assert _nearest_town(grid, cell, -74.01, 40.79, away=True) == "Guttenberg"
    only_nj, c2 = _towns_grid(places[1:], away=[True])
    assert _nearest_town(only_nj, c2, -73.9648, 40.7838, away=False) == "Guttenberg"
    # with no state line (Great Britain), the nearest
    plain, c3 = _towns_grid(places)
    assert _nearest_town(plain, c3, -73.9648, 40.7838) == "Guttenberg"


def test_a_word_still_too_heavy_is_split_by_town(tmp_path):
    from hah.find import town_words

    # "Rue de l'Église" in 40 communes, filed under nothing but "leglise"; one big one in Colmar
    rows = [["Rue de l'Église", f"Village {chr(97 + i % 26)}{i}, 01000", [["1", 0, 0]] * 10] for i in range(40)]
    rows.append(["Rue de l'Église", "Colmar, 68000", [["1", 0, 0]] * 60])
    rows.append(["Rue de la Paix", "Paris 2e Arrondissement, 75002", [["1", 0, 0]] * 5])
    assert town_words(rows[-1]) == ["arrondissement", "paris"]
    stats = write_sharded(rows, lambda r: street_key_words(r[0], frozenset({"rue"})), tmp_path / "addr",
                          sort_key=lambda r: -len(r[2]), limit=1_500, trim=False, split_over=6_000, towns_of=town_words)
    assert stats["splitByTown"] == ["leglise"]
    keys = {}
    for f in (tmp_path / "addr/keys").glob("*.json"):
        keys.update(json.loads(f.read_text()))
    rows_of = lambda k: json.loads((tmp_path / f"addr/{k}.json").read_text())
    # the town's compound word finds Colmar's street on its own
    colmar = [k for k in keys if k.startswith("leglise-c") and keys[k] > 0]
    assert colmar and any(r[1] == "Colmar, 68000" for k in colmar for r in rows_of(k))
    # the word alone keeps its biggest streets first, within the size
    alone = [k for k in keys if k in ("leg", "leglise", "leglise_") and keys[k] > 0]
    kept = [r for k in alone for r in rows_of(k)]
    assert kept and kept[0][1] == "Colmar, 68000" and len(kept) < 41
    assert sum(len(json.dumps(r, separators=(",", ":"), ensure_ascii=False)) + 1 for r in kept) <= 6_000
    # a light word is untouched
    assert any(r[0] == "Rue de la Paix" for k in keys if k.startswith("pai") and keys[k] > 0 for r in rows_of(k))


def test_polish_streets_from_the_register_and_osm_are_one_with_osms_name():
    from hah.find import LANGUAGE_GENERIC, street_group_key as k

    for a, b in [("al. Jerozolimskie", "Aleje Jerozolimskie"), ("Aleja Niepodległości", "al. Niepodległości"),
                 ("pl. Defilad", "Plac Defilad"), ("os. Tysiąclecia", "Osiedle Tysiąclecia"),
                 ("ul. Marszałkowska", "Marszałkowska"), ("ulica Długa", "Długa")]:
        assert k(a, "pl") == k(b, "pl"), (a, b)
    # the kind is kept: a square and the street off it are two
    assert k("Plac Wolności", "pl") != k("Wolności", "pl")
    assert k("al. Jerozolimskie") != k("Aleje Jerozolimskie")  # only for Polish
    points = [("al. Jerozolimskie", "44", "Warszawa", "00-024", 21.0101, 52.2318)]
    osm = [("Aleje Jerozolimskie", "46", "Warszawa", "", 21.0098, 52.2317)]
    rows = group_streets(osm, [], points=points, language="pl")
    assert len(rows) == 1 and rows[0][0] == "Aleje Jerozolimskie" and [n[0] for n in rows[0][2]] == ["44", "46"]
    # filed under the name, never the kind; a street called "Rynek" alone under "rynek"
    g = LANGUAGE_GENERIC["pl"]
    assert street_key_words("Aleje Jerozolimskie", g) == ["jerozolimskie"]
    assert street_key_words("pl. Defilad", g) == ["defilad"]
    assert street_key_words("Rynek Główny", g) == ["glowny"]
    assert street_key_words("Rynek", g) == ["rynek"]
    assert street_key_words("Żółkiewskiego", g) == ["zolkiewskiego"]


def test_polish_street_words_match_the_app():
    from pathlib import Path

    from hah.find import LANGUAGE_GENERIC

    ts = (Path(__file__).parents[2] / "app/src/geocode.ts").read_text(encoding="utf-8")
    kinds = ts[ts.index("const POLISH_KINDS"):]
    kinds = kinds[:kinds.index("]);")]
    block = ts[ts.index("  pl: {"):]
    block = block[:block.index("  },")]
    for word in LANGUAGE_GENERIC["pl"]:
        assert f'"{word}"' in kinds or word in block, word
