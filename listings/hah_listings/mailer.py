"""Sending email (home alerts): Postmark's API, behind one small interface so the provider can change.

Postmark's "homearea alerts" server sends as alerts@homearea.info (DKIM and Return-Path verified on
homearea.info). Open and link tracking are off on the server and in every message. The token
(`POSTMARK_TOKEN`) lives on hf2 only.
"""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass, field
from typing import Protocol

import httpx

log = logging.getLogger("hah_listings")

POSTMARK_URL = "https://api.postmarkapp.com/email"


@dataclass(frozen=True)
class Message:
    to: str
    subject: str
    html: str
    text: str
    headers: dict[str, str] = field(default_factory=dict)


class Mailer(Protocol):
    async def send(self, msg: Message) -> bool:
        """Send one message. True when the provider accepted it; never raises."""
        ...


class PostmarkMailer:
    def __init__(self, token: str, sender: str, client: httpx.AsyncClient, stream: str = "outbound", timeout_s: float = 15,
                 retry_s: float = 2.0):
        self.token, self.sender, self.client, self.stream, self.timeout_s = token, sender, client, stream, timeout_s
        self.retry_s = retry_s
        self.last_error: str | None = None

    def body(self, msg: Message) -> dict:
        return {
            "From": self.sender,
            "To": msg.to,
            "Subject": msg.subject,
            "HtmlBody": msg.html,
            "TextBody": msg.text,
            "MessageStream": self.stream,
            "TrackOpens": False,
            "TrackLinks": "None",
            "Headers": [{"Name": k, "Value": v} for k, v in msg.headers.items()],
        }

    async def send(self, msg: Message) -> bool:
        for attempt in (1, 2):
            try:
                r = await self.client.post(
                    POSTMARK_URL,
                    json=self.body(msg),
                    headers={"Accept": "application/json", "X-Postmark-Server-Token": self.token},
                    timeout=self.timeout_s,
                )
                break
            except httpx.ConnectError as exc:
                # the connection never opened, so nothing was sent: one more try (hf2's link blinks, 2026-12-14)
                self.last_error = type(exc).__name__
                log.warning("postmark: %s (try %d)", self.last_error, attempt)
                if attempt == 2:
                    return False
                await asyncio.sleep(self.retry_s)
            except httpx.HTTPError as exc:  # a timeout may have sent it: never repeated
                self.last_error = type(exc).__name__
                log.warning("postmark: %s", self.last_error)
                return False
        if r.status_code == 200:
            self.last_error = None
            return True
        # Postmark's message text can name the address ("Found inactive addresses: …"): only the codes are kept
        try:
            self.last_error = f"{r.status_code} ErrorCode {r.json().get('ErrorCode')}"
        except (ValueError, AttributeError):
            self.last_error = f"{r.status_code}"
        log.warning("postmark refused a message: %s", self.last_error)
        return False


class NoMailer:
    """Without POSTMARK_TOKEN: nothing can be sent, so no alert can be set."""

    last_error = "no POSTMARK_TOKEN"

    async def send(self, msg: Message) -> bool:
        return False
