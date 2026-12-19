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

## Public transport (Netherlands, 2026-12-06)

Our timetable areas (`engine/src/transit.ts`, OVapi's GTFS for Tuesday 2026-12-15) against
TravelTime's (`/v4/time-map`, arrival 09:00 on the same day): 20 places (city centres, a science
park, Schiphol, small towns), bus / train / any public transport, 30 and 60 minutes; 120 areas
(`pipeline/scripts/capture_traveltime_transit.py`, kept in `<cache>/transit/refs/`). Bench:
`cd engine && npx tsx bench/transit-accuracy.ts --data <nl build> --refs <cache>/transit/refs/nl-traveltime.geojson`.
Gate: median IoU 0.65 per mode.

| Mode | Minutes | n | Median IoU | Lowest IoU | Median area ratio (ours / TravelTime) | Median time |
|---|---|---|---|---|---|---|
| bus | 30 | 20 | 0.79 | 0.61 | 1.01 | 26 ms |
| bus | 60 | 20 | 0.76 | 0.60 | 1.05 | 88 ms |
| **bus** | all | 40 | **0.77** | | 1.04 | |
| train | 30 | 20 | 0.76 | 0.41 | 1.08 | 28 ms |
| train | 60 | 20 | 0.75 | 0.07 | 0.98 | 194 ms |
| **train** | all | 40 | **0.75** | | 1.05 | |
| transit | 30 | 20 | 0.78 | 0.50 | 1.03 | 38 ms |
| transit | 60 | 20 | 0.77 | 0.65 | 1.04 | 216 ms |
| **transit** | all | 40 | **0.77** | | 1.04 | |

