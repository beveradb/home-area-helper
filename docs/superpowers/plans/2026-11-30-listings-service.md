# Listings Service Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A small service on hf1 that returns homes for sale or to rent inside a polygon, from Redfin first, behind a Turnstile-issued session, with caching, quotas and a circuit breaker.

**Architecture:** FastAPI app in `listings/`, SQLite for cache and counters, one adapter per source behind a common interface. The app sends the result area clipped to the map view; the service covers it with fixed 0.05° cells, fetches missing cells from the first healthy source (at most 4 per request), caches per cell, and trims to the polygon on the way out.

**Tech Stack:** Python 3.12, uv, FastAPI, uvicorn, httpx, shapely, pytest, respx. Docker on hf1.

**Spec:** `docs/superpowers/specs/2026-11-30-listings-service-design.md` (read it first, including "Calls made after the builder review" and the decided open question).

This is plan 1 of 3. Plan 2 is the South Carolina region (`docs/roadmap/05-new-regions.md`); plan 3 is homes in the app. Realtor.com and RentCast adapters are the last tasks here and may ship after plan 3.

## Global Constraints

- Session token before anything else: `/v1/listings` does no work, cache read included, without a valid token.
- Never try to pass a challenge. HTTP 403, 429, or an HTML body where JSON was expected opens the source's breaker.
- No photo bytes are fetched or stored; `photo` is the source's URL.
- Every listing has `id`, `lat`, `lon`, `url`. All other fields are optional and omitted when unknown (never `null`).
- CI makes no live requests. Adapter tests use recorded fixtures under `listings/tests/fixtures/`.
- Secrets come from the environment only: `TURNSTILE_SECRET`, `SESSION_KEY`, `RENTCAST_KEY`, `NTFY_TOKEN`. Never logged.
- Client IP is `CF-Connecting-IP` when present, else the socket peer.
- All defaults below live in `listings/hah_listings/config.py` as one `Settings` dataclass, overridable by `HAH_LISTINGS_*` environment variables.

Defaults (copy exactly): cell size 0.05°; max cells per request 16; max upstream calls per request 4; request deadline 20 s; cache fresh 12 h, stale-if-error 7 days; session lifetime 30 min; session quota 30 upstream calls; per-IP 120 upstream calls a day; pacing 2 s per source with ±0.5 s jitter; daily budget Redfin 400, Realtor 200; RentCast 50 a month; breaker open for 1 h, then 6 h, then 24 h, reset after a success; source cap 350; max polygon vertices 2,000; max body 64 KB; log retention 14 days; CORS origins `https://homearea.info`, `http://localhost:5173`, `http://127.0.0.1:5173`, `http://localhost:4173`.

## Review Focus

1. A polygon with a hole: homes inside the hole are not returned (test in Task 2).
2. Two requests for overlapping views: the shared cells are fetched once (Task 4).
3. Source returns an HTML challenge page with HTTP 200: treated as a block, breaker opens, next source tried, no exception reaches the client (Tasks 3 and 4).
4. A session token replayed from another IP or after expiry: 401 (Task 5).
5. More than 4 cells missing: response has `partial: true`, and repeating the same request completes it without re-fetching cached cells (Task 4).

## File Structure

```
listings/
  pyproject.toml  Dockerfile  README.md  .dockerignore
  hah_listings/
    config.py     Settings and region config
    models.py     Listing, Filters, SearchRequest, SearchResponse (pydantic)
    geo.py        cells, canonical filters key, trim to polygon
    store.py      SQLite: cell cache, counters, breaker state, seen Turnstile tokens
    limits.py     quotas, pacing, budgets, breaker (uses store)
    session.py    Turnstile verify, HMAC session tokens
    notify.py     ntfy alerts
    service.py    lookup orchestration
    app.py        FastAPI routes, CORS, error mapping
    cli.py        `python -m hah_listings.cli probe <adapter>`
    adapters/base.py  redfin.py  realtor.py  rentcast.py
  tests/  (one test file per module, fixtures/)
```

---

### Task 1: Scaffold, models, config

**Files:** Create `listings/pyproject.toml`, `listings/hah_listings/{__init__,config,models}.py`, `listings/tests/test_models.py`; modify `.github/workflows/ci.yml` (add a `listings` job: `cd listings && uv run pytest`).

