# Operations

## Where it runs

| Piece | Where | Cost |
|---|---|---|
| Site | Cloudflare Pages project `homearea` → `homearea.info` | free |
| Data | R2 bucket `homearea-data` → `data.homearea.info` (custom domain) | free tier (≤ 10 GB, egress free) |
| Edge cache | zone `homearea.info` cache rule "Edge-cache all region data on data.homearea.info" | free |
| Builds | one-off AWS builders (`hah cloud`, every region since 2026-12-08); the Mac for development only; GitHub Actions (app; timetable refreshes, `docs/REFRESH.md`) | AWS from the Nomad Karaoke account's credits (below); Actions free |
| Source cache | S3 `homearea-build-790139457751/cache/` (every source any build has used, kept) | about $0.023/GB-month of credits (100 GB: $2.30) |

All in the personal Cloudflare account: `hah publish` reads `CLOUDFLARE_API_TOKEN` and
`CLOUDFLARE_ACCOUNT_ID` from `~/Projects/beveradb/.envrc` (the repo's own `.envrc` doesn't load it:
`direnv exec ~/Projects/beveradb uv run hah publish <region>`), else `HAH_CF_TOKEN`/`HAH_CF_ACCOUNT`. Nothing runs on hf1/hf2.

## Building in the cloud (`hah cloud`, since 2026-12-08)

The Mac ran out of disk for France and Canada (handoff `docs/handoff/2026-12-08-cloud-build-pipeline-handoff.md`).
Big regions build on a one-off AWS instance that exists only while it builds.

**Andrew's decision (2026-12-08):** nothing out of pocket. Use the AWS Activate credits in the
Nomad Karaoke account (790139457751: $5,000, valid until 2028-10-31), burning **no more than $100
a month** of them. Everything homearea has there must be easy to delete in one go once the
pipeline stops running regularly. Ongoing hosting stays on Cloudflare and as close to free as
possible. Cloudflare spend during the build-out months is fine.

**Options compared** (prices checked 2026-12-08; about 35 build-hours a month):

| Option | Cost a month | Biggest build | Why not / why |
|---|---|---|---|
| **AWS spot on the Activate credits** (chosen) | about $10–20 of credits, $0 cash | anything (64 GB RAM, 474–950 GB NVMe) | free to Andrew; everything sits in one stack, so teardown is one script |
| Hetzner Cloud on demand (CPX62/CCX43) | about €12–18 cash | anything | cheapest cash option; but it is cash |
| GitHub `ubuntu-latest` (public repo) | $0 | up to about the Netherlands (16 GB RAM, about 14 GB of free disk, 30–45 GB after deleting toolchains) | too small for France or Canada; no cache between runs beyond 10 GB |
| Hetzner AX42 dedicated | €99 + €49 setup | anything | always on |
| hf1/hf2 home servers | $0 | no | Celeron, 7–15 GB RAM; hf2 runs the listings service |
| Mac + external disk | a disk | Mac's RAM (36 GB) | keeps Geofabrik's per-IP throttle and ties up the Mac |

**What it is.** Stack `homearea-build` (`infra/aws/homearea-build.yaml`, us-east-1: eu-west-1's
vCPU quota is 5) holds all of it, tagged `project=homearea`:
- the S3 bucket `homearea-build-790139457751`: `cache/` (the source cache), `out/<run>/` (builds,
  kept 30 days) and `runs/<run>/` (log and status, 90 days);
- the ECR repository `homearea-pipeline`: the image from `pipeline/Dockerfile`. A builder builds it
  when the hash of the Dockerfile and lockfile is new, then pushes it;
- a launch template for Amazon Linux 2023 on Graviton, with a role that can only reach that bucket,
  that repository and `/homearea/` parameters, and a security group with no inbound rules;
- the IAM user `homearea-operator`, used by `hah cloud` (`HAH_AWS_ACCESS_KEY_ID` /
  `HAH_AWS_SECRET_ACCESS_KEY` in `~/Projects/beveradb/.envrc`);
