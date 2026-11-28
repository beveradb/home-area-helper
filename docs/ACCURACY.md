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
(run the benchmark to fill this in)
<!-- accuracy:end -->

## Tuning history

(see below)
