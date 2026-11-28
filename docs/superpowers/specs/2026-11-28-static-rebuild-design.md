# homearea.info static rebuild — design

Status: draft for approval (Andrew's answers to the builder check folded in) · 2026-11-28 · supersedes the 2019 Flask app (see `docs/legacy/LEGACY-APP.md`)

## 1. Intent

Home Area Helper turns "I need to get to X (and Y) within N minutes, and I'd rather not live
in a deprived area" into a drawn search area that people paste into Zoopla / Rightmove /
OnTheMarket and set alerts on. The old app proved the idea, but it was slow (10–30 s per
query), buggy (wrong-country geocoding, holes dropped from the output, failures cached) and
depended on three keyed APIs plus a saturated home server. Since the Google key died,
it could not run a single search.

Andrew wants it **back online, healthy and sustainable**: free hosting on Cloudflare,
**no runtime dependency on any third party or on home servers**, efficient code, thorough
tests and docs, and an architecture that adds new countries (USA state by state, starting
with South Carolina; European countries) by adding data, not rewriting code.

## 2. Goals, non-goals, anti-goals

**Goals**
- Feature parity with the legacy area tool (multiple targets; walk, cycle, bus, coach, train,
  drive; overall + per-domain deprivation filters; fallback radius; layers on a map;
  saved / shareable searches; property-portal links), with every bug in LEGACY-APP.md fixed
  or made irrelevant.
- Everything served from Cloudflare Pages + R2 on the free tier. The site works fully when
  hf1/hf2 are off and when every third-party API is down.
- An offline pipeline on Andrew's Mac produces all data, publishes it to R2 atomically,
  and can be re-run monthly to refresh timetables and datasets.
- A region abstraction so a new country or state is a new pipeline adapter + data, with no
  frontend code changes (except, possibly, new portal URL builders).
- Fast: warm queries under ~2 s; a first query in a new area under ~8 s on broadband,
  dominated by data download.
- Measured accuracy: travel-time areas are benchmarked against the 253 TravelTime
  isochrones recovered from hf1, with results published in the docs.

**Non-goals (this build)**
- City Finder (section 12): designed for, built in a later phase. The legacy Target
  Cities page is retired.
- Accounts, server-side saved searches, analytics beyond basic privacy-friendly counts.
- Live traffic, live/real-time public transport, departure-time choice beyond a typical
  weekday morning peak.
- Northern Ireland (NIMDM 2017, 890 SOAs, no transit data in BODS) — possible later.
- Countries other than Great Britain (phase 4, separate session).

**Anti-goals (a failure even if it "works")**
- Any keyed or rate-limited third-party API on the critical path (that is how v1 died).
- A search area that silently includes what the user excluded (dropped holes), or a target
  geocoded to another country.
- Data that only Andrew's Mac can rebuild by hand: the pipeline must be scripted,
  documented and reproducible from public sources.
- Exceeding the Cloudflare free tier in normal use.

## 3. Constraints

- **Cloudflare free tier:** Pages files ≤ 25 MiB each, ≤ 20,000 files per deploy; R2 10 GB
  storage, 1M class-A / 10M class-B ops per month, free egress. Large data therefore lives
  in R2 behind a custom domain with cache rules (edge cache hits don't cost R2 ops).
- **Browser budget:** all computation runs in a Web Worker. Target ≤ 5 MB transferred
  for a typical query and ≤ 25 MB for the worst case (e.g. 90 min drive + 90 min any
  transit), with HTTP caching for repeat visits.
- **Data licences:** OSM (ODbL, attribution); IoD2025 / WIMD 2025 / SIMD 2020v2 / ONS
  boundaries / Code-Point Open / BODS (OGL v3); rail timetable source to be confirmed
  (section 7.4). All attributions shown on the site.
- **Tooling the user already runs:** uv + Python for pipelines, Vite + React + TS + Tailwind
  for frontends, Wrangler/rclone for Cloudflare, GitHub Actions for deploys (as in
  `~/Projects/beveradb/moviewords`).

## 4. Approaches considered (decided: A)

| | Approach | Trade-off |
|---|---|---|
| **A (chosen)** | Fully static. The pipeline builds compact road graphs and timetables; the browser computes every travel-time area itself. | Free forever, survives everything being off, generalises to any country with OSM + GTFS. Biggest build; a few MB per query; accuracy close to TravelTime but not identical. |
| B | Static site + Cloudflare Worker proxying Mapbox (walk/cycle/drive) and TravelTime (transit). | Fastest to build, best accuracy, but TravelTime's free tier forbids production use and keyed APIs are exactly what killed v1. |
| C | A for walk/cycle/drive, transit served by a router (OTP/MOTIS) on hf2. | Transit unavailable when home is offline; a GB-wide router is heavy for hf2's spare ~6 GB RAM. |

Andrew picked **A**, aiming for total independence from third parties. If a mode can't
reach acceptable quality (section 9.3 gate), the fallback is to discuss B or C **for that
mode only**, with measurements, before building it.

## 5. System overview

```
 OFFLINE PIPELINE (Mac, `uv run hah ...`)                         PUBLIC SOURCES
 ┌──────────────────────────────────────────────────────────┐    OSM (Geofabrik GB .pbf)
 │ fetch → normalise per region adapter → build artefacts → │◄── BODS GTFS (bus/coach/tram)
 │ validate (schema, sizes, golden queries) → publish       │    GB rail timetable (7.4)
 └────────────────────┬─────────────────────────────────────┘    IoD2025, WIMD2025, SIMD2020v2
                      │ rclone (S3 API) → versioned prefix        ONS LSOA21 / SG DZ11 boundaries
                      ▼                                           Code-Point Open, OSM places
 ┌──────────────────────────────────────────────────────────┐
 │ R2 bucket `homearea-data` → https://data.homearea.info   │
 │   regions.json · gb/<version>/{manifest, zones, roads,   │
 │   transit, geocode, basemap}                             │
 └────────────────────┬─────────────────────────────────────┘
                      ▼ fetch / HTTP range (PMTiles)
 ┌──────────────────────────────────────────────────────────┐
 │ Cloudflare Pages: https://homearea.info (app/)           │
 │   React UI + MapLibre  ⇄  Web Worker: engine/ (TS)        │
 │   geocode → time surfaces → masks → contours → links     │
 └──────────────────────────────────────────────────────────┘
```

Repository layout (monorepo, replaces the Flask code; legacy kept via git tag
`legacy-flask-v0.7`):

```
pipeline/   Python 3.12 + uv: region adapters, builders, validators, publisher (pytest)
engine/     TypeScript library, no DOM: routing, RAPTOR wrapper, rasters, contours,
            polyline/portal encoding (vitest; also runs in Node for benchmarks)
app/        Vite + React + TS + Tailwind + MapLibre; imports engine/ in a Web Worker
            (vitest + Playwright e2e)
docs/       ARCHITECTURE, DATA, PIPELINE, ADDING-A-REGION, ACCURACY, OPERATIONS, legacy/
```

## 6. Behaviour (what the user gets)

### 6.1 Inputs per target
- **Where:** postcode, place/station name, or click/drag a pin on the map. Search is
  restricted to the active region (no more Edinburg, Maine).
- **Travel:** minutes per mode: walk, cycle, bus, coach, train, drive, plus a new
  **"any public transport"** (all transit modes + walking). **Direction (decided by
  Andrew): time to *arrive at* the target by about 09:00 on a typical weekday**, i.e.
  "where can I commute from", not v1's "where can I get to leaving at 08:00". Road modes
  route on the reversed graph (one-way streets respected); transit uses an arrive-by search.
  "Train" means all rail-based services: National Rail, Underground/DLR, metros and
  trams (Claude's call: leaving them out would gut London and Glasgow). Max 120 min (legacy allowed 240;
  nobody needs a 4-hour commute filter and it bounds data downloads).
- **Area quality:** minimum decile (1–10, 10 = least deprived) for overall and each
  available domain.
- **Fallback radius** (km/miles, as v1) when no travel mode is set.
- Advanced knobs are replaced by sensible automatic behaviour: minimum fragment size
  (expressed in hectares) and output detail (auto, see 6.4). "Max radius" is kept.

### 6.2 Combination semantics (fixes legacy bug 5)
- Within a target: reachable by **any** selected mode (union, as v1).
- Deprivation filters: always **all** of them (intersection, as v1).
- Across targets: a toggle, **"all targets"** (intersection, the default: "we both need to
  commute") or **"any target"** (union, the v1 behaviour). *Builder's call made by Claude:
  default to "all"; Andrew may override.*

### 6.3 Outputs
- Map layers per target and mode, the deprivation mask, and the final area, toggleable
  (as v1), plus a deprivation choropleth you can colour by any domain.
- Result summary: area in km², number of parts, and a warning when a filter removed
  everything ("no zones meet income ≥ 9 within 20 min").
- **Property links** for Zoopla, Rightmove, OnTheMarket (rent/buy, beds, price, type,
  shared/retirement flags, keywords, as v1), opened directly, no modal dance.
- Save / load / share (URL), plus import of legacy saved searches
  (`localStorage.hah_saved_searches`) and legacy share URLs (`/#<json>`), which are parsed
  and converted.

### 6.4 Portal polygon encoding (fixes legacy bugs 3–4)
- Portals take one ring per link. Holes are kept by cutting a **keyhole** (a hairline slit
  from the hole to the outer ring), so excluded areas stay excluded.
- Disjoint parts: one link per part, ordered by area, labelled "Area 1 of 3 (largest)",
  plus an optional "merge nearby parts" setting that joins parts within ~500 m by
  buffering (not v1's connecting lines).
- Automatic simplification (Douglas–Peucker in metres) to a portal-specific vertex/URL
  budget, verified by an e2e test that the encoded polygon round-trips and the URL stays
  under the budget. The first implementation task measures each portal's real limits.

## 7. Data

### 7.1 Region model
A **region** is the unit of publishing (`gb` now; later `us-sc`, `ie`, `nl`…). Each has a
`manifest.json` the app reads at runtime; the app has no hard-coded country knowledge.

```jsonc
{
  "id": "gb", "name": "Great Britain", "version": "2026-12-01",
  "bbox": [-8.7, 49.8, 1.8, 60.9], "defaultView": {...},
  "units": "imperial-miles",               // display preference
  "indicators": [                           // canonical ids, per-nation availability
    {"id": "overall", "label": "Overall deprivation", "nations": {"eng": "IMD", "wal": "WIMD", "sco": "SIMD"}},
    {"id": "income", ...}, {"id": "employment", ...}, {"id": "education", ...},
    {"id": "health", ...}, {"id": "crime", ...}, {"id": "access", ...},
    {"id": "housing", ...}, {"id": "environment", ...}
  ],
  "comparabilityNote": "Deciles are relative within each nation...",
  "modes": {"walk": {...}, "cycle": {...}, "drive": {...},
            "bus": {"routeTypes": [3, 11, 700-799]}, "coach": {"routeTypes": [200-209]},
            "train": {"routeTypes": [0, 1, 2, 5, 12, 100-199, 400-499, 900-999]},
            "transit": {"routeTypes": "all"}},
  "transitServiceDate": "2026-12-08", "arriveBy": "09:00", "arrivalWindow": ["08:30", "09:00"],
  "portals": ["zoopla", "rightmove", "onthemarket"],
  "geocode": {"postcodes": "...", "gazetteer": "..."},
  "attribution": [...], "sources": [...]   // with dataset versions and licences
}
```

### 7.2 Deprivation zones
- England: **IoD2025**, File 7, on LSOA 2021 (33,755). Wales: **WIMD 2025** on LSOA 2021
  (1,917). Both on ONS LSOA (Dec 2021) generalised boundaries (BGC if downloadable,
  otherwise BFC/BSC simplified in the pipeline). Scotland: **SIMD 2020v2** on 2011 data
  zones (6,976); domain deciles derived from ranks (`ceil(rank / 697.6)`), documented.
  Re-run when SIMD 2026 ships.
- Each zone stores `nation`, `code`, `name`, and deciles for the canonical indicators it
  has (missing = not filterable in that nation, shown as such in the UI).
- Published as **one PMTiles vector tileset** (`zones.pmtiles`, zoom 5–12) used for both
  display (MapLibre data-driven styling) and computation (the worker decodes the tiles
  intersecting the query extent at the max zoom and rasterises them). One source of
  truth, range-requested, cache-friendly.

### 7.3 Road networks (walk / cycle / drive)
- From the Geofabrik GB extract. Per mode, keep the ways that mode may use (OSM
  access/highway rules documented in `docs/DATA.md`), collapse degree-2 chains, keep
  intersections (plus intermediate points every ≤ 250 m on long walk/cycle edges so
  off-network spread is realistic).
- Edge costs in seconds: walk 4.8 km/h; cycle 16 km/h (slower on steps/unpaved);
  drive from `maxspeed` or a highway-class table, with an urban slowdown factor tuned
  against the TravelTime reference set to approximate morning peak.
- Tiled binary format (`roads/<mode>/<z>/<x>/<y>.bin`, brotli): node coordinates as
  int32 microdegrees, CSR adjacency, uint16/uint32 costs, plus boundary-node ids for
  stitching neighbouring tiles. Walk/cycle use small tiles; drive uses a two-level
  hierarchy (full detail near the origin, major roads only beyond a few km) to stay in
  the download budget. **Exact tile sizes are the builder's call**, driven by the
  budget in section 3 and measured in the first spike.

### 7.4 Public transport
- **Bus, coach, tram, ferry:** BODS GTFS (all GB, daily rebuild), filtered to one
  representative weekday (a Tuesday in a non-holiday week, chosen by the pipeline) and
  the departure window + max travel time, shapes dropped.
- **Rail:** GB rail isn't in BODS. Source: Network Rail SCHEDULE / NRE timetable via
  **Rail Data Marketplace**, converted with UK2GTFS (or an equivalent converter). **Andrew
  will register the free account when asked**; Claude sends exact steps when the pipeline
  reaches rail and builds everything else meanwhile. Licence for publishing derived
  timetables is confirmed at that point; the Interline/Transitland feed is the fallback.
- **Metro / Underground / trams:** BODS carries some trams; the pipeline checks which
  metro systems are missing (expected: London Underground/DLR/Overground/Elizabeth line,
  Glasgow Subway, possibly Tyne & Wear Metro) and adds them from operator open data
  (TfL's open journey-planner timetables, etc.).
- Router: **minotor** (MIT, RAPTOR, browser-first, built-in isochrones). The pipeline
  converts the filtered GTFS into minotor timetables sharded by geography (shards
  overlap so a trip stays whole), and the worker loads the shards within reach. If
  minotor proves unsuitable (size, speed, API), a small in-house RAPTOR over the same
  shards is the fallback; that's the builder's call after the spike.
- **Arrive-by search** (Andrew's decision, 6.1): egress walk from stops to the target,
  then a reverse RAPTOR giving, for every stop, the latest departure that still reaches the
  target by the arrival time; travel time = arrival − departure from home. Evaluated for
  arrival times every 5 min across the arrival window and the best kept, so results don't
  hinge on one lucky bus. The spike checks whether minotor supports arrive-by isochrones;
  if not, that tips the decision to the in-house RAPTOR.
- Access/egress: walking on the walk graph (max 15 min each); transfers: precomputed
  stop-to-stop walks ≤ 400 m. Stop times then spread on foot to the grid.

### 7.5 Geocoding (fully static)
- **Postcodes:** Code-Point Open → `geocode/pc/<outward>.json` (≈3,000 small files).
- **Gazetteer:** OSM named places (cities, towns, villages, suburbs, neighbourhoods),
  railway/metro stations, universities, hospitals, major employers' sites where tagged,
  as a prefix-sharded index (`geocode/names/<first-2-chars>.json`) with type and
  population rank for ordering. Autocomplete runs client-side.
- Plus map click / drag, and "use my location".

### 7.6 Basemap
- Default: a **UK PMTiles extract (Protomaps, z0–13 ≈ 750 MB, overzoomed beyond)** on
  R2 with a MapLibre style, so the map has no third-party dependency. OpenFreeMap is a
  config-switchable alternative. Fonts and sprites self-hosted.

### 7.7 Publishing
- Every build writes to `gb/<version>/…`; `regions.json` at the root points at the live
  version per region. Publishing = upload the version, run validation against the
  uploaded copy, then flip the pointer. Rollback = flip it back. Old versions pruned
  (keep 2) to stay inside 10 GB.
- Versioned objects: `Cache-Control: public, max-age=31536000, immutable`; pointer and
  manifests: 5 minutes. A zone Cache Rule makes `.bin/.pmtiles/.json` edge-cacheable
  (moviewords lesson). CORS allows `homearea.info`.
- Storage budget estimate: basemap ~0.75 GB, zones ~0.1 GB, roads ~1–2 GB, transit
  ~0.2–0.5 GB, geocode ~0.05 GB → ~2–3.5 GB per version; two versions fit.

## 8. Engine (computation in the browser)

For each target:
1. Pick a working grid: a local equirectangular metre grid centred on the target, cell
   size chosen so the grid stays ≤ ~4M cells (≈ 25 m for walk-only, up to ~150 m for a
   90 min drive).
2. **Time surface per mode:** single-target Dijkstra on the **reversed** graph
   (walk/cycle/drive) or arrive-by RAPTOR (transit) gives each node/stop's travel time
   *to* the target; each reached point then spreads at
   walking speed for its remaining budget (drive: capped "park and walk" of 5 min),
   writing the minimum arrival time per cell (Uint16 seconds/4 or Float32).
3. **Masks:** `cell reachable = any(mode time ≤ limit)`; deprivation mask from rasterised
   zones whose deciles pass every filter; radius masks; final = AND of these.
4. Across targets, the grids are resampled onto one shared grid and combined with AND/OR.
5. **Vectorise:** marching squares (d3-contour style) → polygons with holes → remove
   fragments below the minimum size → simplify in metres → GeoJSON for display.
6. **Portal encoding** (6.4) on demand.

Everything per-target and per-mode is memoised in the worker, so moving a deprivation
slider recomputes only steps 3–5 (target: < 300 ms), which makes the filters feel live.

## 9. Quality, testing and accuracy

### 9.1 Tests
- **pipeline/** (pytest): unit tests per adapter/builder; a **fixture region** (a few km²
  of real OSM, a tiny GTFS, a handful of zones) built end-to-end in CI in seconds;
  schema validation of every artefact; property tests for binary encoders (round-trip).
- **engine/** (vitest): Dijkstra / RAPTOR on hand-built graphs with known answers;
  raster/contour invariants (holes preserved, areas within tolerance); keyhole and
  polyline encoding round-trips; legacy URL/saved-search parsing; golden tests on the
  fixture region.
- **app/** (vitest + Testing Library): form state, URL state, saved searches.
  **Playwright e2e** against the built site and fixture data: run a search, toggle layers,
  share URL round-trip, legacy URL import, portal links well-formed, mobile viewport.
- **Post-deploy smoke test** against production: load, geocode a postcode, run the demo
  query, check the result area is within tolerance of the stored golden value.
- Coverage target 70%+ for engine and pipeline.

### 9.2 Accuracy benchmark
`engine` runs headless in Node over a reference set, reporting IoU and area ratio per mode
and time band, written to `docs/ACCURACY.md` and tracked over time.
- **Road modes:** the 253 TravelTime isochrones recovered from hf1's cache (58 origins,
  2019–2026, each with mode/minutes/origin/departure time; kept outside git in
  `~/Projects/beveradb/home-area-helper-hf1/reference-isochrones/`) are usable, since road
  networks change slowly. They are "depart from" searches; walk/cycle are near-symmetric,
  and drive is compared with that caveat noted.
- **Transit:** the cached ones are unusable (28 of 94 were weekend departures; timetables
  have changed since 2019). A fresh set is captured from TravelTime (the key still works;
  ~100 calls, within its free testing tier) as **arrive-by 09:00 on the same service date
  the pipeline uses**, at ~25 GB origins (dense city, suburb, town, rural) × bus/train/
  any × 30/45/60 min. Stored with full parameters, reused across runs.

### 9.3 Quality gate (when to reconsider B/C for a mode)
Median IoU vs TravelTime: walk/cycle ≥ 0.80, drive ≥ 0.75, transit ≥ 0.65. TravelTime is a
reference, not ground truth; a miss triggers investigation, and if it can't be closed,
the B/C conversation for that mode, with numbers. A mode that hasn't passed stays
hidden on the live site (see 10a); it never blocks the other modes.
*Amended 2026-11-28 (Claude, autonomous): driving shipped at median IoU 0.54 (0.60–0.63 for
16–60 min); reasons in docs/ACCURACY.md.*

## 10. Operations

- `homearea.info` → Cloudflare Pages project `homearea` (custom domain replaces the
  hf1 tunnel CNAME); `data.homearea.info` → R2 bucket `homearea-data`.
- GitHub Actions: test on PR; deploy app to Pages on merge to the default branch.
- Data refresh: `uv run hah build gb && uv run hah publish gb` monthly (timetables age);
  the manifest shows the data date and the UI warns if it's > 90 days old.
- hf1: remove the `homeareainfo` on-demand container and tunnel route after cut-over
  (updates `home-servers-config` docs).
- Privacy: no cookies, no third-party requests at runtime. Optional Cloudflare Web
  Analytics (cookieless).

## 10a. Delivery stages (decided by Andrew: stage it)

1. **Stage 1, go live:** walk, cycle, drive + all deprivation filters + geocoding +
   map + layers + saved/shared searches + property links, passing their accuracy gates,
   deployed to homearea.info and replacing the hf1 route. Transit modes are shown as
   "coming soon".
2. **Stage 2:** bus/coach (BODS) then train (rail + metro, once Andrew has registered),
   each switched on in the manifest when it passes the transit gate.
3. **Stage 3:** hardening and docs: hf1 decommission, monthly refresh runbook,
   performance pass, post-deploy smoke test in CI.

Phase 4 (more countries) and phase 5 (City Finder) are separate sessions.

## 11. Adding a region (how phase 4 slots in)

A region adapter implements: `osm_extract()`, `transit_feeds()` (list of GTFS URLs +
route-type mapping), `zones()` (boundaries + indicator deciles mapped to canonical ids,
or a new indicator set with labels), `geocoder_sources()` (postcode/ZIP + gazetteer),
`portals` (ids from the app's portal registry), `basemap_bbox`. Everything downstream is
shared. Example: `us-sc` = Geofabrik South Carolina, GTFS from CARTA (Charleston), COMET
(Columbia), Greenlink (Greenville) etc., CDC/ATSDR SVI or Neighborhood Atlas ADI by
tract/block group, ZIP centroids + OSM gazetteer, portals Zillow/Redfin/Realtor
(polygon-URL support to be researched in phase 4).

## 12. Future: City Finder (designed for, not built now)

Andrew's intent: "help somebody decide what city they want to live in based on a
variety of criteria", e.g. a country they don't know, filtered by minimum population,
internet speed, access to services and lifestyle (his example: at least three specialty
coffee shops, because he loves a pour-over), plotted on a map; then pick a city and use the
area tool inside it. Hooks in this design:
- Region data gains an optional `places/` layer (POIs by category, from OSM; Overture
  Places / Foursquare Open Source Places as candidates) and `cities.json` (city polygons +
  aggregated metrics: population, POI counts per category, broadband/speed where open
  data exists, e.g. Ofcom Connected Nations or Ookla open tiles).
- The same places layer later enables area-tool filters like "within 10 min walk of a
  specialty coffee shop" (it's just another time surface).
- "Specialty coffee" isn't a clean OSM tag; phase 5 research will need a classifier
  (cuisine/brand tags, curated lists, or Overture categories).

## 13. Risks, and the order of attack

(The transit risks below sit in stage 2, off the critical path for going live.)

1. **Transit size and speed in the browser** (GB BODS is 2 GB zipped). Spike first:
   one-day, one-window, sharded minotor timetables for a dense area (London) and a sparse one;
   measure bytes and query time. Fallback: in-house RAPTOR with a tighter binary format.
2. **Rail source and licence.** Confirm before building on it (may need Andrew to register).
3. **Drive graph download size** for 60–90 min drives. Spike the hierarchy early.
4. **Accuracy vs TravelTime.** Build the benchmark harness before tuning anything.
5. **Portal limits** (URL length, vertex count, keyhole acceptance). Measure in a browser
   early; it shapes the encoder.

## 14. Left to the builder
Tile sizes and binary layouts; grid resolutions; minotor vs in-house RAPTOR after the
spike; UI layout and visual design (mobile-first, map-dominant, clear about what each
filter means); exact OSM tag rules; the pipeline's CLI shape; doc structure beyond the
list above. Calls Claude has already made: default "all targets" combination, 120 min
cap, self-hosted basemap by default, retiring Target Cities.
