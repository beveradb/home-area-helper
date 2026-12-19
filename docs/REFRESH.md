# Keeping the data current (refresh)

Every region's data is rebuilt on a schedule, with no one present, and published only when it
passes the same checks as a hand-made publish (`hah validate`, `hah plausible`). This page says
how it works, what it costs now and after the AWS credits end, what can't refresh by itself, and
how to stop it. Commands are in `docs/OPERATIONS.md`; the design came from
`docs/handoff/2026-12-13-data-refresh-automation-handoff.md`.

**Andrew's decisions (2026-12-13):** publish unattended (a refresh that passes validate and
plausibility goes live; one that doesn't pushes one ntfy note and the live version stays). Run on
GitHub Actions wherever a region fits, on the Nomad Karaoke AWS credits otherwise. Keep the whole
S3 source cache: refreshes skip what they download again, nothing is deleted. Repo secrets set
up by the session (below).

## How old is the data? (one command)

```bash
cd pipeline && uv run hah refresh status     # every live region: version, built, timetable day, OSM date, what is due
uv run hah refresh plan                      # what today's run would do
```

It reads only the live site, so it needs no credentials. Since 2026-12-13 every build writes
`sources.json` (published with it): when each step ran, and each source file it read with the
date that file was downloaded. Versions built before then fall back to the manifest's `builtAt`.
The run's own record (which regions failed, when, why) is `https://data.homearea.info/ops/refresh-state.json`
(public: details are scrubbed of anything that looks like a key or token). A region whose live
files can't be read is skipped for the day, never planned as a rebuild on a guess.

## What is refreshed, how often

A "Tuesday timetable" doesn't break as it ages: it gets less true. OpenStreetMap changes slowly.
Addresses and deprivation indices change on publication. So each layer has its own cadence
(`CADENCE_DAYS` in `pipeline/hah/refresh.py`):

| Refresh | Due | Where | What it does |
|---|---|---|---|
| **Timetables** | 30 days after the transit step last ran | GitHub runner (free) | `hah refresh restore` mirrors the live version from R2; `hah build --only transit manifest` with every feed downloaded fresh (the runner starts with an empty cache); `hah publish` |
| **Whole** | 90 days after the last whole build; or when timetables are due but the live version has no step metadata to start from | AWS builder (`hah cloud build --fresh`) | OSM, the basemap and timetables downloaded again (below); addresses and index tables from the cache; `hah publish` |
| Addresses, indices | on publication | by hand, for now | see "Not automatic" |

A day's run takes at most 12 timetable and 6 whole refreshes (`DAILY_LIMIT`), oldest first: all
80 regions were built in one week of December 2026, and without a cap they would come due on the
same day every month. A region whose refresh failed is held for 7 days (`FAILED_HOLD_DAYS`), so
it alerts once, not daily.

City Finder's towns (`towns.json`) are made by a whole refresh. A timetable refresh carries the
file over from the live version and names it in the new manifest, so it is never lost between.
When the cities step fails, or finds far fewer towns than are live, the build keeps the live
version's towns and carries on; the run opens an issue, "City Finder not refreshed: <region>",
which the region's next good whole refresh closes. (`hah build <id> --only cities` fails as usual.)

### What a whole refresh reads again (`--fresh`)

The source cache keeps every file forever, and builds read a cached file whenever it exists. That
kept the 2026 build-out reproducible, but it meant nothing ever refreshed: the clipped OSM
extracts (`<id>/<id>-clipped.osm.pbf`, `us/<id>-buffered.osm.pbf`), the basemap cuts, France's feed
catalogue, and most countries' timetables (`Feed.max_age_days=None`) would have been read as
first downloaded. A `--fresh` builder leaves these out of its cache sync (`FRESH_EXCLUDE` in
`pipeline/hah/cloud.py`):

| Left out (downloaded again) | Size in S3 (2026-12-13) |
|---|---|
| `osm/*`, every `*.osm.pbf` (extracts, clipped and filtered copies) | about 45 GB |
| `basemap/*` (the Protomaps cuts) | 26 GB |
| `find/*` (filtered extracts for the search index) | 14 GB |
| `transit/*` (every timetable; derived feeds are made again from their parents) | about 10 GB |

