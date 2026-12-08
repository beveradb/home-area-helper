# New Zealand (`nz`): implementation report, 2026-12-08

Worktree: `the repo`. New files only,
nothing existing edited, no git changes:

- `pipeline/hah/zones/nz.py` (IMD23 reader)
- `pipeline/hah/regions/nz.py` (the `Country`)
- `pipeline/tests/test_nz.py` (9 tests; `uv run pytest -q tests/test_nz.py tests/test_country.py`: 18 passed)

Built in `pipeline/out/nz/`: `zones.pmtiles` (8.8 MB), `zones-meta.json`, `transit/` (2.4 MB),
`transit-meta.json`. Roads, geocode, walkability, basemap not run (the lead's). The OSM extract
(`osm/new-zealand-latest.osm.pbf`, 407 MB) is not in the cache yet.

## 1. What was built, and the numbers

### Zones: IMD23 (University of Auckland), SA2 2023

- Source: `https://hgd.auckland.ac.nz/files/2025/12/IMD2023.gdb_.zip` (10.9 MB), cached as
  `hah-data-cache/nz/IMD2023.gdb.zip`; layer `IMD2023` turned once into
  `nz/imd2023-sa2.geojsonseq` (44 MB) by `ogr2ogr` (through `geojson_features`). Geometry and
  deciles are in the one layer, so there is no join between files.
- **2,285 zones written.** The layer has 2,311 SA2 polygons; 2,286 have an index (the published
  total: matches the research and the workbook); 25 blanks are lakes and uninhabited islands
  (Lake Taupō, Kapiti Island, …). One more is left out: **Chatham Islands** has an index but is
  outside the box (it would stretch the tileset across the antimeridian). Each decile holds 228
  or 229 areas.
- Indicators (8), all from the file's own `Decile_*` columns, turned round (`11 - d`) so 10 is
  the least deprived: overall (featured), crime (featured), education (featured), income,
  employment, health, housing, access. Every one of the 2,286 areas has all eight.
- Spot checks (app deciles, 10 = least deprived):
  - Ōtara Central (South Auckland): overall 1, crime 1, education 2
  - Rotorua Central: overall 1, crime 1
  - Aranui (east Christchurch): overall 1
  - Khandallah North (Wellington): overall 10; Fendalton (Christchurch): overall 10; Remuera North (Auckland): overall 10
  - Ponsonby East (inner Auckland): overall 8 but crime 2 (a nightlife area: plausible)
- Tileset bounds: 166.43, -47.29 to 178.58, -34.39 (inside the box).

### Transit

- **Service date 2026-12-15** (a Tuesday). 15,710 stops, 5,149 trips, **129,987 connections**
  in the morning window: bus 128,033, rail 1,791, tram 72, ferry 91, coach 0, metro 0.
  Modes offered: bus, train, transit (no coach: no coach feed exists).
- Per feed (none skipped, all 12 read):

  | Feed | From | Connections |
  |---|---|---|
  | `at` Auckland Transport | publisher | 59,452 (bus 58,128, rail 1,250, ferry 74) |
  | `metlink` Wellington | publisher | 25,430 (bus 24,814, rail 539, tram 72 = the cable car, ferry 5) |
  | `mdb-1313` Metro Christchurch | Mobility Database mirror (publisher needs a key) | 17,840 (bus 17,833, ferry 7) |
  | `busit` Waikato | publisher | 6,801 (bus 6,799, rail 2 = Te Huia) |
  | `orc` Otago (Dunedin, Queenstown) | publisher | 6,459 (bus 6,454, ferry 5) |
  | `baybus` Bay of Plenty | publisher (remix.com copy, Nov 2026) | 5,662 |
  | `tld-7912` Horizons (Manawatū-Whanganui) | mirror (publisher's URL is 404) | 3,989 |
  | `gobay` Hawke's Bay | publisher (Trillium) | 1,729 |
  | `citylink` Whangārei | publisher (remix.com) | 1,048 |
  | `ebus` Nelson | publisher (Trillium) | 855 |
  | `taranaki` | publisher (Trillium) | 704 |
  | `mdb-3425` Mahu City Express | mirror | 18 |

- Rail is 1,791 connections, which is right for NZ: there is no national passenger railway
  timetable, only Auckland's and Wellington's suburban trains and Te Huia.
- **How the feed list is made:** nine explicit `Feed`s read from their publishers (newer than
  the mirrors, and Hawke's Bay and Northland are not in the catalogue at all), then
  `mobility_feeds(BBOX, ("NZ",), prefix="nz", skip_ids=FROM_PUBLISHER)` for whatever else the
  catalogue lists: today Christchurch, Horizons and Mahu City Express. A new NZ feed added to
  the catalogue is picked up on the next build.
- FlixBus: `gtfs_generic_nz.zip` is 403 (no NZ feed). Not added.

### Postcodes

GeoNames `NZ.zip`: 1,738 rows, 1,737 distinct 4-digit codes, all inside the box. One point per
code (6011 at 174.7936, -41.297; 1010 at 174.7635, -36.8485).

## 2. Decisions for the owner to check

Made by the lead session (recorded in both modules' docstrings):

1. **IMD23, not NZDep2023.** NZDep's nine ingredients include people in sole-parent families
   (family status) and only the combined figure is published. Cost: zones are SA2s of about
   2,000 people rather than SA1s of about 150.
2. **IMD23's Income domain is kept**, though it counts income-tested benefits and Working for
   Families tax credits (which depend on having children): it measures income.
3. **All seven domains used**; none measures a protected characteristic. Health is deaths,
   hospital admissions and cancer registrations, age-standardised (health, not disability).
4. No address register for now; `home_links` empty; bbox, profile `nz`, locale `en-GB`.

Mine:

5. **Chatham Islands' SA2 left out** of the zones (outside the box).
6. **Admin levels `(2, 4, 6)`, `show_level=4`** (region: "Ponsonby, Auckland", "Cambridge,
   Waikato"). The level meanings come from the research's counts; I could not check names in
   the extract (not downloaded; one Overpass query failed and I did not retry). With level 6
   shown instead, places would read "…, Christchurch City" / "…, Waipa District". Check a few
   real searches after the geocode build. `home="New Zealand / Aotearoa"` was checked: it is
   the `name` of OSM relation 556706.
7. **Featured: overall, crime, education.**
8. **"Train" covers Wellington's cable car** (GTFS type 5, category tram: 72 connections).
   Ferries (91 connections) are only under "Any public transport".
9. **Help text wording** for housing ("overcrowded, damp or mouldy homes, and how many
   households rent") and education follows the research's summary of the 2017 paper and the
   IMD18 additions; the research marked the ingredient detail "partly verified". Worth a
   read against IMD23's own technical notes before publishing.
10. The access indicator's scale is worded "Furthest / Nearest" (it is distance to services, so
    rural areas rank lowest: remoteness, not hardship).
11. Licences recorded as "not stated" for five feeds (Waikato, Hawke's Bay, Northland, Nelson,
    Taranaki): neither the Mobility Database nor the research gives one. Metlink's is its own
    terms page, which nobody has read yet.

## 3. Snippets for the lead session

### `pipeline/hah/known_places.json`

```json
"nz": [
  {"index": "names", "name": "Auckland", "kind": "city"},
  {"index": "names", "name": "Christchurch", "kind": "city"},
  {"index": "names", "name": "Wellington", "kind": "city"},
  {"index": "names", "name": "University of Otago", "kind": "university"},
  {"index": "pc", "code": "6011"},
  {"index": "find", "name": "Sky Tower"},
  {"index": "addr", "name": "Lambton Quay", "town": "Wellington"}
]
```

(Names not checked against the extract, which isn't downloaded. OSM may name the cities' place
nodes plainly; the university may be "University of Otago" or carry its Māori name too.)

### `app/src/config.ts` REGIONS

```ts
nz: { path: "/nz", blurb: "North, South and Stewart Islands" },
```

### `app/src/examples.ts`

```ts
nz: {
  caption: "Within a 20 minute bike ride of the University of Auckland, avoiding the most deprived areas",
  image: auckland, // import auckland from "./assets/example-nz.jpg" (to be captured)
  search: {
    targets: [newTarget({ id: "example", label: "University of Auckland", at: [174.7700, -36.8523], modes: { cycle: 20 } })],
    combine: "all",
    filters: { deprivation: { overall: 4 }, walkability: 0 },
    area: null,
    prefs: { ...DEFAULT_PREFS },
  },
},
```

### `make_overview_map.py` COUNTRY_REGIONS

```python
"nz": ("NZL", (165.0, -48.0, 179.5, -33.5)),
```

(Natural Earth's NZL includes the Chathams at 176.5° W and other outlying islands; the home box
keeps the main islands only.)

### `make_search_corpus.py` COUNTRIES

ISO code `NZ`; a postcode is shown as four digits with no space, after the town:
"24 Pandora Place, Pakuranga, Auckland 2010". Units are written "1/24 Pandora Place" or "24A".
Fold macrons (Whangārei / Whangarei).

### `app/src/search.data.test.ts`

```ts
nz: [
  { q: "Auckland", expect: { label: "Auckland", kind: "city" }, near: [174.76, -36.85], km: 6 },
  { q: "Christchurch", expect: { label: "Christchurch" }, near: [172.63, -43.53], km: 5 },
  { q: "University of Otago", expect: (r) => /Otago/.test(r.label), near: [170.514, -45.865], km: 2 },
  { q: "6011", expect: (r) => /6011/.test(r.label), near: [174.794, -41.297], km: 3 },
  { q: "Wanaka", expect: (r) => /W[aā]naka/.test(r.label), near: [169.13, -44.70], km: 5 },
  { q: "Lambton Quay, Wellington", expect: (r) => /Lambton Quay/.test(r.label), near: [174.776, -41.283], km: 1.5 },
],
```

### `docs/DATA-SOURCES.md`

```markdown
### New Zealand

**Index of Multiple Deprivation 2023 (IMD23): adopted.** University of Auckland, Health
Geography and Deprivation group (`https://hgd.auckland.ac.nz/data/`). One file,
`https://hgd.auckland.ac.nz/files/2025/12/IMD2023.gdb_.zip` (10.9 MB, file geodatabase, layer
`IMD2023`, EPSG:2193): 2,311 SA2 2023 polygons with ranks and deciles overall and for
Employment, Income, Crime, Housing, Health, Education and Access; 2,286 have an index. Decile 10
is the most deprived (flipped). Licence as read in the workbook's conditions of supply:
"licensed by The University of Auckland for re-use under the Creative Commons Attribution 4.0
New Zealand licence"; made in Stats NZ's IDI ("not official statistics"). 2,285 zones written
(the Chatham Islands are outside the box). No domain measures a protected characteristic; the
Income domain counts income-tested benefits and family tax credits (income: kept).

**NZDep2023: rejected.** University of Otago, SA1 (32,523 areas of about 150 people), CC BY 4.0.
One of its nine ingredients is people in sole-parent families (family status) and only the
combined decile and score are published, so it can't be removed. Also: otago.ac.nz answers
scripts with a Cloudflare challenge (a keyless copy is on EHINZ's ArcGIS service).

**SA2 boundaries: Stats NZ**, CC BY 4.0, used as they come inside the IMD23 file. Stats NZ's
own keyless ArcGIS service (`services2.arcgis.com/vKb0s8tBIA3bdocZ/…/Statistical_Area_2_2023`)
was not needed; `datafinder.stats.govt.nz` needs a login (401).

**Addresses: OpenStreetMap only, for now.** LINZ NZ Addresses (2,440,245 points, CC BY 4.0)
were imported into OSM, which has about 96% of them (2,333,274 with a house number).
`data.linz.govt.nz` needs a key (401); LINZ's own ArcGIS copy is keyless
(`https://services.arcgis.com/xdsHIIxuCWByZiCB/arcgis/rest/services/LINZ_NZ_Addresses/FeatureServer/0`,
2,000 a page). Not read yet: it needs a paged reader (see below). No postcode field.

**Postcodes: GeoNames** `NZ.zip`, CC BY 4.0: 1,737 four-digit codes, one point each. NZ Post's
file isn't open. Could be refined from OSM's `addr:postcode` (444,729 objects).

**Timetables: twelve feeds, no national one.** Read from publishers: Auckland Transport
(`gtfs.at.govt.nz/gtfs.zip`, CC BY 4.0), Metlink (`static.opendata.metlink.org.nz/v1/gtfs/full.zip`,
own terms), Otago (`orc.govt.nz/transit/google_transit.zip`, CC BY 4.0), Waikato BUSIT
(`wrcscheduledata.blob.core.windows.net/wrcgtfs/busit-nz-public.zip`), Bay of Plenty
(`au-gtfs.remix.com/boprc-nz-public.zip`, CC BY 4.0), Hawke's Bay, Nelson and Taranaki
(`data.trilliumtransit.com/gtfs/{hbrc,nsn,trc}-nz/…`), Northland (`au-gtfs.remix.com/nrc-nz-public.zip`).
From the Mobility Database's mirror: Christchurch (`mdb-1313`; the publisher's URL needs a
key), Horizons (`tld-7912`; publisher's URL 404, mirror last refreshed 2026-07-08, service
dates to 2026-12-31: going stale) and Mahu City Express (`mdb-3425`). Built 2026-12-08 for
2026-12-15: 129,987 connections (bus 128,033, rail 1,791, tram 72, ferry 91). Missing, no feed
found: InterCity coaches, KiwiRail long-distance trains, the Cook Strait ferries, Invercargill,
Gisborne, Timaru, Marlborough, West Coast. No FlixBus.
```

Homes ladder row:

```markdown
| New Zealand | 1 API: Trade Me's needs approved credentials (401). 2 Scrape on demand: homes.co.nz's keyless JSON gateway takes an encoded polygon (adapter in progress); realestate.co.nz's JSON API has no geographic filter. 3 Area in a link: none verified (homes.co.nz `searchLoc` untested in a browser). 4 Rough links: none verified, so `home_links` is empty. |
```

### `docs/DATA.md`

```markdown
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
- **Homes:** no portal links yet; a listings adapter is being built.
```

## What a LINZ address reader would need

- A fetch function like `zones/boundaries.py:fetch_lsoa21`: page
  `…/LINZ_NZ_Addresses/FeatureServer/0/query` with `where=1=1`, `outSR=4326`, `f=json` (or
  `geojson`), `orderByFields=address_id` (check the object id field's name), `resultOffset`,
  `resultRecordCount=2000`, `outFields=full_address_number,full_road_name,suburb_locality,town_city,territorial_authority,address_lifecycle`:
  about 1,221 requests, written to one cache file (`nz/linz-addresses.csv`), failing if far
  fewer than 2.4 million rows arrive.
- Written as the `openaddresses` CSV (NUMBER = `full_address_number`, which already holds
  "1/24" and "24A"; STREET = `full_road_name`; CITY = `town_city` or, where blank,
  `suburb_locality`; POSTCODE blank; LON, LAT), the existing schema in `address_points.py`
  would read it; keep only `address_lifecycle = Current`.
- A hold-out by `territorial_authority` (two councils) for the answer key, as the Dutch build
  holds out two municipalities: that needs the column carried through, which the
  `openaddresses` schema may not do (check `AddressPoints.hold_out`).
- Since OSM already has 96%, the gain is small; the better use may be as the answer key.

## 4. What didn't work or isn't done

- The Overpass query to list admin level 4 and 6 names returned a non-JSON answer; not retried.
  The admin levels are unverified against the extract.
- `ruff` isn't installed in the pipeline's environment, so no lint was run.
- Known-place names, the example's coordinates and the search cases are from general knowledge
  and the research's sanity places, not checked against a geocode build.
- Horizons' mirror stops at 2026-12-31: after that the feed drops out unless the mirror or the
  publisher's URL comes back.
