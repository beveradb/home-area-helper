# Handoff: the next ten regions, and a better first visit (written 2026-12-04)

**Status: complete. Progress (2026-12-04, night):** Andrew answered the questions (US states, then the Netherlands; up to $5 a month, two versions; English; whole countries). Texas shipped (2.10.0) and the first-visit overview map (2.11.0); next: `2026-12-05-california-new-york-handoff.md`. Andrew's priorities, the constraints, and what North Carolina taught us. For a new session. Read `CLAUDE.md`, `docs/DATA-SOURCES.md` (the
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
- **Mac disk:** about 20 GB free (2026-12-04, after North Carolina). Germany's OSM extract alone is several GB and
  France's is similar, before any build output. Free space first, or build one country at a
  time and delete intermediates. `~/Projects/beveradb/hah-data-cache` and each worktree's
  `pipeline/out` are the big users.
- **R2 storage:** about 5 GB of the free 10 GB is used (GB about 1.07 GB per version, South
  Carolina about 0.39 GB, North Carolina about 0.58 GB, three versions each). Large countries will pass the free tier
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

## What North Carolina taught us (shipped 2026-12-04, app 2.9.0, data `us-nc/2026-12-04`)

North Carolina was built by following `docs/DATA-SOURCES.md` and `docs/ADDING-A-REGION.md`
end to end. The full lessons are in DATA-SOURCES.md ("What the first run of this playbook
taught"); the ones that change the plan for the ten:

- **A US state is now mostly configuration, and took one session.** `us_nc.py` is a near-copy
  of `us_sc.py`; the corpus builder, the home state in search, clip areas and the listings
  config are all generic. A third state is the moment to merge the two region modules into
  one parameterised module (Texas, California and New York would otherwise be three more copies).
- **Storage is the real limit.** North Carolina is 582 MB a version as stored (1.1 GB raw):
  address data and search grew what a region costs since the first estimate. R2 now holds
  about 5 GB of the free 10 GB with three regions at three versions each. Texas, California
  and New York are each larger than North Carolina. **Ask Andrew about cost and versions kept
  before building the next one.**
- **Regions overlap, and that needs care.** Deciding which region a point is in uses each
  state's outline (`pipeline/scripts/make_home_outline.py`, pasted into `app/src/config.ts`);
  re-run it with every US region's FIPS code when adding a state, and for a neighbour of an
  existing region. A region's data area can be a ring, not its rectangle (`area` in the
  manifest and `regions.json`).
- **Look for a statewide address-point file first.** North Carolina had one in a public bucket
  that the catalogue had missed; hold out two counties as the answer key.
- **Use same-day OSM extracts** when merging neighbours, or the merge fails.
- **Build numbers for sizing:** 14 minutes, 6.9 GB peak memory, 5 GB of disk for sources and
  intermediates. The Mac had 20 GB free afterwards.
- **A new region finds bugs in the old ones:** North Carolina's named searches found a lookup
  bug affecting every region. Expect the same from the first European country, and from the
  first metric, non-English one.
- **Order of operations when shipping a region:** redeploy the listings service, publish the
  data, then merge at once. Merging first fails the live checks and alerts Andrew's phone.

## Still open from earlier sessions
See the newest session records' "Open threads": landmark and nickname search misses, keyboard
and screen-reader passes, listings-service abuse tests, four small doc contradictions,
"Why here?" when tapping inside an area, crime for the USA, public transport, driving accuracy.
