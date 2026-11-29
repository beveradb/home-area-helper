# Phase: independent criteria + walkability filter

**Status:** done 2026-11-29 (PR "independent criteria and walkability"). What shipped:
- Query model: `{ targets, combine, extent?, filters: { deprivation, walkability? } }`, any mix
  of commute, neighbourhood and an extent (around a place, or the map view). Filters are
  search-wide. v2 share links and older saved searches merge their per-target filters
  (strictest wins). Share links are now v3.
- Walkability: our own OSM score, calibrated against the Austin Walk Scores (Pearson 0.91, MAE
  7.6, calibration curve ≈ identity); `walkability.pmtiles` of 10-point bands. Method in
  `docs/DATA.md`, agreement in `docs/ACCURACY.md`.
- UI: deliberately minimal ("Where to look" and "Neighbourhood filters" sections, a walkability
  slider and map shading). The UX redesign (phase 01) owns the real information architecture.
- Not done: bikeability; Overture/Foursquare POI fallback; towns as named extents (a circle
  around the place stands in for "anywhere in Bristol"; a boundary-based extent would need
  town boundaries in the data).

Requested by Andrew on 2026-11-29.

> "I wanted to fold in the walkability filtering functionality / concept from this
> Austin-specific project, ideally making that just another filter criteria … some may care
> about walkability but not commute location, others may care only about commute
> location/time, others may only care about deprivation levels, some may care about all three."

## 1. Make every criterion optional and independent

Today a search needs at least one **target**: the computation grid is centred on it, and
deprivation filters are applied per target. Change the query model so the three criterion
families are independent, any subset can be used, and they are ANDed:

| Criterion | Answers | Today |
|---|---|---|
| Commute (one or more targets, with travel times) | "where can I get to X from" | Exists (targets) |
| Neighbourhood deprivation | "not in deprived areas" | Exists, but per target |
| Walkability | "somewhere I can walk to shops, cafés…" | New |

Without a target, a search needs an **extent**: the current map view, a chosen town or city
("anywhere in Bristol"), or a drawn shape.

**Proposed shape** (for the UX redesign, phase 01, to refine):
- `Query = { extent?, targets: TargetQuery[], combine, filters: { deprivation, walkability } }`.
- Deprivation and walkability filters move from each target to the search as a whole.
- The working grid becomes the extent (or the union/intersection of target reaches when targets
  exist), capped at the same cell budget.
- Migration: v2 share links put filters inside each target; when decoding, merge them (take the
  strictest value per indicator) into the search-wide filters.

Engine work:
- `query.ts`: split "travel mask per target" from "area masks for the whole search". The final
  mask is AND(targets combined, deprivation mask, walkability mask, extent mask).
- Grid selection for target-less searches. Cap the extent so a whole-country query isn't
  possible at fine resolution; at coarse resolution it might be (deprivation-only "show me least
  deprived 20% within 30 miles of Leeds" is a reasonable query).

## 2. The walkability score

**What the Austin project did** (`~/Projects/beveradb/walkable-streets-polyline`, 2022):
1. Took every named street from OSM in an area.
2. Geocoded each with Google.
3. Fetched its Walk Score and Bike Score from the Walk Score API.
4. Kept streets with both above a threshold (70).
5. Drew an alpha-shape polygon around them (alpha tuned by hand, 130 for Austin) and built a
   Zillow custom-region URL from it.

**Why not reuse Walk Score:** it's a keyed, rate-limited, commercially licensed API (no caching or
redistribution of scores without a licence). That breaks the "no third parties at runtime"
principle and probably its terms if we pre-compute and publish scores. Compute our own from OSM.

**Proposed: an open, Walk Score-like index per grid cell**, computed in the pipeline:
- For each cell (e.g. 100 m, or H3 resolution 9/10), the walking-network distance (we already
  have the walk graph) to the nearest few POIs in each category: groceries, restaurants and
  cafés, shops, schools, parks, healthcare, banks/post offices, entertainment, transit stops.
- Use a distance-decay weighting like Walk Score's published method (full points within ~400 m,
  decaying to zero at ~1.6 km), with category weights and counts. Optionally penalise low
  intersection density and long blocks (pedestrian-friendliness).
- Output: a score 0–100 per cell, published as a raster or vector-tile layer
  (`walkability.pmtiles`), with display (a choropleth like the deprivation shading) and
  filtering (a cell mask, like `zones.ts`) on the same data.
- Optional extra: a "bikeability" score from the cycle graph and cycle infrastructure tags.

Things to decide or research:
- **Calibration against Walk Score.** Score the Austin CSV
  (`data/batch-geocoder-output-filtered-formatted-with-walkscore.csv` in that repo: 13,414 Austin streets with lat/lng and
  real Walk, Bike and Transit Scores) and a GB sample, then fit the weights so the threshold means something
  familiar ("≥ 70 = very walkable").
- POI completeness in OSM varies by country; GB and US cities are decent.
- An Overture Places / Foursquare Open Source Places fallback for POIs (also useful for City
  Finder, phase 06).
- Compute cost: GB at 100 m ≈ 23M cells. The pipeline does a multi-source Dijkstra per category
  from POIs over the walk graph, then splats onto cells. That's fine in numpy on the Mac, but
  measure it.
- Data size: a byte per cell, compressed tiles. Estimate before choosing the resolution.

## 3. Output and portals

The result is still a mask, so the portal links (keyholes, per-part links) work unchanged. The
Austin project's Zillow URL builder (`generate-zillow-url.py`, `customRegionId`) is useful input
for US portals in phase 05.

## Done when

- A user can search with any combination of commute, deprivation and walkability, including
  walkability alone within a town.
- The walkability score is documented (method, sources, calibration) in `docs/DATA.md` and
  `docs/ACCURACY.md`.
- Tests cover the target-less query path and the score computation (fixture region).
