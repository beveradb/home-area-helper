# Handoff: UX redesign session (written 2026-11-29)

For the next session on homearea.info, which is the **UX audit and redesign** (roadmap phase
01). Andrew wants it run **on Fable** (a more capable model) and with the UI/UX toolkit behind
`/ux`. Read this, then `docs/roadmap/01-ux-redesign.md` (his answers, personas to start from),
then `docs/handoff/2026-11-29-handoff.md` (infrastructure, running things, gotchas).

## What changed since the first handoff

- **Independent criteria + walkability shipped** (roadmap 03, done). A search is now any mix
  of commute targets, a "where to look" extent (around a place, or the map view) and
  search-wide neighbourhood filters (deprivation deciles, walkability score). See
  `docs/ARCHITECTURE.md` ("The query, step by step") and `docs/DATA.md` (`walkability.pmtiles`).
- **Share links are v3** (`app/src/state/url.ts`). v2 links and older saved searches are
  migrated (per-target filters merged, strictest wins); 2019 links still import.
- **Walkability**: our own OSM-based score, checked against 13,414 real Austin Walk Scores
  (Pearson 0.91, mean difference 7.6 points); Andrew OK'd "our own" over the Walk Score API.
- **The default branch is `main`** (renamed from `master`).
- **hf1 is clean**: the legacy app and data are deleted. Backup:
  `~/AB Dropbox/Andrew Beveridge/TechUnsynced/home-area-helper-legacy-hf1-backup-2026-11-29.tar.zst`
  (4.4 GB, zstd, verified; contains `home-area-helper/` and `hah-data/` as they were on hf1).
  The Mac copy at `~/Projects/beveradb/home-area-helper-hf1` is kept (reference isochrones).

## Answers to the first handoff's open questions

1. **UX dislikes:** all of it: the long form, results below the form, the look and feel, and the
   flow. Wants a step back: personas, real use cases, low cognitive load.
2. **Walkability:** our own OSM score is fine. Done.
3. **Driving accuracy:** later, after the other phases (keep roadmap order).
4. **Rail data:** not asked this session; ask when public transport (phase 02) starts.
5. **Delete legacy from hf1:** yes, with a Dropbox backup. Done.

## How to run the UX session

1. `/start ux redesign` (new worktree), then `/ux`. Its skill orchestrates Impeccable
   (`impeccable:impeccable`): `init` (writes PRODUCT.md: users, purpose, constraints) and
   `document` (DESIGN.md from the existing code), then `critique` (personas, heuristics,
   cognitive load) and `audit`, then `shape` for the new flow before coding, then fixes and
   `polish`. Also `web-design-guidelines` on changed files, and screenshots at 390×844 and desktop.
2. Before designing, agree the personas and their top tasks with Andrew (the starting list is in
   `01-ux-redesign.md`). Show two or three directions, not one.
3. The UI added this session (`SearchArea.tsx`, `Neighbourhood.tsx`, the walkability shading
   in `About.tsx`) is deliberately plain: it exposes the features, it isn't a design.

## Constraints that still hold

- No third-party runtime requests (CSP in `app/public/_headers`): fonts, tiles, icons self-hosted.
- WCAG 2.2 AA; keyboard paths; reduced motion.
- Share links v3 and the v2 and 2019 imports must keep working (unit tests in
  `app/src/state/url.test.ts`, e2e in `app/e2e/search.spec.ts`).
- Update `app/e2e/*.spec.ts` deliberately when accessible names change.

## Still open (for later phases)

- Public transport (02): ask Andrew to register the Rail Data Marketplace account when it starts.
- Driving accuracy (04), new regions (05, South Carolina research first), City Finder (06),
  hardening (07).
- Walkability extras: bikeability, an Overture/Foursquare POI fallback, named-town extents.
