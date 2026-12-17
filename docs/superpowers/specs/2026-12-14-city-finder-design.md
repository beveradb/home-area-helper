# City Finder — design (2026-12-14)

Lane F of round two (`docs/handoff/2026-12-13-city-finder-handoff.md`). Agreed with Andrew in
conversation on 2026-12-13/14; the lead session approved the path, the entry point and the map.

## Intent

Help someone who doesn't yet know **which town or city** to live in, often in a country they don't
know, narrow the choice by what matters to them, see why each match fits, then hand the chosen
town to the normal area search.

Andrew's own case is the model. Living in London and wanting somewhere cheaper, he listed every
town within **an hour by train of central London**, then kept those with **full-fibre broadband**,
and chose Peterborough. So the first filter is often a **journey to one place**, not a property
of the town; after that come practical facts (price, fibre, services, coffee: "at least three
specialty coffee shops", he loves a pour-over). He asked for "anything you can think of which might
be useful to people".

## Goals

- Every released region gets City Finder in the first release (Andrew: "every region").
- A person can filter towns on any mix of criteria, see the matches on a map and in a list, see
  the numbers that made each fit, and press **Find areas here** to start the area search there.
- The data comes from the pipeline, per region, and stays current through the scheduled refresh.

## Non-goals (this pass)

- Pre-rendered city pages for search engines (later, with lane D's pattern: `src/seo/page.tsx`,
  `scripts/prerender.mjs`, `dist/<path>.html`, never in `_redirects`).
- Ranking towns, scores, "best places to live". Comparing towns across regions.
- Live third-party calls to compute anything in the browser.

## Anti-goals (a failure even if it works)

- Calling a town better or worse (PRODUCT.md voice: describe, never rank). The list may be
  **sorted** by a plain number the person picks (population, journey time, a count), never by a
  blended score.
- A criterion that means different things in different regions without saying so. A criterion
  missing in a region is shown as "Not available in <region>", like `missingIn` today.
- Hiding how something was counted (independent coffee especially): every criterion has a one-line
  "how we count this".
- Crowding the first screen: the one-question rule (DESIGN.md) holds.

## Constraints

- Data on R2 via the pipeline; published **additively** (a new file in a version, never replacing
  others without the lead knowing). The daily refresh publishes from 03:15 UTC.
- Formats shared across languages: the manifest schema changes in
  `pipeline/hah/manifest.schema.json` and `engine/src/manifest.ts` together, fixtures regenerated
  (`pipeline/scripts/make_engine_fixture.py`, `make_e2e_region.py`).
- Mobile first; one action colour (indigo) only on pressable things; every control ≥ 44 px;
  criteria data-driven (the file carries its own catalogue, as `criteria.ts` reads the manifest).
- The map code lives under `app/src/map/` or loads lazily (`bundle.test.ts` fails otherwise);
  colours from `map/colours.ts`.
- Cloud builds on the AWS credits, ≤ $100 a month, with January's refresh already about $15; GitHub
  runners first where a region fits. Tell the lead before any build or publish.
- New analytics events need Andrew's OK and an entry in `docs/ANALYTICS.md`.

## Approaches considered (what counts as a town)

Every count hangs off a town's outline, so this was the one real choice of how.

1. **GHSL urban clusters (chosen by Andrew).** The EU JRC's Global Human Settlement Layer,
   Degree of Urbanisation (GHS-SMOD R2023A, 1 km): "urban clusters" (≥ 5,000 people, ≥ 300 per
   km²) and "urban centres" (≥ 50,000, ≥ 1,500 per km²), with population from GHS-POP. One rule
   for all 80 regions, the UN/EU definition for comparing cities across countries. CC BY 4.0
   (checked on the JRC dataset page, DOI 10.2905/A0DF7A6F-49DE-46EA-9BDE-563437A6E2BA); on AWS
   Open Data (`s3://jrc-ghsl/`). Costs: a new source; outlines are blocky (1 km), which doesn't
   matter for counting.
2. OSM `place=city|town` points with an invented catchment: nothing new to fetch, but OSM
   population tags are patchy and the catchment is arbitrary. Rejected.
3. Official municipal boundaries: familiar locally, not comparable (a Dutch gemeente holds many
   villages; US city limits are odd), and a source per country. Rejected.

## The design

### Towns (pipeline)

- **Which cells (measured 2026-12-16 on GB and the Netherlands).** GHS-SMOD E2025 R2023A V2-0, 1 km.
  Taking every cell of class 21 and up, joined at the corners, fuses London, Slough, Reading,
  St Albans and Stevenage into one "town", and Amsterdam, Rotterdam and Delft into another: the
  commuter towns this feature exists for would vanish. So a built-up area is the cells of class 22,
  23 and 30 (semi-dense, dense, urban centre), joined edge to edge. That separates Slough, Reading,
  Luton and Guildford from London, but still swallows Watford, Woking, Stockport, Bradford,
  Worthing and Delft.
- **So built-up areas are split between the towns inside them.** Each cell goes to the OSM
  `place=city|town` whose *edge* is nearest, the edge being a circle that holds the place's
  population (10,000 where it has no population tag) at the area's own density. A town at the rim
  of a city keeps its outskirts; a district well inside one (Wimbledon, Ealing) is part of it.
  Measured on GB (2026-12-16): 1,209 towns in 16 s; against the census, London 9.5m (1.09),
  Watford 158k (1.20), Woking 82k (0.78), Slough 168k (1.06), Bradford 414k (1.24), Peterborough
  181k (0.84), Luton 206k (0.92), Stockport 170k (1.45, its streets run on past the town's line).
  The outline and the people still come from GHSL. An area with no city or town
  inside is named by its largest `village` or `suburb`, else left out. A town under 5,000 people
  after the split is left out. A town is kept if its point is inside the region.
- **Population:** the sum of GHS-POP (R2023A, epoch 2025, 100 m or 1 km) inside the outline.
  Rounded for display ("215,000"); the year shown in "how we count this".
- **Name:** the OSM place the cells were given to.
- **Point:** the named OSM place's point (used for the journey filter and the map dot).
- **Outline:** simplified polygon (the 1 km cells merged), for the map and for "Find areas here".

### What is counted per town

Everywhere (OSM and data each region already builds):

| Criterion | How |
|---|---|
| People | GHS-POP sum |
| Cafés | `amenity=cafe` + `shop=coffee` (the walkability step's `coffee` category) |
| Independent coffee shops | cafés with no `brand`/`brand:wikidata` tag and whose name isn't a chain's (a name seen in ≥ 5 places in the region, normalised); the UI says "counted from OpenStreetMap; chains left out" |
| Supermarkets and food shops | walkability's `grocery` |
| GPs and pharmacies | `amenity=doctors|clinic|pharmacy`, `healthcare=doctor|pharmacy` |
| Schools | walkability's `schools` |
| Parks | count of park areas (not edge samples) |
| Restaurants, pubs and bars | walkability's `restaurants` |
| Very walkable | share of the town's inhabited cells (GHS-POP > 0) inside the walkability bands scoring ≥ 70 (the band features the walkability step publishes, so it works for regions too large to keep a grid, and for the backfill) |
| Neighbourhood | share of the town's population in small areas in the better half on the region's `overall` indicator (absent where the region has none) |
| Stations | rail stations in the outline (OSM `railway=station`, not disused) |

Where data exists (named per region; else "Not available in <region>"):

| Criterion | Regions, source |
|---|---|
| Typical house price (median sale price, last 12 months) | England and Wales: HM Land Registry Price Paid (OGL v3; already catalogued), sales located by postcode |
| Full fibre (share of premises with FTTP available) | Great Britain: Ofcom Connected Nations (postcode or output-area level; OGL, to check); US states: FCC National Broadband Map (BDC) fixed availability, technology = fibre (FCC terms, to check) |
| More (rents, prices, broadband elsewhere) | researched region by region after the first release; each finding goes in DATA-SOURCES.md |

Counts are raw numbers for the town, plus "per 10,000 people" where a person would compare sizes
(cafés, GPs). The builder picks which show per-person by default.

### The journey filter (browser)

"Within **[N] min** by **[mode]** of **[place]**": the existing engine search (arrive-by, the
region's modes, the 120 min cap), run once from the chosen place; each town's point is looked up
in the resulting time raster. A town fits if its point is within N minutes; the row shows the time.
The place picker is the app's existing place search. Nothing new in the pipeline.

### Getting to the station (the engine, so the area search has it too)

Andrew, 2026-12-16: people may drive or cycle to the station, then take the train. Today the
engine only lets them walk from home to the stop, so a home ten minutes' drive from Peterborough
station is left out.

- A public transport journey gains **"Getting to the station: Walk / Cycle / Drive"** (walk by
  default, so every existing search and link means what it did). It is the home end only; at the
  other end people still walk.
- It is one time limit, door to door: the ride to the station, parking, the wait and the train all
  count towards "60 min". Parking and reaching the platform: 5 minutes by car, 2 by bike.
- Cycling or driving applies to stations (rail, metro, ferry, coach), not ordinary bus stops;
  walking to any stop always still counts. The ride is at most 20 minutes by bike, 30 by car (my
  defaults), so "by train" can't quietly become driving most of the way.
- How: the road search runs backwards from every usable station at once, each starting at the time
  its train journey needs. Measure the download and time on a 60-minute London search before
  building the screens; if it is too heavy for a phone, lower the ride caps.
- The screens say what they can't know: whether the station has parking, or space in it.

### What counts as the journey

Andrew, 2026-12-16: count the journey itself, not the wait between arriving and 09:00, in City
Finder and the area search alike. "It captures what people generally mean. The specific journey
times are going to vary from day to day, route to route … the point of the tool is to help people
find places to live which plausibly could be a commuter town to a given destination." So a public
transport time is the quickest door-to-door trip arriving between 08:30 and 09:00 (Peterborough to
King's Cross: 59 minutes, where counting the wait said 83). Its own PR; the page says "arriving
between 08:30 and 09:00".

Full fibre: Ofcom gives it only by council, so Great Britain's criterion is gigabit broadband.

### The file

`<region>/<version>/cities.json` (gzip on R2 like other JSON):

```
{
  "version": 1,
  "built": "2026-12-14",
  "criteria": [ { "id", "label", "unit", "kind": "count|share|money|people",
                  "how": "one line", "source": "credit", "perPeople": bool } ],
  "missing": [ { "id", "label" } ],            // criteria this region lacks
  "towns": [ { "id", "name", "point": [lon, lat], "people": n,
               "outline": <encoded polygon>, "values": { criterionId: number } } ]
}
```

The app builds its filters from `criteria` (data-driven, like `criteria.ts`). Size target: under
1 MB gzipped for the largest region (GB, US states); outlines simplified to fit.

### Pipeline step, refresh and rollout

- A new step **`cities`** in `STEPS` between `transit` and `manifest`, in the shared region base so
  every region gets it. Inputs: the region's OSM extract (via the POI prefilter), its walkability
  grid, its zones and indicator values, GHSL tiles for its bbox (cached in the S3 source cache),
  and the per-country extras. Writes `cities.json`, `cities-meta.json` and its `sources.json` entry.
- **Manifest:** an optional `cities` key (`{ "file": "cities.json", "count": n }`), written by the
  manifest step when `cities.json` exists in the build folder. Schema changed on both sides.
- **The refresh keeps it:** a timetable-only refresh restores the live version (`hah refresh
  restore`, which mirrors the whole version, `cities.json` included) and reruns `transit manifest`,
  so the manifest step must re-add the key from the restored file. A whole refresh runs the step.
  A pipeline test covers both: restored folder with `cities.json` → manifest keeps the key; build
  with the step → file and key present.
- **Rollout without republishing 80 manifests (chosen):** the app looks for
  `<version>/cities.json` by convention when the manifest has no `cities` key; a 404 means "City
  Finder isn't ready for <region> yet". A backfill (`scripts/backfill_cities.py`, after
  `backfill_build_meta.py`'s pattern) runs the step against each live version and uploads only
  `cities.json` and `cities-meta.json` into that version (additive). The key arrives with each
  region's next refresh. Each batch is announced to the lead first.
- **What the backfill reads (builder's call):** a live version doesn't carry the step's inputs
  (the walkability grid is never published, and the largest regions never write one). The backfill
  counts from the current cached OSM extract (it may be a little newer than the live version: a
  few weeks of OSM edits, harmless for counts; `cities-meta.json` records the extract's date) and
  takes walkability from the published bands. No region's walkability is rerun.
- **Where it runs:** GitHub runners for regions whose extract fits a runner (most); the AWS
  builder for the large ones (GB, the biggest US states, Canada, France, Germany-sized). Estimate
  before running: the step is minutes per region once the extract is local; the cost is mostly
  instance time and S3 sync. Rough ceiling ≈ $10–20 for the AWS share, to be measured on one large
  region first and reported to the lead against the $100 cap.

### The app

- **Path:** `/<region>/cities` (client route; no `_redirects` line; no clash with
  `dist/<region>.html`). Back and the browser's back return to where the person was.
- **Entry:** one secondary button on the region's first screen (StepFlow step 1), between "See an
  example first" and lane D's "About the data" block: **"Not sure which town? Compare towns"**.
- **Screen** (phone first; on wide screens the list sits beside the map):

```
 ← Back            Compare towns in Great Britain
 Within [60 min] by [Train and bus] of [Central London]      (optional)
 At least [50,000] people                                     (optional)
 Independent coffee shops [3+]                                (optional)
 Full fibre [Most homes]                                      (optional)
 More filters (8)
 [ map: matching towns as dots, outlines when zoomed ]
 38 towns fit · Sort: [Journey time]
 Peterborough  215,000 people · 52 min · 6 independent coffee · 71% full fibre
                                                    [Find areas here]
```

- Each row shows only the numbers for the filters in use (plus people). Tapping a row or a dot
  selects it on both. No filter on means all towns, sorted by population.
- **Find areas here** goes to the normal search with "Where to look" set to the town (its outline's
  extent, or the place and a radius covering it, whichever the existing extent model fits).
  With a journey filter on, the area search keeps that journey as its target ("areas in
  Peterborough within 60 min of Central London"); the person can remove it there (Andrew,
  2026-12-16).
- **Analytics** (Andrew, 2026-12-16: whatever events seem reasonable, so behaviour can be analysed
  later): `cities/<region>` (opened), `cities-pick/<region>` (pressed "Find areas here"),
  `cities-filter/<criterion>` (a filter switched on, once per visit; `people` and `journey` count as
  criteria). Never a town, a place or a value.
- A filter that empties the list says which filter removed the most towns and offers to loosen it
  (the app's existing empty-result pattern).
- "How we count this" for each criterion, and the sources credited in the region's methodology
  explainer.

### Docs

PRODUCT.md and DESIGN.md (a City Finder section each), `docs/DATA.md` (the file),
`docs/DATA-SOURCES.md` (GHSL SMOD and POP, Ofcom, FCC; Land Registry's new use; licences checked on
each publisher's page), `docs/roadmap/06-city-finder.md` (status), `docs/ANALYTICS.md` if an event
is approved, a session record.

## Left to the builder

Outline encoding and simplification; the chain-name
threshold; which counts show per person; filter controls' levels (stepped like the existing
criteria); sort options; how the journey filter's place picker reuses the search; postcode lookup
for Price Paid and Ofcom; the backfill script's batching; runner vs AWS per region.
