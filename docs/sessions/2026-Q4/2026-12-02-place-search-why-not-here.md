# Find anything from a map app, "Why not here?", region flags, and every street — 2026-12-02

**Project:** home-area-helper (homearea.info)   **Branch/commit:** main @ 66d25d7 (PRs #39, #40, #41; app 2.5.1; data `us-sc/2026-12-02b`, `gb/2026-12-02`)   **Status:** shipped, except the GB data publish (see Open threads)

## Summary
Andrew, opening the site in Great Britain by habit, searched "welsh humanities building" (his
building at USC, Columbia) and got nothing. Two causes: the old "used the site before regions
means Great Britain" rule, and a gazetteer of towns, stations, universities and hospitals only
(the main USC campus was missing too: it's a multipolygon). He asked for search to work for
"the wide variety of things I can find on Google Maps", then for any and all UX improvements,
flags for regions, and a way to see why an area isn't in the answer. After 2.5.0 shipped, his
own home address ("612 joan st, columbia, sc 29203") found nothing: fixed in 2.5.1. He then
asked how that was missed, and whether we were reinventing open-source geocoders; both are
answered in a testing handoff for a new session.

## Andrew's decisions
- Browser geolocation ("Use where I am now"), asked politely, is fine.
- Flags (country or state) wherever a region is named or chosen, used subtly.
- Ship with `/shipit` (merge, deploy, publish both regions' data).
- Stop the GB upload while on a phone hotspot; he'll publish it from home.
- A new session will do thorough testing (personas, adversarial testing) from the handoff.

## What changed
- **2.5.0 (PR #39):**
  - Offline index of every OSM named thing and address (`pipeline/hah/find.py`; format in
    DATA.md); the gazetteer reads multipolygons and other names (USC).
  - Browser parsing of coordinates, map links (Google, Apple, OSM, Bing, `geo:`) and Plus
    Codes (`coords.ts`); addresses with Google's trailing parts; nearer matches first.
  - When nothing matches, other regions are searched; "Switch" carries the place, travel and
    walkability across. "Use where I am now".
  - Header region button with the region's flag (`Flag.tsx`); "Keep <region>"; returning
    visitors in the Americas are asked which region.
  - **Why not here?** (`QueryEngine.explain`, `explain.ts`, `CheckSheet.tsx`): tap the map or
    look a place up; each part of the search met or missed, in the manifest's words.
  - Impeccable dual-agent UX critique (26/40) and its fixes; three CodeRabbit cycles
    (9 + 5 + 8 findings, all fixed).
- **PR #40:** `hah publish` kept a republished region's place in `regions.json` (it moved it to
  the end, putting South Carolina first, the app's fallback for unknown regions). The live
  index was also put back to gb, us-sc by hand.
- **2.5.1 (PR #41):**
  - Every named OSM street is indexed: 877k streets in GB, 444k in the SC region.
  - US regions add Census TIGER/Line ADDRFEAT address ranges (`tiger.py`; 154 counties,
    1.8M block sides, cached in `hah-data-cache/us/tiger2025/`). The app places an unmapped
    number along its block, shown as an approximate position.
  - Streets are grouped by name and place, then neighbouring pieces are merged. Street shards
    are never trimmed; the build reports the largest.
  - `app/src/search.data.test.ts`: real queries against built or live data (`HAH_DATA_URL`),
    21 of 21 passing on live data after the SC publish.
  - `docs/handoff/2026-12-02-testing-handoff.md`.
- **Data:** `us-sc/2026-12-02b` live (with Census ranges). GB live data is `gb/2026-12-02`
  (from 2.5.0: no unnumbered streets yet).

## Decisions & rationale
- **No Google Places:** it's a third party, costs money, and its terms restrict use. OSM only.
  Short links (`maps.app.goo.gl`) are explained, not followed.
- **Static index rather than Photon/Pelias/Nominatim:** the site may fetch only static files
  from its own data host. Re-examine on evidence (see the testing handoff).
- **TIGER ranges rather than OpenAddresses for now:** public domain and complete; OpenAddresses
  was not checked first and may be more accurate (to evaluate).
- Tapping inside an area still selects it; "Why here?" comes from a looked-up place.
- Journeys past the limit read "more than N min": reach stops at the limit.

## Learnings / gotchas
- **Test with real data and outside inputs.** Every test passed while Andrew's own address
  failed: unit tests use fixtures written to fit the code, e2e uses a fake Peterborough region,
  and my hand-picked queries were all in well-mapped central Columbia. The answer is the data:
  check real queries against real builds (`search.data.test.ts`) before publishing.
- **OSM address coverage is thin in the US** (858k addresses in the SC region, perhaps a third
  of reality). Streets with no numbers must still be indexed.
- **`gh pr merge --delete-branch` removed the worktree** holding the PR's branch (for #41; for
  #39 it skipped). It deleted the worktree's `pipeline/out` mid-publish and broke the GB upload.
  Build and publish data from the main clone's `pipeline/out`, and merge from outside the
  worktree (or without `--delete-branch`) while a publish is running.
- **Publishing re-uploads the whole region** (GB about 1.1 GB, 20–25 min; SC about 300 MB). A
  published version name can't be reused, even after a failed upload (its manifest may
  already be there).
- The CodeRabbit CLI on this Mac is logged in to Andrew's Life360 work account. It was used
  for #39 against the project-memory note; use local subagent review for this project. The
  CodeRabbit GitHub app doesn't seem to be installed on this repo (no bot reviews on #40/#41).
- CI has no GDAL or network: tests must stub `ogr2ogr` and downloads (`test_us_sc.py`).
- A GB geocode build takes 7–20 min (one core, about 3 GB RAM, disk-bound); macOS may flag it
  as a runaway process.

## Open threads & next steps
- **Publish GB data from home (Wi-Fi):**
  `cd ~/Projects/beveradb/home-area-helper/pipeline && uv run hah publish gb --version 2026-12-02d`
  (the build is in the main clone's `pipeline/out/gb`; `2026-12-02b` is a partial orphan in R2
  and `c` was cancelled). Then run
  `HAH_DATA_URL=https://data.homearea.info npx vitest run src/search.data.test.ts` in `app/`.
- **Testing session:** start from `docs/handoff/2026-12-02-testing-handoff.md`. It covers
  personas with real inputs, a scored real-query corpus run nightly against live data,
  adversarial testing, data checks after each build, and Photon/Pelias/OpenAddresses vs our
  index. It should not publish data.
- "Why here?" when tapping inside an area.
- Earlier handoff items (listings tuning, crime, transit) still stand.

## Related docs
- `docs/handoff/2026-12-02-testing-handoff.md`, `docs/handoff/2026-12-02-handoff.md`
- `docs/DATA.md` (`geocode/` find, addr and ranges), `docs/ARCHITECTURE.md` (place search, why not here)
- Previous: `docs/sessions/2026-Q4/2026-12-01-south-carolina-and-homes-on-the-map.md`
