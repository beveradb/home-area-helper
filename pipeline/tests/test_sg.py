"""The Singapore adapter. No network and no GDAL: every source is stubbed (CI has none)."""

import csv
import gzip
import io
import json
from collections import defaultdict
import zipfile
from pathlib import Path

import pytest

from hah import datagov_sg
from hah.regions import sg, sg_onemap, sg_transit
from hah.roads.profiles import parse_maxspeed
from hah.sources import ManualDownloadRequired, Source
from hah.zones import sg as zones_sg
from hah.zones.index import INCOME_LEVELS


@pytest.fixture
def cache(tmp_path, monkeypatch):
    c = tmp_path / "cache"
    monkeypatch.setenv("HAH_CACHE", str(c))
    sg.address_rows.cache_clear()
    sg.planning_area_of.cache_clear()
    sg.register_records.cache_clear()
    yield c
    sg.address_rows.cache_clear()
    sg.planning_area_of.cache_clear()
    sg.register_records.cache_clear()


def put(cache: Path, key: str, text: str | bytes) -> Path:
    p = cache / key
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(text if isinstance(text, bytes) else text.encode())
    return p


# ---- the region ---------------------------------------------------------------------------------
def test_region_config():
    r = sg.REGION
    assert r["id"] == "sg" and r["name"] == "Singapore" and r["units"] == "metric"
    inside = {"Raffles Place": (103.8514, 1.2840), "Tampines": (103.945, 1.353), "Jurong East": (103.742, 1.333),
              "Changi Village": (103.988, 1.389), "Woodlands": (103.786, 1.437), "Sentosa": (103.83, 1.25),
              "Pulau Ubin": (103.96, 1.41), "Tuas": (103.64, 1.32), "Pulau Tekong": (104.05, 1.40)}
    for name, (lon, lat) in inside.items():
        assert sg.COUNTRY.within(lon, lat), name
    # Johor Bahru, across the strait, is not
    assert not sg.COUNTRY.within(103.7636, 1.4655)
    c = sg.COUNTRY
    assert (c.profile, c.locale, c.timezone, c.holidays, c.language) == ("sg", "en-GB", "Asia/Singapore", "SG", "sg")
    assert c.admin_levels == (2, 6, 7) and c.show_level == 6 and c.home == "Singapore"
    assert c.postcode.pattern == r"\d{6}" and c.postcode.shard == 2 and c.postcode.label == "Postal code"
    assert "Singapore" in c.country_names and c.mode_labels == {"train": "MRT & LRT"}
    assert c.listings["source"] == "ninetynine" and c.listings["channels"] == ["rent", "buy"]


def test_module_exposes_the_build_steps_and_loads_by_its_id():
    import importlib

    mod = importlib.import_module("hah.regions.sg")
    assert mod.REGION["id"] == "sg"
    for step in ("build_zones", "build_roads", "build_walkability", "build_geocode", "build_basemap", "build_transit", "build_manifest"):
        assert callable(getattr(mod, step))


def test_home_links_are_99co_circles_round_the_area():
    from_template = [h["url"] for h in sg.HOME_LINKS]
    assert [h["shape"] for h in sg.HOME_LINKS] == ["circle", "circle"]
    assert from_template[0].startswith("https://www.99.co/singapore/rent?") and from_template[1].startswith("https://www.99.co/singapore/sale?")
    for u in from_template:
        assert "query_coords={lat}%2C{lon}" in u and "query_type=user_location" in u and "radius_max={km:1,2,3,4}000" in u


def test_attribution_credits_every_source():
    text = " ".join(a["text"] for a in sg.ATTRIBUTION)
    for name in ("OpenStreetMap", "General Household Survey 2025", "Master Plan 2019", "OneMap", "Housing & Development Board",
                 "GeoNames", "busrouter.sg", "RushOwl", "LTA DataMall", "part December 2026"):
        assert name in text, name


def test_singapore_speed_limits():
    from hah.roads.profiles import DRIVE_DEFAULTS_KMH

    d = DRIVE_DEFAULTS_KMH["sg"]
    assert (d["motorway"], d["trunk"], d["residential"]) == (90, 70, 40)
    assert parse_maxspeed("50", "primary", "sg") == 50 and parse_maxspeed("SG:urban", "primary", "sg") == 50


# ---- data.gov.sg -----------------------------------------------------------------------------------
class FakeResponse:
    def __init__(self, status, body):
        self.status_code, self._body = status, body
        self.ok = 200 <= status < 300

    def json(self):
        return self._body


class FakeSession:
    def __init__(self, *answers):
        self.answers = list(answers)
        self.asked = []

    def get(self, url, **kw):
        self.asked.append(url)
        return self.answers.pop(0)


