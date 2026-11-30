"""Turnstile verification and HMAC-signed session tokens bound to IP and User-Agent."""

from __future__ import annotations

import base64
import hashlib
import hmac
import logging
import secrets

import httpx

from .config import Settings

log = logging.getLogger("hah_listings")

SITEVERIFY_URL = "https://challenges.cloudflare.com/turnstile/v0/siteverify"


# Turnstile tokens are at most 2,048 characters; ours are about 120.
MAX_TURNSTILE_TOKEN_CHARS = 2048
MAX_SESSION_TOKEN_CHARS = 512


class BadSession(Exception):
    """Missing, malformed, forged, expired, or presented from another IP or browser."""


class VerifyUnavailable(Exception):
    """Cloudflare gave no definite answer (network error, timeout, server error)."""


async def verify_turnstile(token: str, ip: str, s: Settings, client: httpx.AsyncClient) -> bool:
    """True or False when the answer is definite. Raises VerifyUnavailable when there is none."""
    if not token or len(token) > MAX_TURNSTILE_TOKEN_CHARS:
        return False
    if not s.turnstile_secret:
        # Development only: the app refuses to start without a secret unless dev is set.
        return s.dev
    try:
        response = await client.post(
            SITEVERIFY_URL, data={"secret": s.turnstile_secret, "response": token, "remoteip": ip}, timeout=10
        )
        result = response.json()
    except Exception as exc:  # network or parse failure: no answer either way
        log.warning("turnstile siteverify failed: %s", type(exc).__name__)
        raise VerifyUnavailable() from exc
    if response.status_code >= 500 or not isinstance(result, dict) or not isinstance(result.get("success"), bool):
        log.warning("turnstile siteverify gave no answer: HTTP %s", response.status_code)
        raise VerifyUnavailable()
    if not result["success"]:
        if "internal-error" in (result.get("error-codes") or []):  # Cloudflare's own failure: may be retried
            raise VerifyUnavailable()
        return False
    if s.turnstile_hostnames and result.get("hostname") not in s.turnstile_hostnames:
        return False
    return True


def _signature(session_id: str, expiry: int, ip: str, ua: str, s: Settings) -> str:
    if not s.session_key:
        raise BadSession("no signing key")
    ua_hash = hashlib.sha256(ua.encode("utf-8", "replace")).hexdigest()
    message = f"{session_id}|{expiry}|{ip}|{ua_hash}".encode()
    return hmac.new(s.session_key.encode(), message, hashlib.sha256).hexdigest()


def issue(ip: str, ua: str, s: Settings, now: float) -> tuple[str, int, str]:
    """A new session: (token, expires_at, session_id)."""
    session_id = secrets.token_hex(8)
    expiry = int(now) + s.session_ttl_s
    raw = f"{session_id}.{expiry}.{_signature(session_id, expiry, ip, ua, s)}"
    return base64.urlsafe_b64encode(raw.encode()).decode().rstrip("="), expiry, session_id


def check(token: str, ip: str, ua: str, s: Settings, now: float) -> str:
    """The session id of a valid token. Raises BadSession otherwise."""
    try:
        if len(token) > MAX_SESSION_TOKEN_CHARS:
            raise ValueError("too long")
        raw = base64.urlsafe_b64decode(token + "=" * (-len(token) % 4)).decode()
        session_id, expiry_text, signature = raw.split(".")
        if not (expiry_text.isascii() and expiry_text.isdigit()):
            raise ValueError("expiry")
        expiry = int(expiry_text)
        # Bytes, not str: compare_digest raises on a str that is not ASCII.
        expected = _signature(session_id, expiry, ip, ua, s).encode()
        genuine = hmac.compare_digest(signature.encode(), expected)
    except BadSession:
        raise
    except Exception as exc:  # whatever a crafted token breaks, it is only a bad session
        raise BadSession("malformed") from exc
    if not genuine:
        raise BadSession("signature")
    if now >= expiry:
        raise BadSession("expired")
    return session_id
