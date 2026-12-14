# Home alerts Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Email alerts for new homes in a drawn area: set from the homes sheet, double opt-in, a daily
email of new homes, keep/stop from every email, slots per pool, budgets that can't starve the map.

**Architecture:** Inside the listings service (FastAPI + SQLite on hf2): `alerts.py` (store tables,
pools, admission, lifecycle, the daily run), `mailer.py` (Postmark), `alert_mail.py` (email
content), routes in `app.py`. The run reuses `service._fill` per cell through a system caller
(`Caller`) that skips visitor quotas and per-request caps but has its own per-source day cap. App:
`app/src/alerts/` (client, the form in the homes sheet, the `/alerts` page) and a getter on the homes
controller for the alert's area.

**Tech Stack:** Python 3.12, FastAPI, httpx, pydantic, pytest; React + TypeScript, Vitest,
Playwright.

**Spec:** `docs/superpowers/specs/2026-12-13-home-alerts-design.md`

## Global Constraints

- Pools (`ALERT_POOLS` in `config.py`): `us` = all `us-*` + `ca` + `ca-on`, 10 slots, its cells/day =
  25% of Redfin's budget (100); every other region with a day-budgeted first source: 3 slots,
  25% of that source's budget (City24: 2 slots). No pool: regions whose only sources are
  month-budgeted. Excluded from alert runs: `rentcast`, `portalinmobiliario`.
- Per-source hard cap per UTC day: counter `alerts:<source>` < 25% of its day budget, and skip when
  the source's own day budget is > 50% used.
- Unconfirmed alert lives 48 h; active 30 days from confirm/keep; reminder 3 days before the end; a
  last email on lapse; rows deleted (not flagged) on end.
- One alert per email (lower-cased, trimmed). Create limits: 3/hour and 5/day per client address,
  30/day for everyone. Resend: 1/hour per email.
- Tokens: `<alert id>.<hmac-sha256(SESSION_KEY-derived alerts key, id) hex[:32]>` in the URL fragment
  `https://homearea.info/alerts#<token>`.
- Sender `homearea.info alerts <alerts@homearea.info>`; `POSTMARK_TOKEN` secret; stream `outbound`;
  tracking off. `List-Unsubscribe: <https://listings.homearea.info/v1/alerts/unsubscribe/<token>>,
  <mailto:feedback@homearea.info?subject=unsubscribe>` and `List-Unsubscribe-Post: List-Unsubscribe=One-Click`.
- Daily email only when there's something new; at most 10 homes listed, count says how many.
- Copy: "Email me new homes here"; full: "All email alerts here are taken; one frees on {date}.";
  privacy line in the spec ("Privacy words").
