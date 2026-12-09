"""The Hong Kong adapter. No network and no GDAL: every source is stubbed (CI has none)."""

import json
import zipfile

import pytest

from hah.regions import hk
from hah.roads.profiles import parse_maxspeed
from hah.zones import hk as zones_hk
from hah.zones.index import INCOME_LEVELS


@pytest.fixture
def cache(tmp_path, monkeypatch):
    c = tmp_path / "cache"
    monkeypatch.setenv("HAH_CACHE", str(c))
    hk.als_rows.cache_clear()
    yield c
    hk.als_rows.cache_clear()


# ---- the region ---------------------------------------------------------------------------------
def test_region_config():
    r = hk.REGION
    assert r["id"] == "hk" and r["name"] == "Hong Kong" and r["bbox"] == [113.78, 22.12, 114.47, 22.61] and r["units"] == "metric"
    inside = {"Central": (114.158, 22.286), "Sha Tin": (114.191, 22.382), "Mui Wo": (114.002, 22.265),
              "Tai O": (113.862, 22.253), "Tung Ping Chau": (114.432, 22.545), "Po Toi": (114.255, 22.168),
              "Waglan Island": (114.303, 22.183), "Lok Ma Chau": (114.07, 22.51), "Chek Lap Kok": (113.92, 22.31),
              "Tseung Kwan O": (114.26, 22.31), "Sai Kung": (114.27, 22.38)}
    for name, (lon, lat) in inside.items():
        assert hk.COUNTRY.within(lon, lat), name
    # Shenzhen's centre and Macau are not
    for name, (lon, lat) in {"Shenzhen, Luohu": (114.13, 22.64), "Macau": (113.54, 22.19)}.items():
        assert not hk.COUNTRY.within(lon, lat), name
    c = hk.COUNTRY
    assert (c.profile, c.locale, c.timezone, c.holidays, c.language) == ("hk", "en-GB", "Asia/Hong_Kong", "HK", None)
    assert c.admin_levels == (3, 5, 6) and c.show_level == 6 and c.home == "Hong Kong"
    assert c.postcode is None and c.english_names and c.context_kinds == ("town", "suburb")
    assert "Hong Kong" in c.country_names and "Kowloon" not in c.country_names
    assert c.osm[0].url == "https://download.geofabrik.de/asia/china/hong-kong-latest.osm.pbf"
    assert c.listings == {"url": "https://listings.homearea.info", "channels": ["rent", "buy"], "source": "centaline"}


def test_module_exposes_the_build_steps_and_loads_by_its_id():
    from hah.cli import STEPS, _region

    for step in STEPS:
        assert callable(getattr(hk, f"build_{step}")), step
    assert _region("hk") is hk


def test_attribution_credits_every_source():
    text = " ".join(a["text"] for a in hk.ATTRIBUTION)
    for word in ("OpenStreetMap", "GHESI", "Health Bureau", "Census and Statistics", "Address Lookup Service",
                 "Community GTFS", "Walkability"):
        assert word in text, word


def test_hong_kong_speed_limits():
    assert parse_maxspeed("HK:urban", "primary", "hk") == 50
    assert parse_maxspeed("HK:motorway", "motorway", "hk") == 80
    assert parse_maxspeed("70", "trunk", "hk") == 70


# ---- English names ------------------------------------------------------------------------------
def test_english_part_of_a_two_language_name():
    from hah.osm_names import english

    assert english("黃竹坑道 Wong Chuk Hang Road") == "Wong Chuk Hang Road"
    assert english("英皇道 King's Road") == "King's Road"
    assert english("香港 Hong Kong") == "Hong Kong"
    assert english("Mong Kok") is None  # nothing to take out
    assert english("太古城") is None  # nothing Latin left


def test_english_tags_prefer_the_en_tag_and_drop_the_territory_as_a_town():
    from hah.osm_names import english_tags

    class T:
        def __init__(self, k, v):
            self.k, self.v = k, v

    def tags(**kw):
        return [T(k.replace("_", ":"), v) for k, v in kw.items()]

    out = english_tags(tags(name="沙田 Sha Tin", name_en="Sha Tin", name_zh="沙田"))
    assert out["name"] == "Sha Tin" and out["name:zh"] == "沙田"
    out = english_tags([T("addr:street", "英皇道 King's Road"), T("addr:city", "香港 Hong Kong"), T("addr:housenumber", "1")])
    assert out["addr:street"] == "King's Road" and "addr:city" not in out
    assert english_tags(tags(name="Mong Kok")) is None


