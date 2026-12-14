# Adding a region

A region (a country, or a US state) is a pipeline adapter plus data. The engine and app read
everything region-specific from the manifest, so most regions need no frontend changes.

Finding the data comes first: [`DATA-SOURCES.md`](DATA-SOURCES.md) records every source used or
rejected so far and has a playbook (what's global, what's usually national, what's hard, a list of
candidates per country, and what in the code is still GB- or South Carolina-specific).

## Where to build: in the cloud (the default since 2026-12-08)

Build and publish every region on a one-off AWS builder with `hah cloud`, not on the Mac (Andrew,
2026-12-08). The builder has 32–64 GB RAM, 474–950 GB of NVMe and a fast, fresh IP that Geofabrik
hasn't throttled. It costs Andrew nothing: it runs on the Nomad Karaoke AWS credits, at most $100
a month, and a small region costs a few cents. The source cache lives in S3 and is kept between
runs, so a rebuild of every region downloads nothing that was fetched before. How it works and
what it costs: `OPERATIONS.md`, "Building in the cloud".

Every command runs from `pipeline/` with the personal `.envrc` loaded:
`direnv exec ~/Projects/beveradb uv run hah cloud …`. The usual loop for a new region:

```bash
git push -u origin HEAD                          # the builder checks out this commit from GitHub
hah cloud build <id> --corpus                    # build + hah validate + the search corpus; follows the log
hah cloud fetch <run>                            # the build into pipeline/out; the corpus into app/corpus/search/
uv run hah serve --out out --port 8788 &         # then the corpus test against it (app/: HAH_DATA_URL=http://localhost:8788 npx vitest run src/search.corpus.test.ts)
#   …fix, commit, push, build again…
hah cloud build <id> --publish --version <date>  # when it's right: build, validate against live, hah plausible, publish, live checks
```

**What a region must pass before it ships** (all automatic; nobody signs it off):
- **`hah validate`:** files, counts against live (or against the region it replaces), search
  shards, known places, transit feeds with service on the day, no step that did less than it could.
- **`hah plausible`:** real searches from its 5 biggest towns (GeoNames). Every rule passes, and
  every warning is fixed or accepted with a reason. Read `plausible.md` in the build: the numbers
  should look like a place you know. `OPERATIONS.md`, "Is the answer believable?".
- **The search corpus** above its floors.

What else it does:
- **Size.** Use `--size small` (32 GB) for a state or a small country. The default `large` (64 GB)
  is for France, Canada or Germany.
- **One step, or anything else:** `hah cloud run -- "uv run hah build <id> --only zones"`. Any
  commands, run in `pipeline/`.
- **Files a run makes in the repo** (a corpus, generated rows) come back with `hah cloud fetch`.
  Commit them as usual.
- **Sources only the Mac has** (a converter's output, a `ManualDownloadRequired` file saved from a
  browser): `hah cloud cache push <path under the cache>`. Better, run the converter on the builder:
  `hah cloud run -- "uv run python scripts/make_x.py && uv run hah build <id>"`. Sources go to S3
  after every run.
- **Secrets** a build reads from the environment: `hah cloud secrets push NAME` (copied from your
  environment into SSM). The builder gets every one.
- **Watching a run:** `hah cloud status`, `hah cloud logs <run> -f`, `hah cloud stop <run>`. A run
  powers off by itself at `--max-hours` (6).
- **Spot interruptions.** Builders are spot instances, and AWS can take one back at any moment.
  One was reclaimed 8 minutes in on 2026-12-08. The run's work is lost, because the cache goes up
  only at the end. A followed run then starts again on demand by itself, unless `--no-retry`.
  A `--detach`ed run shows `interrupted` in `hah cloud status`: start it again with `--on-demand`.
  A followed run tries spot twice more before on demand: reclaims come in waves (all three
  builders running at 20:50 UTC on 2026-12-08 were taken at once), and the account's on-demand
  quota was 16 vCPUs. Since 2026-12-09 it is 64 on demand and 96 spot (four and six large builders).
