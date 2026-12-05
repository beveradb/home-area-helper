# Texas, one module for every US state, and a map of where there are maps — 2026-12-04

**Project:** home-area-helper (homearea.info)   **Branch/commit:** main @ fb3370a (PRs #50, #51, #52 docs, #53, #54)   **Status:** shipped as app 2.10.0 → 2.12.1, data `us-tx/2026-12-04`, listings redeployed with Texas

## Summary
Andrew asked for a recap and then the handoff `docs/handoff/2026-12-04-next-regions-and-first-visit-handoff.md`.
He answered its four questions (below), then went autonomous. Texas shipped as the first of his
ten regions, with the two US-state modules merged into one; the first-visit overview map shipped
the same night. When he came back he asked for the region's outline on its map (shipped, 2.12.0)
and a `/ux` review of both new surfaces (fixes shipped, 2.12.1), then proposed a two-level picker
for the next session.

## Andrew's decisions (2026-12-04)
- **Order:** Texas, California, New York first; then the Netherlands; then the rest of Europe by how
  good their open data is.
- **R2 cost:** up to about $5 a month is fine; **keep two versions** of each region (was three).
- **Language:** English only for now.
- **Whole countries:** one region per country (Germany, France: lower basemap zoom or split tiles
  to stay under 500 MB a file).
- Still to ask per European country: which neighbourhood measure, where there are several.

## What changed
- **PR #50 (2.10.0), Texas:**
  - `pipeline/hah/regions/us_state.py` (`UsState`) holds what every state shares; `us_sc.py`,
    `us_nc.py`, `us_tx.py` are configuration. SC's and NC's manifests are unchanged (compared field by field).
  - `scripts/make_area.py <fips>`: a state's clip ring (Census outline + 30 miles, less other
    countries' land from Natural Earth), refusing one that cuts the state.
  - Texas: 38-corner ring; extracts TX, OK, NM, LA, AR; StratMap Address Points (TxGIO, CC0, 12.1M;
    McLennan and Milam held out; fetched once in a browser, its server refuses scripts: `manual=`);
    18,416 block groups; z13 basemap 344 MB; flag; UT Austin example; listings `texas` market.
  - **Every region:** an area's point is the middle of its largest outer ring
    (`find.middle_of_largest`; "UT Austin" was 4 km west). The other regions get it at their next build.
  - `hah publish --no-live-checks` for a new region's first publish; `KEEP_VERSIONS = 2`.
  - Corpus `us-tx.jsonl` + floors, `reference/us-tx.jsonl`, 29 named searches, a Houston journey;
    the North Carolina journey no longer counts the regions.
- **PR #51 (2.11.0), first visit:** on a desktop the blank map pane beside "Where are you
  looking?" shows an overview of North America and Europe (`OverviewMap.tsx`; shapes bundled from
  `scripts/make_overview_map.py`, 52 kB). Published regions are indigo and pressable; elsewhere
  says "No map of France yet"; rows and shapes light up together. Phones keep the list.

- **PR #53 (2.12.0), the region's outline:** "the plain map looks boring". Each region's map
  draws its own outline (state or GB) as a quiet ink line under everything, fading out by zoom 10.
  One small bundled file per region (`app/src/data/outlines/<id>.json`, thousandths of a degree,
  deltas, ~300 m simplification; made by `make_overview_map.py`), loaded with that region
  (`map/regionOutline.ts`, `import.meta.glob`). The first version reused the overview's 0.1°
  shapes: far too jagged on coasts (Scotland, the Outer Banks).
