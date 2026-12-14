"""Alert pools, the system caller and the per-source cap that keeps alerts from starving the map."""

from fakes import FakeAdapter, box, make_deps
from hah_listings.config import ALERT_EXCLUDED, REGIONS, Settings, alert_pools, pool_for
from hah_listings.geo import cells_for, validate_polygon
from hah_listings.limits import day_key
from hah_listings.models import Filters, SearchRequest
from hah_listings.service import Caller, fill_cells, lookup

SIXTEEN = box(-80.00, 32.70, -79.80, 32.90)  # 4 x 4 cells near Charleston


def test_every_pool_stays_within_a_quarter_of_each_budget():
    s = Settings()
    for pool in alert_pools(s).values():
        for source in pool.sources:
            limit, window = s.budget(source)
            assert window == "day" and source not in ALERT_EXCLUDED
            # the admission allowance is sized by the sources asked first; the hard cap covers every source
            assert int(limit * s.alert_share) >= 1


def test_pools_join_regions_that_share_a_source():
    pools = alert_pools(Settings())
    assert pool_for("us-tx", pools).id == "us"
    assert pool_for("ca", pools).id == "us" and pool_for("ca-on", pools).id == "us"
    assert pool_for("nir", pools).id == "ie"  # PropertyPal serves both
    assert pool_for("nl", pools).slots == 3
    assert pool_for("ee", pools).slots == 2
    assert pool_for("gb", pools) is None  # no listings source
    us = pools["us"]
    assert us.slots == 10 and us.cells_per_day == 100  # a quarter of Redfin's 400, not the fallback's
    assert "rentcast" not in us.sources
    assert "portalinmobiliario" not in pools["cl"].sources


def test_every_region_with_a_day_budgeted_source_has_a_pool():
    pools = alert_pools(Settings())
    for rid, region in REGIONS.items():
        if any(n not in ALERT_EXCLUDED for n in region.adapters):
            assert pool_for(rid, pools) is not None, rid


def _system(deps):
    return Caller(system=True, allow=deps.limits.alert_ok)


def _req(polygon=SIXTEEN, **filters):
    return SearchRequest(region="us-sc", channel="buy", polygon=polygon, filters=Filters(**filters))


def _cells(deps, req):
    return cells_for(validate_polygon(req.polygon, REGIONS["us-sc"], deps.settings), deps.settings)


async def test_system_fill_charges_no_visitor_quota_and_fills_every_cell():
    deps = make_deps(session_quota=1, ip_daily_quota=1)
    req = _req()
    cells = _cells(deps, req)
    assert len(cells) == 16
    got = await fill_cells(req, cells, _system(deps), deps)
    assert len(got) == 16  # more than max_upstream_calls (4) a visitor's lookup may make
    assert len(deps.adapters["redfin"].calls) == 16
    day = day_key(deps.clock())
    assert deps.store.get("alerts:redfin", day) == 16
    assert deps.store.get("ip:alerts", day) == 0 and deps.store.get("session:alerts", "-") == 0


async def test_system_fill_stops_at_the_alert_share():
    deps = make_deps(budget_redfin=40)  # a quarter is 10
    req = _req()
    got = await fill_cells(req, _cells(deps, req), _system(deps), deps)
    assert len(got) == 10
    assert deps.store.get("alerts:redfin", day_key(deps.clock())) == 10


async def test_system_fill_leaves_the_reserve_to_visitors():
    deps = make_deps(budget_redfin=400)
    deps.store.incr("budget:redfin", day_key(deps.clock()), 201)  # visitors have used just over half
    req = _req()
    got = await fill_cells(req, _cells(deps, req), _system(deps), deps)
    assert got == {}
    assert deps.adapters["redfin"].calls == []


async def test_system_fill_skips_excluded_sources():
    rent = FakeAdapter("rentcast")
    redfin = FakeAdapter("redfin")
    redfin.fail = __import__("fakes").Blocked("no")
    deps = make_deps(adapters=[redfin, FakeAdapter("realtor"), rent])
    req = _req(polygon=box(-79.95, 32.75, -79.90, 32.80))
    got = await fill_cells(req, _cells(deps, req), _system(deps), deps)
    assert len(got) == 1 and next(iter(got.values())).source == "realtor"
    assert rent.calls == []


async def test_cached_cells_cost_an_alert_nothing():
    deps = make_deps()
    req = _req()
    await lookup(_req(polygon=box(-79.95, 32.75, -79.90, 32.80)), "s1", "1.1.1.1", deps)  # a visitor fetched one cell
    calls_before = len(deps.adapters["redfin"].calls)
    got = await fill_cells(req, _cells(deps, req), _system(deps), deps)
    assert len(got) == 16
    assert len(deps.adapters["redfin"].calls) - calls_before == 15


def test_excluded_sources_are_never_ok_for_alerts():
    deps = make_deps()
    assert deps.limits.alert_ok("redfin")
    assert not deps.limits.alert_ok("portalinmobiliario")
    assert not deps.limits.alert_ok("rentcast")
