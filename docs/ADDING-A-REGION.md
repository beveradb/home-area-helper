# Adding a region

A region (a country, or a US state) is a pipeline adapter plus data. The engine and app read
everything region-specific from the manifest, so most regions need no frontend changes.

## 1. Create the adapter

`pipeline/hah/regions/<id>.py` (id like `us-sc` → module `us_sc.py`) exposing:

```python
REGION = {"id": "us-sc", "name": "South Carolina", "bbox": [w, s, e, n],
          "defaultView": {"center": [lon, lat], "zoom": 7}, "units": "imperial"}

def build_zones(out_dir): ...     # → zones.pmtiles + zones-meta.json
def build_roads(out_dir): ...     # usually: roads.build.build_roads(fetch(OSM_EXTRACT), out_dir)
def build_geocode(out_dir): ...   # postcode/ZIP shards + OSM gazetteer
def build_basemap(out_dir): ...   # basemap.build_basemap(out_dir, REGION["bbox"], "<id>")
def build_manifest(out_dir): ...  # manifest.build_manifest(out_dir, REGION, portals=[...], attribution=[...])
```

Then `uv run hah build us-sc && uv run hah publish us-sc`.

## 2. Zones (the part that differs most)

Produce one feature per small area with canonical decile properties (1–10, **10 = least
deprived**) using `zones.build.join_features` + `write_pmtiles`. If the region's index has
domains that don't fit the canonical ids in `zones/canonical.py`, add ids there (with a label)
rather than overloading existing ones; the UI lists whatever `zones-meta.json` declares.

Indices that publish percentiles or scores rather than deciles: convert within the region
(`rank_to_decile`), and if higher means *more* deprived (e.g. US ADI, CDC SVI), invert it.
Write `decileNote` so users know what the scale is relative to.

## 3. Roads

Any Geofabrik extract works unchanged. Check `roads/profiles.py` for country conventions:
speed units (mph handled; `maxspeed` without units is km/h per OSM), implied speed limits
(UK "national" limits are special-cased), and which highway types allow walking/cycling. Add
country-specific rules behind a profile parameter rather than editing the UK defaults.

Tune `regions/<id>_tuning.json` with the accuracy benchmark if you have reference isochrones.

## 4. Geocoding

Postcode-like data goes in `geocode/pc/<prefix>.json` (the app treats the part before the
last three characters as the shard, which suits UK postcodes; for US ZIP codes use a
`ZIP` → centroid file per 3-digit prefix and extend `app/src/geocode.ts` to recognise
5-digit ZIPs). The OSM gazetteer, and the index of named things and addresses
(`build_find` in `find.py`, called from the region's `build_geocode`), need no changes. If the
region's addresses use words the abbreviation list lacks, add them to `STREET_WORDS` in
`find.py` and `app/src/geocode.ts` together. `COUNTRY_PART` in `geocode.ts` lists the state and
country names a pasted address ends with: add the new state's. A US state also passes
`ranges=read_ranges(REGION["bbox"])` (`tiger.py`) to `build_find`, as `us_sc.py` does: OSM maps
only some US house numbers, and the Census ranges cover nearly every street.

## 4b. Its flag and address

Add the region to `REGIONS` in `app/src/config.ts` (its path and the small line under its name)
and draw its flag in `app/src/components/Flag.tsx` (a US state uses the state flag; see
DESIGN.md "Flags"). Without a flag the region still works and shows its name alone.

## 5. Property portals

Portal URL builders live in `engine/src/portals.ts`; a region lists the ones it supports in
its manifest. New portals need a builder and a measured URL budget. Research for the US
(Zillow, Redfin, Realtor.com custom-area URLs) is part of phase 4.

## 6. Transit

Stage 2 adds GTFS-based public transport (BODS for GB). A region will declare its GTFS feeds
in the adapter; see the design doc's §7.4.

## Phase 4 starting points

- **South Carolina**: Geofabrik `north-america/us/south-carolina`; zones from CDC/ATSDR SVI
  (census tracts, public domain) or Neighborhood Atlas ADI (block groups, licence terms to
  check); ZIP centroids from Census ZCTA gazetteer files; GTFS from CARTA (Charleston), COMET
  (Columbia), Greenlink (Greenville).
- **Europe**: OSM everywhere; deprivation-style indices exist for e.g. the Netherlands (CBS
  wijken/buurten statistics), Ireland (Pobal HP Deprivation Index), France (IRIS-level
  INSEE Filosofi income data).

## Adding another US state (since 2026-11-30)

South Carolina (`pipeline/hah/regions/us_sc.py`) is the template. For a new state:

1. Copy `us_sc.py` and change its `STATE` block: id (`us-xx`), name, FIPS code, zone code,
   bbox (state plus about 30 miles), default view, and the Geofabrik extracts the bbox touches.
   The ACS tables, the ZIP gazetteer and the index method (`zones/acs.py`) are national.
2. App: add the id, path (`/us/xx`) and blurb to the table in `app/src/config.ts` and the path
   to `app/public/_redirects`; add an example to `app/src/examples.ts`.
3. Listings: add the region to `REGIONS` in `listings/hah_listings/config.py` (bbox, sources,
   Redfin's market slug for the state) and redeploy the service (`docs/OPERATIONS.md`).
4. `uv run hah build us-xx && uv run hah publish us-xx`, then check the R2 budget in
   `docs/roadmap/05-new-regions.md` (South Carolina is about 300 MB per version as stored).