def test_data_gov_sg_asks_again_while_rate_limited_and_takes_201(monkeypatch):
    monkeypatch.setattr(datagov_sg.time, "sleep", lambda s: None)
    src = datagov_sg.dataset("d_x", "sg/x.csv", "x")
    s = FakeSession(FakeResponse(429, {"code": 24, "errorMsg": "TOO_MANY_REQUESTS"}),
                    FakeResponse(201, {"code": 0, "data": {"status": "DOWNLOAD_SUCCESS", "url": "https://s3.example/x.csv?sig"}}))
    assert datagov_sg.signed_url(src, session=s) == "https://s3.example/x.csv?sig"
    assert s.asked == [datagov_sg.POLL.format(id="d_x")] * 2
    with pytest.raises(RuntimeError):
        datagov_sg.signed_url(src, tries=1, session=FakeSession(FakeResponse(404, {})))


def test_data_gov_sg_cached_file_is_not_asked_for(cache):
    put(cache, "sg/x.csv", "a,b\n")
    assert datagov_sg.fetch_dataset(datagov_sg.dataset("d_x", "sg/x.csv", "x")).read_text() == "a,b\n"


# ---- the measure ----------------------------------------------------------------------------------
DWELLING = """Number,Total,HDBDwellings_Total,HDBDwellings_HDB1_and2_RoomFlats1,HDBDwellings_HDB3_RoomFlats,HDBDwellings_HDB4_RoomFlats,HDBDwellings_HDB5_RoomandExecutiveFlats,CondominiumandOtherApartments,LandedProperties,Others
Total,4204520,3189020,200750,550050,1358580,1079640,730890,246160,38450
Ang Mo Kio - Total,158720,126520,11120,52320,41690,21390,14500,15770,1930
Ang Mo Kio Town Centre,4840,2700,-,360,580,1760,2110,-,30
Cheng San,28000,26000,4000,12000,6000,4000,2000,-,-
Seletar Hills,9000,-,-,-,-,-,1000,8000,-
Airport Road,200,-,-,-,-,-,200,-,-
"""


def test_dwelling_score_is_the_residents_mean_rung(monkeypatch):
    monkeypatch.setattr(zones_sg, "MIN_SUBZONES", 1)
    sub, area, residents = zones_sg.read_dwelling(csv.DictReader(io.StringIO(DWELLING)))
    # 360 at 2, 580 at 3, 1,760 at 4, 2,110 at 5 (the 30 "Others" left out)
    assert sub["Ang Mo Kio Town Centre"] == pytest.approx((360 * 2 + 580 * 3 + 1760 * 4 + 2110 * 5) / 4810)
    assert sub["Seletar Hills"] > sub["Ang Mo Kio Town Centre"] > sub["Cheng San"]
    assert "Ang Mo Kio" in area and "Total" not in sub and residents["Airport Road"] == 200
    # under 500 residents: no score
    assert set(zones_sg.scores(sub, residents)) == {"Ang Mo Kio Town Centre", "Cheng San", "Seletar Hills"}


def test_too_few_subzones_fail():
    with pytest.raises(RuntimeError):
        zones_sg.read_dwelling(csv.DictReader(io.StringIO(DWELLING)))  # 4 subzones, not 200


def test_validation_against_planning_area_income_and_degrees():
    area = {"Bukit Timah": 5.2, "Jurong West": 2.9, "Bishan": 3.6}
    income = ("Number,Total,NoEmployedPerson,15_000_17_499,17_500_19_999,20_000_24_999,25_000_29_999,30_000_34_999,35_000andOver\n"
              "Bukit Timah,100,10,5,5,10,10,10,20\nJurong West,100,10,2,1,1,0,0,1\nBishan,100,10,5,3,3,2,2,3\nOthers,5,0,0,0,0,0,0,0\n")
    qual = "Number,Total,University\nBukit Timah,100,60\nJurong West,100,20\nBishan,100,40\n"
    got = zones_sg.validate(area, csv.DictReader(io.StringIO(income)), csv.DictReader(io.StringIO(qual)))
    assert got["income_15k"] == (pytest.approx(1.0), 3) and got["university"] == (pytest.approx(1.0), 3)


def test_meta_words():
    m = zones_sg.meta(217)
    ind = m["indicators"][0]
    assert ind["id"] == "overall" and ind["label"] == "Type of home" and ind["featured"]
    assert ind["words"]["levels"] == INCOME_LEVELS and "caution" not in ind["words"]
    help_ = ind["words"]["help"]
    assert "General Household Survey 2025" in help_ and "not an official index" in help_ and "income" in help_
    for word in ("ethnic", "race", "age", "sex"):
        assert f" {word} " not in help_.lower()
    assert m["nations"] == {"sg": {"name": "Singapore", "zones": 217}}


