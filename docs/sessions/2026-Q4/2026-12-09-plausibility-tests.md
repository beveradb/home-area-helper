# Tests that ask "is this answer believable?" — 2026-12-09

**Project:** home-area-helper (homearea.info)   **Branch/commit:** main 2a50508 (PR #113)   **Status:** merged. `hah plausible` ran on a cloud builder and gated a real publish (`lu/2026-12-09`). The engine-PR job passed on CI (69 regions in 148 s).

## Summary
This session followed `docs/handoff/2026-12-09-plausibility-tests-handoff.md`. It brainstormed with
Andrew, then ran `/autonomous` and `/shipit`. Every region now gets the sanity check a person would
make, automatically: real searches from its biggest towns with the app's own engine, comparing the
answers with each other and with similar cities elsewhere. It blocks a publish, and blocks engine
PRs. Its first full run found 28 US and other cities whose public transport is missing from the
build.

## Andrew's decisions (2026-12-09)
- **What blocks a publish:** the build-side checks and the engine-run checks, on the cloud builder
  before `hah publish` (option b).
- **When it runs:** every region publish, plus every PR that touches the engine (it blocks the
  merge). Never on a schedule.
- **Fully automated:** "i don't want to be in the loop". Nothing is sent to him. A warning blocks
  unless the publishing session accepts it with a reason.
- **How:** Node on the builder, with one TypeScript runner using the real engine (approach A).

## Decisions I made (check these)
- **Targets:** GeoNames `cities15000` snapshot in the repo (`engine/plausible/towns.json`). A
  region's 5 biggest towns, one per city (15 km apart), filtered by country and US state code.
- **Transit centre:** for transit the search starts at the busiest 500 m of stops within 3 km.
  GeoNames puts Montréal on Mount Royal, and the first run flagged a fixed build because of it.
- **Calibrated on all 69 live regions**, not tuned to them:
  - **Transit in a city of 200,000+:** under 1.5× walking is a WARN. It's a FAIL in a city of a
    million, or when a third of the region's cities fall short.
  - **Small towns without a timetable:** one region-wide warning.
  - **A car slower than a bike:** a warning, because central London at 9 am is like that (GB's
    rush-hour tuning).
  - **Central London's walkability at 99%:** fine.
  - **Dropped connections:** retried.
- **Standing accepts** (`pipeline/hah/plausible_accepted.json`, each with a reason):
  - GB's rush-hour driving;
  - Germany's GISD, flat per municipality;
  - Prague's boroughs, all in Czechia's better half.
  - "Meads, KY", given 288,649 people by GeoNames, is dropped at the source.
- **Engine PRs block only on what's new.** `engine/plausible/baseline.json` holds the 29 regions'
  known findings. A publish still has to fix or accept its own.
- **validate:**
  - big idle feeds and the stops-served share FAIL;
  - per-feed counts are compared feed by feed;
  - address rows read: under 50% FAIL;
  - `REPLACES`: Canada holds at least what Ontario did (it passes all 32 counts).
- **Not built:**
  - rendered pictures and a vision-model verdict (the two picture failures seen are prevented by
    construction since #102);
  - a homes count per region (Turnstile and rate limits);
  - border towns beyond `check_neighbours`.
- **Backfill:** `plausible.json` was uploaded into all 69 live versions, so the first publishes
  have peers to compare against. No existing file changed.

## What changed
- **Engine:**
  - `engine/plausible/checks.ts`, with 20 tests;
  - `engine/scripts/plausible.ts`: a build on disk or a URL; `--all`, `--baseline` and
    `--write-baseline`;
  - `towns.json` and `baseline.json`.
- **Pipeline:**
  - `hah plausible`, run by `hah publish`, with `--accept` and `--skip-plausible`;
  - `hah cloud build --accept`;
  - Node 22 in the image;
  - validate: `check_transit_feeds`, `check_feed_counts`, `check_shortfalls`, `check_replaced`;
  - transit records each feed's `stops` and the day's `dateCoverage`;
  - address points tally rows (`addressRows` in `geocode-meta.json`);
  - `scripts/make_plausible_towns.py`;
  - pipeline 2.3.0, engine package 2.7.0.
- **CI:** a `plausible` job on PRs touching `engine/src` or `engine/plausible`.
- **Docs:** `TESTING.md` ("Plausibility"), `OPERATIONS.md`, `ADDING-A-REGION.md` (what a region must
  pass), `DATA-SOURCES.md` (GeoNames `cities15000`), the design in `docs/superpowers/specs/`, and
  `docs/handoff/2026-12-09-transit-gaps-handoff.md`.

## Numbers
| | |
|---|---|
| Broken Canada (`ca/2026-12-09b`) | FAIL: transit beats walking in 3 of 5 cities (Toronto 0.4×, Montréal 0.4×) |
| Fixed Canada (`ca/2026-12-09c`) | passes, 23 checks |
| All 69 regions, 5 towns, Mac | 584 s |
| All 69 regions, 2 towns, CI | 148 s, 0 blocked with the baseline |
| First full run | 28 cities of 200,000+ under 1.5× walking; 12 small-town regions with no timetabled service in their biggest towns |
| `lu` on a cloud builder | validate 22 checks; plausible 11 checks, 0 blocking; published `lu/2026-12-09` |

## Learnings / gotchas
- **The Mobility Database marks MARTA, IndyGo and MCTS `inactive`**, and their copies there are
  stale. The US states skip them, so Atlanta, Indianapolis and Milwaukee have no transit in the
  build. Nothing noticed until this suite.
- **`geocode-meta.json` already had `addressPoints` as a count.** The local review caught the new
  tally overwriting it, which would have crashed validate on older builds.
- **GeoNames points aren't centres** (Mount Royal), and its populations can be wrong (Meads, KY).
- **A spot builder was taken back mid-run.** Its replacement checks out the branch's latest
  commit, not the one it started on.

## Open threads
**Start the next session from `docs/handoff/2026-12-09-transit-gaps-handoff.md`** (Andrew,
2026-12-09: "i'll start a new session to work from the handoff doc on everything remaining"). It
has two parts.
- **Part 2 first: the live checks are red.** It was red all afternoon, before this work too.
  - Belgium's address corpus sits on its floor (`address 91% < 91%`) in every run.
  - The listings contract had Utah 502s.
  - Its filter catalogue was once out of step with main (a PR merged before the service deployed).
- **Part 1:** find each missing agency's own GTFS, rebuild
  those states' transit, and rewrite the baseline. Until then, republishing those regions (the
  monthly timetable refresh included) stops at `hah plausible` on the FAILs.
- Christchurch (1.1×), Zaragoza (1.2×) and Espoo (1.5×) are in the baseline as warnings, not yet
  looked at.
- Rendered pictures with a vision-model verdict, if a future picture failure gets past the
  measured checks.

## Related docs
- `docs/TESTING.md` ("Plausibility"), `docs/OPERATIONS.md` ("Is the answer believable?")
- Previous: `docs/sessions/2026-Q4/2026-12-08-cloud-build-and-ci.md` (Canada's timetable day)
