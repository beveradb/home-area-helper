# Implementation brief: add one country to homearea.info's pipeline

Repo worktree (work ONLY here): the repo
(branch feat/sess-20261208-0328-add-more-countries). Several agents work in this worktree at once,
one country each, so:

- **Create only your own new files** (listed below). Do NOT edit any existing file, and do not
  run git commands that change anything (no add, commit, stash, checkout, reset). The lead
  session commits.
- Things that belong in shared files (app config, known places, the corpus table, docs) go in
  your report as exact snippets; the lead session applies them.
- Another session is building US states on this machine. Don't touch `~/Projects/beveradb/hah-data-cache/us`
  or `…/transit/us`, and never run more than one heavy command at a time yourself.

## Read first

- `docs/ADDING-A-REGION.md` (whole), `docs/DATA-SOURCES.md` lines 1347-1749.
- `pipeline/hah/regions/country.py` (the shared `Country` class: you configure one), and
  `pipeline/hah/regions/nl.py` (the hand-written example of each step it wraps).
- `pipeline/hah/zones/index.py` (`Indicator`, `deciles`, `number`, `combine`, `zone_data`,
  `geojson_features`, `index_meta`, `write_zones`), `pipeline/hah/zones/leefbaarometer.py` (a
  reader written before those helpers), `pipeline/hah/zones/canonical.py` (the indicator ids).
- `pipeline/hah/sources.py` (`Source`, `fetch`, `cache_dir`), `pipeline/hah/transit.py` (`Feed`).
- `pipeline/tests/test_country.py` and `pipeline/tests/test_nl.py` (how tests stub every source).
- Your country's research report (path given in your task): verified sources, URLs, columns.

## Files you create