**Interfaces — Produces:**
- `Settings` (fields for every default above) and `load_settings() -> Settings`.
- `REGIONS: dict[str, RegionConfig]`; `RegionConfig(id, bbox, adapters: list[str], redfin_market: str | None, currency: str)`. One entry: `us-sc`, bbox `[-83.9, 31.6, -78.0, 35.7]` (state plus a 30-mile buffer), adapters `["redfin", "realtor", "rentcast"]`, `redfin_market="south-carolina"`, `currency="USD"`.
- `Filters(minPrice?, maxPrice?, minBeds?, maxBeds?, type?: "any"|"flats"|"houses")`.
- `Listing(id, lat, lon, url, source, price?, currency?, pricePeriod?: "month", beds?, baths?, type?: "house"|"flat"|"townhouse"|"land"|"other", address?, sqft?, lotSqft?, yearBuilt?, daysOnMarket?, status?, photo?, remarks?, units?: {minPrice?, maxPrice?, minBeds?, maxBeds?}, extra?: dict)`; serialises with `exclude_none=True`.
- `SearchRequest(region, channel: "buy"|"rent", polygon: GeoJSON Polygon dict, filters: Filters = Filters())`.
- `SearchResponse(source, fetchedAt, cached, partial, truncated, fields: list[str], attribution: {text, url}, listings)`.

- [ ] Tests: `test_listing_omits_unknown_fields` (dump of a minimal listing has exactly `id, lat, lon, url, source`); `test_request_rejects_unknown_channel`; `test_settings_env_override` (`HAH_LISTINGS_CELL_DEG=0.1`).
- [ ] Implement, run `cd listings && uv run pytest`, commit.

### Task 2: Geometry

**Files:** Create `listings/hah_listings/geo.py`, `listings/tests/test_geo.py`.

**Interfaces — Produces:**
- `validate_polygon(poly: dict, region: RegionConfig, s: Settings) -> shapely Polygon`; raises `BadPolygon(code)` with codes `outside_region`, `too_many_vertices`, `invalid`.
- `cells_for(poly, s) -> list[Cell]`, `Cell = tuple[int, int]` (`ix = floor(lon / cell)`, `iy = floor(lat / cell)`), only cells that intersect the polygon, ordered nearest the polygon's centroid first; raises `BadPolygon("too_wide")` above `max_cells`.
- `cell_ring(cell, s) -> list[tuple[lon, lat]]` (closed, 5 points) and `cell_bbox(cell, s)`.
- `filters_key(channel, f: Filters) -> str` (stable, order-independent, empty filters give `"buy|"`).
- `trim(listings, poly) -> list[Listing]` (point-in-polygon, holes respected, de-duplicated by `id`).

- [ ] Tests: hole excluded (`test_trim_respects_holes`); `test_cells_only_intersecting` (an L-shaped polygon skips the empty corner cell); `test_too_wide`; `test_outside_region`; `test_filters_key_stable`.
- [ ] Implement, test, commit.

### Task 3: Adapter interface and Redfin

**Files:** Create `adapters/base.py`, `adapters/redfin.py`, `tests/test_redfin.py`, `tests/fixtures/redfin_sale.json`, `redfin_rent.json`, `redfin_challenge.html`, `cli.py`.

**Interfaces — Produces:**
- `class Blocked(Exception)` (source refused or challenged), `class SourceError(Exception)` (anything else).
- `class Adapter(Protocol)`: `name: str`; `attribution: dict`; `async def search(self, channel, ring, bbox, filters, region) -> tuple[list[Listing], bool]` (second value: source cap reached).
- `RedfinAdapter(client: httpx.AsyncClient, s: Settings)`.