- **Every mode passes** (0.75–0.77), with areas within 5% of TravelTime's.
- How it got there (2026-12-06/07): the first run counted walking alone up to the full limit
  (bus 0.74, train 0.35, transit 0.76; our areas 1.1–2.6× TravelTime's). Counting walking alone
  up to 15 minutes, as TravelTime does (`walkOnlyCapS`), gave bus 0.76, train 0.61, transit 0.77.
  Then (CodeRabbit's review) areas are drawn only from stops where someone boards, so the walk to
  the first vehicle keeps to its 15 minutes, and the timetables' no-pickup / no-drop-off stops are
  kept: train 0.75.
- The lowest train scores are town centres a long walk from their station (Maastricht Vrijthof,
  Groningen Grote Markt at 60 minutes): TravelTime caps all walking in a journey at 15 minutes, we
  allow 15 at each end. Ours is how people use trains.
- No GB or US references: the TravelTime key allows 100 hits a month, and this capture used them
  (a GB capture after it failed). GB and the US are checked by journeys below until next month's.

Journeys (any public transport, arriving by 09:00 on 2026-12-15; door to door, with the walks and
the wait at the end; the timetabled ride in brackets, from the operators' own timetables as I know them):

| To | From | Ours | Ride alone |
|---|---|---|---|
| Manchester Piccadilly | Stockport / Wilmslow / Leeds station | 11 / 30 / 77 min | ~10 / ~20 / ~55 |
| Edinburgh Waverley | Glasgow Queen Street / Leith | 62 / 30 min | ~50 / ~20 |
| Bristol Temple Meads | Bath Spa / Clifton | 16 / 35 min | ~12–15 / ~20–25 |
| Grand Central, New York | Downtown Brooklyn / Flushing / White Plains | 28 / 35 / 61 min | ~20 / ~35 / ~38 |
| UT Austin | Downtown Austin / Mueller | 20 / 29 min | ~10–15 / ~20 |
| Market St, San Francisco | Oakland 12th St / Palo Alto | 22 / 79 min | ~15 / ~45–60 + Muni |

### Counting the journey, not the wait after it (2026-12-17)

Until 2026-12-17 a public transport time ran from setting off to 09:00 itself, so a train that got
in at 08:35 counted 25 minutes of standing about. Andrew chose to count the journey alone
(2026-12-16: "it captures what people generally mean … places to live which plausibly could be a
commuter town"): each stop keeps its quickest journey arriving between 08:30 and 09:00
(`arriveSpanS`, tried every 5 minutes, `arriveStepS`). Set `arriveSpanS` to 0 for the old rule.

**TravelTime counts that wait, so this is a different question from its, and the scores above are
the old rule's.** On the same references (`bench/transit-accuracy.ts`, Netherlands):

| Mode | Old rule: median IoU, area ratio | New rule: median IoU, area ratio |
|---|---|---|
| bus | 0.77, 1.04 | 0.59, 1.53 |
| train | 0.75, 1.05 | 0.62, 1.34 |
| transit | 0.77, 1.04 | 0.55, 1.69 |

To check the search itself against TravelTime, run the bench with `--tuning '{"arriveSpanS":0}'`: it
must still give the old rule's scores. Live data, old to new, in km²:

| To | 30 minutes | 60 minutes | Search time, 60 min |
|---|---|---|---|
| King's Cross, train | 119 → 145 | 816 → 999 | 320 → 414 ms |
| Leeds station, train | 20 → 46 | 133 → 193 | 322 → 315 ms |
| Utrecht Centraal, train | 44 → 67 | 330 → 418 | 314 → 345 ms |
| Grand Central, train | 60 → 77 | 360 → 494 | 336 → 367 ms |
| Praça da Sé, São Paulo, any transit | 97 → 114 | 647 → 790 | 471 → 605 ms |

Peterborough station to King's Cross is 53 minutes (it was 78); Leeds from York 41 (52).
(Times on a Mac, data already loaded; the search downloads the same files. On a
simulated mid-range phone on 9 Mbit/s, opening a link to its answer: King's Cross 13.0 s before and
after, São Paulo 13.8 and 14.1 s.)

The journeys in the table above this section were timed by the old rule.

**Above 90 minutes the rule fades out**: timetables are read from 07:00, so a 110 minute journey
counts only if it arrives from 08:50, and at a 120 minute limit the old rule and the new one are
nearly the same (King's Cross gains 9 stops of 2,425). Nothing is worse than before; the app says
"Only journeys setting off after 07:00 are included". Reading from 06:30 would fix it, at a rebuild.

**Is it the wait, or the luckiest train?** Nearly all of it is the wait. Measured minute by minute on
live data (areas in km² at 60 minutes; "same trip" is the journey someone would take to be there
by 09:00, without its wait; "typical" the median over arrivals from 08:30 to 09:00):

| To | Old rule | Same trip, wait dropped | Typical | Best | What ships |
|---|---|---|---|---|---|
| King's Cross, train | 810 | 1043 | 1064 | 1113 | 999 |
| Leeds station, train | 134 | 214 | 210 | 222 | 193 |
| Leeds station, bus | 218 | 349 | 364 | 381 | |
| Utrecht, any transit | 1030 | 1560 | 1515 | 1689 | |
| Grand Central, train | 360 | 514 | 511 | 547 | 494 |
| Praça da Sé, any transit | 647 | 782 | 812 | 854 | 790 |

Picking the best adds 4 to 8% to dropping the wait in most of these (9% at worst). What ships looks
every five minutes, so it still counts up to five minutes of waiting, which roughly cancels that: it
comes out near or a little under the typical trip. Peterborough station to King's Cross: 78 minutes
by the old rule, 53 for the same trip and the typical one, 51 for the best, 53 as shipped.
### Cycling or driving to the station (2026-12-17, unmeasured)

A public transport search may start with a ride to a station (`engine/src/station.ts`). Since
2026-12-18 (app 2.68.0) the time limit is the train's and the ride comes on top: a station counts
when its journey fits the limit, and the road search runs backwards from all of them, giving each
street the quickest train it can ride to. The ride is at most 30 minutes by car, 20 by bike, and
nothing is added for parking. Walking to any stop always counts as well, and a bus stop is never
ridden to. There is no reference to score it against. (Until then the limit covered the whole
journey, with 5 minutes to park or 2 to lock a bike: Peterborough to King's Cross took 58 of 60
minutes by train, so cycling to the station added nothing, and Andrew read it as broken.)

Each junction keeps every way on that has a quicker train or a shorter ride than the others there
(`engine/src/ride.ts`). Keeping only the quickest lost whole towns: a fast station 25 minutes off
hid the local one, and drivers further out found the first too far and the second forgotten
(Rotherham, Maltby and Penistone to Leeds). Checked against every station searched alone, on random
networks (`ride.test.ts`).

Live data, 60 minutes, areas in km² (search time on a Mac, roads fetched afresh), before and after the
ride came on top of the limit (2026-12-18):

| To | On foot | By bike, before → after | By car, before → after |
|---|---|---|---|
| King's Cross, train | 999 | 3,644 → 7,005 (3.9 s) | 6,239 → 21,062 (7.3 s) |
| Leeds station, train | 193 | 2,031 → 3,550 (2.5 s) | 4,609 → 12,342 (3.5 s) |
| Utrecht Centraal, any transit | 1,462 | 2,626 → 4,541 (2.4 s) | 7,759 → 15,962 (6.2 s) |
| Grand Central, train | 494 | 1,308 → 2,508 (1.6 s) | 3,508 → 8,798 (10.6 s) |

The "before" times were 0.6 to 3.3 s. Every station whose train fits the limit now gets the whole ride
round it, so the roads fetched grow with the area; on a phone this is the slow part (roadmap 07).

## United States (unmeasured)

South Carolina (`us-sc`) and North Carolina (`us-nc`) are built with the `us` road profile (`pipeline/hah/roads/profiles.py`):
default drive speeds from typical posted limits (motorway 105 km/h down to residential
40 km/h), no tuning file, engine defaults. **None of it is measured.** There are no US
reference isochrones yet, so US driving accuracy is unknown; the Great Britain figures above
say nothing about it, and the GB tuning (peak-hour factors on low-limit streets) is not
applied. Walking and cycling use the same speeds as GB. Find or generate US references and
record a baseline here before tuning anything.

## Ireland and Northern Ireland (unmeasured)

Both built 2026-12-08. **Driving is unmeasured in both, and public transport in Ireland.** There
are no reference isochrones: the TravelTime key's month is spent (100 hits a month), so nothing
was captured, and the Great Britain and Netherlands figures above say nothing about either
region.

- Ireland (`ie`) uses the `ie` road profile (`pipeline/hah/roads/profiles.py`): km/h defaults
  from the general limits (motorways 120, national roads 100, built-up 50) and the implied limits
  `ie:urban` (50), `ie:rural` (80), `ie:regional` (80), `ie:national` (100), `ie:motorway` (120)
  and `ie:local` (60, the rural local limit since February 2025). No tuning file.
- Northern Ireland (`nir`) uses the `gb` profile (mph; 30, 60, 70) without Great Britain's
  tuning file (its manifest's `tuning` is empty), so the GB driving scores do not carry over.
- Ireland's timetable areas (the NTA's feed for Tuesday 2026-12-15: 96,878 connections) have no
  reference to compare with. The only check so far is a count of the feed against the build (the
  1,320 rail connections in the window are all the feed has). Northern Ireland has no timetables
  at all, so there is nothing to measure.
- Walking and cycling use the same speeds as GB.

Capture TravelTime references through the backend when the month turns (ask Andrew first) and
record a baseline here before tuning anything.

## Norway and Belgium (unmeasured)

Both built 2026-12-08. **Driving and public transport are unmeasured in both.** There are no
reference isochrones: the TravelTime key's month is spent (100 hits a month), so nothing was
captured, and the Great Britain and Netherlands figures above say nothing about either region.

- Norway (`no`) uses the `no` road profile (`pipeline/hah/roads/profiles.py`): km/h defaults
  from the general limits (50 in town, 80 outside, motorways 110, which are signed 90 to 110)
  and the implied limits `no:urban` (50), `no:rural` (80), `no:motorway` (110) and
  `no:living_street` (15). No tuning file.
- Belgium (`be`) uses the `be` profile: motorways 120, built-up 50, residential streets 30, and
  80 on open roads, where the law says 70 in Flanders and Brussels and 90 in Wallonia. The
  regional implied limits are read where a road carries one (`be-vlg:rural` 70, `be-wal:rural`
  90, `be-bru:urban` 30). So untagged rural roads are a little fast in Flanders and a little
  slow in Wallonia. No tuning file.
- The timetable areas (Entur's feed, 314,325 connections; GTFS.be's, 303,553; both for Tuesday
  2026-12-15) have no reference to compare with. The only checks so far are counts: Norway's
  2,024 rail connections in the window against a rough count of 2,234 hops straight from the
  feed, and Belgium's 6,192 against what SNCB's network should give. Express coaches ride as
  buses in Norway; Belgium has no coach timetables.
- Walking and cycling use the same speeds as GB.

Capture TravelTime references through the backend when the month turns (ask Andrew first) and
record a baseline here before tuning anything.

## Australia (unmeasured)

Built 2026-12-08. **Driving and public transport are unmeasured.** There are no reference
isochrones: the TravelTime key's month is spent (100 hits a month), so nothing was captured,
and the Great Britain and Netherlands figures above say nothing about this region.

- Australia (`au`) uses the `au` road profile (`pipeline/hah/roads/profiles.py`): km/h defaults
  of 110 on motorways, 100 on open roads and 50 in town, and the implied limits `au:urban` (50),
  `au:rural` (100), `au:motorway` (110) and `au:school` (40). Western Australia's and the
  Northern Territory's rural default is 110, which one profile can't hold, so untagged rural
  roads there are a little slow. No tuning file.
- The timetable areas (39 feeds with dates, 813,635 connections for Tuesday 2026-12-15, each
  feed read on its own clock) have no reference to compare with, and no count of the feeds
  against the build was made. Hobart and Canberra have no bus timetables, so their public
  transport areas are short: Hobart's has SkyBus alone (14 connections), Canberra's the light
  rail (560).
- Melbourne's suburban trains are filed as metro (GTFS route type 400), which puts them in the
  timetables' `local` layer (top speed 18 m/s as the crow flies). Whether an express hop faster
  than that is missed has not been checked.
- Walking and cycling use the same speeds as GB.

Capture TravelTime references through the backend when the month turns (ask Andrew first) and
record a baseline here before tuning anything.

## Finland (unmeasured)

Built 2026-12-08. **Driving and public transport are unmeasured.** There are no reference
isochrones: the TravelTime key's month is spent (100 hits a month), so nothing was captured,
and the Great Britain and Netherlands figures above say nothing about this region.

- Finland (`fi`) uses the `fi` road profile (`pipeline/hah/roads/profiles.py`): km/h defaults
  of 50 in town and 80 outside (trunk 90, secondary 70, tertiary 60), and 100 on motorways,
  with the implied limits `fi:urban` (50), `fi:rural` (80), `fi:trunk` (100) and `fi:motorway`
  (100). Motorways are signed 120 in summer and 100 in winter: the profile holds the winter
  figure, as the timetables are December's, so untagged motorways are slow in summer. No
  tuning file.
- The timetable areas (Fintraffic's national feed, 262,154 connections for Tuesday 2026-12-15)
  have no reference to compare with. The only checks so far are counts: the trains in the
  window, 208 against 213 in Digitraffic's own passenger feed for the same day, and repeats,
  85 of the 59,351 trips running that day being exact copies of another. Express coaches ride
  as buses.
- Walking and cycling use the same speeds as GB.

Capture TravelTime references through the backend when the month turns (ask Andrew first) and
record a baseline here before tuning anything.

## Sweden, Iceland and Luxembourg (unmeasured)

All three built 2026-12-08. **Driving and public transport are unmeasured in all three.** There
are no reference isochrones: the TravelTime key's month is spent (100 hits a month), so nothing
was captured, and the Great Britain and Netherlands figures above say nothing about these
regions.

- Sweden (`se`) uses the `se` road profile (`pipeline/hah/roads/profiles.py`): km/h defaults of
  110 on motorways and 50 in town, and outside towns by class (trunk 90, primary 80, secondary
  70, tertiary 60), where the law's base speed is 70; implied limits `se:urban` (50), `se:rural`
  (70), `se:trunk` (90) and `se:motorway` (110). No tuning file.
- Iceland (`isl`) uses the `is` profile: 90 on open roads (trunk 90, primary 85, secondary 75,
  tertiary 65), 50 in town, no motorways; implied limits `is:urban` (50) and `is:rural` (90).
  The law says 80 on gravel, and driving takes no account of a road's surface, so gravel roads
  are a little fast. No tuning file.
- Luxembourg (`lu`) uses the `lu` profile: motorways 130, open roads 90, built-up 50; implied
  limits `lu:urban` (50), `lu:rural` (90) and `lu:motorway` (130). Motorways are 110 in the wet,
  which is not read. Roads stop just past the border (one extract), so a drive in from Trier,
  Arlon or Thionville can't be worked out. No tuning file.
- The timetable areas (GTFS Sverige 2, 412,380 connections; Strætó's feed, 12,087, all bus;
  Luxembourg's national feed, 52,304; all for Tuesday 2026-12-15) have no reference to compare
  with. The only checks so far are counts against the feeds: Sweden's 5,581 rail connections in
  the window against 6,369 rail departures; Iceland's 525 trips against 554 starting between
  05:00 and 08:59; Luxembourg's 883 rail connections against 1,504 rail stop times arriving
  between 06:00 and 09:00. Express coaches ride as buses in Sweden; Iceland and Luxembourg have
  no coach timetables.
- Walking and cycling use the same speeds as GB.

Capture TravelTime references through the backend when the month turns (ask Andrew first) and
record a baseline here before tuning anything.

## Czechia (unmeasured)

Built 2026-12-08. **Driving and public transport are unmeasured.** There are no reference
isochrones: the TravelTime key's month is spent (100 hits a month), so nothing was captured, and
the Great Britain and Netherlands figures above say nothing about this region.

- Czechia (`cz`) uses the `cz` road profile (`pipeline/hah/roads/profiles.py`): motorways 130,
  open roads 90, built-up 50; implied limits `cz:urban` (50), `cz:rural` (90), `cz:trunk` (110),
  `cz:motorway` (130) and `cz:living_street` (20). The law's 110 on a motorway or expressway
  inside a town is read only where it is tagged. Whether Czech roads carry the `CZ:` tags was
  not counted. No tuning file.
- The timetable area (eight feeds, 338,714 connections for Tuesday 2026-12-15) has no reference
  to compare with. The only checks so far are counts against the feeds: 10,108 rail connections
  from the national train feed in the window, against its 9,687 train trips running that day
  (about one connection a trip, where buses have 1.9); and the agency names of the filtered bus
  file, which has none of the five systems read from their own feeds. Known and left in: 7,161
  rail connections of PID, IDS JMK and IDZK are in twice, which changes no journey. **The service
  date is two days into a new timetable year:** the year changes on 13 December, and some
  operators' new timetables were not yet registered when the feeds were read (bus trips in the
  filtered file fall from 75,214 on 8 December to 68,179 on 15 December), so rebuild after
  mid-December before measuring.
- Walking and cycling use the same speeds as GB.

Capture TravelTime references through the backend when the month turns (ask Andrew first) and
record a baseline here before tuning anything.

## Poland (unmeasured)

Built 2026-12-10. **Driving and public transport are unmeasured** (no reference isochrones;
TravelTime is not called without Andrew).

- Poland (`pl`) uses the `pl` road profile: motorways 140, expressways 120 where tagged (`trunk`
  110), open roads 90, built-up 50; implied limits `PL:urban`, `PL:rural`, `PL:expressway`,
  `PL:motorway`, `PL:living_street`, zones. No tuning file.
- Timetables: every train, WKD, 33 city networks and FlixBus, Tuesday 2026-12-15.
  `hah plausible` on the build (km², from each town's GeoNames point):

  | Town | Walk 30 | Cycle 20 | Drive 20 | Bus 30 | Train 30 | Transit 30 |
  |---|---|---|---|---|---|---|
  | Warsaw | 13.9 | 52.8 | 733.2 | 45.8 | 78.0 | 93.8 |
  | Kraków | 13.2 | 46.8 | 523.6 | 29.5 | 62.8 | 78.8 |
  | Wrocław | 14.0 | 56.7 | 472.3 | 27.3 | 40.9 | 52.9 |
  | Łódź | 13.9 | 51.8 | 498.2 | 23.5 | 36.3 | 52.0 |
  | Poznań | 12.3 | 48.9 | 526.9 | 20.2 | 64.6 | 78.2 |
## Italy (unmeasured)

Built 2026-12-10/11. **Driving and public transport are unmeasured** (no reference isochrones;
TravelTime is not called without Andrew).

- Italy (`it`) uses the `it` road profile: autostrade 130, main dual carriageways (mostly `trunk`)
  105 by default and 110 where tagged `IT:trunk`, open roads 90, built-up 50, residential 40;
  implied limits `it:urban`, `it:rural`, `it:trunk`, `it:motorway`, `it:zone30`. ZTL count only
  where tagged. No tuning file.
- Timetables on Thursday 2026-12-10 (before the timetable change). `hah plausible` on the published
  build (km², from each town's busiest stops):

  | Town | Walk 30 | Cycle 20 | Drive 20 | Bus 30 | Train 30 | Transit 30 |
  |---|---|---|---|---|---|---|
  | Rome | 13.5 | 49.4 | 484.5 | 23.6 | 56.7 | 70.8 |
  | Milan | 14.6 | 58.1 | 806.1 | 9.6 | 75.3 | 80.0 |
  | Naples | 9.6 | 34.0 | 630.5 | 8.9 | 2.5 | 8.9 |
  | Turin | 13.5 | 55.8 | 682.3 | 17.7 | 34.5 | 37.8 |
  | Palermo | 12.2 | 38.4 | 304.8 | 17.2 | 13.5 | 22.0 |

  Naples' test spot is on the hill of Capodimonte, 1.6 km from the metro, where only ANM's slow,
  infrequent buses help: accepted in `plausible_accepted.json`, with that reason.
- Walking and cycling use the same speeds as GB.

## Austria (unmeasured)

Built 2026-12-09. **Driving and public transport are unmeasured** (no reference isochrones;
TravelTime is not called without Andrew).

- Austria (`at`) uses the `at` road profile: motorways 130, Autostraßen (mostly `trunk`) 100
  where tagged, open roads 100, built-up 50, residential 30; implied limits `at:urban`,
  `at:rural`, `at:motorway`, `at:trunk`, `at:zone:30`. Alpine roads are as fast as their class
  says. No tuning file.
- Timetables: only Vienna's city network and ÖBB's trains (keyless), Thursday 2026-12-10.
  `hah plausible` on the build (km², from each town's GeoNames point):

  | Town | Walk 30 | Cycle 20 | Drive 20 | Bus 30 | Train 30 | Transit 30 |
  |---|---|---|---|---|---|---|
  | Vienna | 13.4 | 55.5 | 486.4 | 17.2 | 76.3 | 87.2 |
  | Graz | 13.2 | 49.5 | 534.2 | 3.3 | 23.8 | 23.8 |
  | Linz | 11.0 | 44.9 | 698.2 | 2.3 | 5.3 | 5.3 |
  | Salzburg | 12.3 | 49.9 | 430.6 | 3.5 | 8.2 | 8.2 |
  | Innsbruck | 11.3 | 35.9 | 258.1 | 2.7 | 17.8 | 17.8 |

  Vienna's transit reaches 6.5 times walking. Outside Vienna only trains run (no city buses or
  trams), so Linz and Salzburg reach less by "transit" than on foot: **`hah plausible` fails the
  region** (`transit-region`: Linz 0.5×) until the Verbünde's timetables come in.
- Walking and cycling use the same speeds as GB.

## Switzerland (unmeasured)

Built 2026-12-09. **Driving and public transport are unmeasured.** There are no reference
isochrones (TravelTime is not called without Andrew), and the Great Britain and Netherlands
figures above say nothing about this region.

- Switzerland (`ch`) uses the `ch` road profile (`pipeline/hah/roads/profiles.py`): motorways 120,
  Autostrassen (mostly `trunk`) 100 where tagged `CH:trunk`, open roads 80, built-up 50,
  residential streets 30; implied limits `ch:urban`, `ch:rural`, `ch:motorway`, `ch:trunk`,
  `ch:zone30`, `ch:zone20`. Mountain passes are as fast as their class says: a drive over the
  Alps is optimistic. No tuning file.
- The timetable (opentransportdata.swiss's national feed, 2027 timetable year) is read for
  Tuesday 2027-01-12: 371,913 connections in the 07:00 to 09:00 window (bus 314,456, tram
  29,358, rail 18,421, cable cars and funiculars 8,035, metro 1,499, boats 135), FlixBus 21. A
  plausibility check on the build (engine, from the station, no filters; km²):

  | From | Walk 30 | Cycle 20 | Train 30 | Bus 30 | Any transit 30 |
  |---|---|---|---|---|---|
  | Zürich HB | 13.4 | 51.4 | 72.7 | 27.9 | 89.7 |
  | Bern | 14.1 | 52.1 | 52.4 | 43.4 | 74.4 |
  | Basel SBB | 14.1 | 56.4 | 57.6 | 33.7 | 69.2 |
  | Lausanne | 12.2 | 36.2 | 46.8 | 22.9 | 60.6 |
  | Genève Cornavin | 13.3 | 48.4 | 44.6 | 29.7 | 57.9 |
  | Lugano | 11.6 | 36.6 | 22.6 | 23.6 | 37.9 |
  | Chur | 11.7 | 33.2 | 18.9 | 22.9 | 33.9 |

  Transit 30 reaches three to seven times walk 30 at every city station (Vancouver's broken
  build gave 5.1 km²). "Train" is rail, metro, tram and cable car, so Zürich's trams count there.
- Walking and cycling use the same speeds as GB.

## Portugal (unmeasured)

Built 2026-12-09. **Driving and public transport are unmeasured:** no TravelTime references (the
month's 100 hits; ask Andrew first). The `pt` road profile (`pipeline/hah/roads/profiles.py`):
motorways 120, vias reservadas 100, open roads 90, built-up 50; implied limits `pt:urban`,
`pt:rural`, `pt:trunk`, `pt:motorroad`, `pt:motorway`, `pt:living_street`. No tuning file. The
timetables were checked only by counts and reach (CP's 2,793 rail connections in the window match
its own file's 2,876 hops from 07:00 to 09:00; 30 minutes of transit from Rossio 56 km² against 3.3
on foot). Coimbra has train only (its city buses' feed is inactive), and 30 minutes from
Coimbra-B by train reached no further than walking in this check (16 CP hops arrive there between
07:00 and 09:00; why none counts was not investigated: look before measuring).

## Estonia (unmeasured)

Built 2026-12-09. **Driving and public transport are unmeasured.** There are no reference
isochrones (TravelTime is not called without Andrew).

- Estonia (`ee`) uses the `ee` road profile (`pipeline/hah/roads/profiles.py`): open roads 90,
  built-up 50, living streets 20, motorways and trunk roads 100 and 90 where untagged (the dual
  carriageways are signed 110 in summer, 90 or 100 in winter); implied limits `ee:urban`,
  `ee:rural`, `ee:living_street`. No tuning file.
- The timetable (the ministry's national feed) is read for Tuesday 2026-12-15: 60,115 connections
  in the 07:00 to 09:00 window (bus 57,433, tram 2,191, rail 485, ferry 6). `hah plausible` on the
  build (engine, from the town's middle, no filters; km²):

  | From | Walk 30 | Cycle 20 | Drive 20 | Bus 30 | Train 30 | Any transit 30 |
  |---|---|---|---|---|---|---|
  | Tallinn | 13.6 | 44.1 | 409.6 | 65.0 | 20.1 | 65.9 |
  | Tartu | 14.2 | 55.7 | 660.7 | 38.2 | 3.7 | 38.2 |
  | Narva | 10.0 | 25.1 | 98.0 | 10.7 | 3.0 | 10.7 |
  | Pärnu | 13.8 | 36.8 | 304.7 | 34.2 | 3.6 | 34.2 |
  | Kohtla-Järve | 10.6 | 34.9 | 265.3 | 17.9 | 3.1 | 17.9 |

  Transit 30 reaches 4.8 times walk 30 in Tallinn; Narva's town buses add little in the morning
  window. "Train" is Elron's trains and Tallinn's trams.
- Walking and cycling use the same speeds as GB.

## Hong Kong (unmeasured)

Built 2026-12-09. **Driving and public transport are unmeasured:** no TravelTime references
(the key's month is spent). Hong Kong (`hk`) uses the `hk` road profile: 50 wherever unsigned,
expressways 80 unless signed, `HK:urban` and `HK:rural` 50; no tuning file. Its timetables (the
community feed and the Transport Department's trams, Tuesday 2027-01-12) are checked only by
counts and one comparison: from Central station, 30 minutes of public transport against 30 of
walking (`docs/research/2026-12-08-countries/hk-impl.md`). The MTR's headways in the community
feed are built from MTR's published frequencies, not a timetable; tram stops between the first and
last are timed by distance.

## Singapore (unmeasured)

Built 2026-12-10. **Driving and public transport are unmeasured:** no TravelTime references (the
key's month is spent; ask first). Singapore (`sg`) uses the `sg` road profile: 50 wherever
unsigned, expressways 90, trunk 70; no tuning file. **Its timetable is itself an estimate**
(`hah/regions/sg_transit.py`): bus times between stops at 0.29 s a metre as the crow flies, MRT
and LRT runs at 50 s a stop plus 0.052 s a metre, headways from the 2021 community feed (new
services every 12 minutes). Checked only by end-to-end times of the long lines against published
ones (East-West about 70 minutes, North East 31) and by `hah plausible` (from Raffles Place, 30
minutes of public transport reach 9 times what walking does). Since 2026-12-13 the MRT and LRT are
LTA's own train timetable and bus headways DataMall's (`docs/DATA-SOURCES.md`); bus run times are still
road distance at 16 km/h, unmeasured.

## Mexico (unmeasured)

Built 2026-12-09/10. **Driving and public transport are unmeasured:** no TravelTime references (the
month's 100 hits; ask Andrew first). The `mx` road profile (`pipeline/hah/roads/profiles.py`):
autopistas 110, trunk 90, open roads 80, built-up 50, local streets 30; implied limits `MX:urban`,
`MX:rural`, `MX:motorway`, `MX:trunk`. No tuning file; Mexico City's traffic is surely slower than
these. The timetables are checked only by counts and reach (30 minutes from Bellas Artes: walking
13.7 km², any public transport 93.7; `DATA.md`, "Mexico"). Most of them are frequency-based
estimates; five feeds timed at one made-up speed were left out. Tijuana, Puebla and Ecatepec have no
timetable at all.

## Chile (unmeasured)

Built 2026-12-10. **Driving and public transport are unmeasured:** no TravelTime references (the
month's 100 hits; ask Andrew first). The `cl` road profile (`pipeline/hah/roads/profiles.py`):
autopistas 120, trunk 100, open roads 100, built-up 50, city avenues 60 to 70, residential 40;
implied limits `CL:urban`, `CL:rural`, `CL:motorway`, `CL:trunk`. No tuning file; Santiago's traffic
is surely slower than these. The timetables are checked only by counts and reach (`DATA.md`,
"Chile"). The regions' city buses are 2025's timetables read a year on (their files ended on
2025-12-31); Rancagua, Talca, La Serena–Coquimbo and Arica have no timetable at all, and no
regional train has one.

## Brazil (unmeasured)

Built 2026-12-10. **Driving and public transport are unmeasured:** no TravelTime references (the
month's 100 hits; ask Andrew first). The `br` road profile (`pipeline/hah/roads/profiles.py`): rural
dual carriageways 110 (`motorway`), single 100 (`trunk`), primary 70, secondary 60, tertiary 50,
local streets 30; implied limits `BR:urban` (60), `BR:rural`. No tuning file; São Paulo's and Rio's
traffic is surely slower than these. The timetables are checked only by counts and reach
(`DATA.md`, "Brazil"). SPTrans's and Rio's feeds are frequency-based; Fortaleza's buses are from
the 2022-23 timetable and Porto Alegre's from late 2025. Brasília, Salvador, Campinas' city buses,
Goiânia, Manaus and Belém have no timetable at all.

## Place search

Scored against real queries with answers from outside the index (`app/corpus/search/`,
`docs/TESTING.md`): the share whose first result is within the case's distance of the right
answer (a postcode's point for Land Registry addresses: 0.6 km; a 911 address point: 0.3 km).

| Region, data | Before (2026-12-02, app 2.5.1) | After this session's fixes |
|---|---|---|
| Great Britain, live `gb/2026-12-02` (no unnumbered streets) | 62% | 64% |
| Great Britain, the 2.5.1 build (every street; live as `gb/2026-12-02d`) | 71% | 82% (top five: 86%) |
| South Carolina, live `us-sc/2026-12-02b` | 49% | 82% (top five: 85%) |

By kind, after (GB on the 2.5.1 build): pasted address with postcode 100%, address with town 85%,
typed address 79%, flats 73%, roads 78%, towns 98% bare and 85% with county, villages 94% and 69%,
hamlets 60% and 45%, suburbs 70% and 53%, stations 95%, postcodes 100%. South Carolina: Google's
pasted address 82%, address with town 80%, typed without commas 83%, number and street only 84%
(first five), ZIP codes 100%.

Against Photon (the open-source OSM geocoder, public demo, same sampled cases): ours 78% vs 75%
in GB and 79% vs 43% in South Carolina. Photon is better on "Place, County" and on small places
our index lacks; ours on pasted addresses, flats, and US house numbers (Census ranges).

### 2026-12-03: counties, more kinds of place, typos, more shapes

From `docs/handoff/2026-12-03-search-quality-handoff.md`: counties, districts and states on every
indexed place; localities, housing estates, US subdivisions, apartment complexes, bases,
factories, tram and metro stops, motorway services and junctions; Welsh, Gaelic and former names
and airport codes; Wikidata as prominence; typo correction for streets and named things; kind
words; grid references, listing links and more coordinate and postcode shapes. Local builds of
the same OSM extracts as the live data, scored before and after:

| | Before (live `gb/2026-12-02d`, `us-sc/2026-12-02b`) | After |
|---|---|---|
| GB corpus, first result right | 82% (top five 86%) | 86% (top five 89%) |
| South Carolina corpus | 83% (86%) | 85% (87%) |
| GB adversarial backlog (209 queries that failed on 2026-12-02) | 16% (35%) | 63% (77%) |
| South Carolina adversarial backlog (100) | 16% (29%) | 63% (71%) |

By kind, GB: town with county 87% to 93%, village with county 70% to 90%, hamlet with county 45%
to 68%, suburb with county 53% to 75%, flats 73% to 82%; no kind fell. South Carolina: address with
town 79% to 83%, typed without commas 83% to 86%. The backlog's grid references, coordinates,
links, postcode shapes, "nr" places, tram stops and Gaelic names now all pass; Welsh names 89%.

Still failing (the backlog's misses are in `app/corpus/search/results/backlog/` after a run):
landmarks OSM names differently ("Big Ben" is Elizabeth Tower), nicknames ("Jimmys", "Old Joe",
"QEUH"), business parks and malls without a name match, apartment complexes not in OSM (about
half of those tried), "SC State University" (the state's abbreviation inside a name), interstates
by number ("I-26"), and hamlets OSM lacks.

### 2026-12-03: South Carolina's 911 address points in the index

The state's NG911 address points (3.0M, `docs/DATA-SOURCES.md`) joined OSM's addresses and the
Census ranges in the street index (data `us-sc/2026-12-03b`). Two counties are held out of the
index, Sumter (urban) and Williamsburg (rural), and the SC corpus's 600 addresses now come from
them alone; the statewide cases drawn before are in `app/corpus/search/reference/us-sc.jsonl`.

| | Before (OSM + Census ranges) | With the 911 points |
|---|---|---|
| SC corpus, held-out counties, first result right (top five) | 90% (90%) | 90% (90%) |
| Old statewide cases (an upper bound: answers now in the index) | 85% (87%) | 98% (99%) |
| …first answer on the house (not "approximate position") | 63 of 600 | 558 of 600 |
| …first answer within 50 m | 196 | 538 |
| SC adversarial backlog (100) | 63% | 65% (its 3 addresses: 1 to 3) |

By kind on the held-out counties: Google's pasted address 87%, address with town 88%, typed
without commas 93%, number and street only 87%, ZIP codes 100%; Sumter 277 of 300 right,
Williamsburg 256 of 300. The held-out counties can't show a gain (they get no points), only that
nothing got worse; GB's index is unchanged. A cold address search downloads 85 kB gzipped at the
median (was 79 kB), 268 kB at the 90th percentile (was 240 kB), 776 kB at most (was 1,046 kB).

### 2026-12-04: North Carolina's first build, and three fixes it found

North Carolina (`us-nc`) was measured before anything shipped, as `TESTING.md` asks: an answer
key first, then the sources. The key is 880 cases (`app/corpus/search/us-nc.jsonl`): 600 addresses
from AddressNC in the two counties held out of the index (Wayne: Goldsboro, an air base and
farmland; Ashe: rural, in the Blue Ridge), 240 place cases from the Census place gazetteer
(a list OpenStreetMap's names didn't come from), and 40 ZIP codes (a weak key: the gazetteer is
also the index).

| North Carolina, local build of 2026-12-04 | First result right | In the first five | Empty | Median distance |
|---|---|---|---|---|
| Google's pasted address (150) | 78% | 83% | 1 | 0.10 km |
| Address with town (150) | 79% | 83% | 1 | 0.10 km |
| Typed without commas (150) | 81% | 84% | 4 | 0.10 km |
| Number and street only (150; judged on the first five) | 80% | 80% | 0 | 0.20 km |
| ZIP codes (40) | 100% | 100% | 0 | 0 km |
| Cities, towns and villages, bare (80; first five) | 100% | 100% | 0 | 0.58 km |
| …with ", NC" (80) | 98% | 100% | 0 | 0.55 km |
| Census-designated places, bare (40; first five) | 85% | 85% | 1 | 1.05 km |
| …with ", NC" (40) | 75% | 85% | 1 | 1.05 km |
| **All (880)** | **84%** | **87%** | 8 | 0.16 km |

Wayne County 248 of 300 addresses right, Ashe County 229 of 300. The floors in
`thresholds.json` are these scores less two points.

What the misses are (123 addresses): 46 land 0.3 to 1 km away (a number placed along a long
rural road by the Census ranges: the mountains are where that estimate is worst); 19 are 1 to
5 km out; 24 are a number and street with no town, answered by a street of the same name in
another county (in the app the map view settles that); 28 with a town are more than 5 km out,
mostly streets neither OpenStreetMap nor the Census has in those counties (new subdivisions,
private lanes) and some whose postal town the index doesn't connect to the street; 6 found
nothing. Places (18 misses): small places that share a name with something bigger ("Kings
Grant", "Northchase", "Pleasant Hill"), places whose own point is 2 to 5 km from the middle of
their census outline ("Lake Waccamaw", "James City"), and one the index doesn't have ("Blue Clay
Farms").

**Numbered highways.** 43 of the 600 addresses (7%; 24 in Ashe) are on one. The register spells
it "North Carolina Highway 16", the Census "State Hwy 16", OpenStreetMap "NC-16", "NC Highway
16" or "N.C. 16", and each is a separate row in the index. The corpus writes them as people do
("NC-16 S" in Google's shape, "NC Highway 16 South", "nc 16 s", "NC Hwy 16 S"): 25 of 43 are
right. Written the register's way (`HAH_CORPUS_REGISTER_SPELLING=1`), 3 of 43 are, and the whole
corpus scores 81%. Not fixed: one row per road, whatever its sources call it, is the next thing
to do for rural addresses in both Carolinas.

**The address points.** Held-out counties can't show what the points add (they get none), so the
same comparison as South Carolina's: a build without them (`HAH_NO_ADDRESS_POINTS=1`) against
the build with them, on the held-out key and on 600 addresses drawn from the other 98 counties
(`app/corpus/search/reference/us-nc.jsonl`; an upper bound, as those answers are in the index).

| | OSM + Census ranges | With AddressNC |
|---|---|---|
| Held-out key (880), first result right (top five) | 84% (87%) | 84% (87%) |
| …number and street only | 82% | 80% (three cases: with 600,000 more streets in the index, a same-named street elsewhere comes first) |
| Statewide reference (600): first result right (top five) | 84% (86%) | 98% (99%) |
| …first answer on the house / "approximate position" / street or other / empty | 98 / 429 / 66 / 7 | 583 / 7 / 8 / 2 |
| …first answer within 50 m | 226 | 557 |
| Street rows / addr files / addr size (as stored) | 556,180 / 10,409 / 264 MB (76 MB) | 603,526 / 13,953 / 389 MB (110 MB) |
| Largest addr file | `mill_` 1.59 MB | `main_` 1.95 MB |
| Cold address search, download gzipped: median / p90 / max | 101 / 323 / 638 kB | 110 / 333 / 981 kB |
| Geocode build time / peak memory | 3 min 53 s / 3.4 GB | 6 min 26 s / 6.7 GB |

North Carolina's OpenStreetMap is better than South Carolina's to start with (1.65M addresses;
84% statewide without any register), and the register still takes "on the house" from 98 to 583
of 600 for 9 kB more per search at the median.

**Three fixes the run found**, each a real search that failed, each now a named case in
`search.data.test.ts` and a unit test:

1. **A street spelled out was never looked up** (every region). Typing turns "Ninth" into "9th",
   which is how OpenStreetMap usually writes it, and only the "9th" shard was read; a street the
   data spells out ("Ninth Street" in AddressNC, "Second Avenue" in Hove) is filed under the
   word. Both shards are read now. "715 Ninth St, Durham" went from the Census's estimate to the
   door; "Second Avenue, Hove" from nothing to the street.
2. **"Conway, NC" gave Conway, South Carolina.** A city 30 miles over the line outranked a
   village at home even with the home state typed. With the home state typed, places over the
   line now come after places at home that fit as well.
3. **"Rock Hill, SC" found nothing in North Carolina's region**: the clip had cut the neighbours'
   state boundaries, so no place over the line was in any state (`DATA.md`, "Neighbouring states
   are named").

Every region before and after this session's changes to shared code (local builds; Great
Britain and South Carolina data unchanged):

| Corpus | Before | After |
|---|---|---|
| Great Britain (987) | 86% (top five 89%) | 87% (89%): typed addresses 79% to 80%, roads 79% to 80% |
| South Carolina, held-out counties (640) | 90% (90%) | 90% (90%): address with town 88% to 89% (top five 89% to 91%) |
| North Carolina (880) | (new) | 84% (87%) |

No kind fell in either existing region, and their data is untouched: South Carolina's geocode
step, rebuilt with this session's pipeline code, came out byte for byte the same as the existing
build (all 16,801 files). US driving times remain unmeasured for both states.

### 2026-12-04: Texas's first build

Texas (`us-tx`) was measured the same way, on a key of 880 cases (`app/corpus/search/us-tx.jsonl`):
600 addresses from StratMap Address Points (TxGIO) in the two counties held out of the index
(McLennan: Waco and Baylor; Milam: rural, county roads), 240 place cases from the Census place
gazetteer, and 40 ZIP codes.

| Texas, local build of 2026-12-04 | First result right | In the first five | Empty | Median distance |
|---|---|---|---|---|
| Google's pasted address (150) | 67% | 68% | 4 | 0.14 km |
| Address with town (150) | 59% | 64% | 2 | 0.13 km |
| Typed without commas (150) | 70% | 74% | 1 | 0.12 km |
| Number and street only (150; first five) | 66% | 66% | 0 | 1.01 km |
| ZIP codes (40) | 100% | 100% | 0 | 0 km |
| Cities, towns and villages, bare (80; first five) | 93% | 93% | 0 | 0.6 km |
| …with ", TX" (80) | 86% | 93% | 0 | 0.6 km |
| Census-designated places, bare (40; first five) | 80% | 80% | 2 | 1.18 km |
| …with ", TX" (40) | 68% | 80% | 2 | 1.18 km |
| **All (880)** | **72%** | **75%** | 11 | 0.24 km |

**Lower than North Carolina's 84%, and the reason is Milam County.** McLennan's addresses are
right 255 of 300 times (85%, as North Carolina's counties); Milam's 138 of 300 (46%). Milam is
county roads ("5778 County Road 342, Milano"), where neither OSM nor the Census ranges know
most numbers: 76 misses are the right road with no such number on it, 66 an estimate along the
road 0.3 km or more out, 14 a same-named road elsewhere. That is what search is where there is
no address register, and it is why a held-out rural county is in the key. Outside the held-out
counties the points cover the state: 600 addresses drawn from the other 252 counties
(`reference/us-tx.jsonl`, an upper bound, since their answers are in the index) are right 98%
of the time (99% in the first five), on the house at a median 0 km. Corpus Christi is the
known exception (no points in the file; see `DATA-SOURCES.md`).

Two fixes came from it. **An area's point is now the middle of its largest piece**, not of its
first outer ring (`find.middle_of_largest`): the University of Texas at Austin's first ring is a
tract 4 km west of the campus, so "UT Austin" landed in the hills. Every region gets this at its
next build. **"The Alamo"** finds the town of Alamo (Hidalgo County) and a car rental first: OSM
calls the mission "Alamo Mission" (`name:en` "The Alamo Mission"), and "the" is dropped from a
query. Not fixed: a leading "The" is a hint for a landmark, but changing that is a ranking change
for every region, to be measured on all three corpora (open thread).

The floors in `thresholds.json` are these scores less two points. The other regions' data and
search code are unchanged by Texas.

### 2026-12-05: New York's first build, and three fixes for every region

New York (`us-ny`) was measured the same way, on a key of 880 cases (`app/corpus/search/us-ny.jsonl`):
600 addresses from the NYS SAM address points in the two counties held out of the index (Broome:
Binghamton; Schoharie: rural), 240 place cases from the Census place gazetteer, and 40 ZIP codes.

| New York, local build of 2026-12-05 | First result right | In the first five | Empty | Median distance |
|---|---|---|---|---|
| Google's pasted address (150) | 93% | 97% | 0 | 0 km |
| Address with town (150) | 92% | 97% | 0 | 0 km |
| Typed without commas (150) | 90% | 95% | 3 | 0 km |
| Number and street only (150; first five) | 89% | 89% | 1 | 0 km |
| ZIP codes (40) | 100% | 100% | 0 | 0 km |
| Cities, towns and villages, bare (80; first five) | 98% | 98% | 0 | 0.38 km |
| …with ", NY" (80) | 95% | 98% | 0 | 0.38 km |
| Census-designated places, bare (40; first five) | 93% | 93% | 0 | 0.61 km |
| …with ", NY" (40) | 90% | 93% | 0 | 0.61 km |
| **All (880)** | **92%** | **95%** | 4 | 0 km |

**The highest of any region, and mostly OpenStreetMap's doing.** The held-out counties have no
SAM points in the index, yet Broome's addresses are right 95% of the time and rural Schoharie's
87%: OSM has 59,080 addressed objects in a box round Binghamton against SAM's 28,599 points
(none with a source tag; an earlier import of county or state data, the likely common origin of
both). So here the key measures OSM's coverage more than SAM's. On 600 addresses from the other
counties (`reference/us-ny.jsonl`, in the index, an upper bound) first result right is 97%.

Named searches (`search.data.test.ts`) found three things, fixed for every region:

- **"350 5th Ave, New York, NY 10118" went to Brooklyn.** New York's state and biggest city share a
  name, and a part that is the state's name was dropped as the state. Now the state's own name
  straight after an address is its town (`cleanQuery`), and the home state's name no longer
  counts as an area word for a row at home (it told no row from another).
- **"Empire State Building" found the Empire Building first.** A named thing's words include
  its admin areas ("New York State" has "state"), so a name lacking a typed word still scored as
  exact. A name must hold every word typed with it (before any comma) to be exact.
- **Manhattan was "near Guttenberg" and "near Weehawken"**, the New Jersey towns over the Hudson,
  closer than New York City's one point at City Hall. A town on the same side of the home state's
  line now comes first, for places and named things alike (`add_context`, `_nearest_town`).

The live corpora of the other four regions were unchanged by the two search fixes (GB 87%, SC
90%, NC 84%, TX 72%). The context fix takes effect at each region's next build.

### 2026-12-05: California's first build

California (`us-ca`) on a key of 880 cases (`app/corpus/search/us-ca.jsonl`): 600 addresses from
OpenAddresses' sources in the two counties held out of the index (Solano: Vallejo, Fairfield;
Shasta: Redding, rural), 240 place cases from the Census place gazetteer, 40 ZIP codes.

| California, local build of 2026-12-05 | First result right | In the first five | Empty | Median distance |
|---|---|---|---|---|
| Google's pasted address (150) | 93% | 95% | 1 | 0.04 km |
| Address with town (150) | 92% | 93% | 1 | 0.04 km |
| Typed without commas (150) | 86% | 89% | 5 | 0.05 km |
| Number and street only (150; first five) | 83% | 83% | 1 | 0.07 km |
| ZIP codes (40) | 100% | 100% | 0 | 0 km |
| Cities, towns and villages, bare (80; first five) | 99% | 99% | 0 | 1.2 km |
| …with ", CA" (80) | 91% | 99% | 0 | 1.2 km |
| Census-designated places, bare (40; first five) | 90% | 90% | 0 | 1.42 km |
| …with ", CA" (40) | 75% | 90% | 0 | 1.42 km |
| **All (880)** | **90%** | **92%** | 8 | 0.09 km |

On 600 addresses from the other counties (`reference/us-ca.jsonl`, in the index, an upper bound)
first result right is 99%. The named searches found one fault for every region: **"Orange
County" found the city of Orange first** (the city's county gave it the word "county"); the rule
for named things (a name must hold every word typed with it before any comma) now applies to
places too, with the words after a comma passed through (they had been dropped before the place
search, which is what broke Great Britain's "Village, County" cases on the first try). The other
regions' corpora are unchanged by it (GB 87%, SC 90%, NC 84%, TX 72%, NY 92% on live data).

### 2026-12-05: the Netherlands' first build

The Netherlands (`nl`) on a key of 810 cases (`app/corpus/search/nl.jsonl`): 600 BAG addresses
from the two municipalities held out of the index (Deventer, a city; Westerwolde, rural
Groningen), in five shapes, 150 woonplaatsen from the BAG (the middle of each one's own outline;
judged on the first five), 60 postcodes and four-digit areas.

| Netherlands, local build of 2026-12-05 | First result right | In the first five | Empty | OSM only, no BAG |
|---|---|---|---|---|
| Google's "Brink 3, 7411 BR Deventer, Netherlands" (120) | 99% | 100% | 0 | 98% |
| A letter's "Brink 3, Deventer" (120) | 99% | 99% | 0 | 99% |
| Typed "brink 3 deventer" (120) | 100% | 100% | 0 | 100% |
| Street and number only (120; first five) | 83% | 83% | 0 | 85% |
| Postcode and number, "7411 BR 3" (120) | 93% | 93% | 0 | 0% |
| Woonplaatsen, bare (150; first five) | 98% | 98% | 0 | 98% |
| Postcodes "1012 LG", "1012lg" (47) | 100% | 100% | 0 | 0% |
| Four-digit areas "1012" (13) | 100% | 100% | 0 | 0% |
| **All (810)** | **96%** | **96%** | 0 | 75% |

On 600 addresses from the other municipalities (`reference/nl.jsonl`, in the index) first result
right is 96% (street only 86%). OpenStreetMap already holds the BAG's addresses (an import), so
the held-out key measures OSM's addresses, and the BAG's own contribution is the postcodes: an
OSM-only build answers none of them. "Street and number only" misses are the street's other
towns (there are dozens of each Hoofdweg and Dahliastraat; the map view settles it in the app).

Three faults the first scoring found, fixed before shipping: "7419 BH 108" found holiday chalets
numbered 108 (the number alone was searched as a name: a postcode followed by only a number is
now the postcode, 48% → 93%); "2e Weteringdwarsstraat 10" read "2e" as the house number (a code
review); "hoofdweg 67e" read the house letter as an ordinal. The other regions' corpora are
unchanged by the Dutch search (GB 87%, SC 90%, NC 84%, TX 72%, NY 92%, CA 90% on live data).
The 26 named searches (`search.data.test.ts`) pass; "Schiphol" alone puts the A4's junction of
that name first, the airport's station and terminal after it (OSM names the airport "Luchthaven
Schiphol").

### 2026-12-08: Ireland's and Northern Ireland's first builds

Ireland (`ie`) on a key of 260 cases (`app/corpus/search/ie.jsonl`): 200 places from GeoNames
(47 towns, 153 villages; the Republic only, GeoNames' `IE` file has none in the north) and 60 of
the built Eircode routing keys. Northern Ireland (`nir`) on 160 cases
(`app/corpus/search/nir.jsonl`): 100 GeoNames places (38 towns, 62 villages) and 60 of the built
BT postcodes. Scored against the local builds of 2026-12-08.

| Local builds of 2026-12-08 | Ireland, first result right | Northern Ireland, first result right |
|---|---|---|
| Towns, bare (47; 38) | 100% | 100% |
| Villages, bare (153; 62) | 98% | 100% |
| Postcodes: Eircode routing keys; BT postcodes (60; 60) | 100% | 100% |
| **All (260; 160)** | **99%** | **100%** |

Floors (`app/corpus/search/thresholds.json`): Ireland 96% overall (towns 96%, villages 95%,
postcodes 98%); Northern Ireland 97% (96%, 96%, 98%).

**Addresses are not scored in either region: no independent address key exists.** Neither has an
open address register (Eircode's database and GeoDirectory are sold; Land & Property Services'
Pointer is licensed), so every address in the index comes from OpenStreetMap alone and there is
nothing outside it to hold out, as the BAG or the US states' address points were. OpenStreetMap
has a house number for about 17% of the island's dwellings (494,423 objects; the dwelling count
is an estimate), so most street-and-number searches in Ireland can at best find the street, and
townland addresses only the townland. The postcode cases are the builds' own postcodes (drawn
from GeoNames), so they test the search, not the points: a whole Eircode finds only its routing
key's point, and where GeoNames' BT points come from is not stated.

### 2026-12-08: Norway's and Belgium's first builds

Norway (`no`) and Belgium (`be`) on a key of 560 cases each (`app/corpus/search/no.jsonl`,
`be.jsonl`): 300 addresses from the two municipalities held out of each index (Ålesund and
Lom; Mechelen and Vielsalm), written three ways, 200 places from GeoNames and 60 postcodes.
Scored against the local builds of 2026-12-08.

| Local builds of 2026-12-08 | Norway, first result right | Belgium, first result right |
|---|---|---|
| Address in full, "Naustvegen 54, 6006 Ålesund, Norway" (99; 100) | 100% | 93% |
| A letter's "Hamerstraat 13, Mechelen" (97; 97) | 99% | 94% |
| Typed "heembeemd 11 mechelen" (104; 103) | 99% | 95% |
| Towns, bare (40; 119) | 100% | 100% |
| Villages, bare (160; 81) | 98% | 100% |
| Postcodes (60; 60) | 100% | 100% |
| **All (560; 560)** | **99%** | **97%** |

Floors (`app/corpus/search/thresholds.json`): Norway 96% overall (each address shape 96%, towns
96%, villages 94%, postcodes 98%); Belgium 94% (address in full 90%, a letter's 91%, typed 92%,
towns 96%, villages 96%, postcodes 98%).

**Norway's address key is weak.** OpenStreetMap imports the same register (Kartverket's
Matrikkelen), so the addresses of the held-out kommuner are in the index from OSM anyway: the
key measures the search over OSM's addresses, not what the register adds, as with the BAG in
the Netherlands. Belgium's key is from BeST, with Mechelen (Dutch) and Vielsalm (French) held
out, so its address scores are over what OpenStreetMap has there. The postcode cases are the
builds' own postcodes, so they test the search, not the points.

Not scored: Brussels, where a street is in the index in French, in Dutch and under
OpenStreetMap's bilingual name (neither held-out municipality is bilingual), and the 134,186
Walloon register rows without a position.

### 2026-12-08: Australia's first build, and a fix for every region

Australia (`au`) on a key of 552 cases (`app/corpus/search/au.jsonl`): 300 G-NAF addresses from
the two postcodes held out of its index (7250, Launceston, and 2671, West Wyalong), written
three ways, 200 places from GeoNames (90 towns, 110 villages) and 52 postcodes. Scored against
the local build of 2026-12-08.

| Local build of 2026-12-08 | Australia, first result right |
|---|---|
| Address in full, "6 Bayne Place, Prospect Vale 7250, Australia" (100) | 87% |
| A letter's "51 Newlands Street, Trevallyn" (95) | 83% |
| Typed "8 currawong place riverside" (105) | 83% |
| Towns, bare (90) | 98% |
| Villages, bare (110) | 98% |
| Postcodes (52) | 100% |
| **All (552)** | **91%** |

Floors (`app/corpus/search/thresholds.json`): 87% overall (address in full 80%, a letter's 78%,
typed 78%, towns 94%, villages 94%, postcodes 98%).

**The address scores are over what OpenStreetMap has in the two held-out postcodes.** Elsewhere
the index has G-NAF's 10,522,388 points; in 7250 and 2671 only OpenStreetMap's addresses are in
it. So these figures say how well an address is found where only OpenStreetMap has it, not
where G-NAF is indexed, which this key can't measure. A miss is typically the street found
without the number ("Wargin Road: no number 305 on our map"). The postcode cases are the
build's own postcodes (the middle of each one's G-NAF addresses), so they test the search, not
the points.

**A fix this build found, applied to every region.** A city mapped in OpenStreetMap both as a
point and as its whole outline kept the outline's middle: Greater Sydney's is 40 km west of the
centre and carried the larger population, so "Sydney" went there. The point now wins
(`_PlaceHandler` in `pipeline/hah/geocode.py`).

Not scored: addresses where G-NAF is indexed, unit and flat numbers ("3/12 King Street": the
index holds one point per number per street), and lot-only addresses, which are left out of the
address file.

### 2026-12-08: Finland's first build

Finland (`fi`) on a key of 260 cases (`app/corpus/search/fi.jsonl`): 200 places from GeoNames (81
towns, 119 villages) and 60 of the built postcodes. Scored against the local build of
2026-12-08.

| Local build of 2026-12-08 | Finland, first result right |
|---|---|
| Towns, bare (81) | 99% |
| Villages, bare (119) | 95% |
| Postcodes (60) | 100% |
| **All (260)** | **97%** |

Floors (`app/corpus/search/thresholds.json`): 94% overall (towns 95%, villages 91%, postcodes
98%).

**Addresses are not scored: nothing is held out.** Every address in the index comes from
OpenStreetMap, because the national register (Syke's Ryhti building addresses) needs a
converter first (`DATA-SOURCES.md`, Finland). The postcode cases are the build's own postcodes
(a point inside each Paavo postcode area), so they test the search, not the points.

The seven misses are one town and six villages: a name that other places share ("Pyhäjärvi"
gives a municipality of that name 379 km from the key's point, "Myllymäki" a station 259 km
away, "Längelmäki" a village 137 km away), a first result further off than the key allows
("Virolahti" 5 km, "Ullava" 15 km), and two with no result at all ("Broby", "Kuhmalahden
Kirkonkylä").

**Known gap: Swedish names of Finnish places.** "Helsingfors" and "Åbo" do not find Helsinki
and Turku, because only `name`, `name:en` and a few other name tags are indexed. The scorecard
does not measure it.

Not scored: addresses, Swedish names of places and streets, and Åland's places (GeoNames files
them under `AX`, not `FI`, so none is in the key).

### 2026-12-08: Sweden's, Iceland's and Luxembourg's first builds

Sweden (`se`) on a key of 260 cases (`app/corpus/search/se.jsonl`): 200 places from GeoNames (87
towns, 113 villages) and 60 of the built postcodes. Iceland (`isl`) on 359 cases
(`app/corpus/search/isl.jsonl`): 300 addresses from the two municipalities held out of its index
(Akranes and Dalabyggð), written three ways, 50 GeoNames places and its 9 postcode cases.
Luxembourg (`lu`) on 420 cases (`app/corpus/search/lu.jsonl`): 300 addresses from its two
held-out communes (Ettelbruck and Wincrange), written three ways, 60 GeoNames places and 60
postcodes. Scored against the local builds of 2026-12-08.

| Local builds of 2026-12-08 | Sweden, first result right | Iceland, first result right | Luxembourg, first result right |
|---|---|---|---|
| Address in full, "Kalmansvöllum 5, 300 Akranes, Iceland" (none; 97; 100) | not scored | 75% | 87% |
| A letter's "31 Rue de Warken, Ettelbruck" (none; 101; 95) | not scored | 78% | 94% |
| Typed "espigrund 4 akranes" (none; 102; 105) | not scored | 79% | 92% |
| Towns, bare (87; 10; 7) | 100% | 100% | 100% |
| Villages, bare (113; 40; 53) | 93% | 100% | 100% |
| Postcodes (60; 9; 60) | 100% | 100% | 100% |
| **All (260; 359; 420)** | **97%** | **81%** | **94%** |

Floors (`app/corpus/search/thresholds.json`): Sweden 94% overall (towns 96%, villages 90%,
postcodes 98%); Iceland 77% (address in full 70%, a letter's 73%, typed 74%, towns 90%, villages
95%, postcodes 98%); Luxembourg 90% (address in full 83%, a letter's 90%, typed 88%, villages
95%, postcodes 98%; no floor for its 7 towns).

**Sweden's addresses are not scored: no independent address key exists.** The national register
(Lantmäteriet's Belägenhetsadress) needs an account and a legal review, so every address in the
index comes from OpenStreetMap alone and there is nothing outside it to hold out. OpenStreetMap
has a house number for about 27% of Sweden's addresses (the total is an estimate), so most
street-and-number searches can at best find the street. The postcode cases are the build's own
postcodes, so they test the search, not the points: GeoNames puts a code at its town's point
(18,887 codes at 1,613 points).

**Iceland's address scores are over what OpenStreetMap has in the two held-out municipalities.**
Elsewhere the index has the register's addresses in both case forms of the street ("Laugavegur
26" and "Laugavegi 26"); in Akranes and Dalabyggð only OpenStreetMap's addresses are in it, and
OpenStreetMap's streets have the nominative alone. The key writes its addresses from the
register's rows, the dative ones among them ("Kalmansvöllum 5"). So these figures say how well
an address is found where only OpenStreetMap has it, not where the register is indexed, which
this key can't measure. 267 of the 300 addresses are in Akranes and 33 in Búðardalur
(Dalabyggð). The 9 postcode cases are the build's own postcodes.

**Luxembourg's address scores are likewise over OpenStreetMap's addresses** in Ettelbruck and
Wincrange (OpenStreetMap has about 96% as many house numbers as the register countrywide).
Wincrange's streets are Luxembourgish ("Duärrefstrooss", "Am Dueref"), which the `fr` language
entry does not recognise as streets. The postcode cases are the build's own postcodes, 53 as
the four digits and 7 with the country's letter ("L3512"), so they test the search, not the
points.

Not scored: Icelandic addresses where the register is indexed, and places with a name and no
number in Iceland (24,278 register rows left out of the address file).

### 2026-12-08: Czechia's first build

Czechia (`cz`) on a key of 559 cases (`app/corpus/search/cz.jsonl`): 300 addresses from the two
municipalities held out of its index (Písek, 258, and Kunžak, 42), written three ways, 200
places from GeoNames (103 towns, 97 villages) and 59 of the built postcodes. Scored against the
local build of 2026-12-08.

| Local build of 2026-12-08 | Czechia, first result right |
|---|---|
| Address in full, "V Oudolí 2684, 397 01 Písek, Czechia" (98) | 95% |
| A letter's "Novodvorská 154, Písek" (101) | 92% |
| Typed "dobrovského 26 písek" (101) | 96% |
| Towns, bare (103) | 100% |
| Villages, bare (97) | 96% |
| Postcodes (59) | 100% |
| **All (559)** | **96%** |

Floors (`app/corpus/search/thresholds.json`): 93% overall (address in full 91%, a letter's 88%,
typed 92%, towns 96%, villages 92%, postcodes 98%).

**The address scores are over what the index holds without the register** in Písek and Kunžak:
elsewhere it has RÚIAN's address points; there it has only what OpenStreetMap holds. A case is
right when the first result is within 0.3 km of the register's point. How many of the two
municipalities' 5,248 register addresses OpenStreetMap has was not counted, so these figures
say how well an address is found where the register is not indexed, not where it is. The key
writes its addresses as the register does, so it has a few streets the register abbreviates
("Alšovo nám. 7, Písek", 9 cases) and one that starts with a date ("17. listopadu 1702, Písek"),
neither of which the `cs` language entry has a rule for. The postcode cases are the build's own
postcodes, so they test the search, not the points.

Not scored: the full Czech form of a number ("Vinohradská 1896/46": no case has one),
addresses where the register is indexed, and the 406,765 cottage addresses with a registration
number, which are not in the address file.

### 2026-12-08: the other US states' first builds

Each state scaffolded by `scripts/make_us_state.py` is scored on its own corpus before it is
published (`app/corpus/search/README.md`): 600 addresses from the two counties (or ZIP codes) its
module holds out of the index, so the address columns say what search does **where there is no
address register**, from OpenStreetMap and the Census ranges alone; 40 ZIP codes; places from the
Census gazetteer. Share of queries whose first result is right (street-only cases and bare names
are judged on the first five). Floors in `thresholds.json` are two points under these.

<!-- states-scores:start (regenerated as states are published) -->
| State | Queries | All | Google's shape | With town | Typed | Street only (first five) | ZIP | Town | Town, bare | Community | Community, bare |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Alabama | 880 | **84%** | 80% | 80% | 75% | 79% | 100% | 94% | 96% | 92% | 100% |
| Alaska | 880 | **77%** | 77% | 75% | 73% | 83% | 100% | 76% | 89% | 52% | 65% |
| Arizona | 880 | **82%** | 79% | 78% | 78% | 81% | 100% | 80% | 88% | 88% | 98% |
| Arkansas | 880 | **85%** | 85% | 75% | 81% | 83% | 100% | 90% | 99% | 85% | 100% |
| Colorado | 880 | **66%** | 56% | 56% | 53% | 51% | 100% | 92% | 99% | 80% | 92% |
| Connecticut | 758 | **92%** | 96% | 95% | 91% | 90% | 100% | 84% | 100% | 75% | 85% |
| Delaware | 796 | **89%** | 86% | 86% | 82% | 93% | 100% | 93% | 96% | 81% | 90% |
| District of Columbia | 642 | **93%** | 95% | 94% | 82% | 97% | 100% | 100% | 100% | – | – |
| Florida | 880 | **88%** | 89% | 84% | 91% | 89% | 100% | 85% | 94% | 75% | 85% |
| Georgia | 880 | **80%** | 76% | 70% | 77% | 70% | 100% | 94% | 99% | 88% | 95% |
| Hawaii | 720 | **87%** | 90% | 80% | 83% | 93% | 100% | – | – | 80% | 88% |
| Idaho | 872 | **77%** | 72% | 67% | 61% | 69% | 100% | 96% | 100% | 94% | 100% |
| Illinois | 880 | **89%** | 94% | 87% | 90% | 76% | 100% | 90% | 98% | 90% | 100% |
| Indiana | 880 | **77%** | 73% | 65% | 74% | 60% | 100% | 96% | 99% | 82% | 98% |
| Iowa | 880 | **82%** | 82% | 80% | 80% | 60% | 100% | 96% | 100% | 92% | 98% |
| Kansas | 880 | **84%** | 81% | 79% | 85% | 69% | 100% | 90% | 100% | 88% | 95% |
| Kentucky | 880 | **86%** | 85% | 81% | 89% | 70% | 100% | 99% | 100% | 88% | 100% |
| Louisiana | 880 | **82%** | 81% | 70% | 78% | 77% | 100% | 99% | 100% | 65% | 88% |
| Maine | 766 | **92%** | 96% | 91% | 89% | 92% | 100% | 74% | 83% | 90% | 95% |
| Maryland | 880 | **90%** | 87% | 81% | 84% | 92% | 100% | 98% | 100% | 90% | 100% |
| Massachusetts | 836 | **94%** | 98% | 97% | 91% | 86% | 100% | 95% | 100% | 90% | 98% |
| Michigan | 880 | **71%** | 77% | 66% | 42% | 50% | 100% | 98% | 100% | 85% | 95% |
| Minnesota | 880 | **76%** | 74% | 70% | 69% | 65% | 100% | 92% | 98% | 75% | 85% |
| Mississippi | 880 | **81%** | 73% | 73% | 73% | 73% | 100% | 96% | 100% | 90% | 100% |
| Missouri | 880 | **86%** | 91% | 85% | 84% | 75% | 100% | 92% | 98% | 80% | 82% |
| Montana | 880 | **74%** | – | – | – | 63% | 100% | 98% | 100% | 85% | 95% |
| Nebraska | 880 | **89%** | 85% | 80% | 86% | 93% | 100% | 94% | 100% | 85% | 98% |
| Nevada | 756 | **67%** | 61% | 59% | 58% | 68% | 100% | 61% | 89% | 75% | 92% |
| New Hampshire | 746 | **71%** | – | – | – | 65% | 100% | 85% | 85% | 90% | 92% |
| New Jersey | 860 | **82%** | 83% | 78% | 78% | 67% | 100% | 93% | 96% | 90% | 100% |
| New Mexico | 880 | **54%** | 37% | 35% | 35% | 42% | 100% | 85% | 96% | 72% | 88% |
| North Dakota | 880 | **74%** | 70% | 65% | 75% | 43% | 100% | 96% | 99% | 98% | 98% |
| Ohio | 880 | **61%** | 51% | 47% | 44% | 39% | 100% | 96% | 100% | 80% | 98% |
| Oklahoma | 880 | **83%** | 81% | 73% | 75% | 82% | 100% | 95% | 99% | 78% | 90% |
| Oregon | 880 | **79%** | 74% | 73% | 68% | 67% | 100% | 99% | 100% | 82% | 90% |
| Pennsylvania | 830 | **72%** | 69% | 69% | 67% | 48% | 100% | 96% | 98% | 78% | 95% |
| Rhode Island | 710 | **84%** | 85% | 72% | 85% | 89% | 100% | 100% | 100% | 85% | 89% |
| South Dakota | 880 | **89%** | 85% | 87% | 85% | 81% | 100% | 99% | 100% | 98% | 98% |
| Tennessee | 880 | **84%** | 81% | 78% | 79% | 77% | 100% | 94% | 99% | 85% | 92% |
| Utah | 880 | **78%** | 81% | 80% | 81% | 42% | 100% | 91% | 98% | 70% | 95% |
| Vermont | 800 | **96%** | 95% | 93% | 95% | 99% | 100% | 98% | 100% | 92% | 92% |
| Virginia | 682 | **88%** | 87% | 83% | 83% | 81% | 100% | 91% | 95% | 92% | 95% |
| Washington | 880 | **84%** | 82% | 79% | 75% | 79% | 100% | 96% | 99% | 80% | 92% |
| West Virginia | 880 | **69%** | 58% | 54% | 59% | 53% | 100% | 95% | 99% | 98% | 100% |
| Wisconsin | 880 | **67%** | 52% | 65% | 57% | 39% | 100% | 94% | 98% | 90% | 95% |
| Wyoming | 880 | **90%** | 87% | 88% | 84% | 91% | 100% | 96% | 99% | 88% | 95% |
<!-- states-scores:end -->

What the numbers say. States whose addresses are well mapped in OpenStreetMap (Vermont, whose
E911 points were imported there; Connecticut) score in the nineties even in their held-out
counties. States where the held-out counties are rural and OpenStreetMap has few house numbers
(Colorado's Park and Yuma, Pennsylvania's Wyoming) fall to the sixties and seventies, as Texas did:
the Census range puts the number within half a mile but not within the 0.3 km an address case
allows, or the street is one of many of its name in a big state. Inside the counties whose points
are in the index the reference sets score far higher; they are not answer keys.

Found while measuring, and fixed for every state: a town over the state line typed with its state
("Valdosta, GA" from Florida, "Cheyenne, WY" from Colorado) found nothing, because Georgia's and
Wyoming's extracts don't hold their own boundary whole (`DATA-SOURCES.md`, "Geofabrik state
extracts"). Alabama's first build reused a merged extract left by an earlier failed attempt from before that
fix: `hah validate` now checks that every state a region is built from is among its admin areas
(`check_neighbours`). Known and not fixed: "Kansas City, KS" from Missouri finds
Kansas City University first (the state's name is inside the town's); a university whose name is on several sites can list a satellite
first ("University of Vermont" finds its Newport site before the campus), so those named cases are
judged on the first five.

Wisconsin's rural addresses use grid numbers ("W2420 Fox Coulee Road", "N56W12345 Silver Spring
Drive") and the address search read none of them as a house number: 242 of its 600 address cases
came back empty. `HOUSE_NUMBER` in `geocode.ts` now takes a compass letter and three or more
digits (so never a London postcode district); Wisconsin went from 61% to 67% first right, with
the street found where the number isn't mapped. The live corpora of Great Britain, the
Netherlands, Texas, New York and South Carolina scored the same with the change (87, 96, 72, 92,
90). New Mexico is the lowest (54%): its held-out counties, Mora and Rio Arriba, are county roads
with no house numbers in OpenStreetMap or the Census ranges.

Not measured: driving (no US reference isochrones), and public transport against TravelTime
(December's 100 hits were spent on 2026-12-06; `traveltime` is refused by the guard until January).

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

## Walkability vs Walk Score

The walkability score (method in `docs/DATA.md`) is checked against real Walk Scores: 13,414
Austin, TX streets with Walk, Bike and Transit Scores, collected in 2022 for the
walkable-streets-polyline project (`~/Projects/beveradb/walkable-streets-polyline/data/`,
one geocoded point per street). `pipeline/scripts/calibrate_walkability.py` clips a Geofabrik
Texas extract to the streets' area, scores it with the pipeline's own code, and samples our
100 m grid at each street's point.

```bash
cd pipeline
uv run python scripts/calibrate_walkability.py \
  --pbf ~/Projects/beveradb/hah-data-cache/us/texas-latest.osm.pbf \
  --csv ~/Projects/beveradb/walkable-streets-polyline/data/batch-geocoder-output-filtered-formatted-with-walkscore.csv
```

Results (2026-11-29, OSM Texas extract of that day; 13,322 of the 13,414 streets sampled,
the rest fall in cells with no walk-graph node within ~150 m):

| Measure | Ours vs Walk Score |
|---|---|
| Pearson correlation | 0.91 |
| Spearman (rank) correlation | 0.91 |
| Mean absolute difference | 7.6 points |
| Median absolute difference | 5.6 points |
| Same named band (0–24, 25–49, 50–69, 70–89, 90–100) | 73% |
| Of streets we score ≥ 70, Walk Score also ≥ 70 (precision) | 69% |
| Of streets Walk Score scores ≥ 70, we also do (recall) | 72% |

A quantile-mapping calibration curve fitted on these points comes out almost exactly the
identity (our 72 ≈ their 70, our 92 ≈ their 90) and doesn't improve agreement (MAE 7.5,
same band 73%), so the published score is uncalibrated (`CALIB_*` in `score.py` is the
identity). Differences are what you'd expect: Walk Score's POI data is commercial
(Google/Localeze-style listings) while ours is OSM, and its scores are per address while ours
are per 100 m cell.

Caveats: one city, in the US, and Walk Score itself is a model. OSM's coverage of shops and
amenities differs between places, so agreement in GB may differ from Austin's; it hasn't been
measured (Walk Score's GB coverage isn't something we have data for). Spot-check GB towns you
know when changing the method.

## Place search: Canada (`ca`, 2026-12-09)

660 cases (`app/corpus/search/ca.jsonl`) on the cloud build of 2026-12-09: National Address
Register addresses from the four held-out municipalities, written three ways; GeoNames towns and
villages across the country (the territories too); and built postal codes. Floors in
`thresholds.json` are a few points under these. Named searches (`search.data.test.ts`, `ca`):
16 of 16.

| Kind | Cases | First result right |
|---|---|---|
| Address in full | 97 | 99% |
| Address, town only | 100 | 99% |
| Address as typed | 103 | 96% |
| Town | 182 | 97% |
| Village | 118 | 90% |
| Postal code | 60 | 100% |
| **All** | **660** | **96%** |

Ontario alone (`ca-on`) was 91% on its own 530 cases.

## Ontario (unmeasured)

Built 2026-12-08. **Driving and public transport are unmeasured.** There are no reference
isochrones: the TravelTime key's month is spent (100 hits a month), so nothing was captured, and
the Great Britain and Netherlands figures above say nothing about this region.

- Ontario (`ca-on`) uses the `ca` road profile (`pipeline/hah/roads/profiles.py`): km/h defaults
  of 100 on motorways, 80 on open roads and 50 in town, and the implied limits `ca:urban` (50),
  `ca:rural` (80), `ca:motorway` (100) and the same per province (`ca-on:urban`, `ca-on:rural`).
  How many Ontario roads carry a limit or one of these tags was not counted. No tuning file.
- The timetable areas (43 feeds, 393,688 connections for Tuesday 2026-12-15, each feed read on
  its own clock) have no reference to compare with, and no count of the feeds against the build
  was made. Rail is 546 connections in the window (GO Transit 441, UP Express 61, VIA Rail 44):
  put down to the morning window, not checked against the feeds' trips. Burlington and Guelph
  have no bus timetables in this build, and Peterborough, Brantford, Woodstock and Cobourg have
  no catalogued feed, so public transport areas there are short or empty.
- The coach mode is off: the 48 coach connections count only under any public transport.
- Journeys across the border are not served: only Ontario's roads are built, so Gatineau's
  buses are reachable only from stops on the Ontario side, and no US feed is in the build.
- Walking and cycling use the same speeds as GB.

Capture TravelTime references through the backend when the month turns (ask Andrew first) and
record a baseline here before tuning anything.

## Place search: Ontario's first build (2026-12-08)

Ontario (`ca-on`) on a key of 530 cases (`app/corpus/search/ca-on.jsonl`): 300 National Address
Register addresses from the two municipalities held out of its index (Peterborough, 265, and
Chatsworth, 35), written three ways, 170 places from GeoNames (57 towns, 113 villages) and 60
postal codes. Scored against the local build of 2026-12-08.

| Local build of 2026-12-08 | Ontario, first result right |
|---|---|
| Address in full, "55 Murray Street, Peterborough K9H 2S4, Ontario" (97) | 92% |
| A letter's "678 Ludgate Street, Peterborough" (101) | 90% |
| Typed "497 bellevue street peterborough" (102) | 86% |
| Towns, bare (57) | 96% |
| Villages, bare (113) | 89% |
| Postal codes (60) | 100% |
| **All (530)** | **91%** |

Floors (`app/corpus/search/thresholds.json`): 86% overall (address in full 87%, a letter's 85%,
typed 81%, towns 90%, villages 84%, postal codes 98%).

**The address scores are over what the index holds without the register** in Peterborough and
Chatsworth: elsewhere it has the register's 4,135,155 points; there it has only what
OpenStreetMap holds. A case is right when the first result is within 0.3 km of the register's
point. So these figures say how well an address is found where the register is not indexed, not
where it is, which this key can't measure. How many of the two municipalities' 29,692 register
points OpenStreetMap has was not counted, and the misses were not broken down by cause.

Not scored: addresses where the register is indexed; Canada Post's abbreviations that the
search's list lacks (`crt`, `terr`, `pky`, `conc`, `sdrd`, `hts`, `gt`, `trl`); French street
names in eastern and northern Ontario ("Rue Principale Est": the region has no `language`
entry); and the first half of a postal code on its own ("M5V"). The postal code cases are the
build's own postal codes, so they test the search, not the points.