def test_boundaries_named_as_the_tables_write_them(tmp_path):
    p = tmp_path / "b.geojson"
    sq = {"type": "Polygon", "coordinates": [[[103.8, 1.3], [103.81, 1.3], [103.81, 1.31], [103.8, 1.3]]]}
    p.write_text(json.dumps({"features": [
        {"properties": {"SUBZONE_N": "ANG MO KIO TOWN CENTRE", "SUBZONE_C": "AMSZ01"}, "geometry": sq},
        {"properties": {"SUBZONE_N": "CHANGI BAY", "SUBZONE_C": "CHSZ03"}, "geometry": sq}]}))
    feats = list(zones_sg.boundaries(p, {"ANG MO KIO TOWN CENTRE": "Ang Mo Kio Town Centre"}))
    assert [f["properties"] for f in feats] == [{"SUBZONE_C": "AMSZ01", "name": "Ang Mo Kio Town Centre"},
                                                 {"SUBZONE_C": "CHSZ03", "name": "Changi Bay"}]
    assert zones_sg.codes_by_name(p) == {"ANG MO KIO TOWN CENTRE": "AMSZ01", "CHANGI BAY": "CHSZ03"}


# ---- addresses, postal codes, names -----------------------------------------------------------------
SUBZONES = {"features": [
    {"properties": {"SUBZONE_N": "A", "SUBZONE_C": "AM01", "PLN_AREA_N": "ANG MO KIO"},
     "geometry": {"type": "Polygon", "coordinates": [[[103.83, 1.36], [103.86, 1.36], [103.86, 1.39], [103.83, 1.39], [103.83, 1.36]]]}},
    {"properties": {"SUBZONE_N": "B", "SUBZONE_C": "CL01", "PLN_AREA_N": "CLEMENTI"},
     "geometry": {"type": "Polygon", "coordinates": [[[103.75, 1.30], [103.78, 1.30], [103.78, 1.33], [103.75, 1.33], [103.75, 1.30]]]}},
]}


def onemap(n_amk: int = 3) -> list[dict]:
    rows = [{"BLK_NO": str(100 + i), "ROAD_NAME": "ANG MO KIO AVENUE 6", "POSTAL": f"560{100 + i}", "BUILDING": "NIL",
             "LATITUDE": "1.37", "LONGITUDE": "103.845"} for i in range(n_amk)]
    rows += [
        {"BLK_NO": "1", "ROAD_NAME": "SOMMERVILLE ROAD", "POSTAL": "358000", "BUILDING": "THE CONDO", "LATITUDE": "1.371", "LONGITUDE": "103.846"},
        {"BLK_NO": "2", "ROAD_NAME": "SOMMERVILLE ROAD", "POSTAL": "358001", "BUILDING": "THE CONDO", "LATITUDE": "1.372", "LONGITUDE": "103.847"},
        {"BLK_NO": "3", "ROAD_NAME": "SOMMERVILLE ROAD", "POSTAL": "358002", "BUILDING": "THE CONDO", "LATITUDE": "1.373", "LONGITUDE": "103.848"},
        {"BLK_NO": "450", "ROAD_NAME": "CLEMENTI AVENUE 3", "POSTAL": "120450", "BUILDING": "CLEMENTI MALL", "LATITUDE": "1.315", "LONGITUDE": "103.765"},
        {"BLK_NO": "9", "ROAD_NAME": "ANG MO KIO AVENUE 6", "POSTAL": "560009", "BUILDING": "HDB-ANG MO KIO", "LATITUDE": "1.37", "LONGITUDE": "103.845"},
        {"BLK_NO": "NIL", "ROAD_NAME": "NIL", "POSTAL": "560999", "BUILDING": "A PARK", "LATITUDE": "1.37", "LONGITUDE": "103.845"},
    ]
    return rows


def hdb(blocks) -> str:
    sq = lambda x, y: {"type": "Polygon", "coordinates": [[[x, y], [x + 0.001, y], [x + 0.001, y + 0.001], [x, y + 0.001], [x, y]]]}  # noqa: E731
    return json.dumps({"features": [{"properties": {"BLK_NO": b, "ST_COD": st, "POSTAL_COD": pc}, "geometry": sq(x, y)}
                                    for b, st, pc, x, y in blocks]})


def harvest_gz(rows) -> bytes:
    """OneMap's answers, one line per postal code asked for, with a fuzzy match (a bus stop) the
    reader must drop."""
    by_code = defaultdict(list)
    for r in rows:
        by_code[r["POSTAL"]].append(r)
    lines = [{"code": c, "found": len(rs), "results": rs + [{"POSTAL": "NIL", "BLK_NO": "", "ROAD_NAME": "X", "BUILDING": f"{c[:5]} (BUS STOP)"}]}
             for c, rs in by_code.items()]
    return gzip.compress("".join(json.dumps(x) + "\n" for x in lines).encode())


def stub_sources(cache, monkeypatch, n_amk=3, blocks=()):
    put(cache, zones_sg.BOUNDARIES.key, json.dumps(SUBZONES))
    put(cache, sg.ONEMAP.key, json.dumps(onemap(n_amk)))
    put(cache, sg_onemap.HARVEST.key, harvest_gz(onemap(n_amk)))
    put(cache, sg.HDB_BUILDINGS.key, hdb(blocks))
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("SG.txt", "SG\t560777\tAng Mo Kio Avenue 6\t\t\t\t\t\t\t1.3701\t103.8452\t\nSG\t999999\tSomewhere\t\t\t\t\t\t\t1.3\t103.8\t\n")
    put(cache, sg.GEONAMES_SG.key, buf.getvalue())


