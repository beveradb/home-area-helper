import asyncio
import logging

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


async def test_one_log_row_per_lookup_that_called_upstream(caplog):
    deps = make_deps()
    await run(deps, req(TWO_WEST))
    line = "2027-01-15T08:00:00Z ip=1.1.1.1 session=s1 region=us-sc f2:buy| cells=2/2 fetched=2 source=redfin count=2"
    assert deps.store.log_lines() == [line]
    with caplog.at_level(logging.DEBUG, logger="hah_listings"):
        await run(deps, req(TWO_WEST))  # served from the cache: no row, only a debug line
    assert deps.store.log_lines() == [line]
    debug = [r for r in caplog.records if r.levelno == logging.DEBUG and "fetched=0" in r.getMessage()]
    assert len(debug) == 1


async def test_source_no_longer_configured_still_attributed():
    deps = make_deps()
    await run(deps)
    deps.adapters = {"realtor": FakeAdapter("realtor")}
    r = await run(deps)
    assert (r.source, r.attribution.text, r.cached) == ("redfin", "Listings via redfin", True)


# Concurrency


def fresh_cell(i):
    """A one-cell polygon that nothing has cached, different for each i."""
    west = round(-81.0 + 0.05 * i, 2)
    return box(west + 0.01, 33.01, west + 0.04, 33.04)


async def test_concurrent_lookups_fetch_a_shared_cell_once():
    deps = make_deps()
    redfin = deps.adapters["redfin"]
    redfin.delay = 0.01
    a, b = await asyncio.gather(run(deps, req(ONE), session="s1"), run(deps, req(ONE), session="s2"))
    assert len(redfin.calls) == 1
    assert a.listings == b.listings and len(a.listings) == 1
    assert sorted([a.cached, b.cached]) == [False, True]
    # The one that waited paid nothing: one unit of quota and of budget in all.
    assert sorted([deps.limits.session_left("s1"), deps.limits.session_left("s2")]) == [29, 30]
    assert deps.store.get("budget:redfin", "2027-01-15") == 1
    assert deps.inflight == {}

    west, east = await asyncio.gather(run(deps, req(TWO_WEST), session="s3"), run(deps, req(TWO_EAST), session="s4"))
    cells = redfin.cells_called()
    assert len(cells) == 3 and len(set(cells)) == 3  # the shared middle cell was already cached
    assert len(west.listings) == len(east.listings) == 2


async def test_overlapping_concurrent_lookups_call_once_per_shared_cell():
    deps = make_deps()
    redfin = deps.adapters["redfin"]
    redfin.delay = 0.01
    west, east = await asyncio.gather(run(deps, req(TWO_WEST), session="s1"), run(deps, req(TWO_EAST), session="s2"))
    cells = redfin.cells_called()
    assert len(cells) == 3 and len(set(cells)) == 3
    assert len(west.listings) == len(east.listings) == 2
    assert not west.partial and not east.partial


async def test_waiter_tries_for_itself_when_the_first_fetch_fails():
    deps = make_deps()
    redfin = deps.adapters["redfin"]
    redfin.delay = 0.01
    redfin.fail = Blocked("challenge page")
    results = await asyncio.gather(run(deps, session="s1"), run(deps, session="s2"), return_exceptions=True)
    assert all(isinstance(r, Unavailable) and r.retry_after == 3601 for r in results)
    assert len(redfin.calls) == 1  # the second found the breaker open
    assert deps.inflight == {}


async def test_a_block_stops_calls_already_queued_and_counts_once():
    deps = make_deps()
    redfin = deps.adapters["redfin"]
    redfin.delay = 0.01
    redfin.fail = Blocked("challenge page")
    results = await asyncio.gather(
        *(run(deps, req(fresh_cell(i)), session=f"s{i}") for i in range(10)), return_exceptions=True
    )
    assert all(isinstance(r, Unavailable) for r in results)
    assert len(redfin.calls) == 1
    assert deps.store.get_breaker("redfin") == (1, T0 + 3600)  # step 1, not ten steps
    assert deps.clock.slept == []  # the queued calls did not even wait out the pace
    assert [t for t, _ in deps.sent].count("Source blocked") == 1


async def test_budget_is_not_overshot_by_concurrent_lookups():
    deps = make_deps(budget_redfin=1)
    redfin, clock = deps.adapters["redfin"], deps.clock

    async def sleep(seconds):  # like the real one, it lets other tasks run
        await asyncio.sleep(0)
        clock.now += seconds

    deps.limits.sleep = sleep
    deps.limits._next_at["redfin"] = clock.now + 1  # every call has to wait its turn
    results = await asyncio.gather(
        *(run(deps, req(fresh_cell(i)), session=f"s{i}") for i in range(5)), return_exceptions=True
    )
    assert len(redfin.calls) == 1
    assert deps.store.get("budget:redfin", "2027-01-15") == 1
    assert sum(1 for r in results if not isinstance(r, Exception)) == 1
    assert sum(1 for r in results if isinstance(r, Unavailable)) == 4


