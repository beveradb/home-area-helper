"""Email alerts: slots, lifecycle and the daily run (alerts.py). No network, no real email."""

import pytest

from fakes import Blocked, FakeAdapter, FakeMailer, box, make_deps
from hah_listings.alerts import AlertError, Alerts, mask, normalise_email
from hah_listings.geo import BadPolygon
from hah_listings.limits import day_key
from hah_listings.models import Filters, Listing, SearchRequest

ONE = box(-79.95, 32.75, -79.90, 32.80)  # one cell near Charleston
FOUR = box(-80.00, 32.75, -79.80, 32.80)  # four cells in a row
DAY = 86400
RUN_HOUR_OFFSET = 4 * 3600 + 60  # T0 is 03:00 in New York; 07:01 there


def req(polygon=ONE, region="us-sc", channel="buy", **filters):
    return SearchRequest(region=region, channel=channel, polygon=polygon, filters=Filters(**filters))


def setup(**overrides):
    overrides.setdefault("alerts_enabled", True)
    overrides.setdefault("session_key", "k" * 32)
    deps = make_deps(**overrides)
    mailer = FakeMailer()
    return deps, mailer, Alerts(deps, mailer)


def token_from(msg):
    """The token in an email's manage link (…/alerts#<token>:confirm)."""
    part = msg.text.split("/alerts#", 1)[1]
    return part.split(":", 1)[0].split()[0]


async def confirmed(alerts, mailer, email="a@example.com", request=None):
    alert_id = await alerts.create(email, request or req(), "https://homearea.info/us/sc#s=x")
    token = alerts.token_for(alert_id)
    await alerts.act(token, "confirm")
    for t in list(alerts.tasks):
        await t
    return alert_id, token


def test_email_is_normalised_and_masked():
    assert normalise_email("  A.Person@Example.COM ") == "a.person@example.com"
    assert normalise_email("nope") is None and normalise_email("a@b") is None
    assert mask("andrew@gmail.com") == "a•••@gmail.com"


async def test_create_sends_a_confirm_email_and_nothing_else():
    deps, mailer, alerts = setup()
    alert_id = await alerts.create("Someone@Example.com", req(), None)
    assert [m.to for m in mailer.sent] == ["someone@example.com"]
    msg = mailer.sent[0]
    assert msg.subject == "Confirm your email alert for new homes"
    assert f"https://homearea.info/alerts#{alerts.token_for(alert_id)}:confirm" in msg.text
    assert "For sale" in msg.text
    assert msg.headers["List-Unsubscribe-Post"] == "List-Unsubscribe=One-Click"
    assert f"https://listings.homearea.info/v1/alerts/unsubscribe/{alerts.token_for(alert_id)}" in msg.headers["List-Unsubscribe"]
    assert alerts.get(alert_id).status == "pending"


async def test_one_alert_per_email_whatever_its_case_and_asking_again_mails_its_link():
    deps, mailer, alerts = setup()
    first = await alerts.create("a@example.com", req(), None)
    again = await alerts.create(" A@EXAMPLE.com", req(channel="rent"), None)  # no error: nothing to learn from
    assert again == first and len(alerts.all()) == 1
    assert [m.subject for m in mailer.sent] == ["Confirm your email alert for new homes", "Your home alert's link"]
    await alerts.create("a@example.com", req(), None)
    assert len(mailer.sent) == 2  # the link at most once an hour


async def test_regions_without_a_pool_or_with_alerts_off_are_unsupported():
    deps, mailer, alerts = setup()
    with pytest.raises(AlertError) as e:
        await alerts.create("a@example.com", req(region="gb"), None)
    assert e.value.code == "unsupported_region"
    deps, mailer, alerts = setup(alerts_enabled=False)
    assert alerts.regions() == {}
    with pytest.raises(AlertError):
        await alerts.create("a@example.com", req(), None)


async def test_bad_polygon_is_refused_before_anything_is_stored():
    deps, mailer, alerts = setup()
    with pytest.raises(BadPolygon):
        await alerts.create("a@example.com", req(polygon=box(-80.0, 32.0, -78.0, 34.0)), None)  # far too wide
    assert alerts.all() == [] and mailer.sent == []