def test_address_rows_from_the_register_and_new_hdb_blocks(cache, monkeypatch):
    # 130,000 addresses is the floor for the real file: lowered here
    stub_sources(cache, monkeypatch, n_amk=3, blocks=[("101", "AMK06", "560101", 103.845, 1.37),
                                                     ("888A", "AMK06", "560888", 103.846, 1.371),  # built since: street by its street code
                                                     ("777", "NEW01", "560777", 103.847, 1.372),  # an unknown code: GeoNames' street
                                                     ("5", "NONE", "560555", 103.848, 1.373)])  # neither: left out
    monkeypatch.setattr(sg, "MIN_REGISTER_ROWS", 1)
    rows = sg.address_rows()
    got = {(r["NUMBER"], r["STREET"], r["CITY"], r["POSTCODE"]) for r in rows}
    assert ("100", "Ang Mo Kio Avenue 6", "Ang Mo Kio", "560100") in got
    assert ("450", "Clementi Avenue 3", "Clementi", "120450") in got
    assert ("888A", "Ang Mo Kio Avenue 6", "Ang Mo Kio", "560888") in got
    assert ("777", "Ang Mo Kio Avenue 6", "Ang Mo Kio", "560777") in got
    assert not any(r["NUMBER"] in ("5", "NIL") for r in rows)
    assert sg.ADDRESS_POINTS.hold_out == {"PLANNING_AREA": frozenset({"CLEMENTI", "SERANGOON"})}


def test_too_few_addresses_fail(cache, monkeypatch):
    stub_sources(cache, monkeypatch)
    with pytest.raises(RuntimeError):
        sg.address_rows()


def test_postal_codes_from_the_register_hdb_and_geonames(cache, monkeypatch):
    monkeypatch.setattr(sg, "MIN_REGISTER_ROWS", 1)
    stub_sources(cache, monkeypatch, blocks=[("888A", "AMK06", "560888", 103.846, 1.371), ("100", "AMK06", "560100", 103.845, 1.37)])
    codes = [c for c, _, _ in sg.postcode_rows()]
    assert codes.count("560100") == 1 and "560888" in codes and "560777" in codes and "560999" in codes
    assert "999999" in codes  # GeoNames' own (inside the box)


def test_named_rows_estates_and_buildings(cache, monkeypatch):
    stub_sources(cache, monkeypatch)
    monkeypatch.setattr(sg, "MIN_REGISTER_ROWS", 1)
    named = {(r[0], r[1]): r for r in sg.named_rows()}
    assert ("The Condo", "Estate") in named  # three buildings: once, at their middle
    assert named[("The Condo", "Estate")][2:4] == [103.847, 1.372]
    # Clementi is held out (its streets would give its addresses away); "HDB-…" is no one's name
    assert not any(k[0] in ("Clementi Mall", "Hdb-Ang Mo Kio") for k in named)


# ---- timetables ------------------------------------------------------------------------------------
def test_first_and_last_bus_after_midnight_too():
    assert sg_transit.window({"WD_FirstBus": "0500", "WD_LastBus": "2300"}) == (5 * 3600, 23 * 3600)
    assert sg_transit.window({"WD_FirstBus": "2330", "WD_LastBus": "0200"}) == (23 * 3600 + 1800, 26 * 3600)
    assert sg_transit.window({"WD_FirstBus": "-", "WD_LastBus": "-"}) is None  # no weekday service


def test_datamall_frequencies_in_minutes_and_bands():
    assert [sg_transit.minutes(x) for x in ("08-12", "10", "8 - 13", "-", "", "00-00", None)] == [10, 10, 10.5, None, None, None, None]
    bands = sg_transit.datamall_bands([
        {"ServiceNo": "10", "Direction": 1, "AM_Peak_Freq": "06-09", "AM_Offpeak_Freq": "09-12", "PM_Peak_Freq": "08-11", "PM_Offpeak_Freq": "12-15"},
        {"ServiceNo": "10e", "Direction": 1, "AM_Peak_Freq": "15-20", "AM_Offpeak_Freq": "-", "PM_Peak_Freq": "-", "PM_Offpeak_Freq": "-"},
        {"ServiceNo": "NR1", "Direction": 1, "AM_Peak_Freq": "-", "AM_Offpeak_Freq": "-", "PM_Peak_Freq": "-", "PM_Offpeak_Freq": "-"},
    ])
    h = 3600
    assert bands[("10", 1)] == [(0, 6 * h + 1800, 630), (6 * h + 1800, 8 * h + 1800, 450), (8 * h + 1800, 17 * h, 630),
                                (17 * h, 19 * h, 570), (19 * h, 30 * h, 810)]
    assert bands[("10e", 1)] == [(6 * h + 1800, 8 * h + 1800, 1050)]  # peak only
    assert ("NR1", 1) not in bands


