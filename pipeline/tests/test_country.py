"""The shared country module and its parts. No network and no GDAL: every source is stubbed."""

import io
import json
import zipfile

import jsonschema
import pytest

from hah import manifest as manifest_mod
from hah.geocode import build_pattern_postcodes, pattern_key
from hah.regions.country import Country, PostcodeFormat, geofabrik, mobility_feeds, read_geonames_postcodes
from hah.zones.index import Indicator, combine, deciles, index_meta, number, zone_data


def test_pattern_postcodes_shards_areas_and_repeats(tmp_path):
    rows = [("M5V 3L9", -79.39, 43.64), ("m5v 2t6", -79.38, 43.65), ("M5V 3L9", -79.37, 43.66), ("K1A 0B1", -75.7, 45.42), ("x", 0, 0)]
    meta = build_pattern_postcodes(rows, tmp_path, shard=3, areas=(3,))
    assert meta == {"postcodes": 3, "outwards": 2, "postcodeAreas": 2}
    m5v = json.loads((tmp_path / "geocode/pc/M5V.json").read_text())
    assert m5v["M5V3L9"] == [-79.38, 43.65]  # the middle of its two rows
    assert m5v["M5V"] == [-79.38, 43.65] and set(m5v) == {"M5V", "M5V2T6", "M5V3L9"}
    assert pattern_key("k1a 0b1") == "K1A0B1"
    # a rebuild clears what was there
    build_pattern_postcodes([("2000", 151.2, -33.87), ("2010", 151.21, -33.88)], tmp_path, shard=2)
    assert sorted(p.name for p in (tmp_path / "geocode/pc").iterdir()) == ["20.json"]


def test_uk_layout_for_northern_ireland(tmp_path):
    build_pattern_postcodes([("BT1 5GS", -5.93, 54.6), ("BT71 4AA", -6.7, 54.5)], tmp_path, shard=1, scheme="uk")
    assert json.loads((tmp_path / "geocode/pc/BT1.json").read_text()) == {"BT15GS": [-5.93, 54.6]}
    assert (tmp_path / "geocode/pc/BT71.json").exists()


def test_read_geonames_postcodes(tmp_path):
    z = tmp_path / "AU.zip"
    with zipfile.ZipFile(z, "w") as f:
        f.writestr("readme.txt", "about")
        f.writestr("AU.txt", "AU\t2000\tSydney\tNew South Wales\tNSW\t\t\t\t\t-33.87\t151.21\t4\n"
                             "AU\t0800\tDarwin\tNorthern Territory\tNT\t\t\t\t\t-12.46\t130.84\t4\nAU\tbad\n")
    assert list(read_geonames_postcodes(z)) == [("2000", 151.21, -33.87), ("0800", 130.84, -12.46)]
    assert list(read_geonames_postcodes(z, [140, -40, 155, -30])) == [("2000", 151.21, -33.87)]


def test_mobility_feeds_by_country_and_box(tmp_path):
    cat = tmp_path / "feeds.csv"
    head = ("id,data_type,location.country_code,redirect.id,status,provider,name,urls.latest,urls.direct_download,urls.license,"
            "location.bounding_box.minimum_latitude,location.bounding_box.maximum_latitude,"
            "location.bounding_box.minimum_longitude,location.bounding_box.maximum_longitude")
    rows = ["mdb-1,gtfs,IE,,active,Dublin Bus,,https://m/1.zip,,CC BY,53.2,53.5,-6.5,-6.0",
            "mdb-2,gtfs,IE,,deprecated,Old,,https://m/2.zip,,,53.2,53.5,-6.5,-6.0",
            "mdb-3,gtfs,GB,,active,Translink,Metro,https://m/3.zip,,,54.5,54.7,-6.1,-5.8",
            "mdb-4,gtfs,IE,,active,No box,,https://m/4.zip,,,,,,",
            "mdb-5,gtfs,IE,,active,FlixBus,,https://m/5.zip,,,50,56,-10,-5",
            "mdb-6,gtfs-rt,IE,,active,Realtime,,https://m/6,,,50,56,-10,-5"]
    cat.write_text(head + "\n" + "\n".join(rows) + "\n")
    feeds = mobility_feeds([-10.7, 51.3, -5.3, 55.5], ("IE", "GB"), prefix="ie", skip=("flixbus",), catalogue=cat)
    assert [f.id for f in feeds] == ["mdb-1", "mdb-3"]
    assert feeds[1].source.attribution == "Translink (Metro)" and feeds[0].source.key == "transit/ie/mdb-1.zip"


