# Analytics, monitoring and feedback (lane B) — 2026-12-13

**Project:** home-area-helper (homearea.info)   **Branch/commit:** main (PRs #147, #148, #155)   **Status:** done; numbers start accruing; two health-check items open

## Summary
Lane B of three parallel sessions (`docs/handoff/2026-12-13-coordination.md`, `…-analytics-feedback-handoff.md`),
coordinated by a lead session. Goal: find out whether real people use the site and how, give them a
low-friction way to report problems, and make broken homes sources reach Andrew within a day.
Everything in the handoff's "Done when" is in place except the weekly summary (no data yet):
cookieless analytics live (2.53.0), Search Console verified with sitemap, a daily per-source health
check on hf2 (listings 0.27.0), and "Report a problem" → GitHub issues (2.58.0 / listings 0.28.0),
verified end to end (test issue #160, closed).

## What changed
- **#148 (app 2.53.0)**: `app/src/analytics.ts`. Cloudflare Web Analytics beacon plus hand-built GoatCounter
  `/count` requests, only on `homearea.info` and never under `navigator.webdriver`. Events (each `name/<region>`):
  region, link-opened, search, search-none, homes, homes-empty, homes-failed, listing, portal,
  saved, shared, help/<sheet>, error/<kind>. Hooks live in store.ts and homes/controller.ts, with onClick one-liners in
  ListingsSheet, HomesSheet and HomesFallback. CSP: + static.cloudflareinsights.com (script), cloudflareinsights.com and
  homearea.goatcounter.com (connect). `sitemap.xml`/`robots.txt` are written from REGIONS (`sitemap.ts`,
  test; `UPDATE_SITEMAP=1`). Wording "Free. No sign-up. No cookies." / "We count visits, never what
  you search for. No cookies, nothing personal." in intro.ts, InfoSheet, ListingsSheet, README and PRODUCT.md.
  `docs/ANALYTICS.md` added. CLAUDE.md now lists the analytics hosts (Andrew approved).
- **#147 (listings 0.27.0)**: `hah_listings/health.py`, a daily check per source (RentCast weekly).
  Visitors' recent homes (`source_homes` table) count as evidence; otherwise one cell at a city spot (`PROBES`).
  It follows the visitor's lock, pace, budget and breaker, but writes no cache and charges no quota. Two failures 3 h
  apart → one ntfy alert, and recovery → one more. No checks 06:00–07:30 UTC (the live checks' window). `/healthz` → `health`.
- **#155 (app 2.58.0, listings 0.28.0)**: `POST /v1/feedback` (`feedback.py`) and `app/src/feedback/`
  (FeedbackSheet, ReportLink, FeedbackFrom). Entry points: How this works (both), HomesFallback, the homes
  status block (no homes / check failed / interactive), CheckSheet ("Why here?"), place-search no-match,
  Areas "Nowhere matches yet". Also: the `homes-check-slow/<region>` event (homes/turnstile.ts, Andrew approved),
  HomeQ probed for rentals, and the CF beacon token moved to `app/src/cfBeaconToken.ts`.
- **Outside the repo**:
  - Search Console `sc-domain:homearea.info` added on **andrew.d.beveridge@gmail.com** (DNS TXT
    `google-site-verification=…` on Cloudflare; don't remove it); sitemap submitted (pending).
  - Cloudflare RUM site for homearea.info (site tag 9960a494…).
  - GoatCounter site `homearea` (account beveradb.goatcounter.com, andrew@beveridge.uk); read token `GOATCOUNTER_TOKEN` in the repo `.envrc`.
  - Fine-grained GitHub token (Issues rw, this repo, expires 2027-12-12) in hf2 `homearea-listings.env` as `GITHUB_FEEDBACK_TOKEN`.
  - Labels feedback, broken, idea and refresh (the last for lane A).
  - home-servers-config: image tag homearea-listings 0.3.2 → 0.27.0 → 0.28.0 (box and repo).
  - Listings deployed twice (0.27.0, 0.28.0) via `HAH_HF2_HOST=homefanless2 sh listings/deploy.sh`.

## Decisions & rationale
- Andrew: cookieless aggregate counts, no search contents; **count everyone** (no DNT/GPC opt-out);
  the shorter wording; feedback contact **private to him** (ntfy + DB 90 days, never in the issue);
  GSC on his personal Gmail; add `homes-check-slow`.
- GoatCounter requests are built in our code, not loaded with `count.js`: that controls exactly what is sent
  (count.js sends `location.search`) and keeps script-src narrow.
- The health check lives inside the listings service (lead's suggestion): it uses its own sources, budgets and
  cache, and keeps GitHub IPs off the portals.
- Lead's rule followed: the service deploys before the app PR merges.

## Learnings / gotchas
- CF's `beacon.min.js` strips query and `#…` from `location`/`referrer` itself (checked in source).
- The plain `CLOUDFLARE_API_TOKEN` can't create RUM sites or read the homearea DNS: use `CLOUDFLARE_WRITE_ALL_TOKEN`.
- The gsc-server MCP's OAuth client is in the Nomad Karaoke GCP project, where the **Site Verification
  API is disabled**. Verify through the Search Console UI plus a DNS TXT record instead. Personal-account
  GSC token: `~/.config/homearea/gsc-token.json` (webmasters + siteverification scopes).
- GoatCounter API dates must be RFC 3339, with `Content-Type: application/json`; it processes hits in batches.
- **GitGuardian's GitHub app ignores `.gitguardian.yaml`**: incident 43162811 (the public CF beacon token) fails
  every PR's GitGuardian check until Andrew dismisses it in the dashboard. It doesn't block merging (main isn't protected).
- A fine-grained PAT's value is in `input#new-access-token` (not innerText). Moving it via `navigator.clipboard`
  → `pbpaste | ssh` kept it out of the transcript.
- The three lanes share the e2e ports (4317, 8797): a parallel run can kill your servers mid-run, or serve another
  worktree's build. Re-run when the ports are free.
- `git add -A` in a worktree swept an unrelated uncommitted edit into a commit (fixed); stage paths explicitly.
- The first health round: 24 ok; HomeQ "failing" only because it was asked for homes to buy (fixed in 0.28.0, rechecks at the next retry);
  **Goplaceit times out** from hf2 and from the Mac (real; Portal Inmobiliario covers Chile).

## Open threads & next steps
- **Andrew**: dismiss GitGuardian incident 43162811 (false positive).
- Goplaceit: if its retry fails, Andrew gets "No homes from goplaceit". Investigate the adapter (timeout).
  Confirm HomeQ shows `ok` via `/healthz` after its retry.
- First real numbers: GoatCounter (`stats/hits`), CF GraphQL `rumPageloadEventsAdaptiveGroups`, GSC
  searchAnalytics (personal token). **Summaries are on request** (Andrew, 2026-12-13: no scheduled task):
  when he asks a session for "a homearea usage summary", follow docs/ANALYTICS.md, "A usage summary, on request".
  `/setup-test` is a test hit in GoatCounter.
- Follow-up suggested by lane C: "Still checking…" a few seconds into the homes person check.
- Lane C reviews the "Report a problem" placements in its UX audit.
- Not done: live-checks reading `/healthz` → `health` (optional; the service alerts by itself).

## Related docs
- `docs/ANALYTICS.md`, `docs/OPERATIONS.md` (Listings: health checks, "Report a problem"), `listings/README.md` (secrets)
- `docs/handoff/2026-12-13-analytics-feedback-handoff.md`, `…-coordination.md`
- Lane records the same day: `2026-12-13-data-refresh-automation.md`, `2026-12-13-ux-audit.md`
