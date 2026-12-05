# Home filters: every filter the listings allow, from one catalogue — 2026-12-05

**Project:** home-area-helper (homearea.info)   **Branch/commit:** main @ 015e0c8 (PRs #57, #58, #62, #63)   **Status:** shipped: home filters (app 2.15.0, listings 0.3.0), then the outage fix and a listings contract check (app 2.15.1, listings 0.3.1); live checks pass

## Summary
Andrew's Austin search (whole house to rent near UT, ≤ $1,500) showed 385 homes. The cached lookup
held 1,287 rentals, of which about 3 or 4 were whole houses: the rest were apartments, duplex units
Redfin types as houses, student blocks rented by the bed, income-restricted and 55+ communities.
He asked for research into what portals offer and for every filter our data allows, with the UX
challenge of not overwhelming people. Research, design, plan, build, `/ux` review, ship, autonomous.

## Andrew's decisions (2026-12-05)
- "If we have data which could possibly enable letting the user filter for XYZ, give them that filter."
- One shared catalogue (approach A).
- Keep `budget_redfin` at 400 a day; unusual combinations may load more slowly, explained well.
- US rentals hide student, income-restricted and 55+ by default, made clear and easy to show.
- A handful of spaced probes from hf2 is allowed (stop at the first refusal); also look at other ways
  (Firecrawl, ProxyEmpire). ProxyEmpire was not used: getting round a block needs his explicit yes.

## What changed
- `listings/hah_listings/filters.json`: 54 filters (kind, section, channels, sources, defaults,
  local tag/field check and whether it's complete per channel, upstream templates for Redfin and
  Rightmove). `catalogue.py` (validation, upstream params, `check`), `tags.py`; adapters tag homes
  (`tags`, `hoa`, `stories`, `garage`, `parking`, `availableFrom`); Redfin rentals ask for key facts.
- Service: upstream when Redfin takes it; answered from an uncapped cached cell otherwise; `ok:<id>`
  stamps; `without`, `unchecked`, `lookupsLeft`; cache keys versioned `f2:` and escaped.
- Engine `homeFilters.ts` (defaults, old preferences, portal parameters); Rightmove links carry every
  filter; the GB sheet says which filters Zoopla and OnTheMarket can't take.
- App `FilterPanel.tsx`: type pills, "Whole house only" under House, More filters in sections,
  Only · Either · Hide, chips, notes (hidden homes, "Without X there would be N", unchecked, lookups
  left), a sticky count while filtering on a phone; the controller narrows held homes at once.
- `cli probe --more/--extra`. Research notes: `docs/research/home-filters/`; DATA-SOURCES.md updated.

## Verified in production
- listings 0.3.0 on hf2 (deployed before the app; the old service rejects `more`), healthz ok.
- App 2.15.0 deployed; live checks passed. Real browser, real Turnstile, Andrew's Austin link at
  ≤ $1,500 and 1+ bed: 380 homes, "6 student housing or income-restricted homes are hidden here";
  House + Whole house only: 9 homes.

## Findings worth knowing
- Redfin's own flags are sparse: only 6 of ~380 Austin rentals were flagged student or
  income-restricted, though ~200 mention UT or students in their text. The flags are the
  listing's say-so; a text-based "student" check would catch more (not built: it's a guess).
- "Whole house only" still lets in a few one-bed apartments in houses Redfin types as houses with no
  unit number (611 W 37th St, 463 Navasota St). The listing text ("apartment", "garage apartment")
  could refine it; left for Andrew to decide, since it would hide some real houses.
- Zillow, Realtor.com and Zoopla blocked automated browsers on the first page; Redfin's site
  blocked this Mac's browser after ~70 requests in 3 minutes. Redfin's JS bundles name every search
  parameter: read those before probing.

## Decisions I made (check these)
- A filter appears where the region's first source (Redfin) can apply it; fallback homes that can't
  be checked are left out and the sheet says so; "hide" keeps them.
- Must-haves keep only homes the listing or source vouches for. Room shares default to Either.
- Dropped "price reduced" (`rd=1` did nothing). Redfin's Walk/Transit/Bike/School scores offered,
  labelled as Redfin's.
- Desktop puts the count and notes above the form once homes show.

## After shipping: a ten-hour outage, and a check so it can't recur
- **What happened:** at 07:17 UTC the New York session (`home-area-helper-f6`) rsynced `listings/`
  from a worktree cut before #57 and rebuilt the service on hf2 (still tagged 0.3.0). The old
  service forbids `filters.more`; 2.15.0 sends it on every lookup (default hides), so every
  "Show homes" got `400 bad_request`, shown as "Homes aren't available right now". `/healthz` said ok
  throughout. Andrew noticed at 16:54; redeployed from main (filters + New York) at about 16:58.
  The browser console's CSP/font/"Security Error" lines were Turnstile's noise, not the cause.
- **PR #62:** `listings/deploy.sh` (rsync, rebuild, healthz) refuses a checkout behind
  `origin/main` or with uncommitted `listings/` changes; OPERATIONS.md points to it.
- **PR #63 (listings 0.3.1, app 2.15.1), Andrew's idea refined:** `/healthz` adds `version`,
  `commit` (from `hah_listings/BUILD`, written by deploy.sh, git-ignored) and `catalogue` (12 hex of
  filters.json's SHA-256). `POST /v1/check` validates a lookup body as `/v1/listings` would (model,
  filters, region, polygon and cells) with no session and no source; 60/min per address.
  `app/scripts/listings-contract.ts` builds every listings region's requests with the app's own
  `lookupBody` (each channel: defaults, and every filter set, around a point inside the region's
  `area`), posts them to `/v1/check`, and compares the catalogue hash with the checkout's. It runs
  at the end of deploy.sh and as a new job in live-checks (nightly, after each deploy; alerts).
  Against the pre-0.3.1 service it failed 16/16; after the deploy 16/16 pass, and the first
  post-merge live checks passed with the new job.
- The other session confirmed the cause and will merge main, use deploy.sh, and tell this
  session before deploying California. Image tag in home-servers-config: `homearea-listings:0.3.1`.

## Learnings / gotchas
- Two sessions deploying one service from different branches overwrite each other; a version
  label doesn't catch it (the stale build carried the new image tag). Only a check of what the live
  app actually sends does.
- The service rejects unknown request fields: it must be live before any app release that sends
  new ones, and must never roll back past one while the app is live.
- `examples.ts` and `config.ts` can't be imported from a `tsx` script (image imports,
  `import.meta.env`): scripts take region points from the published manifest instead.

## Open threads
- Deferred minors: stale `ok:` stamps after a min-score change if the next lookup fails; a link with
  > 1,000 filter keys drops all filters; "private rooms" in a whole-house listing can tag it a room share.
- From the `/ux` critique, not done: Clear all / presets; min ≤ max checks; a text "student" check.
- Realtor.com's filter variables (only its tags are used); OnTheMarket and Zoopla URL names.
- California (another session) deploys the listings service soon: it should use `listings/deploy.sh`;
  the contract check covers `us-ca` once it's in the published regions.json.
- Andrew to decide: refine "Whole house only" with listing text; a text-based student check.

## Related docs
- `docs/superpowers/specs/2026-12-05-home-filters-design.md`, `docs/superpowers/plans/2026-12-05-home-filters.md`
- `docs/ARCHITECTURE.md` "Home filters", `DESIGN.md` "The filter form", `listings/README.md`
- Previous: `docs/sessions/2026-Q4/2026-12-04-texas-and-first-visit-map.md`
