import pytest

from fakes import T0, Blocked, FakeAdapter, FakeClock, SourceError, box, make_deps
from hah_listings.geo import BadPolygon
from hah_listings.limits import QuotaExceeded
from hah_listings.models import Filters, Listing, SearchRequest, Units
from hah_listings.service import Unavailable, UnknownRegion, lookup, matches

ONE = box(-79.95, 32.75, -79.90, 32.80)  # exactly one cell
TWO_WEST = box(-80.00, 32.75, -79.90, 32.80)  # that cell and its western neighbour
TWO_EAST = box(-79.95, 32.75, -79.85, 32.80)  # that cell and its eastern neighbour
NINE = box(-80.00, 32.70, -79.85, 32.85)  # 3 x 3 cells


def req(polygon=ONE, channel="buy", **filters):
    return SearchRequest(region="us-sc", channel=channel, polygon=polygon, filters=Filters(**filters))


async def run(deps, request=None, session="s1", ip="1.1.1.1"):
    return await lookup(request or req(), session, ip, deps)


async def test_single_cell_response_shape():
    deps = make_deps()
    r = await run(deps)
    assert (r.source, r.cached, r.partial, r.truncated) == ("redfin", False, False, False)
    assert r.fetchedAt == "2027-01-15T08:00:00Z"
    assert r.attribution.model_dump() == {"text": "Listings via Redfin", "url": "https://www.redfin.com"}
    assert [h.id for h in r.listings] == ["redfin:-79.925,32.775"]
    again = await run(deps)
    assert again.cached is True and again.listings == r.listings
    assert len(deps.adapters["redfin"].calls) == 1


async def test_overlapping_views_fetch_shared_cells_once():
    deps = make_deps()
    redfin = deps.adapters["redfin"]
    await run(deps, req(TWO_WEST))
    await run(deps, req(TWO_EAST))
    cells = redfin.cells_called()
    assert len(cells) == 3 and len(set(cells)) == 3
    assert cells.count((-79.95, 32.75, -79.9, 32.8)) == 1


async def test_partial_then_complete():
    deps = make_deps()
    redfin = deps.adapters["redfin"]
    first = await run(deps, req(NINE))
    assert (len(redfin.calls), first.partial, len(first.listings)) == (4, True, 4)
    assert redfin.calls[0][1] == (-79.95, 32.75, -79.9, 32.8)  # the middle cell comes first
    second = await run(deps, req(NINE))
    assert (len(redfin.calls), second.partial, len(second.listings)) == (8, True, 8)
    third = await run(deps, req(NINE))
    assert (len(redfin.calls), third.partial, len(third.listings)) == (9, False, 9)
    assert third.cached is False
    assert len(set(redfin.cells_called())) == 9  # no cached cell was fetched again
    fourth = await run(deps, req(NINE))
    assert (len(redfin.calls), fourth.cached, fourth.partial) == (9, True, False)


async def test_blocked_falls_through_and_opens_breaker():
    clock = FakeClock()
    redfin, realtor = FakeAdapter("redfin", clock), FakeAdapter("realtor", clock)
    deps = make_deps([redfin, realtor], clock=clock)
    redfin.fail = Blocked("challenge page")
    r = await run(deps)  # no exception reaches the caller
    assert r.source == "realtor" and r.listings[0].source == "realtor"
    assert r.attribution.text == "Listings via Realtor"
    assert deps.limits.breaker_open("redfin")
    assert deps.sent and deps.sent[0][0] == "Source blocked" and "1 h" in deps.sent[0][1]

    fresh_area = iter(range(100))

    async def blocked_again(after_s):
        clock.now += after_s
        before = len(redfin.calls)
        west = round(-81.0 + 0.05 * next(fresh_area), 2)  # an area nothing has cached yet
        await run(deps, req(box(west + 0.01, 33.01, west + 0.04, 33.04)))
        return len(redfin.calls) - before

    assert await blocked_again(3599) == 0  # still open after just under 1 h: redfin is not asked
    assert await blocked_again(2) == 1  # closed again; blocked a second time
    assert await blocked_again(6 * 3600 - 1) == 0  # now open for 6 h
    assert await blocked_again(2) == 1
    assert await blocked_again(24 * 3600 - 1) == 0  # then 24 h
    assert await blocked_again(2) == 1
    assert deps.limits.breaker_remaining("redfin") == 24 * 3600
    clock.now += 24 * 3600 + 1
    redfin.fail = None
    assert await blocked_again(0) == 1  # a success resets the breaker
    redfin.fail = Blocked("again")
    assert await blocked_again(0) == 1
    assert deps.limits.breaker_remaining("redfin") == 3600


