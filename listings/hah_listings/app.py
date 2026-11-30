"""HTTP API: sessions, listings, health. Run with `uvicorn hah_listings.app:app`."""

from __future__ import annotations

import hashlib
import importlib
import json
import logging
import secrets
import time
from contextlib import asynccontextmanager
from dataclasses import replace
from typing import Callable

import httpx
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import ValidationError

from .adapters.base import Adapter
from .config import REGIONS, RegionConfig, Settings, load_settings
from .geo import BadPolygon
from .limits import Limits, QuotaExceeded
from .models import SearchRequest
from .notify import notify
from .service import Deps, Unavailable, UnknownRegion, lookup
from .session import BadSession, check, issue, verify_turnstile
from .store import Store

log = logging.getLogger("hah_listings")

PURGE_EVERY_S = 3600


class _TooLarge(Exception):
    pass


def error(status: int, code: str, retry_after: int | None = None) -> JSONResponse:
    body: dict[str, object] = {"error": code}
    headers = {}
    if retry_after is not None:
        body["retryAfter"] = retry_after
        headers["Retry-After"] = str(retry_after)
    return JSONResponse(body, status_code=status, headers=headers)


def client_ip(request: Request) -> str:
    """Cloudflare's view of the caller when present, else the socket peer."""
    forwarded = request.headers.get("cf-connecting-ip", "").strip()
    return forwarded or (request.client.host if request.client else "unknown")


async def read_body(request: Request, limit: int) -> bytes:
    declared = request.headers.get("content-length", "")
    if declared.isdigit() and int(declared) > limit:
        raise _TooLarge()
    size, chunks = 0, []
    async for chunk in request.stream():
        size += len(chunk)
        if size > limit:
            raise _TooLarge()
        chunks.append(chunk)
    return b"".join(chunks)


def build_adapters(
    client: httpx.AsyncClient, s: Settings, regions: dict[str, RegionConfig] | None = None
) -> dict[str, Adapter]:
    """The adapters the regions name. One whose module does not exist yet is skipped."""
    adapters: dict[str, Adapter] = {}
    for region in (regions or REGIONS).values():
        for name in region.adapters:
            if name in adapters:
                continue
            module_name = f"hah_listings.adapters.{name}"
            try:
                module = importlib.import_module(module_name)
            except ModuleNotFoundError as exc:
                if exc.name != module_name:
                    raise
                continue
            adapter = module.create(client, s)
            if adapter is not None:  # an adapter may decline, e.g. without its API key
                adapters[name] = adapter
    return adapters


def check_startup(s: Settings) -> Settings:
    """Refuse to start without the secrets, unless development mode is set."""
    if not s.turnstile_secret and not s.dev:
        raise RuntimeError("TURNSTILE_SECRET is not set. Set it, or HAH_LISTINGS_DEV=1 for local development.")
    if not s.session_key:
        if not s.dev:
            raise RuntimeError("SESSION_KEY is not set. Set it, or HAH_LISTINGS_DEV=1 for local development.")
        s = replace(s, session_key=secrets.token_hex(32))
    if not s.turnstile_secret:
        log.warning("development mode: any non-empty Turnstile token is accepted")
    return s


def create_app(
    settings: Settings | None = None,
    *,
    deps: Deps | None = None,
    client: httpx.AsyncClient | None = None,
    clock: Callable[[], float] | None = None,
) -> FastAPI:
    s = check_startup(settings or (deps.settings if deps else load_settings()))
    own_client = client is None
    http = client or httpx.AsyncClient()
    if deps is None:
        clock = clock or time.time
        store = Store(s.db, clock=clock, cache_keep_s=s.cache_stale_s, keep_s=s.log_retention_days * 86400)

        async def send_alert(title: str, message: str) -> None:
            await notify(s, title, message, client=http)

        deps = Deps(
            settings=s,
            store=store,
            limits=Limits(store, s, clock=clock),
            adapters=build_adapters(http, s),
            clock=clock,
            notify=send_alert,
        )
    else:
        deps.settings = s
        clock = clock or deps.clock
    state = {"purged_at": 0.0}

    def purge_if_due() -> None:
        now = clock()
        if now - state["purged_at"] >= PURGE_EVERY_S:
            state["purged_at"] = now
            deps.store.purge(now)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        purge_if_due()
        yield
        if own_client:
            await http.aclose()

    app = FastAPI(title="homearea listings", docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(s.cors_origins),
        allow_methods=["GET", "POST"],
        allow_headers=["Authorization", "Content-Type"],
        max_age=600,
    )
    app.state.deps = deps

    @app.get("/healthz")
    async def healthz() -> dict:
        sources = {}
        for name in deps.adapters:
            if deps.limits.breaker_open(name):
                sources[name] = "open"
            elif not deps.limits.budget_ok(name):
                sources[name] = "budget"
            else:
                sources[name] = "ok"
        return {"ok": any(v == "ok" for v in sources.values()), "sources": sources}

    @app.post("/v1/session")
    async def session(request: Request) -> JSONResponse:
        try:
            body = json.loads(await read_body(request, s.max_body_bytes))
            token = body["turnstileToken"]
            if not isinstance(token, str) or not token:
                raise ValueError("turnstileToken")
        except _TooLarge:
            return error(413, "too_large")
        except Exception:
            return error(400, "bad_request")
        ip = client_ip(request)
        if deps.store.seen_token(hashlib.sha256(token.encode()).hexdigest()):
            return error(401, "turnstile")
        if not await verify_turnstile(token, ip, s, http):
            return error(401, "turnstile")
        session_token, expires_at, session_id = issue(ip, request.headers.get("user-agent", ""), s, clock())
        return JSONResponse(
            {"token": session_token, "expiresAt": expires_at, "lookupsLeft": deps.limits.session_left(session_id)}
        )

    @app.post("/v1/listings")
    async def listings(request: Request) -> JSONResponse:
        # The session comes first: without one, nothing else is read or done.
        ip = client_ip(request)
        scheme, _, token = request.headers.get("authorization", "").partition(" ")
        try:
            if scheme.lower() != "bearer":
                raise BadSession("missing")
            session_id = check(token.strip(), ip, request.headers.get("user-agent", ""), s, clock())
        except BadSession:
            return error(401, "session")
        try:
            search = SearchRequest.model_validate_json(await read_body(request, s.max_body_bytes))
        except _TooLarge:
            return error(413, "too_large")
        except ValidationError:
            return error(400, "bad_request")
        purge_if_due()
        try:
            result = await lookup(search, session_id, ip, deps)
        except UnknownRegion:
            return error(404, "unknown_region")
        except BadPolygon as exc:
            return error(400, exc.code)
        except QuotaExceeded as exc:
            return error(429, "quota", exc.retry_after)
        except Unavailable as exc:
            return error(503, "unavailable", exc.retry_after)
        return JSONResponse(result.model_dump())

    return app


def __getattr__(name: str):
    # `uvicorn hah_listings.app:app` builds the real app on first use; importing this module
    # (as tests do) does not need the secrets or the database.
    if name == "app":
        instance = create_app()
        globals()["app"] = instance
        return instance
    raise AttributeError(name)
