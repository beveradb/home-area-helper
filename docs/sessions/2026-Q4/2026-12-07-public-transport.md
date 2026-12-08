# Public transport for every region, and a guard on metered APIs — 2026-12-06/07

**Project:** home-area-helper (homearea.info)   **Branch/commit:** main @ 6544128 (PRs #74, #75)   **Status:** done, live: app 2.21.0, listings 0.7.0, data `<region>/2026-12-07` for all seven regions; post-publish live checks passed

## Summary
Andrew asked for the status of public transport (nothing built; phase 02 had a GB-only plan) and his
preference order for sources: an open travel-time dataset, then a free API, then our own pipeline
from timetables, then a commercial API (TravelTime, Mapbox, Google keys in `.envrc`). Research
(two agents) found no usable open any-to-any dataset; we built our own: GTFS for one Tuesday,
reverse Connection Scan in the browser. Shipped for GB, the Netherlands, SC, NC, TX, NY and CA.
Midway a TravelTime reference capture spent the key's whole month (100 hits); that led to his new
rule and a guard for every metered API in the listings service.

## Andrew's decisions
- 2026-12-06: timetables follow the address licence rule (any publicly reachable feed; record terms,
  credit; no logins or blocks). GB rail from planarnetwork's no-login GTFS for now.
- 2026-12-06: **TravelTime is allowed for anything on the site** (he has an agreement with them; it
  powered the 2019 site). "No runtime third parties" is guidance toward independence, not a rule:
  a good experience comes first; rank options, don't rule them out. (CLAUDE.md, PRODUCT.md, DESIGN.md updated.)
- 2026-12-07: **every call to a third-party API goes through the backend**, with our own caps below
  the provider's (TravelTime ~10 a day), every raw response recorded and reused for the same request.
- Ship all of it; GB rail from Network Rail's own OGL timetable is **next session** (his Rail Data
  Marketplace account was approved 2026-12-07; `RAILDATA_UK_USERNAME`, `_PASSWORD`, `_2FA_SECRET` in `.envrc`).

## What changed
- **Pipeline** `hah/transit.py` (step `transit`, in `hah build` STEPS): duckdb reads each feed for a
  Tuesday ≥ a week ahead, no holiday/Christmas week, inside most feeds' dates (python `holidays`);
  keeps connections arriving 07:00–09:00; handles untimed stops, frequencies (bands, exclusive end),
  another time zone (Flix is UTC), pickup/drop-off restrictions, broken feeds (skipped, recorded).
  Writes `transit/stops.bin` (HAHS) and HAHT tiles in two layers, `local` z10 and `fast` z7
  (DATA.md "transit/"). `hah validate` checks them (`check_transit`).
- **Feeds**: NL OVapi `gtfs-nl.zip` (CC0); GB BODS all-GB (2.2 GB; buses, Tube, DLR, trams, ferries,
  Scotland and Wales included) + planar `gtfs-national-rail-only.zip`; US `us_feeds()` = every active
  Mobility Database feed whose box touches the state's (mirror URLs) + Flix US as coaches. Credits:
  8 largest + "N more" line.
- **Engine** `transit.ts`, wired in `query.ts`; areas drawn only from stops where someone boards;
  walk-only capped at 15 min (`walkOnlyCapS`). **App**: modes where timetables have them, region
  labels ("Train, metro & tram", "Train, subway & light rail"), timetable-day note, icons, US words;
  `intro.ts` moved public transport from Coming soon to How it works.
- **Listings 0.7.0** `guarded.py`: `/v1/traveltime/<time-map|…>` and `/usage` (bearer `ADMIN_TOKEN`);
  caps `guard_traveltime_day` 10 / `_month` 90, `api_cache` + `api_calls` tables (never purged), one
  call at a time, no retries, a 429 closes until next month + ntfy. `cli import-traveltime`.
- **hf2**: `homearea-listings.env` got `TRAVELTIME_APP_ID`, `TRAVELTIME_API_KEY`, `ADMIN_TOKEN`
  (backup `homearea-listings.env.bak-20261207`). The 120 Dutch areas imported; December recorded as
  101 used (refuses new calls until January). Operator token locally:
  `~/Projects/beveradb/hah-data-cache/.secrets/listings-admin-token` (mode 600).
- `scripts/capture_traveltime_transit.py` goes through the guard (`--via`, `--max-hits` required).
  `engine/bench/transit-accuracy.ts` (`--geojson` export). PR #75: `hah publish` reads
  `CLOUDFLARE_API_TOKEN`/`CLOUDFLARE_ACCOUNT_ID` from `~/Projects/beveradb/.envrc`.
