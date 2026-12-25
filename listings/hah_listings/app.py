"""HTTP API: sessions, listings, health. Run with `uvicorn hah_listings.app:app`."""

from __future__ import annotations

import asyncio
import base64
import hashlib
import importlib
import importlib.metadata
import importlib.resources
import ipaddress
import json
import logging
import secrets
import time
from contextlib import asynccontextmanager
from dataclasses import dataclass, replace
from typing import Callable

import httpx
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response
from pydantic import ValidationError

from .adapters.base import Adapter
from .alerts import AlertError, Alerts
from .bait import AddressBook
from .config import REGIONS, RegionConfig, Settings, load_settings
from .catalogue import CATALOGUE_HASH
from .feedback import FeedbackRequest, GitHubIssues, GitHubUnavailable, body_of, create_issue, labels_of, title_of
from .geo import BadPolygon, cells_for, validate_polygon
from .guarded import TRAVELTIME_ENDPOINTS, GuardRefused, Guarded, UpstreamError, traveltime, traveltime_hits
from .health import Health
from .limits import Limits, QuotaExceeded, RateLimiter, day_key
from .mailer import Mailer, NoMailer, PostmarkMailer
from .models import AlertAct, AlertCreate, AlertResend, AlertToken, SearchRequest, SearchResponse
from .notify import notify
from .service import Deps, Unavailable, UnknownRegion, lookup
from .session import MAX_TURNSTILE_TOKEN_CHARS, BadSession, VerifyUnavailable, check, issue, verify_turnstile
from .store import Store


def _version() -> str:
    try:
        return importlib.metadata.version("hah-listings")
    except importlib.metadata.PackageNotFoundError:
        return "unknown"


def _commit() -> str:
    """The commit deploy.sh deployed from: it writes hah_listings/BUILD (not in git) before copying."""
    try:
        text = importlib.resources.files("hah_listings").joinpath("BUILD").read_text("utf-8").strip()
    except (FileNotFoundError, OSError):
        return "unknown"
    return text[:40] or "unknown"


VERSION = _version()
COMMIT = _commit()

log = logging.getLogger("hah_listings")

PURGE_EVERY_S = 3600
BUSY_RETRY_S = 5


class _TooLarge(Exception):
    pass


def error(status: int, code: str, retry_after: int | None = None) -> JSONResponse:
    body: dict[str, object] = {"error": code}
    headers = {}
    if retry_after is not None:
        body["retryAfter"] = retry_after
        headers["Retry-After"] = str(retry_after)
    return JSONResponse(body, status_code=status, headers=headers)


class NoClientIp(Exception):
    """The request did not come through Cloudflare, so there is no caller address to trust."""


@dataclass(frozen=True)
class ClientIp:
    address: str  # as Cloudflare gave it
    key: str  # what quotas, rate limits and the session token are bound to


def ip_key(raw: str) -> str:
    """An IPv4 address as it is; an IPv6 address as its /64, which is what one customer holds."""
    try:
        address = ipaddress.ip_address(raw)
    except ValueError:
        return raw
    if address.version == 4:
        return str(address)
    if address.ipv4_mapped is not None:
        return str(address.ipv4_mapped)
    return str(ipaddress.ip_network((int(address) >> 64 << 64, 64)))


def client_ip(request: Request, dev: bool = False) -> ClientIp:
    """The caller as Cloudflare saw it. The socket peer is used in development mode only:
    behind the tunnel it is the tunnel, the same for every visitor."""
    forwarded = request.headers.get("cf-connecting-ip", "").strip()
    if forwarded:
        try:
            ipaddress.ip_address(forwarded)
        except ValueError:
            if not dev:
                raise NoClientIp() from None
        return ClientIp(forwarded, ip_key(forwarded))
    if not dev:
        raise NoClientIp()
    peer = request.client.host if request.client else "unknown"
    return ClientIp(peer, ip_key(peer))


