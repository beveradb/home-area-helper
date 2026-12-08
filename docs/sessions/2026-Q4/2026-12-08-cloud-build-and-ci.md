# Builds off the Mac (`hah cloud` on AWS) and a leaner CI — 2026-12-08

**Project:** home-area-helper (homearea.info)   **Branch/commit:** main (PRs #87, #88)   **Status:** both merged; `lu/2026-12-08b` published from a cloud builder; Canada as one region next (waits on the indices session's CIMD PR)

## Summary
Andrew asked for two things: proceed with `docs/handoff/2026-12-08-cloud-build-pipeline-handoff.md`,
and make CI cheaper. Docs-only PR #86 had waited about 6 minutes for every job, including the
end-to-end suite, and its Playwright install took 3m20s. CI now runs only what a change touches. Big regions now build
and publish on one-off AWS spot instances paid from the Nomad Karaoke account's credits.

## Andrew's decisions (2026-12-08)
- **Nothing out of pocket.** Use the AWS Activate credits in the Nomad Karaoke account
  (790139457751; $5,000, until 2028-10-31), **at most $100 a month** of them while building. Make it
  easy to delete everything homearea has there in a few months, when the pipeline no longer runs
  regularly.
- **Hosting stays as close to free as possible** (Cloudflare only). "A bit of Cloudflare spend during
  this build period (now and the next couple of months)" is fine.
- **R2 writes past $5 this month: publish anyway.** The US-states night's 1.95 M uploads put December
  at about $4.30 of Class A operations.

## What changed
- **CI (PR #87).**
  - **Path filter:** a `changes` job (dorny/paths-filter) runs each job only when its folders change.
    A docs-only PR runs none. End-to-end runs only for app runtime, engine or package changes.
  - **Playwright:** runs in `mcr.microsoft.com/playwright:v<lockfile version>-noble`, with 4 workers.
  - **Deploy:** `deploy.yml` deploys only when the site differs from the commit Cloudflare Pages
    serves (`.github/scripts/site-changed.sh`, against the last *successful* production deploy),
    then starts `live-checks` itself (`gh workflow run`).
  - **Main pushes:** a push to main also runs the app's jobs whenever the site differs from what is
    live, so a docs push that cancelled an app commit's CI can't ship untested code.
  - **Measured:** end-to-end went from 5m42s to 2m24s. #88 (pipeline and docs only) ran just the
    pipeline job, and its merge deployed nothing.
- **`hah cloud` (PR #88).** `infra/aws/homearea-build.yaml` is one stack holding everything:
  - the S3 cache and results bucket;
  - the ECR image repository;
  - the builder role and launch template: Graviton, AL2023, no inbound;
  - the `homearea-operator` user (key in `~/Projects/beveradb/.envrc` as `HAH_AWS_*`);
  - a $100 monthly budget emailing Andrew.

  Around it:
  - **Scripts:** `deploy.sh` creates or updates the stack; `teardown.sh` deletes everything.
  - **Image:** `pipeline/Dockerfile` (GDAL 3.13.3, osmium, tippecanoe, pmtiles, rclone, uv).
  - **Builder:** `pipeline/cloud/builder.sh` is the builder's user data.
  - **Commands:** `hah cloud build|run|logs|status|stop|fetch|cache|secrets|cost`.
  - **Publishing:** `hah publish` now switches `regions.json` with an R2 conditional write
    (`If-Match` on the ETag read), so cloud and Mac publishes can't drop each other's region. The
    folder lock is unchanged; the indices session was told first.
- **Pipeline fixes found by the first fresh-cache runs:** `basemap` assumed `cache/basemap/` existed,
  and `stage()` hard-linked across two container mounts (EXDEV). Both now have tests.
- Docs: `OPERATIONS.md` ("Building in the cloud", with the comparison of options; "Deploying the
  app"), `ADDING-A-REGION.md` ("Building a big region"), `TESTING.md`.

## Numbers
| | |
|---|---|
| Options compared | AWS spot on credits ($0 cash, about $10–20/month of credits); Hetzner Cloud (€12–18/month cash); GitHub `ubuntu-latest` (free, too small for France or Canada: 16 GB RAM, about 14 GB of disk); Hetzner AX42 (€99/month); hf1/hf2 (Celeron, 7–15 GB RAM: no) |
| Builder | m6gd/m7gd/m8gd .2xlarge (32 GB) or .4xlarge (64 GB) spot, about $0.09–0.56/h; us-east-1 (eu-west-1's vCPU quota is 5) |
| First image build | 74 s on the builder; later runs pull it in about 14 s |
| `lu` from launch to published | 4m16s (build 3m; upload 72 s); validation 32/32 counts against live |
| R2 bucket | 32.6 GB, 1.78 M objects (Cloudflare API, 2026-12-08) |
| Credits | AWS Activate $5,000 to 2028-10-31; the account's other use is about $10–100/month |

## Learnings / gotchas
- **Running `site-changed.sh` locally made the shared repo shallow.** It does
  `git fetch --depth=1`, and every worktree shares one `.git`, so the other session's merges failed
  until it ran `git fetch --unshallow`. Run it only in CI.
- An IAM user's inline policies are capped at 2 KB; the operator's is a managed policy.
- `ghcr.io/osgeo/gdal:ubuntu-small-latest` is a GDAL dev build: pin a release.
- Spot capacity for the cheapest "d" types in us-east-1 is often short. The launcher walks down the
  list (cheapest first), and m8gd/m6gd usually start.
- The live checks after #87's deploy failed only on the listings contract. hf2 runs the indices
  session's listings 0.12.0 (catalogue `bf6164437cb8`) ahead of its app PR, so this clears when
  that PR merges.

## Open threads & next steps
- **Canada as one region `ca`** (the handoff's next goal). It builds on the indices session's CIMD
  change to `zones/ca.py` and `ca_province.py` (their PR, app 2.30.0), which should merge first.
  Tell that session before retiring `ca-on`; keep `/ca/on` working.
- **France, then Spain**, through `hah cloud` (`DATA-SOURCES.md`, "Researched on 2026-12-08, not yet
  shipped").
- Run `infra/aws/deploy.sh` again tomorrow (2026-12-09) so the `project` cost-allocation tag
  activates. Until then the budget and `hah cloud cost` show $0.
- The source cache in S3 holds only what `lu` needed. Sources made on the Mac (`make_nar_csv.py`
  output, manual downloads) go up with `hah cloud cache push`.

## Related docs
- `docs/handoff/2026-12-08-cloud-build-pipeline-handoff.md`, `docs/OPERATIONS.md`, `docs/ADDING-A-REGION.md`
- Previous: `docs/sessions/2026-Q4/2026-12-08-countries-overnight.md`, `docs/sessions/2026-Q4/2026-12-08-us-states.md`

## Afterwards: the cloud for every region, and the sources kept (2026-12-08, evening)
**Andrew:** use the cloud for all new regions, not the laptop's disk and connection. Keep all
source data on cheap cloud storage, so a rebuild of every region (say for a new feature) doesn't
download it all again.
- **Docs.**
  - `CLAUDE.md` and `ADDING-A-REGION.md` ("Where to build: in the cloud") now make `hah cloud` the
    way to build and publish. The Mac is for development only.
  - `hah cloud build <id> --corpus` also makes the search corpus on the builder.
  - `hah cloud fetch <run>` brings back the build and any files the run made in the repo. Tested
    with `lu`: the corpus came out byte-identical; build and corpus took 73 s.
- **Sources.**
  - The Mac's cache (80 GB: every source since the start, except some OSM extracts deleted after
    publishing for Norway, Sweden, Finland, Belgium, Czechia and New Zealand) is being copied to
    S3 `cache/` with `hah cloud cache push --all --max-bandwidth 4MB/s`, at about 5–6 hours. It
    never copies `.secrets/`: one token went up by mistake in the first minute and was deleted
    from S3 at once.
  - Every cloud run already syncs its downloads back.
  - `teardown.sh --keep-cache` copies the cache into its own Deep Archive bucket (100 GB: about
    $0.10 a month) before removing everything else.
- **Spot interruptions.** AWS took a builder back 8 minutes into making Canada's address files.
  A followed spot run now starts again on demand by itself, and `status` says `interrupted`. That
  also showed that on-demand launches had never worked: the launch template tagged a spot request
  that didn't exist. Fixed and tested.
- Canada's address CSVs (all ten provinces) are being made on an on-demand builder for `ca`.
