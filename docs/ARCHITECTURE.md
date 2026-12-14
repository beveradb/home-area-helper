# Architecture

How homearea.info works, why it's built this way, and where to change things. The design
decisions are recorded in `docs/superpowers/specs/2026-11-28-static-rebuild-design.md`.

## System overview

```
 OFFLINE (a Mac, monthly)                                         PUBLIC SOURCES
 ┌──────────────────────────────────────────────────────────┐    Geofabrik GB OSM extract
 │ pipeline/  `uv run hah build gb`                          │◄── IoD2025 · WIMD 2025 · SIMD 2020v2
 │  zones → roads → geocode → basemap → manifest            │    ONS LSOA21 · SG data zones 2011
 │ `uv run hah publish gb`  (rclone → R2, validate, flip)   │    OS Code-Point Open · Protomaps build
 └────────────────────┬─────────────────────────────────────┘
                      ▼
 ┌──────────────────────────────────────────────────────────┐
 │ R2 bucket homearea-data  →  https://data.homearea.info    │  edge-cached (zone cache rule),
 │  regions.json  (pointer, 5 min)                           │  CORS *, gzip Content-Encoding
 │  gb/<version>/manifest.json · zones.pmtiles ·             │  for json/bin/pbf
 │    roads/{walk,cycle,drive}/z/x/y.bin · geocode/… ·        │
 │    basemap/gb.pmtiles + fonts + sprites   (immutable)      │
 └────────────────────┬─────────────────────────────────────┘
                      ▼  fetch + HTTP range requests
 ┌──────────────────────────────────────────────────────────┐
 │ Cloudflare Pages: https://homearea.info  (app/)           │
 │  React UI · MapLibre (pmtiles protocol)                   │
 │  Web Worker: engine/  QueryEngine                          │
 └──────────────────────────────────────────────────────────┘
```

There is no server-side code. hf1/hf2 aren't involved at runtime.

## The query, step by step (`engine/src/query.ts`)

A search has three independent, optional criteria, ANDed (since 2026-11-29):

| Criterion | Query field | Needs |
|---|---|---|
| Commute | `targets[]` (+ `combine`) | road graphs |
| Where to look | `extent`: a circle around a place, or a lon/lat box (the map view) | nothing |
| Neighbourhood | `filters.deprivation` (deciles), `filters.walkability` (score) | zones / walkability tiles |

A search needs at least one target or an extent. Without targets the grid covers the extent
(≤ 50 miles radius or a 160 km box, so ≥ ~100 m cells at the largest). Filters apply to the
whole search, after targets are combined; before 2026-11-29 they were per target (old share
links and saved searches are migrated by taking the strictest value per indicator).

For each target:

