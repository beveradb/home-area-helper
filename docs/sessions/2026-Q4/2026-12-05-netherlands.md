# The Netherlands: the first European country after Great Britain — 2026-12-05

**Project:** home-area-helper (homearea.info)   **Branch/commit:** main @ 9ad89f5 (PR #68; the journeys fix and this record in the next PR)   **Status:** shipped as app 2.18.0, data `nl/2026-12-05`; live checks pass (after the journeys fix)

## Summary
Andrew asked for a recap and then the next region from the California/New York handoff, the
Netherlands, asking first which neighbourhood measure to use. He chose the Leefbaarometer. The
region shipped the same evening: Leefbaarometer neighbourhoods, BAG addresses and postcodes, and
search that reads Dutch addresses. It is the first metric, non-English region.

## Andrew's decisions (2026-12-05)
- **Neighbourhood measure: the Leefbaarometer 2024** (overall plus its five dimensions, per
  buurt), not an own CBS income index and not both. I checked its ingredients: version 3.0 left
  out migration background, age, benefits, household make-up and education.
- **No browser windows popping up** (he was watching TV in Chrome): `pw-pool` has no headless
  mode, so nothing opened a Playwright window after he asked; scripted headless Chromium is fine.
  Saved as a memory.
- **Publish and merge**: yes, when asked.
- **Dutch homes: look for an official API first.** Done: there is none open to us (below).

## What changed (PR #68, app 2.18.0)
- `regions/nl.py`: the whole country, box `[3.2, 50.7, 7.3, 53.7]`; OSM from openstreetmap.fr
  (Geofabrik crawled at 0.5 kB/s), clipped with boundaries whole; home = OSM's level-3 "Nederland".
- `zones/leefbaarometer.py`: six indicators as deciles among 13,987 buurten (a new canonical id,
  `cohesion`); the Leefbaarometer's own CC0 buurt shapes.
- `address_points.py` `bag` schema: 10.07M addresses from PDOK's `bag-light.gpkg` (7.8 GB); Deventer
  and Westerwolde held out. `geocode.build_nl_postcodes`: 467,565 postcodes from every address.
- `roads/profiles.py` `nl`: km/h defaults, `NL:urban` and the other implied limits.
- Search (`geocode.ts`, gated by `geocode.postcode: "nl"` and `geocode.language: "nl"`): "1012 LG",
  "1012", "postcode + number", the number after the street, compound and ordinal street names,
  the country's names at the end; grid references off.
- App: `/nl`, flag, overview-map shape and outline, example (Utrecht Centraal), Amsterdam's time
  zone puts it first. Corpus (810 cases), floors, 26 named searches, a Utrecht journey.

## Numbers
| | |
|---|---|
| Search, first right | 96% (addresses 99–100%, postcode + number 93%, street only 83%, places 98%, postcodes 100%); reference 96%; OSM only 75% (no postcodes) |
| Other regions | unchanged: GB 87%, SC 90%, NC 84%, TX 72%, NY 92%, CA 90% |
| Build | roads 3 min, walkability 4, geocode 8 (10.6 GB peak); 31,022 files, 1.1 GB raw; upload 15 min |
| Tests | engine 55, app 477, e2e 46, pipeline pass; live: 26 named, 16 journeys |

## Verified in production
- `nl/2026-12-05` in `regions.json`; `/nl` 200; `index-2.18.0` served.
- Post-deploy live checks: search, corpus and listings passed; journeys 14/16. The two failures
  asserted "Great Britain is the last option", untrue once the Netherlands was listed; fixed and
  all 16 pass against production.

## Findings worth knowing
- **OSM already holds the BAG's addresses** (an import; 10.2M addressed objects): the held-out key
  measures OSM, and the BAG's contribution is the postcodes.
- **No Dutch listings API is open to an outside site**; the portals' terms forbid systematic
  reuse. Funda and Pararius links take a place slug and a radius, not a polygon (Pararius
  confirmed; Funda unverified). `DATA-SOURCES.md`, "The Netherlands: portals and listings APIs".
- PDOK serves under 1 MB/s per connection: five byte ranges at once made 2.5 MB/s.
- Live journeys must not assume a region's position in the list (New York's lesson, again).

## Decisions I made (check these)
- Netherlands only, no Belgian or German extracts (the Texas/California precedent).
- Held out Deventer (city) and Westerwolde (rural).
- Featured filters: Liveability, Nuisance and crime, Amenities.
- "Schiphol" alone: the A4 junction of that name comes first; left (junction ranking is shared with GB).

## Open threads & next steps
- **Dutch homes:** links to Funda (koop, huur) and Pararius (huur) by place and radius need the
  Funda URL checked by hand in a normal browser, and Andrew's go-ahead.
- Dutch abbreviations ("Weth.", "Burg.", "Pr.") aren't expanded; "Dr" already means Drive.
- Next in Andrew's order: Germany, France, Italy, Spain, Sweden, Norway. The playbook's "first
  non-English country" section and `ADDING-A-REGION.md` ("a country that is one region") now say
  what a country takes; Germany needs "-straße" and a postcode scheme.
- Carried: rebuild GB, SC, NC, TX (largest-ring point, same-side context); New York's local build.

## Related docs
- `docs/DATA.md` "Netherlands", `docs/ACCURACY.md` (2026-12-05), `docs/DATA-SOURCES.md` (Leefbaarometer, BAG, Dutch listings)
- Previous: `docs/sessions/2026-Q4/2026-12-05-two-level-picker-and-new-york.md`
