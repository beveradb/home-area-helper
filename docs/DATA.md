# Data contract

Everything the app reads, as published by `pipeline/` to `https://data.homearea.info`.
Paths below are relative to a region version root (`gb/<version>/`) unless they start with `/`.
Where each input comes from, its licence and why it was chosen: [`DATA-SOURCES.md`](DATA-SOURCES.md).

## `/regions.json` (5 min cache)

```json
{"regions": [{"id": "gb", "name": "Great Britain", "version": "2026-11-28", "path": "gb/2026-11-28",
              "bbox": [-8.7, 49.8, 1.8, 60.9], "publishedAt": "…", "previous": "gb/2026-10-30"}]}
```

The only mutable object. Publishing a new version uploads everything under a new prefix, then
rewrites this file (and purges it from the edge). `previous` enables `hah rollback gb`.

An entry also carries the manifest's `area` when it has one (optional; from 2026-12-04, so
entries published before then, and regions clipped to their box, lack it): the ring inside
`bbox` where the region has data. The app uses the list to answer "which region is this point
in?" without loading each region's manifest (`regionAt`, `app/src/data/elsewhere.ts`): first the
coarse outline of each state held in the app (`REGIONS[id].home`, `app/src/config.ts`, made by
`pipeline/scripts/make_home_outline.py`), then `bbox` and `area`.

## `manifest.json`

Schema: `pipeline/hah/manifest.schema.json`; TypeScript type: `engine/src/manifest.ts`.
The app has no hard-coded knowledge of a region: modes, indicators, units, portals,
attribution and file locations all come from here. Key fields:

