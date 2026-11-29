# Phase: City Finder

**Status:** designed (spec §12), not built. The legacy "Target Cities" page was retired.

Andrew's intent (2026-11-28): help someone choose *which city* to live in, in a country they may
not know, by filtering cities on criteria and plotting the matches on a map, then hand the chosen
city to the area tool. Examples: minimum population, internet speed, access to services,
lifestyle; "at least three specialty coffee shops" (he loves a pour-over).

## Sketch

- Pipeline: per region, `cities.json`. Each city has a polygon (OSM `place=city|town` boundaries
  or urban-area polygons) and metrics:
  - population;
  - POI counts per category (from the same POI layer as walkability, phase 03);
  - broadband speed where open data exists (Ofcom Connected Nations for GB; Ookla open
    performance tiles are CC BY-NC-SA, so check the licence fits);
  - optionally deprivation share and walkability averages.
- App: a city view with filters, a map of matching cities, and "search areas in this city", which
  sets the extent for the independent-criteria search (phase 03).
- "Specialty coffee" isn't a clean OSM tag. Options: `cuisine=coffee_shop` + brand exclusions
  (chains via `brand:wikidata`), curated lists, or Overture/Foursquare categories. Research
  first, and be honest in the UI about how it's detected.

Depends on phase 03 (extent-based search, POI layer). Data for GB first, then the regions from
phase 05.
