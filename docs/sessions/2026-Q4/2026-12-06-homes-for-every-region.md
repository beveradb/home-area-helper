# Homes for every region: the ladder, the fallback, Funda for the Netherlands — 2026-12-06

**Project:** home-area-helper (homearea.info)   **Branch/commit:** main @ c374e55 (PRs #70, #71)   **Status:** shipped (app 2.19.0, listings 0.5.0, data `nl/2026-12-06`); Funda homes on our map **blocked from hf2** at the end (403): retry later today, then ProxyEmpire/Firecrawl (handoff)

## Summary
Continued the Netherlands session (`2026-12-05-netherlands.md`) the next day. Andrew ruled that
no region ships without a way to find homes, and asked for the reasoning to be written down for
every future region. That became a four-rung ladder in the docs, a reusable "no homes" fallback
in the app, Funda polygon links, and a Funda adapter in the listings service. All shipped. The
last live probe from hf2 got 403 from Funda.

## Andrew's decisions (2026-12-06)
- **No region ships without a way to find homes.** Ladder: (1) an API; (2) else scrape listing
  sites on demand in the listings service; (3) **and as well** portal links carrying the drawn area
  as an encoded polygon ("ideally we should aim to offer both", the US too); (4) only if all fail,
  a clear apology asking for sources at feedback@homearea.info, with radius links "admitting
  they kinda defeat the purpose". Written in `CLAUDE.md`, `docs/DATA-SOURCES.md` "Homes for a
  new region", `docs/ADDING-A-REGION.md`, and memory `homearea-homes-ladder`.
- **The apology is a reusable mechanism:** the default for a new region before any source exists,
  and shown **automatically when the listings service fails** (blocked, scrapers broken).
- **Getting round Dutch bot checks approved:** Funda's app API (pyfunda-style), Firecrawl and
  ProxyEmpire, all three.
- **Visible browser windows allowed** for the Funda polygon test and the US re-test (only those).
- Dutch listings: he first asked for an official API (none exists), then the ladder.
- Retry Funda from hf2 later today; a new session explores ProxyEmpire and Firecrawl
  (`docs/handoff/2026-12-06-proxyempire-firecrawl-handoff.md`).

## What changed
- **PR #70 (docs):** the ladder, as above. A test email to feedback@homearea.info (Postmark,
  from beveridge.uk) reached Andrew's Gmail inbox; Cloudflare Email Routing on homearea.info is a
  catch-all to andrew.d.beveridge@gmail.com, enabled and "ready".
- **PR #71 (app 2.19.0, listings 0.5.0):**
  - `app/src/components/HomesFallback.tsx`: "Sorry: no homes to show here yet" (a region with
    neither `listings` nor `portals`; the Homes button now always shows) and "Sorry: we can't
    fetch homes right now" (ListingsSheet status `unavailable`); an "Email feedback@homearea.info"
    button (44 px, after review); rough links from a new manifest field `homeLinks` (tested URL
    templates; `roughLink` in `engine/src/portals.ts`: `{lat}` `{lon}` `{km}` `{km:1,5,10}`
    `{miles}` `{west}` `{south}` `{east}` `{north}`).
  - **Funda polygon links** (`fundaUrl`): `funda.nl/zoeken/kaart/{koop|huur}?custom_area=<polyline,
    longitude first>`, price and bedrooms as `min-max`; budget 1,450 characters.
  - **Funda adapter** (`listings/hah_listings/adapters/funda.py`, built by a subagent): `curl_cffi`
    impersonating Safari fetches Funda's web search with our polygon; our own Nuxt/devalue decoder
    (credit pyfunda, MIT); homes placed at their postcode's point from our published
    `geocode/pc` shards; up to 3 pages of 15; `budget_funda` 300 lookups/day; region `nl`
    (EUR); new filters `objectType`, `minM2`/`maxM2`, `newHome`, `maxDays`; `Listing.m2`;
    `cli probe funda`.
  - Manifest `listings.source` (`sourceFor` picks Funda's filter catalogue for `nl`); home cards
    show m²; CSP allows `https://cloud.funda.nl` images.
  - US states: Redfin **box** `homeLinks` (state page + `viewport=N:S:E:W`, tested), at each
    state's next build (not republished).
  - `listings/deploy.sh`: `HAH_HF2_HOST` (away from home: `homefanless2`).
  - Funda fixture: Funda's public Google Maps key replaced with a placeholder (secret-scanning
    alert 2; not our secret; the original stays in the merged branch's history only).
- **Deployed:** listings 0.5.0 on hf2 with `deploy.sh` (healthz ok, funda ok; contract 20/20),
  then the app (2.19.0), then `nl/2026-12-06` (Funda portals and listings; contract 24/24 with nl).
- **The live Funda probe** (`docker exec homearea-listings … cli probe funda --channel rent`)
  got **HTTP 403**. Stopped. Dutch users now see the "can't fetch homes right now" block, with
  Funda's polygon links in the same sheet.

## Findings
- **Funda's `custom_area` is a Google encoded polyline with longitude first** (decoding Funda's
  own gave `[4.85663, 52.1472]`); alone, no place needed; a 301-point ring came back whole.