1. **Snap** the pin to the road graph (`surface.ts:snapToGraph`): every usable node within
   ~120 m becomes a source, costed at walking speed; failing that the nearest within 2 km;
   failing that, "no roads near this point". For driving, motorway and slip-road nodes are
   not usable (you can't start or stop there).
2. **Arrive-by search** (`dijkstra.ts`): Dijkstra over *incoming* edges gives, for every
   node, the time to travel from it to the target. Tiles load lazily as the frontier
   reaches them; edges into unloaded tiles are parked and replayed once loaded
   (label-correcting, so late improvements propagate). Edge times are free-flow times from
   the pipeline × a per-road-class factor from the manifest's `tuning` (peak traffic).
3. **Rasterise** (`surface.ts:rasterizeReach`) onto a local metre grid sized from what was
   actually reached (≤ 2.5M cells, ≥ 15 m cells): node times plus samples along every edge,
   then a capped walk off the network (two-pass chamfer transform).
4. **Per-mode mask**: cells within the time limit, then a morphological **closing**
   (`morph.ts`) that fills gaps between nearby reachable roads without growing the edge. The
   union over modes is the travel area. No modes: a circle of the fallback radius.
5. **Max radius** circle, if set.

Then, for the search as a whole:

6. **Combine** targets: resampled onto one grid and ANDed ("near all of them", the default)
   or ORed. No targets: the extent's own grid, all cells in.
7. **Extent** mask (circle or box), if set.
8. **Deprivation** (`zones.ts`): decode the zone vector tiles covering the grid (zoom chosen
   from the cell size), scanline-fill each zone's index into a raster, then a lookup per zone
   turns filters into a mask. A zone whose nation doesn't publish a filtered indicator fails
   that filter.
9. **Walkability** (`zones.ts:loadWalkabilityForGrid`): the same tile decoding and fill for
   the 10-point score bands; cells in a band below the minimum (or in no band) fail.
10. Mask = travel ∧ extent ∧ zones ∧ walkability → **contours** (`contour.ts`, d3-contour; holes
   kept, fragments < 2 ha dropped, simplified to half a cell). The cells removed by steps 8–9
   are returned as `excluded`, for the "ruled out by your filters" layer.

If the result is empty, `emptyBecause` names the limit or filter responsible.

11. **Areas** (`areas.ts`): each polygon of the result is an area the app can name and link
    to. Cells are labelled by polygon, and each area gets its size, a point inside it, and the
    shortest journey to each target (the minimum of that target's per-mode time rasters over
    the area's cells). `QueryResult.areas` lists them, largest first. Mean walkability per area
    comes from a separate call, `areaWalkability()`, so a commute-only search isn't held up
    fetching walkability tiles.

Searches, zone and walkability rasters and per-mode results are memoised in the worker: one
search at 30 min answers 20 min; changing a filter re-runs only steps 8–11. There is no run
button: the app runs the search (debounced) whenever it can be answered, which means a place
or an area is set and every placed target has a way of travelling.

### Portal links (`portals.ts`)

Each portal accepts one polygon per search, as a Google encoded polyline. For each separate
part (largest first, up to 8) the polygon's holes are joined to the outer ring with zero-width
"keyhole" slits, so excluded neighbourhoods stay excluded, and the ring is simplified until
the URL-encoded polyline fits the portal's budget. `areaLinks` does this for one area, which
is what the app's "Homes" sheet uses.

## The app (`app/src`)

The UI is "Guided cards" (see `PRODUCT.md`, `DESIGN.md` and
`app/.impeccable/surfaces/src-app-tsx.md` for the brief and direction contract):

- **Three views** behind a tab bar: Search, Areas, Saved. On a phone the map shows only on
  Areas; on desktop the views sit in a left column and the map fills the rest.
- **Search** is three questions on a first visit (`StepFlow`): somewhere to get to (one, two or
  more, none), then the place and how you'd travel or a town to look in, then the
  neighbourhood. After that, or when a link or saved search is opened, it's the whole search
  on one screen (`SearchSummary`).
- **Areas** shows chips for the search (each opens one editor in a sheet), the map, and a card
  per area with its name, journey time, walkability and a Homes button. Small pockets (under
  3% of the biggest area, or 0.08 km²) are folded away.
- **Criteria are data-driven** (`criteria.ts`): walkability and every deprivation indicator in
  the manifest become a criterion with levels in words. The steps, chips and empty-result
  helpers all read that list, so a region with different indicators needs no UI change.
  `FEATURED_INDICATORS` picks which show before "More detail".
- **How the scores are made** (`components/MethodSheet.tsx`, `methodology/`): a sheet for the
  curious, opened from How this works and from where the neighbourhood score is chosen. Each
  region's own account of its measure, roads, public transport and place search is a module,
  `methodology/regions/<id>.ts` (every US state shares `us.ts`, given the state's name), loaded
  by `loadMethodology` (`methodology/index.ts`) through `import.meta.glob`, so each is its own
  chunk and none is in the main bundle. What every region shares (our own index, the 1 to 10
  scale, walkability, travel times) is in `methodology/shared.ts`. Whom areas are compared with
  (`rankingLine`, `methodology/ranking.ts`) is synchronous, from the manifest and a small table of
  regions ranked within parts (GB by nation, Canada by province, Brazil by state), so the line
  under the score needs no content loaded. `methodology.test.ts` fails when a region in
  `REGIONS` has no module.
- **Region pages** (`seo/`, `scripts/prerender.mjs`): every region's address (`/gb`, `/us/sc`) is a
  file of its own, `dist/gb.html`, `dist/us/sc.html` (Cloudflare Pages serves `gb.html` at `/gb`;
  `gb/index.html` would be served at `/gb/`). `npm run build` builds the app, then builds
  `seo/page.tsx` for Node (`vite build --ssr`, into `dist-ssr`) and runs `prerender.mjs`. That
  script takes the built `index.html`, swaps the head between its `<!-- page -->` markers for the
  region's own (title, description, canonical, `og:` tags with the region's example picture, JSON-LD),
  and puts the region's first screen, as the app draws it, inside `#root`. When the app mounts,
  React replaces that markup with its own. The app names the address's region from the first paint
  (`earlyRegion` in `store.ts`, names from `seo/names.json`), with its example picture, so nothing
  moves when it does (e2e `region-pages.spec.ts`). The About block, at the foot, waits for the
  region's data and explainer, so below the fold it goes and comes back a moment later. The screen's words live in one place for both (`intro.ts`,
  `firstScreen.ts`). Its last block, "About the data in <region>" (`components/RegionAbout.tsx`,
  words from `seo/about.ts`), shows in the app too (Andrew, 2026-12-13): the score's summary from
  the region's explainer, the ways of travelling and whose timetables, walkability, and where the
  homes come from. The page needs region facts without the network, so `seo/regions.json` is a
  snapshot of the published manifests (`npm run region-snapshot`). `seo/regions.live.test.ts`
  fails in the nightly live checks when it goes stale, and `about.test.ts` fails when it lacks a
  region in `REGIONS`. `_redirects` must not name a region's address: its rules apply even where a
  file matches.
- **Place search** (`PlaceSearch.tsx`, `geocode.ts`, `coords.ts`): one box takes what people
  copy from a map app: an address, a business or building, a postcode or ZIP code, a town,
  coordinates, a map link or a Plus Code, an OS grid reference, or a Zillow, Redfin or
  Realtor.com listing link (read as the address in it). All of it is read from the region's own
  files (see DATA.md `geocode/`), with nearer matches first when the search already has a place
  or a zoomed-in map. A town part may name the place's county or district ("Wick, South
  Gloucestershire"), and each comma part is tried as the town; in a US region a place in the
  home state wins a tie with one over the state line. A word naming a kind of thing may stand
  in for one in the name ("Stamford Bridge stadium", "Bath uni", "BMW plant"). When nothing
  matches well, misspelt words are put right from the words in the index files they'd be in
  ("Collage St", "Picadilly Circus"), and place names within an edit or two ("Cheltnam"). When nothing matches, the other regions are searched (`data/elsewhere.ts`)
  and a match is offered with "Switch to <region>", which moves the search there with that
  place filled in. "Use where I am now" asks the browser for a position.
- **Why not here?** (`CheckSheet.tsx`, `explain.ts`, `QueryEngine.explain`): once there's an
  answer, tapping the map anywhere outside it (or "Check a place" and a search) checks that spot
  against each part of the search. The engine reads the last search's per-target travel-time
  rasters at the point (minutes per way of travelling, or "more than" the limit, since reach
  stops there), whether it's inside the chosen area, and loads the zone and walkability band
  for a 90 m patch around it (outside the result's cached rasters). `explain.ts` turns that
  into rows, met or missed, worded from the manifest's criteria; the spot is named after the
  nearest place in `geocode/near`. The pin and the sheet go together, and the check reruns
  when the search changes.
- **The region** shows in the header on every screen; pressing it asks "Where are you
  looking?" again.
- **Area names** (`areaNames.ts`) come from `geocode/near/`: the best-ranked place inside the
  area, or the nearest within 3 km, else its position relative to the search's first place.
- **Map drawing** (`map/MapView.tsx`): the answer is the one strong colour (the action indigo,
  white edge, names on the larger areas). Reach (one shape per place and way of travelling, each
  in its own colour), ruled-out areas and their labels on each shape's edge are drawn only while
  "Why these areas?" is open; opening it turns them all on (`store.openSheet`), and the answer
  goes see-through on top. The extent's outline stays after it closes; whole-map shading is chosen
  there. Layer names come from `map/whyLayers.ts`, label spots from `map/edgeLabels.ts`.

### Home filters (`listings/hah_listings/filters.json`)

One catalogue of every home filter, shared by the service (`catalogue.py`), the engine
(`homeFilters.ts`: defaults, old preferences, portal parameters) and the app (`homes/filters.ts`:
the same checks as the service; `FilterPanel.tsx`: the form). Each entry has a kind (flag,
three-way category, types, min, max, date, text), a section, channels, the sources that offer it,
an optional default per source, the listing tag or field we can check it on (and whether that
check sees every home: `complete`), and per source and channel the parameter the source is sent
(`up`). Listings carry `tags` in the catalogue's words ("house", "student", "dogs"); a source that
applied a filter stamps `ok:<id>` on what it returned.

The service sends a filter upstream when the source takes it; the cache key holds only those.
When the uncapped cached answer to the same question without the filters we can check ourselves
is fresh, it answers from that with no request. Each answer carries `without` (homes that fail
one filter alone), `unchecked` (filters a fallback source couldn't apply, so its homes were left
out) and `lookupsLeft`. In the app a filter change narrows the homes already held at once and
replaces them with the first new answer. Adding a filter is a catalogue entry (and a tag in an
adapter if we check it ourselves), not a component.

Two tags are inferences of ours (`listings/README.md` has the rules and their measured results):
`wholeHouse` from the listing's own words before its address, and `bait` (possible bait
listings), added on each lookup from evidence across the region: a text copied at many
addresses that mostly aren't real, or an unreal address at a rent far below the area's. "Real"
is read from our own published address files (`geocode/addr` on `data.homearea.info`): the
service fetches them, the app never does for this. US rentals hide `bait` by default.

### Homes on the map (`app/src/homes`)

Where a region's manifest has `listings: { url, channels }` (most regions; `PRODUCT.md`, "Coverage"), an area's Homes
button opens `ListingsSheet` instead of the portal sheet. All of it, including the polygon
clipper, is one lazy chunk fetched when Homes is first opened; Cloudflare Turnstile's script
is fetched only when "Show homes" is first pressed. Until then no request leaves the page.

```
ListingsSheet (React)  ──▶  HomesController  ──▶  ListingsClient  ──▶  listings.homearea.info
   form, states, card        when and what          session, retries       POST /v1/session
   list, map prompt          to ask                 error mapping          POST /v1/listings
        │                                                 ▲
        ▼                                                 │ token
   HomePins (markers on the MapLibre map)          HumanCheck (Turnstile widget in the sheet)
```

- **`geometry.ts`** turns "this area, this map view" into what one request may carry. The
  area's polygon is simplified to at most 1,500 vertices at one-metre precision
  (`simplifyRing` from the engine), then clipped to the view and the region's box with
  `polygon-clipping`. Each piece becomes one request, largest first, at most three per map
  move. A piece whose bounding box spans more than 16 cells of 0.05° (the service's
  `max_cells`) is not asked for: the status becomes "zoom in". If the clipper throws, the
  view's rectangle is sent instead and the homes are filtered against the area in the browser.
- **`controller.ts`** owns the timing. A change of view, area, channel or filter schedules a
  lookup 600 ms later and cancels anything in flight (`AbortController`); the map's
  `movestart` cancels the timer, so nothing is asked mid-drag. Homes are kept in a map by id
  (at most 2,000; past that the farthest from the view go), and every home is checked against
  the area polygon before it is kept. A view that was answered in full is remembered, so
  zooming in asks nothing; once the whole area has been answered, nor does panning.
- **`client.ts`** is the protocol: a Turnstile token buys a session (30 minutes), and the
  session token goes on each lookup as a bearer. `401 session` buys one new session with a
  fresh Turnstile token and repeats the request once. `partial: true` repeats the same
  request up to four times, merging homes as they arrive; still partial after that is
  reported as incomplete. Errors become five states: `limit` (429, with `retryAfter`),
  `too_wide`, `check` (Turnstile), `offline`, and `unavailable` (everything else).
  A request body holds `region`, `channel`, `polygon` and `filters` only; it is sent with
  `credentials: "omit"` and no referrer.
- **`turnstile.ts`** renders the widget into an element in the sheet with
  `appearance: "interaction-only"`, so it is invisible unless Cloudflare wants the person to
  do something. Errors, expiry, an unsupported browser and a 45-second silence all end as the
  `check` state with a Try again button.
- **`pins.ts`** draws homes as HTML buttons (MapLibre markers), because each needs a name and
  keyboard focus and the test regions ship no glyphs for a symbol layer. `grouping.ts` keeps
  their number bounded: a pill that would overlap one already placed joins it as a count, and
  the map never holds more than about one pin per 2,800 px². The map itself is reached through
  `map/instance.ts`; nothing recreates it.
- **State is not shared.** Whether homes were asked for and the session live in module
  variables of the lazy chunk: not in the store, share links, saved searches or storage, so a
  reload starts private again. Closing the sheet stops the controller and removes the pins;
  a changed search closes the sheet.
- **Local work and tests** use `app/e2e/stub-listings.mjs`, a dependency-free stand-in with
  made-up homes on a fixed lattice (`VITE_LISTINGS_URL=http://localhost:8798` overrides the
  manifest's address in a dev build). The e2e `us-sc` region's manifest names the stub.

The Content-Security-Policy allows the service in `connect-src`, Turnstile in `script-src`
and `frame-src`, and the photo hosts of every listings source in `img-src` (Redfin's `ssl.cdn-redfin.com` and
Realtor.com's `*.rdcpix.com` among them). `app/src/csp.test.ts` fails if the policy changes.

### Public transport (`transit.ts`, from 2026-12-06)

The bus, coach, train and "any public transport" modes use the region's timetables for one
ordinary Tuesday (`manifest.transit`; DATA.md "transit/"). For a target:

1. **Walk from the target's stops** (the walk graph's own arrive-by search, up to 15 minutes):
   each stop near the target can be left as late as the arrive-by time less that walk.
2. **Reverse Connection Scan**: connections, latest arrival first. One is usable if its trip
   already is (stay on board) or if it arrives at its stop in time and people may get off there;
   then, where people may get on, its departure stop can be left that late (less a minute to
   board), and stops within 400 m of it a walk earlier (1.3 × the crow-fly distance at walking
   speed), for changing. Only the mode's categories ride, and nothing
   may leave earlier than the arrive-by time less the limit: waiting at the end counts.
3. **Tiles as needed**: the `local` layer's z10 tiles and the `fast` layer's z7 tiles load as far
   from everything reached as the layer could carry someone in the time left; the scan re-runs
   while that reaches new tiles (at most 4 passes). The Netherlands: about 2 MB for every search;
   London: about 14 MB raw for every mode up to 90 minutes.
4. **Rasterise**: each stop where someone boards, its time spread on foot up to 15 minutes (so the
   walk to the first vehicle keeps to its cap); then the walk-only
   times (up to 15 minutes, as TravelTime counts them) where they are shorter. Closing and
   hole-filling as for walking.

Measured in Node (M-series Mac): 25–220 ms a search in London, 5–80 ms in the Netherlands.
Accuracy against TravelTime: [ACCURACY.md](ACCURACY.md), "Public transport".

## Data formats

See [DATA.md](DATA.md) for the full contract: manifest, tile formats, geocoder shards.

## Why these choices

- **Fully static, computed in the browser**: no keys to expire (the 2019 site died when its
  Google key did), no rate limits, free at any traffic level, survives everything being off.
  The cost is a few MB of tiles per new area searched, cached by the browser and Cloudflare.
- **Raster algebra instead of polygon booleans**: the old app spent most of its time in
  shapely unions and "connecting line" joins. Grids make AND/OR/closing O(cells), robust to
  invalid geometry, and keep holes.
- **Arrive-by**: commuters care when they arrive. Road graphs are stored as incoming-edge
  CSR so the reverse search is the natural one.
- **One canonical indicator set**: each nation's domains map onto `overall, income,
  employment, education, health, crime, access, housing, environment, safety`; the UI shows
  only what the region publishes and says which nations lack an indicator.
- **Self-hosted basemap** (Protomaps extract on R2) instead of a tile service: no third party.
- **Independence by preference, not at any price** (Andrew, 2026-12-06): where open data gives as
  good an answer we publish it ourselves (timetables, for public transport); where it can't, a
  live service is fine. TravelTime's API is allowed for anything on the site (Andrew has an
  agreement with them, within the free tier: 100 hits a month), behind a proxy that keeps the key.

## Performance (measured 2026-11-28, M-series Mac, Chrome, data from localhost)

| Query | First run | Data fetched (uncompressed) |
|---|---|---|
| Peterborough station, 20 min walk + cycle + drive, overall ≥ 7 | 2.5 s | 5.2 MB |
| Glasgow Central 45 min drive + crime ≥ 6, and Edinburgh Waverley 40 min drive + income ≥ 5 | 1.8–3.1 s | 10.7 MB |
| Engine alone, per walk / cycle / 20 min drive / 60 min drive (benchmark, Node) | 9–30 / 19–156 / ~100 / ~240 ms | |

Over the network the data is gzip-compressed (about half the size above) and cached
immutably by the browser and Cloudflare's edge, so repeat searches in an area are fast.
The 2019 app took 9.6 s and 32 s for comparable queries (see legacy/LEGACY-APP.md).

## Where things live

| Concern | Code |
|---|---|
| OSM access/speed rules | `pipeline/hah/roads/profiles.py` |
| Graph build / tiles | `pipeline/hah/roads/graph.py`, `tiles.py`; reader `engine/src/roads.ts` |
| Deprivation readers / canonical ids | `pipeline/hah/zones/` |
| Region adapter (GB) | `pipeline/hah/regions/gb.py`, tuning `gb_tuning.json` |
| Travel-time model | `engine/src/dijkstra.ts`, `surface.ts`, `morph.ts` |
| Combination, empty-reason | `engine/src/query.ts` |
| Portal URLs | `engine/src/portals.ts` |
| Per-area facts (size, journey, walkability) | `engine/src/areas.ts` |
| UI state, URLs, legacy import | `app/src/state/` |
| Criteria list, area names, phrases | `app/src/criteria.ts`, `areaNames.ts`, `words.ts` |
| "How the scores are made" content, per region | `app/src/methodology/regions/<id>.ts`; loader and shared words in `app/src/methodology/` |
| Screens | `app/src/components/` |
| Map rendering | `app/src/map/` |