def test_deciles_number_and_combine():
    assert deciles({str(i): float(i) for i in range(20)})["0"] == 1
    assert deciles({str(i): float(i) for i in range(20)}, higher_is_better=False)["0"] == 10
    assert [number(v) for v in ("12", "1,5", "1,234", "..", "x", " 7.5 ", None, "")] == [12.0, 1.5, 1234.0, None, None, 7.5, None, None]
    income = {"a": 10.0, "b": 20.0, "c": 30.0}
    jobless = {"a": 9.0, "b": 5.0}  # c has no figure
    both = combine([(income, True), (jobless, False)], at_least=2)
    assert set(both) == {"a", "b"} and both["b"] > both["a"]
    assert set(combine([(income, True), (jobless, False)])) == {"a", "b", "c"}


def test_zone_data_and_meta():
    ranked = {"overall": {"A1": 3, "A2": 9}, "crime": {"A1": 5}}
    z = zone_data("ie", {"A1": "Ballymun"}, ranked)
    assert z["A1"].deciles == {"overall": 3, "crime": 5} and z["A2"].name == "A2" and z["A2"].nation == "ie"
    inds = [Indicator("overall", "Deprivation", "Index 2022", "What it is.", featured=True), Indicator("crime", "Crime", "Crime", "Recorded crime.")]
    meta = index_meta(nations={"ie": ("Ireland", 2)}, indicators=inds, decile_note="Ranked.", coverage_note="Only here.", sources=[])
    assert [i["id"] for i in meta["indicators"]] == ["overall", "crime"] and meta["indicators"][0]["featured"]
    assert meta["nations"] == {"ie": {"name": "Ireland", "zones": 2}}
    assert all("caution" not in i["words"] for i in meta["indicators"])  # only when an index has one
    careful = Indicator("overall", "Deprivation", "Index 2022", "What it is.", caution="Counts lone parents. Use it with care.")
    meta = index_meta(nations={"ie": ("Ireland", 2)}, indicators=[careful], decile_note="", coverage_note="", sources=[])
    assert meta["indicators"][0]["words"]["caution"] == "Counts lone parents. Use it with care."
    with pytest.raises(ValueError):
        Indicator("wealth", "Wealth", "x", "y")


def test_spearman_shares_ranks_between_ties():
    from hah.zones.index import spearman

    assert spearman({"a": 1, "b": 2, "c": 3}, {"a": 30, "b": 20, "c": 10, "d": 0}) == (pytest.approx(-1.0), 3)
    rho, n = spearman({"a": 1, "b": 1, "c": 2, "d": 3}, {"a": 1, "b": 2, "c": 3, "d": 4})
    assert n == 4 and 0.9 < rho < 1


def _country(**kw):
    return Country(id="xx", name="Testland", bbox=[0.0, 0.0, 2.0, 2.0], default_view={"center": [1, 1], "zoom": 6},
                   osm=[geofabrik("europe/testland")], profile="ie", admin_levels=(2, 6), show_level=6, home="Testland",
                   zones=lambda out: {}, attribution=[{"text": "© OpenStreetMap contributors"}], **kw)


