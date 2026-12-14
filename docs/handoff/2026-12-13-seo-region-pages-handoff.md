# Handoff: getting found — crawlable region pages and SEO — 2026-12-13

Lane **D** of round two. Read `2026-12-13-round2-coordination.md` first.

## The goal

Let people find homearea.info from search engines and shared links. The site is a single-page
app: every one of the 80 region addresses (`/gb`, `/us/sc`, `/br`…) serves the same `index.html`
(`app/public/_redirects`), with the same title and description, and the content is drawn by
JavaScript. A crawler sees one generic page 80 times. Analytics and Search Console now exist
(`docs/ANALYTICS.md`), so the effect can be measured.

## Where things stand

- `app/index.html`: one title, one description (and it's stale: it lists "Ontario" and only the
  first countries), one `og:image` (`share.jpg`).
- `sitemap.xml` (generated from `REGIONS` in `app/src/config.ts`, test-guarded) and `robots.txt`
  exist. Search Console: property verified on Andrew's personal Gmail, sitemap submitted
  2026-12-13, no data yet (`gsc-server` MCP tools; `docs/ANALYTICS.md`, "Reading the numbers").
- Each region has, in the app: a name and flag, an example search with a picture
  (`STATE_EXAMPLES`, `scripts/capture-example.mjs`), and a full explainer
  (`app/src/methodology/regions/<id>.ts`: the score, its sources, walkability, travel times).
  Plenty of honest page text already exists; reuse it rather than writing marketing copy.
- Performance: the main chunk is about 400 KB gzipped, mostly MapLibre (`docs/roadmap/07-hardening.md`).
  Core Web Vitals matter for search; `pagespeed` and `lighthouse` tools are available.
- Hosting: Cloudflare Pages (static). No server rendering; a build step can write HTML files.

## What to build (a suggested shape; brainstorm it, then decide)

1. **A real page per region**, pre-rendered at build time into `dist/<path>/index.html`: its own
   `<title>`, description, canonical URL, `og:` tags and image, and visible text a crawler can read
   (what you can ask here, what the score is and where it comes from, which homes sources,
   which transport, an example). The app then starts on top of it, as today. A person must see no
   flash of different content and no slower start; a shared link must keep working (`/gb?…` share
   links v3, v2 and 2019 imports).
2. **Fix the head**: the stale description, per-region share images (the example pictures exist),
   structured data if it fits (`WebApplication`, `BreadcrumbList`), `hreflang` not needed (English only).
3. **Speed**: measure LCP/INP/CLS on a phone profile for `/` and a region page; lazy-load what the
   first screen doesn't need (MapLibre before the map is shown?). Record before/after.
4. **Search Console follow-through**: once there's data (days), look at what queries appear and
   which pages are indexed; adjust titles. Note in `docs/ANALYTICS.md`.

Ask Andrew only for real choices (e.g. whether region pages should say anything beyond what the
app already says). UI rules: `PRODUCT.md`, `DESIGN.md`, `~/.claude/docs/LLM_UI_SMELLS.md` (plain,
literal copy; no marketing voice). Region text must describe, not rank places "best/worst".

## Coordinate

- You own `index.html`, `_redirects`, the sitemap, `robots.txt`, share images and the build
  scripts. Lane F (City Finder) may add a city path, and lane E (alerts) confirm/unsubscribe paths:
  agree them through the lead before either ships.
- Don't pre-render city pages in this pass (lane F's feature isn't built yet).

## Done when

Each region's address returns its own title, description, image and readable text without
JavaScript; the app behaves as before; Lighthouse numbers recorded before/after; sitemap and
Search Console up to date; `docs/ANALYTICS.md`/`ARCHITECTURE.md` say how the pages are made;
session record (`/wrap`).

## First steps

1. `/start seo region pages` (worktree `../home-area-helper-seo`).
2. Read `app/index.html`, `app/public/_redirects`, `app/vite.config.ts`, `app/src/config.ts`,
   `app/src/methodology/`, `docs/ANALYTICS.md`.
3. Message the lead your plan and the paths you'll create.
