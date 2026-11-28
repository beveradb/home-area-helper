# homearea.info static rebuild — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace the Flask app with a fully static homearea.info (Cloudflare Pages + R2) whose browser engine computes arrive-by travel-time areas and deprivation masks from pipeline-built data.

**Architecture:** `pipeline/` (Python, uv) builds versioned region data (zones PMTiles, tiled reverse road graphs, geocoder shards, basemap) and publishes it to R2. `engine/` (TypeScript, no DOM) computes time surfaces, masks, contours and portal URLs, in a Web Worker in the app and in Node for tests and benchmarks. `app/` (Vite + React + Tailwind + MapLibre) is the UI on Pages.

**Tech Stack:** Python 3.12, uv, pyosmium, shapely 2, pyproj, numpy, openpyxl, pytest; osmium-tool, tippecanoe, pmtiles CLI, rclone; TypeScript 5, vitest, d3-contour, pmtiles, @mapbox/vector-tile, @mapbox/polyline, comlink; React 19, Tailwind v4, maplibre-gl 5, @protomaps/basemaps; Playwright; Wrangler; GitHub Actions.

**Spec:** `docs/superpowers/specs/2026-11-28-static-rebuild-design.md`

## Global Constraints

- No runtime request to any host except `homearea.info` and `data.homearea.info`.
- Travel time = time to **arrive at** the target (reverse graph / arrive-by); "train" = all rail-based route types.
- Max travel time 120 min per mode; deprivation deciles 1–10, 10 = least deprived, relative within each nation.
- Default target combination = "all" (intersection); option "any" (union).
- Per-query download ≤ 5 MB typical, ≤ 25 MB worst case; warm query < 2 s; slider recompute < 300 ms.
- R2 versioned objects `Cache-Control: public, max-age=31536000, immutable`; `regions.json` + manifests 300 s.
- Stage 1 ships walk/cycle/drive; transit modes appear in the UI as "coming soon" until the manifest enables them.
- Coverage ≥ 70% for `engine/` and `pipeline/`.

## Review Focus

1. Target near a nation border (e.g. Chester, Berwick): zones from both nations rasterise and filter with their own nation's deciles. Test in Task 7 (fixture has zones from two nations).
2. Target in the sea / far from any road (e.g. pin dropped in the Wash): engine snaps within 2 km or reports "no roads near this point" instead of an empty or full map. Test in Task 6.
3. Filters that remove everything: the result is empty and the UI says which filter did it; property links are disabled, not broken. Tests in Task 8 and Task 11.
4. Legacy share URL with string numbers and trailing-dot floats (`"fallbackradius":"1."`) loads and runs. Test in Task 10.
5. A very large result (120 min drive, no filters): the contour is simplified so every portal URL fits its budget. Test in Task 8.

---

### Task 1: Monorepo scaffold, legacy removal, CI

**Files:**
- Delete: `run_server.py src/ static/ templates/ requirements.txt runtime.txt Procfile Dockerfile docker-compose.yml .dockerignore .env-template screenshots/` (kept via tag `legacy-flask-v0.7` on `8d76754`; `dataset-info/` moves to `docs/legacy/dataset-info/`)
- Create: `package.json` (npm workspaces `engine`, `app`; `"version": "2.0.0"`), `engine/package.json`, `engine/tsconfig.json`, `engine/vitest.config.ts`, `pipeline/pyproject.toml` (package `hah`, console script `hah`), `pipeline/hah/__init__.py`, `.github/workflows/ci.yml`, `.gitignore`, `CLAUDE.md`, `README.md`

- [ ] Tag legacy, move dataset-info, delete legacy files.
- [ ] `npm test` runs vitest in engine (one smoke test); `cd pipeline && uv run pytest` runs one smoke test; both pass.
- [ ] CI workflow: on PR and push, run `npm ci && npm test && npm run build` and `uv run pytest` (pipeline fixture tests only, no network).
- [ ] Commit.

### Task 2: Pipeline — zones (deprivation) for GB

**Files:**
- Create: `pipeline/hah/sources.py` (download-with-cache into `$HAH_CACHE` default `~/Projects/beveradb/hah-data-cache`), `pipeline/hah/zones/{__init__,england,wales,scotland,canonical,build}.py`, `pipeline/tests/test_zones.py`, `pipeline/tests/fixtures/zones/*` (10-row trimmed CSV/XLSX samples)

