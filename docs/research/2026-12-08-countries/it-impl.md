# Italy (`it`): implementation report

2026-12-10/11. Branch `feat/sess-20261210-add-it`, worktree `home-area-helper-it`. Built only in
the cloud (`hah cloud`, step by step on large builders). The research this follows: `it.md`
beside this file.

## What was built

- `pipeline/hah/zones/it.py`: our own index of economic hardship from ISTAT's 2021 census sections
  (schooling, degrees, employment, each indirectly standardised for age), on 33,946 areas merged
  from the sections; MEF's income per commune as its own indicator.
- `pipeline/hah/regions/it.py`: one `Country`; ANNCSU's addresses converted on the builder
  (`make_addresses`: Italian title case, accents put back, red numbers); postcodes from
  OpenStreetMap's addresses then GeoNames; the timetables (`feeds()`); Subito and Idealista homes.
- `pipeline/hah/sources.py`: `Source.headers` (BusOne asks clients to identify themselves).
- `pipeline/hah/zones/index.py`: `geojson_features` takes a GDAL path as a string
  (`/vsizip//abs/x.zip/SHP/a.shp`).
- `pipeline/tests/test_it.py` (no network), road profile `it` and its implied limits,
  `known_places.json`, `make_search_corpus.py` and `make_overview_map.py` lines,
  `plausible_accepted.json` (Naples), `scripts/it_osm_address_coverage.py` (which communes OSM
  numbers well) and `scripts/it_validate_index.py` (our index against IDISE and MEF).
- Language `it`: `tidyItalian` in `app/src/geocode.ts` (short forms, "n."/"civico"/"snc", "Via
  Roma, 12", red numbers, stair and flat, the province's letters), the kinds of street
  (`LANGUAGE_GENERIC["it"]`), articles that start place names (`LANGUAGE_NAME_STOP["it"]`).
- Listings: `adapters/subito.py` with fixtures and tests; region `it` (EUR); probe; filters;
  README. Engine: `idealistaUrl` in `portals.ts`. App: `/it`, `_redirects`, `Europe/Rome` (and San
  Marino, the Vatican) in `ZONE_REGIONS`, the Rome example, Subito's photos in the CSP, named
  searches, corpus and floors. The flag existed.

## Decisions (for Andrew to check)

1. **Measure: our own index**, as the research proposed (no national small-area index; IDISE is
   per commune-scaled and covers 161 communes). Three measures over two domains (schooling and
   degrees, employment). **Age standardisation** with Eurostat's national rates by age (LFS 2021),
   tied to the census's totals: the census sections can't give the rates themselves (three
   attempts at estimating them from the data gave nonsense: see `zones/it.py`). The 75+ rates
   (0.80 low schooling, 0.05 degree) are the session's estimate (the survey stops at 74).
2. **Areas: sections merged to at least 1,500 people** in Hilbert order within each
   sub-communal area; whole communes under 3,000. 33,946 areas, named by commune (and municipio
   where there is one). The method is simple and deterministic; areas can be odd shapes.
3. **Income per commune as its own indicator**, not in the index (it would flatten each commune);
   the 41 cities' postcode incomes are not used (no postcode boundaries).
4. **Hold-outs: Verona and Bergamo** (97% and 93% of their numbers in OSM; Trento, first chosen,
   40%).
5. **Timetables on Thursday 2026-12-10**, before the timetable change: Trenitalia's file for the
   new timetable is provisional (2,180 trips on 15 December against 8,472 on 10 December).
   **Rebuild in January**, when BusOne's file is final and Palermo's has been renewed.
6. **BusOne:** its terms allow individuals and non-profits; the build declares
   `X-BusOne-Use: personal` with `homearea.info` as the client. Check that this fits.
7. **Naples accepted in `hah plausible`:** transit 0.9× walking from the test's spot (the densest
   bus stops, on the hill of Capodimonte, 1.6 km from the metro). ANM's buses are timetabled
   seldom and slowly. Two warnings accepted with that reason.
8. **Homes:** Subito's search pages (robots.txt forbids automated access; standing yes, strict
   limits, first page only); its JSON API (robots `Disallow: /`) not used. Idealista's drawn-area
   links verified through Firecrawl; Immobiliare's `vrt` link unverified (DataDome).

## Numbers

- Runs: zones `20261211-022906-6857`, roads `20261210-224812-d90f`, geocode `20261211-003007-5d16`,
  walkability `20261211-014733-80a3`, basemap `20261211-031402-c0c0`; **published** by run
  `20261211-033405-59e2` (transit, manifest, `hah validate`: 26 checks, 0 failed; corpus;
  `hah plausible`: 0 blocking, Naples' two warnings accepted) as **`it/2026-12-11`**.
- Zones: 33,946 areas (from 756,376 sections; 503,909 populated). Validation: Spearman median 0.64
  against IDISE in the 62 communes that join (Rome 0.61, Milan 0.72, Naples 0.87, Palermo 0.92;
  3 below 0); 0.73 against MEF's income per commune (7,890).
- Addresses: 20,440,757 ANNCSU points (of 27.4 million rows; numbered, with coordinates), 74,781
  held out; 4,849 postcodes; 200,898 place names.
- Transit, Thursday 2026-12-10, 07:00-09:00: 980,949 connections (bus 919,447, tram 24,066, metro
  17,440, rail 17,300, ferry 1,644, coach 229); 150,970 stops. At zero: Valle d'Aosta's buses.
  `hah plausible` (km²): Rome walk 30 13.5, transit 30 70.8; Milan 14.6 / 80.0; Turin 13.5 / 37.8;
  Palermo 12.2 / 22.0; Naples 9.6 / 8.9 (accepted).
- Search corpus: 660 cases, **96% first right** on the build and live (addresses 95-98% by form,
  towns 99%, villages 90%, postcodes 100%); named searches pass against live data.
- Subito probe: see `listings/README.md` and `DATA-SOURCES.md`, "Italy".

## Gotchas

- `--cache transit/feeds_v2.csv` (a file) makes a directory of that name on the builder, and the
  transit step then fails (`IsADirectoryError`): name folders only.
- The basemap's tiles are links into the cache (`/cache/basemap/…`): a `--from` run whose
  `--cache` leaves out `basemap` restores dangling links, and `hah validate` fails on the basemap.
- `--from` a transit run built for another day leaves its extra tiles behind ("405 tiles on disk,
  the build wrote 402"): delete `out/it/transit` first, or leave that run out of the chain. A run
  that was itself started `--from` such a run carries the old tiles on (the zones rerun did here):
  the publishing run deletes `out/it/transit` and builds it again.
- ISTAT's region zips hold a `TAB/` folder beside `SHP/`: GDAL can't open the zip as a whole;
  open the shapefile inside it (`/vsizip//abs/R01_21.zip/SHP/R01_21_WGS84.shp`).
- ANNCSU's national file answers HEAD with 403; GET works.
- The geocode step took 36 minutes (20.4 million addresses); the zones step 7 minutes.
- EAV's file holds current trains but buses that ended on 2025-10-31; the Mobility Database's EAV
  entry is a test file (321 connections). CTM Cagliari and Valle d'Aosta's buses start after
  2026-12-10 (read on the nearest same weekday).

## Left undone

- January: transit on a day in the new timetable year; Trenitalia's final file.
- Immobiliare.it links (`vrt`) need one check by hand in a normal browser.
- Catania's metro and Circumetnea (its file ended in February 2025); Sicily's regional buses
  beyond CO.S.MO.
