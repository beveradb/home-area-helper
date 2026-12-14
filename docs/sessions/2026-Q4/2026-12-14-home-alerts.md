# Email alerts for new homes (lane E) — 2026-12-13/14

**Project:** home-area-helper (homearea.info)   **Branch/commit:** main (PR #173; polish PR after it)   **Status:** live, verified end to end

## Summary
Lane E of round two (`docs/handoff/2026-12-13-round2-coordination.md`, `…-home-alerts-handoff.md`),
coordinated by the lead session. Someone who has found their areas can now ask, under the homes, to be
emailed when a new home that fits is listed there: no account, double opt-in, one email a day only when
something is new, one click to keep or stop. Design `docs/superpowers/specs/2026-12-13-home-alerts-design.md`,
plan `docs/superpowers/plans/2026-12-14-home-alerts.md`. Shipped as app 2.64.0 / listings 0.29.0 (#173),
then 2.64.1 / 0.29.1 (summary wording, one mail retry).

## Andrew's decisions (brainstorm, 2026-12-13)
- Coverage may be patchy: alerts only where we can carry them. GB wanted "ideally", not blocking (no GB
  homes source; an alerts-only fetch for its 3 slots is the next step).
- **Slots**: a few per region (3), claimed by setting an alert, released after ~a month unless renewed.
  Full: plain "All alerts here are taken; one frees on …", no waiting list. Paying for alerts may come later.
- **Postmark**, a new account for homearea (he uses it elsewhere). Approach A: inside the listings service;
  links to pages on homearea.info. OK'd the six `alert-*` events. Gave permission to sign up accounts as
  admin@homearea.info (Cloudflare catch-all → his Gmail) and to edit homearea.info DNS.

## What changed
- **listings 0.29.0** — `alerts.py` (pools via `config.alert_pools`: regions sharing a source share slots;
  US + Canada 10, Ireland + NI 6, others 3, Estonia 2; admission by slots and a day's allowance of distinct
  `(cache key, cell)`; lifecycle 48 h pending / 30 days / reminder 3 days before / ended email / rows deleted;
  daily run from 07:00 in the pool's zone; "new" seeded per cell and per source; possible bait left out),
  `mailer.py` (Postmark, tracking off, error text never kept), `alert_mail.py` (email words), routes in `app.py`
  (create behind Turnstile and limits, view/act by token in the body, RFC 8058 one-click POST, resend,
  regions, Postmark webhook), `service.Caller` + `fill_cells` (system caller: no visitor quota or per-request
  cap; `Limits.alert_ok`: < 25% of a source's day for alerts and ≤ 50% of the budget used; RentCast and Portal
  Inmobiliario never), `/healthz` → `alerts` incl. `share` per source.
- **app 2.64.0** — `alerts/AlertForm.tsx` in the homes sheet, `alerts/AlertPage.tsx` at `/alerts#<token>`
  (`main.tsx`), `controller.alertArea()` (whole area if it fits one request, else the part in view),
  privacy paragraph in How this works, events, e2e stub endpoints + `e2e/alerts.spec.ts`.
- Docs: OPERATIONS (alerts runbook), listings README, PRODUCT, DESIGN, ANALYTICS, DATA-SOURCES, roadmap.

## Accounts and infrastructure
- Postmark account `homearea` (admin@homearea.info), auto-approved; server "homearea alerts" (21380947),
  tracking off; webhook 26621129 (bounce, spam complaint, subscription change → `/v1/alerts/postmark`,
  basic auth postmark/ADMIN_TOKEN). Credentials `POSTMARK_*` in the main clone's `.envrc`.
- DNS: DKIM TXT `20261214034043pm._domainkey.homearea.info` added; Return-Path `pm-bounces` CNAME already
  existed (Andrew's personal Postmark account); SPF and DMARC (`p=reject`) untouched.
- hf2 env: `POSTMARK_TOKEN`, `HAH_LISTINGS_ALERTS_ENABLED=1`. home-servers-config image tag 0.29.0 (fe4954c).
- Postmark's retention can't be shortened without its paid add-on: the privacy words say 45 days.

## Verification (2026-12-14, production)
- Charleston search on homearea.info → Show homes: real Turnstile, 48 rentals from Redfin (visitor lookups
  unchanged). "Email me new homes here" → admin@homearea.info → confirm email in Gmail's inbox.
- **DMARC gate:** raw headers show `dkim=pass header.i=@homearea.info header.s=20261214034043pm`,
  `dmarc=pass (p=REJECT)` at Cloudflare's hop and at Gmail; SPF pass via pm-bounces.
- `/alerts#…:confirm` opened (nothing changed), Confirm → active until 13 January 2027; seeding used the
  visitor's cached cell (0 alert calls, 48 homes seen); the first daily run set `last_day` with no email.
  This alert is left running (one US slot) so a real daily email arrives when something new is listed.
- The first send failed with a Postmark `ConnectError` from hf2 (a blink; GitHub timed out at the same
  moment); the service answered 503 and kept nothing; a retry worked. 0.29.1 retries once on ConnectError.

## Review
Local review found 6, all fixed before merge: fallback source flooding "new" (cells now compared only with
the source that seeded them), Postmark error text (names the address) in logs/ntfy, `exists` as a
membership oracle (now the same 202, its link mailed), `decodeURIComponent` crash, two orphan-row cases.

## Open / next
- GB alerts: an alerts-only Rightmove/Zoopla fetch sized for 3 slots (Andrew wants GB ideally).
- Paid alerts (Andrew: "a future version").
- Postmark: expect the $15/mo Basic plan once slots fill (free tier: 100 emails a month).
