# City Finder Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Let a person filter a region's towns by a journey and by what they contain, then open the area search in the one they pick, in every region.

**Architecture:** A `cities` pipeline step writes `cities.json` per region (towns from GHSL rasters split between OSM places; counts from OSM and the region's own published tiles). The app loads it on demand, filters in the browser, and asks the existing engine for journey times at the towns' points. Live versions get the file from an additive backfill; the manifest key follows with each refresh.

**Tech Stack:** Python (rasterio, numpy, scipy, shapely, osmium, tippecanoe-decode), TypeScript engine + React/Zustand/MapLibre app, vitest, Playwright, pytest.

**Spec:** `docs/superpowers/specs/2026-12-14-city-finder-design.md`

## Global Constraints

- Towns are described, never ranked best/worst; sort only by one plain number the person picks.
- Nothing is computed from live third-party calls in the browser.
- Publishing is additive; tell the lead before any cloud build, backfill or R2 upload.
- `pipeline/hah/manifest.schema.json` and `engine/src/manifest.ts` change together.
- Controls ≥ 44 px; indigo only on pressable things; no map library import outside `app/src/map/` or `homes/`.
- Analytics events: `cities/<region>`, `cities-pick/<region>`, `cities-filter/<criterion>`; never a town, place or value; listed in `docs/ANALYTICS.md`.
- Town minimum 5,000 people; journey cap 120 minutes; `cities.json` under 1 MB gzipped.
- A missing criterion reads "Not available in <region>". Independent coffee says "counted from OpenStreetMap; chains left out".
- Versions: one above `origin/main` at merge time. PR order: pipeline (Tasks 1–4), extras (5), backfill (6), getting to the station (7A), app (7–10).

## Review Focus

- A region whose live version has no `cities.json` (404): no "Compare towns" button, and `/gb/cities` opened directly lands on the region's first screen with a notice, not a blank (Task 8).
- A journey place with no road near, or a mode the region lacks: the list stays, with a plain message, not "0 towns" (Task 9).
- A town cut by the region's border, or a place without a population tag: no crash, no zero-population row (Task 1).
- A criterion value absent for one town (no price sales, Scotland): the town shows "No figure" and fails only a filter on that criterion (Task 8).
- A journey answer arriving after the place or minutes changed: the older answer is dropped (Task 9).

---

### Task 1: Towns from GHSL, split between OSM places

**Files:** Create `pipeline/hah/cities/__init__.py`, `pipeline/hah/cities/towns.py`; Test `pipeline/tests/test_cities.py`

**Interfaces — Produces:**
```python
@dataclass
class Town: id: str; name: str; lon: float; lat: float; people: int; outline: BaseGeometry  # lon/lat
def split_cells(smod: np.ndarray, xy0: tuple[float, float], cell: float, places: list[Place]) -> np.ndarray  # int32 index into places, -1 none
class Place(NamedTuple): name: str; kind: str; x: float; y: float; weight: float   # Mollweide metres
def find_towns(bbox, within, places: list[list], read: RasterReader) -> tuple[list[Town], Cells]
class Cells(NamedTuple): lon: np.ndarray; lat: np.ndarray; people: np.ndarray; town: np.ndarray  # inhabited 100 m cells
```
Constants: `MIN_PEOPLE = 5000`, `BUILT = (22, 23, 30)`, `UNTAGGED_PEOPLE = 10_000`, `SMOD_URL`/`POP_URL` = `https://jrc-ghsl.s3.amazonaws.com/` + `ghs-smod/r2023a/54009/1000m/2025/GHS_SMOD_E2025_GLOBE_R2023A_54009_1000_V2_0.tif` / `ghs-pop/r2023a/54009/100m/2025/GHS_POP_E2025_GLOBE_R2023A_54009_100_V1_0.tif`.

`RasterReader` reads windows over `/vsicurl/` with `GDAL_HTTP_MAX_RETRY=5`; SMOD for the bbox at once, POP one window per town (the file is 5.7 GB, never downloaded whole). `places` are `geocode.read_places` entries; a rank that isn't a population tag must not be used as one, so read `population` separately.

- [ ] **Step 1: Failing tests** (synthetic arrays, a fake reader; no network)
  - `test_touching_towns_are_split_by_size`: one 22+ blob, places A (1,000,000) and B (100,000) 20 cells apart → both get cells, A's share larger, every cell assigned once.
  - `test_corner_touch_is_two_areas`: cells joined only at a corner, a place in one → the other is -1.
  - `test_village_names_an_area_with_no_town`; `test_suburb_is_not_split_out_of_a_city`.
  - `test_under_5000_people_left_out`: 4,999 out, 5,000 in.
  - `test_untagged_place_counts_as_10000`; `test_town_outside_the_region_left_out` (point outside `within`).
  - `test_ids_are_stable`: same input in another order → same ids (`slug-of-name`, then `-2` by position).
- [ ] **Step 2:** `cd pipeline && uv run pytest tests/test_cities.py` → fails on import.
- [ ] **Step 3:** Implement. Label with scipy's default 4-connectivity; assignment minimises `distance / sqrt(weight)` within the label.
- [ ] **Step 4:** Tests pass. Then measure on GB (real rasters, main clone's OSM extract): Watford, Woking, Slough, Bradford, Peterborough all present and within 40% of their census populations; write the numbers in the spec's Towns section.
- [ ] **Step 5:** Commit.

### Task 2: What each town contains

**Files:** Create `pipeline/hah/cities/counts.py`; Test `pipeline/tests/test_cities.py`

**Interfaces**
- Consumes: `Town`, `Cells`.
- Produces: `def count_places(pbf: Path, towns: list[Town]) -> list[dict[str, int]]` (keys `cafes, coffee, food, health, schools, parks, eating, stations`); `def band_shares(region_dir: Path, towns, cells) -> tuple[list[float | None], list[float | None]]` (very walkable ≥ 70, better half: `overall` decile ≥ 6; shares of people, 0–1); `def is_chain(tags, seen: Counter) -> bool`.

Own OSM pass rather than `extract_pois` (which drops names and adds park-edge points); reuse `classify` and the `.pois.osm.pbf` prefilter, and read stations and `healthcare` from the extract with a second osmium filter. Shares read `walkability.pmtiles` / `zones.pmtiles` through `tippecanoe-decode -c -Z<maxzoom> -z<maxzoom>` streamed line by line, matched to cell centres with an STRtree.

- [ ] **Step 1: Failing tests**
  - `test_chain_by_brand_and_by_name`: `brand`, `brand:wikidata`, or a normalised name seen ≥ 5 times → chain; 4 times → independent; a café with no name → counted in `cafes`, not in `coffee`.
  - `test_counts_fall_in_the_right_town` (tiny OSM XML fixture with one café, GP, school, park area, disused station): park area counts once; disused station is not counted.
  - `test_shares_are_of_people_not_area`; `test_no_zones_indicator_gives_none`.
- [ ] **Steps 2–5:** run red, implement, run green, commit.

### Task 3: The step, the file, the manifest key, validation

**Files:** Create `pipeline/hah/cities/build.py`; Modify `pipeline/hah/cli.py` (`STEPS`: `"cities"` between `"transit"` and `"manifest"`; a module with no `build_cities` uses the shared one), `pipeline/hah/manifest.py`, `pipeline/hah/manifest.schema.json`, `pipeline/hah/validate.py`, `engine/src/manifest.ts`; Test `pipeline/tests/test_cities.py`, `test_orchestration.py`, `test_refresh.py`

**Interfaces — Produces:**
```python
def build_cities(region: dict, pbf: Path, out_dir: Path, *, within=None, extras: list[Extra] = ()) -> dict
class Extra(NamedTuple): id: str; label: str; unit: str; how: str; source: dict; values: Callable[[list[Town]], list[float | None]]
```
```ts
// manifest.ts
cities?: { file: string; count: number };
export interface CitiesFile { version: 1; built: string; criteria: CityCriterion[]; missing: { id: string; label: string }[]; towns: CityTown[] }
export interface CityCriterion { id: string; label: string; kind: "count" | "share" | "money"; unit?: string; how: string; source: { text: string; url?: string }; levels: number[] }
export interface CityTown { id: string; name: string; point: LngLat; people: number; outline: [number, number][][]; values: Record<string, number> }
```
`outline`: outer rings only, 4 decimals. Criterion ids: `cafes, coffee, food, health, schools, parks, eating, stations, walkable, better, price, fibre`. `levels` are the filter's choices, 0 excluded (coffee `[1, 3, 5, 10]`, shares `[0.25, 0.5, 0.75]`, people is built in at `[10000, 25000, 50000, 100000, 250000]`).

- [ ] **Step 1: Failing tests**
  - `test_cities_file_shape`: no NaN, values omitted when None, `missing` lists `price` and `fibre` without extras, size of outline rounding.
  - `test_manifest_names_cities_when_the_file_is_there` / `_leaves_it_out_when_not`.
  - `test_timetable_refresh_keeps_cities`: a restored folder with `cities.json`, then `build --only transit manifest` with stubs → the manifest still has `cities`.
  - `test_full_build_runs_cities_before_manifest`.
  - `test_validate_fails_on_no_towns`: 0 towns → FAIL; `check_cities` also FAILs when live had ≥ 20 towns and the build has under half.
- [ ] **Steps 2–4:** red, implement (call the shared step from `cli.cmd_build` with the module's `osm_pbf`, region and clip, so GB, NL, US states and countries need no edits), green; `npm test` for the engine types.
- [ ] **Step 5:** Commit.

### Task 4: Try it on real regions, test region, docs, PR

**Files:** Modify `pipeline/scripts/make_e2e_region.py` (`add_cities`: four towns inside the Peterborough box with hand-written values, one without `price`), `app/e2e/data/**`, `docs/DATA.md`, `docs/DATA-SOURCES.md` (GHSL SMOD and POP), `docs/REFRESH.md`

- [ ] **Step 1:** Run the step locally for `lu` and `gb`; record seconds, peak memory, gzipped size, and 10 towns checked by eye against the map.
- [ ] **Step 2:** Regenerate fixtures; `uv run pytest`, `npm test`.
- [ ] **Step 3:** Local review (`/coderabbit`), PR, merge; tell the lead.

### Task 5: House prices and full fibre

**Files:** Create `pipeline/hah/cities/extras.py`; Modify `pipeline/hah/regions/gb.py` (`CITY_EXTRAS`), `pipeline/hah/regions/us_state.py`; Test `pipeline/tests/test_cities.py`; Docs `docs/DATA-SOURCES.md`

**Interfaces — Produces:** `land_registry_prices() -> Extra`, `ofcom_fibre() -> Extra`, `fcc_fibre(state: str) -> Extra`.

- Price: median of the last 12 full months of category A sales, postcode located through Code-Point Open, None under 20 sales. Scotland: None (Price Paid covers England and Wales).
- Fibre: premises-weighted FTTP share from Ofcom's newest postcode files.
- FCC: first find out whether the by-place summary downloads without an account. If it needs one, make a free account (Andrew allows these), key to `.envrc`. If it can't be had in half a day, US states list fibre under `missing` and DATA-SOURCES.md says why.

- [ ] **Step 1: Failing tests:** `test_price_median_needs_20_sales`, `test_price_window_is_12_full_months`, `test_fibre_is_weighted_by_premises`, `test_scottish_town_has_no_price`.
- [ ] **Steps 2–5:** red, implement, green, check each licence on the publisher's page, commit, PR.

### Task 6: Backfill the live versions

**Files:** Create `pipeline/scripts/backfill_cities.py`, `.github/workflows/backfill-cities.yml`; Test `pipeline/tests/test_cities.py`

- [ ] **Step 1: Failing test** `test_backfill_uploads_only_new_files`: the rclone call carries `--ignore-existing` and only `cities.json` and `cities-meta.json`; a region whose live version changed since planning is skipped.
- [ ] **Step 2:** Implement: fetch only the live version's manifest, `zones.pmtiles` and `walkability.pmtiles`, use the cached or freshly downloaded extract, gzip, upload.
- [ ] **Step 3:** Measure one small region on a GitHub runner and one large one on AWS without uploading. Send the lead the time, cost and estimate for all 80 regions. **Wait for the lead's answer** before uploading.
- [ ] **Step 4:** Upload `lu`, check the live URL and that the rest of the version is unchanged; then the rest in batches, each announced.

### Task 7: Journey times at points (engine)

**Files:** Modify `engine/src/query.ts`, `app/src/worker/engine.worker.ts`; Test `engine/src/query.test.ts`

**Interfaces — Produces:** `QueryEngine.minutesAt(t: TargetQuery, points: LngLat[]): Promise<(number | null)[]>`; worker `minutesAt(t, points): Promise<{ ok: true; minutes: (number | null)[] } | { ok: false; error: string }>`.

- [ ] **Step 1: Failing tests:** agrees with `run` + `explain` at the same points; null beyond the limit; a point off the network takes the best cell within 250 m; leaves `areaWalkability()` and `explain()` of the last search unchanged.
- [ ] **Steps 2–5:** red; implement from `runTarget`'s rasters without touching `last`/`lastRun`; green; commit.

### Task 7A: Cycle or drive to the station (engine, then the area search's screens)

**Files:** Modify `engine/src/transit.ts`, `engine/src/dijkstra.ts`, `engine/src/surface.ts`, `engine/src/query.ts`, `app/src/state/types.ts`, `app/src/state/url.ts`, `app/src/components/CommuteEditor.tsx`, `app/src/explain.ts`; Tests beside each; Docs `docs/ACCURACY.md`, `docs/ARCHITECTURE.md`

**Interfaces — Produces:**
```ts
type StationAccess = "walk" | "cycle" | "drive";
TargetQuery.toStation?: StationAccess;   TargetDraft.toStation?: StationAccess;   // absent = walk
TransitReach.stationNeed: Float32Array;  // like `need`, boarding rail, metro, ferry or coach only
SourceNode.baseS?: number;               // reverseDijkstra prunes where seconds - baseS > capS
computeStationReach(ds, roads, mode: "cycle" | "drive", transit, limitS, tuning): Promise<Reach>
STATION_ACCESS = { cycle: { capS: 1200, overheadS: 120 }, drive: { capS: 1800, overheadS: 300 } }
```

- [ ] **Step 1: Failing tests:** a home 8 min by car from a station whose train needs 40 min is inside 60 and outside 50 (8 + 5 + 40 = 53); a ride over the cap is out although the total fits; a bus stop is never driven to; walking results are unchanged when `toStation` is absent (existing fixtures, same areas); never slower than walking at any cell; a link without the field reads as walk, and the field survives a round trip; the choice shows only with a public transport mode ticked.
- [ ] **Step 2:** Red, then the engine part, green.
- [ ] **Step 3: Measure** bytes and seconds for 60 min to Kings Cross by train with drive access on live GB data, and write them in the spec. Over 40 MB or 10 s on a throttled phone profile: lower the caps and measure again.
- [ ] **Step 4:** The screens: one labelled choice under the public transport modes, with "We can't tell whether a station has parking." when Drive is chosen. Local review, PR, tell the lead.

### Task 8: Cities in the app: data, filters, state, address

**Files:** Create `app/src/cities/data.ts`, `app/src/cities/filter.ts`, `app/src/cities/state.ts` + tests; Modify `app/src/data/region.ts`, `app/src/state/store.ts`

**Interfaces — Produces:**
```ts
loadCities(base: string, manifest: RegionManifest, fetchFn?): Promise<CitiesFile | null>   // null = 404
hasCities(base, manifest, fetchFn?): Promise<boolean>                                       // key present, else HEAD
interface CityFilters { people: number; min: Record<string, number>; maxPrice: number; journey: { label: string; at: LngLat; mode: Mode; minutes: number; toStation?: StationAccess } | null }
matchTowns(f: CitiesFile, flt: CityFilters, minutes: Record<string, number | null> | null): CityTown[]
blockingFilter(...): { id: string; towns: number } | null   // the filter whose removal gives the most towns
citiesPath(id: string): string | null                       // "/gb/cities"
```
`View` gains `"cities"`. `regionFromPath("/gb/cities")` is `"gb"`; entering a region keeps `/cities` in the address. `useApp.openCities()` / `closeCities()` push and pop history, so the browser's back works.

- [ ] **Step 1: Failing tests:** path parsing (`/us/sc/cities`, `/gb/cities/`); 404 → null and a direct visit falls back with the notice "Comparing towns isn't ready for <region> yet."; a 500 → an error with Try again, not "not ready"; a town without a price fails only a price filter; `blockingFilter` names the right one; share-link hashes still decode.
- [ ] **Steps 2–5:** red, implement, green, commit.

### Task 9: The screen

**Files:** Create `app/src/cities/CitiesView.tsx`, `app/src/cities/CitiesView.test.tsx`; Modify `app/src/App.tsx`, `app/src/components/StepFlow.tsx` (button between the example and `RegionAbout`), `app/src/map/MapView.tsx` (towns source: dots, outline of the selected one), `app/src/styles.css`

"Find areas here" sets `area` to the town's outline box (kind `bbox`, label the town), keeps the journey (with how they get to the station) as the one target when set, and opens the neighbourhood question (step 3) so the person can narrow further. Copy: button "Not sure which town? Compare towns"; heading "Compare towns in <region>"; "38 towns fit"; "Find areas here".

- [ ] **Step 1: Failing tests:** the button is absent without cities; each row shows people plus only the filters in use; "How we count this" shows `how`; a missing criterion reads "Not available in <region>"; empty list names the blocking filter and loosens it on press; journey error keeps the list; stale journey answers dropped; Find areas here gives the expected `SearchState` with and without a journey.
- [ ] **Steps 2–4:** red, implement (read `PRODUCT.md`, `DESIGN.md`, `LLM_UI_SMELLS.md` first), green.
- [ ] **Step 5:** Commit.

### Task 10: End to end, docs, ship

**Files:** Create `app/e2e/cities.spec.ts`; Modify `app/e2e/mobile.spec.ts`, `PRODUCT.md`, `DESIGN.md`, `docs/roadmap/06-city-finder.md`, `docs/ARCHITECTURE.md`; Create `docs/sessions/2026-Q4/<date>-city-finder.md`

- [ ] **Step 1:** E2E: first screen → Compare towns → filter → journey → Find areas here → an answer; back returns to the list with its filters; `/gb/cities` direct; 44 px controls at 390 px wide.
- [ ] **Step 2:** Screenshots at phone and desktop width; run the UI checklist (section 4); fix.
- [ ] **Step 3:** Full suites, local review, PR (mention once that the journey is kept), merge after the backfill; check production for `gb`, `us-sc` and one region without prices; session record; tell the lead.