1. `pipeline/hah/zones/<cc>.py`: the neighbourhood measure's reader. Functions that fetch the
   index and its boundaries (through `Source`/`fetch`, cached under `hah-data-cache/<cc>/`), turn
   them into deciles (1-10, **10 = best-off / least deprived**: flip an index whose 10 is the most
   deprived), and a `build_zones(out_dir) -> dict` that writes `zones.pmtiles` and
   `zones-meta.json` with `write_zones` + `index_meta`. Rules:
   - Map each domain to a canonical id in `zones/canonical.py` (`overall, income, employment,
     education, health, crime, access, housing, environment, safety, cohesion`). If a domain fits
     none, leave it out and say so in the report (don't edit canonical.py).
   - **Leave out any domain or ingredient that measures a protected characteristic** (race,
     ethnicity, immigration, religion, age, disability, family status, language), even where the
     official overall figure includes it; say what you did in the module docstring and report.
   - `Indicator.help`: one or two plain sentences on what it measures and who publishes it; no
     jargon ("decile", "quintile"). `featured=True` for the overall one and up to two others
     (crime and education where they exist).
   - `decile_note` like "Ranked among New Zealand's neighbourhoods (SA2 areas) on the …: 1 is the
     most deprived tenth, 10 the least."; `coverage_note` saying the measure stops at the border.
   - A paged ArcGIS service gets its own fetch function with one cache file (see
     `pipeline/hah/zones/boundaries.py`). Use `ogr2ogr` for anything GDAL reads (it is installed).
2. `pipeline/hah/regions/<cc>.py`: the sources and one `Country(...)`, then
   `REGION = COUNTRY.region` and
   `build_zones, build_roads, build_walkability, build_geocode, build_basemap, build_transit, build_manifest = COUNTRY.steps()`.
   - `osm=[geofabrik("<path>")]` (the lead session downloads extracts into `hah-data-cache/osm/`
     as `<name>-latest.osm.pbf`; `geofabrik()`'s default key matches). `profile`: one of
     `hah.roads.profiles.PROFILES` (`ie`, `au`, `nz`, `ca` exist; if yours is missing, say so in
     the report with the three general speed limits, and use the closest for now).
   - `admin_levels`, `show_level`, `home` (the country's own `name` tag at its admin level in OSM;
     check it in the extract with `osmium tags-filter` if unsure).
   - `postcode=PostcodeFormat(pattern=…, shard=…, areas=…, position=…, label=…)` and
     `postcodes=` a function yielding `(code, lon, lat)` (GeoNames through
     `geonames_postcodes` + `read_geonames_postcodes`, or better, a national file or the address
     register's own postcodes). `country_names=(…)`: what people write at the end of an address.
   - `feeds=`: a function returning the `Feed` list: `mobility_feeds(bbox, ("XX",), prefix="<cc>")`
     plus any national feed read from its publisher (then `skip=` that provider in the catalogue),
     plus `Feed("flix-<cc>", flix("<cc>"), coach=True)` if FlixBus publishes one for the country
     (check the URL responds). `holidays="XX"`, `timezone=…`, `mode_labels` where the defaults
     ("Train, Tube & tram") are wrong for the country.
   - `address_points`: if the research found a national register that is one downloadable
     delimited text file (plain, .gz, or a member of a .zip) with coordinates in degrees, use
     `AddressPoints(source=…, schema="csv", delimiter=…, member=…, title_case=…, columns={"street":
     …, "number": …, "letter": …, "city": …, "postcode": …, "lon": …, "lat": …}, hold_out={"<column>":
     frozenset({…})})` (see `csv_rows`/`parse_csv_rows` in `pipeline/hah/address_points.py` and
     `test_csv_address_register` in `tests/test_country.py`); hold out two municipalities (a town
     that isn't the most searched, and a rural one) for the search answer key and say which.
     Postcodes can then come from the register: `postcodes=lambda: register_postcodes(ADDRESS_POINTS, BBOX)`
     (`country.py`). A register in projected coordinates or several joined tables needs a
     converter script: describe what it would need in the report instead, and leave it out.
   - `language`: the code in `LANGUAGES` (`app/src/geocode.ts`: nl, de, nb, sv, da, fi, fr, es,
     it, pt) when addresses aren't written the English way; check the street endings or leading
     street words there cover the country's commonest ones and list any missing in the report.
   - `home_links=[{"name": "<Site>: homes to rent", "url": "<template>", "shape": "circle"|"box"}, …]`
     from the research's rung 4 templates that were verified (placeholders: `{lat}`, `{lon}`,
     `{km}`, `{km:1,5,10}`, `{miles}`, `{west}`, `{south}`, `{east}`, `{north}`; see `roughLink`
     in `engine/src/portals.ts`). Only templates the research verified. `portals=[]` and
     `listings=None` unless told otherwise.
   - `attribution`: OSM, Protomaps, the index (with "homearea.info ranks …; <publisher> doesn't
     endorse this site" where we transform it), boundaries, postcodes, walkability
     (`OSM_ATTRIBUTION`, `PROTOMAPS_ATTRIBUTION`, `WALKABILITY_ATTRIBUTION`, `GEONAMES_ATTRIBUTION`
     in `country.py`).
   - `basemap_max_zoom`: 13 unless the research or the lead says otherwise.
3. `pipeline/tests/test_<cc>.py`: no network, no GDAL (stub every source as `test_nl.py` does):
   the config (places that must be inside the box), every build step exposed, the zones reader
   on a tiny fixture you write inline or under `pipeline/tests/fixtures/<cc>/` (direction of the
   deciles, a missing value, a protected domain left out), and `build_manifest` validating
   against the schema.
4. `docs/research/2026-12-08-countries/<cc>-impl.md`: your report (below).

## Build and check (in `pipeline/`)

- `uv run pytest -q tests/test_<cc>.py tests/test_country.py`
- `uv run hah build <cc> --only zones --out out` : must write the zones; check counts against
  the published total, and look at three areas you know should be at opposite ends.
- `uv run hah build <cc> --only transit --out out` : check the log: service date, connections
  per feed and category, feeds skipped. A country's national railway with a few hundred rail
  connections is wrong: investigate. (Feeds download into `hah-data-cache/transit/<cc>/`.)
- Do NOT run the roads, geocode, walkability or basemap steps: the lead session runs those, one
  region at a time (they take the memory).
- Disk is tight (about 40 GB for everyone): don't download anything over 2 GB without saying so
  in your report first and stopping; delete scratch files you no longer need.

## Rules

- No Playwright or browser tools; curl, WebFetch, WebSearch, firecrawl only. Never call
  TravelTime, Google or any metered API. No logins, keys or getting round blocks: if a source
  refuses, use the keyless mirror the research found, or stop and report.
- Licences: record each as read on the publisher's page (in the `Source`); don't drop a source
  for its licence.
- Python that reads downloaded files outside the repo's own code: fine through `uv run` in
  `pipeline/` as the build does.
- UI words (labels, help) are plain British English (or the country's own spelling where it
  differs), sentence case, no marketing voice, no emoji.

## Your report (`<cc>-impl.md`, and summarised in your final message)

1. What you built and the numbers: zones written vs published total, indicators, the three
   spot checks; transit service date and connections per category; feeds skipped and why.
2. Decisions you made that the owner should check (protected characteristics left out, a choice
   between indices, anything borderline).
3. Snippets for the lead session, ready to paste:
   - `pipeline/hah/known_places.json` entry: two cities (`{"index":"names","name":…,"kind":"city"}`),
     a university, a postcode (`{"index":"pc","code":…}`), a named thing (`find`), a street
     with its town (`addr`) — real ones for this country.
   - `app/src/config.ts` REGIONS line: path and a short blurb placing the region (like
     "All twelve provinces"; spelling-neutral, no marketing).
   - an example for `app/src/examples.ts`: a well-known university or station with its
     coordinates, a caption like "Within a 20 minute bike ride of …".
   - `make_overview_map.py` COUNTRY_REGIONS entry: Natural Earth ADM0_A3 code and a home box.
   - the corpus line for `make_search_corpus.py` COUNTRIES (ISO code, how a postcode is shown).
   - five real searches for `app/src/search.data.test.ts` (query → expected lon/lat, tolerance km).
   - DATA-SOURCES.md entries (one short section per source: what, URL, licence as read, numbers,
     status adopted/rejected and why), and the "Homes" ladder row for the region.
   - DATA.md section for the region (sources, counts, sizes of what you built).
4. Anything that didn't work.