- **PR #54 (2.12.1), `/ux` review fixes** (Impeccable critique, dual agent, 27/36 Good):
  the "Now" tag no longer stretches (`.region-option > span:not(.now-tag)`); the dimmed world
  outside the region was removed (Andrew: "state line, no dim"; it told Charlotte commuters their
  SC suburbs weren't covered) and the line got a key in "Why these areas?"; tighter overview
  framing (SC 39×31 px, was 31×24) and 2 px edges; when changing region, Escape keeps it and the
  current region has an ink ring; caption "Press a highlighted place to start there" (no
  colour/color before a region's spelling is known) and it wraps.

## Numbers
| | |
|---|---|
| Texas build | 22 min, 9.3 GB peak; 1,715 MB raw, about 900 MB stored; 46,631 files; upload 12 min |
| Texas search (held-out key) | 72% first right (McLennan 85%, rural Milam 46%); statewide reference 98% |
| Live corpus after publish | GB 87%, SC 90%, NC 84%, TX 72% (all at their floors) |
| Tests | engine 51, app 401, e2e 44, pipeline 254, listings all pass; named searches 107 live |

## Verified in production
- 2.10.0 then 2.11.0 deployed; `/`, `/gb`, `/us/sc`, `/us/nc`, `/us/tx` 200.
- Post-deploy live checks passed for both merges (named searches, four corpora, journeys incl. Houston).
- A fresh desktop browser on homearea.info shows the overview with GB, SC, NC and TX; pressing
  Texas opens `/us/tx` at the first question.

## Decisions I made (check these)
- Texas's ring leaves out Mexico (no Mexico extract); it stays up to 10 km over the Rio Grande,
  so the edge of Juárez is inside but empty. Kansas is left out (only the simplified ring touches it).
- Held out McLennan and Milam (the research agent's suggestion): Milam drags the key to 72%, which
  is the honest rural-without-points number.
- Fetched TxGIO's file through a real browser rather than faking a browser User-Agent (the gov.scot precedent).
- "The Alamo" still finds the town of Alamo first (OSM: "Alamo Mission"); a leading "The" ranking
  change for every region was left for its own session. Validation checks "Alamo Mission".
- Overview map on desktop only; the list is not grouped or searchable yet (4 rows).
- Both PRs reviewed by local agents (CodeRabbit CLI here is the work account); opened without the
  `@coderabbitai ignore` line. All findings fixed.

## Andrew's decisions after the autonomous run (2026-12-05)
- Returning visitors reach the overview through the header's region button: no reset/logout needed.
- The region outline is the state line, with nothing dimmed outside it.
- **Next: a two-level picker** (his idea): the overview shows countries only; a country split into
  regions (the USA) opens a second view zoomed to it with its states. See the handoff.

## Learnings / gotchas
- Geofabrik downloads crawled at about 250 kB/s per file today: start the extracts first, in parallel.
- `gh workflow run` (publish's live checks) tests main's code: a new region's first publish needs
  `--no-live-checks`, and main's tests mustn't count the regions.
- A NENA file's points may be in Web Mercator (TxGIO's are): the reader's `-t_srs EPSG:4326` handles it.
- The first outer ring of an OSM multipolygon can be an outlying piece.
- `gh pr checks <n>` right after `gh pr create` reports "no checks" (not "pending"): a wait loop
  on `pending` exits at once. PR #54 merged before its checks registered; CI on main passed
  afterwards. Wait for the checks to appear before waiting for them to pass.
- Two review agents must not share one Playwright MCP server: give each its own browser.

## Open threads & next steps
- **Next session:** `docs/handoff/2026-12-05-california-new-york-handoff.md` (now also the
  two-level region picker).
- Rebuild GB, SC and NC at some point: they get the largest-ring point, neighbour-state names (SC)
  and two versions (their third goes at the next publish of each).
- "The Alamo" / landmarks named differently; nicknames; keyboard and screen-reader passes; listings
  abuse tests; crime for the USA; public transport; driving accuracy.

## Related docs
- `docs/DATA.md` "Texas", `docs/ACCURACY.md` (Texas), `docs/DATA-SOURCES.md` (StratMap, Natural Earth),
  `docs/ADDING-A-REGION.md` (rewritten for `UsState`), `DESIGN.md` (the overview map)
- Previous: `docs/sessions/2026-Q4/2026-12-04-north-carolina.md`