**Interfaces:**
- Produces: `CANONICAL = ["overall","income","employment","education","health","crime","access","housing","environment","safety"]`; `Zone(code:str, name:str, nation:Literal["eng","wal","sco"], deciles:dict[str,int], geometry:shapely.Polygon|MultiPolygon)`; `build_zones(out_dir) -> Path` writing `zones.pmtiles` (layer `zones`, properties `c` code, `n` name, `nat`, and one integer property per canonical id present) plus `zones-meta.json` (indicator labels per nation, counts, sources).
- Mapping (England IoD2025 → canonical): IMD→overall, Income, Employment, Education Skills and Training→education, Health Deprivation and Disability→health, Crime, Barriers to Housing and Services→access, Living Environment→environment. Wales WIMD 2025: WIMD→overall, Income, Employment, Health, Education, Access to services→access, Housing→housing, Community safety→safety, Physical environment→environment. Scotland SIMD 2020v2: overall decile from overall rank, domain deciles `ceil(rank/697.6)` for Income, Employment, Health, Education, Access→access, Crime, Housing→housing.

- [ ] Tests: `test_england_columns_by_position` (header with embedded newline/leading space parses; E01000001 deciles match file); `test_scotland_rank_to_decile` (rank 1→1, 698→2, 6976→10); `test_wales_long_to_wide` (one area, 9 domains); `test_zone_geometry_valid` (all fixture geometries valid, WGS84 bounds inside GB bbox).
- [ ] Implement readers; boundaries: ONS `LSOA_2021_EW_BFE_V10_RUC/FeatureServer/3` paged GeoJSON (`maxAllowableOffset=0.00005`, `outSR=4326`), Scotland `SG_DataZoneBdry_2011.zip` reprojected EPSG:27700→4326 and simplified 5 m.
- [ ] `build_zones`: write GeoJSONSeq, run `tippecanoe -o zones.pmtiles -l zones -Z5 -z12 --no-feature-limit --no-tile-size-limit --coalesce-densest-as-needed --detect-shared-borders -y …`.
- [ ] Run for GB; check 33,755 + 1,917 + 6,976 zones present; commit.

### Task 3: Pipeline — road graphs

**Files:**
- Create: `pipeline/hah/roads/{profiles,extract,graph,tiles}.py`, `pipeline/tests/test_roads.py`, `pipeline/tests/fixtures/osm/peterborough-small.osm.pbf` (osmium extract ~3×3 km)

**Interfaces:**
- Produces binary tile format v1 (`roads/<mode>/<z>/<x>/<y>.bin`, little-endian, brotli-compressed on publish):
  ```
  magic "HAHR" u8 version=1 u8 mode u16 reserved
  u32 nNodes  u32 nEdges
  i32[nNodes] lon_e6, i32[nNodes] lat_e6
  u32[nNodes+1] inOffset        (CSR of INCOMING edges: for node v, edges u→v)
  u32[nEdges] srcRef            (high bit 0: local node index; high bit 1: index into foreign table)
  u16[nEdges] costDeciSeconds   (travel time u→v, 0.1 s units, max 6553 s; longer edges split)
  u32 nForeign; u32[nForeign] foreignTile (z/x/y packed: x<<16|y), u32[nForeign] foreignIndex
  ```
  Tile zoom: walk 12, cycle 11, drive 9 (manifest `roads.<mode>.z`).
- Profiles: walk 1.34 m/s on foot-accessible ways (incl. footway/path/steps/pedestrian/residential…; excl. motorway/trunk without sidewalk tags, `foot=no`, `access=private`); cycle 4.4 m/s (steps 0.5 m/s, unpaved ×0.75; oneway respected unless `oneway:bicycle=no`); drive speed from `maxspeed` else class table (motorway 105, trunk 85, primary 65, secondary 55, tertiary 45, unclassified 40, residential 30, living_street 10, service 15 km/h) × urban factor 0.75 when `maxspeed ≤ 30 mph`, oneway respected, excludes `service=parking_aisle|driveway`.
- Edge splitting: walk/cycle edges longer than 250 m get intermediate nodes.