- Events (Andrew OK'd): `alert-offered`, `alert-set`, `alert-full`, `alert-confirmed`, `alert-kept`,
  `alert-stopped`, each `name/<region>`.
- Feature switch `alerts_enabled` (env `HAH_LISTINGS_ALERTS_ENABLED`), default False until turned on
  on hf2: off → `/v1/alerts/regions` answers `{}` and creating answers `unsupported_region`.
- No live network or email in tests.

## Review Focus

- An email address in a different case or with spaces is the same address (one alert each): test.
- A token for a deleted alert, a tampered token, or garbage: "ended", never a 500: test.
- A GET of the unsubscribe URL (link scanners) changes nothing; only POST deletes: test.
- A cell left out of a run (budget/reserve/paused) never makes its old homes "new" later: test.
- Two alerts with the same area and filters cost one fetch per cell; with different upstream
  filters, two: test.

---

### Task 1: Pools, the system caller and the per-source alert cap (listings)

**Files:** Modify `listings/hah_listings/config.py`, `listings/hah_listings/service.py`; Test
`listings/tests/test_alert_pools.py`, `listings/tests/test_service.py`.

**Interfaces — Produces:**
- `config.AlertPool(id: str, regions: tuple[str,...], slots: int, cells_per_day: int, tz: str)`;
  `config.ALERT_POOLS: dict[str, AlertPool]`; `config.pool_for(region_id) -> AlertPool | None`;
  `config.ALERT_EXCLUDED = ("rentcast", "portalinmobiliario")`; Settings: `alerts_enabled: bool = False`,
  `alert_share: float = 0.25`, `alert_reserve: float = 0.5`, `postmark_token` secret (`POSTMARK_TOKEN`),
  `alerts_from`, `alerts_site = "https://homearea.info"`, `alerts_service = "https://listings.homearea.info"`.
- `service.Caller(system: bool, allow: Callable[[str], bool])`; `_Run.caller: Caller | None`,
  `_Run.deadline_s: float`, `_Run.max_calls: int`; `service.fill_cells(region_id, channel, filters,
  cells, caller, deps) -> dict[Cell, CachedCell]` (no quotas charged, deadline 600 s, no call cap).
- `Limits.alert_ok(source) -> bool`, `Limits.alert_spend(source)`.

- [ ] Tests: every pool's worst case ≤ 25% of each budget it touches; `pool_for("us-tx").id == "us"`,
  `pool_for("ca").id == "us"`, `pool_for("nl").slots == 3`, `pool_for("gb") is None`; a system
  `fill_cells` charges no session/IP quota, fills 16 cells (more than `max_upstream_calls`), skips
  excluded sources, stops asking a source when `alerts:<source>` hits its 25% cap or when the
  source's day budget is over 50% used; a visitor lookup is unchanged (existing tests pass).
- [ ] Implement; run `cd listings && uv run pytest -q`; commit.

### Task 2: Alerts store, admission and lifecycle (listings)

**Files:** Create `listings/hah_listings/alerts.py`; Modify `store.py` (schema + purge); Test
`listings/tests/test_alerts.py`.

**Interfaces — Produces:** `alerts.Alerts(deps, mailer)` with
`create(email, request: SearchRequest, link: str | None) -> Created | Full | Exists`,
`view(token) -> dict | None`, `act(token, action) -> dict | None`, `unsubscribe(token) -> bool`,
`resend(email) -> None`, `regions() -> dict[str, dict]`, `token_for(alert_id) -> str`,
`expire_due(now)`, `run_region(region_id)`, `run_due()`, `loop()`, `summary() -> dict`.
Tables `alerts`, `alert_cells (alert, ix, iy, key, seeded)`, `alert_seen (alert, source, id)`.

- [ ] Tests: admission (slot count, distinct `(cell, key)` sum ≤ cells_per_day, Canada counted in
  `us`, `freesOn` = earliest expiry, pending counts); one alert per normalised email; 48 h pending
  expiry deletes; confirm → active 30 days + seeds in the background; keep extends 30 days from now;
  delete removes rows from all three tables; bad/tampered token → None.
- [ ] Implement; run tests; commit.

### Task 3: Mailer and email content (listings)

**Files:** Create `listings/hah_listings/mailer.py`, `listings/hah_listings/alert_mail.py`; Test
`listings/tests/test_alert_mail.py`.

**Interfaces — Produces:** `mailer.Mailer` protocol `async send(to, subject, html, text, headers) -> bool`;
`PostmarkMailer(token, sender, client)`; `FakeMailer` (in tests/fakes.py) recording messages.
`alert_mail.confirm(...)`, `new_homes(...)`, `ending(...)`, `ended(...)`, `manage_link(...)` → `(subject, html, text)`.

- [ ] Tests: Postmark request body (From, To, Subject, HtmlBody, TextBody, MessageStream, Headers incl.
  List-Unsubscribe(-Post), TrackOpens false, TrackLinks None) via httpx MockTransport; a 4xx returns
  False and notifies once; content: subject "3 new homes to rent in your area", ≤10 homes, links to
  listings, keep/stop links with fragment tokens, prices formatted with currency, HTML-escaped text.
- [ ] Implement; run; commit.

### Task 4: The daily run (listings)

**Files:** Modify `alerts.py`; Test `test_alerts.py`.

- [ ] Tests: run fills every cell via `fill_cells`, emails only homes in seeded cells not seen before,
  seeds unseeded cells silently, skips email when nothing new, records `last_run`; cell left out →
  not seeded, its homes not emailed next time it's filled; overlapping alerts share fetches; reminder
  at 3 days, lapse email + deletion at 30; runs once per region per local day at ≥07:00 region tz;
  three days with an unfilled cell → one ntfy; mailer failure → ntfy, alert kept.
- [ ] Implement; run; commit.

### Task 5: HTTP routes and webhook (listings)

**Files:** Modify `app.py`, `README.md`; Test `listings/tests/test_alerts_app.py`.

Routes per spec "API" plus `POST /v1/alerts/postmark` (basic auth `ADMIN_TOKEN`, bounce/spam
complaint → delete the alert for that email). `/healthz` gains `alerts`. Lifespan starts
`alerts.loop()` when enabled and not dev.

- [ ] Tests: create (turnstile used once, limits, full 409 with freesOn, exists 409, unsupported
  region 400, too_wide 400), view/act/unsubscribe POST-only, GET unsubscribe → 405, resend always
  202, regions map, webhook auth + delete, `alerts_enabled=False` paths.
- [ ] Implement; bump `listings/pyproject.toml` minor; run all listings tests; commit.

### Task 6: App — client, controller getter, form in the homes sheet

**Files:** Create `app/src/alerts/client.ts`, `app/src/alerts/AlertForm.tsx`, `app/src/alerts/alerts.css`;
Modify `app/src/homes/controller.ts` (`alertArea()`), `app/src/homes/ListingsSheet.tsx`,
`app/src/analytics.ts` (events); Tests `app/src/alerts/*.test.ts(x)`, `controller.test.ts`.

**Interfaces:** `alertArea(): { request: LookupRequest; whole: boolean } | null` (whole area if its
bbox spans ≤ MAX_CELLS cells, else the area clipped to the view if that fits, else null);
`createAlert(base, {turnstileToken, email, request, link})`, `alertRegions(base)`,
`viewAlert(base, token)`, `actAlert(base, token, action)`.

- [ ] Tests: client status mapping (202 sent, 409 full/exists, 429 rate, 401 check, 400 bad); form
  shows the search summary, sends, shows "Check your email…", full line with date; button hidden in
  regions without a pool; 44 px controls.
- [ ] Implement; `npm test`; commit.

### Task 7: App — the `/alerts` page, privacy words, e2e

**Files:** Create `app/src/alerts/AlertPage.tsx`; Modify `app/src/main.tsx` (render the page on
`/alerts`), `app/src/components/InfoSheet.tsx`, `app/e2e/stub-listings.mjs`; Create
`app/e2e/alerts.spec.ts`.

- [ ] Tests: page states (pending → Confirm, active → Keep/Stop, ended/bad token), actions call the
  service with the token in the body, the token never in a URL; e2e: set an alert from the homes sheet
  with the stub, open `/alerts#<token>`, confirm, stop.
- [ ] Implement; `npm test` and `npx playwright test`; commit.

### Task 8: Docs and ship

`docs/OPERATIONS.md` (alerts: settings, pools, Postmark, webhook, stopping), `PRODUCT.md`,
`DESIGN.md`, `docs/ANALYTICS.md`, `docs/DATA-SOURCES.md` (availability), session record; deploy
listings to hf2 (tell lead), turn on, real e2e with Andrew's address, DMARC header check, app PR.
