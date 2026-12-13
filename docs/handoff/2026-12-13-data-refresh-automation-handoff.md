# Handoff: automate the data refresh, as cheaply as can last — 2026-12-13

Lane **A** of three parallel sessions. Read `2026-12-13-coordination.md` first: it says which
files are yours, and how to report to the lead session.

## The goal

Keep all 80 regions' data current **without Andrew or a session doing it by hand**, at the lowest
ongoing cost, on a path that still works when the AWS credits end (Nomad Karaoke's Activate
credits: $5,000, valid until **2028-10-31**, ≤ $100 a month). The repo is **public**, so GitHub's
standard Linux runners are free and unmetered (4 vCPU, 16 GB RAM, about 14 GB free disk, 30–45 GB
after deleting preinstalled toolchains; 6 h a job; 10 GB of Actions cache per repo). Use them
wherever a region fits; use AWS builders where it doesn't. Design for the day the credits run out:
say what would cost cash then, and how much.

## Andrew's decisions (2026-12-13)

- **Publish unattended.** A refresh that passes `hah validate` and `hah plausible` publishes with
  no human step (consistent with his 2026-12-09 plausibility call: "i don't want to be in the
  loop"). A region that fails or is held pushes **one** ntfy note to `homelab-andrew`
  (`~/.claude/rules/notifications.md`; read the recipe first), and the live version stays.
- Keep using the Nomad Karaoke AWS account for builders as needed; GitHub Actions instead of it
  (or as well) wherever it works. Running costs as low as possible; cash only with his OK.
- Standing rules that still apply: sources kept in the cache, never deleted after a publish
  (`CLAUDE.md`); R2 ≤ about $5 a month, two versions kept per region (memory
  `homearea-next-ten-decisions`); no harvest longer than an hour per region (memory
  `homearea-no-long-harvests`); TravelTime: ask before any call.

## Where things stand

- **Today's refresh is manual**: `docs/OPERATIONS.md`, "Refreshing data" and "Building in the
  cloud". `hah cloud build <id> --publish` on a one-off AWS spot builder (`pipeline/hah/cloud.py`,
  `pipeline/cloud/builder.sh`, stack `infra/aws/homearea-build.yaml`); source cache in
  `s3://homearea-build-790139457751/cache/` (about 134 GB); builds kept 30 days in `out/<run>/`.
- **Gates already exist**: `hah validate` (compares with the live version) and `hah plausible`
  (real searches from each region's biggest towns; accepts in `pipeline/hah/plausible_accepted.json`,
  baseline `engine/plausible/baseline.json`). `hah publish` writes `regions.json` conditionally
  (ETag) and starts `live-checks.yml`.
- **What goes stale, and how fast** (gather the full list; this is the start):
  - **Timetables first.** Pinned to Tuesday **2026-12-15** because city feeds end 2026-12-31:
    pt, ee, mx, cl, pl, br, fr, es, de (and US states' Tuesday is 12-15 too). Italy read
    2026-12-10 (Trenitalia's winter file was provisional). Per-year constants: `GTFS_YEAR` in
    `regions/ch.py`, `MVO_YEAR` in `regions/at.py` (change each December). ARTESP's URL (Brazil)
    changes with each file. GB rail covers about 3 months ahead.
  - Which feeds refresh themselves: `Feed.max_age_days` (Mobility Database mirrors, US agencies'
    own feeds, Flix) re-download after 7 days; **most other countries' feeds are read as cached
    forever**, and derived feeds (Victoria's inner zips, EMT Madrid, Hong Kong's trams) need their
    parent refreshed and re-derived (`2026-12-10-live-checks-and-transit-gaps.md`).
  - OSM extracts (roads, walkability, names): less urgent, quarterly is likely plenty.
  - Addresses, indices: yearly or on publication (SIMD 2026 is due; see `docs/roadmap/07-hardening.md`).
  - A timetable "for one Tuesday" doesn't break when it ages; it drifts. Decide the cadence per
    layer, not one monthly full rebuild of everything.
- Lessons on running builds: spot reclaims are common (use on-demand for a step that keeps being
  reclaimed); a retry checks out the **latest pushed** commit; `--from` layers runs and can bring
  back stale files; `--cache "<cc> transit/<cc> …"` syncs only a region's slice (the whole cache is
  6–9 min a run); republishing words needs `zones-meta.json` (only from a zones step). All in
  `docs/sessions/2026-Q4/` (12-08 … 12-11) and `docs/ADDING-A-REGION.md`.

## What to work out (bring numbers to Andrew before building the expensive parts)

1. **The inventory**: per region, each layer's source, how it changes, its age now, and the
   cheapest rebuild that refreshes it (e.g. `--only transit manifest` against a saved build, or a
   full build). A table in `docs/OPERATIONS.md` or a new `docs/REFRESH.md`.
2. **Where each rebuild can run**: which regions/steps fit a GitHub runner (RAM, disk, 6 h), which
   need AWS. Measure, don't guess: try a small region (lu, ee, us-vt) end to end on Actions.
3. **The cache problem.** A GitHub runner reading the S3 cache pays AWS data-transfer-out
   (first 100 GB a month free account-wide, then about $0.09/GB; paid from credits now, cash later).
   Options to cost: move or mirror the source cache to **R2** (no egress fees, about $0.015/GB-month:
   134 GB ≈ $2/month, which competes with the $5 R2 budget: ask Andrew), fetch sources fresh from
   publishers on the runner (Geofabrik throttles per IP), Actions cache (10 GB), or keep big
   regions on AWS. Also how saved builds (needed for partial rebuilds) are kept.
4. **After the credits** (2028-10-31): what the steady state costs in cash with your design, and
   the cheapest fallback for the big regions (the OPERATIONS table compared Hetzner on demand at
   about €12–18 a month). Write it down; it's the decision Andrew will face.
5. **Scheduling and orchestration**: a scheduled workflow (cron) that decides what is due, runs
   it (Actions job or `hah cloud` from Actions with the operator keys as repo secrets), gates,
   publishes, and alerts. Secrets in GitHub (`gh secret set`) must be named in the docs; never
   print them. Concurrency: one publish per region at a time.

## Deliverables

- A refresh that runs on a schedule with no one present, for every region, gated by validate +
  plausibility, publishing on pass and pushing one ntfy note on failure.
- January handled: the pinned-date regions' timetables refreshed in early January (by the
  automation, or as its first real run). If the automation can't be trusted by then, run January
  by hand and say so.
- Freshness visible: each region's data age somewhere a session can check in one command (and
  possibly in the manifest, for the app; tell the lead before touching the manifest schema, it is
  shared with `engine/src/manifest.ts`).
- Docs: `docs/OPERATIONS.md` (how it runs, costs now and after the credits, how to stop it),
  `docs/DATA-SOURCES.md` where you learn a source's update rhythm, a session record (`/wrap`).

## Out of scope

Listings scrapers and their health (lane B). App UI (lane C). New regions. Driving accuracy.

## First steps

1. `/start data refresh automation` (worktree `../home-area-helper-refresh`).
2. Read `docs/OPERATIONS.md`, `pipeline/hah/cloud.py`, `pipeline/cloud/builder.sh`,
   `pipeline/hah/transit.py` (`Feed`), `.github/workflows/live-checks.yml`.
3. Message the lead with your plan in a few lines; then brainstorm the design with Andrew
   (`superpowers:brainstorming`), with the costs from "What to work out" in hand.