async def test_lookup_that_cannot_get_its_turn_in_time_returns_what_it_has():
    deps = make_deps(deadline_s=0.05)
    redfin = deps.adapters["redfin"]
    await run(deps, req(ONE))
    lock = deps.limits.lock("redfin")
    await lock.acquire()  # another request is talking to the source and will not finish in time
    try:
        r = await run(deps, req(TWO_WEST))
    finally:
        lock.release()
    assert len(redfin.calls) == 1
    assert (r.partial, r.incomplete, len(r.listings)) == (True, True, 1)
    with pytest.raises(Unavailable) as e:  # nothing cached at all: try again shortly
        await lock.acquire()
        try:
            await run(deps, req(fresh_cell(1)))
        finally:
            lock.release()
    assert e.value.retry_after == 60 and len(redfin.calls) == 1


async def test_deadline_checked_again_after_pacing():
    deps = make_deps()
    redfin, clock = deps.adapters["redfin"], deps.clock
    await run(deps, req(ONE))

    async def oversleep(seconds):
        clock.now += 30

    deps.limits.sleep = oversleep
    r = await run(deps, req(TWO_WEST))  # the pace wait ran past the 20 s deadline
    assert len(redfin.calls) == 1 and (r.partial, r.incomplete) == (True, True)
    assert deps.limits.session_left("s1") == 29  # the call that was not made was not charged


async def test_pace_wait_longer_than_the_deadline_is_not_waited():
    deps = make_deps()
    redfin, clock = deps.adapters["redfin"], deps.clock
    await run(deps, req(ONE))
    deps.limits._next_at["redfin"] = clock.now + 60
    r = await run(deps, req(TWO_WEST))
    assert len(redfin.calls) == 1 and clock.slept == [] and r.partial is True


async def test_waiting_on_another_lookup_is_bounded_by_the_deadline():
    deps = make_deps(deadline_s=0.05)
    redfin = deps.adapters["redfin"]
    redfin.delay = 0.3
    first = asyncio.create_task(run(deps, req(ONE), session="s1"))
    await asyncio.sleep(0.01)
    with pytest.raises(Unavailable) as e:
        await run(deps, req(ONE), session="s2")
    assert e.value.retry_after == 60
    assert len((await first).listings) == 1 and len(redfin.calls) == 1


# Completeness flags


async def test_incomplete_marks_cells_that_could_not_be_served():
    deps = make_deps()
    redfin = deps.adapters["redfin"]
    whole = await run(deps, req(ONE))
    assert (whole.partial, whole.incomplete) == (False, False)
    redfin.fail = Blocked("403")
    with pytest.raises(Unavailable):
        await run(deps, req(fresh_cell(1)))  # opens the breaker
    r = await run(deps, req(TWO_WEST))  # one cell cached, the other cannot be had; a retry would not help
    assert (r.partial, r.incomplete, len(r.listings)) == (False, True, 1)
    deps.clock.now += 13 * 3600  # the cached cell is now stale, and still served
    r = await run(deps, req(ONE))
    assert (r.partial, r.incomplete, len(r.listings)) == (False, False, 1)


async def test_partial_responses_are_incomplete_too():
    deps = make_deps()
    first = await run(deps, req(NINE))
    assert (first.partial, first.incomplete) == (True, True)


async def test_cell_stored_by_someone_else_meanwhile_is_not_fetched_again():
    deps = make_deps()
    redfin = deps.adapters["redfin"]
    real_search = redfin.search

    async def search(channel, ring, bbox, filters, region):
        if not redfin.calls:  # while the first cell is fetched, another request stores the second
            other = (-1600, 655) if bbox[0] == -79.95 else (-1599, 655)
            deps.store.put_cell("us-sc", "f2:buy|", other, [], "redfin", deps.clock(), False)
        return await real_search(channel, ring, bbox, filters, region)

    redfin.search = search
    r = await run(deps, req(TWO_WEST))
    assert len(redfin.calls) == 1
    assert (r.partial, r.incomplete, len(r.listings)) == (False, False, 1)
    assert deps.limits.session_left("s1") == 29