- [ ] Tests: `test_profile_walk_excludes_motorway`, `test_drive_oneway_reverse_adjacency` (one-way a→b produces incoming edge at b only), `test_degree2_collapse_preserves_cost`, `test_tile_roundtrip` (write/read tile, foreign refs resolve), `test_fixture_build` (fixture pbf → tiles; node counts > 0 per mode).
- [ ] Implement with `osmium tags-filter` pre-filter (`w/highway`) then pyosmium `SimpleHandler` with `locations=True`; graph in numpy arrays; assign nodes to tiles by location.
- [ ] Run GB build; record node/edge counts and per-mode size in `docs/DATA.md`; commit.

### Task 4: Pipeline — geocoder, basemap, manifest, publish

**Files:**
- Create: `pipeline/hah/geocode.py`, `pipeline/hah/basemap.py`, `pipeline/hah/manifest.py`, `pipeline/hah/publish.py`, `pipeline/hah/cli.py`, `pipeline/hah/regions/gb.py`, `pipeline/tests/test_geocode.py`, `pipeline/tests/test_manifest.py`

**Interfaces:**
- Postcodes: `geocode/pc/<OUTWARD>.json` = `{"<full postcode no space>": [lon, lat], ...}` rounded to 5 dp.
- Gazetteer: `geocode/names/<k>.json` where `k` = first two chars of normalised name (lowercase ASCII, alnum only), entries `[name, kind, lon, lat, rank]`; kinds `city|town|village|suburb|neighbourhood|station|university|hospital`; rank = population or kind default.
- Basemap: `basemap/gb.pmtiles` via `pmtiles extract https://build.protomaps.com/<latest>.pmtiles --bbox=-8.7,49.8,1.8,60.9 --maxzoom=13`; fonts and sprites from protomaps basemaps-assets into `basemap/fonts`, `basemap/sprites`.
- Manifest as spec §7.1, plus `"roads": {"walk": {"z": 12, "maxSpeed": 1.34}, ...}`, `"modes"` with `"enabled": false` for transit modes, `"files"` with byte sizes.
- `hah build gb [--only zones|roads|geocode|basemap]`, `hah publish gb --version YYYY-MM-DD` (rclone to `r2:homearea-data/gb/<version>/` with Cache-Control, validates, then updates `regions.json`), `hah serve` (local static server with Range + CORS on :8787 for development).

- [ ] Tests: `test_postcode_shard` (CB2 1TN → outward CB2, coords in Cambridge), `test_name_key_normalisation` ("St Albans" → "st"), `test_manifest_schema` (fixture manifest validates against `pipeline/hah/manifest.schema.json`).
- [ ] Implement; Code-Point Open eastings/northings via pyproj EPSG:27700→4326.
- [ ] Commit.

### Task 5: Engine — data access and graph search

**Files:**
- Create: `engine/src/geo.ts`, `engine/src/tiles.ts`, `engine/src/roads.ts`, `engine/src/heap.ts`, `engine/src/dijkstra.ts`, tests alongside as `*.test.ts`

**Interfaces:**
- `type LngLat = [number, number]`; `class LocalProjection { constructor(origin: LngLat); toXY(p: LngLat): [number, number]; toLngLat(x: number, y: number): LngLat }` (equirectangular metres).
- `interface DataSource { getBytes(path: string): Promise<Uint8Array | null> }` (HTTP impl with in-memory cache; Node fs impl for tests).
- `parseRoadTile(bytes: Uint8Array): RoadTile`; `tilesWithin(center: LngLat, radiusM: number, z: number): TileKey[]`.
- `reverseDijkstra(graph: TiledGraph, sources: {node: NodeRef, seconds: number}[], limitS: number): ReachedNodes` where `ReachedNodes = { lon: Float64Array, lat: Float64Array, seconds: Float32Array, count: number }`; resumes when the frontier reaches unloaded tiles (`graph.ensureTiles(keys)`).

- [ ] Tests: hand-built 3-tile graph with known shortest times; foreign refs across tiles; limit cuts off; one-way respected.
- [ ] Implement; commit.

### Task 6: Engine — time surfaces per mode

**Files:**
- Create: `engine/src/grid.ts`, `engine/src/snap.ts`, `engine/src/surface.ts`, tests

