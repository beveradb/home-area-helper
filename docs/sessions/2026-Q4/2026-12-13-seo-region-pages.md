# Getting found: region pages and speed (lane D) — 2026-12-13

**Project:** home-area-helper (homearea.info)   **Branch/commit:** main (PRs #169 → 5a03a2f, #170 → 5423ca8)   **Status:** done, except the Search Console follow-up (needs weeks of data)

## Summary
Lane D of round two (`docs/handoff/2026-12-13-round2-coordination.md`, `…-seo-region-pages-handoff.md`),
coordinated by the lead session "Homearea tool vision and roadmap". Goal: let search engines and
link previews see a real page for each region instead of one generic SPA shell 80 times, without
changing how the app behaves for people, and make the first screen faster.

Shipped:
- **2.62.0 (#169):** a pre-rendered page per region, plus an "About the data in <region>" block in the app.
- **2.63.0 (#170):** the map is its own chunk.

Production, Lighthouse default (simulated) phone, `/gb`: performance **79 → 99**, LCP **3.6 s → 1.0 s**, CLS 0, SEO 100.

## What changed
- **Region pages (#169).** `npm run build` now runs `vite build`, then `vite build --ssr` of
  `app/src/seo/page.tsx` (into `app/dist-ssr`, git-ignored), then `node app/scripts/prerender.mjs`.
  - It writes `dist/<path>.html`: `dist/gb.html`, `dist/us/sc.html` and so on, 80 in all.
  - Each page is the built `index.html` with:
    - the head between `<!-- page -->` and `<!-- /page -->` swapped for the region's own: title, description, canonical, `og:` tags with the region's example picture, and JSON-LD (`WebApplication`, `BreadcrumbList`);
    - `<html lang>` set per page (en-US for the states);
    - the region's first screen in `#root`, rendered with `renderToStaticMarkup`.
  - React's `createRoot` replaces that markup when the app mounts.
  - `index.html` carries the home page's own head; `page.test.ts` keeps it equal to `homeHead()` (`UPDATE_HEAD=1` rewrites it).
  - The stale description (which listed "Ontario" and a few countries) is gone.
- **"About the data in <region>"** (`components/RegionAbout.tsx`, words from `seo/about.ts`) at the foot of
  step 1, in the app and in the page. It gives:
  - the score's summary from the region's explainer;
  - the ways of travelling, arriving by the region's time;
  - "Roads and paths come from OpenStreetMap", plus the first sentence of the explainer's timetables;
  - walkability;
  - where homes come from (listings, portal names, or rough links);
  - a "How the scores are made" link.
- **No shift on mount:** `earlyRegion()` in `store.ts` (with `seo/names.json`) lets the app show the
  region pill, "Looking in X." and the example from first paint when the address names the region.
  The first screen's words moved to `intro.ts` and `firstScreen.ts`; `PORTAL_NAMES` moved to `src/portalNames.ts`.
- **Facts snapshot:** `app/src/seo/regions.json` (`npm run region-snapshot` reads the published `regions.json` and the manifests).
  - `about.test.ts` fails if it lacks a region in `REGIONS`.
  - `seo/regions.live.test.ts` runs nightly in `live-checks.yml` and fails when the published data has drifted.
- **`_redirects`:** all 80 `/x / 200` rewrites are removed. `/ca/on /ca 301` is kept. `/alerts / 200` is added for
  lane E, and `_headers` gives `/alerts` `X-Robots-Tag: noindex`. Both are test-guarded in `sitemap.test.ts`.
- **Lazy map (#170):**
  - `MapView` loads through `React.lazy` (`map/lazy.tsx`). `loadMap()` starts the fetch when `App.tsx` is evaluated.
  - If the chunk fails, the map's place shows "The map didn’t load." with a Reload button.
  - Colours moved to `map/colours.ts`.
  - `src/bundle.test.ts` forbids static imports of maplibre-gl, pmtiles, the basemap style or MapView outside the map's side of the app.
  - Main chunk: 400 KB → 200 KB gzipped.
- Docs: `ARCHITECTURE.md` ("Region pages"), `ANALYTICS.md` ("Sitemap and region pages", with all numbers),
  `ADDING-A-REGION.md` (order: publish, then `REGIONS` + snapshot + sitemap in one PR), `REFRESH.md`,
  `DATA-SOURCES.md` table, `PRODUCT.md` constraint, `roadmap/07-hardening.md` (bundle size done).
- A Cloudflare Pages preview was made by direct upload (`wrangler pages deploy app/dist --project-name
  homearea --branch seo-region-pages`): https://seo-region-pages.homearea.pages.dev. Production was untouched by it.

## Numbers (Lighthouse 12, phone, devtools throttling, local prod builds)
| Change | Page | Performance | FCP | LCP | Speed Index | CLS |
|---|---|---|---|---|---|---|
| 2.61 → 2.62 (pages) | `/gb` | 75 → 77 | 4.4 s → 1.6 s | 4.4 s → 4.8 s | 3.2 s → 1.7 s | 0.022 → 0 |
| 2.62 → 2.63 (lazy map) | `/gb` | 77 → 91 | — | 4.9 s → 3.0 s | — | 0 |
| 2.62 → 2.63 (lazy map) | `/` | 71 → 86 | — | 5.3 s → 3.6 s | — | 0 |

## Decisions & rationale
- **Andrew: show the About text in the app too** (asked directly; the lead had suggested no app change, and
  Andrew's words win). Google indexes the rendered app, so the text must survive React's mount.
- **`dist/gb.html`, not `gb/index.html`.** Pages serves `x/index.html` at `/x/` and 308s `/x` there. It serves `x.html` at
  `/x`, and `/x/` and `/x.html` 308 to `/x`, which is the canonical form.
- **Replace, not hydrate.** Hydration would need the page to be the app's exact first render, which can't
  include the About block (that needs the region's data). Cost: Chrome counts LCP at React's repaint,
  which is why LCP only improved once the map was split out.
- **Snapshot committed rather than fetched at build:** builds stay offline and deterministic, and the nightly check catches drift.
- **og:image = the region's example (724×318):** large enough for `summary_large_image` (at least 600×315); not cropped.
- Not done on purpose: city pages (lane F's feature isn't built), and the home page `/` itself isn't pre-rendered.

## Learnings / gotchas
- **Cloudflare Pages applies `_redirects` rules even where a static file matches.** The old `/gb / 200` would have
  served the home page instead of `gb.html`. Never list a region path in `_redirects`.
- PageSpeed Insights' API (`pagespeed` MCP) returned "Bad Request". Run Lighthouse locally:
  `npx -y lighthouse@12 <url> --throttling-method=devtools --chrome-flags="--headless=new"`.
  - Compare a local build of `main` against the branch, using `vite preview` on separate ports (not 4317, which e2e reuses).
  - A preview left running on 4317 or 4319 breaks `npx playwright test` (Vite's preview lock).
- The e2e test regions are named "Peterborough (test region)", so anything comparing the page's region name with
  the app's has to hold the data back (`page.route` on :8799) to test the swap itself.
- The `gsc-server` MCP only sees karaokehunt/nomadkaraoke; the homearea property is on Andrew's personal Gmail.

## Open threads & next steps
- **Search Console follow-up** (handoff item 4): after a few weeks of data, check queries and indexed pages on Andrew's
  personal Gmail property and adjust titles. Note the results in `docs/ANALYTICS.md`.
- The About block, at the bottom of the panel, disappears and comes back on mount (it waits for the data and the explainer).
  It's below the fold, so it's accepted and documented. It could render from the snapshot if it matters.
- The nightly `regions.live.test.ts` will fail whenever the refresh changes a region's homes sources or modes. Fix with
  `cd app && npm run region-snapshot` and a PR.
- Lane F (City Finder) may want pre-rendered city pages later; `page.tsx` and `prerender.mjs` are the pattern.
- Possible follow-ups: pre-render `/` too; per-region share images at 1200×630.

## Related docs
- `docs/handoff/2026-12-13-seo-region-pages-handoff.md`, `docs/handoff/2026-12-13-round2-coordination.md`
- `docs/ARCHITECTURE.md` "Region pages"; `docs/ANALYTICS.md` "Sitemap and region pages"; `docs/ADDING-A-REGION.md` 4b
