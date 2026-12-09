# Plausibility tests: "is this answer believable?" — design (2026-12-09)

From `docs/handoff/2026-12-09-plausibility-tests-handoff.md`, agreed with Andrew in conversation on
2026-12-09.

## Intent
On 2026-12-09, 30 minutes of public transport from Vancouver reached 5.1 km², less than a
20-minute bike ride, and every test passed. The tests checked that the pieces were present. None
asked whether the answer made sense. These tests make the comparisons a person makes at a glance,
generated for every region from data, so a new region is covered on the day it ships.

## Andrew's decisions
- **What blocks.** A publish is blocked by the build-side checks and by the engine-run common-sense
  checks. The engine checks run on the cloud builder before `hah publish` (option b).
- **When it runs:** every region publish, plus every PR that touches `engine/` (blocks the merge).
  **Never on a schedule.**
- **Fully automated.** Andrew is not in the loop: nothing is sent to him. A check either fails or
  passes. A warning blocks too, unless the publishing session accepts it with a recorded reason.
- **How:** Node on the builder image, and one TypeScript runner that drives the real engine
  (approach A). Rejected:
  - B, check an uploaded but unswitched version from a GitHub Action: two machines and a hand-off.
  - C, rewrite the checks in Python: it would test a copy of the engine.

## Goals
1. **Build-side (`hah validate`):**
   - per-feed transit service: a large feed (by stops) with no service fails;
   - a stops-weighted share of feeds with service under 90% fails;
   - feed-by-feed comparison with the live version;
   - "did less than it could" records (`shortfalls.json`) checked against limits;
   - a region that replaces another is compared against it.
2. **Engine-side (`hah plausible <region>` → `engine/scripts/plausible.ts`):** real searches at each
   region's biggest towns, which come from GeoNames (independent of the build). Invariants are
   ratios. Results go to `plausible.json`, published with the build. Cities are also compared
   against similar cities in other regions.
3. **Engine PRs:** CI runs the same runner over every live region (fewer towns each) and fails on
   any FAIL.
4. **A sanity sheet:** `plausible.md`, written with the run for sessions to read. Nothing is sent
   to Andrew.

## Non-goals and anti-goals
- No nightly run, and no notification to Andrew.
- No thresholds tuned to today's numbers: use ratios, an independent target list, and peers.
- No calls to third parties in CI beyond the data host. GeoNames is snapshotted into the repo.
- TravelTime is not used.

## Calls I made (Claude, in autonomous mode)
- **Targets:** GeoNames `cities15000` (CC BY 4.0), reduced to name, lon, lat and population and
  committed at `engine/plausible/towns.json`. A region's targets are the towns inside its area
  (`regions.json` `area`, else `bbox`), biggest first: 5 at publish, 2 per region in CI.
- **Checks per town (FAIL unless marked):**
  - **Reach:** walk 10 < 20 < 30, each > 0. "No roads within 2 km" of a town with 15k+ people
    fails.
  - **Mode order at 20 min:** cycle ≥ 1.5 × walk, and drive ≥ cycle.
  - **Transit, where the region offers it**, searched from the busiest 500 m of stops within 3 km
    of the town's point: GeoNames puts Montréal on Mount Royal, and the first live run flagged it.
    - "any public transport" 30 ≥ 0.98 × each single mode's 30.
    - In towns of 200k+, transit 30 ≥ 1.5 × walk 30. Short of it is a WARN, and a FAIL in a city
      of 1M+ (a city that size always has transit).
    - The whole region FAILs when a third or more of its cities fall short. Broken Canada had 3 of
      5 (Toronto 0.6×, Montréal 0.3×); fixed Canada passes all 5.
    - In smaller towns, transit 30 < walk 30 is a WARN.
  - **Neighbourhood, biggest town only:**
    - a 5 km circle filtered to the top half of the first indicator keeps 2–98% (WARN: a flat
      measure);
    - walkability "very walkable" keeps 2–98% (WARN).
- **Peers (WARN):** for towns of 500k+, transit 30 ÷ walk 30 and drive 20 are compared with the
  median of the same numbers in other regions; under a third of the median is flagged. At publish,
  peers come from the other regions' published `plausible.json`. In CI they come from the run
  itself.
- **Warnings:** warnings from `hah plausible` block until accepted, either with
  `--accept <check-id>=<reason>` or with a standing entry in
  `pipeline/hah/plausible_accepted.json` (e.g. Germany's measure, which is per municipality).
  Accepted warnings are written into `plausible.json`.
- **Validate warnings stay as they are.** The existing ones (counts rising, an old timetable) are
  not made blocking. The new transit and shortfall rules fail outright.
- **Transit:**
  - each feed records `stops`, the stops inside the region (whatever the day);
  - `transit-meta.json` records the date's feed coverage ("suits n of m");
  - validate fails a feed holding at least 5% of the region's stops with 0 connections;
  - validate fails when stops-weighted service is under 90%;
  - a date coverage under 90% of feeds is a WARN, since its consequence is the FAIL above;
  - per-feed connections go into `counts.json` (`transit.feed.<id>`) and are compared separately:
    a feed with ≥ 2% of the live connections falling to 0 fails, and a fall of more than half
    warns.
- **Shortfalls:**
  - address rows kept, of rows with coordinates inside the box: under 50% fails, under 80% warns;
  - transit as above;
  - zones already fail under 98%.
- **Replaces:** `REGION["replaces"] = {"ca-on": "ca-on/2026-12-08b"}`. Each count present in both
  must be at least (1 − max_drop) × the replaced region's count, because the new region contains
  the old one.
- **Pictures:** not rendered in this pass. The two picture failures seen (a blank band past the
  border, a first view that cut off Vancouver) are now prevented by construction (#102: basemap
  context at zooms 0–7, a first view fitted to the region's area). A rendered check with a
  vision-model verdict would need the app built and a browser on the builder for a warning-only
  check. It's recorded as a later step.
- **Listings and border towns:** not in this suite.
  - The listings contract checks the service nightly, and a real homes lookup goes through
    Turnstile and the sources' rate limits.
  - Border towns: `check_neighbours` covers US states.
  - A source answering with a page: `sources.fetch` content checks.

## Done when
- `ca/2026-12-09b` (service day 2027-01-12, still in R2) **fails** `plausible.ts`. `ca/2026-12-09c`
  passes.
- Every live region passes, or its warnings are accepted with a reason.
- CI runs the suite on engine PRs.
- `docs/TESTING.md` and `docs/ADDING-A-REGION.md` describe the new layer.
