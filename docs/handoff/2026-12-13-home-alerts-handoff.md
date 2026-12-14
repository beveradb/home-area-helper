# Handoff: home alerts — an email when a home that fits is listed — 2026-12-13

Lane **E** of round two. Read `2026-12-13-round2-coordination.md` first.

## The goal

Someone who has found their areas can ask to be told when a new home that fits is listed there,
by email, without making an account. This was the first "Coming soon" item (Andrew, 2026-12-06:
"email alerts when a home that fits is listed"; "a profile that keeps your searches" came second,
and is **not** in this pass unless Andrew says so). It closes the loop on the site's success
measure: a person opens a real listing.

## This changes the privacy story: brainstorm with Andrew first

Today nothing about a search is kept server-side beyond the listings service's 14-day lookup
record, and the site says "No sign-up. No cookies." (`app/src/intro.ts`, `InfoSheet.tsx`,
`docs/ANALYTICS.md`). An alert needs an **email address** and the **search** (polygon, rent/buy,
price, bedrooms, filters) stored on hf2. Use `superpowers:brainstorming` with Andrew and settle:
- email only, double opt-in (a confirm link), an unsubscribe link in every email, a "delete my
  alerts" link; how long an alert lives (e.g. expires after N weeks unless renewed);
- what is stored and where (hf2, SQLite next to the listings cache), and what the site's privacy
  words become;
- **how email is sent**, cheapest that lasts: options to rank: Amazon SES on the Nomad Karaoke
  credits (cheap, but the credits end 2028-10-31), a free tier (Resend, Brevo, Postmark's
  developer tier…), Cloudflare Email Routing/Workers, hf2 SMTP via a relay. Deliverability needs
  SPF/DKIM/DMARC on homearea.info (Cloudflare DNS). Sender e.g. `alerts@homearea.info`;
- how often (daily digest is the obvious default), and a cap on alerts per email and in total.

## Constraints that shape the design

- **Scraping budgets.** Homes come from about 30 sources, most scraped on demand under strict
  self-imposed limits (≤150 lookups a day per source, 4 s pace, proxies 40–100 a day: memory
  `homearea-blocks-standing-yes`; `listings/hah_listings/limits.py`, `config.py`). Alerts must
  fit inside those, alongside people pressing "Show homes" and the daily health check
  (`health.py`). Batch: one lookup per source per area per day, reuse the cache, de-duplicate
  overlapping alerts, and say per region whether alerts are available (some sources may be too
  tight). "New" means not seen before for that alert: keep seen listing ids.
- **Every third-party call goes through the backend** (`CLAUDE.md`); keys stay on hf2.
- **Turnstile** guards creating an alert, like lookups. Rate-limit per email and per IP.
- Deploy listings first, then the app (`docs/OPERATIONS.md`, "Listings service"; tell the lead).
- Analytics: new events (e.g. `alert-created`, `alert-confirmed`) need Andrew's OK; add them to
  `docs/ANALYTICS.md`.
- `ntfy` to Andrew when the alert job fails or a source budget can't cover the alerts.

## Where things stand

- `listings/` (FastAPI on hf2: `app.py`, `service.py`, `store.py` SQLite, `limits.py`, `notify.py`,
  `health.py`, `feedback.py` (GitHub issues: a good pattern for a Turnstile-guarded write)).
  The app side: `app/src/homes/` (`controller.ts`, `ListingsSheet.tsx`, `HomesSheet.tsx`,
  `Status.tsx`, `turnstile.ts`), button-first on phones since #152.
- The homes filters catalogue is shared (`listings/hah_listings/filters.json`), and the request the
  app sends is checked by the contract script (`app/scripts/listings-contract.ts`).

## Coordinate

You own `listings/**` and `app/src/homes/**`. New URLs (confirm, unsubscribe, manage) go through
the lead to lane D, who owns `_redirects`. Show the lead a sketch of where "Email me new homes"
sits before building (lane F is adding City Finder's entry point to the main flow).

## Done when

A person can set an alert from the homes sheet, confirm it by email, receive a daily email of new
homes that fit, and unsubscribe or delete in one click; budgets hold; the privacy wording is true;
tests (listings pytest with fixtures, app unit + e2e with stubs: no live sources or email in tests);
`docs/OPERATIONS.md`, `PRODUCT.md`, `DESIGN.md` and a session record.

## First steps

1. `/start home alerts` (worktree `../home-area-helper-alerts`).
2. Read `listings/README.md`, `docs/OPERATIONS.md` (Listings service), `listings/hah_listings/limits.py`,
   `feedback.py`, `app/src/homes/controller.ts`.
3. Message the lead, then brainstorm the design and the email provider with Andrew.
