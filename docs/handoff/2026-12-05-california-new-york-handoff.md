# Handoff: a two-level region picker, then California and New York (written 2026-12-04, extended 2026-12-05)

For a new session. Andrew's order (2026-12-04): Texas (done), **California, New York**, then the
Netherlands, then the rest of Europe. His answers to the cost, versions, language and
whole-country questions are in `docs/roadmap/05-new-regions.md` and the session record
`docs/sessions/2026-Q4/2026-12-04-texas-and-first-visit-map.md`: don't ask them again.

Two jobs, in this order: the picker first (small, and every new region lands in it), then the
regions.

## 1. A two-level region picker (Andrew, 2026-12-05): done, app 2.13.0

Shipped on 2026-12-05 (see that day's session record): the world's countries, then the USA's
states; the list stays one level, grouped under "United States". A new region that is a US state
lands in it with no picker work; a new country that is one region (the Netherlands) needs its
shape in `regions` (`make_overview_map.py`), like Great Britain. The brief as written:
"In future it'll probably make sense for the global view to only show countries, then if you
select a country which has data split up by state (like the United States) then you'd see a second
level region selection view zoomed in to show those states/sub-country regions on the map."

Today (2.12.1): on a desktop, `app/src/components/OverviewMap.tsx` draws North America and Europe
with every published region (GB, SC, NC, TX) in indigo, and `RegionStep.tsx` lists the regions.
A `/ux` review found the US states tiny at world scale (South Carolina 39×31 px) and the view
mostly ocean: the two-level picker solves both.

What to design (use `/ux`, Impeccable `shape` first):
- **Level 1, countries:** a country with at least one published region is pressable (indigo).
  A country that *is* one region (Great Britain; the Netherlands next) chooses it directly. A
  country split into regions (the USA) opens level 2. Others: "No map of France yet", as now.
- **Level 2, that country:** the view zooms (animated, respecting reduced motion) to the country
  with its sub-regions drawn; published ones pressable, the rest "No map of Ohio yet"; a back
  control to the world. The list beside it should follow the same two levels (countries, then
  that country's regions), or group by country with headings; decide in `shape`.
- **Data:** `pipeline/scripts/make_overview_map.py` already writes every US state
  (`states` in `overview-map.json`) and each region's fine outline (`data/outlines/`). A country
  needs a "this is a country of regions" flag: derive it from region ids (`us-*`) or add a small
  table in `app/src/config.ts` (`REGIONS` has the path and blurb per region).
- **Keep:** the list as the keyboard/screen-reader/phone path; the map `aria-hidden`; shared hover
  (`regionHover`); the ink ring for the current region when changing; Escape = keep; nothing
  fetched (shapes bundled). Phone: still the list (consider the same two levels there).
- **Tests to extend:** `OverviewMap.test.tsx`, `components.test.tsx` ("Where are you looking?"),
  `e2e/region.spec.ts` (desktop overview journey), `e2e/live/personas.spec.ts` (the NC and Houston
  journeys pick their region from the list).

## 2. California and New York

**California: done too, 2026-12-05 (app 2.16.0, data `us-ca/2026-12-05`)**, from OpenAddresses
with Andrew's account and his rule to use every reachable source (`docs/DATA.md` "California").
The notes below on NAD and county services were the plan before that, kept for the record. Next
in Andrew's order: the Netherlands.

**New York: done, 2026-12-05 (app 2.15.0, data `us-ny/2026-12-05`).** See `docs/DATA.md` "New
York" and `docs/ACCURACY.md`. **California: next**, and its address points need care: there is no
statewide file. The research (rows and terms checked on each publisher's service) is in
`docs/DATA-SOURCES.md`, "California address points". The plan:

- NAD (public domain) for the ten California partners it has, plus LA County CAMS (2.7M; its
  open-data terms allow redistribution) and San Francisco's EAS (PDDL). These are paged ArcGIS
  services or a Socrata export, not one file: a new reader (an ArcGIS paging `Source`, or one
  CSV per county gathered once into the cache) and an `aliases` map each.
- **San Diego (SanGIS: "discourages, but does not prohibit, the re-distribution") is Andrew's
  call** (asked 2026-12-05). Orange, Santa Clara and Alameda state no licence: left out.
- Held out: Solano and Shasta (both through NAD).
- New York's "main" shard (4.2 MB raw) raised `hah validate`'s limit to 4.5 MB; Los Angeles will
  have more Main Streets. Split a whole word that heavy by town (`find.write_sharded` and the
  app's key lookup) before or with California.
- The extracts for California and its neighbours (Nevada, Oregon, Arizona) were downloaded
  2026-12-05: if California is built on another day, fetch all four again (`merge_and_clip`
  refuses mixed days). The basemap at z13 is 288 MB (dry run): no need for z12.

The New York notes below are kept for the record.


Read `CLAUDE.md`, `docs/ADDING-A-REGION.md` ("Adding another US state": rewritten after Texas),
`docs/DATA-SOURCES.md` (StratMap entry, the playbook) and `docs/TESTING.md`. Work in a worktree.

## A US state is now configuration
`pipeline/hah/regions/us_tx.py` is the template: one `UsState(...)`. `scripts/make_area.py <fips>`
prints the ring and which neighbours it reaches (California 06, New York 36). Then the app's
`config.ts` entry and outline (`make_home_outline.py 45 37 48 06 36`), `_redirects`, flag, example,
listings config (Redfin markets `california`, `new-york`: confirm with one probe each from hf2),
known places, corpus, named searches, a journey. Publish with `--no-live-checks`, then merge.

## Sizes to expect (Geofabrik, 2026-12-04)
- California 1,339 MB of OSM (Texas was 730); neighbours Nevada 124, Oregon 256, Arizona 306;
  Mexico's border again (Tijuana, Mexicali: the ring leaves Mexico out).
- New York 499 MB; neighbours New Jersey 166, Connecticut 217, Pennsylvania 351, Vermont 46,
  Massachusetts 312; Canada's border (the ring leaves Canada out). New York City's commute shed
  is in New Jersey and Connecticut: the 30-mile margin matters here more than anywhere yet.
- **Size the basemap first** (`pmtiles extract … --dry-run`): California's rectangle at z13 may pass
  500 MB a file. Use z12, or a `--region` clip to the ring (not built yet: `basemap.py` takes a bbox).
- Texas took 9.3 GB of memory and 22 minutes; California may need about twice that. The Mac has 36 GB.
- Storage: Texas is about 0.9 GB a version; California perhaps 1.5 GB. Two versions kept; up to
  about $5 a month approved.

## Address points: research first
- **New York:** the NYS Street and Address Maintenance (SAM) address points (NYS ITS GIS
  Program Office) are a public statewide file, as far as is known: verify licence and download
  (`gis.ny.gov`). New York City's own (NYC Open Data) may be in it or separate.
- **California:** no statewide address-point file is known. Check OpenAddresses' `us/ca/` sources
  (per county: Los Angeles, San Diego, Santa Clara … are each published) and the US DOT National
  Address Database's California coverage. Per-county files may need an `openaddresses` schema
  region (`address_points.py` has the reader, untested on a real region).
- Hold out two counties each (one with a city, one rural; not the most-searched) as before.

## Known gaps carried
- A leading "The" (The Alamo) loses to a town of that name: a ranking change for every region.
- GB, SC and NC haven't been rebuilt since the largest-ring fix.
- The region list has 4 rows: group by country (part of job 1) and add a search once it reaches about 8.
- After California and New York: the Netherlands (BAG addresses, Leefbaarometer; draft plan in
  `docs/DATA-SOURCES.md`). It is the first metric, non-English country: ask Andrew which
  neighbourhood measure, and expect the "first non-English or metric country" list in
  DATA-SOURCES.md to apply.
