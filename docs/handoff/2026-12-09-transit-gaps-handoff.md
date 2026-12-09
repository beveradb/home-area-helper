# Handoff: cities whose public transport is missing from the build (found 2026-12-09)

For a new session. Found by the first full run of `hah plausible` (`docs/TESTING.md`,
"Plausibility") over every live region, on 2026-12-09.

## What was found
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

## The cause, where checked
The US states take their feeds from the Mobility Database catalogue and skip any not marked
`active` (`regions/us_state.py`, `regions/country.py` `mobility_feeds`). Several big agencies'
entries are `inactive`, and their copies there are stale:
- **MARTA** (`mdb-368`): calendar to 2026-08-21.
- **IndyGo** (`mdb-1237`, `ntd-50050`): feed_info to 2024-02-24 and 2025-06-07.
- **MCTS** (Milwaukee, `mdb-2127`, replacing `mdb-1318`): inactive.

So those cities have no service in the build at all. The agencies publish current GTFS on their
own sites. Not checked yet: the others in the table (each may be a missing feed, a catalogue entry
without a box, or a real service gap).

## What to do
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

## Until then
Every republish of these regions (the monthly timetable refresh included) stops at
`hah plausible` on the FAILs (`transit-region`: a third of a region's cities without service). The
warnings can be accepted with a reason. That's deliberate: Atlanta without MARTA isn't a believable
answer.