def test_headway_bands_clipped_to_the_service():
    assert sg_transit.clip_bands([(5 * 3600, 7 * 3600, 600), (7 * 3600, 9 * 3600, 300), (20 * 3600, 24 * 3600, 900)], 6 * 3600, 22 * 3600) == [
        (6 * 3600, 7 * 3600, 600), (7 * 3600, 9 * 3600, 300), (20 * 3600, 22 * 3600 + 1, 900)]


def route_rows(svc, direction, stops, km, first="0600", last="2300"):
    return [{"ServiceNo": svc, "Direction": direction, "StopSequence": i + 1, "BusStopCode": c, "Distance": d,
             "WD_FirstBus": first, "WD_LastBus": last} for i, (c, d) in enumerate(zip(stops, km))]


BUS_STOPS = {"A": [103.80, 1.30, "A"], "B": [103.81, 1.30, "B"], "C": [103.81, 1.3005, "C"]}


def test_bus_trips_time_road_distances_and_take_datamall_then_2021_headways():
    rows = (route_rows("10", 2, ["C", "B", "A"], [0, 0.1, 1.6]) + route_rows("10", 1, ["A", "B", "C"], [0, 1.5, 1.55])
            + route_rows("99", 1, ["A", "C"], [0, 2.0], "0700", "0900") + route_rows("7", 1, ["A", "B"], [0, 1], "-", "-")
            + route_rows("5", 1, ["A", "Z"], [0, 1]))  # an unknown stop: one stop left, no trip
    services = [{"ServiceNo": "10", "Direction": 1, "AM_Peak_Freq": "06-08", "AM_Offpeak_Freq": "10", "PM_Peak_Freq": "08", "PM_Offpeak_Freq": "12-15"}]
    old = {"bands": {"10:WD:1": [(5 * 3600, 23 * 3600, 540)]}}
    routes, trips, freqs, counts = sg_transit.bus_trips(BUS_STOPS, {"10": "A ⇄ C"}, rows, services, old)
    assert [r["route_id"] for r in routes] == ["bus-10", "bus-99"] and routes[0]["route_long_name"] == "A ⇄ C"
    times = dict(((t["trip_id"], s), x) for t, ts in trips for s, x in ts)
    # 1.5 km along the road at 16 km/h; 50 m is the 30 s floor
    assert times[("bus-10-0", "B")] == round(1.5 * 3600 / sg_transit.BUS_KMH) and times[("bus-10-0", "C")] - times[("bus-10-0", "B")] == 30
    assert times[("bus-10-1", "A")] == 30 + round(1.5 * 3600 / sg_transit.BUS_KMH)
    f = {(x["trip_id"], x["start_time"]): x["headway_secs"] for x in freqs}
    assert f[("bus-10-0", "06:00:00")] == "600" and f[("bus-10-0", "06:30:00")] == "420"  # DataMall's bands, from the first bus
    assert f[("bus-10-1", "06:00:00")] == "540"  # direction 2 is not in BusServices: the 2021 feed's
    assert f[("bus-99-0", "07:00:00")] == str(sg_transit.DEFAULT_BUS_HEADWAY)  # in neither
    assert counts == {"datamall": 1, "2021": 1, "default": 1, "no weekday service": 1}


def test_bus_checks_refuse_too_few_services_or_datamall_headways():
    trip = lambda i: ({"route_id": f"bus-{i}"}, [])  # noqa: E731
    trips = [trip(i) for i in range(sg_transit.MIN_BUS_SERVICES)]
    sg_transit.check_buses(trips, [{}], {"datamall": 0}, False, "x")
    sg_transit.check_buses(trips, [{}], {"datamall": len(trips)}, True, "x")
    with pytest.raises(RuntimeError, match="bus services with trips"):
        sg_transit.check_buses(trips[:10], [{}], {"datamall": 10}, True, "x")
    with pytest.raises(RuntimeError, match="DataMall's headways"):
        sg_transit.check_buses(trips, [{}], {"datamall": 3}, True, "x")


class DMResponse:
    def __init__(self, status, rows=()):
        self.status_code, self.rows = status, list(rows)

    def json(self):
        return {"value": self.rows}


class DMSession:
    def __init__(self, *responses):
        self.responses, self.skips = list(responses), []

    def get(self, url, params, timeout, headers):
        assert headers["AccountKey"] == "k" and url.endswith("/BusRoutes")
        self.skips.append(params["$skip"])
        return self.responses.pop(0)


def test_datamall_pages_by_500_and_says_when_the_key_is_refused():
    s = DMSession(DMResponse(200, [{"n": i} for i in range(500)]), DMResponse(500), DMResponse(200, [{"n": 500}]))
    rows = sg_transit.datamall_rows("BusRoutes", "k", session=s, sleep=lambda x: None)
    assert len(rows) == 501 and s.skips == [0, 500, 500]
    with pytest.raises(sg_transit.DataMallRefused):
        sg_transit.datamall_rows("BusRoutes", "k", session=DMSession(DMResponse(401)), sleep=lambda x: None)


