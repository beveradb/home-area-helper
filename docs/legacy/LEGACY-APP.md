# Legacy app (2019–2025): how it worked, what it did, how it performed

This documents the original Flask app (git history up to `8d76754`) as it was found
on `homefanless1` in November 2026, run locally and driven in a browser on
2026-11-28. It's the reference for what the rebuild has to reproduce, and why parts
of it are being redesigned rather than ported.

## What the product does

A user is looking for somewhere to rent or buy in Great Britain and knows where they
need to get to (a workplace, a station, a school). For each **target** they set:

| Input | Meaning |
|---|---|
| Target address | free text, geocoded to one point |
| Walking / Cycling / Bus / Coach / Train / Driving (minutes, 0–240) | max travel time **from** the target, per mode (0 = mode unused) |
| Minimum combined deprivation (1–10) | overall IMD/SIMD decile; 10 = least deprived |
| Income / Crime / Health / Education / Access to services / Living environment (1–10) | per-domain minimum decile |
| Fallback radius (miles) | circle used when no travel mode is set |
| Max radius (miles) | optional cap; transport shapes whose representative point is outside it are dropped |
| Min area / Simplify / Buffer | geometry clean-up knobs in **square degrees / degrees** (exposed raw to users) |

It then draws every intermediate shape on a Mapbox GL map (one toggleable layer
each), computes a final search area, and builds **Zoopla** and **Rightmove** URLs
that embed the area as a Google encoded polyline, so the user can save an email
alert on those sites for that area.

Supporting features, all client-side:

- **Multiple targets** (accordion cards), "Add targets from clipboard" (one address per line).
- **Saved searches** in `localStorage` (`hah_saved_searches`): load last, manage, delete, copy JSON, load JSON from clipboard.
- **Shareable URL**: the whole search is JSON in the URL hash; after every successful run the hash is rewritten, and loading a URL with a hash runs the search.
- **Property search modal**: rent/buy, property type, beds, price, shared accommodation / ownership / retirement toggles, keywords; last-used values kept in `localStorage`.
- **Target Cities tool** (`/target-cities`): pick a Eurostat country and min population; it lists Eurostat "City statistics" cities above that population, geocodes each, draws a 2-mile circle per city and can copy the list to the clipboard for the main tool. (Owner's note: never delivered much value; to be revisited separately.)

![Peterborough demo result](screenshots/old-peterborough.png)
![All layers](screenshots/old-peterborough-layers.png)

## Architecture

```
Browser (jQuery 3.4, Bootstrap 4.3, Mapbox GL JS 1.4, @mapbox/polyline)
   │  POST /target_area  [ {target params}, … ]   (JSON)
   ▼
Flask 2.0 (run_server.py, dev server, single process; Docker on hf1 via Traefik → later Cloudflare tunnel)
   ├─ geocode: Google Geocoding API (googlemaps lib)          ← key in .env
   ├─ isochrones: TravelTime API v4 /time-map, departure 08:00 "today" (UTC), one call per mode
   │     rate-limited 8 req/min client-side (ratelimit + backoff)
   ├─ deprivation: Fiona reads whole shapefiles (England IoD2019 LSOAs 32k + Scotland SIMD16 datazones 7k)
   │     on every uncached query, filters by attribute, builds a shapely MultiPolygon of the UK
   ├─ geometry: shapely 1.8 union / intersection / buffer / simplify, plus "join_multi_to_single_poly"
   └─ caches (SQLite): requests_cache (HTTP), ucache static_cache (1.2GB), transient_cache (440MB)
```

Datasets were downloaded at startup from GitHub release `v0.6` assets
(`uk-wgs84-imd-shapefiles.zip`, `eurostat-cities-2019.zip`, a pre-seeded request cache).
The shapefiles had been reprojected to WGS84 in advance.

### Algorithm (`src/target_area.py`)

For each target:

1. Geocode the address (first Google result, **no country restriction**).
2. For each mode with minutes > 0, call TravelTime and turn the returned shells into
   polygons (holes are discarded), optionally dropping parts outside "max radius".
3. **Union** all the mode polygons (walk OR cycle OR bus OR …), then drop parts smaller
   than "min area" (square degrees).
4. If no mode was set, the result is a circle of "fallback radius" miles, approximated
   as `miles / 50` degrees then squashed by 0.65 in latitude.
5. For each deprivation filter > 0: load every zone in the UK meeting the threshold
   (Scotland's per-domain ranks are mapped to deciles via a hard-coded table, because the
   SIMD16 shapefile only carries ranks), keep zones whose centroid is in the bounding box
   of the current result, and **intersect**.
6. Min-area filter again, simplify + buffer + simplify each part.
7. **`join_multi_to_single_poly`**: while the result has several parts, union in thin
   "connecting line" polygons between nearest representative points, until it's a single
   polygon. Zoopla and Rightmove accept one polygon, so the result is forced into one.

Across targets, every target's result is **unioned** again ("All Targets Combined"),
joined with connecting lines.

The property URL encodes `result_intersection.polygon.coordinates[0]`, the **exterior ring
only**, at precision 5.

## Measured behaviour (local run, 2026-11-28, M-series Mac, Python 3.9 + Shapely 1.8)

| Query | Time | Where the time went |
|---|---|---|
| Peterborough station; 20 min walk/cycle/bus/drive; IMD ≥ 7 | **9.6 s** | 6.7 s re-reading both UK shapefiles for IMD ≥ 7; 0.9 s for 4 TravelTime calls; 1.3 s bbox filter |
| Glasgow Central (30 min train, 45 min drive, crime ≥ 6) + Edinburgh Waverley (40 min train, income ≥ 5) | **32 s** | 21 s deprivation loading (2 full shapefile scans per filter); 6.9 s connecting-line joins (60 unary unions) |
| Target Cities, UK, population ≥ 250,001 | **17 s** | 62 sequential geocoding calls |

Response sizes: 215 KB JSON for the Peterborough query; the Glasgow crime layer alone
was 2.9 MB of coordinates. The final Peterborough polygon had 1,118 vertices, giving a
4,053-character encoded polyline (≈6.5 KB Zoopla URL), which is why the UI tells users to
"try Incognito if you get 400 Bad Request".

The static/transient caches would have hidden most of this on hf1, but cache keys are
pickled arguments and didn't hit from a different Python, and the caches only grew
(1.7 GB on disk).

## Bugs and limitations found

1. **Geocoding had already stopped working in production.** The Google key is
   IP-restricted to an old address; every request now returns `REQUEST_DENIED`, so the
   live site couldn't run any search. (The local run used a Mapbox shim instead.)
2. **Geocoding isn't restricted to GB.** "Edinburgh Waverley station" resolved to
   Edinburg, **Maine**. TravelTime happily returned a "train" isochrone there, and the
   union produced a "search area" spanning the Atlantic.
3. **Holes are dropped in the property URL.** The final polygon for Peterborough had 6
   rings, but only the exterior ring is encoded, so the deprived areas cut out as holes come
   straight back into the Zoopla/Rightmove search.
4. **Connecting-line artefacts.** Disjoint areas are joined by ~zero-width corridors,
   visible as stray lines across the map, which make self-touching shapes the portals may
   reject (Zoopla showed "0 results" for the demo polygon).
5. **Targets and modes are always OR'd.** Two targets give the union of their areas (fine
   for "near either office", wrong for a couple who both need to commute). There's no way
   to ask for "within 30 min of A **and** 40 min of B".
