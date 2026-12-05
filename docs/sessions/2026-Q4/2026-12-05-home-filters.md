# Home filters: every filter the listings allow, from one catalogue — 2026-12-05

**Project:** home-area-helper (homearea.info)   **Branch/commit:** main @ 9ea75ba (PR #57)   **Status:** shipped as app 2.15.0 and listings 0.3.0 (hf2); post-deploy live checks passed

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

## Open threads
- Deferred minors: stale `ok:` stamps after a min-score change if the next lookup fails; a link with
  > 1,000 filter keys drops all filters; "private rooms" in a whole-house listing can tag it a room share.
- From the `/ux` critique, not done: Clear all / presets; min ≤ max checks; a text "student" check.
- Realtor.com's filter variables (only its tags are used); OnTheMarket and Zoopla URL names.

## Related docs
- `docs/superpowers/specs/2026-12-05-home-filters-design.md`, `docs/superpowers/plans/2026-12-05-home-filters.md`
- `docs/ARCHITECTURE.md` "Home filters", `DESIGN.md` "The filter form", `listings/README.md`
- Previous: `docs/sessions/2026-Q4/2026-12-04-texas-and-first-visit-map.md`
