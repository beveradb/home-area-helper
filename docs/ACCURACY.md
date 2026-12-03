# Accuracy

How close the engine's travel-time areas are to TravelTime's, the commercial API the 2019 app
used. TravelTime is a reference, not ground truth: both are models.

## Method

`engine/bench/accuracy.ts` takes TravelTime isochrones recovered from the legacy app's cache
(253 responses, 58 origins, 2019–2026; kept outside git in
`~/Projects/beveradb/home-area-helper-hf1/reference-isochrones/`). For each walk, cycle and
drive reference of ≤ 120 min, it computes the engine's area for the same origin and time,
rasterises both onto one grid, and reports intersection-over-union (IoU) and the area ratio.

```bash
cd engine
npm run bench:accuracy -- --data ../pipeline/out/gb \
  --refs ~/Projects/beveradb/home-area-helper-hf1/reference-isochrones/traveltime-cache.geojson \
  --out ../docs/ACCURACY.md
```

Caveats:
- References are "leaving from" searches; the engine answers "arriving at". Walking and
  cycling are nearly symmetric; driving differs on one-way systems.
- Driving references were captured at various times ("08:00 UTC today" in the old app);
  the engine models a weekday morning peak.
- Repeated identical queries are de-duplicated.

Quality gate (design doc §9.3): median IoU walk/cycle ≥ 0.80, drive ≥ 0.75.

## Results

<!-- accuracy:start -->
_Generated 2026-11-28 by `npm run bench:accuracy` against data version 2026-11-28._

| Mode | Minutes | n | Median IoU | Median area ratio (engine / TravelTime) | Median time |
|---|---|---|---|---|---|
| walk | 0–15 | 16 | 0.65 | 1.49 | 9 ms |
| walk | 16–30 | 32 | 0.81 | 1.20 | 15 ms |
| walk | 31–60 | 13 | 0.90 | 1.06 | 31 ms |
| walk | 61–120 | 1 | 0.92 | 0.98 | 73 ms |
| **walk** | all | 62 | **0.80** | 1.20 | |
| cycle | 0–15 | 17 | 0.77 | 1.26 | 19 ms |
| cycle | 16–30 | 17 | 0.81 | 1.06 | 41 ms |
| cycle | 31–60 | 3 | 0.81 | 0.84 | 156 ms |
| **cycle** | all | 37 | **0.81** | 1.13 | |
| drive | 0–15 | 12 | 0.28 | 0.38 | 15 ms |
| drive | 16–30 | 10 | 0.60 | 1.02 | 103 ms |
| drive | 31–60 | 13 | 0.63 | 1.13 | 240 ms |
| **drive** | all | 35 | **0.54** | 0.96 | |
<!-- accuracy:end -->

## United States (unmeasured)

South Carolina (`us-sc`) is built with the `us` road profile (`pipeline/hah/roads/profiles.py`):
default drive speeds from typical posted limits (motorway 105 km/h down to residential
40 km/h), no tuning file, engine defaults. **None of it is measured.** There are no US
reference isochrones yet, so US driving accuracy is unknown; the Great Britain figures above
say nothing about it, and the GB tuning (peak-hour factors on low-limit streets) is not
applied. Walking and cycling use the same speeds as GB. Find or generate US references and
record a baseline here before tuning anything.

## Place search

