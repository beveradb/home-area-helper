# Operations

## Where it runs

| Piece | Where | Cost |
|---|---|---|
| Site | Cloudflare Pages project `homearea` → `homearea.info` | free |
| Data | R2 bucket `homearea-data` → `data.homearea.info` (custom domain) | free tier (≤ 10 GB, egress free) |
| Edge cache | zone `homearea.info` cache rule "Edge-cache all region data on data.homearea.info" | free |
| Builds | Andrew's Mac (pipeline), GitHub Actions (app) | free |

All in the personal Cloudflare account (token: `PERSONAL_CLOUDFLARE_API_TOKEN` in
`~/Projects/nomadkaraoke/.envrc`). Nothing runs on hf1/hf2.

## Deploying the app

Merging to `master` runs `.github/workflows/deploy.yml`: tests, `vite build`, and
`wrangler pages deploy app/dist --project-name homearea`. The repo secret
`CLOUDFLARE_API_TOKEN` is an account token limited to **Pages Read/Write** ("homearea.info
GitHub Actions Pages deploy"); `CLOUDFLARE_ACCOUNT_ID` is the personal account.

Manual deploy: `npm run build -w app && wrangler pages deploy app/dist --project-name homearea --branch master`.

## Refreshing data (monthly is plenty)

```bash
cd pipeline
rm ~/Projects/beveradb/hah-data-cache/osm/great-britain-latest.osm.pbf   # force a fresh OSM download
uv run hah build gb
source ~/Projects/nomadkaraoke/.envrc && uv run hah publish gb
```

Deprivation indices change every few years (IoD ~5 years; SIMD 2026 is due): update the
source URL in `regions/gb.py`, re-run `build gb --only zones manifest`, publish.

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
- Portal URL budgets: polylines are simplified to ≤ 3,500 URL-encoded characters per portal.
- Deprivation deciles are relative within each nation.