- **Long builds: `hah cloud build <id> --step-by-step`.** Each build step (zones, roads, geocode,
  basemap, …) runs on its own builder, starting from the saved output of the steps before it
  (`--from`). An interruption then loses one step of a few minutes. If a step fails, the command
  prints how to carry on from the steps already done. `hah cloud run --from <run>…` does the same
  for anything else.
  `--from` lays each run's saved build over the last: files a later run *deleted* come back. Build
  on one chain, each run started `--from` everything before it, as `--step-by-step` does. Don't
  combine sibling runs. On 2026-12-09 a transit rebuilt beside a basemap rebuild left an old
  tile behind; `hah validate` caught it ("306 tiles on disk, the build wrote 305"). Rebuild the
  step in the final run instead.
- **A refresh** (new OSM, new timetables): `hah cloud run -- "rm /cache/osm/<extract> && uv run hah
  build <id>"`. The cache in S3 is replaced by the new download at the end of the run.

**On the Mac**, `uv run hah build <id>` still works the same way. Use it for quick development
(a county extract, one step, `--out out-dev`) and for tests. Don't publish from the Mac. If a
source only the Mac can fetch turns up, push it into the cache (above) and build in the cloud.
**Never delete sources from any cache after a publish**: they are what a rebuild of every region
reuses.

## 1. Create the adapter

`pipeline/hah/regions/<id>.py` (id like `us-sc` → module `us_sc.py`) exposing:

```python
REGION = {"id": "us-sc", "name": "South Carolina", "bbox": [w, s, e, n],
          "defaultView": {"center": [lon, lat], "zoom": 7}, "units": "imperial"}
# optional: AREA = Area([[lon, lat], ...]), a ring to clip to when the rectangle is a poor fit
# The map opens on the whole region, its AREA or else its bbox, fitted to the screen (since
# 2026-12-09: app/src/map/initialView.ts). defaultView's centre is only a hint for search.

def build_zones(out_dir): ...     # → zones.pmtiles + zones-meta.json
def build_roads(out_dir): ...     # usually: roads.build.build_roads(fetch(OSM_EXTRACT), out_dir)
def build_geocode(out_dir): ...   # postcode/ZIP shards + OSM gazetteer
def build_basemap(out_dir): ...   # basemap.build_basemap(out_dir, REGION["bbox"], "<id>")
def build_manifest(out_dir): ...  # manifest.build_manifest(out_dir, REGION, portals=[...], attribution=[...])
```

Then `uv run hah build us-sc && uv run hah publish us-sc`.

## 2. Zones (the part that differs most)

Produce one feature per small area with canonical decile properties (1–10, **10 = least
deprived**) using `zones.build.join_features` + `write_pmtiles`. If the region's index has
domains that don't fit the canonical ids in `zones/canonical.py`, add ids there (with a label)
rather than overloading existing ones; the UI lists whatever `zones-meta.json` declares.

Indices that publish percentiles or scores rather than deciles: convert within the region
(`rank_to_decile`), and if higher means *more* deprived (e.g. US ADI, CDC SVI), invert it.
Write `decileNote` so users know what the scale is relative to.

## 3. Roads

Any Geofabrik extract works unchanged. Check `roads/profiles.py` for country conventions:
speed units (mph handled; `maxspeed` without units is km/h per OSM), implied speed limits
(UK "national" limits are special-cased), and which highway types allow walking/cycling. Add
country-specific rules behind a profile parameter rather than editing the UK defaults.

Tune `regions/<id>_tuning.json` with the accuracy benchmark if you have reference isochrones.

## 4. Geocoding