Redfin specifics (from the spec's spike; do not change the fixed parameters):
- Sale URL and rent URL exactly as in the spec. `poly` and `user_poly` both carry the cell ring, `lon lat` pairs joined by commas, percent-encoded (`%20`, `%2C`). `market` from `region.redfin_market`.
- Headers: a current desktop Chrome `User-Agent`, `Accept: application/json`, `Referer: https://www.redfin.com/`.
- Strip the `{}&&` prefix. Sale homes are `payload.homes[]` with `price.value`, `beds`, `baths`, `latLong.value.{latitude,longitude}`, `url` (a path; prefix `https://www.redfin.com`), `propertyId`, `streetLine.value`, `sqFt.value`, `lotSize.value`, `yearBuilt.value`, `dom.value`, `mlsStatus`, `listingRemarks`, `uiPropertyType`. Rent homes are `payload.homes[].homeData` (with `addressInfo.centroid.centroid`, `url`, `propertyId`) plus `rentalExtension` (`rentPriceRange.{min,max}`, `bedRange.{min,max}`); put ranges in `units` and the minimum in `price` with `pricePeriod="month"`.
- Filters: probe once with `cli.py` to confirm the sale parameter names (`min_price`, `max_price`, `min_beds`, `max_beds` are the expected ones) and record what was confirmed in `listings/README.md`. Apply filters again in code regardless.
- Photo: use the photo URL only if the search response itself carries a usable one; never make a second request for it. Record in the README what was found.
- HTTP 403 or 429, or a body that does not parse as JSON after stripping the prefix → `Blocked`. `resultCode != 0` → `SourceError`.
- `id` is `redfin:<propertyId>`.

- [ ] Record fixtures with `python -m hah_listings.cli probe redfin --save tests/fixtures` run **from hf1** (`ssh homefanless1local`), at most 4 requests, 5 s apart. Trim each fixture to 5 homes.
- [ ] Tests: `test_sale_maps_fields`; `test_rent_maps_ranges`; `test_html_body_is_blocked`; `test_429_is_blocked`; `test_cap_reported` (350 homes → `True`); `test_request_shape` (respx asserts `market=south-carolina`, both ring parameters, browser UA).
- [ ] Implement, test, commit.

### Task 4: Store, limits, lookup

**Files:** Create `store.py`, `limits.py`, `notify.py`, `service.py`, tests for each.

**Interfaces — Produces:**
- `Store(path)`: `get_cell(region, key, cell) -> CachedCell | None` (`listings, source, fetched_at, capped`); `put_cell(...)`; `incr(counter, window_key, by=1) -> int`; `get(counter, window_key) -> int`; breaker state get/set; `seen_token(hash) -> bool` (records it); `purge(now)` (cache older than 7 days, counters and logs older than 14 days).
- `Limits(store, s, clock, sleep)`: `charge(session_id, ip, n)` raises `QuotaExceeded(retry_after)`; `async pace(source)`; `budget_ok(source) -> bool`; `breaker_open(source) -> bool`; `record_block(source)`; `record_success(source)`.
- `notify(s, title, message)`: POST to `https://notify.beveradb.com/homelab-andrew` with `Authorization: Bearer $NTFY_TOKEN` and an explicit `User-Agent`; a no-op without the token; never raises. Read `~/Projects/beveradb/home-servers-config/docs/ntfy-notifications.md` for quiet-hours headers.
- `async lookup(req, session_id, ip, deps) -> SearchResponse`.

Lookup rules:
1. Validate, compute cells and `filters_key`.
2. Fresh cached cells are used as they are. For missing or stale cells, in order, up to 4: charge one unit, pick the first adapter in the region's list whose breaker is closed and budget unspent, `pace`, `search`. `Blocked` → `record_block`, notify, try the next adapter for this cell. Success → `put_cell`, `record_success`.
3. A missing cell with no adapter available: use a stale entry (under 7 days) if there is one; otherwise it stays missing.
4. Stop fetching at the 20 s deadline or after 4 upstream calls. `partial = True` if any intersecting cell is still missing and could be fetched by repeating the request. If no cell at all could be served and none is fetchable, raise `Unavailable(retry_after)`.
5. `truncated = True` if any used cell was capped. `source` is the source of the most cells used; `fetchedAt` the oldest used cell; `cached = True` if no upstream call was made.
6. Trim to the polygon, apply filters, compute `fields` as the optional field names present on at least one listing.
7. Log one line per lookup: time, ip, session id, cells used, cells fetched, source, count.

- [ ] Tests (fake adapters, fake clock, in-memory store): `test_overlapping_views_fetch_shared_cells_once`; `test_partial_then_complete` (9 missing cells: three requests, 4 + 4 + 1 upstream calls, last has `partial=False`); `test_blocked_falls_through_and_opens_breaker` (breaker durations 1 h, 6 h, 24 h, reset on success); `test_stale_served_when_all_sources_down`; `test_unavailable_when_nothing`; `test_quota_charged_per_upstream_call_not_for_cache_hits`; `test_budget_spent_skips_source`; `test_filters_applied_after_fetch`; `test_fields_lists_present_optionals`.
- [ ] Implement, test, commit.

### Task 5: Sessions and HTTP API

**Files:** Create `session.py`, `app.py`, `tests/test_session.py`, `tests/test_app.py`.

**Interfaces — Produces:**
- `async verify_turnstile(token, ip, s, client) -> bool` (POST `https://challenges.cloudflare.com/turnstile/v0/siteverify`; requires `success` and, when `s.turnstile_hostnames` is set, a matching `hostname`).
- `issue(ip, ua, s, now) -> tuple[token, expires_at, session_id]`; `check(token, ip, ua, s, now) -> session_id` raising `BadSession`. Token: base64url of `session_id.expiry.hmac_sha256(SESSION_KEY, session_id|expiry|ip|sha256(ua))`.
- Routes: `GET /healthz` → `{ok, sources: {name: "ok"|"open"|"budget"}}` (no auth; no upstream calls). `POST /v1/session` `{turnstileToken}` → `{token, expiresAt, lookupsLeft}`; a Turnstile token seen before → 401. `POST /v1/listings` with `Authorization: Bearer <token>`.
- Error bodies: `{error: code, retryAfter?}` with 400 (`BadPolygon` codes, `unknown_region` is 404), 401 `session`, 429 `quota`, 503 `unavailable`, 413 for bodies over 64 KB.

- [ ] Tests: `test_listings_requires_session` (no token → 401 and the fake adapter is never called); `test_token_bound_to_ip` ; `test_token_expires`; `test_turnstile_token_single_use`; `test_cors_allows_only_configured_origins`; `test_region_without_adapters_404`; `test_body_too_large_413`; `test_healthz_shape`.
- [ ] Implement, test, commit.

### Task 6: Container and deployment to hf1

**Files:** Create `listings/Dockerfile`, `.dockerignore`, `README.md`; modify `docs/OPERATIONS.md`; in `~/Projects/beveradb/home-servers-config` (its own branch and PR): the Compose service and docs.

- [ ] Dockerfile: `python:3.12-slim`, uv, non-root user, `uvicorn hah_listings.app:app --host 0.0.0.0 --port 8080 --proxy-headers`, SQLite at `/data/listings.sqlite` (a named volume), a `HEALTHCHECK` on `/healthz`.
- [ ] Read `home-servers-config` (`CLAUDE.md`, `docs/services.md`, the Compose file hf1 uses, how the old `homeareainfo` service and the tunnel ingress were defined) and follow its conventions for adding a service, `restart: unless-stopped`, memory limit 256 MB.
- [ ] Secrets in hf1's `.env` for that Compose project: generate `SESSION_KEY` (32 random bytes, on hf1, never printed); `NTFY_TOKEN` per the ntfy doc; `TURNSTILE_SECRET` from the widget below.
- [ ] Cloudflare (personal account; `PERSONAL_CLOUDFLARE_API_TOKEN` and `_ACCOUNT_ID` are in the Mac's shell): create a Turnstile widget "homearea listings", mode managed, hostnames `homearea.info` and `localhost`; add tunnel ingress `listings.homearea.info → http://<service>:8080` and its DNS record. If the token lacks a permission, deploy with Cloudflare's always-pass test keys, bind the service to the tunnel only, and list the missing step in the hand-back.
- [ ] Verify from the Mac: `curl https://listings.homearea.info/healthz` is `ok`; `/v1/listings` without a token is 401; one real lookup with a session obtained using the test or real key returns homes inside a Charleston polygon.
- [ ] Commit, and note the deployed image and how to redeploy in `docs/OPERATIONS.md`.

### Task 7: Realtor.com and RentCast adapters

**Files:** Create `adapters/realtor.py`, `adapters/rentcast.py`, tests and fixtures.

- [ ] `RealtorAdapter`: HomeHarvest pinned to the current release, run in a thread, `location` as "lat,lon" with a radius covering the cell bbox if the library supports it, else the nearest ZIP; map its dataframe columns; any HTTP error or empty-with-error → `Blocked`. Probe once from hf1; if blocked on first contact, keep the adapter, leave it out of `us-sc`'s list, and say so in the README.
- [ ] `RentCastAdapter`: `GET https://api.rentcast.io/v1/listings/sale` or `/rental/long-term` with `latitude`, `longitude`, `radius` (miles, covering the cell), `status=Active`, `limit=500`, header `X-Api-Key`. `url` is `https://www.google.com/search?q=<address>`. Disabled (skipped silently) without `RENTCAST_KEY`. Monthly budget counter.
- [ ] Tests from fixtures for field mapping, blocking and the disabled case; commit.

## Self-review notes

- Spec's "split in four at the cap" is replaced by fixed cells plus `truncated`, following the decided open question (cells are already small; filters reduce counts). Revisit if capped cells are common in logs.
- The WAF pre-clearance rule is explicitly later hardening and has no task.