async def test_slots_fill_and_say_when_one_frees():
    deps, mailer, alerts = setup()
    pool = alerts.pools["us"]
    for i in range(pool.slots):
        await alerts.create(f"p{i}@example.com", req(), None)
    assert alerts.regions()["us-tx"] == {"available": False, "freesOn": "2027-01-17"}  # pending for 48 h
    with pytest.raises(AlertError) as e:
        await alerts.create("late@example.com", req(region="ca", polygon=box(-79.40, 43.65, -79.35, 43.70)), None)
    assert (e.value.code, e.value.frees_on) == ("full", "2027-01-17")  # Canada shares the US pool


async def test_cells_allowance_counts_shared_cells_once_per_question():
    deps, mailer, alerts = setup()
    alerts.pools["us"] = alerts.pools["us"].__class__(**{**alerts.pools["us"].__dict__, "cells_per_day": 5})
    await alerts.create("a@example.com", req(polygon=FOUR), None)
    await alerts.create("b@example.com", req(polygon=FOUR), None)  # the same four cells, the same question: free
    await alerts.create("c@example.com", req(polygon=ONE, channel="rent"), None)  # one more (cell, key): 5
    with pytest.raises(AlertError) as e:
        await alerts.create("d@example.com", req(polygon=ONE, minBeds=2), None)  # minBeds goes upstream: a 6th
    assert e.value.code == "full"


async def test_mail_failure_leaves_no_alert():
    deps, mailer, alerts = setup()
    mailer.ok = False
    with pytest.raises(AlertError) as e:
        await alerts.create("a@example.com", req(), None)
    assert e.value.code == "unavailable" and alerts.all() == []
    assert deps.sent and deps.sent[0][0] == "Alert email failed"


async def test_tokens_that_are_tampered_or_for_ended_alerts_name_nothing():
    deps, mailer, alerts = setup()
    alert_id = await alerts.create("a@example.com", req(), None)
    token = alerts.token_for(alert_id)
    assert alerts.view(token)["status"] == "pending"
    for bad in (token[:-1] + ("0" if token[-1] != "0" else "1"), "garbage", "", alert_id, "x" * 500, f"{alert_id}."):
        assert alerts.view(bad) is None
        assert await alerts.act(bad, "delete") is None
    assert await alerts.act(token, "delete") == {"status": "deleted"}
    assert alerts.view(token) is None
    for table in ("alerts", "alert_cells", "alert_seen"):
        assert deps.store._run(f"SELECT COUNT(*) FROM {table}")[0][0] == 0


async def test_view_shows_the_search_and_masks_the_email():
    deps, mailer, alerts = setup()
    alert_id = await alerts.create("andrew@example.com", req(maxPrice=500000), "https://homearea.info/us/sc#s=x")
    v = alerts.view(alerts.token_for(alert_id))
    assert v["email"] == "a•••@example.com" and v["region"] == "us-sc" and v["channel"] == "buy"
    assert v["filters"]["maxPrice"] == 500000 and v["link"] == "https://homearea.info/us/sc#s=x"
    assert v["actions"] == ["confirm", "delete"]
    assert "andrew@example.com" not in str(v)


async def test_unconfirmed_alerts_go_after_48_hours():
    deps, mailer, alerts = setup()
    alert_id = await alerts.create("a@example.com", req(), None)
    deps.clock.now += 47 * 3600
    await alerts.expire_due()
    assert alerts.get(alert_id) is not None
    deps.clock.now += 2 * 3600
    await alerts.expire_due()
    assert alerts.get(alert_id) is None
    assert len(mailer.sent) == 1  # no "ended" email for one never confirmed


async def test_confirm_seeds_without_emailing_and_keep_extends():
    deps, mailer, alerts = setup()
    alert_id, token = await confirmed(alerts, mailer)
    a = alerts.get(alert_id)
    assert a.status == "active" and a.expires == deps.clock() + 30 * DAY
    assert alerts.cells(alert_id) == {next(iter(alerts.cells(alert_id))): True}
    assert alerts._seen(alert_id) == {("redfin", "redfin:-79.925,32.775")}
    assert len(mailer.sent) == 1  # the confirm email only
    deps.clock.now += 10 * DAY
    state = await alerts.act(token, "keep")
    assert state["status"] == "active" and alerts.get(alert_id).expires == deps.clock() + 30 * DAY


