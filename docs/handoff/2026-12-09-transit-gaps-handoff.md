# Handoff: what's left after the plausibility tests (2026-12-09)

For a new session. Two parts:
1. **Cities whose public transport is missing from the build.** Found by the first full run of
   `hah plausible` (`docs/TESTING.md`, "Plausibility") over every live region, on 2026-12-09.
2. **The live checks are red**, for reasons unrelated to that work (bottom of this doc). Fix them
   first: while they're red, every publish and deploy sends Andrew an alert that means nothing new.

Read `CLAUDE.md`, `docs/TESTING.md` and `docs/OPERATIONS.md` ("Is the answer believable?") first.

## Part 1: cities whose public transport is missing

### What was found
In these cities of 200,000+, 30 minutes of public transport from the busiest stops reaches less
than 1.5× what 30 minutes of walking does. About 0.3× means **no service at all**: the area is only
the walk to a stop. Atlanta, Milwaukee and Indianapolis are each a few km² while their peers
elsewhere reach 4× walking.

| Region | City | Population (GeoNames) | Transit 30 ÷ walk 30 |
|---|---|---:|---:|
| es | Zaragoza | 686,986 | 1.2× |
| fi | Espoo | 323,910 | 1.5× |
| nz | Christchurch | 419,200 | 1.1× |
| us-ak | Anchorage | 289,600 | 1.0× |
| us-al | Huntsville | 215,006 | 0.2× |
| us-ar | Little Rock | 202,591 | 0.3× |
| us-az | Tucson | 542,629 | 0.3× |
| us-ca | Fresno | 542,107 | 0.3× |
| us-co | Colorado Springs | 456,568 | 0.3× |
| us-fl | Orlando | 334,854 | 1.0× |
| us-fl | St. Petersburg | 257,083 | 0.3× |
| us-fl | Tampa | 414,547 | 0.7× |
| us-ga | Atlanta | 510,823 | 0.6× |
| us-ga | Columbus | 206,922 | 1.2× |
| us-id | Boise | 235,684 | 1.4× |
| us-in | Fort Wayne | 260,326 | 0.5× |
| us-in | Indianapolis | 887,642 | 0.2× |
| us-ky | Lexington | 320,347 | 1.3× |
| us-la | Baton Rouge | 227,470 | 0.6× |
| us-ma | Worcester | 206,518 | 0.3× |
| us-nc | Greensboro | 285,342 | 0.9× |
| us-ne | Omaha | 486,051 | 0.3× |
| us-oh | Toledo | 265,638 | 1.1× |
| us-ok | Tulsa | 413,066 | 0.3× |
| us-va | Norfolk | 238,005 | 0.9× |
| us-va | Virginia Beach | 454,808 | 0.6× |
| us-wa | Tri-Cities | 244,036 | 1.4× |
| us-wi | Milwaukee | 563,531 | 0.2× |

Regions of small towns only, where none of the biggest towns' transit beats walking
(`transit-towns`, a warning): us-sc, isl, us-de, us-nd, us-wv, us-ri, us-sd, us-ms, us-wy, us-nh,
us-mt, us-me.

### The cause, where checked
The US states take their feeds from the Mobility Database catalogue and skip any not marked
`active` (`regions/us_state.py`, `regions/country.py` `mobility_feeds`). Several big agencies'
entries are `inactive`, and their copies there are stale:
- **MARTA** (`mdb-368`): calendar to 2026-08-21.
- **IndyGo** (`mdb-1237`, `ntd-50050`): feed_info to 2024-02-24 and 2025-06-07.
- **MCTS** (Milwaukee, `mdb-2127`, replacing `mdb-1318`): inactive.

So those cities have no service in the build at all. The agencies publish current GTFS on their
own sites. Not checked yet: the others in the table (each may be a missing feed, a catalogue entry
without a box, or a real service gap).

### What to do
1. **Per agency, find the current GTFS from the publisher**, as the playbook says for every source.
   Then add it as an extra feed, the way Canada's `extra` and Spain's Madrid metro are added. Record
   each in `DATA-SOURCES.md`.
2. Consider a catalogue rule. When an agency's only entries are `inactive`, look for its NTD or
   publisher feed instead of dropping it silently. At least list the dropped big agencies in
   `transit-meta.json`, so `hah validate` can say so.
3. Rebuild `transit` (and `manifest`) for each state in the cloud, and publish. `hah plausible` must
   pass, or each remaining warning must be accepted with a reason ("the agency publishes no
   GTFS", checked on a date).
4. After each publish, remove its findings from `engine/plausible/baseline.json`, or rewrite the
   whole file:
   `npx tsx scripts/plausible.ts --all --towns 2 --baseline plausible/baseline.json --write-baseline plausible/baseline.json`.
   The baseline only stops these known issues from blocking engine PRs. Publishing a region still
   needs each issue fixed or accepted.

### Until then
Every republish of these regions (the monthly timetable refresh included) stops at
`hah plausible` on the FAILs (`transit-region`: a third of a region's cities without service). The
warnings can be accepted with a reason. That's deliberate: Atlanta without MARTA isn't a believable
answer.

## Part 2: the live checks are failing (as of 2026-12-09, 21:00 UTC)
`.github/workflows/live-checks.yml` ran red on every run that afternoon (runs 48376025102 to
48403113727). Each failure sends Andrew an ntfy alert. Two causes, neither from the plausibility
work. `lu/2026-12-09`, published by that session, passed its corpus.

### Belgium's address search sits on its floor (every run)
- **What fails:** `app/src/search.corpus.test.ts` > Belgium: `address 91% < 91%`. The floor is in
  `app/corpus/search/thresholds.json` (`be.address: 0.91`), and the score rounds to 91% but sits
  just under it.
- **Already failing before the plausibility merge:** run 48376025102 on 94b6a00. Find when it
  started with `gh run list -w live-checks` and the corpus artifact (`search-corpus-results`).
  Compare the misses in `corpus/search/results/` with the last green run. The likely suspects are
  a search change that day (the France, Spain and Germany work changed shared search code:
  word-town filing, stop words, shard splits) or a Belgium republish.
- **The fix:** find what dropped and fix the search, per TESTING.md, "When a real search fails". A
  named case and a unit test for each real miss, then every region's corpus again. Lower the
  floor only if the misses are answer-key noise, and say why in the commit. Don't lower it just
  to go green.

### The listings contract (two separate failures)
- **us-ut, 502s from the service** (run 48385492025 and others): `FAIL us-ut buy, defaults: HTTP
  502`. Check whether it repeats. If it does, look at the listings service's log on hf2 for Utah's
  adapter. If it doesn't, it was an upstream hiccup: consider one retry in
  `app/scripts/listings-contract.ts` for a 502 only, not for other errors.
- **Catalogue out of step** (run 48398648553 on 8196484): "listings.homearea.info runs filters
  catalogue b337396ee9f5, this checkout has e4caaea9f26c". A PR changed the filter catalogue and
  merged before the service was deployed. The rule is in memory and `OPERATIONS.md`: the service
  deploys first, from main. The next run (on a993833) no longer showed it. Confirm `/healthz`
  matches main's catalogue. If not, deploy the listings service from main (`listings/deploy.sh`,
  after merging `origin/main`).

### Done when
- A full `gh workflow run live-checks.yml` passes: corpus, named searches, journeys and listings
  contract, every region.
- Each cause is written down in the session record. A floor that changed says why.