6. **Failures are cached.** Target Cities returned an empty list for "UK, ≥ 250,000"
   because an earlier failed geocoding run had been cached as an empty result.
7. **Deprivation scales aren't comparable across nations.** England deciles (IoD2019) and
   Scotland deciles (SIMD16, ranks mapped to deciles by hand) are each relative to their
   own nation; the UI presents them as one scale. Wales and Northern Ireland are absent, and
   both datasets are out of date (IoD2025 and SIMD 2020v2 exist).
8. **Geometry units are degrees.** "Min area 0.00001", "simplify 0.0001" and "buffer 0.0001"
   are in degrees, so they mean different things at different latitudes, and the radius
   circle is an approximation squashed by a constant.
9. **Departure time is "today 08:00 UTC"**, which on a weekend or bank holiday gives sparse
   public-transport isochrones, and results change day to day.
10. **Operational fragility**: dev server in production, `HOMEAREA_DEBUG=1` (Werkzeug
    debugger active), 2 GB image on Python 3.6, three paid/keyed APIs, unbounded SQLite
    caches, on a home server that's at capacity. Since 2025 it only ran "on demand".

## Data and caches recovered from hf1

Copied to `~/Projects/beveradb/home-area-helper-hf1/` (outside git):

- `hah-data/datasets/uk/` — `IMD_2019_WGS.*` (32,844 English LSOAs), `SG_SIMD_2016_WGS.*` (6,976 Scottish datazones)
- `hah-data/datasets/europe/eurostat-cities-2019/` — Eurostat urban audit TSVs
- `hah-data/caches/requests_cache.sqlite` — 253 cached TravelTime isochrones (+3 Mapbox), extracted
  with parameters to `reference-isochrones/traveltime-cache.geojson` for benchmarking the new engine
- `hah-data/.env` — Mapbox, TravelTime, Google keys (Mapbox and TravelTime still valid on 2026-11-28)

## Running it locally (for reference)

```bash
cd ~/Projects/beveradb/home-area-helper-hf1          # code + symlinked hah-data
uv venv -p 3.9 .venv && uv pip install -p .venv/bin/python \
  "Shapely==1.8.5.post1" "Fiona==1.9.6" "pyproj==3.6.1" "numpy<2" "pandas==1.5.3" openpyxl \
  "Flask==2.0.3" "Werkzeug==2.0.3" "Jinja2==3.0.3" "MarkupSafe==2.0.1" "itsdangerous==2.0.1" \
  "click>=8,<8.1" Flask-SSLify==0.1.5 "requests==2.27.1" "requests-cache==0.5.2" ucache==0.1.4 \
  peewee ratelimit backoff mapbox googlemaps polyline geopy pyunpack patool matplotlib xlrd
set -a; source hah-data/.env; set +a; PORT=9876 .venv/bin/python run_server.py
```

`src/google_maps.py` in that copy is replaced by a Mapbox shim (original kept as
`google_maps.py.orig`) because of bug 1.