# ---- the measure ----------------------------------------------------------------------------------
def write_ghesi(path, rows):
    import openpyxl

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "SSUG"
    ws.append(["Small Subunit Group", "Name of Small Subunit Group (in English)", "Frequency distribution"] + [None] * 9
              + ["Mean GHESI decile", "GHESI category", "Number of study population", "Number of study households", "Area"])
    ws.append([None, None, "1st (most well-off)"] + [None] * 14)
    for code, name, mean in rows:
        ws.append([code, name] + [0.1] * 10 + [mean, "D", 1000, 400, 10000])
    ws.append(["Overall", "Hong Kong"] + [0.1] * 10 + [5.5, "D", 6927262, 2656604, 1114000000])
    wb.save(path)


def square(x, y, d=0.001):
    return {"type": "Polygon", "coordinates": [[[x, y], [x + d, y], [x + d, y + d], [x, y + d], [x, y]]]}


def ghesi_fixture(n=2100):
    rows = [(f"{10000 + i}", f"{100 + i // 40}/{i % 40:02d}", 1 + (i % 90) / 10) for i in range(n)]
    rows.append(("11324S(A)", "[113/24] & [113/25]", 9.8))
    return rows


def test_read_ghesi_and_rank_most_well_off_highest(tmp_path):
    path = tmp_path / "g.xlsx"
    write_ghesi(path, ghesi_fixture())
    g = zones_hk.read_ghesi(path)
    assert len(g) == 2101 and "Overall" not in g and g["11324S(A)"] == ("[113/24] & [113/25]", 9.8)
    r = zones_hk.ranked(g)["overall"]
    # a low mean decile is well-off: the top tenth here
    assert r["10000"] == 10 and r["11324S(A)"] == 1
    assert zones_hk.merged_parts(g) == {"11324S(A)": ["113/24", "113/25"]}


def test_merged_areas_are_dissolved_from_their_parts(tmp_path):
    path = tmp_path / "ssug.geojson"
    feats = [{"type": "Feature", "properties": {"ssbg": "11324", "ssbg_eng": "113/24"}, "geometry": square(114.0, 22.3)},
             {"type": "Feature", "properties": {"ssbg": "11325", "ssbg_eng": "113/25"}, "geometry": square(114.001, 22.3)},
             {"type": "Feature", "properties": {"ssbg": "11101S", "ssbg_eng": "111/01-02"}, "geometry": square(114.1, 22.3)},
             {"type": "Feature", "properties": {"ssbg": "99999", "ssbg_eng": "999/99"}, "geometry": square(114.2, 22.3)}]
    path.write_text(json.dumps({"type": "FeatureCollection", "features": feats}))
    g = {"11324S(A)": ("[113/24] & [113/25]", 9.8), "11101S": ("111/01-02", 2.6)}
    namer = zones_hk.nearest_place_namer([("Quarry Bay", 114.1005, 22.3005)])
    out = {f["properties"]["ssbg"]: f for f in zones_hk.features(path, g, namer)}
    assert set(out) == {"11324S(A)", "11101S"}  # an area GHESI has no figure for has no zone
    from shapely.geometry import shape

    merged = shape(out["11324S(A)"]["geometry"])
    assert merged.area == pytest.approx(0.002 * 0.001, rel=0.01) and merged.geom_type == "Polygon"
    assert out["11101S"]["properties"]["name"] == "Quarry Bay"
    assert out["11324S(A)"]["properties"]["name"] == "Area [113/24] & [113/25]"  # no place within 2 km


def test_merged_area_whose_part_is_missing_fails(tmp_path):
    path = tmp_path / "ssug.geojson"
    path.write_text(json.dumps({"type": "FeatureCollection", "features": [
        {"type": "Feature", "properties": {"ssbg": "11324", "ssbg_eng": "113/24"}, "geometry": square(114.0, 22.3)}]}))
    with pytest.raises(RuntimeError, match="11324S"):
        list(zones_hk.features(path, {"11324S(A)": ("[113/24] & [113/25]", 9.8)}))