def test_country_region_steps_and_area():
    c = _country()
    assert c.region == {"id": "xx", "name": "Testland", "bbox": [0.0, 0.0, 2.0, 2.0], "defaultView": {"center": [1, 1], "zoom": 6}, "units": "metric"}
    assert len(c.steps()) == 7 and c.within is None
    ring = [[0, 0], [4, 0], [4, 4], [0, 4]]
    c = _country(area=ring)
    assert c.bbox == [0.0, 0.0, 4.0, 4.0] and c.region["area"] == ring and c.within(1, 1) and not c.within(5, 5)
    with pytest.raises(ValueError):
        _country(postcode=PostcodeFormat(r"\d{4}", 2))
    assert c.build_transit(None) is None  # no feeds: no step


def test_country_manifest(tmp_path):
    (tmp_path / "roads").mkdir()
    (tmp_path / "basemap").mkdir()
    inds = [Indicator("overall", "Deprivation", "Index", "Help.", featured=True)]
    (tmp_path / "zones-meta.json").write_text(json.dumps(index_meta(
        nations={"xx": ("Testland", 10)}, indicators=inds, decile_note="n", coverage_note="c", sources=[])))
    (tmp_path / "roads/roads-meta.json").write_text(json.dumps({
        "walk": {"z": 12, "maxSpeedMs": 1.34}, "cycle": {"z": 11, "maxSpeedMs": 4.4}, "drive": {"z": 10, "maxSpeedMs": 34.7}}))
    (tmp_path / "basemap/basemap-meta.json").write_text(json.dumps(
        {"file": "basemap/xx.pmtiles", "glyphs": "basemap/fonts/{fontstack}/{range}.pbf", "sprite": "basemap/sprites/v4", "maxzoom": 13}))
    fmt = PostcodeFormat(r"[A-Z]\d[A-Z](?:\s?\d[A-Z]\d)?", 3, areas=(3,), label="Postal code", area_label="Postal code area")
    links = [{"name": "Homes", "url": "https://example.test/?lat={lat}&lon={lon}", "shape": "circle"}]
    m = _country(postcode=fmt, postcodes=lambda: [], country_names=("Testland", "TL"), home_links=links).build_manifest(tmp_path)
    jsonschema.validate(m, manifest_mod.SCHEMA)
    assert m["geocode"]["postcode"] == "pattern" and m["geocode"]["countryNames"] == ["Testland", "TL"]
    assert m["geocode"]["postcodeFormat"] == {"pattern": fmt.pattern, "shard": 3, "position": "end", "label": "Postal code",
                                              "areaLabel": "Postal code area", "areas": [3]}
    assert m["portals"] == [] and m["homeLinks"] == links and "listings" not in m and m["units"] == "metric"
    m = _country(postcode="uk", postcodes=lambda: []).build_manifest(tmp_path)
    assert m["geocode"]["postcode"] == "uk" and "postcodeFormat" not in m["geocode"]
    assert _country().build_manifest(tmp_path)["geocode"]["postcode"] == "none"


def test_csv_address_register(tmp_path, monkeypatch):
    """A national register as one delimited file in a zip (Norway's Matrikkelen): read as it streams."""
    from hah import address_points as ap_mod
    from hah.sources import Source

    monkeypatch.setenv("HAH_CACHE", str(tmp_path))
    (tmp_path / "no").mkdir()
    text = ("﻿adressenavn;nummer;bokstav;Nord;Øst;postnummer;poststed;kommunenummer\n"
            "Storgata;5;B;59.914;10.752;0184;OSLO;0301\n"
            "Storgata;7;;59,915;10,753;0184;OSLO;0301\n"       # a decimal comma
            "Kirkeveien;1;;78.2;15.6;9170;LONGYEARBYEN;2100\n"  # Svalbard: outside the box
            ";12;;59.9;10.7;0184;OSLO;0301\n"                   # no street
            "Bryggen;3;;60.397;5.324;5003;BERGEN;4601\n")       # held out
    with zipfile.ZipFile(tmp_path / "no/adresser.zip", "w") as z:
        z.writestr("Basisdata_Adresse.csv", text.encode("utf-8"))
        z.writestr("readme.txt", "x")
    ap = ap_mod.AddressPoints(
        source=Source(key="no/adresser.zip", url="https://example.test/a.zip", licence="CC BY 4.0", attribution="Kartverket"),
        schema="csv", delimiter=";", title_case=True, hold_out={"kommunenummer": frozenset({"4601"})},
        columns={"street": "adressenavn", "number": "nummer", "letter": "bokstav", "lon": "Øst", "lat": "Nord",
                 "city": "poststed", "postcode": "postnummer"})
    points, held = ap_mod.read_points(ap, [4.0, 57.5, 31.5, 71.5])
    assert held == 1
    assert points == [("Storgata", "5b", "Oslo", "0184", 10.752, 59.914), ("Storgata", "7", "Oslo", "0184", 10.753, 59.915)]