def test_bus_sources_fall_back_to_the_copy_without_a_working_key(cache, monkeypatch):
    put(cache, sg_transit.BUS_ROUTES_COPY.key, json.dumps(route_rows("10", 1, ["A", "B"], [0, 1])))
    monkeypatch.delenv("SINGAPORE_DATAMALL_ACCOUNT_KEY", raising=False)
    rows, services, source = sg_transit.bus_sources()
    assert len(rows) == 2 and services is None and "busrouter" in source
    monkeypatch.setenv("SINGAPORE_DATAMALL_ACCOUNT_KEY", "k")

    def refused(dataset, key, month=None):
        raise sg_transit.DataMallRefused("401")
    cached = sg_transit.datamall_cached
    monkeypatch.setattr(sg_transit, "datamall_cached", refused)
    assert sg_transit.bus_sources()[1] is None
    put(cache, "transit/sg/datamall-BusRoutes-202612.json", json.dumps(route_rows("10", 1, ["A", "B"], [0, 1])))
    put(cache, "transit/sg/datamall-BusServices-202612.json", json.dumps([{"ServiceNo": "10", "Direction": 1}]))
    monkeypatch.setattr(sg_transit, "datamall_cached", lambda dataset, key: cached(dataset, key, "202612"))
    rows, services, source = sg_transit.bus_sources()  # read once a month, from the cache after that
    assert services == [{"ServiceNo": "10", "Direction": 1}] and source == "LTA DataMall"


def test_rail_from_osm_relations_with_2021_headways():
    rels = [
        {"id": 1, "ref": "TEL", "name": "MRT Thomson–East Coast Line (Woodlands North → Bayshore)", "route": "subway",
         "stops": [(11, "Woodlands North", 103.785, 1.448), (12, "Woodlands", 103.786, 1.437), (13, "Woodlands South", 103.794, 1.427)]},
        {"id": 2, "ref": "CCL", "name": "MRT Circle Line (Clockwise Loop ↻)", "route": "subway", "stops": [(21, "A", 103.8, 1.3), (22, "B", 103.81, 1.3)]},
        {"id": 3, "ref": "CCL", "name": "MRT Circle Line (Dhoby Ghaut → Prince Edward Road)", "route": "subway", "stops": [(21, "A", 103.8, 1.3), (22, "B", 103.81, 1.3)]},
        {"id": 4, "ref": "SKLRT", "name": "LRT Sengkang Line (East Loop ↻)", "route": "light_rail", "stops": [(31, "X", 103.89, 1.39), (32, "Y", 103.9, 1.39)]},
        {"id": 5, "ref": "Sentosa Express", "name": "Sentosa Express", "route": "monorail", "stops": [(41, "VivoCity", 103.82, 1.264), (42, "Beach", 103.82, 1.25)]},
    ]
    old = {"bands": {"TE.0": [(5 * 3600, 24 * 3600, 270)], "SE.0": [(5 * 3600, 24 * 3600, 420)]}}
    routes, trips, freqs, stops = sg_transit.rail_trips(rels, old)
    assert [r["route_id"] for r in routes] == ["rail-1", "rail-3", "rail-4", "rail-5"]  # the loop is left out
    assert [r["route_type"] for r in routes] == ["1", "1", "1", "12"]
    f = {x["trip_id"]: x["headway_secs"] for x in freqs}
    assert f["rail-1"] == "270" and f["rail-4"] == "420" and f["rail-5"] == str(sg_transit.DEFAULT_RAIL_HEADWAY)
    te = dict(trips[0][1])
    assert te["osm12"] == round(sg_transit.RAIL_S + sg_transit.RAIL_S_PER_M * sg_transit.metres((103.785, 1.448), (103.786, 1.437)))
    assert stops["osm11"][2] == "Woodlands North"


def test_line_keys():
    rel = lambda ref, name, stops=("A", "B", "C", "D", "E"): {"ref": ref, "name": name, "stops": [(0, s, 0, 0) for s in stops]}  # noqa: E731
    assert sg_transit.line_key(rel("EWL", "x")) == "EW.0"
    assert sg_transit.line_key(rel("EWL", "x", ("Tanah Merah", "Expo", "Changi Airport"))) == "CG.0"
    assert sg_transit.line_key(rel("PGLRT", "LRT Punggol Line (West Loop ↺)")) == "PW.0"
    assert sg_transit.line_key(rel("NEL", "x")) == "NE.0" and sg_transit.line_key(rel("JRL", "x")) is None


def test_the_network_feed_is_written_and_read_by_the_transit_step(tmp_path):
    from hah.transit import feed_dates

    dest = tmp_path / "net.zip"
    trip = {"route_id": "bus-10", "service_id": "WD", "trip_id": "bus-10-0", "direction_id": "0"}
    sg_transit.write_feed(dest, {"A": (103.8, 1.3, "A"), "B": (103.81, 1.3, "B")},
                          [{"route_id": "bus-10", "agency_id": "SG", "route_short_name": "10", "route_long_name": "", "route_type": "3"}],
                          [(trip, [("A", 0), ("B", 300)])], [{"trip_id": "bus-10-0", "start_time": "06:00:00", "end_time": "23:00:00", "headway_secs": "600"}], {})
    with zipfile.ZipFile(dest) as z:
        assert set(z.namelist()) >= {"agency.txt", "calendar.txt", "routes.txt", "trips.txt", "stops.txt", "stop_times.txt", "frequencies.txt"}
        assert "Asia/Singapore" in z.read("agency.txt").decode()
    first, last = feed_dates(dest)
    assert str(first) == "2026-01-01" and str(last) == "2027-12-31"