def test_meta_words():
    m = zones_hk.meta(2252)
    ind = m["indicators"][0]
    assert m["nations"] == {"hk": {"name": "Hong Kong", "zones": 2252}}
    assert ind["id"] == "overall" and ind["words"]["chip"] == "Economic status" and "caution" not in ind["words"]
    assert ind["words"]["levels"] == INCOME_LEVELS
    assert "Health Bureau" in m["sources"][0]["name"]


# ---- addresses and named things -----------------------------------------------------------------
def als_feature(lon, lat, eng):
    return {"type": "Feature", "geometry": {"type": "Point", "coordinates": [lon, lat]},
            "properties": {"Address": {"PremisesAddress": {"EngPremisesAddress": eng, "ChiPremisesAddress": {}}}}}


ALS_FEATURES = [
    als_feature(114.2177, 22.2864, {"BuildingName": "NAM HOI MANSION", "EngEstate": {"EstateName": "TAIKOO SHING"},
                                    "EngStreet": {"BuildingNoFrom": "2", "StreetName": "TAI WING AVENUE"},
                                    "EngDistrict": "EASTERN DISTRICT", "Region": "HK"}),
    als_feature(114.2179, 22.2866, {"EngEstate": {"EstateName": "TAIKOO SHING"},
                                    "EngStreet": {"BuildingNoFrom": "18", "StreetName": "TAIKOO SHING ROAD"},
                                    "EngDistrict": "EASTERN DISTRICT", "Region": "HK"}),
    als_feature(114.1909, 22.2879, {"EngStreet": {"BuildingNoFrom": "23", "StreetName": "OIL STREET"},
                                    "EngDistrict": "EASTERN DISTRICT", "Region": "HK"}),
    als_feature(114.05, 22.45, {"EngVillage": {"VillageName": "A KUNG NGAM", "BuildingNoFrom": "28",
                                               "LocationName": "SHAP PAT HEUNG, YUEN LONG"},
                                "EngDistrict": "YUEN LONG DISTRICT", "Region": "NT"}),
    als_feature(114.26, 22.31, {"BuildingName": "THE WELLINGTON", "EngStreet": {"BuildingNoFrom": "8", "StreetName": "TONG MING STREET",
                                                                                "LocationName": "TSEUNG KWAN O"},
                                "EngDistrict": "SAI KUNG DISTRICT", "Region": "NT"}),
    {"type": "Feature", "geometry": None, "properties": {}},
]


def test_als_record_flattens_street_and_village_addresses():
    r = hk.als_record(ALS_FEATURES[0])
    assert (r["NUMBER"], r["STREET"], r["ESTATE"], r["BUILDING"], r["CITY"], r["VILLAGE"]) == \
        ("2", "TAI WING AVENUE", "TAIKOO SHING", "NAM HOI MANSION", "", "")
    v = hk.als_record(ALS_FEATURES[3])
    assert (v["NUMBER"], v["STREET"], v["VILLAGE"], v["CITY"], v["LOCATION"]) == \
        ("28", "A KUNG NGAM", "A KUNG NGAM", "Shap Pat Heung", "SHAP PAT HEUNG, YUEN LONG")
    assert hk.als_record(ALS_FEATURES[-1]) is None


def write_als(cache, features, n_copies=1):
    path = cache / hk.ALS.key
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("als_addresses_(eastern_district).geojson", json.dumps({"type": "FeatureCollection", "features": features * n_copies}))
        z.writestr("als_addresses_3d_(public_rental_housing).geojson", "not read")
    return path


def test_address_points_hold_out_tseung_kwan_o(cache, monkeypatch):
    from hah import address_points

    write_als(cache, ALS_FEATURES, n_copies=30_000)
    points, held = address_points.read_points(hk.ADDRESS_POINTS, hk.BBOX)
    assert held == 30_000
    assert ("Tai Wing Avenue", "2", "", "", 114.2177, 22.2864) in points
    assert ("A Kung Ngam", "28", "Shap Pat Heung", "", 114.05, 22.45) in points
    assert not any(p[0] == "Tong Ming Street" for p in points)


def test_too_few_addresses_fail(cache):
    write_als(cache, ALS_FEATURES)
    with pytest.raises(RuntimeError, match="only 5 addresses"):
        hk.als_rows()