**Interfaces:**
- `class Grid { originLngLat; cellM: number; w: number; h: number; x0: number; y0: number; index(x,y); cellCenter(i): LngLat }`; `chooseGrid(origin: LngLat, radiusM: number, maxCells = 4_000_000): Grid`.
- `snapToGraph(graph, p: LngLat, mode): {node: NodeRef, seconds: number}[]` (all nodes within 150 m, else nearest within 2 km, cost = straight-line at walk speed; throws `NoNetworkNearby` beyond 2 km).
- `timeSurface(ds: DataSource, manifest, target: LngLat, mode: RoadMode, limitS: number): Promise<{grid: Grid, seconds: Float32Array}>`: reverse Dijkstra, then each reached node spreads at 1.34 m/s for `min(slack, offNetworkCapS[mode])` (walk 300 s, cycle 300 s, drive 180 s).

- [ ] Tests: straight-street fixture: cell 400 m along a street at walk speed ≈ 300 s ±10%; `NoNetworkNearby` for a point 5 km offshore (Review Focus 2); surface is Infinity outside limit.
- [ ] Implement; commit.

### Task 7: Engine — zones raster and filters

**Files:**
- Create: `engine/src/zones.ts`, `engine/src/rasterize.ts`, tests

**Interfaces:**
- `loadZonesForGrid(ds, manifest, grid): Promise<ZoneRaster>` where `ZoneRaster = { zoneIndex: Int32Array /* -1 none */, zones: {code, name, nat, deciles: Record<string, number>}[] }` (decodes zones.pmtiles tiles at z12 covering the grid, scanline-fills polygons with even-odd rule).
- `zoneMask(zr: ZoneRaster, filters: Record<string, number>): Uint8Array` (a zone passes when every filter it has data for is met; a filter the zone's nation lacks → zone fails, documented and surfaced in UI).

- [ ] Tests: two-square fixture tileset from two nations with different deciles (Review Focus 1); hole in polygon not filled; filter on `housing` excludes England zones (no data).
- [ ] Implement; commit.

### Task 8: Engine — combine, contour, simplify, portals

**Files:**
- Create: `engine/src/combine.ts`, `engine/src/contour.ts`, `engine/src/simplify.ts`, `engine/src/portals.ts`, `engine/src/query.ts`, tests

**Interfaces:**
- `Query = { targets: TargetQuery[], combine: "all" | "any" }`; `TargetQuery = { at: LngLat, label: string, modes: Partial<Record<Mode, number /*minutes*/>>, filters: Record<string, number>, fallbackRadiusM: number, maxRadiusM: number | null }`.
- `runQuery(ds, manifest, q): Promise<QueryResult>`, `QueryResult = { perTarget: {modes: Record<Mode, GeoJSON.MultiPolygon>, zones: GeoJSON.MultiPolygon | null, area: GeoJSON.MultiPolygon}[], result: GeoJSON.MultiPolygon, stats: {areaKm2: number, parts: number, emptyBecause?: string} }`; memoises surfaces per (target, mode, minutes) and zone rasters per grid.
- `contourMask(mask: Uint8Array, grid: Grid, minAreaM2 = 20_000): GeoJSON.MultiPolygon` (d3-contour at 0.5, holes kept, fragments < 2 ha dropped).
- `portalUrls(result: MultiPolygon, prefs: PropertyPrefs): {portal: "zoopla"|"rightmove"|"onthemarket", part: number, url: string}[]`; `keyhole(poly: Polygon): LngLat[]`; simplification to `URL_BUDGET = {zoopla: 6000, rightmove: 6000, onthemarket: 6000}` chars (adjusted after Task 13 measurements).

- [ ] Tests: AND/OR of two discs; ring with hole → keyhole ring encloses same area within 1% and excludes hole centre (point-in-polygon); empty result sets `emptyBecause` naming the filter (Review Focus 3); 120-min-drive-sized synthetic blob simplifies under budget (Review Focus 5); polyline round-trip.
- [ ] Implement; commit.

### Task 9: Engine — accuracy benchmark harness

**Files:**
- Create: `engine/bench/accuracy.ts`, `engine/bench/iou.ts`, `docs/ACCURACY.md` (generated section)

- [ ] `npm run bench:accuracy -- --data <dir> --refs <geojson>` computes, per reference, the engine's surface for the same origin/mode/minutes, IoU (rasterised at 50 m) and area ratio; prints table per mode × band and writes markdown.
- [ ] Run on GB data for walk/cycle/drive; tune speeds/caps once against the medians (record before/after); gate: walk/cycle ≥ 0.80, drive ≥ 0.75.
- [ ] Commit.

### Task 10: App — shell, map, state

**Files:**
- Create: `app/` Vite React TS project: `src/main.tsx`, `src/App.tsx`, `src/map/MapView.tsx`, `src/map/style.ts`, `src/state/search.ts`, `src/state/url.ts`, `src/state/legacy.ts`, `src/state/saved.ts`, `src/worker/engine.worker.ts`, `src/worker/client.ts`, `src/data/manifest.ts`, tests

**Interfaces:**
- URL format v2: `#s=<base64url(JSON)>` with `{v:2, t:[{a:[lon,lat], l:label, m:{walk:20,...}, f:{overall:7}, r:fallbackKm, x:maxKm}], c:"all"|"any"}`.
- `parseLegacyHash(hash: string): LegacySearch | null` and `legacyToV2(s: LegacySearch): PendingSearch` (addresses need geocoding → targets marked `needsGeocode`).
- Data base URL from `import.meta.env.VITE_DATA_URL` (default `https://data.homearea.info`).

- [ ] Tests: v2 round-trip; legacy demo URL from LEGACY-APP.md parses (strings, `"1."` floats; Review Focus 4); legacy localStorage key imported once.
- [ ] Implement map with pmtiles protocol, protomaps style from self-hosted assets, zones choropleth layer; commit.

### Task 11: App — target editor, filters, results, property links

**Files:**
- Create: `app/src/components/{TargetCard,ModeInputs,FilterInputs,PlaceSearch,ResultsPanel,PropertyLinks,LayerToggles,SavedSearches,About}.tsx`, `app/src/geocode.ts`, tests

- [ ] PlaceSearch: postcode regex → postcode shard; else name shard prefix search; plus map click/drag pin.
- [ ] Mode inputs: walk/cycle/drive enabled; transit modes disabled with "coming soon" unless manifest enables them.
- [ ] Filter inputs from manifest indicators, with per-nation availability note and the comparability note.
- [ ] Results: layers, area summary, empty-reason message (Review Focus 3), property links per part, copy/share, save.
- [ ] Component tests for each; commit.

### Task 12: E2E tests and fixture data

**Files:**
- Create: `app/e2e/*.spec.ts`, `app/playwright.config.ts`, `pipeline/tests/fixtures/region/` → built fixture region `fixture` served by `hah serve` in e2e

- [ ] Specs: search by postcode + 15 min walk + filter → result drawn; layer toggles; share URL reload; legacy URL import; property link URLs valid; mobile viewport layout.
- [ ] Commit.

### Task 13: Deploy and cut over (stage 1)

- [ ] R2 bucket `homearea-data`, custom domain `data.homearea.info`, CORS (`https://homearea.info`, `http://localhost:5173`), Cache Rule for `data.homearea.info/*`.
- [ ] Publish GB data version; Pages project `homearea`; GitHub Actions deploy on push to `master` (secrets `CLOUDFLARE_API_TOKEN`, `CLOUDFLARE_ACCOUNT_ID`); custom domain `homearea.info` replaces tunnel CNAME.
- [ ] Measure portal URL limits in a real browser (Zoopla/Rightmove/OnTheMarket accept keyhole polygon; max length) and update `URL_BUDGET`.
- [ ] Post-deploy smoke test script `app/e2e/smoke.prod.spec.ts`; run against production.
- [ ] Docs: `docs/ARCHITECTURE.md`, `docs/DATA.md`, `docs/PIPELINE.md`, `docs/ADDING-A-REGION.md`, `docs/OPERATIONS.md`, README; update `home-servers-config` docs and remove hf1 on-demand service.

### Task 14 (stage 2): Transit

- [ ] Spike: BODS GTFS one weekday, arrive-by window, sharding; minotor vs in-house reverse RAPTOR; measure bytes/time (London, Peterborough).
- [ ] Pipeline transit builder + TfL/metro sources; rail via Rail Data Marketplace once Andrew registers (send steps).
- [ ] Engine `transitSurface`; capture fresh TravelTime arrive-by reference set; gate transit ≥ 0.65; enable in manifest per mode.
