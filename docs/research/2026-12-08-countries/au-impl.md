# Australia (`au`): implementation report, 2026-12-08

Files created (nothing else touched, no git commands):

- `pipeline/hah/zones/au.py`: the index and its readers
- `pipeline/hah/regions/au.py`: sources, feeds, postcodes, one `Country`
- `pipeline/scripts/make_gnaf_csv.py`: G-NAF zip to one CSV
- `pipeline/tests/test_au.py`: 20 tests, no network, no GDAL

`uv run pytest -q tests/test_au.py tests/test_country.py`: 29 passed. Built: `zones` and `transit`
into `pipeline/out/au/`. Not run (the lead's): roads, geocode, walkability, basemap, manifest.

## 1. What was built, with numbers

### Zones

- **59,295 zones written** (every scored SA1 found its boundary), in 37 s; `zones.pmtiles` 46.2 MB.
  Published totals: 61,845 SA1s in the boundary file (61,791 with a shape), 59,421 with a SEIFA
  score. The 126 fewer than SEIFA: 13 in the other territories, 51 under 20 people, 62
  with fewer than five of the six measures.
- Indicators: `overall` "Economic hardship" (59,295), `education` = SEIFA IEO decile as published
  (59,284), `income` = median household income (59,295), `employment` = unemployment rate
  (59,237). Featured: overall, education, income.
- **Validation: Spearman 0.90 against SEIFA's IRSAD score over 59,234 SA1s** (the US index got
  0.85 against SVI theme 1). Each measure alone against IRSAD: income 0.84, no degree 0.83, left
  school early 0.78, low income 0.63, unemployment 0.46, no vehicle 0.23.