def test_a_built_network_is_not_made_again(tmp_path):
    dest = tmp_path / "net.zip"
    dest.write_bytes(b"PK")
    assert sg_transit.build_network(tmp_path / "missing.pbf", dest) == dest
    assert isinstance(sg_transit.NETWORK, Source) and sg_transit.NETWORK.key.startswith("transit/sg/sg-network-v")


def test_a_bus_network_with_no_trips_is_refused(tmp_path, monkeypatch):
    # services with stop lists but no first/last times (a changed file): no buses, so no feed
    stub = tmp_path / "stub.json"
    stub.write_text("{}", encoding="utf-8")
    monkeypatch.setattr(sg_transit, "read_2021", lambda path: {})
    monkeypatch.setattr(sg_transit, "fetch", lambda src: stub)
    monkeypatch.setattr(sg_transit, "bus_sources", lambda: ([], None, "x"))
    routes = [{"route_id": f"bus-{i}"} for i in range(600)]
    monkeypatch.setattr(sg_transit, "bus_trips", lambda *a: (routes, [], [], {"datamall": 0}))
    with pytest.raises(RuntimeError, match="bus services with trips"):
        sg_transit.build_network(tmp_path / "missing.pbf", tmp_path / "feed.zip")


# ---- OneMap's register by postal code ---------------------------------------------------------------
class OMResponse:
    def __init__(self, status, body=None):
        self.status_code, self.body, self.ok = status, body or {}, status == 200

    def json(self):
        return self.body

    def raise_for_status(self):
        if not self.ok:
            raise RuntimeError(self.status_code)


class OMSession:
    def __init__(self, *responses):
        self.responses, self.asked, self.tokens = list(responses), [], []

    def get(self, url, params, timeout, headers):
        self.asked.append((params["searchVal"], params["pageNum"]))
        self.tokens.append(headers["Authorization"])
        return self.responses.pop(0)

    def post(self, url, json, timeout, headers):
        assert json == {"email": "a@b", "password": "pw"}
        return OMResponse(200, {"access_token": "new", "expiry_timestamp": "1"})


def om_client(session, **kw):
    clock = iter(range(0, 10_000, 1))
    return sg_onemap.Client("old", session=session, sleep=lambda s: None, clock=lambda: next(clock), **kw)


def test_onemap_reads_every_page_and_asks_for_a_new_token_when_refused():
    page = lambda n, pages, code="560123": OMResponse(200, {"found": 11, "totalNumPages": pages, "results": [{"POSTAL": code, "BLK_NO": str(n)}]})  # noqa: E731
    s = OMSession(OMResponse(401), page(1, 2), OMResponse(429), page(2, 2))
    rec = om_client(s, email="a@b", password="pw").code("560123")
    assert [r["BLK_NO"] for r in rec["results"]] == ["1", "2"] and rec["code"] == "560123"
    assert s.asked == [("560123", 1), ("560123", 1), ("560123", 2), ("560123", 2)] and s.tokens == ["old", "new", "new", "new"]
    with pytest.raises(PermissionError, match="SINGAPORE_ONEMAP_EMAIL"):
        om_client(OMSession(OMResponse(401))).code("560123")  # no login to ask with


def test_onemap_harvest_carries_on_where_it_stopped(tmp_path):
    partial = tmp_path / "h.jsonl"
    partial.write_text(json.dumps({"code": "560100", "results": []}) + "\n" + '{"code": "5601', encoding="utf-8")  # cut short
    s = OMSession(*[OMResponse(200, {"found": 0, "totalNumPages": 0, "results": []}) for _ in range(3)])
    assert sg_onemap.harvest(["560100", "560101", "560102", "bad", "12345"], partial, om_client(s)) == 2
    assert [a for a, _ in s.asked] == ["560101", "560102"]
    assert sg_onemap.done_codes(partial) == {"560100", "560101", "560102"}
    dest = sg_onemap.finish(partial, tmp_path / "h.jsonl.gz")
    assert gzip.decompress(dest.read_bytes()).decode().count("\n") == 4  # the cut line stays; the reader skips it


def test_onemap_harvest_rows_keep_only_the_code_asked_for_once(tmp_path):
    rows = onemap(2)
    p = tmp_path / "h.jsonl.gz"
    p.write_bytes(harvest_gz(rows + rows[:1]))  # a building twice in one answer
    got = list(sg_onemap.records(p))
    assert len(got) == len(rows) and all(r["POSTAL"] != "NIL" for r in got)


