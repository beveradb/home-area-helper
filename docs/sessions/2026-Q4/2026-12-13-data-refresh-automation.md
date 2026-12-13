# Data refresh, automated (lane A) — 2026-12-13

**Project:** home-area-helper (homearea.info)   **Branch/commit:** PR #150 (merged), #154 (issues)   **Status:** done: `refresh.yml` live on main (daily 03:15 UTC); first unattended publish lu/2026-12-13; pipeline 2.4.0

## Summary
Lane A of three parallel sessions (handoff `docs/handoff/2026-12-13-data-refresh-automation-handoff.md`,
coordination `2026-12-13-coordination.md`, a lead session relaying). Goal: keep all 80 regions'
data current with no one present, cheaply, on a path that outlives the AWS credits. Guide for
everything built: **`docs/REFRESH.md`**.

## Andrew's decisions (2026-12-13)
- January: **backfill + split**. 31 restorable regions refresh timetables on runners; the other 49
  get whole rebuilds on AWS (~$15 credits). The schedule starts all of it.
- **GitHub Actions where a region fits**, AWS spot otherwise.
- **Keep the whole S3 cache** (218 GB): refreshes skip the regenerable ~150 GB on read; nothing deleted.
- OK to create a scoped R2 token by API and set repo secrets.

## What was found
- Nothing refreshed: builds read any cached file, the cache keeps everything. Clipped OSM extracts,
  basemap cuts, France's catalogue, API-found feed URLs, most countries' timetables were frozen.
  Deleting `osm/<x>-latest.osm.pbf` (the old OPERATIONS recipe) changed nothing.
- Pinned transit days (it, pl, cl, at; br, ee self-expiring) and hand-bumped years (ÖBB, Swiss,
  Verbünde) would publish old timetables that pass every check.
- The Nomad Karaoke account had already used its free 100 GB egress in December (172 GB by the
  13th): runners reading S3 pay $0.09/GB. Hence restore from R2 and fetch feeds from publishers.
- Runners (`ubuntu-latest`) build whole from nothing: lu 2.5 min, ee 6, ch 25 (8.5 GB), se 39
  (14.9 GB, near the limit); us-vt needs its hand-made OpenAddresses file (cache only); no hit a
  Geofabrik "network unreachable" (downloads now retry). the nl and it probes were still running
  after 1 h 45 (Actions run 49161413033 has their result): at that pace, both are AWS regions.

## What changed
- `sources.json` per build; `hah refresh status|plan|restore|record`; step `*-meta.json` published;
  backfilled into the 31 live versions that saved cloud builds made (`scripts/backfill_build_meta.py`,
  run 20261213-205807-b176, paired by publishing run).
- `hah cloud build --fresh` (63 GB sync instead of 200), `--next-free-version`, `--expect-live`,
  `--no-live-checks`; `hah publish --next-free-version --expect-live`.
- `pin_service_date`, `check_pinned_date`, `timetable_year` in `transit.py`; regions switched.
- Downloads retry network failures (`NETWORK_RETRY_WAITS`; tests zero them in `tests/conftest.py`).
- `.github/workflows/refresh.yml` + `.github/scripts/refresh_result.py`; state at
  `data.homearea.info/ops/refresh-state.json`; one ntfy note per run; one `refresh` issue per
  failing region (#154).
- Secrets: `HAH_R2_TOKEN` (CF account token, item read/write on `homearea-data` only, id
  5b6cef3b…), `HAH_CF_ACCOUNT`, `HAH_AWS_*`, region keys; `DATAFORDELER_API_KEY` added to SSM.
- nir's mode note: "No timetables for this here" (from its next refresh).

## Verified
lu timetables restored from R2 and rebuilt on a runner; us-vt whole `--fresh` on AWS (both
check-only); then a real run on main published **lu/2026-12-13** (previous kept, 2026-12-08b
pruned, `sources.json` keeps the old whole-build date). A local review found that a timetable
rebuild would reset the whole-rebuild clock (critical) plus four important issues: all fixed with
tests before merge.

## Gotchas for the next session
- live-checks.yml's concurrency keeps one pending run: a dispatch can be replaced by a later one
  (other lanes' deploys); the later run still checks the new data.
- The scoped R2 token logs "Failed to read versioning status" on prune: harmless.
- GitGuardian flagged lane B's public CF beacon token (`analytics.ts`) on PRs that merge main.
- Tests read `MOBILITAETSVERBUENDE_*` from the shell: unset them (`env -u …`) to run `test_at.py`.

## Next
Addresses and index editions by schedule (SIMD 2026, Leefbaarometer 2026, Paavo Jan 2027); whole
refreshes of small regions on runners once every live version carries `sources.json`; at the
credits' end, move the kept 68 GB to R2 (`docs/REFRESH.md`, Costs).
