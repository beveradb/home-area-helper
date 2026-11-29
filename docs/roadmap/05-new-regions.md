# Phase: new regions (USA state by state, South Carolina first; Europe)

**Status:** the architecture supports it (region adapters plus a manifest the app reads); starting
points are in `docs/ADDING-A-REGION.md`. The research the original request asked for ("brainstorm
and research to make a plan") is **not done yet**: this file lists what to research and decide.

## Research to do (one session, before any build)

For each candidate region, find and record source, licence, geography, update cadence and size for:

| Need | South Carolina candidates | Notes |
|---|---|---|
| Roads, places | Geofabrik `north-america/us/south-carolina` | Works unchanged; check `profiles.py` for US conventions (mph is already handled; `maxspeed` without units means km/h per OSM; US highway tagging differs, e.g. `trunk` usage) |
| Deprivation-like index | CDC/ATSDR Social Vulnerability Index (census tracts, public domain; themes: socioeconomic, household, minority/language, housing/transport); Neighborhood Atlas Area Deprivation Index (block groups; registration and licence terms to check) | Both are "higher = more deprived" percentiles, so invert to deciles where 10 = least deprived. Decide which canonical indicators they map to, or add new ids (`zones/canonical.py`) |
| Crime | Usually city or county open data, inconsistent | Maybe skip at first |
| Postcodes | Census ZCTA gazetteer (ZIP centroids) | Geocoder shards by 3-digit prefix; teach `app/src/geocode.ts` 5-digit ZIPs |
| Public transport | CARTA (Charleston), COMET (Columbia), Greenlink (Greenville) GTFS; Transitland for discovery | After phase 02 |
| Property portals | Zillow (`customRegionId` / `searchQueryState` custom regions: see `walkable-streets-polyline/generate-zillow-url.py`), Redfin (`user_poly`), Realtor.com | Test each in a browser like the GB portals (holes, URL length) |
| Basemap | Protomaps extract of the state bbox | Keep every object < 500 MB |

Europe: pick 2–3 countries with clean small-area indices. Candidates to check:
- Ireland: Pobal HP Deprivation Index (small areas).
- Netherlands: CBS wijken & buurten statistics; the "Leefbaarometer" liveability score.
- France: INSEE Filosofi income per IRIS/200 m grid.
- Belgium and Denmark: national statistics offices' small-area data.

Plus portals per country (Daft.ie, Funda, SeLoger/Leboncoin…) and whether they accept polygons in
URLs.

Also research:
- **Multi-region UX:** region picker vs automatic detection from the target location, and units
  (miles vs km) per manifest.
- **Storage:** R2 free tier is 10 GB. GB is ~0.85 GB per version and 3 versions are kept. Budget per region.

## Build (per region, after research)

1. Adapter `pipeline/hah/regions/<id>.py` with `build_zones/roads/geocode/basemap/manifest`.
2. Any new canonical indicators, plus UI labels from the manifest.
3. Portal builders and measured budgets in `engine/src/portals.ts`.
4. Region selection in the app (the app currently loads `regions.json` and takes `gb`).
5. A benchmark reference set if routing tuning differs (US driving is very different).

Done when South Carolina is live with roads, an index, ZIP geocoding and at least one portal.
