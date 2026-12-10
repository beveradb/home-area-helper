# Live checks green, and the cities without public transport: 2026-12-10

**Project:** home-area-helper (homearea.info)   **Branch/commit:** main (PRs #121, #125, #126, #129)   **Status:** merged; 13 US states republished through `hah plausible`

## Summary
This session followed `docs/handoff/2026-12-09-transit-gaps-handoff.md`.
- **Part 2, the live checks:** green again (a full run on #121 passed every job).
- **Part 1, the cities with little or no transit:** the causes were in our pipeline more than in
  the data. Agencies' current feeds are now read from their own sites, timetables refresh
  weekly, and stops without their own time are timed between the timed ones. The affected US
  states were rebuilt and published through `hah plausible`.

## Part 2: the live checks
- **Belgium's address floor (91% < 91%)**
  - **Cause:** #97 (Spain), not a republish. The last green run and the first red one read the
    same data, `be/2026-12-08`.
  - **What #97 changed:** a street beside a town named like its district now counts 2, not 3. So
    "…, Valladolid" prefers the city's own street.
  - **The effect in Belgium:** "Tervuursesteenweg 448, Mechelen" names the arrondissement. Mechelen
    city's street has no number 448, and the real address is in Hofstade, next door. The city's
    street without the number came first.
  - **Fix (#121), `Geocoder.addresses`:** when no street at the top tier has the number asked for,
    a mapped address with it, beside the town, counts as the town's own again. Only:
    - with a name that fits as well as the town's own ("Oak Ave" isn't Old Oak Avenue);
    - within 3 km of the town's street of that name, ignoring articles. This keeps out
      Rathausstraße 5 in Glücksburg, 9 km from Flensburg, and Coimbra's "Rua do Norte";
    - not when the postcode typed is the town's (a code the data holds).
  - **Corpus, all 73 regions against live data:** 7 cases fixed (be 4, lu 2, dk 1), none lost.
    **No floor changed.**
- **Utah's 502s:** three Utah requests in one run failed, and never again. It was the service
  restarting during a deploy. The contract retries a 502-504 or a dropped connection once,
  after 20 s; `/v1/check` asks no source. The retry was exercised in a real run.
- **Catalogue out of step:** each country session deploys the listings service before merging,
  which is the rule. Each window (Estonia's 0.19.0, Mexico's 0.20.0) turned every live check
  red. `/v1/check` refuses any filter it doesn't know, so a service that takes every request
  main's app sends is ahead, not broken. A different catalogue alone is now a **warning**; a
  refused request still fails (`OPERATIONS.md`).

## Part 1: the cities without transit
I checked each of the 28 cities' feeds against the publisher. The causes:

| Cause | Cities | Fix |
|---|---|---|
| Catalogue entry `inactive`, its mirror copy stale; a current feed on the agency's site | Milwaukee, Indianapolis, Tucson, St. Petersburg, Little Rock, Worcester, Greensboro, Fresno | `PUBLISHER_FEEDS` in `regions/us_state.py` (#125) |
| Stale at the publisher too | Atlanta (MARTA, to 12-11), Colorado Springs (to 10-24), Omaha (to 12-12) | the same table, read on the nearest Tuesday inside their dates (`same_weekday`) |
| A feed read as first downloaded, forever (the S3 cache never expires) | Tulsa (current feed, no buses in the build) | `Feed.max_age_days`: a cached copy older than 7 days is downloaded again |
| Stops with no time of their own dropped | Orlando (LYNX 90% untimed), Huntsville (Orbit 92%) | timed between the timed stops either side, as GTFS says |
| `US/Central` unknown on the builder (Debian's tzdata-legacy) | three Wisconsin feeds skipped | legacy zone names mapped |
| A rolling file (calendar_dates only, from the day fetched); the build's day was the day before | Worcester | WRTA read inside its own dates (#126) |
| Current feeds with little service | Columbus GA, Fort Wayne, Tampa; also Boise, Lexington, Norfolk/Virginia Beach, Tri-Cities | accepted with a reason in `plausible_accepted.json` (#126) |

- **MCTS's terms** (read on the publisher's page): every representation must say the product isn't
  sponsored or operated by MTS or MCTS, and show the dates the data was last updated and is valid
  to. `Feed.credit` puts all three in the credits line. MCTS's zip is dated 1980 throughout and has
  no `feed_info.txt`, so "updated" is the server's `Last-Modified`.
- **The refresh is opt-in per feed:** catalogue mirrors, US agencies' own feeds and Flix. The local
  review caught that a blanket refresh would overwrite feeds made from another file and cached
  under its URL (Victoria's inner zips, EMT Madrid without frequencies, Hong Kong's trams).
  Luxembourg's URL is an API page.
- **`transit-region` can be accepted, city by city (#126):** it FAILs when a third of a region's
  200k+ cities fall short. Indiana and Georgia have two each, so one thin network blocked every
  publish for good. It is now accepted only when each city it names short has its own
  `transit-beats-walk@Town` accepted. The FAIL's own name doesn't work, and neither does a
  rule-wide accept: Canada's outage day would pass that.

## Decisions I made (check these)
- Publisher feeds for stale agencies, read on the nearest Tuesday inside their dates
  (`same_weekday`), rather than no service at all. MARTA was read on 2026-12-08.
- `transit-region` accepted city by city (the threshold was the plausibility session's
  calibration, not Andrew's).
- A different listings catalogue alone is a warning, not a failure.
- The Belgium fix's guards: 3 km; fit no worse than the town's own street; postcode.

## Publishes (2026-12-10, all through `hah plausible` on the cloud builder)
| State | Version | City fixed | Plausible |
|---|---|---|---|
| us-az | 2026-12-10 | Tucson (Sun Tran) | 0 warnings |
| us-ar | 2026-12-10 | Little Rock (Rock Region) | 0 warnings |
| us-nc | 2026-12-10 | Greensboro (GTA) | 0 warnings |
| us-co | 2026-12-10 | Colorado Springs (Mountain Metro, read on 2026-10-20) | 0 warnings |
| us-ma | 2026-12-10 | Worcester (WRTA, #126) | 0 warnings |
| us-ga | 2026-12-10 | Atlanta 0.6× → 5.3× (MARTA, read on 2026-12-08) | Columbus accepted |
| us-ne | 2026-12-10 | Omaha (Omaha Metro, read on 2026-12-08) | 0 warnings |
| us-wi | 2026-12-10 | Milwaukee 0.2× → passing (MCTS; three `US/Central` feeds back) | 0 warnings |
| us-ok | 2026-12-10 | Tulsa (its expired copy downloaded again, #129: 3,779 connections) | 0 warnings |
| us-al | 2026-12-10 | Huntsville 0.2× → 0.9× (untimed stops timed) | Huntsville accepted: 33 trips citywide 07:00-09:00 |
| us-fl | 2026-12-10 | St. Petersburg (PSTA), Orlando (LYNX timed) | Tampa accepted (1.48×) |
| us-ca | 2026-12-10 | Fresno (FAX from the mirror: 8,528 connections) | 0 warnings |
| us-in | 2026-12-10b | Indianapolis 0.2× → 3.4× (IndyGo) | Fort Wayne accepted |

- **`2026-12-10b` for Indiana:** a run interrupted by a spot reclaim had already uploaded `2026-12-10`
  without switching to it, and `--from` a saved run lacked the basemap, so it was a full rebuild.
- **Spot reclaims:** they took six runs in one evening. Restarts went on demand, as `ADDING-A-REGION.md` says.
- **Baseline** (`engine/plausible/baseline.json`) rewritten over all 75 live regions: 17 regions
  with known findings, down from 29.

## Also found and fixed on the way
- **#129:** a refreshable feed whose cached copy's own service ends before the build's day is
  downloaded once more and read again (once a run). A fixed age can't catch a file the agency
  replaced inside the window: Tulsa's S3 copy was two days old and had already run out.
- The fallback of `feed_dates` to `calendar_dates.txt` was dropped in review, because it could
  move other regions' service days. WRTA's `same_weekday` does the job.

## Open threads
- Zaragoza's buses end 2026-10-05, and Spain's national portal (NAP 1176) needs a key.
- Christchurch, Toledo, Baton Rouge and Anchorage: current feeds with plenty of service, yet a low
  ratio. Check each build's `transit-meta.json`.
- Other countries' feeds still never refresh (Spain's, Portugal's and New Zealand's publisher
  feeds; derived feeds need their parent refreshed and re-derived).
- Ties in `stop_sequence` order hops arbitrarily in `conn` (this predates the session).
- **Norfolk and Virginia Beach** (us-va) fail `transit-region`: HRT's feed is current and thin
  (164 and 101 departures near the centres). Accept both cities, with that evidence, at Virginia's
  next publish.
- **Christchurch and Espoo** (nz, fi) fail `transit-region` too. Christchurch's feed is current with
  plenty of service, so check the build. Espoo reaches 1.46×, a real result (trains add nothing
  over buses there).
- **The deploy-first window:** the listings contract now only warns, but a branch's service is
  live before its code is reviewed. Worth keeping sessions' listings deploys short.