def render(result: SearchResponse) -> bytes:
    """The response as JSON bytes, as JSONResponse would write it. Runs in a worker thread."""
    return json.dumps(result.model_dump(), ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode()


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
    if not s.turnstile_hostnames and not s.dev:
        log.warning(
            "HAH_LISTINGS_TURNSTILE_HOSTNAMES is not set: a Turnstile token solved on any site "
            "that uses this site key is accepted. Set it to the hostnames the widget runs on."
        )
    return s


def create_app(
    settings: Settings | None = None,
    *,
    deps: Deps | None = None,
    client: httpx.AsyncClient | None = None,
    clock: Callable[[], float] | None = None,
    guard: Guarded | None = None,
    mailer: Mailer | None = None,
) -> FastAPI:
    s = check_startup(settings or (deps.settings if deps else load_settings()))
    own_client = client is None
    http = client or httpx.AsyncClient()
    if deps is None:
        clock = clock or time.time
        store = Store(s.db, clock=clock, cache_keep_s=s.cache_stale_s, keep_s=s.log_retention_days * 86400)

        async def send_alert(title: str, message: str) -> bool:
            return await notify(s, title, message, client=http)

        deps = Deps(
            settings=s,
            store=store,
            limits=Limits(store, s, clock=clock),
            adapters=build_adapters(http, s),
            clock=clock,
            notify=send_alert,
            addresses=AddressBook(http, s.data_url, clock),
        )
    else:
        deps.settings = s
        clock = clock or deps.clock
    for adapter in deps.adapters.values():
        chain = getattr(adapter, "chain", None)
        if chain is not None:  # a scraping adapter's transports share the service's breakers, budgets and alerts
            chain.attach(deps.limits, deps.notify)
    # every call to TravelTime goes through this guard: our caps, the ledger, the record of answers
    tt_guard = guard or traveltime(deps.store, s, http, clock or deps.clock, deps.notify)
    health = Health(deps, GitHubIssues(s, http) if s.github_feedback_token else None)
    if mailer is None:
        mailer = PostmarkMailer(s.postmark_token, s.alerts_from, http, s.postmark_stream) if s.postmark_token else NoMailer()
    alerts = Alerts(deps, mailer)
    state = {"purged_at": 0.0}
    session_rate = RateLimiter(s.session_rate_per_10min, 600, clock)
    listings_rate = RateLimiter(s.listings_rate_per_min, 60, clock)
    listings_ip_rate = RateLimiter(s.listings_ip_rate_per_min, 60, clock)
    check_rate = RateLimiter(s.check_rate_per_min, 60, clock)
    feedback_hour = RateLimiter(s.feedback_ip_per_hour, 3600, clock)
    feedback_day = RateLimiter(s.feedback_ip_per_day, 86400, clock)
    alert_hour = RateLimiter(s.alert_ip_per_hour, 3600, clock)
    alert_day = RateLimiter(s.alert_ip_per_day, 86400, clock)
    alert_page_rate = RateLimiter(60, 60, clock)  # the alert page's view and actions, per client address
    lookups = asyncio.Semaphore(s.max_concurrent_lookups)

    def purge_if_due() -> None:
        now = clock()
        if now - state["purged_at"] >= PURGE_EVERY_S:
            state["purged_at"] = now
            deps.store.purge(now)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        purge_if_due()
        checks = asyncio.create_task(health.loop()) if s.health_checks and not s.dev else None
        runs = asyncio.create_task(alerts.loop()) if s.alerts_enabled and not s.dev else None
        yield
        for task in (checks, runs):
            if task is not None:
                task.cancel()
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
    app.state.alerts = alerts

    @app.exception_handler(RequestValidationError)
    async def invalid_request(request: Request, exc: RequestValidationError) -> JSONResponse:
        return error(400, "bad_request")

    @app.exception_handler(NoClientIp)
    async def no_client_ip(request: Request, exc: NoClientIp) -> JSONResponse:
        return error(400, "no_client_ip")

    @app.get("/healthz")
    async def healthz() -> dict:
        sources, transports = {}, {}
        for name, adapter in deps.adapters.items():
            chain = getattr(adapter, "chain", None)
            if chain is not None:
                transports[name] = chain.usable()
            if deps.limits.breaker_open(name):
                sources[name] = "open"
            elif not deps.limits.budget_ok(name):
                sources[name] = "budget"
            else:
                sources[name] = "ok"
        return {
            "ok": any(v == "ok" for v in sources.values()),
            "version": VERSION,
            "commit": COMMIT,
            "catalogue": CATALOGUE_HASH,
            "sources": sources,
            "transports": transports,
            # does each source still return homes? (health.py: visitors' answers, else a daily check)
            "health": await asyncio.to_thread(health.summary),
            "alerts": await asyncio.to_thread(alerts.summary),
        }

    @app.post("/v1/check")
    async def check_request(request: Request) -> JSONResponse:
        """Whether /v1/listings would take this body: the same checks, no session, no source asked.

        The live checks send it the requests the live app sends, so a service that would refuse
        them (an old deploy, a field added on one side only) is caught (docs/OPERATIONS.md).
        """
        ip = client_ip(request, s.dev).key
        wait = check_rate.hit(ip)
        if wait is not None:
            return error(429, "rate", wait)
        try:
            search = SearchRequest.model_validate_json(await read_body(request, s.max_body_bytes))
        except _TooLarge:
            return error(413, "too_large")
        except ValidationError:
            return error(400, "bad_request")
        try:
            region, _ = deps.region_adapters(search.region)
            await asyncio.to_thread(lambda: cells_for(validate_polygon(search.polygon, region, s), s))
        except UnknownRegion:
            return error(404, "unknown_region")
        except BadPolygon as exc:
            return error(400, exc.code)
        return JSONResponse({"ok": True})

    @app.post("/v1/session")
    async def session(request: Request) -> JSONResponse:
        # Before anything else is read or looked up: who is asking, and how often.
        ip = client_ip(request, s.dev)
        wait = session_rate.hit(ip.key)
        if wait is not None:
            return error(429, "rate", wait)
        try:
            body = json.loads(await read_body(request, s.max_body_bytes))
            token = body["turnstileToken"]
            if not isinstance(token, str) or not token:
                raise ValueError("turnstileToken")
        except _TooLarge:
            return error(413, "too_large")
        except Exception:
            return error(400, "bad_request")
        try:
            if len(token) > MAX_TURNSTILE_TOKEN_CHARS:
                raise ValueError("too long")
            token_hash = hashlib.sha256(token.encode()).hexdigest()  # raises on text that cannot be encoded
        except ValueError:
            return error(401, "turnstile")
        if deps.store.has_token(token_hash):
            return error(401, "turnstile")
        try:
            verified = await verify_turnstile(token, ip.address, s, http)
        except VerifyUnavailable:
            # No answer either way: the token is not recorded, so the visitor can try it again.
            return error(503, "verify_unavailable")
        # A definite answer uses the token up. Recording it here also settles a race between
        # two requests carrying the same token: only the first to record it gets a session.
        replayed = deps.store.seen_token(token_hash)
        if not verified or replayed:
            return error(401, "turnstile")
        session_token, expires_at, session_id = issue(ip.key, request.headers.get("user-agent", ""), s, clock())
        return JSONResponse(
            {"token": session_token, "expiresAt": expires_at, "lookupsLeft": deps.limits.session_left(session_id)}
        )

    @app.post("/v1/feedback")
    async def feedback(request: Request) -> JSONResponse:
        """ "Report a problem": a GitHub issue in the public repo (feedback.py)."""
        if not s.github_feedback_token:
            return error(503, "unavailable", 3600)
        ip = client_ip(request, s.dev)
        waits = [w for w in (feedback_hour.hit(ip.key), feedback_day.hit(ip.key)) if w is not None]
        if waits:
            return error(429, "rate", max(waits))
        day = day_key(clock())
        if deps.store.get("feedback:all", day) >= s.feedback_per_day:
            return error(429, "rate", int(86400 - clock() % 86400) + 1)
        try:
            req = FeedbackRequest.model_validate_json(await read_body(request, s.feedback_max_bytes))
        except _TooLarge:
            return error(413, "too_large")
        except ValidationError:
            return error(400, "bad_request")
        token = req.turnstileToken
        try:
            token_hash = hashlib.sha256(token.encode()).hexdigest()
        except ValueError:
            return error(401, "turnstile")
        if deps.store.has_token(token_hash):
            return error(401, "turnstile")
        try:
            verified = await verify_turnstile(token, ip.address, s, http)
        except VerifyUnavailable:
            return error(503, "verify_unavailable")
        if deps.store.seen_token(token_hash) or not verified:
            return error(401, "turnstile")
        try:
            number, url = await create_issue(s, http, title_of(req), body_of(req), labels_of(req))
        except GitHubUnavailable:
            return error(503, "unavailable", 300)
        deps.store.incr("feedback:all", day)  # only issues made count towards everyone's cap
        contact = (req.contact or "").strip() or None
        await asyncio.to_thread(deps.store.put_feedback, number, contact)
        where = f", {req.context.region}" if req.context.region else ""
        await deps.notify(
            f"Feedback #{number} ({req.kind}{where})",
            f"{url}" + (f"\nContact (private): {contact}" if contact else ""),
        )
        return JSONResponse({"issue": number, "url": url})

    async def human(token: str, ip: ClientIp) -> JSONResponse | None:
        """A Turnstile token, used once: None when it is good, else the error to answer."""
        try:
            token_hash = hashlib.sha256(token.encode()).hexdigest()
        except ValueError:
            return error(401, "turnstile")
        if deps.store.has_token(token_hash):
            return error(401, "turnstile")
        try:
            verified = await verify_turnstile(token, ip.address, s, http)
        except VerifyUnavailable:
            return error(503, "verify_unavailable")
        if deps.store.seen_token(token_hash) or not verified:
            return error(401, "turnstile")
        return None

    @app.get("/v1/alerts/regions")
    async def alert_regions() -> JSONResponse:
        """Which regions offer email alerts, and whether a slot is free (alerts.py)."""
        return JSONResponse(await asyncio.to_thread(alerts.regions), headers={"Cache-Control": "public, max-age=60"})

    @app.post("/v1/alerts")
    async def alert_create(request: Request) -> JSONResponse:
        """Set an alert: Turnstile, limits per address and for everyone, then a confirm email."""
        ip = client_ip(request, s.dev)
        waits = [w for w in (alert_hour.hit(ip.key), alert_day.hit(ip.key)) if w is not None]
        if waits:
            return error(429, "rate", max(waits))
        day = day_key(clock())
        if deps.store.get("alerts:created", day) >= s.alert_per_day:
            return error(429, "rate", int(86400 - clock() % 86400) + 1)
        try:
            req = AlertCreate.model_validate_json(await read_body(request, s.max_body_bytes))
        except _TooLarge:
            return error(413, "too_large")
        except ValidationError:
            return error(400, "bad_request")
        if not alerts.pools:
            return error(400, "unsupported_region")
        refused = await human(req.turnstileToken, ip)
        if refused is not None:
            return refused
        try:
            await alerts.create(req.email, req.request, req.link)
        except AlertError as exc:
            body: dict[str, object] = {"error": exc.code}
            if exc.frees_on:
                body["freesOn"] = exc.frees_on
            return JSONResponse(body, status_code=exc.status)
        except UnknownRegion:
            return error(400, "unsupported_region")
        except BadPolygon as exc:
            return error(400, exc.code)
        return JSONResponse({"status": "sent"}, status_code=202)

    @app.post("/v1/alerts/resend")
    async def alert_resend(request: Request) -> JSONResponse:
        """Mail an alert's link again. Always 202: it never says whether an address has an alert."""
        ip = client_ip(request, s.dev)
        waits = [w for w in (alert_hour.hit(ip.key), alert_day.hit(ip.key)) if w is not None]
        if waits:
            return error(429, "rate", max(waits))
        try:
            req = AlertResend.model_validate_json(await read_body(request, 4096))
        except (_TooLarge, ValidationError):
            return error(400, "bad_request")
        refused = await human(req.turnstileToken, ip)
        if refused is not None:
            return refused
        await alerts.resend(req.email)
        return JSONResponse({"status": "sent"}, status_code=202)

    async def _token_body(request: Request, model):
        ip = client_ip(request, s.dev)
        wait = alert_page_rate.hit(ip.key)
        if wait is not None:
            return None, error(429, "rate", wait)
        try:
            return model.model_validate_json(await read_body(request, 4096)), None
        except (_TooLarge, ValidationError):
            return None, error(400, "bad_request")

    @app.post("/v1/alerts/view")
    async def alert_view(request: Request) -> JSONResponse:
        req, refused = await _token_body(request, AlertToken)
        if refused is not None:
            return refused
        state_ = await asyncio.to_thread(alerts.view, req.token)
        return JSONResponse(state_) if state_ is not None else error(404, "ended")

    @app.post("/v1/alerts/act")
    async def alert_act(request: Request) -> JSONResponse:
        req, refused = await _token_body(request, AlertAct)
        if refused is not None:
            return refused
        state_ = await alerts.act(req.token, req.action)
        return JSONResponse(state_) if state_ is not None else error(404, "ended")

    @app.post("/v1/alerts/unsubscribe/{token}")
    async def alert_unsubscribe(token: str, request: Request) -> JSONResponse:
        """RFC 8058 one-click: a POST from the mail client. A GET (a link scanner) changes nothing."""
        ip = client_ip(request, s.dev)
        wait = alert_page_rate.hit(ip.key)
        if wait is not None:
            return error(429, "rate", wait)
        await alerts.unsubscribe(token)
        return JSONResponse({"status": "deleted"})

    @app.post("/v1/alerts/postmark")
    async def alert_postmark(request: Request) -> JSONResponse:
        """Postmark's bounce and spam-complaint webhook (basic auth: postmark / ADMIN_TOKEN): that address's alert goes."""
        expected = "Basic " + base64.b64encode(f"postmark:{s.admin_token}".encode()).decode()
        given = request.headers.get("authorization", "")
        if not s.admin_token or not secrets.compare_digest(given.encode(), expected.encode()):
            return error(403, "forbidden")
        try:
            body = json.loads(await read_body(request, 64 * 1024))
        except (_TooLarge, ValueError):
            return error(400, "bad_request")
        if not isinstance(body, dict):
            return error(400, "bad_request")
        kind, sub = body.get("RecordType"), body.get("Type")
        email = body.get("Email") or body.get("Recipient") or ""
        gone = (kind == "SpamComplaint" or (kind == "Bounce" and sub in ("HardBounce", "SpamComplaint", "BadEmailAddress"))
                or (kind == "SubscriptionChange" and body.get("SuppressSending") is True))
        forgot = gone and isinstance(email, str) and await asyncio.to_thread(alerts.forget_email, email)
        return JSONResponse({"forgot": bool(forgot)})

    @app.post("/v1/listings")
    async def listings(request: Request) -> Response:
        # The session comes first: without one, nothing else is read or done.
        ip = client_ip(request, s.dev).key
        scheme, _, token = request.headers.get("authorization", "").partition(" ")
        try:
            if scheme.lower() != "bearer":
                raise BadSession("missing")
            session_id = check(token.strip(), ip, request.headers.get("user-agent", ""), s, clock())
        except BadSession:
            return error(401, "session")
        waits = [w for w in (listings_rate.hit(session_id), listings_ip_rate.hit(ip)) if w is not None]
        if waits:
            return error(429, "rate", max(waits))
        try:
            search = SearchRequest.model_validate_json(await read_body(request, s.max_body_bytes))
        except _TooLarge:
            return error(413, "too_large")
        except ValidationError:
            return error(400, "bad_request")
        try:
            await asyncio.wait_for(lookups.acquire(), s.lookup_queue_s)
        except asyncio.TimeoutError:
            return error(503, "busy", BUSY_RETRY_S)
        try:
            await asyncio.to_thread(purge_if_due)
            result = await lookup(search, session_id, ip, deps)
            payload = await asyncio.to_thread(render, result)
        except UnknownRegion:
            return error(404, "unknown_region")
        except BadPolygon as exc:
            return error(400, exc.code)
        except QuotaExceeded as exc:
            return error(429, "quota", exc.retry_after)
        except Unavailable as exc:
            return error(503, "unavailable", exc.retry_after)
        finally:
            lookups.release()
        return Response(payload, media_type="application/json")

    def operator(request: Request) -> bool:
        """The operator's scripts carry ADMIN_TOKEN as a bearer token. Without one set, no one is."""
        given = request.headers.get("authorization", "")
        return bool(s.admin_token) and secrets.compare_digest(given.encode(), f"Bearer {s.admin_token}".encode())

    @app.get("/v1/traveltime/usage")
    async def traveltime_usage(request: Request) -> JSONResponse:
        if not operator(request):
            return error(403, "forbidden")
        if tt_guard is None:
            return error(503, "not_configured")
        calls = [{"at": t, "endpoint": e, "charged": c, "status": st, "outcome": o} for t, e, c, st, o in deps.store.api_calls("traveltime")]
        return JSONResponse({**tt_guard.usage(), "recent": calls})

    @app.post("/v1/traveltime/{endpoint:path}")
    async def traveltime_call(endpoint: str, request: Request) -> Response:
        """A TravelTime request, answered from the record when it was asked before, else sent if
        today's and this month's caps allow (guarded.py). Operator only, for now."""
        if not operator(request):
            return error(403, "forbidden")
        if tt_guard is None:
            return error(503, "not_configured")
        if endpoint not in TRAVELTIME_ENDPOINTS:
            return error(404, "unknown_endpoint")
        try:
            body = json.loads(await read_body(request, s.max_body_bytes))
        except _TooLarge:
            return error(413, "too_large")
        except ValueError:
            return error(400, "bad_request")
        if not isinstance(body, dict):
            return error(400, "bad_request")
        accept = "application/geo+json" if "geo+json" in request.headers.get("accept", "") else "application/json"
        try:
            ans = await tt_guard.call(endpoint, body, accept=accept, charge=traveltime_hits(body))
        except GuardRefused as exc:
            status = 400 if exc.reason == "bad_request" else 429
            return JSONResponse({"error": f"guard_{exc.reason}", "detail": exc.detail}, status_code=status)
        except UpstreamError as exc:
            return JSONResponse({"error": "upstream", "status": exc.status, "detail": exc.body[:300].decode("utf-8", "replace")},
                                status_code=502)
        except httpx.HTTPError:
            return error(502, "upstream")
        return Response(ans.body, media_type=ans.content_type,
                        headers={"X-Guard-Cached": "1" if ans.cached else "0", "X-Guard-Charged": str(ans.charged)})

    return app


def __getattr__(name: str):
    # `uvicorn hah_listings.app:app` builds the real app on first use; importing this module
    # (as tests do) does not need the secrets or the database.
    if name == "app":
        instance = create_app()
        globals()["app"] = instance
        return instance
    raise AttributeError(name)
