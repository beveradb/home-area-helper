# Phase: public transport (stage 2 of the original plan)

**Status (2026-12-06): built** for GB, NL and the first US states; as of 2026-12-13 every one of the 80 regions has timetables except Northern Ireland. What was
built differs from the plan below: a reverse **Connection Scan** (`engine/src/transit.ts`) rather
than RAPTOR or minotor, one arrival time (09:00, waiting counted) rather than a range, tiles in two
layers (`local`, `fast`) by departure stop, and walking at each end as the crow flies (1.3×). How it
works: ARCHITECTURE.md "Public transport"; files: DATA.md "transit/"; accuracy: ACCURACY.md; the
playbook for a new region: ADDING-A-REGION.md §6; sources: DATA-SOURCES.md "Transit feeds".

Next:
- GB rail from Network Rail's own OGL timetable (Rail Data Marketplace account approved 2026-12-07;
  credentials `RAILDATA_UK_*` in `.envrc`, with a 2FA secret): a login from the pipeline, then CIF to GTFS.
- GB and US references from TravelTime, through the listings service's guard (10 a day).
- From CodeRabbit's review (2026-12-07), not done: prohibited transfers (`transfers.txt`
  `transfer_type` 3); a feed in a time zone behind the region's whose previous service day runs
  into the morning (e.g. 28:30 Pacific); feeds the Mobility Database files under another country
  that cross into a US state.
- Walking at either end on the walk graph rather than as the crow flies; a range of arrival times.

The original plan follows.

Design: `docs/superpowers/specs/2026-11-28-static-rebuild-design.md` §7.4, plan Task 14.

## Goal

Arrive-by public-transport travel-time areas, computed in the browser like the road modes,
from GB timetables published to R2.

## Data sources

| What | Source | Notes |
|---|---|---|
| Bus, coach, tram, ferry (all of GB) | BODS GTFS, `https://data.bus-data.dft.gov.uk/timetable/download/gtfs-file/{all\|scotland\|wales\|london\|…}/` | ~2.2 GB zipped for all of GB, rebuilt daily, calendars run ~16 months ahead. `shapes.txt` is huge; drop it. Coach is route_type 200 inside the regional files. Licence: OGL (re-check the GTFS terms). |
| National Rail | Network Rail SCHEDULE / NRE timetable via **Rail Data Marketplace**, converted with UK2GTFS (R) or similar | **Andrew agreed to register a free account when sent exact steps.** Check the licence allows publishing derived timetables. Fallback: Interline's "UK National Rail" GTFS on Transitland, if its licence allows. |
| Underground, DLR, Overground, Elizabeth line; Glasgow Subway; possibly Tyne & Wear Metro | TfL open data (journey planner TransXChange), operators' open data | Check which BODS already includes. "Train" in the UI means all rail-based modes. |

## Approach

1. **Spike first** (decides minotor vs in-house):
   - Filter BODS to one representative weekday (a Tuesday in a normal week) and the window
     06:30–09:00.
   - Build shards for a dense area (London) and a sparse one (Peterborough). Measure bytes
     transferred and query time in the browser.
   - **minotor** (MIT, RAPTOR, browser-first, built-in isochrones): check it can do *arrive-by*
     isochrones. If not, write a small in-house reverse RAPTOR over our own binary format.
2. **Pipeline step** `build_transit`:
   - Merge feeds, filter to the service day and window, map route types to modes.
   - Precompute stop-to-stop transfer walks (≤ 400 m).
   - Shard by geography (shards overlap so trips stay whole).
   - Write `transit/…` plus manifest entries.
3. **Engine:** `transitSurface()`:
   - Egress walk from the target to stops (walk graph, ≤ 15 min).
   - Reverse RAPTOR for each arrival time every 5 min across 08:30–09:00; keep the best.
   - Access walk from stops to grid cells. It plugs into `query.ts` exactly like a road mode.
4. **Accuracy:** capture a fresh TravelTime reference set (arrive-by 09:00 on the same service
   date, ~25 origins × bus/train/any × 30/45/60 min; the TravelTime key in
   `~/Projects/beveradb/home-area-helper-hf1/hah-data/.env` still worked on 2026-11-28; ~100
   calls is within its free testing tier). Gate: median IoU ≥ 0.65 per mode before enabling it.
5. Enable modes one at a time in the manifest (bus/coach first, train when rail is in).

## Watch out for

- Download budget: a 60 min "any public transport" query must stay ≤ ~25 MB.
- Rail without metro badly understates London and Glasgow.
- Timetables age: the monthly data refresh must pick a service date in the future.
- Holidays: the pipeline must not choose a bank-holiday week.
