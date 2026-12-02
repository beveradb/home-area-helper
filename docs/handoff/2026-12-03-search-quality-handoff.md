# Handoff: search quality, next steps (written 2026-12-02)

The 2026-12-02 testing session (`docs/sessions/2026-Q4/2026-12-02-real-world-testing.md`) built
the means to measure place search against the real world, and fixed most of what was cheap. This
lists what's left, in order of value to a house-hunter, with the evidence for each. Read
`docs/TESTING.md` first: every change here should be judged by the corpus and the adversarial
backlog, for both regions, before and after.

## Where things stand

- First result right, scored corpus: **GB 82%** (on the 2.5.1 build), **SC 83%** (live). Floors
  in `app/corpus/search/thresholds.json`.
- Adversarial backlog: `docs/handoff/2026-12-02-search-failures/{gb,us-sc}.jsonl`. 309 real
  queries that failed on 2026-12-02 (each with source, answer and diagnosis); 51 pass now. Some GB
  reference coordinates were entered from memory: check one before trusting a "fail".
- **GB live data is the 2.5.0 build** until the 2.5.1 build is published. Until then the nightly
  live checks will fail on the GB corpus floors (live GB scores about 64%) and alert. Publishing
  it (`hah publish gb --version 2026-12-02d` from the main clone, on home Wi-Fi) clears that.

## Data (pipeline changes, then a rebuild of both regions)

1. **County, district and state in each place's context.** The biggest gap Photon showed: "Wick,
   South Gloucestershire" gives Wick in Caithness; "Georgetown, SC" gives Georgetown, Georgia
   (the SC region reaches 30 miles over the state line). Add admin_level 6/8 boundary names (and
   the US state) to gazetteer and find rows, then match a town part against them. Expect about
   +25 points on "Place, County" hamlets and suburbs, and SC places first in SC.
2. **Small places and neighbourhoods**: `place=locality`, `place=isolated_dwelling`, named
   `landuse=residential` (housing estates; US subdivisions), Columbia districts (the Vista,
   Rosewood). Coltstone, America Moor, Sun City Hilton Head.
3. **Apartment complexes** (2 of 20 real names found in SC): `building=apartments` and
   `landuse=residential` names. People house-hunting type these.
4. **Other names**: `name:cy`, `name:gd`, `old_name`, `official_name`, `short_name` (Caerdydd,
   Abertawe, Millennium Stadium, QEUH, GOSH). Welsh street words (Heol, Ffordd, Stryd) as street types.
5. **Prominence** to break ties (Big Ben, White Rose Centre Leeds before Rhyl, Selfridges on
   Oxford Street): Wikidata/Wikipedia tags on the OSM object are a cheap signal.
6. **US address points**: the SC statewide NG911 file has 3.1M points against OSM's 858k and is
   now in `hah-data-cache/corpus/`. Its terms forbid commercial solicitation only; using it in the
   index (not just as an answer key) needs Andrew's yes, and then the corpus would need another
   answer key (a county's points, held out).

`hah validate` will flag any count that drops; check the corpus against the local build
(`hah serve`) before publishing.

## App (no data change)

1. **Typo tolerance for streets and named things** (places are done): "Collage St, Columbia",
   "King Stret Charleston", "Picadilly Circus". The shard key is the first three letters (split
   further for big ones), so look in sibling shards when a word's key doesn't exist.
2. **Listing links**: a Zillow, Redfin or Realtor.com URL carries the address in its path. People
   on this site will paste these.
3. **Kind words**: "uni", "tube", "metro", "DLR", "stn", "services", "AFB", "Ft", airport codes;
   "Mt Pleasant" in the gazetteer lookup (STREET_WORDS isn't applied there).
4. **More shapes of place**: OS grid references (TQ 30270 79641), motorway junctions (M62 J26),
   Waze/HERE links, decimal commas, `[lat, lng]`, "Latitude: … Longitude: …", a minus sign
   forgotten on US longitudes, postcode sectors ("LS6 1"), "W1"/"EC1" districts, "SC 29201".
5. **State names are South Carolina's only** (`TAIL`, `COUNTRY_PART`, `GENERIC_STREET` in
   geocode.ts): before a second US state, drive the state's name and abbreviation from the
   manifest ("Charlotte NC 28202" would keep "nc" as a word). From the 2026-12-02 code review.
6. **Abbreviations expand mid-word while typing** ("1620 Gr" becomes "grove"): for the last word,
   try both the raw word and its expansion. Also from the review: cap the shards one search may
   fetch (up to 18 now in the worst case) and cancel superseded searches' fetches.
7. **Several places after a street** ("1 Bishops Road, Whitchurch, Cardiff"): try each comma part
   as the town, not all of them joined.

## Other testing still to do (from the 2026-12-02 handoff)

- Keyboard-only and screen-reader passes of the main journey (VoiceOver and NVDA).
- The listings service's limits and human check, against a test instance (never production).
- The one slow run: a two-place GB search once took 66 s to its first answer (2 s every time
  since). The nightly journeys log time to answer for every persona: watch for a repeat, which
  would point at cold Cloudflare edge caches.
