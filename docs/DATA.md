# Data contract

Everything the app reads, as published by `pipeline/` to `https://data.homearea.info`.
Paths below are relative to a region version root (`gb/<version>/`) unless they start with `/`.

## `/regions.json` (5 min cache)

```json
{"regions": [{"id": "gb", "name": "Great Britain", "version": "2026-11-28", "path": "gb/2026-11-28",
              "bbox": [-8.7, 49.8, 1.8, 60.9], "publishedAt": "…", "previous": "gb/2026-10-30"}]}
```

The only mutable object. Publishing a new version uploads everything under a new prefix, then
rewrites this file (and purges it from the edge). `previous` enables `hah rollback gb`.

## `manifest.json`

Schema: `pipeline/hah/manifest.schema.json`; TypeScript type: `engine/src/manifest.ts`.
The app has no hard-coded knowledge of a region: modes, indicators, units, portals,
attribution and file locations all come from here. Key fields:

| Field | Meaning |
|---|---|
| `modes.<mode>.enabled` | Whether the UI offers the mode (transit modes are `false` until built) |
| `roads.<mode>.z` | Tile zoom of that mode's road graph |
| `tuning.<mode>` | `classFactor[16]` (× free-flow time by road class), `urbanFactor` (extra × on roads ≤ 30 mph), `offNetworkCapS`, `closeRadiusM` |
| `zones.indicators[]` | Canonical indicator ids with label and per-nation source domain |
| `walkability` | Optional. `file`, `layer`, zoom range, band `step` and a plain-words `note`. Regions without it don't offer the walkability filter or shading |
| `arriveBy` | The arrival time the model represents (display only for road modes) |

## `zones.pmtiles` (vector, layer `zones`, z8–12)

One feature per statistical zone (England/Wales LSOA 2021, Scotland data zone 2011) with:

| Property | Type | Meaning |
|---|---|---|
| `c` | string | zone code (E01…, W01…, S01…) |
| `n` | string | zone name |
| `nat` | `eng` \| `wal` \| `sco` | nation |
| `overall`, `income`, `employment`, `education`, `health`, `crime`, `access`, `housing`, `environment`, `safety` | int 1–10 | decile, **10 = least deprived**, relative within the nation; absent when that nation doesn't publish it |

Mapping from each nation's domains: `pipeline/hah/zones/canonical.py` (`NATION_SOURCES`).
England has no separate housing or community-safety domain; Scotland has no living-environment
or community-safety domain and publishes only domain *ranks*, so its domain deciles are
`ceil(rank × 10 / 6976)`.

Built with tippecanoe (`--detect-shared-borders`, no feature dropping) from:
- ONS "LSOA (Dec 2021) Boundaries EW BFE V10" (fetched via the ONS ArcGIS service, simplified 5 m)
- Scottish Government data zone boundaries 2011 (reprojected from BNG, simplified 5 m)

## `walkability.pmtiles` (vector, layer `walk`, z8–12)

homearea.info's own walkability score, 0–100, computed in the pipeline
(`pipeline/hah/walkability/`) and published as polygons of 10-point bands:

| Property | Type | Meaning |
|---|---|---|
| `s` | int 10, 20 … 90 | the band's lower bound (90 = 90–100). No polygon = under 10, or no paths nearby |

**Method** (after Walk Score's published methodology, with walking-network distances):
1. **Destinations** from OSM (`pois.py`), in Walk Score's nine categories: grocery
   (supermarket, convenience, greengrocer, butcher, deli…), restaurants and bars (incl. pubs,
   fast food), other shops, coffee (cafés), banks and post offices, parks (counted along their
   edges as well as inside), schools, books (bookshops, libraries), entertainment (cinema,
   theatre, arts and community centres, sports and fitness centres, museums). Private ones
   are skipped.
2. For every walk-graph node, the **walking distance to the nearest k** destinations in each
   category (k = 1, or 10 restaurants, 5 shops, 2 cafés), with a numba multi-source Dijkstra
   over the walk graph that keeps the k best distinct sources per node (`score.py:k_nearest`).
   Destinations join the network at their nearest node (≤ 400 m), plus that straight distance.
3. **Points**: per-rank weights from Walk Score's table (grocery 3; restaurants .75, .45, .25,
   .25, .225 ×4, .2 ×2; shops .5–.3; coffee 1.25, .75; the rest 1; total 15) × a distance decay
   (full within ¼ mile, 70% at ½, 35% at ¾, 12.5% at 1 mile, 0 by 1½ miles). Score = points ÷ 15 × 100.
4. **Connectivity penalty**: up to −10% where there are fewer than ~75 intersections per km²
   (counted over 1.1 km squares), like Walk Score's intersection-density penalty.
