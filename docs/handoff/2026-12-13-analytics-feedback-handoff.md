# Handoff: analytics, monitoring and user feedback — 2026-12-13

Lane **B** of three parallel sessions. Read `2026-12-13-coordination.md` first: it says which
files are yours (CSP, analytics, feedback, listings, privacy wording) and how to report to the lead.

## The goal

Find out whether real people find and use homearea.info, and if so how, and what helps them.
Give them a low-friction way to say something is broken or to suggest something, and make sure
breakage (a homes source that stops working) reaches Andrew even when nobody reports it.
`PRODUCT.md` says "There are no usage analytics, testimonials or user research"; that's what this
changes. The product's success measure is "the user sees an area that fits and opens a real listing".

## Andrew's decisions (2026-12-13)

- **Cookieless, aggregate tracking.** Cloudflare Web Analytics and **GoatCounter** page views,
  plus **named events** (region chosen, search run, Show homes pressed, a listing or portal link
  opened, errors). **No cookies, no visitor IDs, no search contents** (no addresses, places,
  polygons or filter values beyond coarse categories you'd defend to him). No consent banner
  should be needed: if a choice would need one, ask him first.
- The public promise changes from "No tracking." to wording that is true, e.g. "No cookies.
  Nothing personal is collected." Write it, show him, then change it everywhere it's said
  (`app/src/intro.ts` `PITCH.terms`, `InfoSheet.tsx`, `ListingsSheet.tsx`, `PRODUCT.md`
  Positioning). You own those sentences this week.
- **GoatCounter: create a new site** under his existing account (e.g. `homearea.goatcounter.com`).
  He may need to sign in once; ask. Put any API token in the repo `.envrc` (git-ignored) and
  name it in the docs.
- **Feedback goes to GitHub issues, through the backend.** An in-app form → an endpoint on hf2
  (with the listings service; Turnstile, a strict rate limit, size limits) → an issue in the public
  repo `beveradb/home-area-helper`, labelled (e.g. `feedback`, `broken`, `suggestion`, region) and
  carrying context the person can see before sending (region, app version, page, what they were
  doing; no search contents unless they tick to include them). Remember the repo is public:
  say so in the form, and strip anything that looks like an email/phone unless they chose to give
  a contact. The GitHub token lives on hf2 only, fine-grained, issues-write on this repo.
- Free account sign-ups with his email are fine (memory `free-account-signups-ok`).

## Where things stand

- Site: Cloudflare Pages `homearea` (personal account; `CLOUDFLARE_API_TOKEN`/`_ACCOUNT_ID` in
  `~/Projects/beveradb/.envrc`). CSP in `app/public/_headers`, guarded by `app/src/csp.test.ts`
  (hosts in the header's order). Every new host goes there deliberately (`CLAUDE.md`).
- Search Console: the `gsc-server` MCP tools are available in Claude Code; check whether
  homearea.info is a property, add and verify it (DNS on Cloudflare) if not, submit a sitemap
  (is there one? 80 regions have their own addresses: `/gb`, `/us/sc`, `/ca`…).
- Listings service: `listings/` on hf2 (`docs/OPERATIONS.md`, "Listings service"); deploy with
  `listings/deploy.sh` only from a checkout that includes `origin/main`; it alerts ntfy when a
  source is blocked, a budget passes 80% or all sources are down. Its `/healthz` shows each
  source's state. **Live checks** (`.github/workflows/live-checks.yml`) run nightly and after
  deploys/publishes: journeys, corpus, and a listings **contract** check (requests accepted), but
  nothing checks that each source still **returns homes**. That's the scraper-breakage gap.
- Feedback today: only `mailto:feedback@homearea.info` (`FEEDBACK_EMAIL` in
  `app/src/homes/HomesFallback.tsx`), shown under "Coming soon" (lane C is removing that section;
  it keeps a plain email line until your form lands, then you replace the mailto everywhere).
- Memories worth reading: `third-party-api-guardrails`, `homearea-listings-deploy-from-main`,
  `homearea-blocks-standing-yes`, `no-popup-browsers` (no visible browser windows without asking).

## Suggested order (small PRs)

1. **No-code wins:** Cloudflare Web Analytics on the Pages project (cookieless beacon; CSP host),
   Search Console property + sitemap. Report what GSC already shows (impressions/queries since
   launch) to Andrew and the lead: it is the first evidence of real people.
2. **GoatCounter** page views + the event set. Design the event names once (a small
   `app/src/analytics.ts`, one function, a no-op in tests and e2e, respecting Do Not Track if you
   and Andrew think it right). Count per region. Show Andrew a sketch of the events before wiring them.
3. **Scraper health**: a scheduled check that each region's homes source still returns homes for
   a known-busy area (within the sources' strict rate limits: one lookup per source per day is
   plenty; reuse the service's cache where it can), alerting ntfy once per breakage, not nightly
   repeats. Could live in live-checks or on hf2 itself; decide with the lead (lane A edits nothing there).
4. **Feedback**: endpoint + in-app form + issue labels; a "Report a problem" entry where it is
   needed most (homes list empty or errored, a search with no result, How this works). Lane C's
   UX audit will review its placement afterwards; tell the lead when it's live.
5. **A way to read it all**: a short `docs/ANALYTICS.md` (what is collected and why, where to
   look, what each event means, how to query GoatCounter/GSC/CF from a session), and a first
   weekly summary Andrew can read (maybe a scheduled report later; ask).

## Done when

Andrew can answer "is anyone using it, from where, which regions, how far do they get, do they
open listings" from real numbers; a user can report a problem in two taps and it lands as an issue;
a broken homes source alerts within a day; the privacy wording is true; docs and a session record.

## Out of scope

Data refresh (lane A). General UI tidy and the UX audit (lane C). Accounts, profiles, alerts for
new homes (roadmap, later).

## First steps

1. `/start analytics and feedback` (worktree `../home-area-helper-analytics`).
2. Read `PRODUCT.md` (Positioning, Evidence), `app/public/_headers`, `app/src/csp.test.ts`,
   `docs/OPERATIONS.md` (Listings service), `listings/README.md`, `.github/workflows/live-checks.yml`.
3. Message the lead your plan in a few lines, then start with step 1.