async def test_block_seen_while_pacing_stops_the_call():
    deps = make_deps()
    redfin, clock = deps.adapters["redfin"], deps.clock
    await run(deps, req(ONE))

    async def sleep(seconds):  # the breaker opens while this call waits out the pace
        clock.now += seconds
        deps.store.set_breaker("redfin", 1, clock.now + 3600)

    deps.limits.sleep = sleep
    r = await run(deps, req(TWO_WEST))
    assert len(redfin.calls) == 1 and (r.partial, r.incomplete) == (False, True)
    assert deps.limits.session_left("s1") == 29 and deps.store.get("budget:redfin", "2027-01-15") == 1


async def test_quota_cannot_be_overdrawn_by_concurrent_lookups():
    deps = make_deps(session_quota=1)
    redfin, clock = deps.adapters["redfin"], deps.clock

    async def sleep(seconds):
        await asyncio.sleep(0.02)  # long enough for the others to queue behind this one
        clock.now += seconds

    deps.limits.sleep = sleep
    deps.limits._next_at["redfin"] = clock.now + 1
    results = await asyncio.gather(*(run(deps, req(fresh_cell(i))) for i in range(3)), return_exceptions=True)
    assert len(redfin.calls) == 1 and deps.limits.session_left("s1") == 0
    assert sum(isinstance(r, QuotaExceeded) for r in results) == 2


# filters from filters.json ("more")

def _home(i, tags, **kw):
    return Listing(id=f"redfin:{i}", lat=32.77 + i * 0.001, lon=-79.93, url="https://example.test/h", source=kw.pop("source", "redfin"),
                   price=1200, pricePeriod="month", beds=2, tags=tags, **kw)


def _rent(**more):
    return SearchRequest(region="us-sc", channel="rent", polygon=ONE, filters=Filters(more=more or None))


HOMES = [_home(0, ["house", "wholeHouse"]), _home(1, ["apartment", "student"]), _home(2, ["apartment", "incomeRestricted"]),
         _home(3, ["house", "student", "dogs"])]


async def test_hide_student_is_ours_and_reuses_the_cell():
    deps = make_deps()
    redfin = deps.adapters["redfin"]
    redfin.homes = HOMES
    everything = await run(deps, _rent())
    assert len(everything.listings) == 4 and len(redfin.calls) == 1
    hidden = await run(deps, _rent(student="hide"))
    assert [h.id for h in hidden.listings] == ["redfin:0", "redfin:2"]
    assert len(redfin.calls) == 1  # answered from the cell already held
    assert hidden.without == {"student": 2}
    assert (await run(deps, _rent(types="house", student="hide", incomeRestricted="hide"))).without == {"student": 1}
    assert len(redfin.calls) == 1


async def test_capped_base_not_reused():
    deps = make_deps()
    redfin = deps.adapters["redfin"]
    redfin.homes, redfin.capped = HOMES, True
    await run(deps, _rent())
    await run(deps, _rent(types="house"))
    assert len(redfin.calls) == 2  # some houses may not have come back in the first answer
    assert redfin.calls[1][2].more == {"types": "house"}


async def test_dogs_goes_upstream_and_is_stamped():
    deps = make_deps()
    redfin = deps.adapters["redfin"]
    redfin.homes = HOMES
    await run(deps, _rent())
    r = await run(deps, _rent(dogs=True))
    assert len(redfin.calls) == 2  # only Redfin can say which homes allow dogs
    assert all("ok:dogs" in h.tags for h in r.listings) and len(r.listings) == 4
    assert r.unchecked is None


async def test_fallback_unchecked():
    clock = FakeClock()
    redfin, realtor = FakeAdapter("redfin", clock), FakeAdapter("realtor", clock)
    deps = make_deps([redfin, realtor], clock=clock)
    redfin.fail = Blocked("challenge page")
    realtor.homes = [_home(0, ["house"], source="realtor"), _home(1, ["house", "dogs"], source="realtor")]
    r = await run(deps, _rent(dogs=True, student="hide"))
    assert [h.id for h in r.listings] == ["redfin:1"]  # the realtor home whose listing says dogs
    assert r.unchecked == ["dogs"]  # a hide we can't check keeps homes: not "unchecked"


async def test_lookups_left():
    deps = make_deps()
    r = await run(deps, _rent())
    assert r.lookupsLeft == deps.settings.session_quota - 1


def test_a_region_can_name_a_source_for_one_channel_only():
    from hah_listings.config import REGIONS

    assert REGIONS["dk"].adapters_for("buy") == ["boligsiden"] and REGIONS["dk"].adapters_for("rent") == ["boligportal"]
    assert REGIONS["dk"].adapters_for(None) == ["boligsiden", "boligportal"]
    assert REGIONS["us-sc"].adapters_for("rent") == ["redfin", "realtor", "rentcast"]
    assert REGIONS["nir"].adapters == ["propertypal"] and REGIONS["ie"].adapters == ["daft", "propertypal"]
