# Home alerts: an email when a home that fits is listed — design (2026-12-13)

Lane E of round two (`docs/handoff/2026-12-13-home-alerts-handoff.md`). Brainstormed with Andrew
on 2026-12-13; his decisions are marked **(Andrew)**, the rest are this session's calls.

## Intent

Someone who has found their areas on homearea.info can ask to be emailed when a new home that fits
is listed there, without making an account. It closes the loop on the site's success measure (a
person opens a real listing) and is the first "Coming soon" item (Andrew, 2026-12-06).

We have no official property data feeds: homes come from ~30 sources, most scraped on demand under
strict self-imposed budgets. So alerts are **a scarce, honest feature**: a few slots per region,
claimed by setting an alert, released when not renewed **(Andrew)**.

## Goals

- Set an alert from the homes sheet: email, plus the search as it stands (area, rent/buy, filters).
- Double opt-in: nothing is sent until the confirm link is used.
- One email a day, **only on days with something new**; "new" means not sent to this alert before.
- One click to keep, stop or delete, from every email and from a manage page.
- Budgets hold: alerts can never take more than about a quarter of a source's day budget.
- The site's privacy words stay true.

## Non-goals (this pass)

- **GB.** Wanted ideally, but coverage may be patchy **(Andrew)**. GB has no listings source today
  (Rightmove links only). Step two, after this ships: an alerts-only GB fetch sized for its 3 slots
  (~50 lookups a day). Separate design; it does not block this one.
- A waiting list when slots are full: a plain "All alerts here are taken; one frees on 9 January"
  is enough **(Andrew)**.
- Paying for alerts: a future version **(Andrew)**. The slot table carries a `kind` column
  (`free` now) so a paid kind can be added without reworking it. Nothing else is built for it.
- Accounts, saved-search profiles, several alerts per person.

## Anti-goals

- Map users losing homes because alerts spent the budget.
- An email that arrives unasked for (no confirm), or one that cannot be stopped in one click.
- Link scanners (Outlook Safe Links, Gmail) unsubscribing or confirming people by opening a link.
- Search areas or email addresses kept after an alert ends, or appearing in logs or analytics.

## Approaches (picked: A, with pages on homearea.info)

- **A. Inside the listings service on hf2 (picked).** A daily job in the same process as visitors'
  lookups and the health check, through the same cache, budgets, pacing and breakers. Overlapping
  alerts share cells; a cell a visitor fetched that day costs nothing. SQLite next to the cache.
  One deploy; the budget rules can't drift.
- B. A separate alerts service calling the listings API as a client: needs its own budget logic or
  an unmetered back door, and a second container. Not worth it at ~100 slots.
- C. A Cloudflare Worker + D1 + email there, asking hf2 for homes: two platforms, hf2 still needed
  for every lookup.

