# Handoff: build and publish region data off the MacBook (written 2026-12-08)

For a new session. Read `CLAUDE.md`, then the session records
`docs/sessions/2026-Q4/2026-12-08-countries-overnight.md` (its last section, "Afterwards: Andrew's
answers", is the reason for this work) and `docs/sessions/2026-Q4/2026-12-08-us-states-*.md` if
present, then `docs/OPERATIONS.md` ("Where it runs", "Refreshing data", validation, publishing),
`docs/ADDING-A-REGION.md` and `pipeline/hah/publish.py`. Work in a worktree (`/start`).

Another session is working in parallel on published deprivation indices (Australia, Ireland,
Ontario), homes for Ireland and Northern Ireland (Daft, PropertyPal) and Denmark. It publishes
from the Mac with the shared lock (below); don't change `publish.py`'s lock or `regions.json`
handling under it without telling it (cross-session message to the session in
`home-area-helper-indices-homes-denmark`).

## Why
Every region is built and published from Andrew's MacBook (`cd pipeline && uv run hah build <id>`,
then `hah publish <id>`). That has become the limit on coverage:

- **Disk.** The Mac has ~40 GB free, shared by parallel sessions. `hah-data-cache` alone is 71 GB
  (US 30 GB, NL 11 GB, basemap 9.7 GB, transit 4 GB, OSM 4 GB, corpus 3 GB). On 2026-12-08 France
  (5 GB extract, 26 M addresses: ~19 GB working space) was abandoned for disk, and **Canada was built
  per province only because its 6.5 GB extract wouldn't fit**: Andrew wants Canada as one country
  ("If there's a country-wide dataset it makes sense to use it").
- **Speed and contention.** Geofabrik throttled the Mac's IP to 50 kB/s after ~10 extracts an hour;
  two sessions downloading at once made it worse. Builds of big regions take hours.
- **Andrew, 2026-12-08:** "if we need to design a different build/processing pipeline leveraging
  storage on some other cloud service and/or pipeline on github actions/aws or something to make
  this possible (eg if doing everything on my macbook starts to become a limitation), I'm open to
  doing a pipeline/publishing rearchitecture".

## The goal
`hah build <region>` + `hah publish <region>` run somewhere with room (hundreds of GB of disk, fast
network, enough RAM for the biggest region), started by a command or a workflow, with the source
cache kept between runs, and results landing in R2 exactly as today (same layout, same validation,
same `regions.json` flip, same live checks). The Mac stays able to build small regions for
development. Then prove it on the regions the Mac couldn't do: **Canada as one region** (replacing
`ca-on`; keep `/ca/on` working, e.g. a redirect to `/ca` focused on Ontario), **France**, **Spain**.

## Options to rank (don't rule out; recommend one with numbers)
1. **GitHub Actions larger runners** (paid per minute; 4–64 cores, bigger disk; job max 6 h on
   hosted, 35 days queue). Standard hosted runners have ~14 GB free disk: too small for big
   regions. Self-hosted runner is another variant (see 3).
2. **A cloud VM on demand** (Hetzner, AWS EC2 spot, GCP): started by a workflow or `hah` command,
   builds, publishes, stops. Hetzner's dedicated/cloud boxes are cheap per month if kept; spot is
   cheap per hour. The source cache could live on an attached volume or in R2/S3 (R2 has no egress
   fees).
3. **A self-hosted runner on Andrew's home servers** (hf1/hf2 exist; hf2 runs the listings service:
   check its disk/RAM/CPU before suggesting it; `ssh homefanless2local`).
4. **Keep the Mac but move the cache to an external disk / R2**: cheapest, least change, but keeps
   the Mac's speed and IP limits.

Things to weigh: cost per month at our cadence (a region rebuild every month or two; ~66 regions
today, more coming), max build size (France, Canada, Germany next), the Geofabrik throttle
(a cloud IP is fresh; openstreetmap.fr is an alternative mirror), secrets (Cloudflare R2 keys,
`DATAFORDELER_API_KEY`, `GH_TOKEN`: all in `~/Projects/beveradb/.envrc` on the Mac; a CI version
needs repo/environment secrets), and how a session drives it (start, watch logs, fetch the result
for `make_search_corpus.py` and the corpus test).

## What's known
- **Pipeline:** Python, `uv`, `pipeline/hah/`. Steps: zones, roads, geocode, basemap, walkability,
  transit, manifest (`hah build <id> --only …` runs some). Tools it shells out to: `osmium`,
  `ogr2ogr` (GDAL), `tippecanoe`?, `pmtiles`/`go-pmtiles` for the basemap, `rclone` for R2. Check
  `pipeline/README.md`/`PIPELINE.md` and the code for the full list; a container image is the
  likely shape.
- **Sources** are cached under `HAH_CACHE` / `cache_dir()` (default
  `~/Projects/beveradb/hah-data-cache`); `sources.fetch` retries; each region's module names its
  sources (`Source(key=…, url=…)`). Builds write to `pipeline/out/<region>/`.
- **Publish:** `direnv exec ~/Projects/beveradb uv run hah publish <id> [--no-live-checks]`
  validates, gzips, uploads with rclone to R2 bucket `homearea-data` under `<id>/<version>/`, then
  flips `regions.json` (re-read just before the flip, because sessions publish concurrently) and
  prunes to two versions (`KEEP_VERSIONS`). Concurrent sessions: `mkdir
  ~/Projects/beveradb/hah-data-cache/.publish.lock` around a publish, or `HAH_PUBLISH_FLIP_LOCK=1`
  (lock only around the flip). A cloud publisher needs an equivalent (R2 has conditional writes:
  `If-Match` on `regions.json`'s ETag would replace the folder lock).
- **R2 size:** the free tier is 10 GB (`docs/OPERATIONS.md`); Andrew's ceiling is ≤ $5/month
  (2026-12-04). With ~66 regions × 2 versions the bucket may already be past 10 GB: **measure it
  first** (`rclone size --fast-list hahr2:homearea-data` with `hah.publish.rclone_env()`; it took
  over 10 minutes from the Mac on 2026-12-08: the Cloudflare dashboard or API is faster) and say
  what a cloud build changes.
- **Biggest builds so far:** Netherlands (BAG 11 GB cache), California, Texas, Australia (G-NAF 15 M
  addresses), Ontario. Basemaps above 500 MB are split by zoom (`basemap.more`); place-name shards
  must stay under 3 MB (Spain failed this: names shards for "de", "la", "ca").
- **After a build** the session also runs `pipeline/scripts/make_search_corpus.py` and the corpus
  test (`app/src/search.corpus.test.ts`) against the local build (`uv run hah serve --out out
  --port …`), so whatever runs the build must leave the output reachable, or run those too.

## Done when
- A written comparison and Andrew's choice recorded (`docs/OPERATIONS.md`, a decision line in the
  session record), then the chosen setup built, documented in `docs/OPERATIONS.md` and
  `docs/ADDING-A-REGION.md` ("Building a big region"), with costs.
- One existing region rebuilt and published through it with identical validation (e.g. a small one
  like `lu`), then **Canada as one region** live and checked in production (journey, named searches,
  corpus), `/ca/on` still working.
- France and Spain are next in the same pipeline (Spain needs its shard and address fixes too:
  `docs/DATA-SOURCES.md`, "Researched on 2026-12-08, not yet shipped").
