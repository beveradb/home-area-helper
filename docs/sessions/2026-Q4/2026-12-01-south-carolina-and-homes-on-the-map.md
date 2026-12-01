# South Carolina, a listings service, and homes on the map — 2026-12-01

**Project:** home-area-helper (homearea.info)   **Branch/commit:** main @ 6fdb12a (PRs #32–#36; app 2.4.1; data `us-sc/2026-11-30`, `gb/2026-11-29b`)   **Status:** shipped

## Summary
Started as the research session for new regions and, on Andrew's go-ahead ("build and
/shipit /autonomous"), ended with South Carolina live as a second region and live homes for
sale and to rent plotted on the site's own map there. Research found that no US portal takes
a drawn area in a link, so Andrew chose to build in-site listings first: "this system won't
be useful at all in the US until we figure that out".

## Andrew's decisions (2026-11-30)
- **Phase order:** new regions, then public transport, driving accuracy, City Finder,
  hardening, in-site listings. Listings were then pulled forward for the USA.
- **Index:** our own index from Census ACS data. He also sent UW–Madison a permission request
  for ADI through their contact form; nothing ADI-derived is published until they agree.
- **Listings:** a backend at home is fine; he accepts going against portal terms "as long as
  we ensure it's low volume, rate limited ... and can't be easily abused"; a cheap legitimate
  source is preferred where one exists; return all data that is easy and safe to fetch and let
  the app degrade; tapping a home opens the real listing in a new tab.
- **Who can use listings:** any human, no sign-up, behind a human check.
- **Big areas:** homes for the part of the area on screen, with good UX.
- **Region choice:** a question before step 1.
- **Crime:** fine to launch without; he wants a later phase to add it for as many states or
  cities as possible. Roads go 30 miles past the state line.

## What shipped
- **Research** (`docs/roadmap/05-new-regions.md`): sources, licences and sizes for South
  Carolina; ADI is not redistributable and is close to a home-value ranking; SVI's overall
  score includes protected characteristics; no open small-area crime data; portal tests;
  R2 budget (South Carolina is about 300 MB stored; the whole USA would cost under $1 a month).
- **Listings service** (`listings/`, PRs #32, #33): FastAPI on **hf2** at
  `listings.homearea.info`. Redfin and Realtor.com adapters live, RentCast built but off until
  there is a key. Cloudflare Turnstile before anything is served; per-session, per-IP and
  per-source limits; a breaker that backs off 1 h, 6 h, 24 h on any block and never tries to
  beat a challenge; 0.05° cell cache in SQLite; ntfy alerts. 216 tests.
- **South Carolina** (PR #34, app 2.3.0): `us_sc` adapter, a US road profile, the "Economic
  hardship" index (`pipeline/hah/zones/acs.py`: ten standardised ACS measures, equal weights,
  block groups, ranked in-state; reproduces the prototype exactly; Spearman 0.85 against CDC
  SVI theme 1), ZIP geocoding, z13 basemap, walkability. Manifest gained `locale`, indicator
  `featured`/`words`, `zones.coverageNote`, `geocode.postcode`, open `portals`, `listings`.
  App: wording from the manifest, a locale layer, "Where are you looking?", `/gb` and `/us/sc`,
  region id in non-GB links, saved searches per region.
- **Homes on the map** (PR #35, app 2.4.0; `app/src/homes/`): an edit sheet with rent or buy,
  beds and price; white price pills with an indigo edge that group into counts; a home card
  with one "View on Redfin" button; a list for keyboard and screen-reader users; homes load
  for the part of the area in view. Nothing is sent before "Show homes". Built with the
  Impeccable shape → build → audit → polish flow.
- **Caching fix** (PR #36, app 2.4.1): see the incident below.

## Incident: blank page after the 2.4.0 deploy
Pages answers a missing `/assets/` file with the app's HTML, and `_headers` marked assets
`immutable` for a year. A request for the new script arrived a moment before it was live, and
the HTML was cached under the script's address at Cloudflare's edge. Found during production
verification about three minutes after the deploy; purged at once. Fix: no long cache rule on
assets (a test guards it), asset names carry the app version, and `docs/OPERATIONS.md` has the
purge command and a post-deploy check. How many real visitors saw it is unknown (no analytics).

## Verified in production (2.4.1)
- First visit asks the region; `/us/sc` loads with US wording; an old GB link opens 14 areas.
- In a fresh browser: no request leaves the site before "Show homes"; then the real Turnstile
  check passes, `POST /v1/session` and `/v1/listings` return 200, and 203 homes show.
- Tests at ship: engine 49, app 196, Playwright 40, pipeline 106, listings 216.

## Decisions I made (check these)
- **hf2, not hf1**, for the service: the home-servers runbook says hf1 is saturated.
- **Realtor.com by direct request**, not HomeHarvest (no coordinate search, retries on 429,
  177 MB of dependencies).
- **Privacy wording** changed: the Homes sheet says what is sent, before the first lookup.
- **Consent is once per page load**; "Hide homes" resets it.
- **`img-src https://*.rdcpix.com`** for Realtor photos (two lettered hosts were seen).
- **Returning visitors with anything of ours in storage stay on GB** without being asked.
- A zero `maxspeed` is ignored in every road profile (applies to GB at its next roads build).
- Fixed cells replace "split in four at the source cap"; capped cells are flagged `truncated`.

## Learnings / gotchas
- Redfin's search honours a polygon only with `market=<state>` and both `poly` and
  `user_poly`; its rental endpoint has a different response shape; beds filters are
  `num_beds`/`max_num_beds`.
- The Census API now needs a key for every query; the bulk table-based summary files do not.
- Playwright's bundled Chromium gets an interactive Turnstile challenge; the signed-in Chrome
  pool browser passes. A stale browser cache can be sidestepped with
  `page.context().browser().newContext()`.
- A mouse drag in an e2e test can start on a map pin and press it; pan with the keyboard.
- Zillow and Realtor.com's websites block automated browsers within a few page loads.

## Open threads & next steps
- **RentCast:** create a free API key and put `RENTCAST_KEY` in
  `/home/andrew/services/homearea-listings.env` on hf2, then restart the container.
- **ADI:** waiting on UW–Madison's reply.
- **Watch the service for a week:** `docker logs homearea-listings` on hf2 and ntfy alerts;
  tune limits in `listings/hah_listings/config.py`. Realtor's upstream price and beds filters
  are unconfirmed (the service re-applies them).
- **Not yet seen with real data:** photos on home cards (Redfin gives one for about half of
  homes for sale, none for rentals), `partial` follow-ups, the Realtor fallback in the app.
- **Rough edges:** "College of Charleston" and probably other campuses are missing from the
  place search; the empty-result message reads backwards for hardship ("≥ 8"); US driving
  accuracy is unmeasured; a hardship filter drops places over the state line (the app says so).
- **Next phases:** more states (mostly configuration: `docs/ADDING-A-REGION.md`), crime for
  the USA, public transport, driving accuracy, City Finder, hardening.

## Related docs
- `docs/roadmap/05-new-regions.md`, `docs/roadmap/README.md`, `docs/ADDING-A-REGION.md`
- `docs/superpowers/specs/2026-11-30-listings-service-design.md`, `docs/superpowers/plans/2026-11-30-*.md`
- `docs/OPERATIONS.md` (listings service, asset caching), `listings/README.md`, `DESIGN.md`, `PRODUCT.md`
- home-servers-config: `homefanless2/services/README.md`