- a budget, `homearea-builds`: $100 a month, credits not counted, emails at 50%, 90% and a forecast of 100%.

A run (`pipeline/cloud/builder.sh`, the instance's user data):
1. The instance (spot by default, the cheapest of several Graviton "d" types) mounts its NVMe.
2. It checks out the **pushed** commit and pulls or builds the image.
3. It syncs `cache/` down and runs the commands in the image, with `/homearea/env/*` from SSM as
   the environment.
4. It syncs new sources back up, saves `pipeline/out/<region>` as `out/<run>/<region>.tar.zst`, and
   powers off. The instance then terminates.

A run never outlives `--max-hours` (default 6).

```bash
cd pipeline   # every command: direnv exec ~/Projects/beveradb uv run hah cloud …
hah cloud build lu                      # follows the log to the end; the build stays in S3
hah cloud build ca --publish            # validate + publish to R2 (conditional regions.json write), then live checks
hah cloud fetch <run>                   # the build into pipeline/out, for the corpus or `hah serve`
hah cloud run -- "uv run hah build fr --only zones && uv run python scripts/x.py"
hah cloud status | logs <run> -f | stop <run>
hah cloud cache push ca/nar             # sources made on the Mac (converter scripts, manual downloads)
hah cloud secrets push DATAFORDELER_API_KEY   # anything a build reads from the environment
hah cloud cost                          # this month, by service (tagged costs lag a day)
aws ssm start-session --target <instance-id>  # a shell on a running builder (Session Manager plugin)
```

Options:
- `--size small`: 32 GB RAM, for states and small countries.
- `--on-demand`: when a spot interruption would hurt, e.g. a multi-hour build. It costs about 2–3 times as much.
- `--cache <folders>`: sync less than the whole cache.

**Publishing from two places.** `hah publish` switches `regions.json` with a conditional write
(`If-Match` on the ETag it read; `update_index` in `publish.py`). If anyone wrote in between, it
reads the list again and retries, so a cloud publish and a Mac publish can't drop each other's
region. The folder lock (`HAH_PUBLISH_FLIP_LOCK`) still works on the Mac.

**The source cache is kept.** Every run syncs what it downloaded back to `cache/`. The Mac's own
cache (`~/Projects/beveradb/hah-data-cache`: every source used before 2026-12-08, 80 GB) was copied
up on 2026-12-08 with `hah cloud cache push --all --until-done --max-bandwidth 4MB/s` (run it
under `nohup`). It waits out disconnections and passes again until one is clean; its log is
`~/.cache/hah-cloud/cache-push.log`. Rerun it if a Mac build ever adds something: it sends only
what S3 lacks, never `.secrets/`. To pause it, `pkill -f "cache push --all"` and
`pkill -f "aws s3 sync"`; to resume, start it again. Some OSM extracts had
already been deleted from the Mac after publishing (Norway, Sweden, Finland, Belgium, Czechia,
New Zealand and others). They are fetched fresh on their next build. A rebuild of every region
re-downloads nothing else. `cache/` replaces a file when a run re-downloads it (a refresh); there
are no older copies.

**Retiring a region** (one replaced by another: Ontario by Canada): `hah retire <id>` takes it
out of `regions.json` (a conditional write); its files stay in R2 for open tabs unless `--purge`.

**Known:** `hah publish` and `hah retire` log "cache purge failed: Authentication error". The
token can't purge the zone's cache. `regions.json` then goes live within its 5-minute cache life.

**Removing it all** (when the pipeline no longer runs regularly). With the Nomad Karaoke admin key
(`NOMAD_AWS_*` in `~/Projects/nomadkaraoke/.envrc`), run `infra/aws/teardown.sh`. It terminates
builders, empties the bucket, deletes `/homearea/` parameters and the operator's keys, then deletes
the stack. **`teardown.sh --keep-cache`** first copies `cache/` server-side into its own bucket,
`homearea-archive-790139457751`, as S3 Deep Archive: 100 GB costs about $0.10 a month, pennies on
the credits until 2028-10-31. To use it again:
1. Run `deploy.sh`.
2. Restore the objects with `aws s3api restore-object` (Bulk: 12–48 hours, about $0.0025 per GB).
3. `aws s3 sync s3://homearea-archive-…/cache/ s3://homearea-build-…/cache/`. The site and its data stay on Cloudflare and are unaffected. `infra/aws/deploy.sh`
recreates the stack, after which the cache refills on the first builds.

## Deploying the app

Merging to `main` runs CI; when it passes, `.github/workflows/deploy.yml` runs `vite build` and
`wrangler pages deploy app/dist --project-name homearea`. The repo secret
`CLOUDFLARE_API_TOKEN` is an account token limited to **Pages Read/Write** ("homearea.info
GitHub Actions Pages deploy"); `CLOUDFLARE_ACCOUNT_ID` is the personal account.

CI runs only the jobs a change touches (`ci.yml`'s `changes` job: a docs-only PR runs no tests;
the end-to-end suite runs only for app, engine or dependency changes, in Playwright's own container
image). `deploy.yml` compares the commit with the one Cloudflare is serving and deploys only when
something the site is built from changed (`app/`, `engine/`, the package files, listings'
`filters.json`); only a real deploy starts the live checks. **Actions → deploy → Run workflow**
always deploys.

Manual deploy: `npm run build -w app && wrangler pages deploy app/dist --project-name homearea --branch main`.

## Refreshing data (automatic, since 2026-12-13)

`.github/workflows/refresh.yml` keeps every region current with no one present: timetables
monthly on free GitHub runners (from the live version), whole rebuilds quarterly on AWS
(`hah cloud build --fresh`), each published only if it passes `hah validate` and `hah plausible`;
a failure pushes one ntfy note and the live version stays. **`docs/REFRESH.md` is the guide**:
cadence, costs now and after the credits, what can't refresh by itself, secrets, how to stop it.

```bash
cd pipeline
uv run hah refresh status                 # every live region's data age; what is due
uv run hah refresh plan                   # what today's run would do
gh workflow run refresh.yml -f regions="lu us-vt" -f kind=transit   # now, by hand (publish=false: check only)
gh workflow disable refresh.yml           # stop it
```

By hand, a whole refresh of one region: `hah cloud build gb --fresh --publish --next-free-version`.
`--fresh` leaves OSM, the basemap cuts and every timetable out of the builder's cache, so they
are downloaded again (deleting only `osm/<x>-latest.osm.pbf`, the old recipe, changed nothing:
builds read the clipped copy). A timetable-only refresh by hand, on any machine with the R2 token:

```bash
uv run hah refresh restore lu             # the live version into pipeline/out/lu (needs its *-meta.json)
HAH_CACHE=$(mktemp -d) uv run hah build lu --only transit manifest   # an empty cache: every feed fresh
uv run hah publish lu --next-free-version
```

### Validating a build

`uv run hah validate gb [--out DIR] [--against URL]` checks a build before it ships. A full
`hah build` runs it at the end, and `hah publish` runs it first and refuses a build that fails
(`--skip-validate` overrides either, only when you're sure). Each line says PASS, WARN, FAIL or
SKIP, with numbers; any FAIL exits 1. It exists because on 2026-12-02 a build silently lacked
every street with no house numbers, and nothing noticed.

1. **manifest**: matches the schema; every file and template it names (`{key}`, `{outward}`,
   `{cell}`, road tiles, glyphs, sprite) has files; every find/addr key has its shard and vice
   versa; PMTiles files open and have their layers (`zones`, `walk`; the basemap's earth, water,
   roads, places).
2. **counts**: the build's counts (postcodes, names, rows filed per search index, streets
   with no numbers, road tiles/nodes/edges, zones per nation, walkability POIs, ...) are
   written to `counts.json`, which is published with the build, and compared with the live
   version (`--against`, default `https://data.homearea.info`). A drop of more than 10% fails
   (`--max-drop 0.25` to allow more), a rise of more than 10% warns (`--max-rise`). Versions
   published before `counts.json` existed are compared on their manifest and find/addr key files
   only. A region that isn't live yet, or no network (`--offline`), skips this check.
3. **shards**: the three largest find, addr, names and pc shards; fails above 3 MB
   (`--max-shard-mb`). The app downloads a whole shard per word typed.
4. **places**: the places in `pipeline/hah/known_places.json` are looked up the way the app
   does (`leaves()`/`rows()` in `app/src/geocode.ts`) and must be there. Add a line when a search
   that should work didn't.
5. **sizes**: no published file over 500 MB (publish would refuse it after the upload started).
6. **transit feeds** (since 2026-12-09):
   - Fails when a feed holding 5% or more of the region's stops has no service on the day.
   - Fails when under 90% of all feeds' stops are served.
   - Each feed's connections go into `counts.json` (`transit.feed.<id>`). A feed that carried 2%+
     of the live version's connections and now carries none fails. One that lost over half warns.
   - It warns when feeds couldn't be read, or when the day is inside under 90% of the feeds' own
     dates.
   - Builds before 2026-12-09 didn't record each feed's stops; they only warn until `transit` is
     rebuilt.
7. **shortfalls**: a step that did less than it could. Today that's address rows inside the region
   that didn't read (no number or street): under 50% fails, under 80% warns.
8. **replaced**: a region that replaces another (`REPLACES` in its module: Canada for Ontario)
   must hold at least what the other's last version did, count by count.

### Is the answer believable? (`hah plausible`)

`uv run hah plausible <region>` runs real searches on the build with the app's own engine
(`engine/scripts/plausible.ts`). `hah publish` runs it after `hah validate` and refuses to publish
on anything that blocks. It writes `plausible.json` and the sanity sheet `plausible.md` into the
build, and both are published with it. Read the sheet before calling a region done. It needs Node:
the cloud image has it, and the engine's packages install on first use.

- **Targets:** the region's 5 biggest towns, from GeoNames (`engine/plausible/towns.json`). A new
  region whose id isn't a country code or `us-xx` needs a line in `REGION_PLACES`
  (`engine/plausible/checks.ts`), or it fails with "no towns".
- **What blocks:** any FAIL, and any WARN nobody accepted. The rules are in `docs/TESTING.md`,
  "Plausibility".
- **Accepting a warning:** give a reason. For one publish:
  `hah publish <id> --accept "measure-varies@Berlin=GISD is one value per municipality"`, or
  `hah cloud build <id> --publish --accept …`. For good: `pipeline/hah/plausible_accepted.json`,
  by region. A rule name alone (`measure-varies`) covers every town. Accepted warnings are
  recorded in `plausible.json`, and the engine-PR run honours them. A FAIL can't be accepted:
  fix the build.
- **Skipping it** (`--skip-plausible`) is for an emergency only.
- **On engine PRs**, CI runs it over every live region. Findings listed in
  `engine/plausible/baseline.json` are known data problems and don't block; new ones do. After
  fixing a region, rewrite the baseline:
  `cd engine && npx tsx scripts/plausible.ts --all --towns 2 --baseline plausible/baseline.json --write-baseline plausible/baseline.json`.

A WARN on a count that rose is expected after a deliberate change (more data, a new index): read
it, then publish. A FAIL on a drop needs a reason before you publish over it.

Deprivation indices change every few years (IoD ~5 years; SIMD 2026 is due): update the
source URL in `regions/gb.py`, re-run `build gb --only zones manifest`, publish.

Versions are named by build date; publishing refuses to overwrite a version that already exists
in R2 (versioned files are cached as immutable). For a second publish on the same day pass
`--version 2026-11-28b`. Two versions are kept (the live one and the previous, for rollback;
`KEEP_VERSIONS` in `publish.py`, Andrew's choice on 2026-12-04), so pages opened before a publish keep working;
if a search fails because its data was pruned, the app tells the user to reload.

**A new region's first publish**: `uv run hah publish us-xx --no-live-checks`, then merge the
app's PR at once. Publishing normally starts the live checks, which run main's tests; until the
PR is merged, main's tests don't know the new region (and may count the regions), so they would
fail and alert. The deploy of the merged PR starts them with the new tests.

**Rollback**: `uv run hah rollback gb` points `regions.json` back to the previous version.

## Checking health

```bash
curl -s https://data.homearea.info/regions.json | jq .
curl -sI https://homearea.info | head -3
cd app && npx playwright test e2e/prod.spec.ts --config playwright.prod.config.ts   # smoke test production
```

**Live checks** (`.github/workflows/live-checks.yml`) run nightly, after a deploy, after a publish and
after a data refresh. Its concurrency group keeps one run going and **one pending**: a later dispatch
(a deploy, another publish) replaces a pending one, and the replaced dispatch's `reason` is lost. The
run that goes ahead still checks the same live site and data, so nothing goes unchecked, but an alert
names the trigger of the run that went ahead, not of every dispatch before it. Read the run list
(`gh run list -w live-checks.yml`) to see what asked when.

## Known limits

- Travel times are modelled (free-flow speeds × tuned peak factors), not live traffic.
- Public transport timetables are for one Tuesday, chosen at build time (`transit-meta.json`,
  `HAH_TRANSIT_DATE` to fix it). They age: the refresh rebuilds them monthly (`docs/REFRESH.md`).
- Portal links (measured 2026-11-28 in Chrome, central Peterborough, rentals):

  | Portal | 4 km square | same, city centre cut out (keyhole) | 438-vertex ring, ~2.7 KB URL |
  |---|---|---|---|
  | Zoopla | 223 | 153 (hole honoured) | 293 |
  | OnTheMarket | 295 | 213 (hole honoured) | 340 |
  | Rightmove | 348 | 348 (hole ignored) | 394 |

  Polylines are simplified to ≤ 3,500 URL-encoded characters. Zoopla's page text contains a
  stale "0 results" string; its real count is the "N of M" badge on the map. Re-check these
  if a portal changes its URL scheme.
- Deprivation deciles are relative within each nation.

## Listings service (`listings/`)

Homes for sale or to rent inside a polygon, for regions whose portals take no drawn area
(design: `docs/superpowers/specs/2026-11-30-listings-service-design.md`; service notes:
`listings/README.md`).

| Thing | Where |
|---|---|
| Public address | `https://listings.homearea.info` (HomeFanless2 Cloudflare tunnel → `http://homearea-listings:8080`) |
| Host | hf2 (`ssh homefanless2local`), Compose project `/home/andrew/services`, container `homearea-listings`, volume `homearea-listings-data` (SQLite cache and counters) |
| Secrets | `/home/andrew/services/homearea-listings.env` on hf2 (mode 600, not in git): `TURNSTILE_SECRET`, `SESSION_KEY`, `NTFY_TOKEN`, `RENTCAST_KEY` (set 2026-12-01 from `RENTCAST_API_KEY` in the Mac clone's git-ignored `.envrc`), `PROXYEMPIRE_PROXY` (from `PROXYEMPIRE_PROXY_ONE`) and `FIRECRAWL_API_KEY` (both set 2026-12-06; listings `transport.py`) |
| Human check | Cloudflare Turnstile widget "homearea listings" (personal account). Site key `0x4AAAAAAGaPe-iw1hojtmwr` (public); hostnames `homearea.info`, `localhost`, `127.0.0.1` |
| Alerts | ntfy topic `homelab-andrew`, only for something to do ("What reaches Andrew's phone" below) |

**Email alerts** (`hah_listings/alerts.py`, from listings 0.29.0; README "Email alerts"). Turned on by
`HAH_LISTINGS_ALERTS_ENABLED=1` in the env file, which also needs `POSTMARK_TOKEN` (the Postmark
server "homearea alerts", id 21380947, in account `homearea` / admin@homearea.info, which Cloudflare
Email Routing forwards to Andrew's Gmail; every credential in the Mac clone's `.envrc` as
`POSTMARK_*`). Sender `alerts@homearea.info`: DKIM `20261214034043pm._domainkey` and Return-Path
`pm-bounces` (shared with Andrew's personal Postmark account) on homearea.info, verified; DMARC there is
`p=reject`, so a broken signature drops every alert silently: check one real email's headers after any
DNS change. Postmark's bounce/spam webhook posts to `https://listings.homearea.info/v1/alerts/postmark`
(basic auth `postmark` / `ADMIN_TOKEN`). The daily run starts with the service (every 10 minutes it sends
what is due; each pool from 07:00 in its zone). ntfy: "Alert email failed" (Postmark refused; once a day),
"Alert run failed", "Alerts short of budget" (an alert's area not filled 3 days running). To stop
everything: set `HAH_LISTINGS_ALERTS_ENABLED=0` and restart; alerts stay stored and resume when turned on.
To see them: `/healthz` → `alerts`, or `sqlite3` on the volume (`alerts`, `alert_cells`, `alert_seen`).
Postmark: free developer tier (100 emails a month); expect its $15 Basic plan once slots fill.

It runs on hf2, not hf1, because `home-servers-config` says hf1 is saturated; both share the
home connection, so sources see the same residential address.

Redeploy after changing `listings/`, **from a checkout that includes `origin/main`**:

```bash
listings/deploy.sh     # refuses if HEAD is behind origin/main or listings/ has uncommitted changes
```

It rsyncs `listings/` to hf2, rebuilds the container, prints `/healthz`, then runs
`app/scripts/listings-contract.ts`: every region's requests, as the live app builds them, must be
taken by `POST /v1/check`, and `/healthz`'s `catalogue` must match this checkout's `filters.json`.
The live checks run the same script nightly and after every deploy, and alert when a request is
refused. A different catalogue whose service takes every request main's app sends is only a
warning: that is a branch deployed ahead of its merge, as the rule asks (since 2026-12-09, when the
Estonia and Mexico sessions' windows each turned every live check red). Two sessions working on
`listings/` at once must both merge `origin/main` before deploying: on 2026-12-05 a branch cut before
the home filters overwrote them on hf2 and every "Show homes" failed until it was redeployed from
main. The service must also be live before an app release that sends new request fields: it rejects
unknown fields with `400 bad_request`. Bump the image tag in home-servers-config
(`homefanless2/services/docker-compose.yml`) when the service's version changes.

Watching it: `ssh homefanless2local 'docker logs --tail 50 homearea-listings'` (one line per
lookup). `/healthz` shows each source as `ok`, `open` (blocked, backing off) or `budget`
(daily budget spent). A blocked source recovers by itself after 1 h, then 6 h, then 24 h;
don't work around a block.

Does each source still return homes? (`hah_listings/health.py`, from 0.27.0.) Once a day per source
(RentCast once a week: it is metered), the service checks: if visitors got homes from the source in
that time, that is the answer and nothing is asked; otherwise it looks up one cell at a busy spot
(`PROBES`, a city centre per source) under the visitor's rules (the source's lock, pace, budget and
breaker), charging no visitor's quota and writing nothing to the cache, so a probe can't replace the
cell a region's first source filled. A blocked, out-of-budget or busy source is left alone (`paused`);
if it is blocked or spent and has given no one homes in a day, that counts as failing.
No checks between 06:00 and 07:30 UTC, while the live checks' contract run uses the sources.
A failed check is tried again every three hours. `/healthz` → `health` gives each source's `state` (`ok`,
`failing`, `paused`, `unchecked`), `via` (`visitors` or `probe`), `homes` and `checked`. State is kept
in the database (tables `health`, `source_down`, `region_down`), so a restart neither repeats nor forgets a check. A new source
needs a `PROBES` entry (`tests/test_health.py` fails without one). Off with
`HAH_LISTINGS_HEALTH_CHECKS=0`, and always off in development mode. To stop everything: `docker compose stop homearea-listings`.
The site keeps working without it; only homes on the map go away.

**What reaches Andrew's phone** (from 0.30.0, 2026-12-25: refusals were pushing him most evenings).
A push means there is something to do:
- **No homes: <regions>**: no source has returned homes there (or none to buy, or to rent) for a day.
  One push, naming every region it covers; not again until they have worked in between.
- **Transport unavailable**: Firecrawl refused our key or credits. Once a week.
- Email alerts failing, TravelTime's cap, and new feedback, as described in their own sections.

A source that fails for three days gets one GitHub issue, "Homes source not working: …", labelled
`broken`, whether or not others cover for it; the service comments and closes it when the source
returns homes. Everything shorter (a refusal, an hour's pause, a budget at 80%, every source paused
at once, a recovery) is only in the log and on `/healthz`.

"Report a problem" (`hah_listings/feedback.py`, from 0.28.0): `POST /v1/feedback` turns the app's form
into a GitHub issue in `beveradb/home-area-helper`, labelled `feedback` plus `broken` or `idea`, and
pushes "Feedback #N" to ntfy. Turnstile (a token is used once), 3 an hour and 10 a day per address, 50 a
day for everyone, 16 kB. Emails and phone numbers are taken out of the message (the repo is public); a
contact the person gives never goes in the issue: it is in the ntfy push and in the `feedback` table
(`issue`, `contact`; kept 90 days). Needs `GITHUB_FEEDBACK_TOKEN` in `homearea-listings.env` (a
fine-grained token, Issues read/write on this repo only); without it the form says to email
feedback@homearea.info.

Verified 2026-11-30: a real Turnstile token from a page on `localhost` got a session, and
lookups for a Charleston polygon with a hole returned 29 homes for sale (filtered to under
$900k and 2+ beds) and 87 rentals from Redfin, none in the hole or outside, in 6–8 s uncached.

## Asset caching (incident 2026-12-01)

Cloudflare Pages answers a request for a file that doesn't exist with the app's HTML page
(the single-page fallback). `_headers` used to mark everything under `/assets/` as
`immutable` for a year. Right after the 2.4.0 deploy, a request for the new script reached
Pages a moment before the file was live; the HTML answer was cached under the script's
address at Cloudflare's edge, and browsers hitting that copy got a blank page ("Expected a
JavaScript module script but the server responded with text/html").

What fixed it and what prevents it:
- Purged the edge cache for the host (below). Do this first if it ever recurs.
- `_headers` no longer sets a cache lifetime for assets; Pages' default (`max-age=0,
  must-revalidate` with an ETag) revalidates, so a wrong answer cannot stick. A test in
  `app/src/csp.test.ts` guards it.
- Asset file names carry the app version (`index-2.4.1-<hash>.js`), so every release has
  fresh addresses.

Purge the site's edge cache (personal Cloudflare token):

```bash
ZONE=$(curl -s -H "Authorization: Bearer $PERSONAL_CLOUDFLARE_API_TOKEN" \
  "https://api.cloudflare.com/client/v4/zones?name=homearea.info" | jq -r '.result[0].id')
curl -s -X POST -H "Authorization: Bearer $PERSONAL_CLOUDFLARE_API_TOKEN" -H "Content-Type: application/json" \
  "https://api.cloudflare.com/client/v4/zones/$ZONE/purge_cache" -d '{"hosts":["homearea.info"]}'
```

After a deploy, check the script really is a script:
`curl -sI https://homearea.info/$(curl -s https://homearea.info/ | grep -o 'assets/index-[^"]*\.js') | grep -i content-type`