async def test_the_daily_run_emails_only_new_homes():
    deps, mailer, alerts = setup()
    redfin = deps.adapters["redfin"]
    first = Listing(id="r1", lat=32.77, lon=-79.93, url="https://redfin.test/1", source="redfin", price=300000, currency="USD", beds=3)
    redfin.homes = [first]
    alert_id, _ = await confirmed(alerts, mailer)
    deps.clock.now += DAY + RUN_HOUR_OFFSET  # the cache is stale by tomorrow
    await alerts.run_due()
    assert len(mailer.sent) == 1  # nothing new: no email
    second = Listing(id="r2", lat=32.78, lon=-79.92, url="https://redfin.test/2", source="redfin", price=350000, currency="USD",
                     beds=2, address="1 King St")
    redfin.homes = [first, second]
    deps.clock.now += DAY
    await alerts.run_due()
    assert len(mailer.sent) == 2
    msg = mailer.sent[-1]
    assert msg.subject == "1 new home for sale in your area"
    assert "https://redfin.test/2" in msg.text and "https://redfin.test/1" not in msg.text
    assert "$350,000 · 2 beds · 1 King St" in msg.text
    assert "https://homearea.info/us/sc#s=x" in msg.text
    deps.clock.now += DAY
    await alerts.run_due()
    assert len(mailer.sent) == 2  # already sent


async def test_homes_that_dont_fit_the_filters_are_not_sent():
    deps, mailer, alerts = setup()
    redfin = deps.adapters["redfin"]
    redfin.homes = []
    alert_id, _ = await confirmed(alerts, mailer, request=req(maxPrice=400000))
    redfin.homes = [
        Listing(id="cheap", lat=32.77, lon=-79.93, url="https://redfin.test/c", source="redfin", price=300000, currency="USD"),
        Listing(id="dear", lat=32.77, lon=-79.93, url="https://redfin.test/d", source="redfin", price=900000, currency="USD"),
        Listing(id="outside", lat=32.70, lon=-79.93, url="https://redfin.test/o", source="redfin", price=300000, currency="USD"),
    ]
    deps.clock.now += DAY + RUN_HOUR_OFFSET
    await alerts.run_due()
    assert "redfin.test/c" in mailer.sent[-1].text
    assert "redfin.test/d" not in mailer.sent[-1].text and "redfin.test/o" not in mailer.sent[-1].text


async def test_runs_once_a_local_day_from_seven():
    deps, mailer, alerts = setup()
    alert_id, _ = await confirmed(alerts, mailer)
    deps.clock.now += DAY  # 03:00 in New York: too early
    await alerts.run_due()
    assert alerts.get(alert_id).last_day is None
    deps.clock.now += RUN_HOUR_OFFSET
    await alerts.run_due()
    assert alerts.get(alert_id).last_day == "2027-01-16"
    calls = len(deps.adapters["redfin"].calls)
    deps.clock.now += 3600
    await alerts.run_due()
    assert len(deps.adapters["redfin"].calls) == calls


async def test_a_cell_missed_today_never_makes_old_homes_new():
    deps, mailer, alerts = setup()
    redfin = deps.adapters["redfin"]
    deps.store.incr("alerts:redfin", day_key(deps.clock()), 99)  # alerts have one cell of Redfin left today
    alert_id, _ = await confirmed(alerts, mailer, request=req(polygon=FOUR))
    assert sum(alerts.cells(alert_id).values()) == 1  # only one cell could be had
    deps.clock.now += DAY + RUN_HOUR_OFFSET
    await alerts.run_due()
    assert all(alerts.cells(alert_id).values())
    assert len(mailer.sent) == 1  # the three cells seen for the first time were seeded, none emailed
    assert len(redfin.calls) == 5


async def test_three_days_short_of_budget_tells_andrew_once():
    deps, mailer, alerts = setup()
    redfin = deps.adapters["redfin"]
    alert_id, _ = await confirmed(alerts, mailer)
    redfin.fail = Blocked("no")
    deps.clock.now += RUN_HOUR_OFFSET
    for _ in range(4):
        deps.clock.now += DAY
        await alerts.run_due()
    assert [t for t, _ in deps.sent].count("Alerts short of budget") == 1


async def test_reminder_then_ending():
    deps, mailer, alerts = setup()
    alert_id, _ = await confirmed(alerts, mailer)
    deps.clock.now += 27 * DAY + 60
    await alerts.expire_due()
    assert mailer.sent[-1].subject == "Your home alert ends on 14 February 2027"
    await alerts.expire_due()
    assert len(mailer.sent) == 2  # reminded once
    deps.clock.now += 3 * DAY
    await alerts.expire_due()
    assert mailer.sent[-1].subject == "Your home alert has ended"
    assert "List-Unsubscribe" not in mailer.sent[-1].headers
    assert alerts.get(alert_id) is None


