# Operations

## Where it runs

| Piece | Where | Cost |
|---|---|---|
| Site | Cloudflare Pages project `homearea` → `homearea.info` | free |
| Data | R2 bucket `homearea-data` → `data.homearea.info` (custom domain) | free tier (≤ 10 GB, egress free) |
| Edge cache | zone `homearea.info` cache rule "Edge-cache all region data on data.homearea.info" | free |
| Builds | Andrew's Mac (pipeline), GitHub Actions (app) | free |

All in the personal Cloudflare account: `hah publish` reads `CLOUDFLARE_API_TOKEN` and
`CLOUDFLARE_ACCOUNT_ID` from `~/Projects/beveradb/.envrc` (the repo's own `.envrc` doesn't load it:
`direnv exec ~/Projects/beveradb uv run hah publish <region>`), else `HAH_CF_TOKEN`/`HAH_CF_ACCOUNT`. Nothing runs on hf1/hf2.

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

## Refreshing data (monthly is plenty)

```bash
cd pipeline
rm ~/Projects/beveradb/hah-data-cache/osm/great-britain-latest.osm.pbf   # force a fresh OSM download
uv run hah build gb      # ends with `hah validate gb`; exits non-zero if a check fails
uv run hah publish gb   # validates again first, then uploads (Cloudflare env vars: see PIPELINE.md)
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

## Known limits

- Travel times are modelled (free-flow speeds × tuned peak factors), not live traffic.
- Public transport timetables are for one Tuesday, chosen at build time (`transit-meta.json`,
  `HAH_TRANSIT_DATE` to fix it). They age: rebuild `--only transit manifest` and publish at least
  every month or two, before the feeds' calendars run out (GB rail's covers about 3 months ahead).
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
| Alerts | ntfy topic `homelab-andrew`: a source blocked, a budget past 80%, all sources down |

It runs on hf2, not hf1, because `home-servers-config` says hf1 is saturated; both share the
home connection, so sources see the same residential address.

Redeploy after changing `listings/`, **from a checkout that includes `origin/main`**:

```bash
listings/deploy.sh     # refuses if HEAD is behind origin/main or listings/ has uncommitted changes
```

It rsyncs `listings/` to hf2, rebuilds the container, prints `/healthz`, then runs
`app/scripts/listings-contract.ts`: every region's requests, as the live app builds them, must be
taken by `POST /v1/check`, and `/healthz`'s `catalogue` must match this checkout's `filters.json`.
The live checks run the same script nightly and after every deploy, and alert on a mismatch. Two sessions working on
`listings/` at once must both merge `origin/main` before deploying: on 2026-12-05 a branch cut before
the home filters overwrote them on hf2 and every "Show homes" failed until it was redeployed from
main. The service must also be live before an app release that sends new request fields: it rejects
unknown fields with `400 bad_request`. Bump the image tag in home-servers-config
(`homefanless2/services/docker-compose.yml`) when the service's version changes.

Watching it: `ssh homefanless2local 'docker logs --tail 50 homearea-listings'` (one line per
lookup). `/healthz` shows each source as `ok`, `open` (blocked, backing off) or `budget`
(daily budget spent). A blocked source recovers by itself after 1 h, then 6 h, then 24 h;
don't work around a block. To stop everything: `docker compose stop homearea-listings`.
The site keeps working without it; only homes on the map go away.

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