Email links lead to **pages on homearea.info** (one look, the alert's area on the map), not plain
pages served by the listings service. Lane D owns `_redirects`; the route is one line (below).

## Email provider: Postmark **(Andrew)**

Andrew already uses Postmark: a new account for homearea. Sender `alerts@homearea.info`; DKIM and
the Return-Path CNAME in Cloudflare DNS (homearea.info), plus an SPF include and a DMARC record
(`p=none` to start). Postmark's free developer tier is 100 emails a month, enough to build and test;
with slots in use expect the **Basic plan, $15 a month** (10,000 emails). Key `POSTMARK_TOKEN` in
`homearea-listings.env` on hf2 only. All sending sits behind one small `mailer.py` (send one message),
so a later move to SES is one file. A fake mailer records messages in tests; no real email in tests.
Postmark keeps message content 45 days by default; a shorter period needs its paid Retention Add-on
(checked 2026-12-14), so the privacy page says 45 days.

## Slots and budgets

A **pool** is a set of regions that share a first source's budget. Each pool has:

- `slots`: how many alerts may be active or awaiting confirmation at once;
- `cells_per_day`: ~25% of the pool's first source's day budget.

| Pool | Regions | First source (day budget) | slots | cells_per_day |
|---|---|---|---|---|
| `us` | all 50 states + DC | Redfin (400) | 10 | 100 |
| `ca` | `ca`, `ca-on` | Redfin (shared with US!) | 3 | counted in `us`'s 100 |
| one per other region | e.g. `nl`, `de`, `ie` … | its own (150–300) | 3 | 25% of its budget |

Redfin's budget is one counter for the US and Canada, so `ca` draws on `us`'s allowance. Regions
whose only sources are month-budgeted (RentCast) or that `limits` can't serve get no pool: the
button is not shown there. City24 (Estonia, Firecrawl credits, budget 60) gets 2 slots, Portal
Inmobiliario (40) is never asked by alerts (Chile's alerts use GoPlaceIt only). The table lives in
`config.py` (`ALERT_POOLS`), with a test that every pool's worst case is ≤ 25% of every budget it
touches.

**Admission.** An alert's worst-case cost is the cells its area covers (≤ `max_cells`, 16). A new
alert is accepted only if the pool has a free slot **and** the sum of distinct `(cell, filters key)`
pairs over the pool's active alerts plus this one is ≤ `cells_per_day`. The cache is keyed by filters
as well as cell, so two alerts over one cell share a fetch only when they ask the source the same
question (a filter we apply ourselves, `complete` in the catalogue, does not split the key). This
may admit fewer than `slots` alerts in a busy pool; that is the safe side. When
either fails, the answer is `full` with the earliest date a slot frees. The person only ever sees
"All alerts here are taken; one frees on …". An unconfirmed alert holds its slot for 48 hours.

**The daily run** (per region, once a day, at about 07:00 in the region's time zone, outside the
live checks' quiet window): for each confirmed alert, run the normal lookup path with the stored
request, as a **system caller** that:

- skips visitor quotas (session and IP) and the per-request caps (`max_upstream_calls`,
  `deadline_s`): it runs in the background, so it fills every cell of the area, still one call at a
  time at each source's pace, and obeys breakers and the 12-hour cache;
- may fall back down the region's sources as visitors do, **except** month-budgeted sources (RentCast)
  and any source marked `alerts=False` in `ALERT_POOLS` (Portal Inmobiliario, City24 if Firecrawl
  credits are short);
- **is hard-capped per source**: a counter `alerts:<source>` per UTC day (the same day as the budget);
  a source is not asked for an alert once that counter reaches 25% of its day budget, or once the
  source's own day budget is more than 50% used (a reserve: visitors keep the rest whatever time of
  day the alerts run). Admission (above) makes this rare; the counter makes it a guarantee.

Alerts in one region run one after another, so overlapping cells are fetched once and then come from
the cache. A cell that can't be filled today (source paused, capped or in reserve) is simply left out
of today's run for that alert: its homes are not compared, and it is tried again tomorrow. When an
alert's whole area could not be filled for three days running, Andrew gets one push.

**"New".** Seeding is **per cell**: the first time a cell of an alert is filled (at confirmation,
in the background, or on a later run if it couldn't be then), its matching homes are recorded as seen
and nothing is emailed for them: the person has just looked at them on the map. On later runs, homes
in seeded cells that match and whose `(source, id)` is not in that alert's seen set are emailed, then
added. A cell left out of a run is never treated as empty, so a partial day can't make old homes look
new. Seen ids are kept with the alert and
deleted with it. A home that disappears and comes back with the same id is not "new".

## Lifecycle

```
created ──(confirm link + press Confirm, within 48 h)──> active ──(30 days without Keep)──> released
   │                                                     │  ↑ Keep (from any email or the manage page): +30 days
   └──(48 h, no confirm)──> deleted                       └──(Stop and delete)──> deleted
```

- **Active for 30 days** from confirmation or the last Keep **(Andrew: released after about a month
  without renewing)**. A reminder goes 3 days before the end ("Your alert ends on 12 January. Keep
  it?"), whether or not homes were new that day. At the end the alert, its email address and its seen
  ids are deleted, and a last email says so ("Your alert has ended. Set a new one any time.").
- **Stop and delete** is one action (no separate "unsubscribe but keep my data"): with slots this
  scarce, stopping releases the slot, and deletion leaves nothing to keep.
- One alert per email address (my call: slots are scarce). A second attempt with the same address
  answers "This email already has an alert", with a "Send me its link" option that mails the manage
  link again (rate-limited).

## What is stored (hf2, the listings SQLite)

`alerts`: id, pool, region, kind (`free`), email, the search request as JSON (region, channel,
polygon, filters: exactly what `/v1/listings` takes), its cells, status (`pending` / `active`),
created, confirmed, expires, last_run, last_sent, a secret for its links. `alert_seen`: alert id,
source, listing id. `alert_cells`: alert id, cell, seeded (bool). Nothing else about the person: no IP kept (rate limits are in memory, as now),
no open or click tracking (Postmark's open and link tracking off). Rows are deleted, not flagged,
when an alert ends. The service's log lines name an alert by id only, never the email.

## API (listings service)

All writes go through the backend; Turnstile guards creating.

- `POST /v1/alerts` `{turnstileToken, email, request}` → `202 {status: "sent"}` (a confirm email
  went), or `409 {error: "full", freesOn}`, `409 {error: "exists"}`, `400 unsupported_region`, the
  usual `/v1/listings` validation errors for the request. Limits: 3 an hour and 5 a day per address
  (in memory), 30 creations a day for everyone, 1 per email.
- `POST /v1/alerts/resend` `{turnstileToken, email}` → `202` always (does not say whether the
  address has an alert); mails the manage link if it does. 1 an hour per email.
- `POST /v1/alerts/view` `{token}` → the alert's state for the manage page: status, region, channel,
  polygon, filters summary, expires, and which actions are allowed. The email is shown masked
  (`a•••@gmail.com`).
- `POST /v1/alerts/act` `{token, action: "confirm" | "keep" | "delete"}` → the new state.
- `POST /v1/alerts/unsubscribe/<token>` (RFC 8058 one-click, for the `List-Unsubscribe-Post`
  header): deletes. Only POST changes anything; scanners use GET.
- `GET /v1/alerts/regions` → `{<region>: {available: bool, freesOn?}}`, so the app knows whether to
  offer the button and what to say. Cached a minute.

Tokens are `<alert id>.<HMAC(secret, id)>`, carried in the URL **fragment**
(`https://homearea.info/alerts#<token>`): fragments never reach Cloudflare's logs, GoatCounter or
the server, and the page sends the token in a POST body.

## The app

**Entry point** (`app/src/homes/`, the homes sheet, once a lookup has returned for a region with a
pool): one secondary button under the results, "Email me new homes here". Sketch, phone:

```
┌───────────────────────────────┐
│ 23 homes to rent              │
│ [list of homes …]             │
│                               │
│ Email me new homes here       │  ← secondary button, 44 px
└───────────────────────────────┘
          ↓ press
┌───────────────────────────────┐
│ Email me new homes            │
│ Once a day, only when there's │
│ something new. For 30 days;   │
│ one click keeps it going.     │
│                               │
│ To rent · up to £1,400 · 2+   │  ← the search, as it stands
│ beds · this area              │
│ [ you@example.com          ]  │
│ [ Turnstile ]                 │
│ [ Send confirm link ]         │
│ We keep your email and this   │
│ search only while the alert   │
│ runs. Details                 │
└───────────────────────────────┘
```

When the region's pool is full the button is replaced by the line "All email alerts here are taken;
one frees on 9 January." Regions with no pool show nothing. After sending: "Check your email to
confirm. Nothing is sent until you do." Errors are the sheet's usual status line.

**`/alerts` page** (`homearea.info/alerts#<token>`): the alert's area on the map with its search, its
status, and buttons: Confirm (pending), Keep for 30 more days (active), Stop and delete (both). Each
action says what happened, with a way back to the map. A bad or ended token: "This alert has ended
or the link is out of date." with a link to the map. Lane D adds `/alerts  /index.html  200` to
`_redirects` (or the router's own fallback, whichever D uses); no sitemap entry; `noindex`.

**The email** (plain HTML + text part): subject "3 new homes to rent in your area"; up to 10 homes,
each with its first photo (from the source's image host, as on the map), price, beds, address, and
a link straight to the listing; "See them all on the map" (the app's own share link for the alert's
search); footer with Keep, Stop and delete, why you're getting this, and the date it ends. Headers:
`List-Unsubscribe` (the one-click URL and a mailto) and `List-Unsubscribe-Post`. Attribution lines
for the sources, as the sheet shows them.

## Privacy words

- `intro.ts` "Free. No sign-up. No cookies." stays: an alert is not a sign-up (no account, no
  password) and sets no cookie.
- InfoSheet and `docs/ANALYTICS.md` gain: "If you set an email alert, we keep your email address and
  that search on our server while the alert runs, and delete both when you stop it or it ends (after
  30 days unless you keep it). Postmark sends the emails and keeps a copy for 45 days."

## Analytics (Andrew OK'd these six, 2026-12-13)

Proposed events, each `name/<region>` like the rest: `alert-offered` (button shown), `alert-set`
(confirm email sent), `alert-full`, `alert-confirmed`, `alert-kept`, `alert-stopped`. The service
counts sends and lapses itself (`/healthz` → `alerts: {active, pending, sentToday}`), not in analytics.

## Failures and alerts to Andrew (ntfy, `homelab-andrew`)

- The daily run throws, or doesn't finish for a region: one push a day.
- A pool's alerts were skipped (source paused or out of budget) three days running: one push.
- Postmark refuses a send (bad token, suspended, bounce-rate warning): one push; a hard bounce or
  spam complaint (Postmark webhook, `POST /v1/alerts/postmark`, basic-auth) deletes that alert.

## Testing

- listings pytest: pools and admission (shared cells, Canada drawing on the US), lifecycle (48 h,
  30 days, reminder, keep, delete), "new" detection, the run under paused/over-budget sources,
  quotas skipped but budgets charged, tokens (bad HMAC, ended), one-click unsubscribe POST only,
  rate limits, the fake mailer's messages (subject, links, headers), webhook. Recorded fixtures; no
  network.
- App unit tests for the form, the full state, the `/alerts` page states; e2e with
  `app/e2e/stub-listings.mjs` extended with the alert endpoints and the fake Turnstile; the 44 px check
  covers the new controls.
- The contract script (`app/scripts/listings-contract.ts`) sends the alert request shape to
  `/v1/check`.

## Rollout

1. ~~Postmark account + DNS~~ done 2026-12-13: account `homearea` (admin@homearea.info, which Cloudflare
   Email Routing forwards to Andrew's Gmail), auto-approved for live sending; server "homearea alerts"
   (id 21380947), open and link tracking off; domain homearea.info DKIM, Return-Path (`pm-bounces`,
   shared with Andrew's personal Postmark account) and SPF verified; DMARC already `p=reject`, unchanged.
   Credentials in the main clone's `.envrc` (`POSTMARK_*`); the server token goes to hf2 as `POSTMARK_TOKEN`. Listings PR: tables, pools, API,
   daily run, mailer, webhook, tests; deploy to hf2 with `ALERTS=0` (endpoints answer
   `unsupported_region` everywhere), then turn on.
2. Tell the lead before the hf2 deploy (service deploys first), and send lane D the `/alerts` route.
3. App PR: button, form, `/alerts` page, privacy words, events. Merge after the service is live.
4. **Launch gate (DMARC is `p=reject`):** send one real confirm email to Andrew's Gmail directly and
   read its raw headers: `dkim=pass` with `d=homearea.info` and `dmarc=pass`. A misaligned signature
   would make every alert vanish silently. Record the result in the session record.
5. One real end-to-end check with Andrew's own address in one region, then announce nothing: the
   "Coming soon" line becomes the real button.
6. Docs: `docs/OPERATIONS.md` (alerts section: settings, pools, Postmark, webhook, how to stop),
   `listings/README.md` (API), `PRODUCT.md` (alerts; Coming soon updated), `DESIGN.md` (the button and
   page), `docs/ANALYTICS.md`, `docs/DATA-SOURCES.md` (per-region alert availability), session record.

## Left to the builder

Exact copy beyond what's above; email template markup; how the system caller is threaded through
`service.lookup` (a flag or a `Caller` object); time-zone data for "07:00 in the region" (a column in
`ALERT_POOLS` is fine); the `/alerts` page's layout within `DESIGN.md`.