def test_named_rows_estates_buildings_villages():
    rows = tuple(r for r in (hk.als_record(f) for f in ALS_FEATURES) if r)
    named = list(hk.named_rows(rows))
    by = {(r[0], r[1]): r for r in named}
    assert by[("Nam Hoi Mansion", "Building")][5] == "2 Tai Wing Avenue"
    estate = by[("Taikoo Shing", "Housing estate")]
    assert estate[2:4] == [114.2178, 22.2865] and estate[4] == hk.ESTATE_RANK
    assert ("A Kung Ngam", "Village") in by
    # the held-out area's building would give its street away
    assert ("The Wellington", "Building") not in by


# ---- timetables ---------------------------------------------------------------------------------
def test_untimed_stops_get_times_by_distance():
    at = {"a": (114.0, 22.0), "b": (114.001, 22.0), "c": (114.003, 22.0), "d": (114.004, 22.0)}
    rows = [{"trip_id": "t", "stop_id": s, "stop_sequence": str(i + 1), "arrival_time": t, "departure_time": t, "timepoint": "1" if t else "0"}
            for i, (s, t) in enumerate([("a", "07:00:00"), ("b", ""), ("c", ""), ("d", "07:04:00")])]
    out = hk.interpolate(list(reversed(rows)), at)
    assert [r["arrival_time"] for r in out] == ["07:00:00", "07:01:00", "07:03:00", "07:04:00"]
    assert hk.interpolate(rows[1:3], at) == []  # nothing timed: nothing to go on


def write_td(path):
    files = {
        "agency.txt": "agency_id,agency_name,agency_url,agency_timezone\nKMB,KMB,https://kmb.hk,Asia/Hong_Kong\nTRAM,HK Tramways,https://hktramways.com,Asia/Hong_Kong\n",
        "routes.txt": "route_id,agency_id,route_short_name,route_long_name,route_type\n1,KMB,1,Bus,3\n4001,TRAM,,Shau Kei Wan - Western Market,0\n",
        "trips.txt": "route_id,service_id,trip_id\n1,287,bus-1\n4001,287,tram-1\n",
        "stops.txt": "stop_id,stop_name,stop_lat,stop_lon\na,A,22.28,114.15\nb,B,22.28,114.16\nc,C,22.28,114.17\nz,Z,22.3,114.2\n",
        "stop_times.txt": "trip_id,arrival_time,departure_time,stop_id,stop_sequence\nbus-1,07:00:00,07:00:00,z,1\nbus-1,07:10:00,07:10:00,a,2\n"
                          "tram-1,07:00:00,07:00:00,a,1\ntram-1,,,b,2\ntram-1,07:10:00,07:10:00,c,3\n",
        "calendar.txt": "service_id,monday,tuesday,wednesday,thursday,friday,saturday,sunday,start_date,end_date\n287,1,1,1,1,1,0,0,20200101,20991231\n",
        "frequencies.txt": "trip_id,start_time,end_time,headway_secs\ntram-1,07:00:00,09:00:00,120\nbus-1,07:00:00,09:00:00,600\n",
    }
    with zipfile.ZipFile(path, "w") as z:
        for name, text in files.items():
            z.writestr(name, text)


def test_feeds_add_the_transport_departments_trams(cache):
    import csv
    import io

    td = cache / hk.GTFS_TD.key
    td.parent.mkdir(parents=True)
    write_td(td)
    feeds = hk.feeds()
    assert [f.id for f in feeds] == ["hk-community", "td-trams"]
    assert feeds[0].source.url == "https://files.mobilitydatabase.org/mdb-2933/latest.zip"
    with zipfile.ZipFile(cache / hk.TD_TRAMS.key) as z:
        routes = list(csv.DictReader(io.TextIOWrapper(z.open("routes.txt"))))
        times = list(csv.DictReader(io.TextIOWrapper(z.open("stop_times.txt"))))
        freq = list(csv.DictReader(io.TextIOWrapper(z.open("frequencies.txt"))))
    assert [r["agency_id"] for r in routes] == ["TRAM"] and [f["trip_id"] for f in freq] == ["tram-1"]
    assert [(r["stop_id"], r["arrival_time"]) for r in times] == [("a", "07:00:00"), ("b", "07:05:00"), ("c", "07:10:00")]
