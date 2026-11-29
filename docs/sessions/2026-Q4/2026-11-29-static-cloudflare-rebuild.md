# Static Cloudflare rebuild of homearea.info — 2026-11-29

**Project:** home-area-helper (homearea.info)   **Branch/commit:** master @ b46c90a (PRs #26, #27, #28)   **Status:** shipped (stage 1); further phases planned

## Summary
Took the 2019 Flask app (Home Area Helper), which was offline and broken (its Google geocoding key
had stopped working), and rebuilt it as a fully static site on Cloudflare:
- Pages for the app.
- R2 at `data.homearea.info` for the data.
- A TypeScript routing engine running in the browser.
- A Python data pipeline run from the Mac.

homearea.info is live with walk/cycle/drive arrive-by-9am areas, deprivation filters for
England (IoD2025), Wales (WIMD 2025) and Scotland (SIMD 2020v2), and Zoopla/Rightmove/OnTheMarket
links. There are no third-party requests at runtime and no home-server dependency. Andrew ran
most of it in `/autonomous` mode. At the end he said he doesn't much like the new UX, and asked
for walkability (from `walkable-streets-polyline`) to be added as an independent filter. Both are
planned in `docs/roadmap/`.

## What changed

**Phase 1: legacy analysis**
- Copied hf1's app dir and `hah-data/` (datasets, caches, `.env` keys) to
  `~/Projects/beveradb/home-area-helper-hf1`.
- Ran the app natively (Python 3.9 venv, pinned Shapely 1.8) and drove it in Playwright.
- Extracted 253 TravelTime isochrones from its cache as accuracy references
  (`reference-isochrones/traveltime-cache.geojson`).
- Documented behaviour, timings (9.6–32 s per query) and 10 bugs in `docs/legacy/LEGACY-APP.md`.

**Phases 2–3: design, build, ship**
- Design spec and plan: `docs/superpowers/specs/2026-11-28-static-rebuild-design.md`,
  `docs/superpowers/plans/2026-11-28-static-rebuild.md`.
- Andrew's choices:
  - Fully static (approach A).
  - Arrive-by 9am.
  - Ship in stages.
  - He'll register for Rail Data Marketplace when asked.
- Monorepo:
  - `pipeline/` (uv, `hah` CLI: zones, roads, geocode, basemap, manifest, publish, serve, rollback).
  - `engine/` (HAHR v1 tile reader, arrive-by Dijkstra, surfaces, closing/hole-fill, zones, contours, portals, benchmark).
  - `app/` (React, MapLibre 6, worker).
  - CI and deploy workflows.
- The legacy code is preserved at tag `legacy-flask-v0.7`.
- Full GB build took about 15 minutes on the Mac.
  - Road graphs: walk 12.9M nodes, cycle 9.8M, drive 5.4M.
  - Geocoding: 1.75M postcodes and 53k place names.
  - Published data is about 0.85 GB per version.
- Tuning against TravelTime (median IoU):

  | Mode | IoU |
  |---|---|
  | Walk | 0.80 |
  | Cycle | 0.81 |
  | Drive | 0.54 (shipped below its 0.75 gate; reasons in `docs/ACCURACY.md`) |

- Tests:

  | Suite | Tests | Coverage |
  |---|---|---|
  | Engine | 34 | 92% |
  | App | 23 | |
  | Pipeline | 38 | 81% |
  | Playwright e2e (committed Peterborough region) | 10 | |
  | Production smoke test | 1 | |

- Review: CodeRabbit wasn't used (its CLI is logged in to Life360). Instead, 3 cycles of local
  subagent review. Fixes covered publish safety (R2-direct index, no overwriting a version,
  rollback checks), bounded LRU caches, sanitised share links, and storage errors.
- Portal links tested in a real browser: Zoopla and OnTheMarket honour keyhole holes,
  Rightmove ignores them, and the UI warns about it.

**External state changed**
- Cloudflare (personal account):
  - Created the R2 bucket `homearea-data`, with custom domain `data.homearea.info`, CORS `*`, and a zone cache rule.
  - Created the Pages project `homearea` with custom domain `homearea.info`. The apex CNAME moved from the hf1 tunnel to `homearea.pages.dev`.
  - Created a Pages-only account token, stored as repo secrets `CLOUDFLARE_API_TOKEN`/`CLOUDFLARE_ACCOUNT_ID`.
- Data published: `gb/2026-11-28`, then `gb/2026-11-28b` (live).
- hf1:
  - Removed the `homearea.info` rule from tunnel JoanStHomeFanless1; the 23 other rules were left intact and spot-checked.
  - Removed the `homeareainfo` container and its 2 GB image, its compose service and on-demand entry (home-servers-config PR #21).
  - The legacy code and data are still on hf1.
- Mac:
  - `brew install osmium-tool tippecanoe pmtiles gdal`. This upgraded simdjson and broke Node, fixed with `brew upgrade node` (26.13.1).
  - Source cache in `~/Projects/beveradb/hah-data-cache`.

## Decisions & rationale
- Fully static, computed in the browser: no keys to expire (that's how v1 died), free at any scale, survives home servers being off.
- Raster algebra instead of polygon booleans: robust, keeps holes, linear time.
- Arrive-by search over incoming-edge tiles: commuters care about arrival.
- Driving shipped below its accuracy target: right size for 16–60 min drives; hiding it would remove a key feature.
- Basemap at z0–12: under Cloudflare's 512 MB edge-cache limit.
- Walkability (planned): compute an open, OSM-derived score calibrated against the Austin Walk Score CSV. The Walk Score API's licence conflicts with publishing pre-computed scores.

## Learnings / gotchas
- Cloudflare doesn't edge-cache objects over 512 MB, and then answered browser range requests with full 200s (curl still got 206s). `hah publish` now refuses objects over 500 MB.
- Engine distances are Float32: round with `Math.fround` before comparing, or Dijkstra stops early (silently tiny areas).
- tippecanoe drops tiny polygons at lower zooms unless `--no-tiny-polygon-reduction` is set.
- The Zoopla page has a stale "0 results" string; the real count is the "N of M" badge.
- gov.scot blocks scripted downloads (SIMD xlsx): fetch in a browser. StatsWales CSV comes from `api.stats.gov.wales/v1/<id>/download/csv`.
- MapLibre 6 needs `setWorkerUrl` (Vite `?worker&url`), has no default export, and its CSS overrides `position: absolute` on the container.
- Account-owned Cloudflare tokens verify at `/accounts/<id>/tokens/verify`. An R2 S3 key is derived as token id + sha256(token).
- `git filter-branch` also deleted the now-untracked build output from the working tree.
- Port 8787 is taken on the Mac (headroom proxy), so the dev data server uses 8788.

## Open threads & next steps
- **Start the next session from `docs/handoff/2026-11-29-handoff.md` and `docs/roadmap/README.md`.**
- Order:
  1. UX redesign (ask Andrew what he dislikes).
  2. Independent criteria + OSM walkability (roadmap 03).
  3. Public transport (BODS, then rail; send Andrew the Rail Data Marketplace signup steps).
  4. Driving accuracy.
  5. New regions (South Carolina research first).
  6. City Finder.
  7. Hardening.
- Open questions for Andrew are listed in the handoff, including OK to delete the legacy app and data on hf1.

## Related docs
- `docs/handoff/2026-11-29-handoff.md`, `docs/roadmap/*`
- `docs/ARCHITECTURE.md`, `docs/DATA.md`, `docs/PIPELINE.md`, `docs/OPERATIONS.md`, `docs/ACCURACY.md`, `docs/ADDING-A-REGION.md`
- `docs/legacy/LEGACY-APP.md`
- home-servers-config `docs/services.md` ("Retired: Home Area Helper")
