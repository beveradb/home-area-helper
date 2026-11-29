# Phase: driving accuracy

**Status:** driving shipped below its gate. Median IoU against TravelTime is 0.54 overall, 0.60–0.63
for 16–60 min, and 0.28 for drives of 15 min or less. Gate: 0.75. Details and reasoning:
`docs/ACCURACY.md`.

Current tuning (`pipeline/hah/regions/gb_tuning.json`): free-flow speeds × 1, roads with a speed
limit ≤ 30 mph × 3, 60 s overhead, 400 m closing, pockets < 3 km² filled.

## Ideas, roughly by expected value

1. **Per-class factors fitted by time band.** Motorway and trunk vs urban streets; the grid search
   so far used one global factor. Extend `engine/bench/tune.ts` to optimise per class
   (coordinate descent).
2. **Junction delays.** Add a per-node penalty at traffic signals (`highway=traffic_signals` in OSM),
   roundabouts and major/minor junctions. This needs node tags in the pipeline and one byte per
   node in the HAHR tiles (bump the format version and update both readers).
3. **Short-drive overhead.** Small areas from short drives suggest TravelTime uses less overhead
   than our urban × 3 implies for local trips. Consider making the urban factor apply only above a
   distance threshold, or use a smaller factor on residential roads.
4. **Direction.** References are "leaving from" and the engine is "arriving at". Add a forward-search
   option to the benchmark to separate model error from direction asymmetry.
5. **A fresh drive reference set.** Arrive-by 09:00 on a fixed weekday, ~40 origins of mixed density;
   the old references mix capture dates and times.

Done when: median drive IoU ≥ 0.75 (or Andrew accepts a documented lower bar), with before/after
in the accuracy doc's tuning history.
