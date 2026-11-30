"""Alerts to Andrew's ntfy topic. A no-op without NTFY_TOKEN; never raises."""

from __future__ import annotations

import logging
from datetime import datetime
from zoneinfo import ZoneInfo

import httpx

from .config import Settings

log = logging.getLogger("hah_listings")

USER_AGENT = "homearea-listings/0.1"  # Cloudflare rejects Python's default agent
TITLE_PREFIX = "[homearea-listings] "
QUIET_ZONE = ZoneInfo("America/New_York")


def is_quiet(now: datetime) -> bool:
    """Quiet hours: 22:00 to 08:00 New York time."""
    hour = now.astimezone(QUIET_ZONE).hour
    return hour >= 22 or hour < 8


async def notify(
    s: Settings,
    title: str,
    message: str,
    client: httpx.AsyncClient | None = None,
    now: datetime | None = None,
) -> bool:
    """Send one push. Returns whether it was sent."""
    if not s.ntfy_token:
        return False
    now = now or datetime.now(QUIET_ZONE)
    headers = {
        "Authorization": f"Bearer {s.ntfy_token}",
        "User-Agent": USER_AGENT,
        "Title": TITLE_PREFIX + title,
        "Priority": "1" if is_quiet(now) else "3",
        "Tags": "house",
    }
    try:
        if client is None:
            async with httpx.AsyncClient() as own:
                response = await own.post(s.ntfy_url, content=message.encode(), headers=headers, timeout=5)
        else:
            response = await client.post(s.ntfy_url, content=message.encode(), headers=headers, timeout=5)
        if response.status_code >= 400:
            log.warning("ntfy answered HTTP %s", response.status_code)
            return False
        return True
    except Exception as exc:  # an alert must never break a lookup
        log.warning("ntfy failed: %s", type(exc).__name__)
        return False