| Field | Meaning |
|---|---|
| `modes.<mode>.enabled` | Whether the UI offers the mode. A public transport mode (`bus`, `coach`, `train`, `transit`) is on only where the region's timetables have it (`transit.modes`); without `transit` they are off and the app says they're coming |
| `modes.<mode>.label` | The mode's name. For public transport modes in a region with timetables the app uses it as is ("Train, metro & tram", "Train, subway & light rail"); otherwise the locale's words |
| `transit` | Optional (from 2026-12-06). Public transport timetables, below: `stops`, `date` (the Tuesday the timetables are for), `windowStartS` and `windowS` (connection times count from `windowStartS` seconds after midnight; the window ends at `arriveBy`), `trips`, `layers[]` (`id`, tile `z`, `maxSpeedMs`, `cats`), `modes` (each offered mode's categories) and optional `tuning` |
| `roads.<mode>.z` | Tile zoom of that mode's road graph |
| `tuning.<mode>` | `classFactor[16]` (× free-flow time by road class), `urbanFactor` (extra × on roads ≤ 30 mph), `offNetworkCapS`, `closeRadiusM` |
| `zones.indicators[]` | Canonical indicator ids with label and per-nation source domain |
| `zones.indicators[].featured` | Optional. Shown without opening "More detail". Without it: `overall`, `crime` and `education` are |
| `zones.indicators[].words` | Optional. The region's wording for the indicator: `chip` (its name in chips), `help`, `levels` (`{value, label, short}`, including value 0) and `ends` (captions for the two ends of the scale). Without it the app uses the GB deprivation wording |
| `bbox` | `[west, south, east, north]`: the map's extent, and the basemap's |
| `area` | Optional (from 2026-12-04). Where the region has data, when that is less than `bbox`: one closed ring of `[lon, lat]` (first corner repeated last), the pipeline's clip ring (`pipeline/hah/area.py`). The app takes a place only inside `bbox` and, when there is one, inside `area` (`inRegion`, `app/src/coords.ts`): typed coordinates, "Use where I am now" and places in share links. Without it the data fills the box (`gb`, `us-sc`) |
| `locale` | Optional: `en-GB` (default) or `en-US`. Spelling and terms |
| `geocode.postcode` | Optional: `uk` (default; shard = the outward code), `us-zip` (5 digits; shard = the first 3) or `nl` (Dutch "1012 LG"; shard = the four digits, `geocode/pc/1012.json` = `{"1012LG": [lon, lat], …, "1012": [lon, lat]}`, the last the area's middle) |
| `geocode.language` | Optional: `nl` where addresses are written the Dutch way (the number after the street, "Damrak 1"; streets as one word, "Kalverstraat"). Absent: English |
| `geocode.find` | Optional. `{find, findKeys, addr, addrKeys}` path templates for the index of named things and street addresses (below). Without it the app searches postcodes and the gazetteer only |
| `geocode.admin` | Optional. Path of the admin table (`geocode/admin.json`, below): which county, district or state each indexed place is in. Without it a town part must match a place's own name or context |
| `geocode.state` | Optional. `{name, abbr}` of a US region's home state: dropped from the end of what's typed ("…, SC 29201"). Data built before 2026-12-03 lacks it; the app then assumes South Carolina for `us-zip` regions |
| `portals` | Portal ids the region links to (any string; an id without a builder in `engine/src/portals.ts` yields no link). May be empty |
| `listings` | Optional. `{url, channels}`: the in-site listings service, for regions that have one |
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

**Places without data fail a filter.** When a zone filter is on, the engine keeps a location
only if it lies in a zone that has that indicator and meets the threshold
(`engine/src/zones.ts`, `zoneMask`). A location in no zone at all, or in a zone without the
indicator, is left out of the answer: no data is not a pass, and it is not treated as the
lowest decile either. With the filter off, those locations are kept. This is what happens to
sea and anything outside the region, to Scotland under a filter only England publishes, and
in a US state to block groups too small to score and to everywhere over the state line.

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

## `towns.json` (City Finder, from 2026-12-16)

The region's towns of 5,000 people or more and what City Finder can filter them by. Written by the
shared `cities` step (`pipeline/hah/cities/`), after `zones` and `walkability`, whose tiles it
reads. The manifest's optional `cities: {file, count}` names it; versions published before that
key may still hold the file (it was added to live versions), so the app looks for `towns.json`
when the key is absent, and a 404 means the region has no City Finder yet. (Six versions also hold a `cities.json`, an earlier try
without American suburbs that nothing reads; the CDN keeps an address's first answer for a year,
hence the new name.)

```json
{"version": 1, "built": "2026-12-16",
 "criteria": [{"id": "coffee", "label": "Independent cafés", "kind": "count", "how": "…", "source": {"text": "…"}, "levels": [1, 3, 5]}],
 "missing": [{"id": "price", "label": "Typical house price"}],
 "attribution": [{"text": "…", "url": "…"}],
 "towns": [{"id": "peterborough", "name": "Peterborough", "point": [-0.24, 52.57], "people": 180627,
            "outline": [[[lon, lat], …]], "values": {"coffee": 12, "walkable": 0.51}}]}
```

- **Which places are towns.** A built-up area is the 1 km cells of the Global Human Settlement
  Layer's class 21 (suburban) and up, joined edge to edge. Its cells are shared between the OSM
  `place=city|town` points inside it: each goes to the place whose edge is nearest, the edge being
  a circle that holds the place's tagged population (10,000 without a tag) at the area's density its people live at.
  Cells on another country's land (Natural Earth) are left out, so El Paso isn't Ciudad Juárez too.
  An area with neither takes its largest village's or suburb's name. People are summed from the
  100 m population grid (2025).
- A place mapped as a city with 50,000 people or more keeps its own ground beside a bigger one: what
  is in its own circle and nearer to its middle than to the other's. So Jersey City isn't New York,
  and Gatineau keeps its side of the river from Ottawa.
- A place with no population tag takes GeoNames' figure (by name, within about 10 km) for its circle.
  A town whose own middle, or most of its own circle, falls to bigger places is counted with them,
  so no sliver of it is listed at a fraction of its size.
- A few cities whose districts are mapped as towns are put back together by name (`PARTS` in
  `hah/cities/build.py`: Canberra, Darwin, Tauranga).
- **Known cases** (first files, 2026-12-17). A town is its continuous built-up area, so its people can
  differ from the official count. Read low: New York (7.5 million: Staten Island's streets fall
  outside its outline), Kansas City, Kansas (64,000 of 153,000) and Jersey City (169,000 of 264,000),
  divided from a bigger twin by a straight line; Brasília, Halifax and Victoria, listed beside their
  own districts or neighbours; Tauranga until New Zealand's next whole refresh. Read high: towns whose
  limits sit inside a wider built-up area (much of South Carolina, Georgia, Virginia).
- **Whose town it is.** The map reaches past a region's border. A US state has the towns whose own
  point is inside it (Charlotte isn't South Carolina's); a country, every town not on another
  country's land; Great Britain and Northern Ireland, the towns their own small areas cover. A
  state's town is counted whole, people over the line included. `better` is left out for a town
  where fewer than a fifth of the people live in an area with a figure.
- **`values`**: counts; shares of people from 0 to 1; money in the criterion's `unit`. A town with
  no figure has no entry (not a zero). `missing` lists what other regions have and this one doesn't.
- **`coffee`** leaves out chains: a `brand` tag, or a name found five times or more in the region.
- Checks: `hah validate` fails a file with no towns, one over 1 MB compressed, or a town count well
  below the live version's. A timetable refresh restores the file and names it again.

### `prices.json` (beside `towns.json`, from 2026-12-18)

Where the towns have a `price` (Great Britain), each town's typical price by type of home, for the
"Type of home" choice. A file of its own so a live version could be given it without `towns.json`
changing (`scripts/backfill_prices.py` added it to gb/2026-12-11); whole builds write it with the
towns (`Side` in `hah/cities/build.py`) and name it on the criterion, `"byType": "prices.json"`. The
app asks for it only where the towns name it (or for gb, whose live towns came before the name):
the edge keeps a 404 like a file, so asking on the chance would hide a file added later. A timetable
refresh copies it over with the rest of the version, and a whole build whose towns step fails keeps
the live one with the live towns. A town has a type only where 20 or more sold.

```json
{"version": 1, "built": "2026-12-18", "of": "price", "how": "…",
 "types": [{"id": "flat", "label": "Flat", "price": "Typical flat price"}],
 "towns": {"peterborough": {"flat": 123000, "terraced": 190000, "semi": 237000, "detached": 318000}}}
```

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

## `transit/` (HAHS and HAHT v1, from 2026-12-06)

Public transport for one ordinary weekday morning, written by `pipeline/hah/transit.py` and read by
`engine/src/transit.ts`. Every *connection* (a vehicle running between two consecutive timed
stops) that arrives by `arriveBy` and leaves at most `windowS` (2 hours) before it.

- `transit/stops.bin`: `"HAHS" | u8 version=1 | u8[3] | u32 n | i32 lonE6[n] | i32 latE6[n]`. Every
  stop a connection uses, numbered across the region's feeds.
- `transit/<layer>/<z>/<x>/<y>.bin`: the connections whose departure stop is in that tile.
  `"HAHT" | u8 version=1 | u8 layer (0 local, 1 fast) | u8 z | u8 0 | u32 x | u32 y | u32 m |
  u32 depStop[m] | u32 arrStop[m] | u32 trip[m] | u16 dep[m] | u16 arr[m] | u8 cat[m]`
  (times in seconds after the window's start), sorted latest arrival first, then a trip's earlier
  stop first. The category byte's top bits: `0x40` no boarding at the departure stop, `0x80` no
  alighting at the arrival stop (GTFS `pickup_type` / `drop_off_type` 1).
- Categories (`cat`): 1 bus, 2 coach, 3 rail, 4 metro, 5 tram, 6 ferry, 7 other (cable car,
  funicular). Modes: `bus` = bus; `coach` = coach; `train` = rail, metro, tram, other;
  `transit` = all. A mode is offered where the window has 200 or more of its connections.
- Layers: `local` (bus, metro, tram, other) at z10, `fast` (rail, coach, ferry) at z7. The engine
  loads a layer's tiles as far from everything reached as its `maxSpeedMs` (18 and 75 m/s, as
  the crow flies) could carry someone in the time left.

Sizes (2026-12-15 timetables, raw; served gzipped at about 40%):

| Region | Connections | Stops | Size | Largest tile |
|---|---|---|---|---|
| `gb` | 1,725,604 | 262,142 | 31 MB | 3.7 MB (central London) |
| `nl` | 272,728 | 42,423 | 5.0 MB | |
| `us-ny` | 684,203 | 94,812 | 13 MB | |
| `us-ca` | 313,829 | 60,119 | 6.2 MB | |
| `us-tx` | 201,487 | 36,978 | 3.8 MB | |
| `us-nc` | 78,085 | 19,217 | 1.7 MB | |
| `us-sc` | 26,177 | 7,481 | 0.6 MB | |

## `geocode/`

- `pc/<OUTWARD>.json`: `{"PE11QL": [lon, lat], …}` from OS Code-Point Open (BNG → WGS84).
  Central London's lettered districts also have a parent (`W1.json`, `EC1.json`) holding one
  entry, the middle of its postcodes, so "W1" can be searched.
- `names/<kk>.json`: `[[name, kind, lon, lat, rank, context, alt, admin], …]`, sorted by rank,
  where `kk` is the first two letters of a normalised word in the name (each entry is listed
  under every word). Kinds: city, town, village, suburb, quarter, neighbourhood, hamlet,
  locality, isolated_dwelling, island, county, station (railway stations, halts, tram, metro and
  subway stops), university, hospital. `context` is a nearby bigger city/town for
  disambiguation; `alt` the other names it goes by, `"; "`-separated (short, official, Welsh,
  Gaelic and former names, and airport codes), or `""`; `admin` its entry in `admin.json`.
  Older data stops after `context` or `alt`.
- `admin.json` (from 2026-12-03, `pipeline/hah/admin.py`): `{"areas": [{names, show?, also?,
  away?}, …]}`, one entry per combination of administrative areas a place can be in. `names`
  are the areas, finest first (GB: district then county, from OSM `admin_level` 8, 6 and 5; US:
  county then state, levels 6 and 4); `show` the one shown beside a result ("Village, near
  Bristol, South Gloucestershire"); `also` other names that match but aren't shown (Welsh names,
  "SC"); `away` when the place is outside a US region's home state (it then ranks after places
  at home of the same name). "Wick, South Gloucestershire" and "Georgetown, SC" rely on it.
  The counties themselves are also `names` rows of kind `county`, except where a town of the
  same name is close by.
- `near/<ix>_<iy>.json`: `[[name, kind, lon, lat, rank], …]`, sorted by rank: the places (not
  stations, universities or hospitals) whose point falls in the map cell
  `ix = floor(lon / cellLon)`, `iy = floor(lat / cellLat)`. The cell size and path are in
  `manifest.geocode.near` (`{path, cellLon, cellLat}`; GB uses 0.5° x 0.25°, 367 cells, 2.9 MB).
  The app uses it to name result areas ("Meanwood & Chapel Allerton"). It's optional: without
  it, areas are described by position ("3 miles north of Leeds station").
- `find/` and `addr/` (from 2026-12, `pipeline/hah/find.py`): everything else OpenStreetMap names
  (shops, offices, schools, parks, campus buildings; not benches, ATMs or houses) and every
  address OSM maps, so the search finds "Welsh Humanities Building" or "1620 College St".
  - `find/<key>.json`: `[[name, kind, lon, lat, rank, context, alt, admin], …]` (the
    gazetteer's shape), best first. `kind` is readable ("Fast food", "University building",
    "Residential area" for housing estates and US subdivisions, "Apartments", "Military base",
    "Services", "Motorway junction"); `context` is the thing's own address and the nearest town
    ("1620 College Street, Columbia"). Rank comes from the kind, plus 3,000 for things with a
    Wikipedia or Wikidata link (the Big Ben people mean). Motorway junctions are named from the
    motorway's ref and the junction's ("M62 J26", "I 26 Exit 101"), with the other ways people
    write them as `alt`.
  - `addr/<key>.json`: `[[street, context, [[number, lon, lat], …], ranges, admin], …]`
    (`ranges` is `[]` when there are none; older data has no `admin` and may stop at the
    numbers): one row per
    street and town (two distant streets of one name stay two rows); `context` is the town and
    the postcode most of its addresses share. Every named OSM street is included: one with no
    mapped numbers has a single `["", lon, lat]` saying where it is. US regions add `ranges`,
    the Census TIGER/Line address ranges for each side of each block, `[from, to, lon1, lat1,
    lon2, lat2]` with numbers running from the first point to the last; the app places a number
    OSM doesn't map along its block ("612 Joan St", shown as an approximate position). TIGER
    ADDRFEAT is downloaded per county (every county whose internal point is in the region's box:
    154 for South Carolina's) and cached in `hah-data-cache/us/tiger2025/`. Where a region has
    a public register of address points (South Carolina's NG911 points, from 2026-12-03b;
    `pipeline/hah/address_points.py`), they join OSM's addresses in the numbers list, and the
    register's point is kept where both have a number. Sources: `docs/DATA-SOURCES.md`.
  - `<key>` is a word prefix, at least three characters. A row is filed under every word of its
    name (and the distinctive words of its street); a street under its distinctive words
    ("main" for "North Main Street"). `find/keys/<c>.json` and `addr/keys/<c>.json` map each key
    starting with `c` to its row count, or `-1` when its shard was over 250 KB and was split into
    longer keys (words exactly that long are under `<key>_`). The app looks up the keys for the
    words typed and fetches the smallest shard. A word too common to split ("church") keeps
    its best-ranked rows only; in `addr`, a word whose rows weigh over 2 MB ("creek") keeps only
    the streets filed under no lighter word (`WORD_CAP`).
  - Street abbreviations (`st`, `rd`, `n`, …) are spelled out on both sides: `STREET_WORDS` in
    `find.py` and `geocode.ts` must match. Apostrophes join words ("McDonald's" = mcdonalds).
  - Sizes (2026-12-02): GB 1.05M named things, 5.15M addresses on 255k streets, 26k files,
    about 500 MB raw; South Carolina 141k named things, 858k addresses on 60k streets, 8.5k
    files, 100 MB raw. Built in 7 min (GB) and 45 s (SC), most of it the single osmium pass.
    South Carolina with its 911 points (2026-12-03b): 3.0M points and 858k OSM addresses on 460k
    street rows, 10.3k addr files, 273 MB raw; largest `oak_` 1.7 MB; geocode step 4 min.

Coordinates, map links (Google, Apple, OpenStreetMap, Bing, `geo:`) and Plus Codes need no
data: `app/src/coords.ts` reads them. Short links (`maps.app.goo.gl`) can't be followed
without asking Google, so the app explains how to get the full link instead.

## `counts.json`

Written by `hah validate` (after `hah build`, before `hah publish`) and published with the
build: how many rows each index and layer holds. The next build's validation compares its counts
with the live version's and fails on a drop over 10% (docs/OPERATIONS.md, "Validating a build").

## `basemap/`

`gb.pmtiles` is a Protomaps planet extract (z0–12, 350 MB; MapLibre over-zooms beyond z12). Every object must stay under Cloudflare's 512 MB edge-cache limit: a z13 extract (746 MB) was served as full-file 200 responses to browser range requests, which broke the map, so `hah publish` refuses objects over 500 MB, plus `fonts/` (Noto glyph PBFs)
and `sprites/v4/{light,dark}`. Styled in the app with `@protomaps/basemaps`.

A country whose basemap is over that limit is split into files by zoom (`basemap_bands` on its
`Country`): `<key>.pmtiles` for the low zooms, `<key>-z12.pmtiles` and so on, listed in the
manifest's `basemap.more` (`{file, minzoom, maxzoom}`); the app reads each tile from the file whose
band holds its zoom. Some bands are too big even alone: Canada as one region is 1.2 GB at z0–11,
1.1 GB at z12 and 2.2 GB at z13 (pmtiles dry runs against the 2026-12-07 build). So a band whose
extract would be over 450 MB (`basemap.SPLIT_BYTES`, under the 500 MB with room for the dry run's
rounding) is also split **by area**, automatically, with no setting on the region: into vertical
stripes of whole tile columns at the band's minzoom, halved west to east until each piece measures
under the limit (`pmtiles extract --dry-run`, which reads only directories), each extracted with
the outline (or box) cut to its columns. The stripes are `<key>-z<lo>-0.pmtiles`, `-1`, … west to
east, each a `more` entry with the band's zooms and `"x": [x0, x1]`: tile columns x0 ≤ x < x1 at
`minzoom`, contiguous across the band. A tile at zoom z is in the stripe holding `x >> (z - minzoom)`,
so each tile is in exactly one file. The first band can't be striped at z0 (one tile), so it keeps
as many low zooms whole in `<key>.pmtiles` as fit and stripes the rest (e.g. z0–10 whole, z11 in
stripes). A split is remembered in the cache (`basemap/<name>.plan.json`), so a rebuild doesn't
measure again; a band that fits is built exactly as before. The shape (the columns are made up):

```json
"basemap": {"file": "basemap/ca.pmtiles", "maxzoom": 13, "more": [
  {"file": "basemap/ca-z11-0.pmtiles", "minzoom": 11, "maxzoom": 11, "x": [337, 465]},
  {"file": "basemap/ca-z11-1.pmtiles", "minzoom": 11, "maxzoom": 11, "x": [465, 726]},
  {"file": "basemap/ca-z12-0.pmtiles", "minzoom": 12, "maxzoom": 12, "x": [674, 930]},
  …
  {"file": "basemap/ca-z13-7.pmtiles", "minzoom": 13, "maxzoom": 13, "x": [2600, 2900]}]}
```

`hah validate` checks that each file is there and under the limit, that the bands follow on, and
that each band's stripes are one contiguous run of columns.

## Storage budget (R2 free tier: 10 GB)

Measured for the first GB version (as stored, gzip where applicable): basemap 356 MB (incl.
fonts/sprites), walk 207 MB, cycle 145 MB, drive 78 MB, zones 53 MB, geocode 15 MB:
**about 0.85 GB per version**. Two versions are kept. Walkability (from 2026-11-29) adds 43 MB:
346k band polygons from 13.8M scored 100 m cells (of 93.5M in the GB box).

## South Carolina (`us-sc`)

The first US state. Adapter: `pipeline/hah/regions/us_sc.py` (everything that is South
Carolina's is in its `STATE` block). Live since 2026-11-30.

### Extent

The region box is `[-83.9, 31.6, -78.0, 35.7]`: the state plus about 30 miles, so a commute to
Charlotte, Augusta or Savannah works. Roads, places, ZIP codes, the basemap and walkability
cover the whole box. **The index covers South Carolina only**: over the state line there are
no zones, so a hardship filter leaves those places out (see "Places without data fail a
filter" above).

### Sources and licences

| Data | Source | Licence |
|---|---|---|
| Roads, places, walkability destinations | Geofabrik `north-america/us/{south-carolina,north-carolina,georgia}-latest.osm.pbf` (167, 432 and 359 MB), merged and clipped to the box with `osmium` into `hah-data-cache/us/us-sc-buffered.osm.pbf` (469 MB) | ODbL 1.0, © OpenStreetMap contributors |
| Index | ACS 2020–2024 5-year "table-based summary file", eleven national tables (B01003, B25003, C17002, B19013, B23025, B15003, B22010, B25014, B25044, B28002, B27010; 679 MB), read as a stream for the state's block-group and tract rows | US government work, public domain. Credit: "U.S. Census Bureau, 2020–2024 American Community Survey 5-Year Estimates"; the index is ours and is not endorsed by the Census Bureau |
| Block-group boundaries | Census cartographic boundary file `cb_2024_45_bg_500k.zip` (2 MB; NAD83 reprojected to WGS84) | US government work, public domain |
| ZIP codes | Census gazetteer `2026_Gaz_zcta_national.zip` (1 MB): ZCTA internal points. ZCTAs approximate USPS ZIPs; PO-box-only ZIPs are absent | US government work, public domain |
| Basemap | Protomaps daily build, z0–13 extract of the box | ODbL produced work; fonts OFL, sprites BSD-3 |

### The index (`overall`, "Economic hardship")

homearea.info's own index (`pipeline/hah/zones/acs.py`), because no published US index is both
redistributable and free of protected characteristics (`docs/roadmap/05-new-regions.md`). It
is never called "ADI".

1. Ten measures per block group, each oriented so higher means more hardship: income under
   1.5× the poverty line, median household income (negative log), unemployment, adults without
   a high-school diploma, adults without a bachelor's degree, households on food assistance
   (SNAP), more than one person per room, no vehicle, no internet subscription, and ages 19–64
   without health insurance. None is a protected class.
2. A rate with a zero denominator, or a suppressed cell, is missing, not zero. Block groups
   with under 100 people or under 30 households, or with more than 2 missing measures, get no
   score.
3. A missing measure takes its census tract's value, or else the state median.
4. Each measure becomes a z-score across the scored block groups, clipped to ±3; the score is
   their plain mean.
5. Deciles by rank within the state, `10 − floor(10·i/n)`, ties broken by GEOID.
   **10 = least hardship**, like every zone indicator here.

Zone properties: `c` = 12-digit block-group GEOID, `n` = "Block group 1, tract 21.03",
`nat` = `sc`, `overall` = 1–10. South Carolina has 3,408 block groups in the ACS: **3,371 are
scored** (337 per decile, 338 in decile 10) and 37 are not; of those 37, 31 have a boundary
and 6 do not (water only). Unscored block groups are absent from the tileset, so they are
neither shaded nor treated as the lowest decile, and a hardship filter leaves them out. The
pipeline reproduces the validated prototype exactly (all 3,371 deciles; scores equal to
1e-14), checked by the `network`-marked test in `pipeline/tests/test_acs_index.py`.

Survey estimates for areas this small are noisy; the app's help text says so.

### Roads

The `us` profile (`pipeline/hah/roads/profiles.py`): default drive speeds of 105 (motorway),
90, 72, 64, 56, 48, 40 (residential), 16 km/h and links 64–32 km/h; posted `maxspeed` in mph
or km/h applies up to 1.25× the class default; UK "national" limits are not parsed; a
`maxspeed` of zero is ignored (it used to give a zero speed and a divide-by-zero). No tuning
file: the manifest's `tuning` is empty and the engine's defaults apply. **US driving times are
unmeasured** (`docs/ACCURACY.md`). Walking and cycling rules are the same as GB.

### Outputs (`pipeline/out/us-sc`, build of 2026-11-30)

| Output | Files | Size | As stored (gzip where publish applies it) |
|---|---|---|---|
| `roads/walk` (z12) | 3,257 tiles | 128.7 MB | 68.2 MB |
| `roads/cycle` (z11) | 844 tiles | 107.2 MB | 55.9 MB |
| `roads/drive` (z10) | 224 tiles (largest 1.8 MB) | 52.9 MB | 27.9 MB |
| `zones.pmtiles` (z8–12) | 1 | 2.9 MB | 2.9 MB |
| `geocode/` (`pc` 39, `names` 252, `near` 172 files) | 463 | 2.3 MB | 0.7 MB |
| `walkability.pmtiles` (z8–12) | 1 | 8.5 MB | 8.5 MB |
| `basemap/us-sc.pmtiles` (z0–13) | 1 | 133.6 MB | 133.6 MB |
| `basemap/fonts`, `basemap/sprites` | 1,032 | 11.6 MB | 6.4 MB |
| **Total** | | **448 MB** | **about 304 MB** |

The basemap is well under the 500 MB object limit at z13 (GB stops at z12 for that reason).
`walkability-grid.npz` (11 MB, the 100 m score raster) stays local and is not published.

Counts:

| | |
|---|---|
| Block groups scored | 3,371 of 3,408 |
| ZIP codes | 1,085 in 39 three-digit shards (the box takes in parts of North Carolina, Georgia and a corner of Tennessee) |
| Places | 13,768 names in 252 shards; 13,320 places in 172 map cells |
| Walk graph | 4,336,833 nodes, 10,168,673 edges |
| Cycle graph | 3,747,139 nodes, 8,273,531 edges |
| Drive graph | 1,812,638 nodes, 4,157,732 edges |
| Highway ways read | 1,965,858 (19.4M node refs) |
| Walkability | 8,581,262 scored 100 m cells of 25,486,648 in the box; 92,868 band polygons; 114,195 destinations |

Build time (M-series Mac, sources already downloaded): **5 min 36 s**, peak memory 4.3 GB.

| Step | Time |
|---|---|
| zones | 3 s |
| roads | 2 min 31 s the first time (about 35 s of it merging and clipping the three extracts and filtering highways); 1 min 58 s after |
| geocode | 13 s |
| basemap | 9 s (134 MB over range requests) |
| walkability | 2 min 39 s |
| manifest | instant |

### Spot checks (2026-11-30)

Walkability, sampled from `walkability-grid.npz` (the score at the point, then the highest and
the median over a box about 2 km across, 4 km for the rural points):

| Place | At the point | Highest nearby | Median nearby |
|---|---|---|---|
| Charleston, King St at Calhoun St | 99 | 100 | 97 |
| Columbia, Main St at Hampton St | 98 | 100 | 91 |
| Greenville, Main St at Washington St | 99 | 100 | 88 |
| Charlotte NC, Trade and Tryon (over the state line) | 96 | 99 | 90 |
| Allendale town centre | 57 | 60 | 36 |
| Rural Allendale County, near Sycamore | 4 | 6 | 1 (64% of cells have no paths nearby) |
| Rural Allendale County, south-west of Martin | no data | 0 | 0 (86% no paths) |

The three city centres saturate near 100, as every city centre does with this score. OSM shop
and café coverage in South Carolina's cities is enough for the score to work; small towns
have not been checked one by one.

The index: both Kiawah Island block groups (450190021041, 450190021042) are decile 10.
Allendale town centre (450059702012) and Fairfax (450059705002) are decile 1; Allendale
County's ten block groups are five in decile 1, two in 2, one in 4 and two in 5. Mount
Pleasant (I'On) and Columbia (Shandon) are decile 10.

Geocoding: `29401` is in `geocode/pc/294.json` at (-79.932, 32.777); Charlotte (`28202`, and
the city by name) is found too, being inside the box.

## North Carolina (`us-nc`)

The second US state, and the first built by following the playbook in
[`DATA-SOURCES.md`](DATA-SOURCES.md). Adapter: `pipeline/hah/regions/us_nc.py` (one `UsState`; what
every state shares is in `us_state.py`). Built 2026-12-04. Everything
not said here is as for South Carolina above: the index method, the road profile (`us`, no
tuning, driving times unmeasured), the file formats.

### Extent: a ring, not a rectangle

North Carolina is long and slanted. Its rectangle with a 30-mile margin,
`[-84.9, 33.4, -75.2, 37.05]`, takes in Atlanta, Athens, Columbia and the far side of Knoxville,
none within 60 miles of the state line. So the region is clipped to a 14-corner ring around the
state and its margin (`STATE["area"]`, `pipeline/hah/area.py`): Rock Hill, Greenville and
Spartanburg, Myrtle Beach, Florence, the Tri-Cities, Knoxville, Danville and Norfolk are in;
Atlanta, Columbia and Kentucky are out. The roads, places, ZIP codes and Census address ranges
stop at the ring; the manifest's `bbox` is the ring's bounds, and the basemap covers the whole
rectangle, so the map never goes blank. Inside the rectangle but outside the ring there is a map
and no roads, so the ring is published as the manifest's `area` (and in `regions.json`), and the
app treats a point outside it as outside the region: coordinates in Columbia typed on North
Carolina's map offer "Switch to South Carolina"; coordinates in Atlanta are "outside the places
we have maps for".

**Whose town is it?** The two Carolinas' data overlaps for 30 miles either side of their line,
so a point there is in both regions. The app decides by the state itself: a coarse outline of
each state (about 60 corners, within a kilometre or two of the shared line, pushed out to sea
along the coast) is held in `app/src/config.ts`, made by `pipeline/scripts/make_home_outline.py
45 37`. Greenville, Rock Hill and Fort Mill are South Carolina's; Charlotte and Gastonia North
Carolina's. Outside both outlines, the region whose data reaches the point (Augusta: South
Carolina; Knoxville: North Carolina).

**The index covers North Carolina only**, ranked within North Carolina (a decile here is not
comparable with South Carolina's). The two states' regions overlap around Charlotte, Gastonia and
Rock Hill on purpose; each ranks hardship only on its own side.

### Sources and licences

| Data | Source | Licence |
|---|---|---|
| Roads, places, walkability destinations | Geofabrik `north-america/us/{north-carolina,south-carolina,georgia,tennessee,virginia}-latest.osm.pbf` (432, 167, 359, 192 and 430 MB, all cut 2026-12-03 23:00 UTC), merged and clipped to the ring with `osmium` into `hah-data-cache/us/us-nc-buffered.osm.pbf` (683 MB) | ODbL 1.0, © OpenStreetMap contributors |
| Index | The same eleven national ACS 2020–2024 tables as South Carolina (already cached), rows for state 37 | US government work, public domain; credited as for South Carolina |
| Block-group boundaries | Census cartographic boundary file `cb_2024_37_bg_500k.zip` (3.9 MB) | US government work, public domain |
| ZIP codes | Census gazetteer `2026_Gaz_zcta_national.zip`, ZCTAs whose point is inside the ring | public domain |
| Address ranges | Census TIGER/Line 2025 ADDRFEAT for the 182 counties whose point is inside the ring (100 in North Carolina, 33 in Virginia, 21 in Tennessee, 17 in South Carolina, 11 in Georgia) | public domain |
| Address points | AddressNC, NC OneMap's statewide file of 2026-11-24 (`AddressNC-addresses-11-24-2026.zip`, 1,019 MB; 6,313,827 rows), less Wayne and Ashe counties, held out as the search answer key | "free and unrestricted use" (nconemap.gov/pages/terms) |
| Basemap | Protomaps daily build, z0–13 extract of the rectangle | ODbL produced work; fonts OFL, sprites BSD-3 |

### Outputs (`pipeline/out/us-nc`, build of 2026-12-04)

| Output | Files | Size | As stored (gzip where publish applies it) |
|---|---|---|---|
| `roads/walk` (z12) | 3,773 tiles (largest 2.8 MB) | 167.6 MB | 88.3 MB |
| `roads/cycle` (z11) | 999 tiles | 137.4 MB | 71.6 MB |
| `roads/drive` (z10) | 268 tiles (largest 1.8 MB) | 64.0 MB | 34.1 MB |
| `zones.pmtiles` (z8–12) | 1 | 5.5 MB | 5.5 MB |
| `geocode/addr` (streets, addresses, ranges) | 13,989 (largest `main_` 1.95 MB) | 388.7 MB | 110.4 MB |
| `geocode/find` (named things) | 6,920 (largest `church_` 1.0 MB) | 76.0 MB | 24.1 MB |
| `geocode/` the rest (`pc` 47, `names` 284, `near` 215 files, `admin.json`) | 547 | 4.0 MB | 1.2 MB |
| `walkability.pmtiles` (z8–12) | 1 | 11.7 MB | 11.7 MB |
| `basemap/us-nc.pmtiles` (z0–13, the whole rectangle) | 1 | 228.3 MB | 228.3 MB |
| `basemap/fonts`, `basemap/sprites` | 1,032 | 11.6 MB | 6.4 MB |
| **Total** | 27,533 | **1,095 MB** | **about 582 MB** |

That is nearly twice South Carolina's (about 390 MB as stored with its address points): the
state has twice the people, and the address index alone is 110 MB. The basemap at z13 is 228 MB
for the rectangle (z12 would be 96 MB); it stays the rectangle so the map is never blank beside
the ring. `walkability-grid.npz` (16 MB) stays local.

Counts:

| | |
|---|---|
| Block groups scored | 7,036 of 7,111 (704 or 703 per decile); of the 75 unscored, 47 have a boundary and 28 are water only |
| ZIP codes | 1,416 in 47 three-digit shards (inside the ring: all of North Carolina's, and the margin's) |
| Places | 21,768 names in 284 shards; 19,987 places in 215 map cells; 232 combinations of county and state (every neighbouring state is named: see below) |
| Named things | 197,459 rows in 6,884 shards; 2,868 motorway junctions |
| Streets | 603,526 rows in 13,953 shards, from 712,596 named OSM street ways, 1,645,082 OSM addresses, 2,401,529 Census block sides (182 counties) and 6,222,075 AddressNC rows (91,709 more held out) |
| Walk graph | 5,664,817 nodes, 13,208,751 edges |
| Cycle graph | 4,825,415 nodes, 10,581,217 edges |
| Drive graph | 2,210,750 nodes, 5,008,330 edges |
| Walkability | 10,481,456 scored 100 m cells of 37,349,588 in the rectangle; 154,598 destinations |

Build time (M-series Mac, 36 GB, sources already downloaded): **13 min 31 s** with the merged
extract cached, 14 min 54 s the first time; peak memory **6.9 GB** (the geocode step, holding
6.2M address rows; 3.4 GB without them).

| Step | Time |
|---|---|
| zones | 3 s |
| roads | 3 min 54 s the first time (about 50 s merging and clipping five extracts, then filtering highways); 2 min 53 s after |
| geocode | 6 min 20 s to 6 min 30 s (3 min 53 s with `HAH_NO_ADDRESS_POINTS=1`); the first time, a minute or two more fetching 123 counties' address ranges |
| basemap | 11 s (228 MB over range requests) |
| walkability | 3 min 57 s |
| manifest | instant |
| `hah validate` | 17 s: 0 failed, 0 warnings, 21 checks (the counts check is skipped until the region is live) |

**Neighbouring states are named.** A clip cuts a neighbour's boundary where it leaves the area,
and a cut boundary can't say what is inside it: in the first build Rock Hill was in "York County"
and no state, so "Rock Hill, SC" found a school in Tennessee. Regions clipped to a ring now keep
every boundary relation that touches the ring whole (`osmium extract --strategy smart -S
types=boundary`, +0.9 MB of extract), and `build_find(within=…)` drops the few things that come
with them from beyond the ring (a state's capital is a member of its boundary). The admin table
went from 104 entries with a state, all North Carolina, to 231: North Carolina 105, Virginia 51,
Tennessee 31, South Carolina 26, Georgia 18. South Carolina's region is still clipped the old
way (its neighbours have counties and no state) until its extract is rebuilt.

### Spot checks (2026-12-04)

Walkability, sampled from `walkability-grid.npz` as for South Carolina (the score at the point,
then the highest and the median over a box about 2 km across, 4 km for the rural points):

| Place | At the point | Highest nearby | Median nearby |
|---|---|---|---|
| Raleigh, Fayetteville St at Hargett St | 96 | 100 | 88 |
| Charlotte, Trade and Tryon | 96 | 99 | 88 |
| Asheville, Pack Square | 95 | 96 | 81 |
| Wilmington, Front St at Market St | 99 | 100 | 71 |
| Durham, Main St at Corcoran St | 87 | 98 | 80 |
| Chapel Hill, Franklin St at Columbia St | 96 | 98 | 74 |
| Boone, King St | 93 | 93 | 75 |
| Goldsboro town centre | 98 | 99 | 68 |
| Cary, a subdivision off Davis Drive | 25 | 53 | 15 |
| Rock Hill SC, Main St (over the state line) | 73 | 78 | 50 |
| Swan Quarter, Hyde County (a village) | 14 | 14 | 1 (49% of cells have no paths nearby) |
| Rural Hyde County, near Fairfield | no data | 33 | 0 (72% no paths) |
| Rural Ashe County, near Creston | no data | 0 | 0 (59% no paths) |

City and college-town centres are in the 90s, a car suburb in the 20s, the countryside near
zero: the same picture as South Carolina, so OpenStreetMap's shops and cafés are mapped well
enough in North Carolina's towns for the score to work. Small towns were not checked one by one.

The index, by the block group containing a point (the points were chosen by hand for
neighbourhoods with a well-known reputation; they are a sanity check, not a validation):

| Place | Block group | Decile (10 = least hardship) |
|---|---|---|
| Raleigh, Hayes Barton | 371830516003 | 10 |
| Chapel Hill, Meadowmont | 371350121031 | 10 |
| Charlotte, Myers Park | 371190027021 | 10 |
| Charlotte, Ballantyne | 371190058601 | 10 |
| Asheville, Biltmore Forest | 370210021011 | 10 |
| Cary, Preston | 371830536161 | 9 |
| Wilmington, Landfall | 371290117031 | 9 |
| Wilmington, Porters Neck | 371290123004 | 9 |
| Durham, East Durham (Driver St) | 370630010014 | 7 |
| Goldsboro, south of the centre | 371910014012 | 3 |
| Charlotte, Grier Heights | 371190023002 | 1 |
| Charlotte, West Boulevard | 371190039022 | 1 |
| Raleigh, South Park | 371830509003 | 1 |
| Rocky Mount, the Edgecombe side | 370650203001 | 1 |
| Lumberton, south side | 371559608021 | 1 |
| Kinston, east side | 371070102003 | 1 |
| Scotland Neck, Halifax County | 370839311021 | 1 |

The affluent places are 9 or 10 and the poor ones 1, with one surprise: the East Durham point
is decile 7 (that block group has been changing fast; a block group is small, and the survey
covers 2020 to 2024).

Search: the scorecard is in `ACCURACY.md` ("North Carolina"). The example on the first screen
(20 minute bike ride to NC State University, very walkable) returns two areas, "Raleigh" (4.5
sq miles, walkability 85) and "College Park & Lincoln Park". Listings: Redfin's
`north-carolina` market honours a polygon in Raleigh and over the line in Fort Mill
(`listings/README.md`).

## Texas (`us-tx`)

The third US state, and the first made after US states were merged into one module
(`pipeline/hah/regions/us_state.py`; Texas's own configuration is `us_tx.py`). Built
2026-12-04. Everything not said here is as for South Carolina and North Carolina above.

### Extent: a drawn ring, less Mexico

Texas's rectangle with a 30-mile margin takes in a third of Oklahoma, half of Louisiana and much
of northern Mexico. The ring (38 corners) is drawn by `pipeline/scripts/make_area.py 48`: the
Census outline of the state widened by 30 miles in an equal-area projection, less every other
country's land (Natural Earth 1:10m), simplified outwards. Its bounds, the `bbox`, are
`[-107.23, 25.24, -92.87, 37.06]`. Shreveport, Texarkana, Lake Charles, Las Cruces, Hobbs,
Lawton, Durant and Guymon are in; Oklahoma City, Albuquerque, Little Rock, Lafayette and
Monterrey are out (`tests/test_us_tx.py`). The ring stays up to about 10 km outside the Rio
Grande, so the edge of Ciudad Juárez, Nuevo Laredo and Matamoros is inside it; the US extracts
have nothing there, so nothing is found or reached. Kansas is touched only by the simplified
ring's overreach (0 km² within the true margin), so its extract isn't used.

The home outline (`app/src/config.ts`) comes from `make_home_outline.py 45 37 48`; the two
Carolinas' outlines are unchanged by it.

### Sources and licences

| Data | Source | Licence |
|---|---|---|
| Roads, places, walkability destinations | Geofabrik `north-america/us/{texas,oklahoma,new-mexico,louisiana,arkansas}-latest.osm.pbf` (730, 171, 137, 148 and 101 MB, all the same day's, downloaded 2026-12-04), merged and clipped to the ring | ODbL 1.0, © OpenStreetMap contributors |
| Index | The same national ACS 2020–2024 tables, rows for state 48: 18,416 block groups scored | public domain |
| Block-group boundaries | `cb_2024_48_bg_500k.zip` | public domain |
| ZIP codes | Census ZCTA gazetteer, inside the ring: 2,335 | public domain |
| Address ranges | TIGER/Line 2025 ADDRFEAT for the counties inside the ring: 3,159,467 block sides | public domain |
| Address points | StratMap Address Points 2026 (TxGIO; `stratmap-2026-address-points_48_ap.zip`, 331 MB, 12.14M points), less McLennan and Milam counties (120,227 points), held out as the search answer key: 12,020,243 points read into the index. 78% carry a ZIP, 90% a town. **Corpus Christi (Nueces County) has none** | CC0 1.0 |
| Basemap | Protomaps daily build, z0–13 extract of the rectangle (344 MB) | ODbL produced work; fonts OFL, sprites BSD-3 |

### Outputs (`pipeline/out/us-tx`, build of 2026-12-04)

| Output | Files | Size | As stored |
|---|---|---|---|
| `roads/walk` (z12) | 12,783 tiles (largest 1.7 MB) | 265.3 MB | 140.4 MB |
| `roads/cycle` (z11) | 3,318 tiles | 220.1 MB | 114.8 MB |
| `roads/drive` (z10) | 874 tiles (largest 4.9 MB) | 118.1 MB | 61.8 MB |
| `zones.pmtiles` (z8–12) | 1 | 11.4 MB | 11.4 MB |
| `geocode/addr` (897,062 street rows, 1.8M OSM addresses, 12.0M points, 3.2M ranges) | 18,362 (largest `main_` 2.31 MB) | 617.7 MB | 169.4 MB |
| `geocode/find` (275,979 named things) | 9,139 (largest `church_` 1.0 MB) | 106.4 MB | 33.5 MB |
| `geocode/` the rest (`pc`, `names` 18,027 places, `near`, `admin.json`) | 1,119 | 3.6 MB | 1.2 MB |
| `walkability.pmtiles` (z8–12) | 1 | 16.8 MB | 16.8 MB |
| `basemap/us-tx.pmtiles` (z0–13) | 1 | 343.9 MB | 343.9 MB |
| `basemap/fonts`, `basemap/sprites` | 1,032 | 17 MB | about 6 MB |
| **Total** | 46,631 | **1,715 MB** | **about 900 MB** |

The build took 22 minutes (roads 5, geocode 11, walkability 5.5) with 9.3 GB peak memory, on
the Mac. `hah validate`: 22 checks pass. Search: see `ACCURACY.md` (Texas, 2026-12-04).


## New York (`us-ny`)

The fourth US state, configuration only (`pipeline/hah/regions/us_ny.py`). Built 2026-12-05.
Everything not said here is as for Texas and the Carolinas above.

### Extent: a drawn ring, less Canada and a spike over Montreal

The ring (`scripts/make_area.py 36`: the Census outline widened by 30 miles, less other
countries' land) reaches Pennsylvania (24,023 km² of the margin), Vermont (12,680), Connecticut
(8,426), New Jersey (8,246), Massachusetts (3,883) and Rhode Island (1,021). **New York City's
commute shed is in New Jersey and Connecticut**: Jersey City, Newark, Hoboken, Paterson, Trenton,
Stamford, Greenwich and Danbury are in. Where the ring subtracts Canada's land it left the St
Lawrence's water, and the simplified ring bridged it to take in the island of Montreal; that
spike was cut out by hand (four corners, noted in `us_ny.py`), and the Census outline of the
state is still wholly inside (checked: 0 km² outside). Toronto, Kingston, Ottawa, Montreal,
Harrisburg, State College, Hartford and Montpelier are out (`tests/test_us_ny.py`). Its bounds,
the `bbox`, are `[-80.41, 40.0, -71.2, 45.15]`.

The home outline (`app/src/config.ts`) comes from `make_home_outline.py 45 37 48 36`. New York's
first came out in two pieces (Fishers Island, off Connecticut, where the outline isn't pushed out
to sea because another state's waters are near); the script now joins pieces by the smallest
closing that does. The other three outlines are unchanged by it.

### Sources and licences

| Data | Source | Licence |
|---|---|---|
| Roads, places, walkability destinations | Geofabrik `north-america/us/{new-york,pennsylvania,vermont,connecticut,new-jersey,massachusetts,rhode-island}-latest.osm.pbf` (500, 352, 46, 218, 166, 312 and 53 MB, the same day's, downloaded 2026-12-05), merged and clipped to the ring | ODbL 1.0, © OpenStreetMap contributors |
| Index | The national ACS 2020–2024 tables, rows for state 36: 15,447 block groups scored | public domain |
| Block-group boundaries | `cb_2024_36_bg_500k.zip` | public domain |
| ZIP codes | Census ZCTA gazetteer, inside the ring: 2,894 | public domain |
| Address ranges | TIGER/Line 2025 ADDRFEAT for the counties inside the ring: 2,109,018 block sides | public domain |
| Address points | NYS SAM (`SAM_Master_Statewide_Database.gdb.zip`, 336 MB, 6.58M points, New York City included), primary and active points only, less Broome and Schoharie counties (109,021 points), held out as the search answer key: 5,347,522 points read into the index | CC0 |
| Basemap | Protomaps daily build, z0–13 extract of the rectangle (405 MB) | ODbL produced work; fonts OFL, sprites BSD-3 |

### Outputs (`pipeline/out/us-ny`, build of 2026-12-05)

29,122 files, 1,278 MB raw. Roads: walk 179 MB, cycle 119 MB, drive 56 MB; the search index
521 MB (484,147 street rows from 7.0M addresses, 313,544 named things; largest address shard
`main_.json` 4.2 MB raw, 1.12 MB gzipped: a Main Street in nearly every town, filed only under
"main", so `hah validate`'s shard limit went from 3 to 4.5 MB); walkability 14 MB; zones 6 MB.
The build took 17 minutes and 9.0 GB at its peak (roads 3 min, geocode 9, walkability 5).


## California (`us-ca`)

The fifth US state (`pipeline/hah/regions/us_ca.py`). Built 2026-12-05. Everything not said here
is as for the other states above.

### Extent: a drawn ring, less Mexico (redrawn along the border)

The ring (`scripts/make_area.py 06`) reaches Nevada (45,520 km² of the margin), Oregon (19,111)
and Arizona (18,938): Reno, Carson City, Lake Tahoe's Nevada shore, Yuma, Lake Havasu City,
Laughlin, Brookings, Klamath Falls and Medford are in; Las Vegas, Phoenix and Fallon are out.
`make_area`'s ring reached 50 km into Baja California, taking in Tijuana and Mexicali, so its
southern corners were redrawn by hand just south of the border (San Ysidro, Calexico and San Luis
in; Tijuana, Mexicali and Ensenada out; `tests/test_us_ca.py`). The Census outline of the state is
wholly inside. Bounds: `[-125.1, 32.23, -113.5, 42.54]`. Home outline: `make_home_outline.py 45 37
48 36 06` (the other four unchanged).

### Sources and licences

| Data | Source | Licence |
|---|---|---|
| Roads, places, walkability destinations | Geofabrik `north-america/us/{california,nevada,oregon,arizona}-latest.osm.pbf` (1,339, 124, 256 and 307 MB, downloaded together 2026-12-05), merged and clipped to the ring | ODbL 1.0, © OpenStreetMap contributors |
| Index | The national ACS 2020–2024 tables, rows for state 06: 25,416 block groups scored | public domain |
| Block-group boundaries | `cb_2024_06_bg_500k.zip` | public domain |
| ZIP codes | Census ZCTA gazetteer, inside the ring: 1,953 | public domain |
| Address ranges | TIGER/Line 2025 ADDRFEAT for the counties inside the ring: 2,744,763 block sides | public domain |
| Address points | **No statewide register.** OpenAddresses' 112 California sources (58 counties, 54 cities; with Andrew's account), merged by `scripts/make_openaddresses_csv.py ca 06` into `us/oa-ca-addresses.csv`: 15,043,227 points after 3.9M repeats, each tagged with its Census county. Less Solano and Shasta (250,084), held out as the search answer key: 14,789,395 read into the index | per source; used whatever the terms (Andrew, 2026-12-05; `DATA-SOURCES.md`) |
| Basemap | Protomaps daily build, z0–13 extract of the rectangle (287 MB) | ODbL produced work; fonts OFL, sprites BSD-3 |

### Outputs (`pipeline/out/us-ca`, build of 2026-12-05)

43,886 files. Roads: walk 274 MB (8,848 tiles), cycle 190 MB, drive 87 MB; the search index 813 MB
(739,149 street rows; largest address shard `street_.json` 2.3 MB, so no shard-format change was
needed); walkability 17 MB; zones 10 MB. Roads 6 min, walkability 7, geocode 13; 9.0 GB at the
peak. The OpenAddresses merge takes 4 minutes and 9 GB.

## The other US states (`us-xx`, from 2026-12-08)

Every state after the first five is built the same way, from a module scaffolded by
`scripts/make_us_state.py` (`docs/ADDING-A-REGION.md`, "Adding another US state"):

- **Extent:** the state plus 30 miles, less other countries' land, as a ring from
  `scripts/make_area.py` (Washington's cut back by hand round Vancouver, British Columbia;
  Colorado's is its margin's rectangle). Extracts: every state with 50 km² or more inside the
  margin, all cut the same day (2026-12-07), plus the file of every state's boundary
  (`DATA-SOURCES.md`, "Geofabrik state extracts").
- **Neighbourhood measure:** the same "Economic hardship" index from the Census's ACS, ranked
  within the state.
- **Address points:** OpenAddresses' sources for the state (`DATA-SOURCES.md`, "OpenAddresses,
  state by state"; every source in `OPENADDRESSES-US.md`), two counties or ZIP codes held out.
- **Public transport:** every active Mobility Database feed whose box touches the state's, and
  Flix's; timetables for Tuesday 2026-12-15.
- **Homes:** the listings service (Redfin, Realtor.com, RentCast), and Redfin's box links.
- **Basemap:** z13 for every state (the largest files are Alaska's, 397 MB, and Florida's, 352 MB).
- **Alaska and Hawaii** have rings drawn by hand (`HAND_RINGS` in `make_us_state.py`). Alaska's
  follows the Canadian border from about 30 miles outside and stops at the antimeridian: the Near
  Islands beyond it (Attu, Shemya) are left out, because a region's box can't cross 180°. Its own
  state boundary doesn't assemble from the extract, so its boroughs show without "Alaska" after
  them (`hah validate` warns). Hawaii is the eight main islands and 30 miles of sea. Both are
  drawn on the overview map's second level as insets in the sea west of the 48 states
  (`insetFor` in `OverviewMap.tsx`).

Built on 2026-12-08 on the Mac while three or four other builds ran: Vermont took 4 minutes alone,
Florida 31 minutes in company. What each published state holds:

<!-- states-table:start (pipeline numbers; regenerated as states are published) -->
| State | Extracts merged | Address points in the index (held out) | Held out | Block groups | Timetable connections (07:00–09:00) | Size | First result right (all / addresses) |
|---|---|---|---|---|---|---|---|
| Alabama (`us-al`) | 5 | 2,048,020 (63,420) | Houston, Pike | 3,902 | 13,954 | 596.03 MB | 84% / 79% |
| Alaska (`us-ak`) | 1 | 530,893 (14,240) | Ketchikan Gateway, Kodiak Island | 500 | 4,299 | 467.80 MB | 77% / 77% |
| Arizona (`us-az`) | 6 | 6,382,780 (137,709) | Coconino, Graham | 4,693 | 68,462 | 588.59 MB | 82% / 79% |
| Arkansas (`us-ar`) | 7 | 1,737,587 (31,717) | Baxter, Lee | 2,287 | 9,128 | 421.57 MB | 85% / 81% |
| Colorado (`us-co`) | 8 | 3,335,862 (61,381) | Park, Yuma | 4,012 | 96,618 | 547.55 MB | 66% / 54% |
| Connecticut (`us-ct`) | 5 | 1,312,733 (93,849) | Northeastern Connecticut, Northwest Hills | 2,693 | 483,394 | 614.12 MB | 92% / 93% |
| Delaware (`us-de`) | 4 | 540,870 (9,712) | 19943, 19944 (ZIP codes) | 694 | 143,311 | 261.96 MB | 89% / 87% |
| District of Columbia (`us-dc`) | 3 | 134,219 (8,406) | 20017, 20024 (ZIP codes) | 546 | 177,350 | 249.47 MB | 93% / 92% |
| Florida (`us-fl`) | 3 | 23,488,049 (435,304) | Monroe, Osceola | 13,255 | 108,260 | 1433.72 MB | 88% / 88% |
| Georgia (`us-ga`) | 6 | 4,202,210 (79,974) | Berrien, Coweta | 7,411 | 41,146 | 944.24 MB | 80% / 73% |
| Hawaii (`us-hi`) | 1 | 362,476 (8,027) | 96732, 96763 (ZIP codes) | 1,022 | 22,950 | 54.20 MB | 87% / 87% |
| Idaho (`us-id`) | 7 | 1,215,136 (29,526) | Latah, Washington | 1,276 | 17,595 | 388.56 MB | 77% / 68% |
| Illinois (`us-il`) | 6 | 4,257,980 (71,197) | Kendall, Randolph | 9,871 | 264,100 | 962.60 MB | 89% / 87% |
| Indiana (`us-in`) | 5 | 3,943,781 (74,258) | Clark, Orange | 5,251 | 248,299 | 860.58 MB | 77% / 68% |
| Iowa (`us-ia`) | 7 | 1,643,901 (32,665) | Clarke, Des Moines | 2,691 | 25,726 | 443.71 MB | 82% / 76% |
| Kansas (`us-ks`) | 5 | 1,573,725 (28,960) | Brown, Geary | 2,414 | 18,809 | 409.44 MB | 84% / 78% |
| Kentucky (`us-ky`) | 8 | 3,287,938 (61,177) | Bourbon, Scott | 3,531 | 58,732 | 681.14 MB | 86% / 81% |
| Louisiana (`us-la`) | 4 | 1,572,923 (29,343) | Lafourche, St. Charles | 4,225 | 20,892 | 380.29 MB | 82% / 76% |
| Maine (`us-me`) | 4 | 676,907 (36,426) | Knox, Piscataquis | 1,168 | 8,348 | 287.80 MB | 92% / 92% |
| Maryland (`us-md`) | 7 | 3,755,147 (77,418) | Allegany, Garrett | 4,013 | 332,222 | 698.15 MB | 90% / 86% |
| Massachusetts (`us-ma`) | 7 | 2,544,463 (45,195) | Franklin, Nantucket | 5,039 | 251,662 | 583.18 MB | 94% / 93% |
| Michigan (`us-mi`) | 5 | 5,544,196 (101,888) | Mason, Saginaw | 8,067 | 294,933 | 965.16 MB | 71% / 59% |
| Minnesota (`us-mn`) | 6 | 3,106,463 (55,750) | Isanti, Marshall | 4,610 | 61,976 | 661.34 MB | 76% / 70% |
| Mississippi (`us-ms`) | 5 | 1,638,957 (35,371) | Winston, Yalobusha | 2,427 | 25,751 | 399.45 MB | 81% / 73% |
| Missouri (`us-mo`) | 9 | 3,508,668 (66,652) | Jasper, Nodaway | 5,006 | 53,301 | 744.49 MB | 86% / 84% |
| Montana (`us-mt`) | 5 | 628,617 (31,021) | Ravalli, Rosebud | 896 | 3,652 | 303.51 MB | 74% / 63% |
| Nebraska (`us-ne`) | 7 | 410,019 (7,665) | 68114, 68520 (ZIP codes) | 1,641 | 5,938 | 270.69 MB | 89% / 86% |
| Nevada (`us-nv`) | 6 | 1,249,381 (7,714) | 89508, 89510 (ZIP codes) | 1,934 | 33,412 | 341.12 MB | 67% / 62% |
| New Hampshire (`us-nh`) | 4 | 487,412 (33,708) | Coos, Sullivan | 993 | 68,335 | 363.76 MB | 71% / 65% |
| New Jersey (`us-nj`) | 6 | 3,511,766 (77,489) | Hunterdon, Salem | 6,478 | 570,319 | 782.73 MB | 82% / 76% |
| New Mexico (`us-nm`) | 6 | 1,360,831 (29,988) | Mora, Rio Arriba | 1,587 | 8,842 | 331.40 MB | 54% / 37% |
| North Dakota (`us-nd`) | 4 | 527,441 (34,051) | Traill, Williams | 625 | 3,393 | 187.82 MB | 74% / 64% |
| Ohio (`us-oh`) | 6 | 5,312,440 (95,286) | Carroll, Medina | 9,387 | 174,098 | 964.95 MB | 61% / 46% |
| Oklahoma (`us-ok`) | 7 | 902,449 (24,321) | Osage, Wagoner | 3,280 | 11,671 | 429.22 MB | 83% / 78% |
| Oregon (`us-or`) | 5 | 3,936,690 (69,063) | Klamath, Wallowa | 2,952 | 56,419 | 516.81 MB | 79% / 70% |
| Pennsylvania (`us-pa`) | 8 | 5,355,218 (97,559) | Beaver, Wyoming | 9,945 | 351,625 | 1144.41 MB | 72% / 63% |
| Rhode Island (`us-ri`) | 4 | 412,904 (8,218) | 02807, 02915 (ZIP codes) | 782 | 74,348 | 253.55 MB | 84% / 83% |
| South Dakota (`us-sd`) | 7 | 234,771 (14,123) | Butte, Davison | 694 | 1,291 | 184.73 MB | 89% / 84% |
| Tennessee (`us-tn`) | 9 | 4,131,226 (79,904) | Lauderdale, Maury | 4,517 | 32,963 | 686.76 MB | 84% / 79% |
| Utah (`us-ut`) | 7 | 1,547,939 (31,214) | Box Elder, Juab | 1,995 | 31,036 | 336.54 MB | 78% / 71% |
| Vermont (`us-vt`) | 5 | 310,414 (33,659) | Essex, Franklin | 540 | 62,935 | 242.05 MB | 96% / 95% |
| Virginia (`us-va`) | 8 | 3,997,390 (74,175) | Middlesex, Stafford | 5,872 | 261,835 | 1078.85 MB | 88% / 84% |
| Washington (`us-wa`) | 3 | 4,158,592 (76,052) | Ferry, Skagit | 5,278 | 269,632 | 696.31 MB | 84% / 79% |
| West Virginia (`us-wv`) | 6 | 1,125,055 (28,420) | Greenbrier, Wirt | 1,636 | 140,916 | 644.90 MB | 69% / 56% |
| Wisconsin (`us-wi`) | 5 | 4,874,281 (89,970) | Buffalo, Jefferson | 4,665 | 95,915 | 765.97 MB | 67% / 53% |
| Wyoming (`us-wy`) | 7 | 458,925 (8,776) | 82513, 82520 (ZIP codes) | 456 | 2,107 | 244.84 MB | 90% / 88% |
<!-- states-table:end -->

Not measured for these states: driving times (no reference isochrones), public transport against
TravelTime (the key's month was spent, `ACCURACY.md`).

## Netherlands (`nl`)

The first country after Great Britain, and the first metric, non-English region
(`pipeline/hah/regions/nl.py`). Built 2026-12-05. The interface stays in English (Andrew,
2026-12-04); distances are in kilometres (`units: "metric"`).

### Extent: the whole European Netherlands, clipped to its box

`[3.2, 50.7, 7.3, 53.7]`, from Cadzand to Eemshaven and Vaals. OpenStreetMap from
openstreetmap.fr's Netherlands extract (1,649 MB, 2026-12-05; Geofabrik's crawled at 0.5 kB/s
that evening), which reaches a few kilometres into Belgium and Germany; clipped to the box with
boundaries that cross it kept whole (`osm_pbf`, `merge_and_clip` with the box as a polygon).
Like Texas and California, the neighbouring countries' extracts aren't merged in. No `area` ring:
nothing far from the country is inside the box. Places over the border are "away": the home
area is OSM's level-3 "Nederland" (level 2, also "Nederland", is the whole Kingdom).

### Sources and licences

| Data | Source | Licence |
|---|---|---|
| Roads, places, walkability destinations | openstreetmap.fr `extracts/europe/netherlands-latest.osm.pbf`, clipped | ODbL 1.0, © OpenStreetMap contributors |
| Neighbourhood measure | Leefbaarometer 3.0, 2024 measurement, per buurt: 13,987 of the 14,574 land buurten scored. The score and its five dimensions ranked into deciles among them (`zones/leefbaarometer.py`) | CC0 1.0 |
| Buurt boundaries | The Leefbaarometer's `buurt 2024.gpkg` (CBS Wijk- en Buurtkaart 2024's land buurten) | CC0 1.0 |
| Addresses | BAG via PDOK, `bag-light.gpkg` (7.83 GB, 2026-11-30): 10,073,150 addresses (10,005,463 verblijfsobjecten, 12,762 berths, 54,925 pitches), all with current statuses. Less Deventer and Westerwolde (70,512), held out as the search answer key: 10,002,635 read into the index | CC0 1.0 |
| Postcodes | Made from every BAG address (held-out ones too): 467,565 postcodes in 4,075 four-digit areas | CC0 1.0 |
| Basemap | Protomaps daily build, z0–13 extract of the box (399 MB; z14 would be 831 MB) | ODbL produced work; fonts OFL, sprites BSD-3 |

**OpenStreetMap already has the BAG's addresses** (the Dutch community imported them): 10,248,038
addressed objects. So the held-out key measures OSM's addresses more than the BAG's, as in New
York, and an OSM-only build scores the same on addresses. The BAG adds the postcodes (none
without it), its spellings and the woonplaats of every address.

### Roads

The `nl` profile (`roads/profiles.py`): km/h defaults (motorways 100, the daytime limit since 2020;
"N" roads 80; residential 30; a woonerf 15) and the implied limits `NL:urban` (50), `NL:rural`
(80), `NL:trunk` (100), `NL:motorway` (100), `NL:zone30`, `NL:zone60`, `NL:living_street`.
Untuned: no reference isochrones. A road with a cycle path beside it (`bicycle=use_sidepath`) is
closed to bikes, as everywhere; the path is mapped on its own.

### Outputs (`pipeline/out/nl`, build of 2026-12-05)

31,022 files, 1.1 GB. Roads 238 MB (walk 126, cycle 80, drive 40: 4.0M, 2.7M and 1.4M nodes);
the search index 509 MB (277,388 street rows; largest address shard `der_.json` 1.8 MB, from
"van der …"); basemap 399 MB; walkability 12 MB; zones 11 MB. Roads 3 min (4.6 GB), walkability
4, geocode 8 (10.6 GB at the peak: the BAG is read twice, for the postcodes and the index).

### Spot checks (2026-12-05)

- Walkability: Amsterdam's Dam and Jordaan, Utrecht, Rotterdam, Groningen and Zwolle centres
  96–100; Almere Buiten 71, Amersfoort's Vathorst 86, the village of Uithuizen 71; Flevoland
  farmland 0.
- Leefbaarometer deciles: Rotterdam's Tarwewijk and Utrecht's Kanaleneiland-Noord 1 (with
  amenities 10), Utrecht's Wittevrouwen 9.
- A 20-minute bike ride to the UMC Utrecht (Heidelberglaan 100), liveability better half: one
  area of 27 km² from Wittevrouwen to De Bilt and Bunnik.

## New Zealand (`nz`)

The North, South and Stewart Islands and the islands close to them (box 166.3, -47.4 to 178.7,
-34.3; the Chatham Islands are outside).

- **Zones:** 2,285 SA2 2023 areas (about 2,000 people each) with the University of Auckland's
  IMD23: overall, crime, education, income, employment, health, housing, access to services.
  `zones.pmtiles` 8.8 MB. Lakes and uninhabited islands (25 areas) have no figure.
- **Roads, places, walkability, addresses:** Geofabrik `australia-oceania/new-zealand` (407 MB),
  speed profile `nz`. No address register (OSM has about 96% of LINZ's).
- **Postcodes:** 1,737 four-digit codes from GeoNames, one point each.
- **Timetables:** twelve regional feeds (Auckland, Wellington, Christchurch, Waikato, Otago, Bay
  of Plenty, Manawatū-Whanganui, Hawke's Bay, Northland, Nelson, Taranaki, Mahu City Express);
  129,987 morning connections, 15,710 stops, 2.4 MB. Trains: Auckland and Wellington suburban,
  Te Huia. No intercity coaches, long-distance trains or Cook Strait ferries.
- **Homes:** on our own map from homes.co.nz through the listings service (rent and sale; rents by the week). No portal link carries the area yet.

## Ireland (`ie`)

The Republic, in a box that is the whole island (`[-10.7, 51.3, -5.3, 55.5]`), because people
commute across the border (`pipeline/hah/regions/ie.py`). Roads, places, walkability and the map
cover Northern Ireland too; the neighbourhood measure covers the Republic only, and the app says
so (`coverageNote`). Kilometres; "Northern Ireland" is among the region's country names.

- **Zones** (since 2026-12-08, Andrew's call: the published index): all 18,919 Census 2022 Small
  Areas (about 270 people each), on Tailte Éireann's generalised 20 m boundaries (CC BY 4.0).
  Three indicators, all featured: `overall` "Deprivation", the Pobal HP Deprivation Index 2022
  (its relative score ranked into tenths among the Small Areas, 10 the most affluent), with a
  caution (it counts lone parents and age dependency); `education` and `employment` from the
  CSO's Small Area Population Statistics (CC BY 4.0; 18,887 and 18,906 areas: the rest are halls
  of residence and institutions with too few people for a rate). Pobal's Small Area layer states
  no licence (`DATA-SOURCES.md`, Ireland). The first build (2026-12-08) had an own index in
  `overall` instead (0.916 with Pobal's score). Each area carries its Electoral Division's name.
- **Roads, places, walkability, addresses:** Geofabrik `europe/ireland-and-northern-ireland`
  (420 MB), speed profile `ie` (untuned). Admin levels 2, 4 and 6: the county is shown after a
  place name ("County Meath"); a place in the north shows none. No address register: OSM only.
- **Postcodes:** 139 Eircode routing keys ("D02", "F12", "D6W") from GeoNames (CC BY 4.0), one
  point each. A whole Eircode falls back to its routing key.
- **Timetables:** the National Transport Authority's `GTFS_All.zip` (CC BY 4.0), service date
  2026-12-15. Modes: bus, "Train, DART & Luas", any public transport; no coach mode (the feed
  files coaches as buses). Translink's services inside Northern Ireland are not in it.
- **Homes:** none yet: the region shows the apology, with no links (`DATA-SOURCES.md`, Ireland).

### Outputs (`pipeline/out/ie`, build of 2026-12-08)

13,780 files, about 460 MB with the basemap.

- Zones: `zones.pmtiles` 12.7 MB (18,899 areas, 3 indicators; with Pobal's index, a zones-only
  build of 2026-12-08: 18,919 areas).
- Roads 174 MB: walk 81 MB (2,790 tiles, 2.8M nodes), cycle 67 MB (750 tiles, 2.4M nodes), drive
  26 MB (206 tiles, 0.9M nodes).
- Search index 93 MB: 474,407 addresses on 74,801 street rows (largest address shard
  `saint_.json` 302 kB), 72,303 place names, 139 postcodes, 30 admin areas.
- Transit 2.2 MB: 96,878 connections (bus 92,549, rail 1,320, tram 3,009), 12,112 stops, 4,301
  trips.
- Walkability 7.0 MB (4,688,800 cells of 100 m with a score).
- Basemap: Protomaps extract of the box, z0–13, 139 MB.

### Spot checks (2026-12-08)

The overall tenths of the Small Areas in an Electoral Division, on Pobal's index (10 is the most
affluent; the first build's own index in brackets):

- Foxrock-Carrickmines (Dublin): 6 of 20 areas are 10 and 10 are 9 (own index: 18 of 20 at 10).
  Blackrock-Carysfort: 10 of 20 are 10, 6 are 9 (16 of 20 at 10).
- Ballymun B (Dublin): 12 of 15 are 1 (13). Priorswood B (Darndale): all 7 are 1 (all 7).
- Knocknaheeny (Cork): 11 of 13 are 1 (11).
- Tallaght-Jobstown: 21 of 56 areas at 1 and the rest spread up to 9 (the division also holds
  newer estates): the Electoral Division's name on a zone is not the zone.

## Northern Ireland (`nir`)

Northern Ireland with the country just over the border (box `[-8.3, 53.9, -5.3, 55.4]`:
Letterkenny, Donegal town, Monaghan, Cavan, Dundalk; Rathlin Island is inside), so that Derry,
Strabane, Enniskillen and Newry see both sides (`pipeline/hah/regions/nir.py`). The
neighbourhood measure stops at the border. Miles. The box's north-east corner holds the tip of
Kintyre, which the island's extract doesn't cover: it is blank.

- **Zones:** all 4,537 Small Areas (2011 Census, about 400 people each) with NISRA's Northern
  Ireland Multiple Deprivation Measure 2017 (OGL): overall, crime, education (those three
  featured), income, employment, health, access to services, living environment. Published as
  ranks (1 the most deprived); ranked into tenths here, 10 the least deprived. Boundaries:
  NISRA's Small Areas 2011 (OGL; Irish Grid with no CRS declared, reprojected explicitly). Each
  area carries its Super Output Area's name ("Malone 1").
- **Roads, places, walkability, addresses:** the same Geofabrik extract as Ireland, clipped to
  the box; speed profile `gb`, without Great Britain's tuning. Admin levels 4, 6 and 7: a place
  shows its district ("Lisburn and Castlereagh District"), not its county, because OpenStreetMap
  maps the six counties as historic boundaries, which the build doesn't read. No address
  register: OSM only.
- **Postcodes:** 48,990 BT postcodes in 80 districts, from GeoNames' `GB_full` (CC BY 4.0).
- **Timetables:** none. Translink publishes TransXChange, which nothing reads yet, so bus,
  coach, train and "any public transport" show "Coming soon" (`DATA-SOURCES.md`, Northern
  Ireland).
- **Homes:** none yet: the region shows the apology, with no links.

### Outputs (`pipeline/out/nir`, build of 2026-12-08)

7,778 files, about 200 MB with the basemap.

- Zones: `zones.pmtiles` 6.2 MB (4,537 areas, 8 indicators).
- Roads 54 MB: walk 24 MB (1,052 tiles, 0.8M nodes), cycle 20 MB (333 tiles, 0.7M nodes), drive
  10 MB (110 tiles, 0.3M nodes).
- Search index 34 MB: 94,633 addresses on 32,736 street rows (largest address shard `bal.json`
  119 kB), 21,790 place names, 48,990 postcodes, 25 admin areas.
- Transit: none.
- Walkability 2.4 MB (1,419,922 cells of 100 m with a score).
- Basemap: Protomaps extract of the box, z0–14, 86 MB.

### Spot checks (2026-12-08)

Tenths of the Small Area at a point (10 is the least deprived):

- Shankill Road, Belfast ("Crumlin 1"): overall 1, crime 1, education 1. Falls Road at Divis
  ("Falls 3") the same. Creggan, Derry ("Creggan Central 1"): overall 1, crime 2.
- Malone Park, Belfast ("Malone 1"): overall, crime and education all 10. Hillsborough
  ("Hillsborough 2"): overall 10, crime 5.
- Belleek, Fermanagh ("Belleek and Boa"): overall 2, access to services 2: the rural area ranks
  low on access, as expected.

## Norway (`no`)

The mainland and its coastal islands inside a ring of 47 corners: the country plus 25 km (box
`[3.92, 57.63, 31.97, 71.59]`; `pipeline/hah/regions/no.py`). A ring, not a box, because
Norway's rectangle holds half of Sweden and much of Finland. Svalbard and Jan Mayen are outside
it. Kilometres. The neighbourhood measure stops at the border.

- **Zones:** 1,545 of the 1,547 delområder (about 1,100 households each; Oslo's Filipstad and
  Øyene have no figure), joined from Kartverket's 14,126 grunnkretser (CC BY 4.0). One
  indicator, `income`, featured, and no overall one: the income after tax of the middle
  household in 2024, from Statistics Norway's table 06944 (CC BY 4.0), ranked into tenths among
  Norway's delområder, 10 the highest. The levels are worded for income ("Avoid the lowest 30%"
  to "Highest 10%"). Not adjusted for household size, so city centres and student areas rank
  low. Each area carries SSB's name for it.
- **Roads, places, walkability:** Geofabrik `europe/norway` (1,380 MB), speed profile `no` (50 in
  town, 80 outside, 110 on motorways; untuned). Admin levels 2, 4 and 7: the county (fylke) is
  shown after a place name. Search folds ø and æ ("Tromso" finds Tromsø).
- **Addresses:** Kartverket's Matrikkelen - Adresse (CC BY 4.0; 2,605,811 rows). Post towns
  alone are title-cased ("OSLO" becomes "Oslo"); streets keep the register's case. Ålesund
  (1508) and Lom (3434) are held out for the search answer key.
- **Postcodes:** 3,368 four-digit codes, written before the town ("0150 Oslo"), each at the
  middle of its addresses in the register.
- **Timetables:** Entur's national feed (NLOD), service date 2026-12-15. Modes: bus, "Train,
  metro & tram", any public transport; no coach mode (the feed files the express coaches and
  FlixBus as buses).
- **Homes:** FINN.no links that carry the drawn area, for sale and to rent (`portals=["finn"]`).
  None on our own map yet (`DATA-SOURCES.md`, Norway).

### Outputs (`pipeline/out/no`, build of 2026-12-08)

35,793 files, about 1.4 GB on disk with the basemap.

- Zones: `zones.pmtiles` 9.5 MB (1,545 areas, 1 indicator).
- Roads 268 MB of tiles (311 MB on disk): walk 119 MB (16,755 tiles, 4.0M nodes), cycle 106 MB
  (5,177 tiles, 3.7M nodes), drive 43 MB (1,349 tiles, 1.5M nodes).
- Search index 157 MB on disk: 2,570,828 addresses on 132,916 street rows (2,546,438 register
  points indexed, 24,153 held out; largest address shard `veg_` 1,446 kB), 115,404 place names,
  3,368 postcodes, 369 admin areas.
- Transit 8.7 MB: 314,325 connections (bus 302,449, tram 5,334, metro 3,305, rail 2,024, ferry
  1,213), 74,366 stops, 16,122 trips.
- Walkability 7.2 MB (7,875,964 cells of 100 m with a score).
- Basemap: cut to Norway's own outline, in three files by zoom (the manifest's `basemap.more`):
  `no.pmtiles` to z11 244 MB, `no-z12.pmtiles` 246 MB, `no-z13.pmtiles` 438 MB; 928 MB in all.
  The ring's basemap was 567 MB at z12 and the box's 1.4 GB.

### Spot checks (2026-12-08)

The income tenth of a delområde (10 is the highest):

- Voll, Bærum: 1,202,600 kr, the highest in the country: 10. Holmenkollen, Oslo: 10. Skøyen,
  Oslo (828,900 kr): 10.
- Grünerløkka and Grønland, Oslo: 1. Midtbyen, Trondheim (459,600 kr): 1.
- The caveat shows in the data: Oslo's "Sentrum 1-3", Bergen's Sentrum (498,500 kr) and
  Trondheim's student areas (Øya-Singsaker, Møllenberg, Berg-Tyholt, Nardo) are all 1. The six
  lowest in the country are town centres (Gjøvik, Sandefjord, Arendal, Skien, Tønsberg) and
  Gardermoen. These are areas of people living alone, not necessarily of hardship.

## Belgium (`be`)

The whole country in a box (`[2.4, 49.4, 6.5, 51.6]`: the country and about 8 km round it;
`pipeline/hah/regions/be.py`). Kilometres. The neighbourhood measure stops at the border.

- **Zones:** 18,196 of Statbel's 20,781 statistical sectors of 2026 (CC BY 4.0; a median of 324
  people each; the other 2,585 have too few tax declarations for a published figure, or nobody
  living there). The written sectors hold 99.68% of the population. One indicator, `income`,
  featured, and no overall one: Statbel's median net taxable income per tax declaration, income
  year 2024 (CC BY 4.0), ranked into tenths among Belgium's sectors, 10 the highest. Per
  declaration, not per household. A sector carries its name and municipality ("Kuip, Gent"); in
  Brussels both languages, French first.
- **Roads, places, walkability:** Geofabrik `europe/belgium` (701 MB), speed profile `be`
  (motorways 120, open roads 80 unless tagged with a region's limit, built-up 50; untuned).
  Admin levels 2, 4, 6 and 8: the province is shown after a place name, and a place in
  Brussels, which has no province, shows none. Language `be`: Dutch and German street endings
  and French leading street words in one region, the number after the street in all three.
- **Addresses:** BeST Address (BOSA; "Creative Commons 4.0 Attribution"), made into one file
  by `pipeline/scripts/make_best_csv.py`: 4,735,804 rows from 7,187,958 (current only, one row
  per house number, Brussels in French and in Dutch). 134,186 Walloon rows have no position
  and are left out. Mechelen (12025) and Vielsalm (82032) are held out for the search answer
  key.
- **Postcodes:** 1,143 four-digit codes, written before the town ("9000 Gent"), each at the
  middle of its addresses in the register.
- **Timetables:** GTFS.be's national feed (its own licence: journey planning allowed), service
  date 2026-12-15. Modes: bus, "Train, metro & tram", any public transport; no coach mode
  (FlixBus publishes no Belgian feed).
- **Homes:** Immoweb links that carry the drawn area, with price and bedroom filters
  (`portals=["immoweb"]`). None on our own map yet (`DATA-SOURCES.md`, Belgium).

### Outputs (`pipeline/out/be`, build of 2026-12-08)

18,528 files, about 750 MB on disk with the basemap.

- Zones: `zones.pmtiles` 13.8 MB (18,196 areas, 1 indicator).
- Roads 133 MB of tiles: walk 64 MB (924 tiles, 2.1M nodes), cycle 49 MB (257 tiles, 1.7M
  nodes), drive 21 MB (74 tiles, 0.7M nodes).
- Search index 284 MB on disk: 4,155,457 addresses on 171,167 street rows (4,698,439 register
  points indexed, 37,365 held out; largest address shard `van_` 1,912 kB), 17,556 place names,
  1,143 postcodes, 622 admin areas.
- Transit 5.5 MB: 303,553 connections (bus 268,071, tram 24,067, rail 6,192, metro 5,223),
  52,344 stops, 14,701 trips.
- Walkability 10.3 MB (2,609,096 cells of 100 m with a score).
- Basemap: Protomaps extract of the box, z0–13, 301 MB.

### Spot checks (2026-12-08)

The income tenth of a statistical sector (10 is the highest):

- Molenbeek (Brussels): 34 of its 44 scored sectors are 1, the rest 2 or 3 (medians about
  €20,000 to €26,000); the canal-side sectors are all 1.
- Seraing (Liège's old steel town): Cockerill, Molinay and Fond de Seraing are all 1 (about
  €21,500 to €22,500); its one suburb, "Air Pur", is 8.
- Sint-Martens-Latem (the wealthy village outside Ghent): Hooglatem, Rosdam and Achterbrakel are
  10 (about €44,000 to €47,000); its centre is 3. Lasne (Walloon Brabant) runs from 1 to 10 by
  sector. This is the "per declaration" caveat showing: pensioners and single filers read low.
- Municipalities by average tenth: lowest Sint-Jans-Molenbeek 1.3, Sint-Gillis 1.4,
  Sint-Joost-ten-Node 1.5, Colfontaine 1.7, Farciennes 1.9; highest Attert 9.3 (Luxembourg
  commuters), Oud-Heverlee 9.2, Keerbergen 9.1.

## Australia (`au`)

The six states, the Northern Territory and the ACT as one region, in a box
(`[112.9, -43.8, 153.7, -9.1]`; `pipeline/hah/regions/au.py`): the mainland, Tasmania and the
Torres Strait islands. Lord Howe, Norfolk, Christmas and the Cocos Islands are outside it.
Kilometres. The region has no single time zone (`timezone=None`).

- **Zones** (since 2026-12-08, Andrew's call: the published index): 59,408 of the 61,845
  Statistical Areas Level 1 of the 2021 Census (ABS, CC BY 4.0; about 400 people each): every
  SA1 the ABS scored on a SEIFA index, less the other territories. Four indicators: `overall`
  "Socio-economic disadvantage", SEIFA 2021's Index of Relative Socio-economic Disadvantage
  (IRSD; 59,268 SA1s), its national deciles as published, with a caution (it counts disability,
  one-parent families, separation and divorce, and poor English); `education` (SEIFA 2021's
  Index of Education and Occupation, its deciles as published) and `income` (median weekly
  household income from the Census DataPack), all three featured, and `employment` (the
  unemployment rate). 10 is the least disadvantaged tenth. IRSAD and IER are not used
  (`DATA-SOURCES.md`, Australia). The first build (2026-12-08) had an own index in `overall`
  instead (0.89 with the IRSD). An SA1 has no name, so each area carries its SA2's.
- **Roads, places, walkability:** Geofabrik `australia-oceania/australia` (981 MB), speed
  profile `au` (motorways 110, open roads 100, built-up 50; untuned). Admin levels 2, 4 and 6:
  the state or territory is shown after a place name, in full. The manifest's country names
  include the states and territories and their abbreviations, so "12 King Street, Newtown NSW
  2042" reads as street, suburb, state, postcode.
- **Addresses:** G-NAF (Geoscape Australia; Open G-NAF End User Licence Agreement), made into
  one file by `pipeline/scripts/make_gnaf_csv.py`: 10,550,777 rows from 15.1 million principal
  addresses (one row per number per street; lot-only addresses left out). Postcodes 7250
  (Launceston) and 2671 (West Wyalong) are held out for the search answer key.
- **Postcodes:** 2,639 four-digit codes, written after the suburb and state ("Newtown NSW
  2042"), each at the middle of its addresses in G-NAF.
- **Timetables:** each state's own feed (39 feeds with dates; licences in `DATA-SOURCES.md`),
  service date 2026-12-15, each read on its own clock, so "arrive by 09:00" is local time in
  every state. Modes: bus, coach, "Train, metro & tram", any public transport. Hobart's buses
  (the feed expired in October) and Canberra's (the feed needs a key) are missing.
- **Homes:** to rent and for sale on our own map from view.com.au through the listings service
  (`listings.source` is `viewau`; rents per week; the first 200 homes of a cell), and
  view.com.au box links (`home_links`). No link carries the drawn area (`DATA-SOURCES.md`,
  Australia).

### Outputs (`pipeline/out/au`, build of 2026-12-08)

106,853 files, about 1.8 GB on disk with the basemap.

- Zones: `zones.pmtiles` 46.2 MB (59,295 areas, 4 indicators; with SEIFA's IRSD, a zones-only
  build of 2026-12-08: 46.5 MB, 59,408 areas).
- Roads 511 MB of tiles (694 MB on disk): walk 259 MB (55,317 tiles, 8.5M nodes), cycle 192 MB
  (18,623 tiles, 6.8M nodes), drive 60 MB (4,482 tiles, 2.1M nodes).
- Search index 526 MB on disk: 4,323,432 addresses from OpenStreetMap and 10,522,388 G-NAF
  points on 627,558 street rows (25,793 G-NAF points held out; largest address shard `creek_`
  1,715 kB), 32,530 place names, 2,639 postcodes, 593 admin areas.
- Transit 16 MB: 813,635 connections (bus 756,547, tram 33,203, rail 13,628, metro 8,918, ferry
  861, coach 478), 135,198 stops, 33,013 trips; largest tile 1.93 MB.
- Walkability 19 MB (25,470,827 cells of 100 m with a score).
- Basemap: cut to Australia's own outline, in two files by zoom (the manifest's `basemap.more`):
  `au.pmtiles` to z12 231 MB, `au-z13.pmtiles` 270 MB; 501 MB in all. The box alone was 515 MB
  at z13, over the 500 MB a file may be.

### Spot checks (2026-12-08)

The mean tenth of an SA2's SA1s, as overall (SEIFA's IRSD) / education / income / employment
(10 is the least disadvantaged; the first build's own index in brackets):

- Mosman South (Sydney): 9.4 (9.6) / 10.0 / 9.1 / 7.1. Toorak (Melbourne): 9.4 (9.5) / 10.0 /
  8.9 / 6.6. Cottesloe (Perth): 9.7 (9.8) / 10.0 / 9.7 / 6.8.
- Elizabeth (Adelaide): 1.0 (1.0) / 1.0 / 1.2 / 1.1. Logan Central (Brisbane): 1.0 (1.2) / 1.0 /
  1.6 / 1.3. Broadmeadows (Melbourne): 1.1 (1.8) / 2.3 / 2.1 / 1.4. Bridgewater-Gagebrook
  (Hobart): 1.7 (1.5) / 1.3 / 1.7 / 2.0.
- The middle: Penrith 3.1 (3.2) / 4.0 / 3.6 / 4.3; Launceston 5.6 (5.2) / 7.7 / 4.5 / 4.4.
- Newtown (Sydney) is 7.7 (6.9) / 9.9 / 8.0 / 6.5: the IRSD doesn't count cars, which pulled
  the own index's inner-city figure down.

## Finland (`fi`)

The mainland and Åland as one region: the country plus 25 km, inside a ring of 46 corners (box
`[18.93, 59.42, 32.23, 70.46]`; `pipeline/hah/regions/fi.py`). A ring, not a box, because
Finland's rectangle holds a lot of Sweden, Russia and Estonia. Mariehamn and Eckerö are inside;
Stockholm, Tallinn, Umeå, St Petersburg and Tromsø are outside. Kilometres. The neighbourhood
measure stops at the border.

- **Zones:** 2,817 of the 3,018 postcode areas of Statistics Finland's Paavo postal code area
  statistics 2026 (CC BY 4.0; figures for 31 December 2024). The written areas hold 99.9% of the
  population (5,551,305 of 5,557,765); the other 201 have nobody living in them, suppressed
  figures, or fewer than four of the five measures. Four indicators: `overall` "Economic
  hardship", homearea.info's own index of five measures (median income, low-income households,
  unemployment, basic education only, no degree), `income` (median income of adults) and
  `education` (basic education only), all three featured, and `employment` (the unemployment
  rate). Ranked among Finland's postcode areas, 10 the least hardship. Nothing about age, sex,
  household type, language or origin is read. **Coarse in the cities:** half of the areas have
  fewer than 435 inhabitants, but 58% of people live in an area of more than 5,000, and
  Helsinki's 84 areas have a median of about 7,600, so one figure covers a whole district. An
  area carries its Finnish name.
- **Roads, places, walkability:** Geofabrik `europe/finland` (780 MB), speed profile `fi`
  (built-up 50, outside 80, motorways 100, the winter figure; untuned). Admin levels 2, 4 and
  8: the municipality is shown after a place name ("Kallio, Helsinki"). Language `fi`: Finnish
  and Swedish street endings, the number after the street. Swedish names of Finnish places
  ("Helsingfors", "Åbo") do not find the city.
- **Addresses:** OpenStreetMap alone. Syke's Ryhti register (3,877,163 building address points,
  CC BY 4.0) is a paged service in projected coordinates and needs a converter first: a later
  job. Nothing is held out for a search answer key.
- **Postcodes:** 3,018 five-digit codes, written before the post town ("00100 Helsinki"), each
  at a point inside its Paavo postcode area. PO-box and company codes are not among them.
- **Timetables:** Fintraffic's national GTFS dump (CC BY 4.0), alone. The published build
  (2026-12-11) is read for Tuesday 2027-01-12: 245,660 connections, 49,452 stops (the first build
  was for 2026-12-15).
  Modes: bus, "Train, metro & tram", any public transport; no coach mode (the feed files
  express coaches as buses).
- **Homes:** to rent and for sale on our own map from Oikotie through the listings service
  (`listings.source` is `oikotie`): a lookup searches up to 8 postcodes near the area, using
  this region's published postcode points, and places homes by Oikotie's own coordinates. No
  links: none that takes a drawn area, a box or a point was verified (`portals=[]`,
  `home_links=[]`; `DATA-SOURCES.md`, Finland).

### Outputs (`pipeline/out/fi`, build of 2026-12-08)

36,436 files, about 1.0 GB on disk with the basemap.

- Zones: `zones.pmtiles` 10.2 MB (2,817 areas, 4 indicators).
- Roads 311 MB of tiles (353 MB on disk): walk 150 MB (19,034 tiles, 5.1M nodes), cycle 133 MB
  (5,177 tiles, 4.6M nodes), drive 28 MB (1,278 tiles, 1.0M nodes).
- Search index 101 MB on disk: 1,098,852 addresses from OpenStreetMap on 227,815 street rows
  (no register points, none held out; largest address shard `man` 249 kB), 31,735 place names,
  3,018 postcodes, 320 admin areas.
- Transit 6.7 MB: 262,154 connections (bus 249,383, tram 8,439, metro 1,940, rail 1,715, ferry
  677), 52,501 stops, 10,706 trips; largest tile 631 kB.
- Walkability 6.9 MB (12,854,889 cells of 100 m with a score).
- Basemap: cut to Finland's own outline, with Åland, in two files by zoom (the manifest's
  `basemap.more`): `fi.pmtiles` to z12 310 MB, `fi-z13.pmtiles` 253 MB; 563 MB in all.

### Spot checks (2026-12-08)

The tenth of a postcode area, as overall / income / education / employment (10 is the least
hardship):

- Kauniainen (02700): 10 / 10 / 10 / 8. Westend, Espoo (02160): 10 / 10 / 10 / 9. Helsinki's
  Kaivopuisto and Ullanlinna (00140): 10 / 10 / 10 / 8.
- Jakomäki (00770): 1 / 4 / 1 / 1. Kontula - Vesala - Kivikko (00940; 26,432 people in one
  area): 1 / 3 / 1 / 1. Varissuo, Turku (20610): 1 / 2 / 1 / 1.
- The middle: Kallio, Helsinki (00530) 9 / 8 / 9 / 4; Mariehamn (22100, written "Maarianhamina")
  8 / 9 / 4 / 8; Utsjoki (99980) 5 / 5 / 3 / 8.
- The caveats show in the data. Student districts rank low on income: Hervanta, Tampere (33720)
  is 1 / 1 / 4 / 2, and Linnanmaa, Oulu (90570) 2 / 1 / 6 / 3. Ranking is by area, not by
  people: 41 of Helsinki's 83 scored areas are in the top tenth and 3 in the bottom two.

## Sweden (`se`)

The country plus 25 km, inside a ring of 48 corners (box `[10.58, 55.0, 24.88, 69.42]`;
`pipeline/hah/regions/se.py`). A ring, not a box, because Sweden's rectangle holds much of Norway
and Finland. Gotland and Öland are inside; so is the Danish shore of the Øresund (Copenhagen),
without a neighbourhood figure. Kilometres. The neighbourhood measure stops at the border.

- **Zones:** all 6,160 DeSO 2025 areas (about 1,700 people each; SCB, CC0). Four indicators from
  SCB's DeSO tables for 2024 (CC0): `overall` "Socio-economic conditions" (homearea.info's own
  score per DeSO on the formula of Statistics Sweden's socio-economic index, which SCB publishes
  for 3,363 larger areas only; education is read for ages 25 to 65, the band SCB publishes per
  DeSO, where its index describes 20 to 64), `income` (low economic standard), `education` (pre-secondary only), all
  three featured, and `employment` (the unemployed among people aged 20 to 65, standing in for
  SCB's third ingredient). Ranked among Sweden's DeSO, 10 the best conditions. Added up to
  SCB's areas the index correlates 0.997 with the published one. Income tenths are uneven (332
  to 779 areas): its source is in whole percentages. Each area carries its RegSO's name, so
  neighbours share one. The polygons run over lakes and out to sea.
- **Roads, places, walkability:** Geofabrik `europe/sweden` (1,077 MB), speed profile `se`
  (motorways 110, 50 in town, 90 down to 60 by class outside; untuned). Admin levels 2, 4 and
  7: the county (län) is shown after a place name. Language `sv`: the number after the street.
- **Addresses:** OpenStreetMap alone (about 27% of Sweden's addresses). The national register
  needs an account and a legal review, so it is not read, and nothing is held out.
- **Postcodes:** 18,887 five-digit codes from GeoNames (CC BY 4.0), written "123 45" before the
  town, at only 1,613 distinct points: a code finds its town, not its street.
- **Timetables:** Samtrafiken's GTFS Sverige 2 (CC0 1.0), service date 2026-12-15. Modes: bus,
  "Train, metro & tram", any public transport; no coach mode (the feed files express coaches
  and FlixBus as buses).
- **Homes:** rentals on our own map from HomeQ through the listings service
  (`listings.channels` is rent only), and a HomeQ box link (`home_links`). Nothing for buying
  (`DATA-SOURCES.md`, Sweden).

### Outputs (`pipeline/out/se`, build of 2026-12-08)

41,669 files, about 1.5 GB on disk with the basemap.

- Zones: `zones.pmtiles` 15.3 MB (6,160 areas, 4 indicators).
- Roads 393 MB on disk: walk 201 MB (20,965 tiles, 5.4M nodes), cycle 148 MB (5,802 tiles, 4.9M
  nodes), drive 44 MB (1,451 tiles, 1.5M nodes).
- Search index 128 MB on disk: 998,484 addresses on 191,462 street rows (all from OpenStreetMap;
  largest address shard `vag_` 1,312 kB), 165,981 place names, 18,887 postcodes, 294 admin
  areas.
- Transit 10 MB: 412,380 connections (bus 387,762, tram 12,537, metro 5,833, rail 5,581, ferry
  667), 43,540 stops, 24,485 trips.
- Walkability 9.6 MB (14,801,217 cells of 100 m with a score).
- Basemap: cut to Sweden's own outline, in three files by zoom (the manifest's `basemap.more`):
  `se.pmtiles` to z11 310 MB, `se-z12.pmtiles` 269 MB, `se-z13.pmtiles` 412 MB; 992 MB in all.

### Spot checks (2026-12-08)

The index's score (higher is worse) and the tenth (10 is the best conditions):

- Rinkeby, Stockholm (six DeSO): scores 25.9 to 33.0; overall, income, education and employment
  all 1. Vivalla, Örebro (four DeSO): 35.2 to 38.4; all 1. Hammarkullen centrala, Göteborg: 29.8
  and 36.2; all 1.
- Djursholm södra, Danderyd (three DeSO): 1.7 to 2.7; overall 10. Ålsten, Bromma: 1.6 and 1.9;
  overall 10.
- The five highest scores are in Gamlegården (Kristianstad), Rosengård's Herrgården and
  Törnrosen (Malmö) and Kronogården (Trollhättan); the lowest is Södra Ängby (Stockholm), 0.8.

## Iceland (`isl`)

The island with Vestmannaeyjar and Grímsey in a box (`[-24.7, 63.2, -13.3, 66.7]`;
`pipeline/hah/regions/isl.py`). The id is `isl`, because `is` is a Python keyword; the site's
address is `/is`. Kilometres. The neighbourhood measure stops at the shore.

- **Zones:** all 205 of Statistics Iceland's smásvæði (about 1,700 people each), cut at the
  coast. Four indicators from its 2021 census (CC BY 4.0): `overall` "Economic hardship"
  (homearea.info's own index: income, unemployment and education, equal weights), `income`,
  `education` (all three featured) and `employment`. Ranked among Iceland's small areas, 10 the
  least hardship. The census is of 1 January 2021, mid-pandemic: unemployment is high where
  tourism is. Outside the capital region a whole town or district is one area. Each area
  carries Statistics Iceland's name and serial ("Reykjavík: Vesturbær norður - 0101").
- **Roads, places, walkability:** Geofabrik `europe/iceland` (65 MB), speed profile `is` (90 on
  open roads, 50 in town, no motorways; untuned). Admin levels 2, 5 and 6: the municipality is
  shown after a place name. Language `is`: the number after the street, street endings in the
  nominative and the dative. Search folds ð, þ and æ ("Hafnarfjordur" finds Hafnarfjörður).
- **Addresses:** HMS's Staðfangaskrá (Iceland's government open licence), made into one file by
  `pipeline/scripts/make_isl_addresses_csv.py`: 113,003 numbered addresses of the register's
  140,094 rows, written as 194,395 rows, one for each case form of the street ("Laugavegur 26"
  and "Laugavegi 26"), with the postal town from Byggðastofnun's table. 24,278 places with a
  name and no number are left out. Akranes (3000) and Dalabyggð (3811) are held out for the
  search answer key.
- **Postcodes:** 175 three-digit codes, written before the town ("101 Reykjavík"), each at the
  middle of its addresses in the register.
- **Timetables:** Strætó's feed (its own open licence, modelled on the UK's), service date
  2026-12-15. Modes: bus and any public transport. No railway exists; ferries, Ísafjörður's
  and Vestmannaeyjar's town buses and airport coaches are in no feed.
- **Homes:** a box link to Igloo for renting (`home_links`). Buying has only the apology. None
  on our own map yet (`DATA-SOURCES.md`, Iceland).

### Outputs (`pipeline/out/isl`, build of 2026-12-08)

10,331 files, about 156 MB on disk with the basemap.

- Zones: `zones.pmtiles` 2.3 MB (205 areas, 4 indicators).
- Roads 34 MB on disk: walk 21 MB (4,289 tiles, 295,254 nodes), cycle 11 MB (1,444 tiles,
  266,312 nodes), drive 2.8 MB (366 tiles, 70,285 nodes).
- Search index 18 MB on disk: 91,020 addresses on 21,939 street rows (190,414 register rows
  indexed, 3,981 held out; largest address shard `hol` 99 kB), 1,205 place names, 175
  postcodes, 72 admin areas.
- Transit 340 kB: 12,087 connections, all bus, 1,213 stops, 525 trips.
- Walkability 514 kB (946,735 cells of 100 m with a score).
- Basemap: Protomaps extract of the box, z0–13, 89 MB.

### Spot checks (2026-12-08)

Tenths, 10 the least hardship (overall / income / education / employment):

- Reykjanesbær: Njarðvíkur, Ásbrú og Hafnir (`s3002`, the old base): 1 / 1 / 2 / 1, the lowest
  in the country (43% unemployed, 42% of households in the lowest fifth).
- Reykjavík: Efra og neðra Breiðholt (`s0803`): 1 / 1 / 2 / 2.
- Garðabær (`s1811`): 10 / 10 / 10 / 8. Seltjarnarnes (`s2302`): 10 / 10 / 10 / 8, the highest.
- The pandemic shows: Reykjavík's Miðborg (`s0303`, the city centre) is 1 / 1 / 5 / 1: educated,
  but low incomes and 22% unemployed in January 2021 (hotels and restaurants). `s2502`,
  Skaftafells- og Rangárvallasýslur (Vík and the south coast), is in the bottom tenth overall
  mostly on 26% unemployment.

## Luxembourg (`lu`)

The whole country in a box (`[5.59, 49.36, 6.67, 50.27]`: the country and about 10 km round it;
`pipeline/hah/regions/lu.py`). Kilometres. The neighbourhood measure, the addresses and the
postcodes stop at the border; so do the roads, places and walkability, because Geofabrik's
extract ends just past it. The basemap and the timetable reach into the margin (Trier, Arlon).

- **Zones:** all 100 communes (ACT's boundaries, CC0). Three indicators, all featured, from
  STATEC's commune tables for 2025 (CC0 as catalogued on data.public.lu): `overall` "Economic
  hardship" (homearea.info's own index: the median salary and the unemployment rate, equal
  weights), `income` (labelled "Salaries") and `employment`. Ranked among the 100 communes, 10
  the least hardship. Nothing finer is published: Luxembourg City (about 130,000 people) is one
  area, and so is each southern town.
- **Roads, places, walkability:** Geofabrik `europe/luxembourg` (48 MB), speed profile `lu`
  (motorways 130, open roads 90, built-up 50; untuned). Admin levels 2, 6 and 8: the commune
  is shown after a place name ("Kirchberg, Luxembourg"). Language `fr`: the number first, with
  or without a comma ("13, rue Erasme"). `country_names` leaves out "Luxembourg" itself, which
  is also the capital.
- **Addresses:** ACT's BD-Adresses (CC0; 179,831 rows), read as published, the town being the
  locality. 61% of its streets start with a French kind of street; the rest are Luxembourgish
  ("Um Bierg", "Haaptstrooss"). Ettelbruck (0605) and Wincrange (0502) are held out for the
  search answer key.
- **Postcodes:** 4,200 four-digit codes, written before the town ("L-1468 Luxembourg"), each at
  the middle of its addresses in the register and filed as "1468" and as "L1468", so "L-1468"
  is found.
- **Timetables:** the national feed (Administration des transports publics; CC BY as catalogued
  on data.public.lu). The published build (2026-12-09) is read for Tuesday 2027-01-12: 48,053
  connections, 2,696 stops (the first build, for 2026-12-15, had 52,304). Modes: bus, "Train & tram", any public
  transport; no coach mode (FlixBus publishes no Luxembourg feed).
- **Homes:** athome.lu links that carry the drawn area, to rent and to buy
  (`portals=["athome"]`), kept to about 85 points. None on our own map yet (`DATA-SOURCES.md`,
  Luxembourg).

### Outputs (`pipeline/out/lu`, build of 2026-12-08)

5,997 files, about 133 MB on disk with the basemap.

- Zones: `zones.pmtiles` 286 kB (100 areas, 3 indicators).
- Roads 12 MB on disk: walk 6.2 MB (98 tiles, 208,970 nodes), cycle 4.7 MB (34 tiles, 169,184
  nodes), drive 1.3 MB (11 tiles, 48,268 nodes).
- Search index 27 MB on disk: 171,903 addresses on 9,966 street rows (175,442 register points
  indexed, 4,374 held out; largest address shard `des_` 354 kB), 2,519 place names, 8,400
  postcode entries (4,200 codes, each filed twice), 112 admin areas.
- Transit 932 kB: 52,304 connections (bus 50,126, tram 1,295, rail 883), 2,745 stops, 3,042
  trips.
- Walkability 774 kB (252,219 cells of 100 m with a score).
- Basemap: Protomaps extract of the box, z0–14, 80 MB.

### Spot checks (2026-12-08)

Tenths, 10 the least hardship (overall / salaries / employment), with the median monthly salary
and the unemployment rate:

- Esch-sur-Alzette 1 / 1 / 1 (€3,691; 10.8%), Wiltz 1 / 1 / 1 (€3,473; 8.6%), Differdange
  1 / 1 / 1 (€3,800; 9.1%): the old steel towns and Wiltz at the hardship end.
- Niederanven 10 / 10 / 5 (€7,048; 4.9%), Weiler-la-Tour 10 / 10 / 10 (€7,034; 2.5%),
  Schuttrange 10 / 10 / 7: the residential communes round the capital at the other end.
- Luxembourg City 5 / 9 / 2 (€6,000; 6.6%): high salaries and high unemployment in one figure
  for about 130,000 people. This is the measure's weak point.
- The held-out communes: Ettelbruck 1 / 1 / 1, Wincrange 4 / 2 / 7.

## Czechia (`cz`)

The whole country as a ring (the country and 25 km round it: 48 corners, 121,782 km², box
`[11.71, 48.29, 19.23, 51.31]`; `pipeline/hah/regions/cz.py`). Kilometres. Linz is inside the
ring; Dresden, Vienna, Bratislava and Wrocław are not. The neighbourhood measure, the addresses
and the postcodes stop at the border; roads, places and walkability end where Geofabrik's
extract does; the basemap is cut to the country's outline, so the map is blank beyond it.

- **Zones:** 6,356 municipalities and city boroughs (RÚIAN's boundaries, ČÚZK, CC BY 4.0), of
  6,388: 32 municipalities with fewer than about 50 residents have no figure. Eight cities are
  split into their 142 boroughs (Prague, Brno, Ostrava, Plzeň, Opava, Pardubice, Ústí nad Labem,
  Liberec); every other town or city is one area. Three indicators, all featured, from the Czech
  Statistical Office's Census 2021 open data (CC BY 4.0): `overall` "Economic hardship"
  (homearea.info's own index: unemployment, basic schooling only, no university degree, and
  routine and elementary work, equal weights), `education` and `employment`. Ranked among
  Czechia's areas, 10 the least hardship. **Its weak points:** it agrees only modestly with the
  government's municipality-level Index sociálního vyloučení (Spearman −0.38 over all
  municipalities, −0.55 over those of 5,000 adults or more), and it barely separates boroughs
  inside Prague and Brno (82 of their 86 are in the top tenth). See `DATA-SOURCES.md`, Czechia.
- **Roads, places, walkability:** Geofabrik `europe/czech-republic` (955 MB), speed profile `cz`
  (motorways 130, open roads 90, built-up 50; untuned). Admin levels 2, 4, 5 and 8: the district
  is shown after a place name ("Telč, okres Jihlava"). Language `cs`: the number after the
  street ("Vinohradská 46"), and of a number written "1896/46" the second, the number on the
  street, is the address.
- **Addresses:** RÚIAN's address points (ČÚZK, CC BY 4.0; 3,024,881 rows in the file of
  2026-11-30), made into one CSV by `pipeline/scripts/make_ruian_csv.py`: 2,617,781 rows. The
  number is the orientation number where there is one, else the building's; a village with no
  street names uses its name as the street ("Lhota 12"). 406,765 cottage addresses with a
  registration number ("č.ev.") are left out. Písek (549240) and Kunžak (546615) are held out
  for the search answer key.
- **Postcodes:** 2,677 five-digit codes, written "110 00" before the town, each at the middle of
  its addresses in the register.
- **Timetables:** eight feeds, service date 2026-12-15: the Oběhy project's conversions of the
  national timetable register (every train; the register's buses and trams), PID (Prague and
  Central Bohemia), IDS JMK (South Moravia), IDZK (the Zlín region), Olomouc, Plzeň, and FlixBus's
  Europe-wide feed. Modes: bus, coach, "Train, metro & tram", any public transport. The regional
  trains of PID, IDS JMK and IDZK are in twice (7,161 connections; no journey changes). **Rebuild
  after mid-December:** the timetable year changes on 13 December and the Oběhy feeds end on 19
  or 20 December.
- **Homes:** on our own map from Sreality.cz through the listings service, to rent and to buy
  (a box search clipped to the drawn area), with Sreality's box links as well (`home_links`).
  No portal link carries a drawn area (`portals=[]`).

### Outputs (`pipeline/out/cz`, build of 2026-12-08)

16,938 files, about 790 MB on disk with the basemap.

- Zones: `zones.pmtiles` 16 MB (6,356 areas, 3 indicators).
- Roads 208 MB on disk: walk 105 MB (2,197 tiles, 3,489,628 nodes), cycle 77 MB (587 tiles,
  2,726,129 nodes), drive 26 MB (162 tiles, 931,990 nodes).
- Search index 221 MB on disk: 3,093,970 addresses on 108,424 street rows (2,612,533 register
  points indexed, 5,248 held out; largest address shard `nad_` 1,563 kB), 62,549 place names,
  2,677 postcodes, 6,400 admin areas.
- Transit 6.3 MB: 338,714 connections (bus 267,391, tram 47,360, rail 17,269, metro 5,723,
  coach 915, ferry 32, other 24), 61,205 stops, 26,939 trips.
- Walkability 12 MB (5,686,995 cells of 100 m with a score).
- Basemap: Protomaps extract cut to Czechia's outline, z0–13, one file of 301 MB.

### Spot checks (2026-12-08)

Tenths, 10 the least hardship (overall / education / employment), from the zones build:

- Obrnice 1 / 1 / 1, Most 1 / 2 / 1, Trmice 1 / 1 / 1, Chomutov 1 / 2 / 1, Karviná 1 / 2 / 1,
  Ústí nad Labem-Neštěmice 1 / 1 / 1, Vítkovice (Ostrava) 1 / 1 / 1: the hardship end.
- Praha 6 10 / 10 / 6, Černošice 10 / 10 / 8, Praha 1 10 / 10 / 4: the other end.
- In between: Telč 8 / 8 / 6, Český Krumlov 5 / 7 / 2, Poruba (Ostrava) 8 / 9 / 2.
- The held-out municipalities: Písek 8 / 9 / 4. Kunžak was not looked up.
- Prague and Brno: 82 of their 86 boroughs are in the top tenth and the other 4 in the ninth
  (Praha 14 and Brno-sever are 10). This is the measure's weak point inside the two cities.

## Canada (`ca`, since 2026-12-09; replaces `ca-on`)

The whole country as one region (`pipeline/hah/regions/ca.py`), built in the cloud: a 6.5 GB extract
and 7.5 million register addresses. `/ca/on` redirects to `/ca`. What every province shares is
in `ca_province.py`, and Ontario's section below still describes the parts that work the same way.
- **Zones:** each of the ten provinces is built as its own region builds it (the CIMD's regional
  layer and Census figures, ranked within the province) and is a nation of one layer
  (`zones/ca.py`, `national_zones_builder`): 55,726 dissemination areas (Ontario 20,159, Quebec
  13,537, British Columbia 7,394, Alberta 6,025 …). The territories have no index.
- **Addresses:** the National Address Register for all ten provinces (`make_nar_csv.py` per
  province, joined into `ca/nar-ca.csv`). 6,350,983 indexed. Held out for the answer key:
  Peterborough and Chatsworth (Ontario), Sherbrooke (Quebec) and Kamloops (British Columbia).
  908,341 postal codes, plus GeoNames' points for codes with no address.
- **Places:** levels 2, 4, 6 and 8, with the province shown after a place ("Kingston, Ontario").
  Abbreviations after a place are dropped ("ON", "Que.", "B.C."); full province names are kept.
- **Timetables:** every active Canadian feed (55,269 stops, 411,353 connections for Tuesday
  2027-01-12), each read on its own clock.
- **Walkability:** built in 99 chunks (`walkability/build.py`). One 100 m grid in one UTM zone
  would have been 2.1 billion cells, and was killed at 64 GB and at 128 GB.
- **Basemap:** cut to Canada's land, to z13: 4.5 GB in 14 files. z0–9 is one file; z10–11, z12
  and z13 are split by area into 3, 3 and 7 stripes, each under 450 MB (`basemap.py`, `x` in
  `basemap.more`).
- **Homes:** Redfin.ca for the whole country (listings 0.13.0, `ca`). Its search goes by the drawn
  shape whatever the market. Kijiji's point-and-radius link for rentals.
- **Build** (`hah cloud build ca --step-by-step`, m8gd.4xlarge on demand):

  | Step | Time |
  |---|---|
  | zones | 51 s |
  | roads | 38 min |
  | geocode | 17 min |
  | basemap | 3.6 min |
  | walkability | 7.9 min |
  | transit | 43 s |

  141,704 files, 1.8 GB without the basemap. `hah validate`: 25 checks, none failed.

## Ontario (`ca-on`, 2026-12-08 to 2026-12-09; now part of `ca`)

The first Canadian province, at `/ca/on`: Canada goes province by province, as the USA goes
state by state (`pipeline/hah/regions/ca_province.py` holds what provinces share, `ca_on.py`
Ontario's own). The box (`[-95.55, 41.4, -73.95, 57.15]`) is the province and about 30 km more;
only the province's own extract is built, so roads, places and addresses stop at the border and
the basemap is cut to the province's outline. Kilometres, British spelling. The region has no
single time zone (`timezone=None`: north-west Ontario is on Central time). In the app a clock on
Canadian time offers a Canadian province first and Ontario's row carries Canada's flag; the
overview map has no shape for provinces yet.

- **Zones** (since 2026-12-08, Andrew's call: the published index): 20,159 of Ontario's 20,468
  dissemination areas of the 2021 Census (about 400 to 700 people each): those with a polygon
  in the CIMD's file (18 more have Census figures and none). Seven indicators. Statistics
  Canada's Canadian Index of Multiple Deprivation 2021 (Open Government Licence – Canada), from
  its Ontario layer, each score ranked into tenths among Ontario's areas (10 the least
  deprived), each with a caution naming its protected ingredients: `vulnerability` (situational
  vulnerability, featured), `dependency`, `instability` (residential) and `ethnocultural`
  (ethno-cultural composition). From the Census Profile (Statistics Canada Open Licence):
  `income` (median after-tax household income in 2020) and `education` (certificates, diplomas
  and degrees of people aged 25 to 64), featured, and `employment` (the unemployment rate). The
  first build (2026-12-08) had an own index in `overall` instead. The shapes are the 2021
  dissemination area polygons carried in the CIMD's geodatabase. An area has no name, so each
  is called by its number and census division.
- **Roads, places, walkability:** Geofabrik `north-america/canada/ontario` (1.02 GB), speed
  profile `ca` (motorways 100, open roads 80, built-up 50; untuned). Admin levels 4, 6 and 8: a
  place shows its municipality or county ("The Annex, near Toronto"), not the province
  (`show_level=6`). The manifest's country names include "ON", "Ont." and "Ontario", so "200
  University Avenue West, Waterloo, ON N2L 3G1" reads as street, city, province, postal code.
- **Addresses:** the National Address Register (Statistics Canada, June 2026; Statistics Canada
  Open Licence), made into one file by `pipeline/scripts/make_nar_csv.py on`: 4,164,847 points
  from 6,246,543 register rows (one row per civic number per street per municipality). The City
  of Peterborough and the Township of Chatsworth are held out for the search answer key.
- **Postal codes:** 299,797 ("M5V 3L9", after the town and province), each at the middle of its
  addresses in the register (281,259), or at GeoNames' point where the register has no address
  for it (18,538; CC BY 4.0). The first half ("M5V") is searchable on its own: 533 areas.
- **Timetables:** each agency's own feed from the Mobility Database, with FlixBus's North
  American feed (43 feeds; licences in `DATA-SOURCES.md`), service date 2026-12-15, each read on
  its own clock, so "arrive by 09:00" is local time everywhere. Modes: bus, "Train, subway &
  streetcar", any public transport; the coach mode is off. Burlington's buses (the feed starts
  in January 2027) and Guelph's (the feed is inactive) are missing; Peterborough, Brantford,
  Woodstock and Cobourg have no catalogued feed.
- **Homes:** for sale on our own map from Redfin.ca through the listings service
  (`listings.source` is `redfin`, `listings.channels` is `buy`; the region's own site is
  `redfin_origin` in the listings service's config; prices in CAD). For rent a Kijiji link by
  point and radius (`home_links`). No link carries the drawn area (`DATA-SOURCES.md`, Ontario).

### Outputs (`pipeline/out/ca-on`, build of 2026-12-08)

32,972 files, about 1.1 GB on disk with the basemap.

- Zones: `zones.pmtiles` 17.8 MB (19,732 areas, 4 indicators; with the CIMD, a zones-only build
  of 2026-12-08: 20,159 areas, 7 indicators).
- Roads 182 MB of tiles (211 MB on disk): walk 97 MB (11,066 tiles, 3,119,457 nodes), cycle
  63 MB (3,330 tiles, 2,150,993 nodes), drive 23 MB (907 tiles, 766,483 nodes).
- Search index 282 MB on disk: 2,484,304 addresses on 205,300 street rows (4,135,155 register
  points indexed, 29,692 held out; largest address shard `concession_` 1,635 kB), 9,005 place
  names, 299,797 postal codes in 533 areas, 522 admin areas.
- Transit 7.0 MB: 393,688 connections (bus 369,433, tram 17,247, metro 6,414, rail 546, coach
  48), 46,714 stops, 15,579 trips; largest tile 1.62 MB.
- Walkability 8.0 MB (6,380,390 cells of 100 m with a score).
- Basemap: cut to Ontario's own outline, in two files by zoom (the manifest's `basemap.more`):
  `ca-on.pmtiles` to z12 304 MB, `ca-on-z13.pmtiles` 268 MB; 573 MB in all. One file to z13
  would be over the 500 MB a file may be; the box alone was 1.3 GB.

### Spot checks (2026-12-08)

Tenths of single dissemination areas, as overall / income / education / employment (10 is the
least hardship), with the median after-tax household income, from the zones build:

- Rosedale (Toronto) 10 / 10 / 10 / 10, $121,000. Bridle Path (Toronto) 10 / 10 / 10 / 10,
  $147,000. Morrison (Oakville) 10 / 10 / 10 / 7, $174,000.
- Jane and Finch (Toronto) 1 / 3 / 1 / 1, $63,600. Barton Street East (Hamilton) 1 / 2 / 2 / 2,
  $61,200. Vanier (Ottawa) 1 / 2 / 4 / 3, $54,800. Regent Park (Toronto) 3 / 3 / 6 / 3, $66,000.
- The middle: Kanata Lakes (Ottawa) 7 / 7 / 9 / 7, $94,000.
- The caveat shows in the data: student streets by the University of Waterloo are 1 / 1 / 10 /
  2, $30,200. Student areas rank as high hardship, as in every other region.
- By census division, the mean overall tenth: Halton 7.8, Ottawa 6.7, Durham 6.6 and York 6.5
  at the top; Manitoulin 2.5, Timiskaming 3.3 and Sudbury district 3.6 at the bottom; Toronto 4.7.
- With the CIMD (zones-only build of 2026-12-08), the mean situational vulnerability tenth by
  census division: Halton 7.9, York 7.6, Prince Edward 7.3 and Peel 6.3 at the top; Kenora 1.7,
  Sudbury district 1.9, Cochrane 2.0 and Rainy River 2.1 at the bottom; Toronto 6.0. Toronto's
  other dimensions: economic dependency 5.6, residential instability 4.5, ethno-cultural
  composition 3.1 (Manitoulin's 9.4: the dimension measures immigration and language, not
  hardship). The per-area figures above are the first build's own index.
- The held-out municipalities, Peterborough and Chatsworth, were not looked up.

## France (`fr`)

Metropolitan France with Corsica, clipped to a ring of the country plus 25 km (23 corners, box
`[-5.5, 41.11, 9.88, 51.34]`; `pipeline/hah/regions/fr.py`). The overseas départements are not
part of it. Kilometres. Built in the cloud on 2026-12-08 (run `20261208-205148-45a2`, a spot
m8gd.4xlarge: 3 h; geocode rebuilt in run `20261209-000905-027f`).

- **Zones:** the 48,569 IRIS of 2024 (IGN and INSEE, Contours… IRIS). Four indicators:
  `overall` "Deprivation", the French European Deprivation Index (F-EDI 2021) as published,
  ranked into tenths among metropolitan France's IRIS, with a caution for its protected
  ingredients (48,554 IRIS); `income` (Filosofi 2021 200 m grid summed into IRIS, 48,011),
  `education` (census 2022, 47,873), both featured; `employment` (census 2022, 46,483).
- **Roads, places, walkability:** openstreetmap.fr's France extract (Geofabrik's `europe/france`
  cut), speed profile `fr` (50 in town, 80 outside, 110 on dual carriageways, 130 on motorways;
  untuned). Admin levels 3, 4, 6 and 8 with home "France métropolitaine": the département is
  shown after a place name. Language `fr`: the number before the street, kinds of street first.
  Walk 22.8 M nodes and 55.1 M edges (690 MB), cycle 19.8 M and 44.4 M (572 MB), drive 7.5 M and
  16.2 M (212 MB).
- **Addresses:** the Base Adresse Nationale, 25,281,166 points (Colmar and
  Florac-Trois-Rivières held out: 13,394), plus OpenStreetMap's 6.8 M; 2,431,553 streets.
  Street words in thousands of communes ("Général", "Grande", "Jean", "l'Église", "Moulin") are
  split by town (`TOWN_SPLIT` in `find.py`): the largest address shard is 4.0 MB.
- **Postcodes:** 6,049 five-digit codes, written before the town ("75011 Paris"), each at the
  middle of its addresses in the register.
- **Place names:** 1,088,217, many of them hamlets and lieux-dits; a place-name shard keeps its
  best-ranked entries under 4.5 MB (`NAMES_SHARD_BYTES`).
- **Timetables:** 259 feeds from transport.data.gouv.fr (SNCF, Île-de-France Mobilités, seven
  regional aggregates, the other networks, FlixBus, BlaBlaCar Bus). The published build
  (2026-12-09, run `20261209-064459-632b`) was read for Tuesday 2026-12-08: 269,410 stops,
  1,661,695 connections and 111,043 trips, 07:00 to 09:00 (the overnight build for 2026-12-15 had
  270,097 stops, 1,684,735 connections and 112,564 trips). Six feeds unreadable
  (Sophia Antipolis and Le Puy-en-Velay's hosts time out; Angers' river ferries have no
  `agency_timezone`). Modes: bus, coach, train ("Train, metro & tram"), any public transport.
- **Homes:** on the map through the listings service (Bien'ici, rent and buy), and Bien'ici
  links that carry the drawn area.

### Outputs (`pipeline/out/fr`, build of 2026-12-08)

- 80,248 files, 3,975 MB: basemap 658 MB in two files (to z11 291 MB, z12 367 MB), roads 1.4 GB,
  geocode 1.7 GB, zones 77.6 MB, walkability 73.2 MB, transit 31 MB.
- Step times: zones 255 s, roads 1,083 s, geocode 6,227 s, basemap 9 s, walkability 1,037 s,
  transit 1,795 s.

### Spot checks (2026-12-08)

Mean F-EDI decile of a commune's IRIS, 10 the least deprived: Neuilly-sur-Seine 8.4, Versailles
7.8, Paris 7e 7.1, Paris 16e 6.3; La Courneuve 1.1, Saint-Denis 1.2, Roubaix 1.4, Clichy-sous-Bois
1.8, Marseille 15e 1.9, Pézenas 2.0. Central Paris sits lower than on income: F-EDI counts
households without a car and renters as deprived.

Search (`app/corpus/search/fr.jsonl`, 560 cases; floors in
`thresholds.json`): held-out addresses can only be found where OpenStreetMap has them: it holds
3,376 numbered addresses in the two held-out communes against the register's 13,394, so the
address categories understate search everywhere the register is indexed.

## Denmark (`dk`)

The whole country with Bornholm and Christiansø, clipped to a ring of the country plus 25 km
(`[7.66, 54.3, 15.59, 58.02]`; `pipeline/hah/regions/dk.py`). The ring keeps the Øresund's
Swedish shore and the German border strip, without a neighbourhood figure. Greenland and the
Faroe Islands are not part of it. Kilometres. Pipeline built 2026-12-08 (zones only so far; the
heavy steps are the lead's).

- **Zones:** all 2,094 of DAGI's parishes (sogne), from Datafordeleren (needs
  `DATAFORDELER_API_KEY`). Three indicators from Statistics Denmark's StatBank (CC BY 4.0, own
  calculations): `overall` "Work and education" (homearea.info's own index: unemployment and
  education, equal weights; no income, which Denmark doesn't publish below its 98
  municipalities), `education` (both featured) and `employment`. Ranked among Denmark's
  parishes, 10 the best conditions; each tenth has 209 or 210. Parishes run from 22 to 39,481
  adults (median 913): small in the countryside, coarse in the cities. Small parishes' rates are
  pulled towards the national rate. 14 parishes StatBank still counts are added into the 6
  merged parishes DAGI has now. Each parish is named "<navn> Sogn".
- **Roads, places, walkability:** Geofabrik `europe/denmark` (499 MB), speed profile `dk` (50 in
  town, 80 outside, 130 on motorways; untuned). Admin levels 2, 4 and 7: the municipality
  (kommune) is shown after a place name. Language `da`: the number after the street, streets
  written as one word ("Nørrebrogade").
- **Addresses:** DAR, the national register (CC BY 4.0), joined from Datafordeleren's Husnummer
  and Adressepunkt by `pipeline/scripts/make_dar_csv.py`: 2,619,212 house numbers with their
  points (131 MB). Postcodes 6760 (Ribe) and 7800 (Skive) are held out for the search answer key
  (21,102 rows; 2,598,110 indexed). OpenStreetMap carries the same addresses.
- **Postcodes:** 1,089 four-digit codes, written before the post town ("8000 Aarhus C"), each at
  the middle of its addresses in DAR.
- **Timetables:** Rejseplanen's national feed (CC BY 4.0): DSB, the metro, the light rails,
  Movia, Midttrafik, FynBus, NT, Sydtrafik, BAT, ferries. FlixBus has no Danish feed.
- **Homes:** on the map through the listings service: Boligsiden to buy, BoligPortal to rent. No
  link template yet.

### Outputs (`pipeline/out/dk`, zones build of 2026-12-08)

- Zones: `zones.pmtiles` 6.9 MB (2,094 parishes, 3 indicators).
- The rest waits for the full build.

### Spot checks (2026-12-08)

Tenths, 10 the best conditions (overall / education / employment), with unemployment, primary
school only and higher education among adults:

- Gellerup (Aarhus) 1 / 3 / 1 (6.7%, 34%, 30%); Vollsmose (Odense) 1 / 1 / 1 (5.6%, 42%, 23%);
  Tingbjerg (Copenhagen) 1 / 6 / 1 (5.1%, 31%, 35%).
- Rungsted 10 / 10 / 10 (1.0%, 15%, 60%); Søllerød 10 / 10 / 9; Hellerup (Gentofte) 10 / 10 / 5.
- Copenhagen's Vor Frue (the old town, 7779) 4 / 10 / 1: highly educated, 4.2% unemployed. City
  parishes are educated with more unemployment, rural ones the reverse: the two domains hardly
  correlate across parishes (0.03), which is why each is its own filter.
- Skagen 1 / 3 / 1 (3.5% unemployed on 1 January: fishing and summer work). Rønne (Bornholm)
  5 / 4 / 6; Ribe Domsogn 9 / 7 / 10; Christiansø (71 adults) 4 / 9 / 2.
- Added up to municipalities (weighted by adults), the overall score correlates 0.76 (Spearman
  0.84) with average disposable income and −0.56 (−0.62) with the share at risk of poverty, both
  2024 (`zones.dk.compare_with_income`).

## Spain (`es`)

The mainland and the Balearic Islands, clipped to a ring of the country plus 25 km with its
corner in the Strait of Gibraltar moved north, so that Ceuta and Morocco are outside
(`[-9.77, 35.91, 4.77, 44.17]`; `pipeline/hah/regions/es.py`). The Canary Islands (another time
zone, another extract), Ceuta and Melilla are not part of it. Kilometres. Built in the cloud: run
`20261208-203510-cbb8` (2026-12-08), then geocode, transit and manifest again on top of it in run
`20261209-040736-8782` (validated, 0 failures).

- **Zones:** 33,390 of INE's 35,047 census sections in scope (`seccionado_2025`) with
  homearea.info's own economic-hardship index (no current published index exists: the SEE's
  IP2011 is from the 2011 census, IP2021 is unpublished; ours agrees with IP2011 at Spearman 0.83).
  Five measures at equal weights: net income per person and median income per consumption unit
  and the share below 60% of the median (INE ADRH 2024), unemployment and low education (Censo
  anual 2024). Indicators `overall` (featured), `income`, `education`, `employment`. Nothing about
  nationality, birthplace, age, sex or household type is read. `zones.pmtiles` 31 MB.
- **Addresses:** CartoCiudad (IGN/CNIG, CC BY 4.0), from the countrywide file merged for
  OpenAddresses, converted by `scripts/make_cartociudad_csv.py`: 13.37 million points, one per
  number per street per municipality. **Held out** for the search answer key: Valladolid (47186)
  and Tàrrega (25217), chosen where OpenStreetMap numbers the doors too (85% and 93% of their
  doors, against 15% for Spain: `scripts/es_osm_address_coverage.py`).
- **Postcodes:** 10,460 five-digit codes, written before the town ("28013 Madrid"), each at the
  middle of its CartoCiudad addresses.
- **Names:** 677,981 places and stations. Place names aren't filed under "de", "la" or Spanish
  articles (`LANGUAGE_NAME_STOP`), and a shard over 3 MB is split by three letters
  (`geocode.namesSplit`).
- **Roads:** walk 12.5 M nodes, 30.6 M edges; cycle 10.8 M, 24.1 M; drive 3.3 M, 7.2 M (profile
  `es`: 50 in town, 90 outside, 120 on motorways).
- **Timetables:** see "Spain (`es`)" in `DATA-SOURCES.md`. Metro de Madrid's last file (to
  2026-05-27) and Vigo's rolling week are read on the same weekday inside their own dates
  (`Feed.same_weekday`); Andalusia's consortia feed is read since feeds are parsed with commas
  said and not strictly (quotes left undoubled in its stop names). Service date 2026-12-15: 111
  feeds, 101 with connections, 729,857 connections (bus 670,788, metro 29,940, rail 18,115, tram
  10,260, coach 619), 107,435 stops.
- **Search (corpus, 548 cases, first result right):** 91% overall; addresses 84 to 86%, towns 98%,
  villages 99%, postcodes 100%.
- **Basemap:** cut to Spain's outline, to z12 in `es.pmtiles` (293 MB) and z13 in
  `es-z13.pmtiles` (312 MB).
- **Homes:** Fotocasa on the map, to rent and buy (listings 0.13.0), and Fotocasa links that
  carry the drawn area.

## Portugal (`pt`)

The mainland, clipped to a ring of the country plus 25 km (`[-9.86, 36.66, -5.88, 42.46]`;
`pipeline/hah/regions/pt.py`). Kilometres. Built on `hah cloud` (one small on-demand builder, about
20 minutes), 2026-12-09. Madeira and the Azores are not in it. Sources and licences:
`DATA-SOURCES.md`, "Portugal (`pt`)".

- **Zones:** 2,874 parishes (freguesias, BGRI 2021 subsections dissolved by `DTMNFR21`), five
  indicators: `overall` ("Economic hardship", the site's own index of income, unemployment, degree,
  lower secondary and overcrowding, equal weights), `income` (median gross income per taxpayer 2024;
  the municipality's where INE doesn't publish the parish's), `education`, `employment`, `housing`
  (overcrowding). Tenths among the mainland's parishes, 10 the least hardship. Lisbon has 24
  parishes and Porto 7: one value each.
- **Roads, places, walkability:** Geofabrik `europe/portugal` (430 MB), speed profile `pt` (50 in
  town, 90 outside, 100 on vias reservadas, 120 on motorways; untuned). Admin levels 6, 7 and 8: the
  municipality (concelho) is shown after a place name. Language `pt`: the number after the street,
  "R.", "Av.", "Pç.", "Dr." and the like spelled out, "nº", "s/n" and the floor ("2.º Esq.", "r/c")
  dropped, and articles a register leaves out ("Rua Flores") not counted as missing.
- **Addresses:** INE's address dataset via OpenAddresses, made readable by
  `scripts/make_pt_addresses_csv.py` (`pt/ine-addresses.csv.gz`, 40 MB): 2,314,373 doors on the
  mainland (2,302,138 in the ring after 12,235 held out: postcode areas 3000, central Coimbra, and
  7100, Estremoz), and OpenStreetMap's 491,224 numbered addresses. A register street and OSM's of the
  same words without articles and with titles in one form are one row, under OSM's name.
- **Postcodes:** 142,812 seven-digit codes ("1000-289", before the town) and their 524 four-digit
  areas, each at the middle of its register addresses.
- **Timetables:** 22 feeds (CP, Metro de Lisboa, Metro do Porto, STCP, Carris Metropolitana,
  Fertagus from their publishers; the rest from the Mobility Database's mirror; FlixBus Europe as
  coaches): 210,463 connections between 07:00 and 09:00 on Tuesday 2026-12-15
  (`HAH_TRANSIT_DATE` set: four city feeds end on 2026-12-31), 23,918 stops. Modes: bus, "Train,
  metro & tram" and any public transport; coaches (47) are under the 200 a mode needs.
- **Basemap:** cut to Portugal's outline, z0–7 context (8 MB) and z8–13 (151 MB).
- **Homes:** Casa Sapo on the site's map (rent and buy, listings `casasapo`), and Imovirtual links
  that carry the drawn area.

### Outputs (`pipeline/out/pt`, built 2026-12-09 on `hah cloud`)

- 625 MB in 18,064 files. Zones 7 MB; roads (walk 3.1 M nodes / 7.4 M edges, cycle 2.8 M / 6.2 M,
  drive 1.0 M / 2.3 M); geocode (34,599 place names; 187,184 named things; 360,214 streets);
  walkability 9 MB (149,030 POIs); transit as above.
- Step times on a small builder: zones 3 min (the BGRI dissolve), roads 7 min, geocode 5 min,
  basemap 28 s, walkability 2 min, transit 23 s.
- Check: 30 minutes by any public transport from Lisbon's Rossio reaches 56 km² (walking 3.3, a
  20-minute cycle 29); from Porto's São Bento 49 km²; Braga (city buses) 40 km².

### Search (2026-12-09)

`app/corpus/search/pt.jsonl`, 557 cases: 95% first right (addresses typed 95%, in full 94%, with
the town 92%; towns 95%, villages 94%, postcodes 100%); floors in `thresholds.json` a few points
under. The first build scored 88% (addresses 80%); the fixes are in
`docs/research/2026-12-08-countries/pt-impl.md`. Named searches (`search.data.test.ts`) include
"Av. da Liberdade, 105, 2.º Esq., 1250-140 Lisboa, Portugal" and "Rua de Santa Catarina 120, Porto".

## Germany (`de`)

The whole country, clipped to a ring of the country plus 20 km (`[5.47, 46.99, 15.43, 55.35]`;
`pipeline/hah/regions/de.py`). Kilometres. Built on `hah cloud` (spot, `--step-by-step`),
2026-12-08. Sources and licences: `DATA-SOURCES.md`, "Germany (`de`)".

- **Zones:** 10,775 municipalities (Gemeinden, BKG VG250-EW at 31 December 2023), one indicator:
  `overall`, "Socio-economic deprivation", the RKI's GISD 2023 deciles as published, turned round
  (10 the least deprived tenth; each tenth 1,077 or 1,078 municipalities). One value per
  municipality: a city is one zone (Berlin, Hamburg, Munich each one). No caution: no protected
  characteristic among GISD's ingredients.
- **Roads, places, walkability:** Geofabrik `europe/germany` (4.6 GB), speed profile `de` (50 in
  town, 100 outside, 130 on motorways and for `maxspeed=none`; untuned). Admin levels 2, 4, 6 and
  8: the Land is shown after a place name. Language `de`: the number after the street, streets
  written as one word, "Str." read as "Straße".
- **Addresses:** the Länder's house coordinates, 19,301,281 points from 15 Länder
  (`scripts/make_de_csv.py`, OpenAddresses' processed copies of each Land's file, October and
  November 2026): Berlin 394,932; Brandenburg 867,290; Baden-Württemberg 3,382,559; Bremen
  176,374; Hessen 1,630,797; Hamburg 285,001; Mecklenburg-Vorpommern 516,639; Niedersachsen
  2,562,470; Nordrhein-Westfalen 4,509,541; Rheinland-Pfalz 1,406,086; Schleswig-Holstein 953,360;
  Saarland 335,622; Sachsen 991,191; Sachsen-Anhalt 664,459; Thüringen 624,960. Bavaria: none
  (OpenStreetMap's). Only Berlin, Brandenburg, Bremen, Hamburg, Schleswig-Holstein, Saarland and
  Sachsen carry postcodes (4.0 million points). Held out for the answer key: the town of
  Quedlinburg and postcode 24937 (central Flensburg).
- **Postcodes:** five digits before the town ("10115 Berlin"); each at the middle of its
  addresses where the Land's file has postcodes, GeoNames' points for the rest.
- **Timetables:** gtfs.de's free national feed (from DELFI; 370 MB; about 30 days ahead of its
  build) and FlixBus's European feed as coaches.
- **Basemap:** cut to Germany's outline, z0–11 (283 MB) and z12 (369 MB) files; z13 (675 MB)
  left out.
- **Homes:** ImmoScout24 on the site's map (rent and buy, listings `immoscout`), ImmoScout24 links
  that carry the drawn area, and its radius links.

### Outputs (`pipeline/out/de`, built 2026-12-08/09 on `hah cloud`, one step a run)

- Zones 22 MB (10,775 municipalities); roads 1.5 GB (walk 25.0 M nodes / 61.2 M edges, cycle 21.0 M /
  49.0 M, drive 7.0 M / 15.2 M); geocode 1.5 GB (230,286 place names; 1,938,004 named things;
  1,319,078 streets; 20.9 M OSM addresses and 19,291,795 register points, 9,486 held out; 10,868
  postcodes); walkability 80 MB; transit 33 MB (1,780,186 connections on Tuesday 2026-12-15,
  316,519 stops; `HAH_TRANSIT_DATE` set, see above); basemap 688 MB (context to z7, z8–11, z12).
- Step times on the builder: zones 26 s, roads 20 min, geocode 2 h 27 min (silent while it runs),
  basemap under a minute, walkability about 20 min, transit 33 s. Walkability was lost to spot
  reclaims four times; it ran on demand. Street words as common as "Hauptstraße" (9.2 MB in one
  shard) are split by town (`find.py`, `TOWN_SPLIT`).

### Search (2026-12-09)

`app/corpus/search/de.jsonl`, 560 cases: 96% first right (addresses typed 95%, in full 92%, with
the town 91%; towns 98%, villages 99%, postcodes 100%); floors in `thresholds.json` a few points
under. Named searches (`search.data.test.ts`) include "Hauptstr. 120, 69117 Heidelberg" and
"Koeln" (umlauts written out are indexed as other names).

## Switzerland (`ch`)

The whole country, clipped to a ring of the country plus 15 km (`[5.71, 45.64, 10.71, 47.99]`;
`pipeline/hah/regions/ch.py`). Kilometres. Built on `hah cloud` (`--step-by-step`, small
builders), 2026-12-09. Sources and licences: `DATA-SOURCES.md`, "Switzerland (`ch`)"; the build
report: `docs/research/2026-12-08-countries/ch-impl.md`.

- **Zones:** 2,148 communes (swissBOUNDARIES3D, January 2022), one indicator: `income`, the
  ESTV's median equivalised net income per taxpayer for tax year 2022, ranked into tenths among
  the communes (10 the highest). One value per commune: Zürich, Geneva, Basel and Bern are each
  one zone. No caution.
- **Roads, places, walkability:** Geofabrik `europe/switzerland`, speed profile `ch` (50 in town,
  80 outside, 120 on motorways; untuned). Admin levels 2, 4, 6 and 8: the canton is shown after a
  place name, and its two letters ("Buchs SG") are another name for it. Language `ch`: German,
  French and Italian addresses at once (the number after the street); places' `name:de`,
  `name:fr`, `name:it` and `name:rm` are searchable.
- **Addresses:** swisstopo's official directory of building addresses, projected from LV95 on the
  builder (`ch/ch-addresses.csv`). Held out for the answer key: Langnau im Emmental, Delémont and
  Biasca.
- **Postcodes:** four digits before the town ("8001 Zürich"); each at the middle of its
  addresses, swisstopo's locality points for the rest.
- **Timetables:** opentransportdata.swiss's national GTFS for the 2027 timetable year (from 13
  December 2026; `GTFS_YEAR` in `regions/ch.py` changes each December) and FlixBus's European
  feed as coaches.
- **Basemap:** cut to Switzerland's outline.
- **Homes:** Flatfox on the site's map (rent, and the few homes for sale; listings `flatfox`) and
  Flatfox box links.

### Outputs (`pipeline/out/ch`, built 2026-12-09 on `hah cloud`, one step a run; validated in run `20261209-200152-26ab`)

- Zones 5.3 MB (2,148 communes); walkability 10 MB; basemap 183 MB (context to z7, z8–13 162 MB);
  415 MB saved in all, 561 MB served (16,057 files).
- Geocode: 72,740 place names; 206,424 named things; 194,534 streets; 2,244,847 OSM addresses and
  2,466,671 register points (10,866 held out); 3,190 postcodes; 2,339 admin areas.
- Transit: 371,934 connections on Tuesday 2027-01-12 (07:00–09:00), 49,880 stops, 34,862 trips;
  modes bus, train, transit (FlixBus's 21 connections are under the 200 a coach mode needs).
- Step times on the builder: zones 15 s, roads 7 min, walkability 3 min, geocode 6 min, basemap
  13 s, transit 10 s. Two spot reclaims (roads); the rest ran on demand.

### Search (2026-12-09)

`app/corpus/search/ch.jsonl`, 560 cases: 96% first right, on the build and on the published data
(`ch/2026-12-09`, published from run `20261209-201046-a820`) (addresses in full 96%, with the town
93%, typed 97%; towns 98%, villages 95%, postcodes 100%). The misses are almost all numbers
OpenStreetMap lacks in held-out Delémont (the index has the register's for real users). Floors in
`thresholds.json` a few points under. Named searches include "Genf" (Genève), "Buchs SG" and
"Buchs AG", and an address in each of German, French and Italian. Known weak spot: "ETH Zürich"
puts an office of that name in Glattbrugg first; the main campus ("ETH Zürich, Zentrum") is in
the first five.

## Poland (`pl`)

The whole country, clipped to a ring of the country plus 15 km (`[13.83, 48.79, 24.43, 55.05]`;
`pipeline/hah/regions/pl.py`). Kilometres. Built on `hah cloud` (large builders, one step a run),
2026-12-10. Sources and licences: `DATA-SOURCES.md`, "Poland (`pl`)"; the build report:
`docs/research/2026-12-08-countries/pl-impl.md`.

- **Zones:** PRG's cadastral units (gminas, the town and rural parts of mixed gminas, Warsaw's
  districts, Kraków's and Łódź's delegatury), the bigger towns as 1 km squares cut to the unit.
  Indicators `overall` (homearea.info's own hardship index: half the area's employment rate on
  Eurostat's 2021 grid, half its unit's registered unemployment, census education and PIT per
  head from GUS's Local Data Bank), `employment`, `education`, `income`, in tenths of people
  aged 15 to 64 (10 the least hardship). No caution.
- **Roads, places, walkability:** Geofabrik `europe/poland`, speed profile `pl` (50 in town, 90
  outside, 120 on expressways, 140 on motorways; untuned). Admin levels 2, 4, 6 and 7: the
  voivodeship is shown after a place. Language `pl`: the kind of street first and often short
  ("ul.", "al.", "pl.", "os."), the number after, a flat after "/" or "m." left out.
- **Addresses:** PRG's address points (GUGiK), projected from EPSG:2180 on the builder
  (`pl/pl-addresses.csv`). Held out for the answer key: Piotrków Trybunalski and Konstantynów Łódzki.
- **Postcodes:** `NN-NNN` before the town ("00-950 Warszawa"), each at the middle of its addresses.
- **Timetables:** every train (mkuran.pl's file from PKP PLK), WKD, 33 city networks and FlixBus,
  read on Tuesday 2026-12-15 (`regions/pl.py`, `TRANSIT_DATE`). The rail and Warsaw files end in
  early January: rebuild then with a new date.
- **Basemap:** cut to Poland's outline.
- **Homes:** Otodom on the site's map (rent and buy; listings `otodom`) and Otodom links that carry
  the drawn area.

### Outputs (`pipeline/out/pl`, built 2026-12-10/11 on `hah cloud`, one step a run; validated in run `20261211-024748-6aa6`)

- Zones 21.5 MB (15,036 areas); walkability 33 MB; basemap context to z7 38 MB, z8–13 in two
  stripes (largest 392 MB); 2.17 GB served (38,083 files).
- Geocode: 139,255 place names; 2,250,678 find rows; 482,559 street rows filed; 8,592,574 register
  points read; 20,553 postcodes.
- Transit: 535,681 connections on Tuesday 2026-12-15 (07:00–09:00): bus 413,938, tram 104,217,
  rail 14,235, metro 3,226, coach 65; 48,658 stops, 29,265 trips; no feed at zero, every stop served.
- Step times on the builder: zones 5 min (33 min with BDL and the register fetched), roads 20 min,
  geocode 63 min, basemap 34 s, walkability 10 min, transit 1 min.

### Search (2026-12-11)

`app/corpus/search/pl.jsonl`, 660 cases: 96.7% first right on the build (addresses in full 97%,
with the town 95%, typed 99%; towns 100%, villages 90% (shared names), postcodes 100%). Floors in
`thresholds.json` a few points under. Named searches include "ul. Marszałkowska 10/12, 00-590
Warszawa", "ul. Piotrkowska 100 m. 5, Łódź", "al. Jerozolimskie 44, Warszawa", "Krakow" and "Lodz".

## Austria (`at`)

The whole country, clipped to a ring of the country plus 15 km (`[9.29, 46.18, 17.42, 49.21]`;
`pipeline/hah/regions/at.py`). Kilometres. Built on `hah cloud` (a small builder, on demand after
two spot reclaims), 2026-12-09. Sources and licences: `DATA-SOURCES.md`, "Austria (`at`)"; the
build report: `docs/research/2026-12-08-countries/at-impl.md`.

- **Zones:** 2,115 communes, Vienna as its 23 districts (Statistik Austria, 1 January 2024).
  Indicators `overall` (homearea.info's own hardship index: unemployment, tertiary education,
  compulsory schooling only; Statistik Austria 2024), `education` and `employment`, ranked into
  tenths (10 the least hardship). One value per commune. No caution.
- **Roads, places, walkability:** Geofabrik `europe/austria`, speed profile `at` (50 in town, 100
  outside, 130 on motorways; untuned). Admin levels 2, 4, 6 and 8: the Land is shown after a
  place. Language `at`: the number after the street, Vienna's flat parts ("12/3/14", "Top 5")
  left out.
- **Addresses:** BEV's address register (record date 1 October 2026), projected from three
  Gauss-Krüger zones on the builder (`at/at-addresses.csv`). Held out for the answer key:
  Dornbirn and Baden.
- **Postcodes:** four digits before the town ("1070 Wien"), each at the middle of its addresses.
- **Timetables:** every Verbund's file and Austria's trains from the Mobilitätsverbünde's platform
  (an account: `MOBILITAETSVERBUENDE_EMAIL`, `MOBILITAETSVERBUENDE_PASSWORD`), read on Tuesday
  2027-01-12 (`regions/at.py`, `mvo_download`); FlixBus. Without the account: Wiener Linien and ÖBB
  only (keyless), read on 2026-12-10.
- **Basemap:** cut to Austria's outline.
- **Homes:** willhaben on the site's map (rent and buy; listings `willhaben`) and willhaben links
  nearest the drawn area's middle first.

### Outputs (`pipeline/out/at`, run `20261209-215556-2f4d`, 2026-12-09)

- Zones 9.0 MB (2,115); walkability 12.6 MB; basemap 340 MB (context to z7 27 MB, z8–13 313 MB);
  846 MB served (19,216 files).
- Geocode: 54,596 place names; 1,126,580 find rows; 191,596 street rows filed; 2,491,894 register
  points read (17,938 held out); 2,232 postcodes.
- Transit (run `20261210-185737-4442`): 296,309 connections on Tuesday 2027-01-12 (07:00–09:00):
  bus 240,359, tram 36,549, rail 9,735, metro 8,412; 54,164 stops, 21,665 trips; no feed at zero,
  every stop served on the day. (The keyless build of 2026-12-09: 86,552, Vienna and trains only.)
- Step times on the builder: zones 35 s, roads 15 min, geocode 6 min, basemap 13 s, walkability
  3.5 min, transit 2.7 min.

### Search (2026-12-09)

`app/corpus/search/at.jsonl`, 560 cases: 97.9% first right on the build (addresses in full 99%,
with the town 97%, typed 99%; towns 98%, villages 96%, postcodes 100%). Floors in
`thresholds.json` a few points under. Named searches include "St. Johann in Tirol" and "St.
Johann im Pongau", "Neubaugasse 12/3/14, 1070 Wien" and "Mariahilfer Str. 45, Wien". "1070 Wien"
puts Vienna first and the postcode second.

## Italy (`it`)

The whole country: the mainland, Sicily, Sardinia and the small islands, clipped to one ring of
the country plus 15 km (`[6.39, 35.33, 18.71, 47.25]`; `pipeline/hah/regions/it.py`). Kilometres.
Built on `hah cloud` step by step (large builders, on demand after a spot reclaim), 2026-12-10/11.
Sources and licences: `DATA-SOURCES.md`, "Italy (`it`)"; the build report:
`docs/research/2026-12-08-countries/it-impl.md`.

- **Zones:** 33,946 areas of at least 1,500 people, merged from ISTAT's 2021 census sections
  (whole communes under 3,000 people; elsewhere runs of sections in Hilbert order within each
  sub-communal area). Indicators `overall` (homearea.info's own hardship index: schooling, degrees
  and employment, each indirectly standardised for age with Eurostat's national rates; ISTAT 2021),
  `education`, `employment`, and `income` (MEF's mean income per taxpayer per commune, 2024),
  ranked into tenths (10 the least hardship, or the highest income). No caution.
- **Roads, places, walkability:** Geofabrik `europe/italy`, speed profile `it` (50 in town, 90
  outside, 110 on main dual carriageways, 130 on autostrade; untuned). Admin levels 2, 4, 6 and 8:
  the province is shown after a place. Language `it` (`tidyItalian`).
- **Addresses:** ANNCSU's national file of 1 December 2026 (numbered rows with coordinates),
  title-cased with accents put back on the builder (`it/it-addresses.csv`). Held out for the answer
  key: Verona and Bergamo.
- **Postcodes:** five digits before the town, each at the median of OpenStreetMap's addresses with
  it (at least three), else GeoNames' point.
- **Timetables:** the Mobility Database's Italian feeds (Trenitalia's national file, Italo,
  Trenord, the city networks and regional buses; duplicates left out), BusOne's files for the
  networks it lacks, AMAT Palermo, EAV and FlixBus's European feed, read on Thursday 2026-12-10
  (`TRANSIT_DATE`: Trenitalia's file for the timetable from 13 December is provisional).
- **Basemap:** cut to Italy's outline (`ITA`).
- **Homes:** Subito on the site's map (rent and buy; listings `subito`), Idealista links that
  carry the drawn area, Subito radius links.

### Outputs (`pipeline/out/it`, 2026-12-11)

- Zones 63 MB (33,946); walkability 46 MB; geocode 1.3 GB; basemap 709 MB (z0-7, and z8-13 in
  two files split by area).
- Geocode: 200,898 place names; 946,232 find rows; 1,191,630 street rows filed; 20,440,734
  ANNCSU points read (74,781 held out); 4,849 postcodes.
- Transit (run `20261211-033405-59e2`, the publish): 980,949 connections on Thursday 2026-12-10
  (07:00–09:00): bus 919,447, tram 24,066, metro 17,440, rail 17,300, ferry 1,644, coach 229;
  150,970 stops, 55,300 trips; one small feed idle (Valle d'Aosta's buses).
- Step times on the builder: zones 7 min (the census workbooks, then dissolving 756,376 sections),
  roads 14 min, geocode 36 min, basemap 30 s, walkability 13 min, transit 20 s.

### Search (2026-12-11)

`app/corpus/search/it.jsonl`, 660 cases: **96% first right** on the build (addresses in full 97%,
with the town 95%, typed 98%; towns 99%, villages 90%, postcodes 100%). Floors in
`thresholds.json` a few points under. Named searches include "Via Zamboni, 33, 40126 Bologna BO",
"Corso Buenos Aires 33, Milano (MI)", "P.zza del Duomo 1, Milano" and "La Spezia". The held-out
addresses carry no postcode (ANNCSU has none).

## Mexico (`mx`)

The whole country, clipped to a ring of Mexico plus 15 km (`[-118.55, 14.38, -86.54, 32.88]`;
`pipeline/hah/regions/mx.py`). Kilometres. Built on `hah cloud` (large on-demand builders, one or
two steps a run), 2026-12-09/10. Sources and licences: `DATA-SOURCES.md`, "Mexico (`mx`)".

- **Zones:** 50,790 urban census tracts (INEGI's AGEBs, Marco Geoestadístico 2020), three
  indicators: `overall` ("Marginalisation", CONAPO's Índice de marginación urbana 2020 as published,
  ranked into tenths, 10 the least marginalised; levels worded as for hardship; no caution),
  `education` and `housing` (our own sums of CONAPO's published shares). The countryside is
  unshaded. Each tract is named after the nearest OSM colonia (neighbourhood or suburb) and its
  municipality.
- **Roads, places, walkability:** Geofabrik `north-america/mexico` (650 MB), speed profile `mx`
  (110 / 80 / 50, local streets 30; untuned). Admin levels 2 (México, home), 4 (states, shown after
  a place name) and 6 (municipalities). Language `es` with Mexico's forms ("#", "No.", "Int.",
  "C.P.", "Col.", "CDMX", "Blvd.", "Calz.", "Priv.", a date's day in figures).
- **Addresses:** INEGI's geographic addresses via OpenAddresses (`scripts/make_mx_addresses_csv.py`,
  `mx/inegi-addresses.csv.gz`):
  12,752,808 doors in the ring after 111,462 held out (Irapuato and Lagos de Moreno, where OSM numbers
  99% and 96% of them), and OpenStreetMap's 1,107,019 numbered addresses. Mexico City's are filed
  under the city, as OSM's are.
- **Postcodes:** 32,908 five-digit codes, before the town, each at the middle of its addresses
  (GeoNames for the few no address has).
- **Timetables:** 13 feeds from Codeando México's hub (Mexico City's SEMOVI feed, read inside its
  2025 services; Metrobús; El Insurgente; Jalisco; Yucatán; Querétaro; Jilotepec; Aguascalientes;
  Oaxaca; Zamora; Los Cabos): 1,170,478 connections between 07:00 and 09:00 on Tuesday 2026-12-15
  (`HAH_TRANSIT_DATE`), 40,176 stops; bus 1,152,568, metro 15,887, light rail 1,002, Cablebús 872,
  rail 149. Modes: bus, "Train, metro & light rail" and any public transport. Five feeds left out
  for made-up times (Toluca, Oaxaca's concession routes, Puerto Escondido, Uruapan, Zitácuaro).
  None for Monterrey, Puebla, León, Tijuana, Juárez or Torreón.
- **Basemap:** cut to Mexico's outline, z0–7 context (12 MB) and z8–13 (298 MB).
- **Homes:** Inmuebles24 on the site's map (rent and buy, listings `inmuebles24`, through a
  Mexican proxy), Casas y Terrenos after it; Mercado Libre box links.

### Outputs (`pipeline/out/mx`, built on `hah cloud`, validated in run `20261210-012319-e9d7`)

- 1.7 GB in 59,835 files: roads 854 MB, geocode 835 MB (114,371 place names; 351,118 named things;
  1,181,312 streets; 14,860 street shards, the largest 3.9 MB), zones 20 MB, transit 19 MB,
  walkability 14 MB, basemap z0–7 12 MB and z8–13 298 MB.
- Step times on a large builder: addresses (the converter) 5 min, zones 30 s, roads 4 min,
  walkability 6 min, geocode 22 min, basemap 20 s, transit 10 s.
- `hah validate`: 23 checks, 0 failed. `hah plausible`: 0 blocking; Tijuana, Puebla and Ecatepec
  have no timetable (`no-timetable`, accepted).
- 30 minutes from Bellas Artes (Mexico City): walk 13.7 km², cycle 132, bus 46.5, train 72.5, any
  public transport 93.7; Guadalajara's cathedral 14.1 / 141 / 73.7 / 42.8 / 99.0; Mérida 13.9 /
  41.0 by bus; Querétaro 13.6 / 35.9; Oaxaca 13.8 / 35.3 (`engine/bench/reach-check.ts`).

### Upgrade (2026-12-11, `sg/2026-12-11`, run `20261211-214134-efd8`)

Buses from DataMall's BusRoutes (busrouter.sg's raw copy: the DataMall key on file is an SDK key,
refused), run times from road distances at 16 km/h; the register topped up from OneMap. 286,035
connections on 2027-01-12 (bus 271,572, metro 14,463); from Raffles Place transit 30 reaches 113.3
km² against 12.3 walking (bus 30 48.0, 37.8 before). `hah validate` 26 checks, 0 failed; `hah
plausible` 0 blocking, 0 warnings; corpus 95% first right of 525 (regenerated from the new
register; postal codes 100%).

### Search (2026-12-10)

`app/corpus/search/mx.jsonl`, 660 cases: 86% first right (addresses in full 93%, with the town
88%, typed 91%; towns 96%, villages 59%, postcodes 100%); floors a few points under. Villages are
low because a bare name is shared by dozens of places in Mexico ("San José", "Guadalupe Victoria",
"El Progreso"): the first answer is a namesake hundreds of km away. Most address misses are
held-out numbers OpenStreetMap lacks (the answer is then the street). Named searches
(`search.data.test.ts`) include "Av. Insurgentes Sur 1602, Col. Crédito Constructor, 03940 Ciudad
de México, CDMX" and "Calle Morelos 100, Centro, Monterrey, N.L.".

## Chile (`cl`)

Continental Chile with Chiloé and the southern islands, clipped to a ring of the country plus 15 km
(`[-76.12, -56.28, -65.82, -17.15]`; `pipeline/hah/regions/cl.py`); Easter Island and Juan Fernández
are out. Kilometres. The default view opens on Santiago. Built on `hah cloud`, 2026-12-10. Sources
and licences: `DATA-SOURCES.md`, "Chile (`cl`)"; the build report:
`docs/research/2026-12-08-countries/cl-impl.md`.

- **Zones:** 4,835 urban census zones (INE's Censo 2024, zones of 100 people or more), four
  indicators: `overall` ("Economic hardship", homearea.info's own index of adults' schooling, skilled
  occupations and unemployment; tenths, 10 the least hardship; no caution), `education`
  (schooling), `employment` (unemployment) and `housing` (overcrowding, homes beyond repair,
  allegados). The countryside (rural localities) is unshaded. Each zone is named after the nearest
  OSM neighbourhood or suburb and its commune. Derived from CC BY-SA 4.0 data: share-alike.
- **Roads, places, walkability:** Geofabrik `south-america/chile` (353 MB), speed profile `cl`
  (120 / 100 / 50, city avenues 60–70, residential 40; untuned). Admin levels 2 (Chile, home), 4
  (regions, shown after a place name), 6 (provinces) and 8 (communes). Language `es` with Chile's
  forms ("Pje.", "Gral.", "Pdte.", "Depto.", "Of.", "Block", a region at the end).
- **Addresses:** INE's census addresses via OpenAddresses (`scripts/make_cl_addresses_csv.py`,
  `cl/ine-addresses.csv.gz`, made by the build when missing): 3,610,324 doors in the ring after
  39,915 held out (Ñuñoa and Vitacura), each street spelled as OSM spells it nearby; and
  OpenStreetMap's 571,435 numbered addresses.
- **Postcodes:** none.
- **Timetables:** 21 feeds, 1,026,322 connections between 07:00 and 09:00 on Tuesday 2026-12-15
  (`TRANSIT_DATE`), 24,259 stops: Santiago's DTPM feed 459,055 (bus 448,945, Metro 9,798, EFE's
  suburban trains 312, filed as trams); the regions' city buses (DTPR, read on Tuesday 2025-12-30,
  inside their files): Concepción 241,594, Valparaíso 82,123, Buin–Paine 79,507, Antofagasta 43,383,
  Temuco 38,102, Chillán 14,814, Valdivia 12,724, Iquique 11,718, Osorno 9,529, Puerto Montt 9,079,
  Punta Arenas 7,470, Calama 7,337, Tomé 3,625, Quintero 1,781, Linares 1,221, Villarrica 1,143,
  Castro 740, Tocopilla 719, Quellón 527; FlixBus 131 coach. No feed at 0. Modes: bus, "Metro &
  train" and any public transport. None for Rancagua, Talca, La Serena–Coquimbo, Arica, or any
  regional train.
- **Basemap:** cut to Chile's outline, z0–7 context (6.7 MB) and z8–13 (183 MB).
- **Homes:** Goplaceit on the site's map (rent and buy, listings `goplaceit`), Portal Inmobiliario
  after it (Chilean proxy); Portal Inmobiliario box links.

### Outputs (`pipeline/out/cl`, built on `hah cloud`, validated in run `20261210-233106-fa07`, published as `cl/2026-12-10` by run `20261210-234844-455f`)

- 640 MB in 28,362 files (basemap included): roads 173 MB, geocode 290 MB (31,216 place names;
  147,130 named things; 217,641 streets in 6,760 shards, the largest 2.0 MB), zones 2.7 MB, transit
  17 MB, walkability 4.3 MB, basemap 190 MB.
- Step times (small builder, on demand): zones 3 min (the 765 MB GeoPackage), roads 70 s, geocode
  15 min (the address converter 1 min, OSM's spelling for INE's streets), basemap 23 s; walkability
  ran out of memory on the small builder (32 GB) and was built on a large one with transit (1 min).
- `hah validate`: 22 checks, 0 failed. `hah plausible`: 0 blocking, 0 warnings (Santiago, Puente
  Alto, Antofagasta, Viña del Mar, Puerto Montt).
- 30 minutes from the centre: Santiago walk 14.0 km², cycle (20 min) 62.8, bus 48.8, Metro and
  train 99.3, any public transport 146.7; Puente Alto 11.6 / 51.3 by public transport; Antofagasta
  8.3 / 33.5; Viña del Mar 11.3 / 48.0; Puerto Montt 12.2 / 28.2.

### Upgrade (2026-12-11, `sg/2026-12-11`, run `20261211-214134-efd8`)

Buses from DataMall's BusRoutes (busrouter.sg's raw copy: the DataMall key on file is an SDK key,
refused), run times from road distances at 16 km/h; the register topped up from OneMap. 286,035
connections on 2027-01-12 (bus 271,572, metro 14,463); from Raffles Place transit 30 reaches 113.3
km² against 12.3 walking (bus 30 48.0, 37.8 before). `hah validate` 26 checks, 0 failed; `hah
plausible` 0 blocking, 0 warnings; corpus 95% first right of 525 (regenerated from the new
register; postal codes 100%).

### Search (2026-12-10)

`app/corpus/search/cl.jsonl`, 450 cases: 90% first right (addresses in full 84%, with the commune
86%, typed 88%; towns 99%, villages 93%); floors a few points under. Most address misses are
held-out doors in Ñuñoa and Vitacura that OpenStreetMap doesn't number, or whose street OSM names
otherwise ("Campoamor" for INE, another name in OSM): the answer is then a same-named street
elsewhere. Named searches (`search.data.test.ts`) include "Avda. Libertador B. O'Higgins 1058,
Santiago, Región Metropolitana" and "Av. Apoquindo 3000, Of. 301, Las Condes".

## Brazil (`br`)

The whole country as one region, clipped to a ring of Brazil plus 15 km (`[-74.72, -34.48, -34.05,
6.01]`; `pipeline/hah/regions/br.py`). Kilometres. Built on `hah cloud` (2026-12-10), one or two
steps a run. Sources and licences: `DATA-SOURCES.md`, "Brazil (`br`)".

- **Zones:** 146,104 areas: IBGE's 2022 census sectors, those under 1,000 people merged with their
  neighbours within a municipality (never across a favela's edge or between town and countryside),
  four indicators: `overall` ("Economic hardship", homearea.info's own index of the heads of
  household's income, literacy and basic services; hardship words; no caution), `income`,
  `education` (literacy) and `housing` (basic services), **each ranked within its state**. Each
  area is named after its biggest sector's favela, bairro or district and the municipality.
  `zones.pmtiles` 183 MB (z8–12); its largest tile, central São Paulo at z8, about 700 kB (Paris's
  280 kB).
- **Roads, places, walkability:** Geofabrik `south-america/brazil` (2.1 GB), speed profile `br`
  (110 / 100 / 60 in town, local streets 30; untuned). Admin levels 2 (Brasil, home), 4 (states,
  shown after a place name) and 8 (municipalities). Language `pt` with Brazil's forms.
- **Addresses:** IBGE's CNEFE 2022 (`scripts/make_br_addresses_csv.py`, `br/cnefe-addresses.csv.gz`,
  1.3 GB): 51,769,747 doors with a number; 51,733,606 in the ring, 35,601 of them held out (Cruz Alta and
  Mucuri, where OSM numbers 98% and 97% of them), and OpenStreetMap's 1,662,531 numbered addresses.
- **Postcodes:** 862,840 CEPs (23,590 five-digit areas), written "01310-100", last; each at the middle of its addresses; the
  first five digits an area of their own.
- **Timetables:** 12 feeds, 2,232,578 connections between 07:00 and 09:00 on Tuesday 2026-12-15
  (`TRANSIT_DATE`), 90,995 stops: bus 2,204,877, coach 10,170 (Rio's executive buses), metro 11,550
  (São Paulo 11,036, Recife 514), rail 4,782 (CPTM), tram 1,199 (Fortaleza's METROFOR lines,
  Recife's VLT, ARTESP's Santos feeders filed as trams). By feed: SPTrans 871,801; Rio (SMTR)
  348,523; ARTESP 278,210; Grande Recife 173,781; BHTRANS 173,244 and supplementary 18,550;
  Curitiba 118,084; EPTC (Porto Alegre, read on 2025-12-09) 116,612; ETUFOR (Fortaleza, read on
  2023-02-28) 100,653; ARCE 32,676; METROFOR 444. No feed at 0. None for Brasília, Salvador,
  Campinas' city buses, Goiânia, Manaus or Belém. Modes: bus, "Train & metro", coach and any public
  transport.
- **Basemap:** cut to Brazil's outline; z0–11, z12 (320 MB) and z13 in three stripes (89, 282 and
  212 MB): 1,134 MB in all.
- **Homes:** QuintoAndar on the site's map (rent and buy, listings `quintoandar`), ZAP Imóveis after
  it (through a Brazilian proxy); ZAP Imóveis and VivaReal box links.

### Outputs (`pipeline/out/br`, built on `hah cloud`; published as `br/2026-12-10`, run `20261211-030854-063e`)

- 5.1 GB in 175,513 files: geocode 3.2 GB (173,313 place names; 754,967 named things; 2,874,975
  streets; 59,546 street shards, the largest 4.0 MB), roads 1.7 GB, zones 186 MB, transit 38 MB,
  walkability 30 MB, basemap 1.13 GB (kept in the builder's cache, linked).
- `hah validate` (run `20261211-022648-8644`): 26 checks, 0 failed. `hah plausible`: 0 blocking;
  Salvador has no timetable (`no-timetable`, accepted).
- 30 minutes from the centre (`hah plausible`): São Paulo walk 13.5 km², cycle (20) 51.1, bus 42.9,
  train 30.5, any public transport 56.5; Rio 11.4 / 33.1 / 58.0 by bus; Belo Horizonte 14.4 / 87.1
  by bus; Fortaleza 11.0 / 83.0; Salvador walk only (2.9).
- Search corpus (660 cases, run locally against the build): 91.4% first right (addresses 81–86%,
  towns 99%, CEPs 100%).
- Step times: addresses (the converter, on a large builder) 30 min, zones 11 min, roads 34 min,
  walkability 15 min, geocode 1 h 50 min (xlarge, on demand), basemap 2 min, transit 30 s.

## Estonia (`ee`)

The whole country, clipped to a ring of the country plus 15 km (`[21.55, 57.36, 28.48, 59.83]`;
`pipeline/hah/regions/ee.py`). Kilometres. Built on `hah cloud` (small builders), 2026-12-09.
Sources and licences: `DATA-SOURCES.md`, "Estonia (`ee`)"; the build report:
`docs/research/2026-12-08-countries/ee-impl.md`.

- **Zones:** 4,872 areas: Statistics Estonia's 4,712 settlement units of 2021, with 13 towns
  replaced by their asumid or unofficial districts (Tallinn 84, Tartu 33, Pärnu, Narva, Viljandi,
  Rakvere and others); 4,631 written with a figure. homearea.info's own index (`zones/ee.py`):
  `overall` ("Hardship": half the area's employment rate on Eurostat's 2021 census grid, shared out
  by the address register's homes, half its municipality's or Tallinn district's unemployment and
  education from the 2021 census), `employment` and `education`; ranked in **tenths of people aged
  15 to 64**, not of areas. No caution (no protected characteristic).
- **Roads, places, walkability:** Geofabrik `europe/estonia`, speed profile `ee` (50 in town, 90
  outside; untuned). Admin levels 2, 6, 7 and 9: the county is shown after a place. Language `et`.
- **Addresses:** the national address system's extract 17 (ADS, 2026-11-20), one row per door
  (`ee/ee-addresses-2.csv`, made on the builder; "tn" left off, "AÜ" written "aiandusühistu", as
  OpenStreetMap writes them). Held out for the answer key: Viljandi linn and Saue vald.
- **Postcodes:** five digits before the town ("10117 Tallinn"), each at the middle of its addresses
  (doors and farms).
- **Timetables:** the ministry's national GTFS (every bus, Elron, Tallinn's trams, the island
  ferries) and FlixBus's European feed. **Read for Tuesday 2026-12-15** (`TRANSIT_DATE`): Elron's
  and the trams' services end on 2026-12-31, and the step's own choice (2027-01-12) gave 0 rail
  and 0 tram connections in the first build. Rebuild transit in January, when the 2027 timetables
  are in the feed.
- **Basemap:** cut to Estonia's outline.
- **Homes:** City24 on the site's map (rent and buy; listings `city24`, through Firecrawl). No links.

### Outputs (`pipeline/out/ee`, built 2026-12-09 on `hah cloud`; validated in run `20261209-214231-181c`)

- Zones 6.9 MB (4,631 areas); walkability 1.5 MB; basemap 97 MB (z8–13 68 MB); 114 MB saved,
  8,941 files.
- Geocode: 9,337 place names; 29,172 named things; 31,950 streets; 298,297 register points (15,370
  held out); 5,436 postcodes; 4,787 admin areas.
- Transit: 60,115 connections on Tuesday 2026-12-15 (07:00–09:00): bus 57,433, tram 2,191, rail
  485, ferry 6; 12,791 stops, 3,152 trips; modes bus, train ("Train & tram"), transit. FlixBus 0.
- Step times on the builder: zones 65 s, roads 79 s, geocode 42 s, basemap 14 s, walkability
  29 s, transit 3 s.

### Search (2026-12-09)

`app/corpus/search/ee.jsonl`, 451 cases: 95% first right on the build and on the published data
(`ee/2026-12-09`, published from run `20261209-215039-a173`) (addresses in full 94%,
with the town 92%, typed 93%; villages 98%, towns and postcodes 100%). The misses are numbers
OpenStreetMap lacks in held-out Viljandi and Saue (the index has the register's for real users),
and streets found a few hundred metres off. Floors in `thresholds.json` a few points under. Named
searches: Tallinn, Tartu, Otepää, Kuressaare, "Parnu", 10111, and four addresses written as
Estonians write them ("Narva mnt 5", "Ülikooli tn 18, 50090 Tartu").

## Hong Kong (`hk`)

The whole territory, clipped to a ring of Hong Kong plus about 3 km (`[113.78, 22.12, 114.47,
22.61]`; `pipeline/hah/regions/hk.py`); a strip of Shenzhen is inside it, as far as Geofabrik's
extract reaches. Kilometres. Built on `hah cloud` (spot, small), 2026-12-09. Sources and licences:
`DATA-SOURCES.md`, "Hong Kong (`hk`)".

- **Zones:** 2,252 small areas: C&SD's 2021 Small Subunit Groups, 72 of them merged by the index
  and dissolved from their parts. One indicator: `overall`, "Household economic status", the Health
  Bureau's GHESI 2021 mean household decile ranked into tenths, 10 the most well-off (chip
  "Economic status"; levels worded as for income). No caution: no protected ingredient. Each zone
  is named after the nearest OSM neighbourhood, suburb, town or village within 2 km.
- **Roads, places, walkability:** Geofabrik `asia/china/hong-kong` (38 MB), read with English
  names (`hah/osm_names.py`); speed profile `hk` (50 unsigned, expressways 80 unless signed;
  untuned). Admin levels 3 (Hong Kong, home), 5 (Hong Kong Island, Kowloon, New Territories) and 6
  (the 18 districts, shown after a place name). A street or a name is written with its suburb or
  new town (`context_kinds`: town and suburb). English addresses: the number before the street.
- **Addresses:** the Address Lookup Service's buildings (182,274; 2,088 held out: Tseung Kwan O and
  Tsing Yi); its housing estates, named buildings and villages are named things in search.
- **Postcodes:** none (Hong Kong has none).
- **Timetables:** the Hong Kong Community GTFS (MTR, Light Rail, buses, about half the green
  minibuses, ferries) and the Transport Department's trams and Peak Tram (stops between the first
  and last timed by distance). The "train" button is "MTR, light rail & tram".
- **Basemap:** Protomaps to z13, not cut to an outline (Shenzhen shows as context).
- **Homes:** Centaline on the site's map (rent and buy, listings `centaline`); no links.

### Outputs (`pipeline/out/hk`, built 2026-12-09 on `hah cloud`, run `20261209-184815-c619`)

- Zones 0.9 MB (2,252 small areas, all of GHESI's); roads 11 MB (walk 251,316 nodes / 629,702
  edges, cycle 94,077 / 168,954, drive 68,261 / 115,526); geocode 63 MB (3,198 place names;
  75,335 named things, 49,624 of them the register's estates, buildings and villages; 6,513
  streets; 63,202 OSM addresses and 176,609 register points, 2,088 held out; no postcodes);
  walkability 0.5 MB; transit 4.3 MB; basemap 11.5 MB (z13).
- Timetables for Tuesday 2027-01-12 (both feeds run to 2099), 07:00 to 09:00: 256,730
  connections, 12,782 stops, 19,795 trips: bus 238,860, metro (MTR) 8,683, tram 8,919 (Light Rail
  4,050 from the community feed, Hong Kong Tramways 4,869 from the Transport Department's), ferry
  208, Peak Tram 60. No feed at 0. From Central station, 30 minutes reach 7.8 km² on foot, 30.2 by
  bike, 50.7 by bus, 57.7 by train and 84.6 by any public transport (Sha Tin: 10.8, 48.0, 60.5,
  35.3, 76.9; `engine/bench/reach-check.ts`).
- Step times on the builder: zones 2 min (the extract's English names are written first, about a
  minute), roads 7 s, geocode about 2 min, transit seconds.

### Search (2026-12-09)

`app/corpus/search/hk.jsonl`, 379 cases (300 held-out register addresses in Tseung Kwan O and
Tsing Yi, 79 GeoNames places: Hong Kong has few of 500 people or more): 93% first right (addresses
in full 97%, with the town 89%, typed 90%; towns 98%, villages 96%; the same against the published
data, hk/2026-12-09); floors a few points under.
Most misses are held-out numbers OpenStreetMap doesn't have (the answer is then the street,
hundreds of metres away) and village names written differently ("Tsing Fai San Tsuen" against
OSM's "San Tsuen"). Named searches (`search.data.test.ts`) include estates ("Taikoo Shing", "Mei
Foo Sun Chuen") and "88 o king road tseung kwan o" (a street word that is also the town's).


## Singapore (`sg`)

The whole country, clipped to its subzones widened by about 400 m (`[103.598, 1.203, 104.095,
1.478]`; `pipeline/hah/regions/sg.py`): the ring follows the middle of the Johor Strait, so Johor
Bahru is outside; Sudong and Semakau (no residents) too. Kilometres. Built on `hah cloud` (spot,
small), 2026-12-10. Sources and licences: `DATA-SOURCES.md`, "Singapore (`sg`)".

- **Zones:** 332 URA Master Plan 2019 subzones; 217 scored (500 residents or more). One indicator:
  `overall`, "Type of home": the residents' mean rung of dwelling type (GHS 2025), ranked into
  tenths, 10 the largest and most private homes (levels worded as for income). Our own score, not
  an index; Spearman 0.74 with planning-area household income of S$15,000 or more.
- **Roads, places, walkability:** Geofabrik `asia/malaysia-singapore-brunei`, clipped; profile `sg`
  (50 unsigned, expressways 90; untuned). Admin levels 2 (Singapore, home), 6 (planning areas,
  shown after a place) and 7 (subzones). `language: "sg"`: the number first, "Blk" and units
  dropped, Bt/Jln/Lor/Upp/Ctrl… spelled out, Malay kinds of street never the filing word.
- **Addresses:** OneMap's register: the 2020 community copy topped up (2026-12-11) with OneMap's
  current answers for 42,236 postal codes (51,639 buildings; 1,950 codes new since 2020, 704 gone),
  plus HDB blocks still missing: 126,885 points (126,754 before), Clementi and Serangoon held out.
- **Postcodes:** 123,540 six-digit codes in the region (122,098 before; register, HDB, GeoNames),
  "Postal code".
- **Timetables:** buses made here (`sg_transit.py`) from LTA DataMall's BusRoutes (stops in order, road
  distances at 16 km/h) with DataMall's BusServices headways; MRT and LRT from DataMall's own train
  GTFS (`sg-train`). The "train" button is "MTR & LRT" ("MRT & LRT").
- **Basemap:** Protomaps to z13, not cut to an outline.
- **Homes:** 99.co on the site's map (rent and buy, listings `ninetynine`) and 99.co links round
  the area (circle, 1-4 km).

### Outputs (`pipeline/out/sg`, built 2026-12-10 on `hah cloud`, run `20261211-030021-3204`)

- Zones 0.1 MB (217 scored subzones); roads 15 MB (walk 286,489 nodes / 745,278 edges, cycle
  152,912 / 285,913, drive 98,750 / 165,762); geocode 49 MB (1,244 place names; 50,287 named
  things, 15,329 of them the register's; 5,229 streets; 126,754 register points, 15,231 held out;
  122,098 postal codes); walkability 0.4 MB; transit 4.6 MB; basemap 6.1 MB (z13).
- Timetable for Tuesday 2027-01-12 (the feed runs 2026-01-01 to 2027-12-31), 07:00 to 09:00:
  280,775 connections, 5,613 stops, 12,026 trips: bus 266,312, metro (MRT, LRT, Sentosa Express)
  14,463. One feed, not at 0. `hah plausible`: from the centre (Downtown), 30 minutes reach 12.3
  km² on foot, 37.8 by bus, 94.8 by train and 110.7 by any public transport (Woodlands: 9.1,
  20.5, 39.7, 63.9). 0 blocking, 0 warnings.
- Step times on the builder: zones under a second, roads 12 s, geocode 39 s, walkability 26 s,
  transit 2 s (the feed itself is made once, about 5 s, and cached).

### Upgrade (2026-12-11, `sg/2026-12-11`, run `20261211-214134-efd8`)

Buses from DataMall's BusRoutes (busrouter.sg's raw copy: the DataMall key on file is an SDK key,
refused), run times from road distances at 16 km/h; the register topped up from OneMap. 286,035
connections on 2027-01-12 (bus 271,572, metro 14,463); from Raffles Place transit 30 reaches 113.3
km² against 12.3 walking (bus 30 48.0, 37.8 before). `hah validate` 26 checks, 0 failed; `hah
plausible` 0 blocking, 0 warnings; corpus 95% first right of 525 (regenerated from the new
register; postal codes 100%).

### Search (2026-12-10)

`app/corpus/search/sg.jsonl`, 525 cases (300 held-out register addresses written the Singapore
ways, 60 postal codes as typed, GeoNames' places and URA's planning areas and subzones): 95.4%
first right (in full with "Blk" and the code 96%, with the town 95%, typed with a unit 94%; postal
codes 100%; planning areas 93%, subzones 99%); floors a few points under. Most misses are
held-out numbers OSM lacks (the answer is the street), GeoNames' old names ("Bedok New Town",
"Kampong Java Teban") and two areas outside the ring (Changi Bay, the Southern Group).
