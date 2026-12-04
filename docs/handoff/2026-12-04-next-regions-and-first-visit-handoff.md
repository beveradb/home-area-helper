# Handoff: the next ten regions, and a better first visit (written 2026-12-04)

**Status: Andrew's priorities captured; the "what North Carolina taught us" section is filled
in when that work ships.** For a new session. Read `CLAUDE.md`, `docs/DATA-SOURCES.md` (the
catalogue and the new-region playbook), `docs/ADDING-A-REGION.md`, `docs/TESTING.md`,
`PRODUCT.md` and `DESIGN.md` first. Work in a worktree (`/start`).

## What Andrew asked for (2026-12-04, his words where it matters)

### 1. Ten more regions
"The next 10 priority geos (these are kinda arbitrary, mostly based on my own personal
preferences / use cases)":

| Europe | USA |
|---|---|
| Germany | Texas |
| Netherlands | California |
| France | New York |
| Italy | |
| Spain | |
| Sweden | |
| Norway | |

His longer goal (2026-12-03): "get as close to global coverage as is realistically possible",
reusing what worked in one place to speed up the next.

He gave no order within the ten. A sensible one, to confirm with him: the three US states
first (they reuse South Carolina's sources, index, listings and wording), then the
Netherlands (small, excellent open data, a draft source plan already exists from the
catalogue's review), then the rest by how good their open data turns out to be.

### 2. A better first visit
"We should improve the first time user experience, perhaps make the 'where are you looking'
stage show a world map with clickable countries/states etc. to make it much nicer and easier
to select rather than just a list and a blank screen."

Today (`app/src/components/RegionStep.tsx`): a list of regions with flags. On desktop the map
pane beside it is empty until a region is chosen. Use `/ux` (Impeccable: shape first). Things
the design has to answer:
- The world map must come from our own origin (no third-party tiles): a small bundled world
  outline (Natural Earth is public domain) with the available countries and US states
  highlighted in the action colour, which DESIGN.md reserves for things you can press.
- The list stays as the phone and keyboard path; the map is an addition, not a replacement.
- With a dozen regions the list needs grouping (by country, then state) and probably a search.
- What "not available yet" looks like when someone taps a country we don't have.
- Region guess: with several US states, time zone no longer picks one. "Use where I am now"
  already exists and could offer the region you're standing in.

## Constraints the new session will hit early
- **Mac disk:** about 28 GB free (2026-12-04). Germany's OSM extract alone is several GB and
  France's is similar, before any build output. Free space first, or build one country at a
  time and delete intermediates. `~/Projects/beveradb/hah-data-cache` and each worktree's
  `pipeline/out` are the big users.
- **R2 storage:** 3.3 GB of the free 10 GB is used (GB about 1.07 GB per version, South
  Carolina about 0.39 GB, three versions each). Large countries will pass the free tier
  ($0.015 per GB-month beyond it). Size each country before building: Andrew has not yet
  been asked to approve a monthly cost. Ways to cut it: keep two versions, split big
  countries into states or regions (Germany by Land, France by région), or publish
  unchanged files once.
- **Objects over 500 MB are refused by `hah publish`** (Cloudflare won't edge-cache them):
  basemaps and walkability for large countries need a lower max zoom or splitting.
- **Build time and memory:** GB's geocode step takes 10–20 minutes and about 4 GB; the walk
  graph for Germany or France will be several times GB's.
- **Each European country needs its own sources** for: a neighbourhood index (the catalogue's
  playbook lists where to look; none is verified), postcodes, addresses (national address
  registers: BAG in the Netherlands, BAN in France, and so on), admin areas, and a property
  hand-off. No listings source exists outside the USA; check each country's portals for
  drawn-area links first (GB's pattern), since that needs no backend.
- **Language:** the interface is English (`en-GB`, `en-US`). Place names in any language
  search fine. Whether the interface should be translated is Andrew's decision; ask before
  building the first non-English region.
- **Units and wording:** metric regions will be the first real test of `units: "metric"`.
- **Tests:** every new region needs an independent search answer key and floors
  (`docs/TESTING.md`), known places for `hah validate`, and a live persona journey.
- **Listings for new US states:** add each to `listings/hah_listings/config.py` (Redfin's
  market slug is the state name) and redeploy on hf2 (`docs/OPERATIONS.md`).

## Decisions that are Andrew's (ask, don't assume)
1. The order of the ten.
2. A monthly storage cost once R2 passes the free tier, and how many versions to keep.
3. Whether to translate the interface, and into which languages first.
4. Whole countries as one region each, or split by state/Land/région (affects the picker,
   storage and cross-border commutes).
5. Which neighbourhood measure to show where a country has several candidates.

## What North Carolina taught us
*(to be filled in when the North Carolina work ships: what the playbook got wrong, what was
generalised for a third US state, sizes and timings, and what a fourth state now needs)*

## Still open from earlier sessions
See the newest session records' "Open threads": landmark and nickname search misses, keyboard
and screen-reader passes, listings-service abuse tests, four small doc contradictions,
"Why here?" when tapping inside an area, crime for the USA, public transport, driving accuracy.
