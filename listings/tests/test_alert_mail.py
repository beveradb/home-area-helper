"""Postmark requests and the words of alert emails."""

import json

import httpx

from hah_listings import alert_mail
from hah_listings.mailer import POSTMARK_URL, Message, NoMailer, PostmarkMailer
from hah_listings.models import Filters, Listing, Units


def _mailer(handler):
    return PostmarkMailer("server-token", "homearea.info alerts <alerts@homearea.info>", httpx.AsyncClient(transport=httpx.MockTransport(handler)))


async def test_postmark_request_has_no_tracking_and_the_unsubscribe_headers():
    seen = {}

    def handler(request):
        seen["url"] = str(request.url)
        seen["token"] = request.headers["X-Postmark-Server-Token"]
        seen["body"] = json.loads(request.content)
        return httpx.Response(200, json={"ErrorCode": 0, "Message": "OK"})

    msg = Message("a@example.com", "Hi", "<p>Hi</p>", "Hi", {"List-Unsubscribe": "<https://x/u>", "List-Unsubscribe-Post": "List-Unsubscribe=One-Click"})
    assert await _mailer(handler).send(msg) is True
    b = seen["body"]
    assert seen["url"] == POSTMARK_URL and seen["token"] == "server-token"
    assert (b["From"], b["To"], b["Subject"], b["MessageStream"]) == ("homearea.info alerts <alerts@homearea.info>", "a@example.com", "Hi", "outbound")
    assert b["TrackOpens"] is False and b["TrackLinks"] == "None"
    assert {"Name": "List-Unsubscribe-Post", "Value": "List-Unsubscribe=One-Click"} in b["Headers"]


async def test_postmark_refusal_or_network_error_is_false_with_a_reason():
    m = _mailer(lambda r: httpx.Response(422, json={"ErrorCode": 406, "Message": "Found inactive addresses: a@example.com"}))
    assert await m.send(Message("a@example.com", "s", "h", "t")) is False
    assert m.last_error == "422 ErrorCode 406"  # never Postmark's words, which name the address

    def boom(request):
        raise httpx.ConnectError("down")

    m = _mailer(boom)
    m.retry_s = 0
    assert await m.send(Message("a@example.com", "s", "h", "t")) is False
    assert m.last_error == "ConnectError"


async def test_a_connection_that_never_opened_is_tried_once_more():
    calls = []

    def flaky(request):
        calls.append(1)
        if len(calls) == 1:
            raise httpx.ConnectError("blink")
        return httpx.Response(200, json={"ErrorCode": 0})

    m = _mailer(flaky)
    m.retry_s = 0
    assert await m.send(Message("a@example.com", "s", "h", "t")) is True and len(calls) == 2

    def slow(request):
        calls.append(1)
        raise httpx.ReadTimeout("slow")

    calls.clear()
    m = _mailer(slow)
    assert await m.send(Message("a@example.com", "s", "h", "t")) is False and len(calls) == 1  # may have gone: not repeated
    assert await NoMailer().send(Message("a", "s", "h", "t")) is False


def test_prices_and_lines():
    h = Listing(id="1", lat=0, lon=0, url="https://x", source="redfin", price=1450, currency="USD", pricePeriod="month", beds=0, address="2 Elm St")
    assert alert_mail.home_line(h) == "$1,450 a month · Studio · 2 Elm St"
    b = Listing(id="2", lat=0, lon=0, url="https://x", source="homeq", currency="SEK", units=Units(minPrice=9000, maxPrice=12000), beds=1)
    assert alert_mail.home_line(b) == "SEK 9,000–SEK 12,000 · 1 bed"
    assert alert_mail.search_words("rent", Filters(maxPrice=1400, minBeds=2), "GBP") == "To rent · up to £1,400 · 2+ beds"
    assert alert_mail.search_words("rent", Filters(more={"student": "hide", "bait": "hide", "dogs": True}), "USD") == "To rent · 1 more filter"


def test_new_homes_email_lists_at_most_what_it_is_given_and_escapes():
    homes = [Listing(id=str(i), lat=0, lon=0, url=f"https://h.test/{i}", source="redfin", price=100 + i, currency="EUR",
                     address="<b>Rue & Co</b>", photo="https://img.test/p.jpg") for i in range(3)]
    subject, html, text = alert_mail.new_homes(homes, 12, "buy", "https://homearea.info/alerts#t", "https://homearea.info/nl#s",
                                               1_800_000_000, "Listings via Funda")
    assert subject == "12 new homes for sale in your area"
    assert "&lt;b&gt;Rue &amp; Co&lt;/b&gt;" in html and "<b>Rue" not in html
    assert "And 9 more." in text and "https://h.test/2" in text
    assert "https://homearea.info/alerts#t:keep" in text and "https://homearea.info/alerts#t:stop" in text
    assert "See them all on the map: https://homearea.info/nl#s" in text
    assert '<img src="https://img.test/p.jpg"' in html


def test_ending_and_ended_words():
    subject, _, text = alert_mail.ending("https://homearea.info/alerts#t", 1_800_000_000)
    assert subject == "Your home alert ends on 15 January 2027" and "#t:keep" in text
    subject, _, text = alert_mail.ended("https://homearea.info")
    assert subject == "Your home alert has ended" and "deleted your email address" in text