async def test_stale_served_when_all_sources_down():
    deps = make_deps()
    redfin, clock = deps.adapters["redfin"], deps.clock
    await run(deps)
    clock.now += 13 * 3600  # past fresh, well inside stale-if-error
    redfin.fail = Blocked("403")
    r = await run(deps)  # this request finds out: the breaker opens, the stale cell is served
    assert len(r.listings) == 1 and r.fetchedAt == "2027-01-15T08:00:00Z" and r.partial is False
    calls = len(redfin.calls)
    r = await run(deps)
    assert len(redfin.calls) == calls  # breaker open: no upstream call at all
    assert r.cached is True and r.fetchedAt == "2027-01-15T08:00:00Z" and len(r.listings) == 1
    clock.now = T0 + 8 * 86400  # older than 7 days: not served any more
    deps.limits.record_block("redfin")
    with pytest.raises(Unavailable):
        await run(deps)


async def test_unavailable_when_nothing():
    deps = make_deps()
    deps.adapters["redfin"].fail = Blocked("429")
    with pytest.raises(Unavailable) as e:
        await run(deps)
    assert e.value.retry_after == 3601
    assert [t for t, _ in deps.sent] == ["Source blocked", "Every source down"]
    with pytest.raises(Unavailable):
        await run(deps)
    assert len(deps.adapters["redfin"].calls) == 1
    assert [t for t, _ in deps.sent].count("Every source down") == 1  # one alert an hour, not one per request


async def test_source_errors_are_retryable_and_leave_the_breaker_closed():
    deps = make_deps()
    redfin = deps.adapters["redfin"]
    redfin.fail = SourceError("timeout")
    with pytest.raises(Unavailable) as e:
        await run(deps)
    assert e.value.retry_after == 60
    assert not deps.limits.breaker_open("redfin")
    redfin.fail = None
    assert len((await run(deps)).listings) == 1


async def test_quota_charged_per_upstream_call_not_for_cache_hits():
    deps = make_deps(session_quota=5)
    await run(deps, req(NINE))  # 4 upstream calls
    assert deps.limits.session_left("s1") == 1
    await run(deps, req(ONE))  # the middle cell is cached
    assert deps.limits.session_left("s1") == 1
    partial = await run(deps, req(NINE))  # one more call allowed, then the quota stops it
    assert deps.limits.session_left("s1") == 0
    assert partial.partial is True and len(partial.listings) == 5
    with pytest.raises(QuotaExceeded):  # nothing cached for this area and nothing left to spend
        await run(deps, req(box(-81.0, 33.0, -80.95, 33.05)))
    assert (await run(deps, req(ONE))).cached is True  # cache hits still work at zero
    assert deps.store.get("ip:1.1.1.1", "2027-01-15") == 5


async def test_budget_spent_skips_source():
    clock = FakeClock()
    redfin, realtor = FakeAdapter("redfin", clock), FakeAdapter("realtor", clock)
    deps = make_deps([redfin, realtor], clock=clock, budget_redfin=5)
    r = await run(deps, req(TWO_WEST))
    assert (len(redfin.calls), len(realtor.calls), r.source) == (2, 0, "redfin")
    r = await run(deps, req(box(-80.5, 33.0, -80.3, 33.05)))  # four new cells
    assert (len(redfin.calls), len(realtor.calls)) == (5, 1)
    assert ("Budget at 80%", "FYI: redfin has used 80% of its request budget.") in deps.sent
    r = await run(deps, req(box(-81.0, 33.0, -80.95, 33.05)))
    assert (len(redfin.calls), len(realtor.calls), r.source) == (5, 2, "realtor")


async def test_deadline_stops_fetching():
    deps = make_deps()
    deps.adapters["redfin"].takes_s = 11  # each call takes 11 s; the deadline is 20 s
    r = await run(deps, req(NINE))
    assert len(deps.adapters["redfin"].calls) == 2 and r.partial is True


async def test_pacing_between_upstream_calls():
    deps = make_deps()
    await run(deps, req(TWO_WEST))
    assert deps.clock.slept == [2.0]


async def test_truncated_when_a_cell_was_capped():
    deps = make_deps()
    deps.adapters["redfin"].capped = True
    assert (await run(deps)).truncated is True
    assert (await run(deps)).truncated is True  # remembered with the cached cell


