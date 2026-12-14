"""The alert routes (app.py): creating behind Turnstile and limits, the page's view and actions, one-click
unsubscribe, Postmark's webhook."""

import base64

from fastapi.testclient import TestClient

from fakes import FakeMailer, box, make_deps
from hah_listings.app import create_app

IP = {"CF-Connecting-IP": "203.0.113.7"}
AREA = box(-79.95, 32.75, -79.90, 32.80)
REQUEST = {"region": "us-sc", "channel": "rent", "polygon": AREA, "filters": {"maxPrice": 2000}}


def make(**overrides):
    deps = make_deps(**{"dev": True, "session_key": "k" * 32, "alerts_enabled": True, "admin_token": "adm", **overrides})
    mailer = FakeMailer()
    app = create_app(deps=deps, mailer=mailer)
    return TestClient(app, headers=IP), deps, mailer, app.state.alerts


def create(client, email="a@example.com", token="t-1", **fields):
    return client.post("/v1/alerts", json={"turnstileToken": token, "email": email, "request": REQUEST,
                                           "link": "https://homearea.info/us/sc#s=abc", **fields})


def test_create_answers_202_and_sends_the_confirm_email():
    client, deps, mailer, alerts = make()
    r = create(client)
    assert r.status_code == 202 and r.json() == {"status": "sent"}
    assert len(mailer.sent) == 1 and mailer.sent[0].to == "a@example.com"


def test_a_turnstile_token_is_used_once():
    client, deps, mailer, alerts = make()
    assert create(client, "a@example.com", "same").status_code == 202
    assert create(client, "b@example.com", "same").status_code == 401


def test_create_errors():
    client, deps, mailer, alerts = make(alert_ip_per_hour=99, alert_ip_per_day=99)
    assert create(client).status_code == 202
    r = create(client, "A@Example.com", "t-2")
    assert (r.status_code, r.json()) == (202, {"status": "sent"})  # the same answer: no way to learn who has one
    assert len(alerts.all()) == 1
    r = client.post("/v1/alerts", json={"turnstileToken": "t-3", "email": "c@example.com", "request": {**REQUEST, "region": "gb"}})
    assert (r.status_code, r.json()["error"]) == (400, "unsupported_region")
    r = client.post("/v1/alerts", json={"turnstileToken": "t-4", "email": "c@example.com",
                                        "request": {**REQUEST, "polygon": box(-81.0, 32.0, -79.0, 34.0)}})
    assert r.status_code == 400 and r.json()["error"] != "bad_request"  # the polygon's own error
    r = create(client, "d@example.com", "t-5", link="https://evil.example/x")
    assert (r.status_code, r.json()) == (400, {"error": "bad_request"})
    r = create(client, "not-an-email", "t-6")
    assert (r.status_code, r.json()) == (400, {"error": "bad_email"})


def test_full_says_when_a_slot_frees():
    client, deps, mailer, alerts = make(alert_ip_per_day=99, alert_ip_per_hour=99)
    for i in range(10):
        assert create(client, f"p{i}@example.com", f"t-{i}").status_code == 202
    r = create(client, "late@example.com", "t-late")
    assert r.status_code == 409 and r.json() == {"error": "full", "freesOn": "2027-01-17"}
    assert client.get("/v1/alerts/regions").json()["us-sc"] == {"available": False, "freesOn": "2027-01-17"}


def test_limits_per_address_and_for_everyone():
    client, deps, mailer, alerts = make()
    codes = [create(client, f"p{i}@example.com", f"t-{i}").status_code for i in range(4)]
    assert codes == [202, 202, 202, 429]
    client, deps, mailer, alerts = make(alert_per_day=1, alert_ip_per_hour=99, alert_ip_per_day=99)
    assert create(client, "a@example.com", "t-a").status_code == 202
    assert create(client, "b@example.com", "t-b").status_code == 429


def test_alerts_off_means_no_regions_and_unsupported():
    client, deps, mailer, alerts = make(alerts_enabled=False)
    assert client.get("/v1/alerts/regions").json() == {}
    assert create(client).json() == {"error": "unsupported_region"}


def test_the_page_views_confirms_keeps_and_deletes_by_token_in_the_body():
    client, deps, mailer, alerts = make()
    create(client)
    token = alerts.token_for(alerts.all()[0].id)
    v = client.post("/v1/alerts/view", json={"token": token}).json()
    assert v["status"] == "pending" and v["email"] == "a•••@example.com" and v["channel"] == "rent"
    assert v["link"] == "https://homearea.info/us/sc#s=abc"
    assert client.post("/v1/alerts/act", json={"token": token, "action": "confirm"}).json()["status"] == "active"
    assert client.post("/v1/alerts/act", json={"token": token, "action": "keep"}).json()["actions"] == ["keep", "delete"]
    assert client.post("/v1/alerts/act", json={"token": token, "action": "delete"}).json() == {"status": "deleted"}
    r = client.post("/v1/alerts/view", json={"token": token})
    assert (r.status_code, r.json()) == (404, {"error": "ended"})
    assert client.post("/v1/alerts/act", json={"token": "nope", "action": "keep"}).status_code == 404
    assert client.post("/v1/alerts/act", json={"token": token, "action": "explode"}).status_code == 400


def test_one_click_unsubscribe_needs_a_post():
    client, deps, mailer, alerts = make()
    create(client)
    token = alerts.token_for(alerts.all()[0].id)
    assert client.get(f"/v1/alerts/unsubscribe/{token}").status_code == 405  # a link scanner changes nothing
    assert len(alerts.all()) == 1
    r = client.post(f"/v1/alerts/unsubscribe/{token}", content="List-Unsubscribe=One-Click",
                    headers={"Content-Type": "application/x-www-form-urlencoded"})
    assert r.status_code == 200 and alerts.all() == []


def test_resend_always_answers_202():
    client, deps, mailer, alerts = make()
    create(client)
    for i, email in enumerate(("a@example.com", "nobody@example.com")):
        r = client.post("/v1/alerts/resend", json={"turnstileToken": f"r-{i}", "email": email})
        assert r.status_code == 202
    assert [m.subject for m in mailer.sent] == ["Confirm your email alert for new homes", "Your home alert's link"]


def _auth(password):
    return {"Authorization": "Basic " + base64.b64encode(f"postmark:{password}".encode()).decode()}


def test_postmark_webhook_forgets_bounced_and_complaining_addresses():
    client, deps, mailer, alerts = make()
    create(client)
    hook = {"RecordType": "Bounce", "Type": "HardBounce", "Email": "a@example.com"}
    assert client.post("/v1/alerts/postmark", json=hook, headers=_auth("wrong")).status_code == 403
    soft = client.post("/v1/alerts/postmark", json={**hook, "Type": "SoftBounce"}, headers=_auth("adm"))
    assert soft.json() == {"forgot": False} and len(alerts.all()) == 1
    assert client.post("/v1/alerts/postmark", json=hook, headers=_auth("adm")).json() == {"forgot": True}
    assert alerts.all() == []


def test_healthz_counts_alerts():
    client, deps, mailer, alerts = make()
    create(client)
    got = client.get("/healthz").json()["alerts"]
    assert {k: got[k] for k in ("enabled", "active", "pending", "sentToday")} == {"enabled": True, "active": 0, "pending": 1, "sentToday": 0}
    assert got["share"]["redfin"]["cap"] == 100
