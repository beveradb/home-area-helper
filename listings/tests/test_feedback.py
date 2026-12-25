"""'Report a problem': feedback as GitHub issues (feedback.py, POST /v1/feedback)."""

import json

import httpx
import pytest
import respx
from fastapi.testclient import TestClient

from fakes import make_deps
from hah_listings.app import create_app
from hah_listings.config import Settings
from hah_listings.feedback import FeedbackRequest, GitHubIssues, GitHubUnavailable, body_of, labels_of, scrub, title_of

ISSUES = "https://api.github.com/repos/beveradb/home-area-helper/issues"
IP = {"CF-Connecting-IP": "203.0.113.7"}
GOOD = {
    "turnstileToken": "t-1",
    "kind": "broken",
    "message": "No homes in Belfast today",
    "context": {"region": "nir", "version": "2.54.0", "page": "homes", "doing": "Homes: none came back"},
}


def make(**overrides):
    deps = make_deps(**{"dev": True, "session_key": "k", "github_feedback_token": "gh-test", **overrides})
    return TestClient(create_app(deps=deps), headers=IP), deps


def send(client, token="t-1", **fields):
    return client.post("/v1/feedback", json={**GOOD, "turnstileToken": token, **fields})


def issue_route():
    return respx.post(ISSUES).respond(201, json={"number": 151, "html_url": "https://github.com/beveradb/home-area-helper/issues/151"})


@respx.mock
def test_feedback_becomes_a_labelled_issue_and_andrew_is_told():
    route = issue_route()
    client, deps = make()
    r = send(client)
    assert r.status_code == 200 and r.json() == {"issue": 151, "url": "https://github.com/beveradb/home-area-helper/issues/151"}
    sent = json.loads(route.calls[0].request.content)
    assert sent["labels"] == ["feedback", "broken"]
    assert sent["title"] == "Problem [nir]: No homes in Belfast today"
    assert "Homes: none came back" in sent["body"] and "2.54.0" in sent["body"]
    assert route.calls[0].request.headers["authorization"] == "Bearer gh-test"
    assert deps.sent == [("Feedback #151 (broken, nir)", "https://github.com/beveradb/home-area-helper/issues/151")]


@respx.mock
def test_a_contact_never_goes_in_the_public_issue_only_to_andrew():
    route = issue_route()
    client, deps = make()
    assert send(client, contact="me@example.com", message="It broke, write to me at me@example.com or +44 7700 900123").status_code == 200
    sent = json.loads(route.calls[0].request.content)
    assert "example.com" not in sent["body"] + sent["title"]
    assert "7700" not in sent["body"]
    assert "[email removed]" in sent["body"] and "[number removed]" in sent["body"]
    assert deps.store.feedback_contact(151) == "me@example.com"
    assert "Contact (private): me@example.com" in deps.sent[0][1]


def test_numbers_that_end_a_sentence_still_come_out():
    for text in ("Call me on 07911 123456.", "(803) 555-0199, thanks", "my number is 5551234567?", "ring +44 7700 900123!"):
        out = scrub(text)
        assert "[number removed]" in out, text
        assert not any(ch.isdigit() for ch in out.replace("[number removed]", "")), text


def test_a_carriage_return_cant_break_out_of_its_table_cell():
    req = FeedbackRequest.model_validate({**GOOD, "context": {"doing": "x\r\r![t](https://evil/p.png) org/repo#1 <a href=x>", "userAgent": "a\rb"}})
    lines = body_of(req).replace("\r", "\n").splitlines()
    assert any("evil" in line and line.startswith("| ") for line in lines)  # still in its cell
    assert not any("evil" in line for line in lines if not line.startswith("| "))


def test_the_browser_row_keeps_its_version_numbers():
    ua = "Mozilla/5.0 (X11; Linux x86_64; rv:133.0) Gecko/20100101 Firefox/133.0 Chrome/131.0.0.0"
    body = body_of(FeedbackRequest.model_validate({**GOOD, "context": {"userAgent": ua}}))
    assert "Gecko/20100101" in body and "Chrome/131.0.0.0" in body


@respx.mock
def test_a_github_failure_doesnt_use_up_everyones_cap():
    respx.post(ISSUES).mock(side_effect=httpx.ConnectError("down"))
    client, _ = make(feedback_per_day=1)
    assert send(client, token="a").status_code == 503
    respx.post(ISSUES).respond(201, json={"number": 1, "html_url": "u"})
    r = client.post("/v1/feedback", json={**GOOD, "turnstileToken": "b"}, headers={"CF-Connecting-IP": "198.51.100.1"})
    assert r.status_code == 200


def test_scrub_keeps_ordinary_numbers():
    assert scrub("26 min by bike, should be 10; postcode SW1A 1AA; 2.54.0; 1,250 homes") == "26 min by bike, should be 10; postcode SW1A 1AA; 2.54.0; 1,250 homes"
    assert scrub("call (803) 555-0199") == "call [number removed]"