def test_basemap_in_bands(tmp_path, monkeypatch):
    """A large country's basemap: one file per band of zooms, the later ones listed in `more`."""
    from hah import basemap

    cut, boxes = [], []

    def fake_extract(bbox, maxzoom, key, *, outline=None, minzoom=0, **_):
        cut.append((minzoom, maxzoom, outline is not None))
        boxes.append(bbox)
        f = tmp_path / f"{key}-{minzoom}-{maxzoom}.pmtiles"
        f.write_bytes(b"x" * (10 + maxzoom))
        return f

    monkeypatch.setenv("HAH_CACHE", str(tmp_path / "cache"))
    monkeypatch.setattr(basemap, "extract_basemap", fake_extract)
    monkeypatch.setattr(basemap, "extract_size", lambda build, region, lo, hi: 1000)  # every band fits: no split
    monkeypatch.setattr(basemap, "latest_build", lambda: "20261207.pmtiles")
    monkeypatch.setattr(basemap, "install_assets", lambda out: {"fonts": 0, "sprites": 0})
    out = tmp_path / "out"
    outline = {"type": "Feature", "properties": {}, "geometry": {"type": "Polygon", "coordinates": [[[11, 55], [24, 55], [24, 69], [11, 69], [11, 55]]]}}
    meta = basemap.build_basemap(out, [10, 55, 25, 69], "se", maxzoom=13, outline=outline, bands=(12, 13))
    # zooms 0-7 uncut over the box and 10 degrees more (context round the country), then cut
    assert cut == [(0, 7, False), (8, 11, True), (12, 12, True), (13, 13, True)]
    assert boxes[0] == [0.0, 45.0, 35.0, 79.0]
    assert meta["file"] == "basemap/se.pmtiles" and meta["maxzoom"] == 13
    assert meta["more"] == [{"file": "basemap/se-z8.pmtiles", "minzoom": 8, "maxzoom": 11},
                            {"file": "basemap/se-z12.pmtiles", "minzoom": 12, "maxzoom": 12},
                            {"file": "basemap/se-z13.pmtiles", "minzoom": 13, "maxzoom": 13}]
    assert sorted(p.name for p in (out / "basemap").glob("*.pmtiles")) == ["se-z12.pmtiles", "se-z13.pmtiles", "se-z8.pmtiles", "se.pmtiles"]
    # one file, as before: no `more`
    meta = basemap.build_basemap(out, [10, 55, 25, 69], "se", maxzoom=12)
    assert "more" not in meta and [p.name for p in (out / "basemap").glob("*.pmtiles")] == ["se.pmtiles"]


def test_manifest_schema_takes_a_short_caution_on_an_indicator():
    import jsonschema

    from hah import manifest as manifest_mod

    item = manifest_mod.SCHEMA["properties"]["zones"]["properties"]["indicators"]["items"]
    ind = {"id": "overall", "label": "Deprivation", "nations": {"ie": "Index"},
           "words": {"chip": "Deprivation", "levels": [{"value": 0, "label": "Any", "short": "Any"}], "ends": ["a", "b"],
                     "caution": "Counts lone parents. Use it to understand an area, not to rule people out."}}
    jsonschema.validate(ind, item)
    for bad in ("", "x" * 201, 3):
        with pytest.raises(jsonschema.ValidationError):
            jsonschema.validate({**ind, "words": {**ind["words"], "caution": bad}}, item)
