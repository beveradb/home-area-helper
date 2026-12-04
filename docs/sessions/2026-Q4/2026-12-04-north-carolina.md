# North Carolina, the third region; priorities for the next ten — 2026-12-04

**Project:** home-area-helper (homearea.info)   **Branch/commit:** main @ c168e2f (PR #48; PR #47 handoff)   **Status:** shipped as app 2.9.0, data `us-nc/2026-12-04`, listings 0.2.1

## Summary
Andrew asked to pull the latest work, recap and "continue with next steps". The listings service
was checked after its first four days (healthy, no blocks, five uncached lookups, 55 MB), then
North Carolina was added as the third region, as the first real run of the new-region playbook.
It was my pick, not on Andrew's list; he agreed to finish it and then start a new session for
his ten priority regions and a better first visit. Those priorities are in
`docs/handoff/2026-12-04-next-regions-and-first-visit-handoff.md`.

## Andrew's decisions (2026-12-04)
- **Next ten regions**, "kinda arbitrary, mostly based on my own personal preferences / use
  cases": Germany, Netherlands, France, Italy, Spain, Sweden, Norway, Texas, California, New York.
- **First visit:** "perhaps make the 'where are you looking' stage show a world map with clickable
  countries/states" instead of a list beside a blank screen.
- Finish North Carolina first, no rush; then a new session from the handoff.

## What changed
- **North Carolina (`us-nc`, `/us/nc`)**: `pipeline/hah/regions/us_nc.py`; data clipped to a
  14-corner ring (the rectangle would take in Atlanta and Columbia); ACS hardship index ranked in
  state (7,036 of 7,111 block groups); 1,416 ZIPs; TIGER ranges for 182 counties; AddressNC points
  (6.3M; NC OneMap, "free and unrestricted use"; Wayne and Ashe held out, 91,709 rows); z13
  basemap; walkability; example card (NC State, 20 minute bike ride); flag; listings config.
- **Shared code:** `pipeline/hah/area.py` (clip rings); the corpus builder serves any US state;
  the home state comes from the manifest; merged extracts must be cut the same day; the region
  list groups a country's regions.
- **Which region a point is in** (`app/src/data/elsewhere.ts`): each state's outline first
  (`pipeline/scripts/make_home_outline.py` → `app/src/config.ts`), then box and data area. The
  manifest and `regions.json` gained an optional `area` ring; `inRegion()` treats a point inside
  the box but outside the area as outside.
- **Search fixes for every region:** streets the data spells out ("Ninth Street"); the home state
  typed ("Conway, NC"); a neighbour state typed ("Rock Hill, SC").
- **Live named-search tests** now allow 30 s per case (see Learnings).

## Numbers
| | |
|---|---|
| Build | 582 MB stored (1,095 MB raw), 27,533 files, 14 min, 6.9 GB peak |
| Search, first result right | NC 84% (held-out key); GB 86% → 87%; SC 90% unchanged |
| What the address points add | statewide reference 84% → 98% right; "on the house" 98 → 583 of 600 |
| Walkability | Raleigh 96, Charlotte 96, Asheville 95, Wilmington 99; rural Hyde and Ashe no data |
| R2 | about 5 GB of the free 10 GB after this region |
| Tests at ship | engine 51, app 392, Playwright 43, pipeline 208, listings 218 |

## Verified in production
- Deploy of c168e2f succeeded; the script is served as JavaScript; `/`, `/gb`, `/us/sc`, `/us/nc` 200.
- Post-deploy live checks passed: 80 named searches, the corpus for all three regions, 12 persona
  journeys (one new for North Carolina).
- In a fresh browser: the region question lists North Carolina, South Carolina, Great Britain;
  the North Carolina example returns 2 areas; "Show homes" passed the real human check and
  showed 121 homes in Raleigh.

## Decisions I made (check these)
- **North Carolina itself**, as the next region.
- A ring, not the rectangle, for its data; the basemap stays the rectangle at z13 (228 MB).
- Wayne and Ashe as the held-out counties.
- US states are listed alphabetically, so North Carolina comes before South Carolina.
- South Carolina's data was not rebuilt: it lacks neighbour-state names in search and an `area`
  ring until its next build.
- The orphan `gb/2026-12-02c` (35 MB, a cancelled upload) is still in R2.

## Learnings / gotchas
- **A live-check alert went to Andrew's phone for nothing at 19:51 UTC:** one named search
  timed out at vitest's default 5 s on a slow fetch, after a docs-only merge. Now 30 s.
- **Storage per region has grown** since the first estimate: plan on 0.4–0.6 GB a version for a
  mid-sized state, not 0.3 GB. Fourteen more states do not fit in the free tier; three or four do.
- **Overlapping rectangles can't say which state a point is in**: the review caught Greenville,
  Spartanburg and Rock Hill being offered North Carolina.
- **Ship order for a region:** listings service, publish data, merge at once.
- Geofabrik extracts merged together must come from the same daily run.

## Open threads & next steps
- **New session:** `docs/handoff/2026-12-04-next-regions-and-first-visit-handoff.md`. It must ask
  Andrew about the order, a monthly storage cost, translation, whole countries or parts, and
  which neighbourhood measure, before building.
- Merge `us_sc.py` and `us_nc.py` into one parameterised module at the next US state.
- Numbered highways are one road in three spellings across sources (25 of 43 cases right).
- Rebuild South Carolina at some point to pick up neighbour-state names and its `area`.
- Earlier threads still stand: landmark and nickname misses, keyboard and screen-reader passes,
  listings abuse tests, doc contradictions, crime for the USA, public transport, driving accuracy.

## Related docs
- `docs/handoff/2026-12-04-next-regions-and-first-visit-handoff.md`
- `docs/DATA-SOURCES.md` (North Carolina entries; "What the first run of this playbook taught")
- `docs/DATA.md`, `docs/ACCURACY.md`, `docs/ADDING-A-REGION.md`, `docs/roadmap/05-new-regions.md`
- Previous: `docs/sessions/2026-Q4/2026-12-03-ng911-and-data-sources.md`