Scored against real queries with answers from outside the index (`app/corpus/search/`,
`docs/TESTING.md`): the share whose first result is within the case's distance of the right
answer (a postcode's point for Land Registry addresses: 0.6 km; a 911 address point: 0.3 km).

| Region, data | Before (2026-12-02, app 2.5.1) | After this session's fixes |
|---|---|---|
| Great Britain, live `gb/2026-12-02` (no unnumbered streets) | 62% | 64% |
| Great Britain, the 2.5.1 build (every street; live as `gb/2026-12-02d`) | 71% | 82% (top five: 86%) |
| South Carolina, live `us-sc/2026-12-02b` | 49% | 82% (top five: 85%) |

By kind, after (GB on the 2.5.1 build): pasted address with postcode 100%, address with town 85%,
typed address 79%, flats 73%, roads 78%, towns 98% bare and 85% with county, villages 94% and 69%,
hamlets 60% and 45%, suburbs 70% and 53%, stations 95%, postcodes 100%. South Carolina: Google's
pasted address 82%, address with town 80%, typed without commas 83%, number and street only 84%
(first five), ZIP codes 100%.

Against Photon (the open-source OSM geocoder, public demo, same sampled cases): ours 78% vs 75%
in GB and 79% vs 43% in South Carolina. Photon is better on "Place, County" and on small places
our index lacks; ours on pasted addresses, flats, and US house numbers (Census ranges).

### 2026-12-03: counties, more kinds of place, typos, more shapes

From `docs/handoff/2026-12-03-search-quality-handoff.md`: counties, districts and states on every
indexed place; localities, housing estates, US subdivisions, apartment complexes, bases,
factories, tram and metro stops, motorway services and junctions; Welsh, Gaelic and former names
and airport codes; Wikidata as prominence; typo correction for streets and named things; kind
words; grid references, listing links and more coordinate and postcode shapes. Local builds of
the same OSM extracts as the live data, scored before and after:

| | Before (live `gb/2026-12-02d`, `us-sc/2026-12-02b`) | After |
|---|---|---|
| GB corpus, first result right | 82% (top five 86%) | 86% (top five 89%) |
| South Carolina corpus | 83% (86%) | 85% (87%) |
| GB adversarial backlog (209 queries that failed on 2026-12-02) | 16% (35%) | 63% (77%) |
| South Carolina adversarial backlog (100) | 16% (29%) | 63% (71%) |

By kind, GB: town with county 87% to 93%, village with county 70% to 90%, hamlet with county 45%
to 68%, suburb with county 53% to 75%, flats 73% to 82%; no kind fell. South Carolina: address with
town 79% to 83%, typed without commas 83% to 86%. The backlog's grid references, coordinates,
links, postcode shapes, "nr" places, tram stops and Gaelic names now all pass; Welsh names 89%.

Still failing (the backlog's misses are in `app/corpus/search/results/backlog/` after a run):
landmarks OSM names differently ("Big Ben" is Elizabeth Tower), nicknames ("Jimmys", "Old Joe",
"QEUH"), business parks and malls without a name match, apartment complexes not in OSM (about
half of those tried), "SC State University" (the state's abbreviation inside a name), interstates
by number ("I-26"), and hamlets OSM lacks.

### 2026-12-03: South Carolina's 911 address points in the index

The state's NG911 address points (3.0M, `docs/DATA-SOURCES.md`) joined OSM's addresses and the
Census ranges in the street index (data `us-sc/2026-12-03b`). Two counties are held out of the
index, Sumter (urban) and Williamsburg (rural), and the SC corpus's 600 addresses now come from
them alone; the statewide cases drawn before are in `app/corpus/search/reference/us-sc.jsonl`.

| | Before (OSM + Census ranges) | With the 911 points |
|---|---|---|
| SC corpus, held-out counties, first result right (top five) | 90% (90%) | 90% (90%) |
| Old statewide cases (an upper bound: answers now in the index) | 85% (87%) | 98% (99%) |
| …first answer on the house (not "approximate position") | 63 of 600 | 558 of 600 |
| …first answer within 50 m | 196 | 538 |
| SC adversarial backlog (100) | 63% | 65% (its 3 addresses: 1 to 3) |

By kind on the held-out counties: Google's pasted address 87%, address with town 88%, typed
without commas 93%, number and street only 87%, ZIP codes 100%; Sumter 277 of 300 right,
Williamsburg 256 of 300. The held-out counties can't show a gain (they get no points), only that
nothing got worse; GB's index is unchanged. A cold address search downloads 85 kB gzipped at the
median (was 79 kB), 268 kB at the 90th percentile (was 240 kB), 776 kB at most (was 1,046 kB).

## Tuning history

Tuning lives in `pipeline/hah/regions/gb_tuning.json` (copied into the manifest) and was
chosen with `engine/bench/tune.ts` (grid search on median IoU).

| Date | Change | Walk | Cycle | Drive |
|---|---|---|---|---|
| 2026-11-28 | Baseline: free-flow speeds, 4/3/2 min walking caps, closing 60/150/400 m | 0.79 | 0.73 | 0.23 |
| 2026-11-28 | Walk cap 2 min + closing 120 m; cycle speeds ÷ 0.85 (≈ 18.6 km/h); drive × 3 on roads ≤ 30 mph, 1 min overhead, robust snapping, fill enclosed pockets < 3 km² | **0.80** | **0.81** | **0.54** |

### Driving: below the 0.75 target, shipped anyway (decision, 2026-11-28)

The design doc's gate said a mode below target stays hidden. Driving is the exception:

- For realistic commutes (16–60 min) the median IoU is 0.60–0.63 with area ratio ≈ 1: the
  engine draws areas of the right size in the right place, differing in detail.
- The worst cases are very short drives (≤ 10 min) in town centres, where TravelTime's
  proprietary congestion/parking model gives much smaller areas. Nobody chooses where to live
  by a 5-minute drive.
- TravelTime is not ground truth; both are models, and its references were captured at
  "08:00 UTC on the day of the query", leaving from the target rather than arriving.
- Hiding driving would remove the most-used mode outside cities.

The UI labels travel times as estimates without live traffic. Ideas for closing the gap
(per-road-class factors fitted per time band, junction delays, traffic-signal counts from OSM)
are listed in the plan's follow-ups.

## Walkability vs Walk Score

The walkability score (method in `docs/DATA.md`) is checked against real Walk Scores: 13,414
Austin, TX streets with Walk, Bike and Transit Scores, collected in 2022 for the
walkable-streets-polyline project (`~/Projects/beveradb/walkable-streets-polyline/data/`,
one geocoded point per street). `pipeline/scripts/calibrate_walkability.py` clips a Geofabrik
Texas extract to the streets' area, scores it with the pipeline's own code, and samples our
100 m grid at each street's point.

```bash
cd pipeline
uv run python scripts/calibrate_walkability.py \
  --pbf ~/Projects/beveradb/hah-data-cache/us/texas-latest.osm.pbf \
  --csv ~/Projects/beveradb/walkable-streets-polyline/data/batch-geocoder-output-filtered-formatted-with-walkscore.csv
```

Results (2026-11-29, OSM Texas extract of that day; 13,322 of the 13,414 streets sampled,
the rest fall in cells with no walk-graph node within ~150 m):

| Measure | Ours vs Walk Score |
|---|---|
| Pearson correlation | 0.91 |
| Spearman (rank) correlation | 0.91 |
| Mean absolute difference | 7.6 points |
| Median absolute difference | 5.6 points |
| Same named band (0–24, 25–49, 50–69, 70–89, 90–100) | 73% |
| Of streets we score ≥ 70, Walk Score also ≥ 70 (precision) | 69% |
| Of streets Walk Score scores ≥ 70, we also do (recall) | 72% |

A quantile-mapping calibration curve fitted on these points comes out almost exactly the
identity (our 72 ≈ their 70, our 92 ≈ their 90) and doesn't improve agreement (MAE 7.5,
same band 73%), so the published score is uncalibrated (`CALIB_*` in `score.py` is the
identity). Differences are what you'd expect: Walk Score's POI data is commercial
(Google/Localeze-style listings) while ours is OSM, and its scores are per address while ours
are per 100 m cell.

Caveats: one city, in the US, and Walk Score itself is a model. OSM's coverage of shops and
amenities differs between places, so agreement in GB may differ from Austin's; it hasn't been
measured (Walk Score's GB coverage isn't something we have data for). Spot-check GB towns you
know when changing the method.
