# Handoff: tests that ask "is this answer believable?" (written 2026-12-09)

For a new session. Brainstorm first (`superpowers:brainstorming`) with Andrew, then build. Read
`CLAUDE.md`, `docs/TESTING.md` (the test layers we have), `docs/OPERATIONS.md` ("Building in the
cloud"), and the last section of `docs/sessions/2026-Q4/2026-12-08-cloud-build-and-ci.md`.

## Why

On 2026-12-09 Andrew searched for areas within 30 minutes of Vancouver Main Terminal by public
transport, and got a blob about 1.5 km across: smaller than 20 minutes by bike. Canada had shipped,
`hah validate` had passed (25 checks), the search corpus scored 96%, and the live checks were green.

The cause: `transit.service_date` picked 2027-01-12, past the end of most Canadian feeds. 55 of
133 feeds had no service: TransLink, TTC, STM and OC Transpo among them. The build logged a
warning ("2027-01-12 suits 78 of 133") that nobody read, and per-feed lines saying
"0 connections". Fixed in #103: 30 minutes of transit from Vancouver went from 5.1 km² to 60.8.
The same bug hit Spain (Cercanías at zero) and would have hit France.

**The gap.** Every check we have asks whether the parts look right:
- files present, sizes, shards;
- counts within 10% of the last version;
- known places found;
- searches that don't throw;
- requests the listings service takes.

None asks whether the *answer* is believable. A human does that by comparison: transit 30 beats a
bike 20 in a city centre; Vancouver's answer looks like Toronto's; the map isn't blank. Comparisons
like these hold in every region, so they can be generated from data rather than written per region.

## Andrew's ask (2026-12-09)
"How we could catch issues like this (but more broadly, whole classes of issues which might be
caught by a human like me doing a 'sanity check'), how to ensure they cover all supported
countries/regions in future", and a handoff for a new session to brainstorm and build better tests.

## What has slipped through so far (the classes to cover)
Collected from the session records. Each was found by a person or by luck, not by a test.

| Class | Example (date) | What a test would have compared |
|---|---|---|
| A mode with no vehicles behind it | Canada transit on 2027-01-12: big agencies at 0 (2026-12-09) | transit reach vs walk reach at a major station; known agencies have service |
| A step that silently did less | 55 of 133 feeds empty; walkability killed and retried (2026-12-08/09) | share of inputs that contributed; warnings turned into failures |
| Data missing at a border | Georgia/Wyoming boundaries missing from Geofabrik extracts: "Valdosta, GA" found nothing (2026-12-08) | search for each neighbour's big towns from inside the region |
| A source answering with a page, not data | census.gov's rejection page cached as a zip (2026-12-08) | content checks at fetch (some exist), not only HTTP 200 |
| Layering mistakes | `--from` left a stale transit tile (2026-12-09; validate caught it) | already covered by tile counts: keep that kind of check |
| Visual emptiness | the blank band under Canada's border at zoom 5 (2026-12-09) | rendered map pictures: share of blank pixels over land |
| Bad first view | Canada opened on the corridor, Vancouver cut off (2026-12-09) | the region's big cities inside the first view |
| Listings blocked or empty | Funda 403s (2026-12-05/06); a stale listings deploy broke "Show homes" (2026-12-05) | homes count > 0 for each region's biggest city (the contract checks shape, not results) |
| Measures flat or missing in places | GISD flat inside German cities (2026-12-08, caught by research) | spread of deciles within each big city |

## Ideas, by where they would run

**1. In `hah validate`, blocking the publish (fast, uses only the build):**
- Transit inputs:
  - fail if a feed that is one of the region's largest by stops (or in a known-agencies list, like
    `known_places.json`) has 0 connections on the chosen day;
  - fail, not warn, when the chosen day suits under, say, 90% of feeds;
  - the per-feed table goes into `counts.json`, so a later version is compared feed by feed.
- Every step's "did less than it could" signals become checks. Examples: feeds skipped,
  addresses dropped, zones without polygons, walkability chunks with no nodes.
- **Replacing a region:** compare against the region it replaces (`ca` against `ca-on`, inside
  Ontario), not "no previous version".

**2. A plausibility suite on the engine (a built or live region, minutes per region):**
- **Targets:** for each region, its N biggest towns (GeoNames population, inside the region's
  area: an independent source, like the corpus), plus its main station or centre.
- **Invariants:** run real searches there (as `engine/src/query.ts`, the way the app does; a
  script like the Vancouver check in the session record) and assert:
  - longer time, more area;
  - "any public transport" covers at least bus and at least train;
  - at a big city's centre, transit 30 reaches at least k × walk 30;
  - drive 20 ≥ cycle 20 ≥ walk 20 outside the very centre;
  - neighbourhood filters leave some, but not all, of a big city;
  - walkability is high in the centre and low at the edge.
- **Peers:** the same numbers for comparable cities across all regions. Flag outliers: Vancouver at
  5 km² beside Toronto, Montréal and Calgary at 50+ would have stood out.
- **Coverage:** the list of targets comes from `regions.json` and GeoNames, so every new region is
  covered on the day it ships. Thresholds are ratios, not per-region numbers.

**3. Pictures (a judgment a human makes in a glance):**
- **Render:** `scripts/capture-example.mjs` already renders headless pictures. Render each
  region's first view and a city-centre answer.
- **Measure:** blank-pixel share over land, the answer's area against its expected footprint, and
  whether the big cities are in the first view.
- **Judge:** optionally, a vision model, cheap at one or two pictures per region: "does this map
  look broken?" with a short rubric.

**4. A sanity sheet per publish (forces a look):**
- **What:** `hah publish` (or `hah cloud build --publish`) writes one page per region with the
  key numbers, the per-feed table, the peer comparison and the pictures. It's published as a
  private artifact or saved with the run, and its link goes in the session record.
- **Why:** a human (or the session) reads it before calling a region done. It's the same
  comparisons as above, laid out for the eye.

**5. Live checks (nightly and after each deploy or publish):** run the plausibility suite against
production for every region, in rounds; the corpus already does this for search. The ntfy alert
then covers "unbelievable", not only "broken".

## Constraints
- TravelTime: 100 hits a month, at most about 10 a day through the guard. It's a reference for a
  handful of cases, never a test dependency. Ask Andrew before any use (`CLAUDE.md`).
- Live checks already take 20–40 minutes. A plausibility suite over 70+ regions needs sampling or
  rounds, or must run per region at publish.
- Third-party calls go through the backend (listings service), with caps.
- `hah validate` must stay fast and offline: put the engine-based suite in its own command
  (`hah plausible <region>`?) that `hah cloud build --publish` runs before publishing.
- The tests must not be tuned to today's data (the lesson of 2026-12-02 in `TESTING.md`): use
  ratios, independent sources and peer comparison.

## Questions for Andrew (brainstorm)
- Which of these should block a publish, and which only alert?
- A vision-model judge in the nightly checks: worth its cost? Which model, and how often?
- The sanity sheet: does he want to see one per publish, or only when something is flagged?
- Known agencies per region: hand-kept (like known places), or "the largest feeds by stops"?
- Should the first targets be a fixed list of world cities he cares about (Vancouver, Toronto,
  London, Amsterdam…), or generated for every region from the start?

## Done when
- The classes above each have a check, or a recorded decision not to.
- A rebuild of Canada on the old code (service day 2027-01-12) **fails** the new checks, so they
  catch the real bug. Spain's Cercanías case too.
- Every published region passes, or its failures are understood and fixed.
- `docs/TESTING.md` has the new layers, and `docs/ADDING-A-REGION.md` says what a new region must
  pass before it ships.