def test_the_message_cant_mention_link_or_format():
    req = FeedbackRequest.model_validate({**GOOD, "message": "@octocat see #1 ```\n<script>x</script>\n```"})
    body = body_of(req)
    assert body.startswith("```text\n@octocat see #1 ʼʼʼ")
    assert body.count("```") == 2  # the fence the message is in, and no other
    assert "@" not in title_of(req) and "#" not in title_of(req)


def test_search_contents_only_when_included():
    req = FeedbackRequest.model_validate(GOOD)
    assert "Included" not in body_of(req)
    req = FeedbackRequest.model_validate({**GOOD, "include": {"query": "Ormeau Road", "link": "https://homearea.info/nir#s=abc"}})
    assert "Ormeau Road" in body_of(req) and "https://homearea.info/nir#s=abc" in body_of(req)


def test_ideas_and_other_feedback_are_labelled():
    assert labels_of(FeedbackRequest.model_validate({**GOOD, "kind": "idea"})) == ["feedback", "idea"]
    assert labels_of(FeedbackRequest.model_validate({**GOOD, "kind": "other"})) == ["feedback"]


@respx.mock
def test_bad_requests_are_refused_before_github_is_asked():
    route = issue_route()
    client, _ = make(feedback_ip_per_hour=100)  # bad requests count towards the limit too (it's checked first)
    assert send(client, kind="rant").status_code == 400
    assert send(client, message="  ").status_code == 400
    assert send(client, message="x" * 2001).status_code == 400
    assert send(client, context={"region": "Ormeau Road, Belfast"}).status_code == 400  # ids only
    assert send(client, include={"link": "https://evil.example/x"}).status_code == 400
    assert send(client, extra=1).status_code == 400
    assert client.post("/v1/feedback", content=b"x" * 20_000).status_code == 413
    assert route.calls.call_count == 0


@respx.mock
def test_a_turnstile_token_is_used_once():
    issue_route()
    client, _ = make()
    assert send(client, token="same").status_code == 200
    assert send(client, token="same").json() == {"error": "turnstile"}


@respx.mock
def test_three_an_hour_from_one_address():
    route = issue_route()
    client, deps = make()
    for i in range(3):
        assert send(client, token=f"t{i}").status_code == 200
    r = send(client, token="t9")
    assert r.status_code == 429 and r.json()["error"] == "rate"
    assert route.calls.call_count == 3
    other = client.post("/v1/feedback", json={**GOOD, "turnstileToken": "o1"}, headers={"CF-Connecting-IP": "198.51.100.9"})
    assert other.status_code == 200


@respx.mock
def test_a_cap_for_everyone_each_day():
    route = issue_route()
    client, deps = make(feedback_per_day=2)
    for i in range(2):
        assert client.post("/v1/feedback", json={**GOOD, "turnstileToken": f"t{i}"}, headers={"CF-Connecting-IP": f"198.51.100.{i}"}).status_code == 200
    r = client.post("/v1/feedback", json={**GOOD, "turnstileToken": "t9"}, headers={"CF-Connecting-IP": "198.51.100.50"})
    assert r.status_code == 429
    assert route.calls.call_count == 2


def test_without_a_github_token_the_form_is_unavailable():
    client, _ = make(github_feedback_token=None)
    assert send(client).status_code == 503


@respx.mock
def test_github_failing_is_unavailable_not_an_error():
    respx.post(ISSUES).mock(side_effect=httpx.ConnectError("down"))
    client, deps = make()
    r = send(client)
    assert r.status_code == 503 and r.json()["error"] == "unavailable"
    assert deps.sent == []


@respx.mock
def test_contacts_are_forgotten_after_90_days():
    issue_route()
    client, deps = make()
    send(client, contact="me@example.com")
    deps.store.purge(deps.clock() + 91 * 86400)
    assert deps.store.feedback_contact(151) is None


@respx.mock
async def test_the_service_closes_its_own_issue_with_a_comment():
    s = Settings(github_feedback_token="gh")
    base = f"https://api.github.com/repos/{s.feedback_repo}/issues"
    respx.post(base).respond(201, json={"number": 7, "html_url": "https://github.com/x/7"})
    closed = respx.patch(f"{base}/7").respond(200, json={})
    comment = respx.post(f"{base}/7/comments").respond(201, json={})
    async with httpx.AsyncClient() as client:
        issues = GitHubIssues(s, client)
        assert await issues.open("t", "b", ["broken"]) == 7
        await issues.close(7, "works again")
        assert closed.call_count == comment.call_count == 1
        closed.respond(500)
        with pytest.raises(GitHubUnavailable):
            await issues.close(7, "works again")
