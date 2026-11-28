# Operations

## Where it runs

| Piece | Where | Cost |
|---|---|---|
| Site | Cloudflare Pages project `homearea` → `homearea.info` | free |
| Data | R2 bucket `homearea-data` → `data.homearea.info` (custom domain) | free tier (≤ 10 GB, egress free) |
| Edge cache | zone `homearea.info` cache rule "Edge-cache all region data on data.homearea.info" | free |
| Builds | Andrew's Mac (pipeline), GitHub Actions (app) | free |

All in the personal Cloudflare account (token in the `PERSONAL_CLOUDFLARE_API_TOKEN` env var). Nothing runs on hf1/hf2.

## Deploying the app

Merging to `master` runs CI; when it passes, `.github/workflows/deploy.yml` runs `vite build` and
`wrangler pages deploy app/dist --project-name homearea`. The repo secret
`CLOUDFLARE_API_TOKEN` is an account token limited to **Pages Read/Write** ("homearea.info
GitHub Actions Pages deploy"); `CLOUDFLARE_ACCOUNT_ID` is the personal account.

Manual deploy: `npm run build -w app && wrangler pages deploy app/dist --project-name homearea --branch master`.

## Refreshing data (monthly is plenty)

```bash
cd pipeline
rm ~/Projects/beveradb/hah-data-cache/osm/great-britain-latest.osm.pbf   # force a fresh OSM download
uv run hah build gb
uv run hah publish gb   # with the Cloudflare env vars set (see PIPELINE.md)
```

Deprivation indices change every few years (IoD ~5 years; SIMD 2026 is due): update the
source URL in `regions/gb.py`, re-run `build gb --only zones manifest`, publish.

Versions are named by build date; publishing refuses to overwrite a version that already exists
in R2 (versioned files are cached as immutable). For a second publish on the same day pass
`--version 2026-11-28b`. Three versions are kept, so pages opened before a publish keep working;
if a search fails because its data was pruned, the app tells the user to reload.

**Rollback**: `uv run hah rollback gb` points `regions.json` back to the previous version.

## Checking health

```bash
curl -s https://data.homearea.info/regions.json | jq .
curl -sI https://homearea.info | head -3
cd app && npx playwright test e2e/prod.spec.ts --config playwright.prod.config.ts   # smoke test production
```

## Known limits

- Travel times are modelled (free-flow speeds × tuned peak factors), not live traffic.
- Public transport isn't available yet (stage 2).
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