What stays: addresses made by scripts or by hand, census and index tables, boundaries: about
68 GB of the cache's 218 GB. When the run ends its fresh downloads replace the old copies in S3
(`cache/` keeps the newest; nothing is deleted).

### The service day

A build picks the first ordinary Tuesday at least a week ahead that every feed covers
(`service_date`). Some regions pinned a day by hand when a feed had no service on the day the
step would choose (Italy, Poland, Chile, Brazil, Estonia, Austria). A pin outlives its reason:
a stale feed still runs on its old pinned day, so the build would pass every check and publish
an old timetable. Since 2026-12-13:

- a region's pin (`pin_service_date`) applies only until three weeks after the day; then the step
  chooses again;
- any pinned day more than three weeks old (`HAH_TRANSIT_DATE` included) stops the build
  (`check_pinned_date`), unless `HAH_ALLOW_OLD_TRANSIT_DATE=1`;
- the yearly file names (ÖBB's `GTFS_Fahrplan_<year>`, the Swiss `timetable-<year>`, the Austrian
  Verbünde's year) follow the timetable year, which changes on the second Sunday of December
  (`timetable_year`), instead of a constant someone had to bump.

## How it runs

`.github/workflows/refresh.yml`, daily at 03:15 UTC (the backfill scripts, `scripts/backfill_*.py`, refuse to
upload from then until 06:30 UTC by the clock itself; `--force-window` overrides that in an emergency):

1. **plan**: `hah refresh plan` (reads the live site) → two lists, timetables and whole.
2. **timetables**: one runner per region (6 at a time), the pipeline image built with the
   Actions cache. Restore, rebuild, publish (`--next-free-version`: a second publish on one day
   becomes `2027-01-12b`).
3. **rebuilds**: one runner per region (3 at a time: the account's spot vCPU quota) starts and
   follows `hah cloud build <id> --fresh --publish` on AWS. The builder's size comes from
   `aws_size` (Canada: 128 GB).
4. **report**: folds the results into `ops/refresh-state.json` (R2), pushes **one** ntfy note to
   `homelab-andrew` listing the regions that failed and why, and starts `live-checks.yml` once if
   anything was published (each publish is `--no-live-checks`).

**A refresh never undoes a publish made meanwhile.** Each refresh notes the live version it
starts from, and publishes with `--expect-live <that version>`: if someone published the region
by hand while it ran (new addresses from the Mac, say), the switch is refused and the region
fails for this run (`check_live` in `publish.py`). Versions are never overwritten
(`--next-free-version` takes `2027-01-12b`).

**A builder can outlive its job.** A whole refresh's AWS builder runs up to 6 hours and may wait
up to 2 hours for capacity; if the GitHub job ends first (its 355-minute limit), the builder
carries on and may still publish. The run then records that region as failed (held a week) though
it went live; `hah refresh status` shows the truth, and `hah cloud status` the builder.

By hand: Actions → refresh → Run workflow, with regions (`lu us-vt`), a kind (`transit`/`full`),
and "publish" off for a check-only run. A run by hand ignores the 7-day hold.

**Stopping it:** `gh workflow disable refresh.yml` (or Actions → refresh → Disable). A running
AWS builder powers off by itself within 6 hours; `hah cloud stop <run>` ends it now. Nothing else
runs between builds.

### Secrets (repo secrets, set 2026-12-13; values are never printed)

| Secret | What | Used by |
|---|---|---|
| `HAH_R2_TOKEN`, `HAH_CF_ACCOUNT` | Cloudflare account token "homearea refresh (GitHub Actions): R2 homearea-data objects read/write": item read and write on the bucket `homearea-data` only | restore, publish, the state file |
| `HAH_AWS_ACCESS_KEY_ID`, `HAH_AWS_SECRET_ACCESS_KEY` | the `homearea-operator` IAM user (`infra/aws`): can start builders and read the build bucket, nothing else | whole refreshes |
| `NTFY_PUBLISH_TOKEN` | ntfy publisher (write-only on `homelab-*`), shared with the live checks | the alert |
| `MOBILITAETSVERBUENDE_EMAIL`/`_PASSWORD`, `SINGAPORE_DATAMALL_ACCOUNT_KEY`, `DATAFORDELER_API_KEY`, `BDL_API_KEY` | region sources (Austria's Verbünde, Singapore's buses, Denmark, Poland's statistics) | timetable refreshes on runners. AWS builders read the same from SSM `/homearea/env/` (`hah cloud secrets`) |
| `SINGAPORE_ONEMAP_*`, `OPENADDRESSES_API_KEY` | address harvests | not used by refreshes yet (addresses are by hand) |

The older `CLOUDFLARE_API_TOKEN` secret is Pages-only, for `deploy.yml`.

## What fails loudly, and what can't refresh by itself

A refresh publishes only through `hah publish`, so a broken source shows up as a failed check,
the live version stays, and one note says which region and why. The checks that catch a bad
refresh: a feed with 5%+ of the stops and no service on the day, under 90% of stops served, a
feed that carried 2%+ of the live version's connections and now carries none, any count down
more than 10% against the live version, missing known places, and every plausibility rule.

| Source | Why it may not refresh unattended | What happens |
|---|---|---|
| Austria's Verbünde (login), Singapore's DataMall (key), Denmark (key) | credentials can expire | download fails → the feed is skipped → validate FAILs on its stops; one note |
| Brazil's ARTESP feed | the URL carries a resource id that changes with each file | 404 → feed skipped → FAIL; fix the URL in `regions/br.py` |
| Dated file names: AddressNC (`us_nc.py`), Estonia's ADS (`ee.py`), Chile's DTPR and DTPM fallbacks (`cl.py`), Łódź (`pl.py`), Porto's fallbacks (`pt.py`) | the publisher names each file by date | addresses: the kept cached copy is used (stale, not broken); timetables: FAIL as above |
| Feeds whose URL is found through an API (Luxembourg, Porto, Santiago, France's catalogue) | found again on every refresh (empty transit cache) | an API change fails the feed → FAIL |
| Derived feeds (Victoria's inner zips, EMT Madrid, Hong Kong's trams, Singapore's network) | made from a parent file | the parent is downloaded again and the child made again (empty transit cache) |
| Geofabrik | throttles per IP; a runner once got "network unreachable" | each download is tried three times (30 s, 2 min); then the build fails |
| Spain's income (`zones/es.py`) | keeps only 2024 from INE's latest-year answer | only read on a whole refresh, and the cached file is kept: no change until it's deleted on purpose |

### Not automatic (yet)

- **Addresses and indices.** Script-made address files (US OpenAddresses, G-NAF, BeST, RÚIAN,
  DAR, NAR, CartoCiudad, INE Portugal, Staðfangaskrá, INEGI, Singapore's OneMap harvest) and
  index editions (SIMD 2026 due, Leefbaarometer 2026 due, Paavo January 2027, IMD, SEIFA) are
  remade by hand: `docs/DATA-SOURCES.md` has each one's rhythm. A whole refresh reads them as
  cached.
- **Whole refreshes on runners.** Measured 2026-12-13 on `ubuntu-latest` (4 vCPU, 16 GB), every
  source fetched from its publisher, nothing from the cache, then `hah validate` and
  `hah plausible` (all passed):

  | Region | Whole build + checks | Peak memory |
  |---|---|---|
  | Luxembourg | 2.5 min | small |
  | Estonia | 6 min | small |
  | Switzerland | 25 min | 8.5 GB |
  | Sweden | 39 min | 14.9 GB (near the runner's 16 GB) |
  | Netherlands | 101 min | 15.2 GB |
  | Italy | killed after 97 min: out of memory (15.9 GB) | too big |
  | Vermont | stopped: needs its OpenAddresses file, made by hand (cache only) | |
  | Norway | stopped: "network unreachable" from Geofabrik once (downloads now retry) | |

  So regions up to Sweden's and the Netherlands' size fit (Italy doesn't), and the runner image builds in about 2 minutes. They run on
  AWS for now because a runner can't yet tell which cached files (hand-made addresses) a region
  needs; once every live version carries `sources.json`, a runner can fetch exactly those keys
  (from S3 at $0.09/GB, or from R2 after the credits) and the small regions can move.

## Costs

**Now (AWS credits, until 2028-10-31):**

| Item | A month |
|---|---|
| Timetable refreshes on GitHub runners (public repo) | $0 |
| Whole refreshes on AWS: 80 regions a quarter, about 27 a month, mostly small spot builders (December 2026: 259 runs and 72 builder-hours, every region built at least once, about $60–80) | about $8–12 of credits |
| S3 source cache, 218 GB (kept whole) | about $5 of credits |
| Saved builds in S3 (`out/`, 30 days) | about $2–3 of credits |
| R2: the state file, restores (reads), two versions a region (unchanged) | within the existing budget |
| **Cash** | **$0** |

The Nomad Karaoke account's free 100 GB of internet egress a month is already used by its other
work (172 GB out in December by the 13th), so anything a GitHub runner reads from S3 costs
about $0.09/GB. That's why timetable refreshes restore from R2 (free egress) and fetch feeds
from their publishers, and whole refreshes run on AWS next to the cache.

**After the credits (from 2028-11):** the same design, paid in cash:

| Item | A month |
|---|---|
| Timetable refreshes on GitHub runners | $0 |
| Move the kept 68 GB of the cache to R2 (no egress fees); drop the 150 GB a refresh downloads again | about $1 |
| Whole refreshes of small and medium regions on GitHub runners, reading their keys from R2 | $0 |
| Whole refreshes of the big ones (fr, ca, de, br, us-ca, …: about 10 a quarter) on AWS spot or Hetzner Cloud on demand (CPX62/CCX43, `docs/OPERATIONS.md`) | about $2–5 |
| **Total** | **about $3–6 cash** |

Stopping AWS entirely: `infra/aws/teardown.sh --keep-cache` (`docs/OPERATIONS.md`).

## When a refresh fails

Andrew gets **one ntfy note** per run (`homelab-andrew`), listing each region that failed and the
check that stopped it, with a link to the run. The region stays on its live version and is held
for 7 days, then tried again. Each failing region also has one open GitHub issue labelled
`refresh` ("Data refresh failing: <id>"; a later failure comments on it, the next success closes
it). A later session finds it there, in `hah refresh status` (a `FAILED` line
per region, from `ops/refresh-state.json`) and in the run's log; fix the cause (a feed URL, a pin,
an expired key), then run it by hand (`gh workflow run refresh.yml -f regions=<id>`), which
ignores the hold.

## January 2027 (the first real run)

Andrew's choice (2026-12-13): **backfill and split.** The 31 live versions that a saved cloud
build made (at, br, ca, ch, cl, ee, es, fr, hk, it, lu, mx, nz, pl, pt, se, sg and 14 US states)
had their step metadata added to R2 on 2026-12-13 (`scripts/backfill_build_meta.py`, paired by
the run that published each version). They refresh timetables only, on runners. The other 49
(published from the Mac, or before saved builds) have nothing to start from and get whole
refreshes on AWS (about $15 of credits). Timetables come due from 6 January (30 days after the
7–11 December builds). **The schedule starts all of it by itself**, the 49 AWS rebuilds included:
up to 12 timetable and 6 whole refreshes a day, so the 80 are through by mid-January, about $15 of
credits in all (well under the $100 a month). Nobody needs to start anything; a session only
acts on a failure note.

## Region pages' facts

Each region's pre-rendered page describes its data from a snapshot of the published manifests
(`app/src/seo/regions.json`). A refresh that changes what a region offers (a homes source, a way of
travelling) makes it stale. The nightly live checks fail when it does (`src/seo/regions.live.test.ts`);
the fix is `cd app && npm run region-snapshot` and a PR.