async def test_filters_applied_after_fetch():
    deps = make_deps()
    redfin = deps.adapters["redfin"]

    def home(i, **kw):
        return Listing(id=f"redfin:{i}", lat=32.775, lon=-79.925 + i * 1e-4, url="https://example.test", source="redfin", **kw)

    redfin.homes = [
        home(1, price=300000, beds=3, type="house"),
        home(2, price=900000, beds=3, type="house"),  # the source ignored the price filter
        home(3, price=350000, beds=1, type="flat"),
        home(4, type="house"),  # unknown price and beds: kept
        home(5, price=320000, beds=4, type="land"),
    ]
    r = await run(deps, req(minPrice=250000, maxPrice=400000, minBeds=2, type="houses"))
    assert [h.id for h in r.listings] == ["redfin:1", "redfin:4"]
    assert redfin.calls[0][2] == Filters(minPrice=250000, maxPrice=400000, minBeds=2, type="houses")  # sent upstream too
    await run(deps, req())  # a different filter set is a different cache entry
    assert len(redfin.calls) == 2


def test_matches_ranges_and_types():
    def home(**kw):
        return Listing(id="x", lat=0, lon=0, url="u", source="s", **kw)

    building = home(price=1500, units=Units(minPrice=1500, maxPrice=4000, minBeds=0, maxBeds=2), type="flat")
    assert matches(building, Filters(minPrice=3000))  # the top of the range reaches the filter
    assert not matches(building, Filters(minPrice=5000))
    assert not matches(building, Filters(maxPrice=1000))
    assert matches(building, Filters(minBeds=2)) and not matches(building, Filters(minBeds=3))
    assert matches(building, Filters(type="flats")) and not matches(building, Filters(type="houses"))
    assert matches(home(type="townhouse"), Filters(type="houses"))
    assert not matches(home(type="house"), Filters(type="flats"))
    assert matches(home(), Filters(type="flats", minPrice=1, maxBeds=1))
    assert matches(home(type="land"), Filters(type="any"))
    assert not matches(home(beds=5), Filters(maxBeds=4))


async def test_fields_lists_present_optionals():
    deps = make_deps()
    redfin = deps.adapters["redfin"]
    base = dict(lat=32.775, lon=-79.925, url="https://example.test", source="redfin")
    redfin.homes = [Listing(id="redfin:1", price=1, **base), Listing(id="redfin:2", beds=2, photo="https://p/x.jpg", **base)]
    r = await run(deps)
    assert r.fields == ["price", "beds", "photo"]
    redfin.homes = []
    empty = await run(deps, req(channel="rent"))
    assert empty.fields == [] and empty.listings == [] and empty.partial is False


async def test_trims_to_the_polygon_with_holes():
    deps = make_deps()
    hole = {"type": "Polygon", "coordinates": [
        [[-79.95, 32.75], [-79.90, 32.75], [-79.90, 32.80], [-79.95, 32.80], [-79.95, 32.75]],
        [[-79.93, 32.77], [-79.92, 32.77], [-79.92, 32.78], [-79.93, 32.78], [-79.93, 32.77]],
    ]}
    r = await run(deps, req(hole))  # the fake's one home sits in the middle of the cell, inside the hole
    assert r.listings == []


async def test_unknown_region_and_region_without_adapters():
    deps = make_deps()
    with pytest.raises(UnknownRegion):
        await lookup(SearchRequest(region="gb", channel="buy", polygon=ONE), "s", "ip", deps)
    with pytest.raises(UnknownRegion):
        await run(make_deps(adapters=[]))
    assert deps.adapters["redfin"].calls == []


async def test_bad_polygon_makes_no_upstream_call():
    deps = make_deps()
    with pytest.raises(BadPolygon):
        await run(deps, req(box(-0.2, 51.4, -0.1, 51.5)))
    assert deps.adapters["redfin"].calls == [] and deps.limits.session_left("s1") == 30


async def test_one_log_line_per_lookup():
    deps = make_deps()
    await run(deps, req(TWO_WEST))
    assert deps.store.log_lines() == [
        "2027-01-15T08:00:00Z ip=1.1.1.1 session=s1 region=us-sc buy| cells=2/2 fetched=2 source=redfin count=2"
    ]


async def test_source_no_longer_configured_still_attributed():
    deps = make_deps()
    await run(deps)
    deps.adapters = {"realtor": FakeAdapter("realtor")}
    r = await run(deps)
    assert (r.source, r.attribution.text, r.cached) == ("redfin", "Listings via redfin", True)