- IEO direction checked in the workbook: decile 1 is the most disadvantaged, kept as is.
- Spot checks (mean decile of an SA2's SA1s: overall / education / income / employment):
  - Mosman South (Sydney) 9.6 / 10.0 / 9.1 / 7.1; Toorak (Melbourne) 9.5 / 10.0 / 8.9 / 6.6;
    Cottesloe (Perth) 9.8 / 10.0 / 9.7 / 6.8
  - Elizabeth (Adelaide) 1.0 / 1.0 / 1.2 / 1.1; Logan Central (Brisbane) 1.2 / 1.0 / 1.6 / 1.3;
    Broadmeadows (Melbourne) 1.8 / 2.3 / 2.1 / 1.4; Bridgewater-Gagebrook (Hobart) 1.5
  - Middle: Penrith 3.2 / 4.0 / 3.6 / 4.3; Launceston 5.2 / 7.7 / 4.5 / 4.4; Newtown (Sydney)
    6.9 / 9.9 / 8.0 / 6.5 (few cars pulls the inner city's overall figure down)
- Boundary cache: `hah-data-cache/au/sa1-2021.geojsonseq`, 120 MB, simplified to about 2 m.

### G-NAF

- `scripts/make_gnaf_csv.py` ran in 4 min 16 s, peak memory 1.7 GB. It found the November 2026
  zip through CKAN (1.73 GB) and read the tables straight from it.
- **10,550,777 rows, 634 MB** (`hah-data-cache/au/gnaf-addresses.csv`), from 15.1 million
  principal addresses: one per number per street. Per state: NSW 3,006,187; VIC 2,886,967; QLD
  2,086,290; WA 1,214,177; SA 854,126; TAS 283,697; ACT 144,896; NT 71,880; OT 2,557.
- 293,102 rows are ranges ("359-361"); about 1.0 million have a letter or a range.
- `gnaf-postcodes.csv`: 2,639 postcodes (the ABS's postal areas number 2,644), 80 kB.
- Read through `address_points.read_points`: 10,522,388 points inside the box, **25,793 held
  out**, 76 s, 3.5 GB peak. The geocode step will need that memory on top of its own.
- **The zip was kept** (82 GB free, over the 30 GB line): `hah-data-cache/au/g-naf_nov26_allstates_gda2020_psv_121.zip`,
  1.73 GB. The CSV does not need it; delete it if space is wanted.

### Transit

- **Service date Tuesday 2026-12-15** (37 of 39 feeds with dates cover it). Built in 164 s, mostly
  downloads. 135,198 stops, 33,013 trips, **813,635 connections**; `out/au/transit` 16 MB; largest
  tile 1.93 MB.
- Categories: bus 756,547; tram 33,203; rail 13,628; metro 8,918; ferry 861; coach 478. All four
  modes offered (bus, coach, train, transit).
- By feed: NSW 362,037 (rail 6,132, metro 1,685, tram 2,254, ferry 462, coach 106); Victoria
  metropolitan trains 7,233 (filed as metro), trams 28,473, metropolitan buses 134,991, regional
  trains 569, regional coaches 372, regional buses 4,100, SkyBus 128; SEQ 82,701 (rail 2,996);
  Transperth 118,118 (rail 2,690); Adelaide 57,240 (rail 1,241, tram 960); Launceston 2,855;
  Burnie 1,075; Darwin 2,877; Canberra light rail 560; Queensland's 18 regional feeds 10,157
  together (Townsville 2,772, Cairns 2,345, Toowoomba 1,510, Rockhampton 1,212).
- Each feed was read on its own clock (shift 0 s for all; zones Sydney, Melbourne, Brisbane,
  Perth, Adelaide, Darwin, Hobart).
- Mode labels: `train` = "Train, metro & tram" (rail, metro, tram). Ferries count only under "Any
  public transport".
- **Feeds with nothing on the day:**
  - `tas-hobart`: **Hobart has no buses.** Metro Tasmania's file at that address ended on
    2026-10-03 (the Mobility Database marks it inactive); the state's GTFS page
    (transport.tas.gov.au) answered 403 to a scripted request, so I stopped. The feed stays
    listed and will work when Metro renews the file.
  - `vic-10` (The Overland to Adelaide, not daily) and `qld-war` (Warwick): no service in the
    window.
- **Left out:** Canberra's buses (Transport Canberra's feed needs an API key). No feed exists for
  long-distance coaches; FlixBus has none for Australia (403).

### Homes

- view.com.au re-verified with one request each over central Brisbane
  (`topLeft=-27.45,153.00&bottomRight=-27.49,153.05`): rent 200, 463 homes, 25 listings and 200
  pins all inside the box; sale 200, 692 homes, 25 and 200 all inside.

### OSM

- The extract is there (980,910,538 bytes). Level-2 relation `name` = **"Australia"**. Level 4
  names are the full state names ("New South Wales", ISO3166-2 `AU-NSW`).

## 2. Decisions for the owner to check

Made by the lead (recorded in the module docstrings):

1. One region for the whole country; `timezone=None`.
2. Our own index instead of SEIFA's broad indexes; IEO, income and unemployment beside it.
3. G-NAF for addresses and postcodes; basemap to zoom 12.

Made by me:

4. **Six measures, not seven.** I dropped "average people per bedroom" (the DataPack's only
   crowding figure at SA1): it rises with children in a household, so it measures family size,
   and it ran the wrong way against every other measure. Without it the correlation went from
   0.87 to 0.90.
5. **Left out of the index:** everything on disability, family or household type, marital
   status, age, Indigenous status, birthplace, ancestry, language and religion; also renting from
   a housing authority (a stand-in for income source). Rent or mortgage stress and internet
   access are not in the 2021 SA1 DataPack.
6. **What the index can't avoid:** household income and leaving school early both follow age.
   "Households on under $650 a week" is not adjusted for household size (no equivalised income
   at SA1), so it picks up single pensioners.
7. **Which areas are scored:** at least 20 people, at least 5 of 6 measures, and scored by the
   ABS on some SEIFA index (its own exclusions). Other territories (Jervis Bay, Christmas, Cocos,
   Norfolk) left out.
8. **Box north edge moved from 10.0°S to 9.1°S**: `[112.9, -43.8, 153.7, -9.1]`. Thirteen
   inhabited Torres Strait SA1s lie north of 10°S (Boigu, Saibai, the Murray Islands). The cost:
   Papua New Guinea's south coast, Port Moresby included, is inside the box, so on the basemap
   (not in roads or search: the extract is Australia's alone). **Re-run the basemap dry run**, or
   put -10.0 back in `BBOX` if that is not wanted. Lord Howe Island (one SA1, 159°E) is outside
   either way; its zone is still written.
9. **Held-out postcodes: 7250** (Launceston, 23,098 points) **and 2671** (West Wyalong and
   villages, rural NSW, 2,695).
10. **G-NAF rows:** addresses with only a lot number are dropped; ranges are written "12-14";
    confidence under 0 dropped; coordinates are GDA2020 used as WGS84 (within about 1.8 m).
11. **Queensland's main feed is `SEQ_GTFS.zip`.** The research's `SEQ_SCH_GTFS.zip` is school
    services only; I left that one out. I added Rockhampton-Yeppoon (`RKY`), which the research
    missed. Translink's licence read on data.qld.gov.au: CC BY 4.0.
12. NSW's statewide feed includes 8,572 school bus routes (type 712), counted as buses.

## 3. Snippets for the lead

### `pipeline/hah/known_places.json`

```json
"au": [
  {"index": "names", "name": "Sydney", "kind": "city"},
  {"index": "names", "name": "Melbourne", "kind": "city"},
  {"index": "names", "name": "The University of Queensland", "kind": "university"},
  {"index": "pc", "code": "2042"},
  {"index": "pc", "code": "0800"},
  {"index": "find", "name": "Sydney Opera House"},
  {"index": "addr", "name": "King Street", "town": "Newtown"}
]
```

Sydney and Melbourne are `place=city` nodes in the extract (checked). The university's and the
Opera House's exact OSM names were not confirmed: check them with
`npx tsx scripts/find.ts au "…"` after the geocode build.

### `app/src/config.ts` REGIONS

```ts
  au: { path: "/au", blurb: "All states and territories" },
```

### `app/src/examples.ts`

```ts
  au: {
    caption: "Within a 30 minute train ride of Flinders Street Station, in the lower half for hardship",
    image: melbourne,
    search: {
      targets: [newTarget({ id: "example", label: "Flinders Street Station", at: [144.9665, -37.8184], modes: { train: 30 } })],
      combine: "all",
      filters: { deprivation: { overall: 6 }, walkability: 0 },
      area: null,
      prefs: { ...DEFAULT_PREFS },
    },
  },
```

(Coordinates from the station's node in the extract. Needs `import melbourne from "./assets/example-au.jpg"`.
A cycling alternative: the University of Queensland, St Lucia, `[153.0137, -27.4975]`, from the
research, unverified.)

### `make_overview_map.py` COUNTRY_REGIONS

```python
    "au": ("AUS", (112.0, -44.5, 154.5, -9.0)),
```

### `make_search_corpus.py` COUNTRIES

```python
    "au": lambda: country_cases("au", "AU", bbox=[112.9, -43.8, 153.7, -9.1]),
```

A postcode is shown as four digits after the suburb and state: "Newtown NSW 2042". Held-out
addresses for the answer key: rows of `gnaf-addresses.csv` with `POSTCODE` 7250 or 2671.

### `app/src/search.data.test.ts`

```ts
  au: [
    { q: "Sydney", expect: { label: "Sydney", kind: "city" }, near: [151.208, -33.870], km: 5 },
    { q: "Melbourne", expect: { label: "Melbourne", kind: "city" }, near: [144.963, -37.814], km: 5 },
    { q: "2042", expect: (r) => /2042/.test(r.label), near: [151.177, -33.899], km: 2 },
    { q: "Darwin NT 0800", expect: (r) => /0800|Darwin/.test(r.label), near: [130.841, -12.461], km: 3 },
    { q: "314 King Street, Newtown NSW 2042", expect: (r) => /King St/.test(r.label), near: [151.1795, -33.8970], km: 0.3 },
  ],
```

(The postcode points are G-NAF medians from the file made here; 314 King Street is a G-NAF row.)

### `app/src/data/region.ts` ZONE_REGIONS (time zone)

Australia has several; the build reads each feed on its own clock. If the app needs one zone for
a region, it needs a per-state answer here: not solved in my files.

### DATA-SOURCES.md entries

**Australia: neighbourhood measure (adopted: own index).** ABS Census 2021 General Community
Profile DataPack, SA1, short header:
`https://www.abs.gov.au/census/find-census-data/datapacks/download/2021_GCP_SA1_for_AUS_short-header.zip`
(382 MB; CC BY 4.0, from the zip's licence readme). Tables G01, G02, G33, G34, G43. Six
measures, equal weights, national tenths; 59,295 SA1s scored. Spearman 0.90 against SEIFA IRSAD.
Method and what was left out: `pipeline/hah/zones/au.py`.

**SEIFA 2021, SA1 (adopted in part).** ABS workbook (24 MB, CC BY 4.0), URL in `zones/au.py`.
IRSD, IRSAD and IER rejected as indicators: disability, one-parent families, separated or
divorced, lone-person households and poor English are inside single scores. IEO adopted as
`education` (clean ingredients; decile 1 = most disadvantaged). IRSAD's score is used only to
validate ours. The workbook's list of scored SA1s gives the ABS's exclusions.

**ASGS Edition 3 SA1 boundaries (adopted).** ABS shapefile, GDA2020 (100.6 MB, CC BY 4.0).
61,845 features, 61,791 with a shape; simplified to about 2 m (120 MB as GeoJSON lines).

**G-NAF (adopted).** Geoscape Australia on data.gov.au,
`https://data.gov.au/data/dataset/geocoded-national-address-file-g-naf`; November 2026 release,
1.73 GB zip, found through the CKAN API. Open G-NAF End User Licence Agreement (CC BY 4.0 terms
plus the mail-list restriction); credit as in `regions/au.py`. `scripts/make_gnaf_csv.py` writes
10,550,777 rows (634 MB) and 2,639 postcode points. Held out: postcodes 7250 and 2671 (25,793
points).

**Postcodes (adopted: from G-NAF; GeoNames AU as fallback).** Median of each postcode's addresses.

**Transit feeds (adopted, all keyless).** Transport for NSW statewide (CKAN download, "Creative
Commons Attribution", 278 MB); Transport Victoria (CC BY 4.0; a zip of 8 zips, 276 MB, unpacked
into `transit/au/vic-N.zip`); Translink SEQ and 18 regional feeds
(`gtfsrt.api.translink.com.au/GTFS/<CODE>_GTFS.zip`, CC BY 4.0 read on data.qld.gov.au);
Transperth (terms page not read); Adelaide Metro (licence not stated); Metro Tasmania Hobart,
Launceston, Burnie (not stated; **Hobart's file expired 2026-10-03**); Darwin (terms page not
read); from the Mobility Database: Canberra light rail (CC BY 4.0), SkyBus Melbourne and Hobart,
Byron Bay Express, Bruny Island ferry. **Rejected:** Transport Canberra buses (API key);
Translink's `SEQ_SCH` (school services); FlixBus (no Australian feed). Numbers: section 1.

**Homes ladder row, Australia.** Rung 1 (API): none open (Domain's needs an account manager).
Rung 2 (scrape on demand): view.com.au's search pages answer plain requests and carry listings
with coordinates in `__NEXT_DATA__`; not built. realestate.com.au, Domain, Allhomes, Homely,
Flatmates, rent.com.au refuse (429/403). Rung 3 (drawn area in a link): none found. Rung 4
(shipped): view.com.au box links, rent and sale, verified 2026-12-08. **So Australia ships on
rung 4 only: by the owner's rule it also needs the apology line or a listings adapter for
view.com.au.**

### DATA.md section

**Australia (`au`).** One region: the states, the NT and the ACT; box `[112.9, -43.8, 153.7, -9.1]`.
Zones: 59,295 SA1s (2021), four indicators, `zones.pmtiles` 46 MB, built in 37 s. Addresses:
G-NAF, 10.52 million points in the box, 25,793 held out. Postcodes: 2,639. Transit: 39 feeds with
dates, 135,198 stops, 813,635 connections on 2026-12-15, 16 MB. Basemap to zoom 12. Roads,
geocode, walkability and basemap sizes: to fill in after the lead's build.

## 4. What didn't work, and things to know

- **Hobart's buses and Canberra's buses are missing** (above). Two capitals without buses.
- **`fetch` would save a web page as the address CSV.** `read_points` calls `fetch(source)` for the
  `openaddresses` schema, and G-NAF's `Source.url` is the dataset page, as asked. If the CSV were
  missing, the page's HTML would be saved under its name. I guard it in `regions/au.py`: its
  `build_geocode` raises `ManualDownloadRequired` first. A cleaner fix in `address_points.py`
  (treat a `manual` source like `nena-csv`) is the lead's to make.
- **Melbourne's suburban trains are GTFS type 400**, which `route_category` files as metro: they
  show under "Train, metro & tram" correctly, but sit in the `local` layer (top speed 18 m/s as
  the crow flies). An express hop faster than that could be missed by the engine. Not checked.
- **The `au` profile has one rural default (100)**; WA and the NT use 110.
- **`show_level=4` writes the full state name** ("Newtown, New South Wales"). Australians write
  "Newtown NSW"; the abbreviation is in OSM's `ISO3166-2` and `ref` tags. Whether `AdminAreas` can
  show it, I did not check.
- The research's sanity coordinates for the university and Bright were from memory; the tests use
  them only as "inside the box".
- No `ruff` in the project's environment, so the new files were not linted.
- Scratch files of mine: `/private/tmp/claude-502/s/556922081355/scratchpad/au-impl/` (two
  view.com.au pages, a Metro Tasmania page, the transit log); safe to delete.