Postcode-like data goes in `geocode/pc/<prefix>.json` (the app treats the part before the
last three characters as the shard, which suits UK postcodes; for US ZIP codes use a
`ZIP` → centroid file per 3-digit prefix and extend `app/src/geocode.ts` to recognise
5-digit ZIPs). The OSM gazetteer, and the index of named things and addresses
(`build_find` in `find.py`, called from the region's `build_geocode`), need no changes. If the
region's addresses use words the abbreviation list lacks, add them to `STREET_WORDS` in
`find.py` and `app/src/geocode.ts` together. `tailsFor` in `geocode.ts` lists the country names
a pasted address ends with (add a new country's); a US state's own name and abbreviation come
from the manifest (`geocode.state`, which the region's `build_manifest` passes), and its
address points from `ADDRESS_POINTS` (`address_points.py`). A US state also passes
`ranges=read_ranges(REGION["bbox"])` (`tiger.py`) to `build_find`, as `us_state.py` does: OSM maps
only some US house numbers, and the Census ranges cover nearly every street.

## 4b. Its flag and address

Add the region to `REGIONS` in `app/src/config.ts` (its path and the small line under its name)
and draw its flag in `app/src/components/Flag.tsx` (a US state uses the state flag; see
DESIGN.md "Flags"). Without a flag the region still works and shows its name alone.

On a desktop, "Where are you looking?" shows a map of countries first (`OverviewMap.tsx`). A US
state needs nothing more: its shape is already in `app/src/data/overview-map.json`, and it appears
under the USA. A country that is one region (the Netherlands) needs its shape in that file's
`regions` (`pipeline/scripts/make_overview_map.py`, as Great Britain's is). A country split into
regions (Germany by Land, say) needs an entry in `COUNTRIES` (`config.ts`), its parts' shapes and
its own `countries` entry in the script: the USA's is the template.

**Its page, in this order** (since 2026-12-13): the address is a pre-rendered page built from a
snapshot of the published manifests (`app/src/seo/regions.json`), so a region goes into `REGIONS`
only **after** it is published. Then `cd app && npm run region-snapshot` and
`UPDATE_SITEMAP=1 npx vitest run src/sitemap.test.ts`, in the same PR. Until the snapshot has it,
`about.test.ts` fails and `npm run build` stops. `_redirects` doesn't list region addresses.

## 4c. How its scores are made

Every region explains its neighbourhood score, travel times and place search in plain words in
"How the scores are made" (DESIGN.md, "How the scores are made"). Write
`app/src/methodology/regions/<id>.ts`, exporting `methodology` (the `Methodology` shape in
`app/src/methodology/types.ts`, whose comments say what each field holds), from the region's
zones module (`pipeline/hah/zones/<cc>.py`), its region module and its `docs/DATA-SOURCES.md`
entry: every sentence must be true of the data the region publishes. US states share `us.ts`
(a function of the state's name), so a new state needs nothing. `ranking.scope` must agree with
`rankingScope` in `app/src/methodology/ranking.ts`: a region ranked within its parts (Great
Britain by nation, Canada by province, Brazil by state) is listed there in `SPLIT`, with two
parts to name in the example. `app/src/methodology/methodology.test.ts` checks every region in
`REGIONS` (`config.ts`) has its file, that the scopes agree and that every source link is https.
What every region shares (what "our own index" means, the 1 to 10 scale, walkability, how travel
times are worked out) is written once in `app/src/methodology/shared.ts`: don't repeat it.

## 5. Property portals

Portal URL builders live in `engine/src/portals.ts`; a region lists the ones it supports in
its manifest. New portals need a builder and a measured URL budget. No US portal takes a drawn
area in a link (`DATA-SOURCES.md`, "US portal links"), so US states list no portals and name the
listings service in their manifest instead (`LISTINGS` in the region module).

## 6. Public transport (every region, since 2026-12-06)

A region isn't done until it offers every way of travelling its data allows: walk, cycle, drive,
and bus, coach, train and "any public transport" wherever there are timetables. The order to try
(Andrew's, 2026-12-06; most independent first, but never at the cost of a good experience):

1. **A published travel-time dataset** between any two points. Almost none exist (the one found,
   Glasgow's GB matrix, is 2023 and zone-to-zone; `DATA-SOURCES.md`, "Public transport travel
   times"). Check, but expect to move on.
2. **A free API** that can be called as people search (Transitous, a national journey planner).
3. **Timetables (GTFS) we compile ourselves**: the default. `hah/transit.py` does the work; a
   region lists its feeds.
4. **TravelTime's API** (Andrew has an agreement with them; within the free tier, **100 hits a
   month** and 120 a minute, through a proxy that keeps the key and caches): where step 3's data is
   missing, thin, or measurably worse. The monthly cap makes it a fallback for a small region or
   with a heavy cache, not for a busy one.

### Step 3 in practice

1. **Find the feeds** (`DATA-SOURCES.md`, "Transit feeds", has every one used so far):
   - a national feed if there is one (OVapi for the Netherlands; BODS for Great Britain's buses);
   - national rail, which is often separate (GB: planarnetwork's GTFS of the Rail Delivery Group
     timetable);
   - otherwise every agency's feed: the Mobility Database catalogue
     (`files.mobilitydatabase.org/feeds_v2.csv`, mirrors at `files.mobilitydatabase.org/mdb-N/latest.zip`)
     and Transitland. `us_feeds` in `us_state.py` takes every active feed whose box touches the
     region's, so commuter lines from next door come too;
   - intercity coaches (FlixBus's own feeds: `gtfs.gis.flix.tech/gtfs_generic_<cc>.zip`; mark them
     `Feed(..., coach=True)`, they file routes as buses; their times are in UTC, which the step handles).
   Licences: the address rule applies (any publicly reachable feed; record its terms; credit it;
   no logins or getting round blocks). Record each in `DATA-SOURCES.md`.
   Credits: the manifest step adds a "Timetables:" line per feed (`manifest._feed_credits`; past
   eight, one line saying where the rest came from, by host: `FEED_HUBS`). Where the region's
   own attribution already has a line for a feed, give that line `"feeds": ["<feed id>", …]` so
   the feed isn't credited twice (a build-only key; it isn't published). A new hub that
   republishes other people's files goes in `FEED_HUBS`.
2. **Add the step** to the region module:
   ```python
   def build_transit(out_dir):
       from ..transit import Feed, build_transit as _build
       return _build(out_dir, [Feed("ovapi", GTFS_NL)], country="NL", region_tz="Europe/Amsterdam",
                     bbox=tuple(REGION["bbox"]))
   ```
   `country` and `subdiv` pick the public holidays (python `holidays`) the service date avoids;
   `region_tz` is the clock the app's arrive-by time is in. US states get it from `UsState`
   (`timezone`, and `train_label` for what the state's rail is called).
3. **Name the modes** where the defaults are wrong: `build_manifest(..., mode_labels={"train":
   "Train, metro & tram"})`. A mode with under 200 connections in the window isn't offered.
4. **Build**: `uv run hah build <id> --only transit manifest`. It takes seconds to minutes and
   logs connections per feed and category; a broken feed is skipped and recorded in
   `transit-meta.json` (`error`). Check the service date (a Tuesday a week or more ahead, not in a
   holiday or Christmas week, inside as many feeds' dates as possible) and that the categories
   look like the country (a national railway with a few hundred rail connections is wrong).
5. **Measure** against TravelTime. **Ask Andrew first: the key allows 100 hits a month**, a
   search is at least one, and a 429 may mean the month is spent (never retry). Ten or so searches
   (a few origins, "any public transport", 30 and 60 minutes) are enough:
   `uv run python scripts/capture_traveltime_transit.py <id> --date <service date> --tz=<UTC offset>
   --modes transit --origins 5 --max-hits 10` (through the listings service's guard, with `ADMIN_TOKEN` set:
   it refuses past 10 a day, and a request asked before costs nothing) (add origins for the region to `ORIGINS`: city
   centres, a suburb, small towns), then `npx tsx bench/transit-accuracy.ts --data <build> --refs
   <cache>/transit/refs/<id>-traveltime.geojson` in `engine/`. Record the table in `ACCURACY.md`.
   The gate is a median overlap (IoU) of 0.65 per mode. Known difference: TravelTime caps all
   walking in a journey at 15 minutes; we allow 15 at each end, so towns whose centre is a long
   walk from the station score low on "train" without being wrong.
6. **Decide per mode**: ship it if it passes, or if it fails for a reason you can name and the
   reason favours ours. If our data is thin (South Carolina's six small bus systems), compare with
   TravelTime and use it there (step 4) if it is clearly better.
7. **Test**: the e2e region carries Peterborough's buses (`make_e2e_region.py --transit-only --gb
   <a GB build with transit>`).

Timetables age: rebuild `transit` and publish every month or two (`OPERATIONS.md`).

## Where to find the data

Superseded starting points (SVI or ADI for South Carolina) were replaced by what was decided:
see [`DATA-SOURCES.md`](DATA-SOURCES.md) for every source used or rejected and why, and its
playbook for candidates per country.

## Adding another US state (since 2026-11-30; corrected after North Carolina and Texas)

**Since 2026-12-08 most of this list is one command.** `scripts/make_us_state.py <st>` writes the
state's module from OpenAddresses' points: the ring, the neighbours' extracts, the view, the
basemap's zoom, and the two held-out counties (two ZIP codes where a state has few counties), each
by a stated rule (its docstring). The shared pieces need no per-state code: one test file checks
every scaffolded module (`tests/test_us_more_states.py`, with the places each area must hold or
leave out in `tests/us_state_places.json`), the corpus builder takes any state
(`make_search_corpus.py us-xx`, ZIP prefixes in its `ZIP3`), the app's region table and addresses
come from `app/src/data/us-home-outlines.json` (every state, published or not), examples and named
searches are rows (`STATE_EXAMPLES` in `examples.ts`, `search.states.ts`), the listings service
has a table (`STATES` in `listings/hah_listings/config.py`), and the example's picture is taken
headless (`app/scripts/capture-example.mjs`). In short, for a new state:

```bash
cd pipeline
set -a; . ../.env; set +a                                   # OPENADDRESSES_API_KEY
uv run python scripts/make_openaddresses_csv.py xx <fips>   # its address points, one CSV
uv run python scripts/make_us_state.py xx                   # hah/regions/us_xx.py
# add its places to tests/us_state_places.json and hah/known_places.json; then:
uv run hah build us-xx && uv run python scripts/make_search_corpus.py us-xx
```

Then measure, add its rows and picture, deploy the listings table, publish and merge, as below.
Every US extract in the cache must be the same day's: fetch all the states' together. A build that
fails after merging its extracts leaves `us/us-xx-buffered.osm.pbf` in the cache and the next
attempt reuses it: delete it if anything about the merge has changed since. Known places for
`hah validate` must not be made only of generic street words ("State Street", "Pike Street", "O
Street": the check looks the street up by its other words), and a university goes by the name
OpenStreetMap gives it ("Georgia Tech", "The University of Chicago"). The steps
that follow are what the command automates and what still needs a person: read them once.

Everything US states share is in `pipeline/hah/regions/us_state.py` (`UsState`: the build
steps, the national sources, the wording, the listings service). A state's own module is one
`UsState(...)` with its configuration: `us_sc.py` (a `bbox`), `us_nc.py` (a hand-drawn `area`)
and `us_tx.py` (an `area` from `scripts/make_area.py`). This list is what North Carolina and
Texas needed, in order. Budget a day: most of the time goes on downloads, the address points,
and measuring search.

1. **Sources** (`DATA-SOURCES.md`, the playbook and the to-verify table). National and already
   cached: the ACS tables, the ZIP and county gazetteers. Fetched by the build: the state's
   block-group boundaries and the Census address ranges for its counties (a minute or two the
   first time). To find: **the state's address points**. Read OpenAddresses' source JSON for
   the state (`sources/us/<st>/statewide.json`) to learn who publishes them and where, then go
   to the publisher for the current file and its terms. Terms don't need a decision: Andrew's
   rule (2026-12-05) is to use every source we can reasonably reach, recording its terms in
   `DATA-SOURCES.md`. **If the state has no statewide file** (California), use OpenAddresses'
   county and city sources: `scripts/make_openaddresses_csv.py <st> <fips>` (needs
   `OPENADDRESSES_API_KEY` from the repo's `.env`) makes one CSV, read with
   `AddressPoints(schema="nena-csv")`; hold out two counties by its `County` column. A register
   with its own field names (New York's SAM) is read as NENA through `aliases`.
2. **Extent.** The state plus about 30 miles. If the state is roughly a rectangle, a `bbox` is
   enough (South Carolina). If its rectangle takes in cities far from the state line (North
   Carolina's holds Atlanta and Columbia; Texas's half of Louisiana and much of Mexico), give
   it an `area`: `uv run python scripts/make_area.py <fips>` prints a ring of about 40 corners
   (the state plus 30 miles, less other countries' land) and which neighbouring states it
   reaches, with how much of each. Check it with a list of places that must be in and out
   (`tests/test_us_tx.py`). List the Geofabrik extracts of the states it reaches (not those it
   touches only by the simplified ring's overreach: Kansas for Texas). **All of them must be the same day's download** (delete the cached ones and
   let the build fetch all of them again, or `merge_and_clip` refuses). A region with an
   `area` keeps its neighbours' boundaries whole, so places over the line know their state
   ("Rock Hill, SC"); a region clipped to a box doesn't.
3. **Copy `us_tx.py`** to `us_xx.py` and change the `UsState` (id `us-xx`, name, FIPS code,
   zone code, bbox or area, default view, extracts, basemap max zoom, `address_points`: the
   file, its geodatabase and layer, `city_fields` if the state fills its own column, and two
   held-out counties, one with a city, one rural, neither the most-searched, in upper case; and
   `address_points_credit`, its line in the "Data sources" panel). A state with no address
   points leaves both out. A publisher that refuses scripted downloads gets a `manual=` on its
   `Source`: fetch it once in a browser into the cache (Texas's TxGIO did). Size the basemap first
   (`pmtiles extract … --dry-run`, `DATA-SOURCES.md` "Protomaps"): each file must stay under
   500 MB.
4. **Tests** (`pipeline/tests/test_us_tx.py` is the pattern; add the module to
   `test_every_state_module_exposes_the_build_steps`): the config, the area, the
   manifest (state name and abbreviation, no other state's wording), and `build_geocode` with
   **every source stubbed** (CI has no network and no GDAL).
5. **Build:** `uv run hah build us-xx`. It ends with `hah validate`, which needs the state's
   entries in `pipeline/hah/known_places.json` (a city, a university, a ZIP, a named thing, a
   street with its town). Build once more with `HAH_NO_ADDRESS_POINTS=1 … --only geocode
   manifest` into another `--out` if you want the before-and-after of the address points.
6. **Measure search before anything ships** (`TESTING.md`): add the state to
   `pipeline/scripts/make_search_corpus.py` (`us_addresses` from the held-out counties,
   `us_zips` with the state's ZIP prefixes, `us_places` from the Census place gazetteer), run
   it, serve the build and score it (`app/corpus/search/README.md`), and set the floors in
   `thresholds.json` a point or two under what was measured. Run the other regions' corpora
   too: they must not move. Add named real searches to `app/src/search.data.test.ts` and a
   journey or two to `app/e2e/live/personas.spec.ts` (both run against live data, so they
   pass only after publishing). Serve several builds for this without touching the main
   clone's `out/regions.json`: a scratch folder of symlinks to each `out/<region>`, served
   with `hah.serve.serve(folder, port)` on a port other than 8799 and 8797.
7. **App:** the id, path (`/us/xx`) and blurb in `app/src/config.ts` (not `_redirects`: the
   region's address is its own pre-rendered page); once it is published, `cd app && npm run
   region-snapshot` and the sitemap (`UPDATE_SITEMAP=1 npx vitest run src/sitemap.test.ts`); the state flag in `app/src/components/Flag.tsx`; an example in
   `app/src/examples.ts` with its picture (`app/src/assets/README.md`). The state's name and
   abbreviation reach the search from the manifest (`geocode.state`, passed by the region
   module's `build_manifest`): nothing in `geocode.ts` names a state. The region question
   lists states by name under "United States", and the overview map's USA level draws the new
   state with no change there.
8. **Listings (required: no region ships without a way to find homes; `DATA-SOURCES.md`, "Homes
   for a new region"):** add the region to `REGIONS` in `listings/hah_listings/config.py` (bbox,
   sources, Redfin's market slug: the state's name in lower case with hyphens, confirmed for
   both Carolinas), with a test; confirm the slug with at most three requests from hf2 (a
   throwaway container from the running image with the new `hah_listings/` mounted over
   `/app/hah_listings`; never the running container), then redeploy the service
   (`docs/OPERATIONS.md`).
9. **Docs:** a section in `DATA.md` (sources, sizes, counts, build time, spot checks), the
   scorecard in `ACCURACY.md`, every source in `DATA-SOURCES.md`, the status lines in
   `docs/roadmap/`, coverage in `PRODUCT.md`.
10. **Publish, then ship the app:** `uv run hah publish us-xx` first (the app shows whatever
    `regions.json` lists, and the named cases, corpus and journeys for the new state need its
    data live), then merge. Check the R2 budget in `docs/roadmap/05-new-regions.md`: a state
    with its address points is 400 to 600 MB a version as stored (South Carolina 392 MB, North
    Carolina 582 MB; Texas more), two versions are kept (Andrew, 2026-12-04), and R2 may pass its
    free 10 GB: up to about $5 a month is approved.

What turned out wrong or missing in this page when North Carolina followed it: section 4 said
to add the state's name to `COUNTRY_PART` in `geocode.ts` (it comes from the manifest); nothing
mentioned address points, the answer key, `known_places.json`, the flag, the example's picture,
same-day extracts, or that a state's rectangle can be far bigger than the state.

## Adding a country that is one region (the Netherlands, 2026-12-05)

`pipeline/hah/regions/nl.py` is the template for a country: one module with its sources and the
six `build_*` steps, like `gb.py`. What it took beyond a US state (the whole list, with what a
non-English country needs in search: `DATA-SOURCES.md`, "A first non-English or metric country"):

1. **The neighbourhood measure is Andrew's call**: ask which one before building. Read the index
   (a reader like `zones/leefbaarometer.py`: deciles within the country, its own `zones-meta.json`
   with labels, help and levels). Check for protected characteristics among its ingredients.
2. **OSM:** one country extract, clipped to the box with boundaries kept whole (`osm_pbf` in
   `nl.py`). If Geofabrik is slow, openstreetmap.fr serves the same extracts (`DATA-SOURCES.md`).
   Find which `admin_level` names the country itself for `AdminAreas(home=…)`.
3. **Addresses:** the national register (a schema in `address_points.py`: `bag`), two
   municipalities held out; postcodes made from it when no open postcode-to-point file exists.
4. **App:** `config.ts` (path, blurb), then once published `npm run region-snapshot` and the
   sitemap, `Flag.tsx`, its shape on the overview map
   (`make_overview_map.py`: a `regions` entry and its outline), `examples.ts` and its picture,
   `ZONE_REGIONS` in `data/region.ts` for its time zone.
5. **Search:** the manifest's `geocode.postcode` and `geocode.language`, and their tests
   (`geocode.nl.test.ts`); `known_places.json`; a corpus builder (`nl()` in
   `make_search_corpus.py`); floors; named searches; a journey.
6. **Homes (required before publishing):** work down the ladder in `DATA-SOURCES.md`, "Homes for
   a new region": an API, else on-demand scraping in the listings service, and as well portal
   links that carry the drawn area; only if all fail, the apology with radius links. A region is
   not done without one of these (Andrew, 2026-12-06).

## Adding a country the short way (since 2026-12-08: New Zealand and after)

The Netherlands was written out by hand. Every country since is one `Country`
(`pipeline/hah/regions/country.py`, the countries' `UsState`) plus its own neighbourhood reader.
What a country needs, in the order that works:

1. **Research first, and write it down** (`DATA-SOURCES.md`): the neighbourhood measure and its
   boundaries, an address register, postcodes, timetables, and homes (the ladder). Verify every
   URL by fetching it. The measure is still the hard part and still Andrew's call where it is
   borderline. **Andrew's rule (2026-12-08): if a public deprivation index can be used, use it,
   as its publisher presents it.** What goes into it is the publisher's call, not ours. Where its
   single score counts a protected characteristic (disability, family or marital status, age,
   ethnicity, language, birthplace, religion, sex), give the indicator a short `caution`
   (`Indicator.caution`: name those ingredients, then "Use it to understand an area, not to rule
   people out."), which the app shows under the filter while it is in use. Australia (SEIFA
   IRSD), Ireland (Pobal HP) and Canada (CIMD) moved to their published indices on that day;
   Great Britain's and Northern Ireland's carry cautions for disability. Only where no index is
   published do we make our own from clean census measures, validated against whatever is
   nearest. Plain Census figures (income, education, unemployment) can stand beside the index.
2. **`pipeline/hah/zones/<cc>.py`**: read the measure, turn it into tenths (10 = best-off),
   write the tiles and meta. `zones/index.py` has the parts: `Indicator`, `deciles`, `number`,
   `combine` (an own index: standardise, equal weights), `zone_data`, `geojson_features` (any
   boundary file through `ogr2ogr`), `index_meta`, `write_zones`.
3. **`pipeline/hah/regions/<cc>.py`**: the sources and one `Country(...)`:
   - `osm=[geofabrik("europe/norway")]`, `profile` (`roads/profiles.py`: add the country's three
     general limits with `_metric`, and its `xx:urban` tags), `admin_levels`, `show_level`, `home`;
   - `area=` a ring where the country's rectangle holds a lot of its neighbours
     (`scripts/make_country_area.py NOR --home w,s,e,n`);
   - `postcode=PostcodeFormat(pattern, shard, areas, position, label)` and `postcodes=` rows of
     `(code, lon, lat)`: the app reads the format from the manifest (`geocode.postcodeFormat`),
     so a new country's postcodes need no app code. Rows from the address register
     (`register_postcodes`), else GeoNames (`geonames_postcodes`, `read_geonames_postcodes`);
   - `address_points=AddressPoints(schema="csv", columns={…})` for a register that is one
     delimited file (plain, gzip or in a zip), two municipalities held out; a register of several
     joined tables gets a converter script to the `openaddresses` columns
     (`scripts/make_gnaf_csv.py`);
   - `language` where addresses aren't written the English way (`LANGUAGES` in
     `app/src/geocode.ts`: the number after the street, streets written as one word, kinds of
     street that come first; `LANGUAGE_GENERIC` in `find.py` must match), and `country_names`;
   - `feeds`: a national feed if there is one, else `mobility_feeds(bbox, ("XX",), prefix=…)`,
     plus `flix("xx")`; `timezone` (None for a country with several: each feed is then read on
     its own clock);
   - homes: `portals=[…]` (a link builder in `engine/src/portals.ts` for a site that takes the
     drawn area), `listings={…}` (an adapter in the listings service), `home_links=[…]` (tested
     box or radius templates).
4. **Tests** (`tests/test_<cc>.py`, every source stubbed), then `uv run hah build <cc>`.
5. **The app**: `REGIONS` in `config.ts`; once the region is published, `cd app && npm run
   region-snapshot` (its page's text, `src/seo/regions.json`) and the sitemap
   (`UPDATE_SITEMAP=1 npx vitest run src/sitemap.test.ts`); the flag (`components/flags/countries.tsx`),
   `COUNTRY_REGIONS` in `make_overview_map.py` (run it: the shape on the overview map and the
   region's outline), `ZONE_REGIONS` in `data/region.ts` (its clock), an example and its picture
   (`node scripts/capture-example.mjs`), the portal's name in `src/portalNames.ts`, and its
   explainer, `app/src/methodology/regions/<id>.ts` (section 4c; the test fails without it).
6. **Search**: `known_places.json`; a line in `COUNTRIES` in `make_search_corpus.py`
   (`country_cases`: GeoNames' places and the built postcodes; a country with a register adds
   held-out addresses); floors in `thresholds.json`; named searches; a journey.
7. **Docs, publish, merge**, as for any region. Take the publish lock when another session is
   publishing too: `mkdir ~/Projects/beveradb/hah-data-cache/.publish.lock`, publish, `rmdir`
   (`hah publish` reads `regions.json`, changes it and writes it back).

## Building a big region (since 2026-12-08)

The same as any region (see "Where to build" at the top), with `--size large` (the default) and,
for a build of more than a few hours, `--on-demand` (a spot interruption would lose the run) and
`--max-hours` to fit. France's address register and Canada's national extract were the reasons
this moved off the Mac.