- **Funda from hf2:** plain HTTP → bot check; the app API (`listing-search-wonen.funda.io`) → 401
  "no token provided"; pyfunda's app fingerprint → HTTP/2 reset; **Safari impersonation of the
  web search → 200** three times during the day; Chrome impersonation → 403. Then the 403 at
  ~23:55 UTC: probably hf2's IP flagged after the day's requests. Search results carry no
  coordinates; listings have `is_bag_address` and postcode.
- **Pararius:** Cloudflare "Just a moment..." (403) from hf2.
- **US polygon links (re-tested):** Redfin narrows to a drawn area but keeps only `viewport=` in
  the URL; `user-poly=` and `poly=` are dropped. Zillow showed "Press & Hold" (not attempted).
  Realtor.com answered 429. So: no US polygon links yet.
- **Funda's deep links from a fresh automated tab got 403**; reaching them from its home page
  worked (referrer/cookies).
- The flaky e2e "share link reproduces the search in a new tab" (7.4 vs 4.9 km²) failed once on
  docs-only PR #70 and passed on re-run: a race in reading the second tab's area size.
- The Mac was off the home LAN this session: `homefanless2local` (192.168.1.2) unreachable; the
  remote alias `homefanless2` (DuckDNS) works.

## Decisions I made (check these)
- Funda's polygon budget 1,450 characters (tested to 1,461); holes not relied on.
- The fallback's wording ("Sorry: …", "rather defeats the point of this site, but they're a start").
- US Redfin box links wait for each state's next build rather than five full republishes.
- `nl` republished as a whole new version (2026-12-06) for the manifest change (15 min upload).

## Open threads & next steps
- **Retry Funda from hf2 later today** (one probe: `ssh homefanless2 'docker exec homearea-listings
  /app/.venv/bin/python -m hah_listings.cli probe funda --channel rent'`). If 200, the live
  service recovers by itself after its breaker pause.
- **ProxyEmpire and Firecrawl** as transports for any adapter: the handoff.
- Zillow's polygon links: a person would have to pass its human check in a window and draw.
- Dismiss secret-scanning alert 2 as "used in tests" (Andrew, or ask Claude).
- Carried: rebuild GB, SC, NC, TX (and every US state for the Redfin box links); New York's
  local build; Dutch abbreviations ("Weth.", "Burg."); "Schiphol" alone finds the A4 junction first.

## Related docs
- `docs/DATA-SOURCES.md` ("Homes for a new region", "The Netherlands: portals and listings APIs",
  "US portal links", Funda), `listings/README.md` (Funda), `CLAUDE.md`
- `docs/handoff/2026-12-06-proxyempire-firecrawl-handoff.md`
- Previous: `docs/sessions/2026-Q4/2026-12-05-netherlands.md`