5. **Grid**: mean node score per 100 m cell (UTM zone of the region's centre); cells with no
   path node take their best neighbour; then banded and polygonised (rasterio) and tiled
   (tippecanoe, shared borders, no tiny-polygon reduction).
6. **Calibration** against real Walk Scores (`scripts/calibrate_walkability.py`): the raw score
   already tracks Walk Score closely (Pearson 0.91 in Austin), so the calibration curve is the
   identity. See `docs/ACCURACY.md`.

Known quirks: scores saturate near 100 in every city centre (as Walk Score's do), and small
tourist villages with several pubs, cafés and hotels can score ~70 (Bibury, Cotswolds: 71).

Not used: the Walk Score API. It needs keys at runtime and its terms don't allow publishing
pre-computed scores. Ours is fully open (ODbL-derived) and can be built for any region with an
OSM extract.

## `roads/<mode>/<z>/<x>/<y>.bin` (HAHR v1)

Road graph tiles: the graph nodes inside one Web Mercator tile and every edge whose
*destination* is one of them (incoming-edge CSR). Little-endian; u32 arrays first so typed-array
views stay aligned:

```
char[4] "HAHR" | u8 version=1 | u8 mode (0 walk, 1 cycle, 2 drive) | u8 z | u8 0
u32 x | u32 y | u32 nNodes | u32 nEdges | u32 nForeign
i32  lonE6[nNodes] | i32 latE6[nNodes]
u32  inOffset[nNodes+1]     edges into node v: inOffset[v] .. inOffset[v+1]-1
u32  srcRef[nEdges]         bit 31 clear: local source node; set: index into the foreign table
u32  foreignTile[nForeign]  (x << 16) | y at the same zoom
u32  foreignIndex[nForeign] node index within that tile
u16  costDs[nEdges]         free-flow seconds × 10
u8   cls[nEdges]            road class (0 motorway, 1 trunk, 2 primary, 3 secondary, 4 tertiary,
                            5 unclassified, 6 residential, 7 living street, 8 service, 9 link,
                            10 footway/path, 11 cycleway, 12 steps, 13 track/bridleway),
                            bit 0x80 = speed limit ≤ 30 mph
u8   flags[nNodes]          bit 0: a journey can start/end here (not motorway/slip roads)
```

Writer: `pipeline/hah/roads/tiles.py`; reader: `engine/src/roads.ts`. Cross-checked by
`engine/src/dijkstra.test.ts` against a plain-Python Dijkstra on pipeline-generated fixtures.

Graph nodes are junctions and way ends; walk/cycle add existing OSM points so edges are
≤ ~250 m. Zooms: walk 12, cycle 11, drive 9.

Access and speed rules (`pipeline/hah/roads/profiles.py`):

| Mode | Uses | Speed |
|---|---|---|
| walk | all highways except motorways, `foot=no`/private, trunk roads tagged `sidewalk=no` | 1.34 m/s (steps × 0.6) |
| cycle | roads, cycleways, paths, bridleways and tracks; footways only with `bicycle=yes`; not steps or motorways | 4.4 m/s; unpaved × 0.75 |
| drive | motorway … service (not driveways/parking aisles/private) | `maxspeed` (mph and UK national limits understood, capped at 1.25 × class default), else class default |

One-way rules: drive respects `oneway`, roundabouts and implied motorway one-ways; cycle too,
unless `oneway:bicycle=no` or contraflow cycleways; walk only `oneway:foot`.

## `geocode/`

- `pc/<OUTWARD>.json`: `{"PE11QL": [lon, lat], …}` from OS Code-Point Open (BNG → WGS84).
- `names/<kk>.json`: `[[name, kind, lon, lat, rank, context], …]`, sorted by rank, where `kk`
  is the first two letters of a normalised word in the name (each entry is listed under every
  word). Kinds: city, town, village, suburb, quarter, neighbourhood, hamlet, station,
  university, hospital. `context` is a nearby bigger city/town for disambiguation.
- `near/<ix>_<iy>.json`: `[[name, kind, lon, lat, rank], …]`, sorted by rank: the places (not
  stations, universities or hospitals) whose point falls in the map cell
  `ix = floor(lon / cellLon)`, `iy = floor(lat / cellLat)`. The cell size and path are in
  `manifest.geocode.near` (`{path, cellLon, cellLat}`; GB uses 0.5° x 0.25°, 367 cells, 2.9 MB).
  The app uses it to name result areas ("Meanwood & Chapel Allerton"). It's optional: without
  it, areas are described by position ("3 miles north of Leeds station").

## `basemap/`

`gb.pmtiles` is a Protomaps planet extract (z0–12, 350 MB; MapLibre over-zooms beyond z12). Every object must stay under Cloudflare's 512 MB edge-cache limit: a z13 extract (746 MB) was served as full-file 200 responses to browser range requests, which broke the map, so `hah publish` refuses objects over 500 MB, plus `fonts/` (Noto glyph PBFs)
and `sprites/v4/{light,dark}`. Styled in the app with `@protomaps/basemaps`.

## Storage budget (R2 free tier: 10 GB)

Measured for the first GB version (as stored, gzip where applicable): basemap 356 MB (incl.
fonts/sprites), walk 207 MB, cycle 145 MB, drive 78 MB, zones 53 MB, geocode 15 MB:
**about 0.85 GB per version**. Two versions are kept. Walkability (from 2026-11-29) adds 43 MB:
346k band polygons from 13.8M scored 100 m cells (of 93.5M in the GB box).