async def test_overlapping_alerts_share_one_fetch_per_cell():
    deps, mailer, alerts = setup()
    await confirmed(alerts, mailer, "a@example.com", req(polygon=FOUR))
    await confirmed(alerts, mailer, "b@example.com", req(polygon=FOUR))
    redfin = deps.adapters["redfin"]
    before = len(redfin.calls)
    deps.clock.now += DAY + RUN_HOUR_OFFSET
    await alerts.run_due()
    assert len(redfin.calls) - before == 4


async def test_a_failed_send_keeps_the_homes_for_tomorrow():
    deps, mailer, alerts = setup()
    redfin = deps.adapters["redfin"]
    redfin.homes = []
    alert_id, _ = await confirmed(alerts, mailer)
    redfin.homes = [Listing(id="n", lat=32.77, lon=-79.93, url="https://redfin.test/n", source="redfin")]
    mailer.ok = False
    deps.clock.now += DAY + RUN_HOUR_OFFSET
    await alerts.run_due()
    mailer.ok = True
    deps.clock.now += DAY
    await alerts.run_due()
    assert "redfin.test/n" in mailer.sent[-1].text


async def test_bounces_and_complaints_forget_the_address():
    deps, mailer, alerts = setup()
    alert_id, _ = await confirmed(alerts, mailer, "a@example.com")
    assert alerts.forget_email("A@example.com") is True
    assert alerts.get(alert_id) is None
    assert alerts.forget_email("nobody@example.com") is False


async def test_summary_counts():
    deps, mailer, alerts = setup()
    await confirmed(alerts, mailer, "a@example.com")
    await alerts.create("b@example.com", req(), None)
    summary = alerts.summary()
    assert {k: summary[k] for k in ("enabled", "active", "pending", "sentToday")} == {"enabled": True, "active": 1, "pending": 1, "sentToday": 0}
    assert summary["share"]["redfin"] == {"used": 1, "cap": 100, "budget": 400, "budgetUsed": 1}  # the confirm's seeding
    assert "rentcast" not in summary["share"]
    assert deps.store.get("alerts:created", day_key(deps.clock())) == 2


async def test_resend_mails_the_link_once_an_hour_and_says_nothing():
    deps, mailer, alerts = setup()
    await alerts.create("a@example.com", req(), None)
    await alerts.resend("A@example.com")
    await alerts.resend("a@example.com")
    await alerts.resend("nobody@example.com")
    assert [m.subject for m in mailer.sent] == ["Confirm your email alert for new homes", "Your home alert's link"]


async def test_a_fallback_source_never_makes_every_home_look_new():
    realtor = FakeAdapter("realtor")
    deps = make_deps(adapters=[FakeAdapter("redfin"), realtor], alerts_enabled=True, session_key="k" * 32)
    mailer = FakeMailer()
    alerts = Alerts(deps, mailer)
    alert_id, _ = await confirmed(alerts, mailer)
    assert alerts.cell_sources(alert_id) == {next(iter(alerts.cells(alert_id))): "redfin"}
    deps.adapters["redfin"].fail = Blocked("no")  # Redfin refuses: Realtor fills the cell
    deps.clock.now += DAY + RUN_HOUR_OFFSET
    await alerts.run_due()
    assert realtor.calls and len(mailer.sent) == 1  # Realtor's ids are unseen, but nothing is emailed
    deps.adapters["redfin"].fail = None
    deps.clock.now += 2 * DAY
    await alerts.run_due()
    assert len(mailer.sent) == 1  # back on Redfin: nothing new either


async def test_stopping_during_a_send_leaves_nothing_behind():
    deps, mailer, alerts = setup()
    redfin = deps.adapters["redfin"]
    redfin.homes = []
    alert_id, token = await confirmed(alerts, mailer)
    redfin.homes = [Listing(id="n", lat=32.77, lon=-79.93, url="https://redfin.test/n", source="redfin")]
    send = mailer.send

    async def stop_while_sending(msg):
        await alerts.act(token, "delete")
        return await send(msg)

    mailer.send = stop_while_sending
    deps.clock.now += DAY + RUN_HOUR_OFFSET
    await alerts.run_due()
    for table in ("alerts", "alert_cells", "alert_seen"):
        assert deps.store._run(f"SELECT COUNT(*) FROM {table}")[0][0] == 0
