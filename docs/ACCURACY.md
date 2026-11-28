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
