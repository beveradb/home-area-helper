# Singapore: LTA DataMall API key — 2026-12-13

**Project:** home-area-helper (homearea.info)   **Branch/commit:** main, PR #171 (691947e, app 2.63.1)   **Status:** done

## Summary
Andrew added the real LTA DataMall API AccountKey to the repo `.envrc` as
`SINGAPORE_DATAMALL_ACCOUNT_KEY`. The older `SINGAPORE_DATAMALL_KEY` (2026-12-11) is an Extended
OBU Library SDK key that DataMall's API refuses with 401. With the new key, Singapore was rebuilt
on its real data. Trains now come from LTA's own train GTFS instead of estimated OpenStreetMap
lines. Buses take DataMall's current BusServices headways instead of the 2021 feed. Published as
`sg/2026-12-14`, and the code, docs and explainer merged in #171.

## What changed
- **Key verified:** one call each to BusServices and BusRoutes returned 200.
- **Code** (`pipeline/hah/regions/sg_transit.py`): `datamall_key()` reads
  `SINGAPORE_DATAMALL_ACCOUNT_KEY`. `datamall_link()` accepts `link` as well as `Link`, because
  LTA's GTFSScheduleTrain answer is `{"value":[{"timestamp":…,"link":<signed S3 URL, 15 min>}]}`.
  `test_sg.py` has a test on that real answer shape.
- **Secrets:** the key is pushed to SSM `/homearea/env/` (`hah cloud secrets push`) and to the
  GitHub secret `SINGAPORE_DATAMALL_ACCOUNT_KEY`. `.github/workflows/refresh.yml` passes it to the
  refresh builds.
- **Docs:** `DATA-SOURCES.md` (Singapore timetables rewritten), `DATA.md`, `ACCURACY.md`,
  `REFRESH.md`, and the methodology explainer `app/src/methodology/regions/sg.ts` (trains from
  LTA's timetable; buses still estimated).
- **Data:** run `20261214-031149-b20c` (`hah cloud build sg --corpus --publish`) published
  `sg/2026-12-14`, and `sg/2026-12-10` was pruned.
  - 279,824 connections on 2026-12-15: bus 260,654, MRT 16,141, LRT 3,029 (286,035 before).
  - Bus headways from DataMall for 759 of 782 directions: 7 from the 2021 feed, 16 at the
    12-minute default, 12 with no weekday service.
  - `hah validate`: 26 checks, 0 failed. `hah plausible`: 19 checks, 0 blocking.
  - Reach from the city centre (Raffles Place), 30 minutes: transit 104.6 km² (113.3 before),
    bus 47.9 (48.0), train 90.4 (94.8), walking 12.3.
- **Spot check of LTA's GTFS:** East-West Line, Jurong East to City Hall, 28.5–29.5 minutes on
  1,010 trips. North-South Line stations are 2–3 minutes apart. Realistic.
- The deploy of 2.63.1 succeeded. The lead session ("Homearea tool vision and roadmap") was told
  that Singapore is published.

## Decisions & rationale
- **Renamed the variable the code reads** instead of overwriting the value of
  `SINGAPORE_DATAMALL_KEY` in Andrew's `.envrc`. That leaves his file as he wrote it, and the
  old key is simply unused.
- **Built once without `--publish` first**, because LTA's train GTFS had never been read for
  real. Published only after checking the reach numbers and spot-checking run times.

## Learnings / gotchas
- **Running `hah cloud secrets push` for a key that lives in the repo `.envrc`:** a nested
  `direnv exec` unloads the other directory's variables. What worked: read the value with
  `direnv exec .. printenv NAME`, then run
  `env -u DIRENV_DIFF -u DIRENV_DIR -u DIRENV_FILE -u DIRENV_WATCHES NAME="$K" direnv exec ~/Projects/beveradb uv run hah cloud secrets push NAME`.
- **`hah cloud fetch` does not bring the basemap down**, so `hah publish` of a fetched build
  fails validation ("no files for basemap"). Publish with `hah cloud build <id> --publish`
  instead.
- The cloud publish logged `cache purge failed: Authentication error` (Cloudflare). It is not
  blocking: `regions.json` with a cache-busting query showed `sg/2026-12-14` at once.
- **LTA's train GTFS is feed version 0.1, valid 2025-01-01 to 2026-12-31.** The build reads it
  once a month (`transit/sg/datamall-GTFSScheduleTrain-<YYYYMM>.zip`).
- Spot-checking a GTFS by "any trip that serves both stations" can pick the long way round: the
  North-South Line also reaches City Hall from Jurong East. Filter by route.

## Open threads & next steps
- **January:** check that the monthly re-read picks up LTA's next train GTFS. If LTA hasn't
  published one, the refresh's feed checks should refuse to publish, and `sg` keeps its December
  data.
- Bus run times are still road distance at 16 km/h, unmeasured. DataMall has no per-stop bus
  timetable.
- Optional: remove the unused `SINGAPORE_DATAMALL_KEY` from `.envrc`, GitHub secrets and the
  `REFRESH.md` notes. It does no harm left in place.

## Related docs
- `docs/DATA-SOURCES.md` (Singapore, "Timetables")
- `docs/research/2026-12-08-countries/sg-impl.md` ("Upgrade 2026-12-11")
- `docs/sessions/2026-Q4/2026-12-11-last-five-countries.md`