- **Published** all seven as `2026-12-07` (gb, nl, us-sc, us-nc, us-tx, us-ca, us-ny; New York
  rebuilt in full first: its local build had been lost). Live checks passed (run 47983454477).
- Comparison page for Andrew's manual tests (artifact "Public transport: ours vs TravelTime"): the
  120 Dutch searches, TravelTime's area under ours, IoU, and a share link to the same search live.

## Numbers
| | |
|---|---|
| Connections (2026-12-15 timetables) | GB 1.73M (31 MB raw), NY 684k, CA 314k, NL 273k, TX 201k, NC 78k, SC 26k |
| Build time | NL 5 s, GB 30 s, NY 2 min |
| Accuracy, NL vs TravelTime (120 areas) | bus 0.77, train 0.75, any 0.77 median IoU; areas within 5% (gate 0.65) |
| Search time / download | 25–280 ms; NL whole country ~2 MB, London ~5 MB compressed |
| Tests | engine 76, app 493, pipeline, listings 418, e2e 49 |

## Learnings / gotchas
- **TravelTime's key allows 100 hits a MONTH**, not just 120 a minute; a 429 may be the monthly cap.
  My capture (120 NL + ~40 GB, retrying 429s) spent it; TravelTime emailed Andrew 101/100. Never
  retry a 429; ask before any call (memories `traveltime-budget`, `third-party-api-guardrails`).
- TravelTime caps all walking in a public transport journey at 15 min (walking alone too); we allow
  15 at each end. Its "train" excludes most of a town whose centre is far from the station.
- Areas must be drawn from boarding stops only (transfer-relaxed stops let the first walk exceed its
  cap): train IoU 0.61 → 0.75. No-pickup/no-drop-off matters (NY 25k restricted connections).
- Frequency trips with several bands shared trip ids (fixed: band in the id). Flix trip ids contain
  `#`. A NULL route_type became 0 = tram. Tie order of a trip's zero-length hops matters to the scan.
- Symlinked directories: `rglob` doesn't follow them, so `hah publish` of a symlinked folder would
  upload only top-level files. Publish folders are hard-linked copies (`pipeline/out-pub/`).
- `hah publish` needs the Cloudflare keys: since the laptop restart they weren't in the shell; they
  are in `~/Projects/beveradb/.envrc` (`direnv exec ~/Projects/beveradb uv run hah publish …`). That
  token **can't purge the edge cache** (Authentication error; harmless, regions.json caches 5 min).
- A wait loop `until ! pgrep -f "hah publish us-sc"` matches its own command line: it never ends, and
  `pkill -f` with that text kills the waiter's siblings. Wait on PIDs or task notifications instead.
- Pruning an old version takes ~12 min; a DNS blip mid-prune leaves the version (pruned by hand after).
- `gh` and `git push` here need the personal token: `direnv exec ~/Projects/beveradb gh …`, and
  push with a credential helper reading `$GH_TOKEN`.
- CodeRabbit's GitHub bot posted nothing on #73 or #74; the CodeRabbit CLI ran locally (16 findings).
  Andrew's global rules now say the CLI is no longer used: local Superpowers review, then the bot.

## Open threads & next steps
- **GB rail from Network Rail's NWR Schedule** (OGL): log in to Rail Data Marketplace with the 2FA
  secret from the pipeline, fetch the CIF, convert to GTFS (UK2GTFS or our own), replace planar's feed.
- From CodeRabbit, not done (roadmap 02): prohibited transfers (`transfers.txt` type 3); previous-day
  service of a feed in an earlier time zone reaching the morning; feeds catalogued under another
  country that cross into a US state.
- GB and US TravelTime references in January, through the guard (≤10 a day).
- TravelTime as a live fallback (e.g. thin South Carolina) only with heavy caching under the guard.
- Timetables are for Tuesday 2026-12-15: rebuild `transit` + `manifest` and publish every month or
  two (OPERATIONS.md); GB rail's calendar runs to 2027-03-06.
- The beveradb Cloudflare token lacks cache purge: add the permission, or purge with another token.

## Related docs
- `docs/ARCHITECTURE.md` "Public transport", `docs/DATA.md` "transit/", `docs/ACCURACY.md` "Public
  transport", `docs/ADDING-A-REGION.md` §6 (the playbook), `docs/DATA-SOURCES.md` "Transit feeds",
  "TravelTime API", "Public transport travel times", `listings/README.md` "Metered APIs",
  `docs/roadmap/02-public-transport.md`
- Previous: `docs/sessions/2026-Q4/2026-12-06-first-visit-pitch.md` (parallel session)