def test_without_the_harvest_the_build_says_how_to_make_it(cache):
    with pytest.raises(ManualDownloadRequired, match="sg_onemap harvest"):
        sg.register_records()


# ---- DataMall's own train GTFS ------------------------------------------------------------------------
class LinkSession:
    def __init__(self, status, body=None):
        self.status, self.body = status, body or {}

    def get(self, url, params, timeout, headers):
        assert url.endswith("/GTFSScheduleTrain") and headers["AccountKey"] == "k"
        return type("R", (), {"status_code": self.status, "json": lambda _s: self.body})()


def test_datamall_train_link_and_refusal():
    link = "https://dmprod-datasets.s3.example/train-gtfs-schedule/gtfs_schedule.zip?X-Amz=1"
    assert sg_transit.datamall_link("GTFSScheduleTrain", "k", session=LinkSession(200, {"value": [{"Link": link}]})) == link
    assert sg_transit.datamall_link("GTFSScheduleTrain", "k", session=LinkSession(200, {"value": {"Link": link}})) == link
    # LTA's real answer (2026-12-14): a list with "timestamp" and a lowercase "link"
    real = {"value": [{"timestamp": "2026-12-14T10:52:25+08:00", "link": link}]}
    assert sg_transit.datamall_link("GTFSScheduleTrain", "k", session=LinkSession(200, real)) == link
    with pytest.raises(sg_transit.DataMallRefused):
        sg_transit.datamall_link("GTFSScheduleTrain", "k", session=LinkSession(401))
    with pytest.raises(RuntimeError, match="no Link"):
        sg_transit.datamall_link("GTFSScheduleTrain", "k", session=LinkSession(200, {"value": []}))


def train_zip(n: int) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("stops.txt", "stop_id\n")
        z.writestr("trips.txt", "trip_id\n")
        z.writestr("stop_times.txt", "trip_id,stop_id\n" + "t,s\n" * n)
    return buf.getvalue()


def test_train_gtfs_is_checked_and_read_from_the_cache(cache, monkeypatch, tmp_path):
    monkeypatch.setattr(sg_transit.time, "strftime", lambda fmt: "202612")
    assert sg_transit.train_feed(key="") is None  # no key: OSM's rail
    refused = lambda *a, **k: (_ for _ in ()).throw(sg_transit.DataMallRefused("401"))  # noqa: E731
    monkeypatch.setattr(sg_transit, "datamall_link", refused)
    assert sg_transit.train_feed(key="k") is None  # the SDK key: OSM's rail
    bad = tmp_path / "bad.zip"
    bad.write_bytes(train_zip(3))
    with pytest.raises(RuntimeError, match="only 3 stop times"):
        sg_transit.check_train_gtfs(bad)
    put(cache, "transit/sg/datamall-GTFSScheduleTrain-202612.zip", train_zip(sg_transit.MIN_TRAIN_STOP_TIMES))
    src = sg_transit.train_feed(key="")  # cached this month: no call
    assert src.key == "transit/sg/datamall-GTFSScheduleTrain-202612.zip"
    sg_transit.check_train_gtfs(cache / src.key)


def test_feeds_take_datamall_trains_when_there_are_some(monkeypatch):
    made = []
    monkeypatch.setattr(sg.COUNTRY, "osm_pbf", lambda: Path("x.pbf"))
    monkeypatch.setattr(sg_transit, "build_network", lambda pbf, rail=True: made.append(rail))
    monkeypatch.setattr(sg_transit, "train_feed", lambda: None)
    assert [f.id for f in sg.feeds()] == ["sg-network"] and made == [True]
    monkeypatch.setattr(sg_transit, "train_feed", lambda: sg_transit.train_source("202612"))
    fs = sg.feeds()
    assert [f.id for f in fs] == ["sg-network", "sg-train"] and made == [True, False]
    assert fs[0].source.key == sg_transit.NETWORK_BUSES.key


def test_register_is_onemaps_current_answers_then_the_2020_copy(cache, monkeypatch):
    stub_sources(cache, monkeypatch)
    old = onemap(3)  # 560100-560102 and the others, as in 2020
    now = [dict(old[0], BLK_NO="100A")]  # 560100 asked: renumbered since
    lines = [{"code": "560100", "results": now}, {"code": "560101", "results": []},  # 560101 asked: gone
             {"code": "570001", "results": [{"POSTAL": "570001", "BLK_NO": "1", "ROAD_NAME": "NEW ROAD", "BUILDING": "NIL",
                                             "LATITUDE": "1.37", "LONGITUDE": "103.845"}]}]  # new since 2020
    put(cache, sg_onemap.HARVEST.key, gzip.compress("".join(json.dumps(x) + "\n" for x in lines).encode()))
    got = {(r["POSTAL"], r["BLK_NO"]) for r in sg.register_records()}
    assert ("560100", "100A") in got and ("560100", "100") not in got
    assert not any(c == "560101" for c, _ in got)
    assert ("570001", "1") in got and ("560102", "102") in got  # not asked: the 2020 copy's
