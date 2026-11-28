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

## `basemap/`

`gb.pmtiles` is a Protomaps planet extract (z0–12, 350 MB; MapLibre over-zooms beyond z12). Every object must stay under Cloudflare's 512 MB edge-cache limit: a z13 extract (746 MB) was served as full-file 200 responses to browser range requests, which broke the map, so `hah publish` refuses objects over 500 MB, plus `fonts/` (Noto glyph PBFs)
and `sprites/v4/{light,dark}`. Styled in the app with `@protomaps/basemaps`.

## Storage budget (R2 free tier: 10 GB)

Measured for the first GB version (as stored, gzip where applicable): basemap 356 MB (incl.
fonts/sprites), walk 207 MB, cycle 145 MB, drive 78 MB, zones 53 MB, geocode 15 MB:
**about 0.85 GB per version**. Two versions are kept.
