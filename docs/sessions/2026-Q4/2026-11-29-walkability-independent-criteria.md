# Independent criteria, open walkability score, hf1 cleanup — 2026-11-29

**Project:** home-area-helper (homearea.info)   **Branch/commit:** main @ 0f77ff7 (PR #30; v2.1.0)   **Status:** shipped

## Summary
Andrew answered the previous handoff's open questions, then asked to do the functional work in
this session and the UX redesign later. Shipped:
- Roadmap phase 03: commute, walkability and deprivation as independent, optional criteria,
  plus a "where to look" extent, so a search can run with no commute target.
- Our own OSM-based walkability score, correlated 0.91 with real Walk Scores in Austin.
- The legacy app and data deleted from hf1, after a verified Dropbox backup.

Data `gb/2026-11-29` and app 2.1.0 are live and verified in production. The UX redesign was
handed off to its own session, on Fable with `/ux`.

## Andrew's answers (to the 2026-11-29 handoff's questions)
1. **UX:** dislikes all of it: the long form, results below the form, the look, and the flow.
   Wants a step back: personas, real use cases, low cognitive load. Do it in a separate
   session on Fable with the `/ux` toolkit, after the functional work.
2. **Walkability:** our own OSM score is fine (not the Walk Score API).
3. **Driving accuracy:** later, after the other phases.
4. **Rail data registration:** not discussed this session.
5. **Delete the legacy app from hf1:** yes, but with a compressed Dropbox backup first.

## What changed

### hf1 cleanup and backup
- Backed up `/home/andrew/home.beveradb.com/home-area-helper` and `hah-data/` with
  `ssh … tar | zstd -10` streamed into
  `~/AB Dropbox/Andrew Beveridge/TechUnsynced/home-area-helper-legacy-hf1-backup-2026-11-29.tar.zst`.
  - Size 4.4 GB (4,765,437,741 bytes); this matched the Dropbox server size via the Dropbox MCP.
  - `zstd -t` passed.
- Deleted both directories on hf1; `/home` now has 20 GB free.
- home-servers-config PR #22 (merged) updates `docs/services.md`.

### Engine (`engine/src/query.ts`, `zones.ts`, `manifest.ts`)
- New query shape: `Query = { targets, combine, extent?, filters: { deprivation, walkability? } }`.
  - `extent` is a circle around a place or a lon/lat bbox.
  - A search needs targets or an extent.
- Steps run in this order: per-target travel → combine targets → extent mask → deprivation
  and walkability masks on the final grid → contours.
  - `QueryResult` now has `extent`, `excluded` (search-level) and `warnings`.
- The extent size cap (50 mi radius, 160 km box) applies only to searches with no targets.
- `zones.ts` has a shared `forEachPolygon`. New `loadWalkabilityForGrid` and `walkMask`.
- The manifest has an optional `walkability` block.

### Walkability score (`pipeline/hah/walkability/`)
- `pois.py`: OSM destinations in Walk Score's nine categories.
  - Parks are also sampled along their edges, every 150 m.
  - Private places are skipped (incl. `leisure=park, access=private`).
  - Prefiltered with `osmium tags-filter`.
- `score.py`:
  - numba `k_nearest`: a multi-source Dijkstra over the reversed walk graph that keeps the k
    nearest *distinct* sources per node.
  - Walk Score per-rank weights (total 15) and distance decay (full to ¼ mile, 12.5% at
    1 mile, 0 at 1.5 miles).
  - Intersection-density penalty of up to 10%.
  - Calibration is the identity.
- `build.py`: a 100 m grid in the region's UTM zone, from the mean node score per cell.
  - Empty cells take their best neighbour.
  - The grid is cut into 10-point bands, polygonised with rasterio, and tiled with tippecanoe
    into `walkability.pmtiles` (layer `walk`, property `s`).
  - The unpublished `walkability-grid.npz` is kept for QA.
- New `hah build gb --only walkability` step. `publish.py` skips `.npz`.
- `scripts/calibrate_walkability.py` compares the score with Andrew's Austin data
  (`walkable-streets-polyline`).
- GB build: 13 min, 8 GB peak RAM.
  - 12.9M nodes, 1.07M POIs, 13.8M scored cells, 346k polygons.
  - `walkability.pmtiles` is 43 MB.

### App
- Filters are now search-wide.
- New `SearchArea.tsx` ("Where to look": not set / around a place / the map view) and
  `Neighbourhood.tsx` (walkability slider 0/30/50/60/70/80/90 plus deprivation sliders).
- Walkability map shading; extent outline layer.
- `PlaceSearch` is now generic.
- Share links are now v3 (`url.ts`).
  - v2 links merge their per-target filters (strictest wins).
  - 2019 links and saved searches are migrated via `normaliseSearch`.
  - Walkability values from links snap to the slider's options.
- Map click: an unplaced "around a place" area takes the click before the empty target card.

### Tests and fixtures
| Suite | Result |
|---|---|
| Engine | 41 passed, 92% coverage |
| App | 30 passed, 70% coverage |
| Pipeline | 62 passed, 80% coverage |
| e2e | 14 passed |

- The engine fixture has `walkability.pmtiles`.
- The e2e region's walkability is clipped from the GB grid (`make_e2e_region.py --walkability-only`).

### Shipping and external state
- Published data `gb/2026-11-29` (live; manifest has `walkability`).
- PR #30 squash-merged; the deploy workflow succeeded.
- Production check: a Leeds walkability-plus-deprivation search with no commute worked; a v2
  link worked; no third-party requests.
- Downloaded the Geofabrik Texas extract to `~/Projects/beveradb/hah-data-cache/us/texas-latest.osm.pbf`.

### Docs and memory
- Updated `docs/ARCHITECTURE.md`, `DATA.md`, `ACCURACY.md` (walkability vs Walk Score),
  `PIPELINE.md` and `README.md`.
- Roadmap: 03 marked done; 01 has Andrew's answers and personas.
- New handoff: `docs/handoff/2026-11-29-ux-handoff.md`.
- Project memory updated.

## Decisions & rationale
- **Functional work before UX** (Andrew's call), so the redesign covers the final feature set.
- **Calibration stays the identity.** The raw score already tracks Walk Score: Pearson 0.91,
  mean absolute difference 7.6, same named band 73%. A fitted quantile curve was about the
  identity and didn't improve agreement.
- **Walkability ships as band polygons in PMTiles**, reusing the zones path: no new format,
  the same rasterisation in the engine, and MapLibre can shade it directly.
- **Filters are search-wide.** Strictest-wins migration is exact for "all targets" links and a
  safe approximation for "any".
- **Extent caps protect only target-less searches.** With targets, the extent can only shrink
  the result.

## Learnings / gotchas
- `tar -tf` on macOS (bsdtar) hides `._*` AppleDouble entries. A GNU-tar archive looked
  "10 files short" for that reason only.
- The Dropbox MCP needs the `/Andrew Beveridge/...` path prefix, the team root.
- The Playwright Firefox MCP browser isn't installed on this Mac. Use the repo's Playwright
  Chromium from a short node script instead.
- `osmium` prefilter caches are written next to their source extract. They were nearly
  committed once from `tests/fixtures/e2e/`; `*.highways.osm.pbf` and `*.pois.osm.pbf` are now
  git-ignored.
- The committed Peterborough e2e extract has no shops or amenities, so walkability for the e2e
  region must be clipped from the GB grid.
- Coverage can't see into numba `@njit` functions, so `score.py` shows 43%. `k_nearest` is
  tested directly.
- Known walkability quirks: city centres saturate near 100, and small tourist villages can
  score about 70 (Bibury 71).

## Open threads & next steps
- **Next: the UX redesign** in a new session on Fable. Run `/start ux redesign`, then `/ux`.
  Start from `docs/handoff/2026-11-29-ux-handoff.md` and `docs/roadmap/01-ux-redesign.md`.
- Then public transport (roadmap 02). Ask Andrew to register for a Rail Data Marketplace
  account.
- Walkability extras not done: bikeability, an Overture/Foursquare POI fallback,
  boundary-based town extents. GB agreement with Walk Score is unmeasured (no GB Walk Score
  data).
- Later: driving accuracy (04), new regions (05), City Finder (06), hardening (07).

## Related docs
- `docs/handoff/2026-11-29-ux-handoff.md`
- `docs/roadmap/README.md`, `01-ux-redesign.md`, `03-independent-criteria-and-walkability.md`
- `docs/DATA.md` (walkability method), `docs/ACCURACY.md` (vs Walk Score)
- `docs/sessions/2026-Q4/2026-11-29-static-cloudflare-rebuild.md`
- home-servers-config PR #22
