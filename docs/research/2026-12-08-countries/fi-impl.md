# Finland (`fi`): implementation report, 2026-12-08

Files created (nothing else touched, no git commands):

- `pipeline/hah/zones/fi.py`
- `pipeline/hah/regions/fi.py`
- `pipeline/tests/test_fi.py` (11 tests; the whole pipeline suite passes with them)

Built into `pipeline/out/fi/`: `zones.pmtiles` (10.2 MB), `zones-meta.json`, `transit/` (6.7 MB),
`transit-meta.json`. Cache: `hah-data-cache/fi/pno_tilasto_2026.geojson` (24 MB),
`hah-data-cache/transit/fi/fintraffic.zip` (516 MB).

## 1. What was built, and the numbers

### Zones: our own economic-hardship index from Paavo 2026

- Source: one WFS request to Statistics Finland (`pno_tilasto_2026`, GeoJSON, `srsName=EPSG:4326`,
  lon/lat order confirmed). It carries the polygons (cut at the coastline) and the figures, so no
  GDAL and no second file. The build takes 9 seconds.
- **2,817 zones written of 3,018 published areas** (99.9% of the population: 5,551,305 of
  5,557,765). The 201 left out: 17 with nobody living in them, 74 with every figure suppressed,
  and the rest with fewer than four of the five measures (fewer than 30 households or 30 people in
  the labour force). The largest area without an index has 65 inhabitants.
- Five measures, equal weights (`index.combine`, `at_least=4`), ranked among Finland's postcode
  areas, 10 = least hardship:
  median income of adults (`hr_mtu`), households in the lowest income class
  (`tr_pi_tul / tr_kuty`), unemployment rate (`pt_tyott / (pt_tyoll + pt_tyott)`), adults with
  basic education only (`ko_perus / ko_ika18y`), adults without a degree
  (`1 - (ko_al_kork + ko_yl_kork) / ko_ika18y`).
- Indicators: `overall` "Economic hardship" (chip "Hardship", the hardship level words from
  `acs.py`), `income` (median income), `education` (basic only), `employment` (unemployment).
  Featured: overall, income, education. Areas per indicator: overall 2,817, income 2,927,
  education 2,927, employment 2,714 (only areas with an overall figure are in the layer).
- Spot checks:

  | Area | People | Overall | Income | Education | Employment |
  |---|---|---|---|---|---|
  | 02700 Kauniainen | 10,100 | 10 | 10 | 10 | 8 |
  | 02160 Westend (Espoo) | 3,320 | 10 | 10 | 10 | 9 |
  | 00140 Kaivopuisto - Ullanlinna | 7,721 | 10 | 10 | 10 | 8 |
  | 00530 Kallio | 17,951 | 9 | 8 | 9 | 4 |
  | 22100 Mariehamn | 11,891 | 8 | 9 | 4 | 8 |
  | 99980 Utsjoki | 639 | 5 | 5 | 3 | 8 |
  | 00770 Jakomäki | 7,367 | 1 | 4 | 1 | 1 |
  | 00940 Kontula - Vesala - Kivikko | 26,432 | 1 | 3 | 1 | 1 |
  | 20610 Varissuo (Turku) | 13,848 | 1 | 2 | 1 | 1 |
  | 33720 Hervanta (Tampere) | 29,518 | 1 | 1 | 4 | 2 |

  The known well-off and hard-up districts come out at opposite ends.

### Transit: Fintraffic's national feed, alone

- Service date **2026-12-15**. One feed, none skipped.
- **262,154 connections** in the morning window: bus 249,383, tram 8,439, metro 1,940,
  rail 1,715, ferry 677, coach 0. 52,501 stops, 10,706 trips. Modes offered: bus, train, transit.
- Rail checked against Digitraffic's own passenger feed for the same day and window: 213 trains
  there, 208 in the national feed. (Digitraffic's file shows 3,475 connections because three
  quarters of its stop times are points a train passes without stopping; the national feed has
  only the real stops.) So 1,715 is right: HSL's commuter trains and VR's long-distance ones.
- Double counting, the research's open question: checked on the service date. Of 59,351 trips
  running that day, 85 are exact repeats of another (same stops, same times), almost all inside
  one small operator's own data. HSL, Föli, Nysse and VR each appear once. No problem.
- No coach category: OnniBus, Matkahuolto's operators and FlixBus are filed as ordinary buses
  (route type 3) in the feed, so they ride as "bus". Marking the whole feed `coach=True` would be
  wrong (it is mostly city buses).
- FlixBus's own Finnish feed (`gtfs_generic_fi.zip`) answers 403: there is none.
- The step unpacks 2.6 GB of stop times into the temp folder while it reads; it took 9 seconds.

### Not built here (the lead runs them): roads, geocode, walkability, basemap.

## 2. Decisions for the owner to check

Made by the lead (recorded in both modules' docstrings):

1. Own index from Paavo postcode areas, since Finland has no deprivation index and the grid is paid.
2. Nothing about age, sex, household type, language or origin is read. A test watches which
   columns the reader touches: only the code, the name and the ten columns of the five measures.
3. `home_links` empty, `portals=[]`, `listings=None`; addresses from OpenStreetMap only.

Made here:

4. **Which five measures.** I took household low income (`tr_pi_tul`, by income per consumption
   unit) over the personal one (`hr_pi_tul`), because the personal one counts students and
   partners without earnings as poor. I added "no degree" as a second education measure, as the
   US index has. Weights are then income 2, education 2, employment 1.
5. **Education leans against older populations** (older people studied for fewer years). It is
   not an age measure, but it is correlated. Kept; say if you want only one education measure.
6. **Student districts rank low** (Hervanta 1, Oulu's Linnanmaa 2): low incomes.
   Paavo has a student count, left out as the lead said, so nothing corrects for it.
7. **Ranking is by area, not by people.** Most areas are small rural ones, so cities sit high:
   41 of Helsinki's 83 scored areas are in the top tenth, and only 3 in the bottom two. "Top
   10%" therefore covers far more than 10% of people. A population-weighted ranking would spread
   the cities out; it is a one-line change in `ranked()` if wanted. Not done: the brief said rank
   among areas.
8. **A rate needs 30 people or households under it** (`MIN_BASE`, Paavo's own threshold for
   publishing), so tiny areas don't get an extreme figure from a handful of people.
9. **Admin levels are (2, 4, 8), not (4, 8), and home is "Suomi / Finland", not "Suomi".**
   `AdminAreas` marks a place "away" unless `home` names an area at one of the levels read, and
   the country is at level 2 (relation 54224, `name=Suomi / Finland`, checked on the OSM API).
   Level 3 would not do: it splits the mainland from Åland. **The same thing looks wrong in
   `no.py` (levels (4, 7), home "Norge") and `au.py` (levels (4, 6), home "Australia")**: every
   place there would be marked away. Worth a look by whoever owns those.
10. **The ring includes Åland.** `make_country_area.py FIN` leaves it out (Natural Earth has Åland
    as its own country, `ALD`), so I ran the script's own code on FIN and ALD joined
    (`/private/tmp/claude-502/s/556922081355/scratchpad/fi-impl/area_fi.py`). 46 corners, bounds
    [18.93, 59.42, 32.23, 70.46]. Mariehamn and Eckerö are inside; Stockholm, Tallinn, Umeå,
    St Petersburg and Tromsø are outside (tested).
11. **Only the national feed, no Mobility Database feeds.** The catalogue's 20 Finnish feeds are
    the big operators' own (HSL, Föli, Nysse, the Waltti cities), which the national one already holds, so
    adding them would count those buses twice. I did not match the two lists feed by feed.
12. `basemap_max_zoom=12` and `profile="no"` as told. Zone names are the Finnish ones (`nimi`);
    the Swedish (`namn`) is not carried.

## 3. Snippets for the lead session

### `pipeline/hah/known_places.json`

```json
"fi": [
 {"index": "names", "name": "Helsinki", "kind": "city"},
 {"index": "names", "name": "Tampere", "kind": "city"},
 {"index": "names", "name": "Aalto-yliopisto", "kind": "university"},
 {"index": "pc", "code": "00100"},
 {"index": "find", "name": "Ateneum"},
 {"index": "addr", "name": "Mannerheimintie", "town": "Helsinki"}
]
```

"Aalto-yliopisto" and "Ateneum" are how I expect OpenStreetMap to name them; not checked against
the extract (it was not downloaded yet). Check with `scripts/find.ts fi` after the geocode build.

### `app/src/config.ts` REGIONS

```ts
  fi: { path: "/fi", blurb: "The mainland and Åland" },
```

### `app/src/examples.ts`

```ts
  fi: {
    caption: "Within a 20 minute bike ride of Aalto University, in the lower half for hardship",
    image: aalto,
    search: {
      targets: [newTarget({ id: "example", label: "Aalto University", at: [24.8283, 60.1861], modes: { cycle: 20 } })],
      combine: "all",
      filters: { deprivation: { overall: 6 }, walkability: 0 },
      area: null,
      prefs: { ...DEFAULT_PREFS },
    },
  },
```

(needs a picture, `./assets/example-fi.jpg`). An alternative that avoids a student district:
Helsinki Central Station, `[24.9414, 60.1719]` (from memory, check).

### `make_overview_map.py` COUNTRY_REGIONS

```python
    "fi": ("FIN", (19.0, 59.5, 32.0, 70.2)),
```

Åland is `ALD` in Natural Earth, so it will be missing from this outline unless the script
learns to join two codes.

### `make_search_corpus.py` COUNTRIES

```python
    "fi": lambda: country_cases("fi", "FI", bbox=[18.93, 59.42, 32.23, 70.46]),
```

Postcodes are shown as built ("00100"), no spacing. GeoNames' `FI` places leave Åland out (it is
`AX` there).

### `app/src/search.data.test.ts`

```ts
  fi: [
    { q: "Helsinki", expect: { label: "Helsinki", kind: "city" }, near: [24.94, 60.17], km: 5 },
    { q: "Tampere", expect: { label: "Tampere" }, near: [23.78, 61.49], km: 5 },
    { q: "00100", expect: { label: "00100", kind: "postcode" }, near: [24.929, 60.172], km: 2 },
    { q: "Mannerheimintie 30, Helsinki", expect: (r) => /Mannerheimintie/.test(r.label), near: [24.933, 60.1726], km: 0.5 },
    { q: "Otakaari 1, 02150 Espoo", expect: (r) => /Otakaari/.test(r.label), near: [24.8283, 60.1861], km: 0.5 },
    { q: "Mariehamn", expect: (r) => /Mariehamn|Maarianhamina/.test(r.label), near: [19.94, 60.1], km: 4 },
  ],
```

Coordinates are from the research (Ryhti points) and the built postcode point for 00100.

### Language (`fi` in `app/src/geocode.ts`)

Present: katu, tie, kuja, polku, vayla, kaari, rinne, tori, aukio, gatan, vagen, gata, vag, granden.
Missing, by how common the research found them: Finnish **raitti, ranta, kaarre, kierto, portti,
puistikko**; Swedish **grand** (without -en), **stigen, backen, brinken, bagen, svangen, stranden,
esplanaden, allen**. Left out on purpose: -mäki, -saari, -niemi, -järvi, -lahti, -kylä (towns end in
them too). Not handled at all: a bilingual municipality's second name for the same street
("Ulvilantie 2" = "Ulfsbyvägen 2") unless OpenStreetMap carries both.

### Roads profile for Finland (none yet; Norway's stands in)

General limits: **50 km/h in built-up areas, 80 km/h outside**, living street 20. Motorways are
signed: 120 in summer, 100 in winter (the research had this from general knowledge, unverified).
Implied tags to map: `FI:urban` 50, `FI:rural` 80, `FI:zoneNN` NN, `FI:living_street` 20. Norway's
profile has 110 on motorways and 15 on living streets, so it is slightly slow on Finnish motorways
in summer.

### DATA-SOURCES.md

```markdown
### Finland (`fi`)

**Neighbourhood measure: Paavo postal code area statistics 2026 (Statistics Finland). Adopted.**
`https://geo.stat.fi/geoserver/postialue/wfs` layer `postialue:pno_tilasto_2026` (GeoJSON,
`srsName=EPSG:4326`; 24 MB; no key). CC BY 4.0 (Statistics Finland's terms of use). 3,018
postcode areas with polygons cut at the coastline and 104 figures (31 Dec 2024); `-1` =
suppressed. Finland publishes no deprivation index, so homearea.info makes its own from five
figures (median income, low-income households, unemployment, basic education only, no degree);
nothing about age, sex, household type, language or origin is read. 2,817 areas have an index
(99.9% of people). Coarse in the cities: 58% of people live in areas of more than 5,000, a
Helsinki area has about 7,600. Next edition January 2027.

**Grid database (Ruututietokanta, 250 m / 1 km). Rejected:** paid, behind a login, and its
licence forbids passing data on. The open population grid has only population, sex and age.

**Postcodes: the same Paavo polygons. Adopted.** One point inside each of the 3,018 areas.
GeoNames `FI.zip` (3,576 codes, CC BY 4.0) has about 590 PO-box and company codes more but not
Åland (`AX.zip`); not used. Posti's weekly files have no coordinates.

**Addresses: Ryhti building addresses (Syke), CC BY 4.0. Not yet adopted (needs a converter).**
`https://paikkatiedot.ymparisto.fi/geoserver/ryhti_building/wfs`, layer
`ryhti_building:open_address`: 3,877,163 points with Finnish and Swedish street names, postcode
and post town; a paged WFS (about 39 pages of 100,000, about 1 GB of CSV, about 40 minutes), no
bulk file. Until then addresses come from OpenStreetMap. DVV's old file ended on 14.3.2025 (a
frozen copy of 3,931,654 rows is at nic.funet.fi: a possible held-out answer key). The National
Land Survey's services need a key: rejected.

**Timetables: Fintraffic's national GTFS dump. Adopted, alone.**
`https://mobility.mobility-database.fintraffic.fi/static/finland_gtfs.zip` (516 MB, daily, no
key, CC BY 4.0): 246 agencies from 184 source feeds (VR, HSL, Föli, Nysse, the Waltti cities,
coaches, ferries). Built 2026-12-08 for Tuesday 2026-12-15: 262,154 connections (bus 249,383,
tram 8,439, metro 1,940, rail 1,715, ferry 677). Checked: 85 of 59,351 trips that day repeat
another (no double counting between source feeds); rail trains in the window 208 against 213 in
Digitraffic's own feed. Coaches are filed as buses. Not used: the operators' own feeds and the
Mobility Database's 20 Finnish entries (all inside the dump), Digitraffic's rail feed (same
trains; needs `Accept-Encoding: gzip`), Matkahuolto's national file (403), Digitransit's routing
data (keyed), FlixBus's own Finnish feed (403: none).

**OSM: Geofabrik `europe/finland`** (744 MiB, includes Åland). Admin levels: 2 country
("Suomi / Finland"), 4 regions, 8 municipalities.
```

Homes ladder row:

```markdown
| Finland (`fi`) | 1 API: none open (Oikotie's is for estate agents' own listings). 2 On demand: Oikotie's search (`/api/search` with the page's three tokens; coordinates on every card; by municipality or postcode, no box) and Vuokraovi's server-rendered pages (coordinates in `__NEXT_DATA__`) both answered plain requests on 2026-12-08: adapter not written yet. 3 Polygon links: none found (not looked at in a browser). 4 Rough links: none usable: Oikotie, Etuovi and Vuokraovi take a municipality slug or their own location id, not a point or a box, and `roughLink` has no such placeholder. | Not shippable yet: needs the listings adapter, or a municipality placeholder for links. |
```

### DATA.md

```markdown
## Finland (`fi`)

The mainland and Åland; a ring of the country plus 25 km (bounds 18.93, 59.42, 32.23, 70.46).

| Part | Source | Count | Size |
|---|---|---|---|
| Zones | Statistics Finland, Paavo 2026 (CC BY 4.0): homearea.info's economic-hardship index, with income, education and employment | 2,817 of 3,018 postcode areas | `zones.pmtiles` 10.2 MB |
| Postcodes | the same polygons: a point inside each | 3,018 | (geocode step) |
| Timetables | Fintraffic national GTFS (CC BY 4.0), Tuesday 2026-12-15 | 262,154 connections, 52,501 stops, 10,706 trips | `transit/` 6.7 MB |
| Roads, places, walkability, basemap | Geofabrik Finland extract | not built yet | |
| Addresses | OpenStreetMap only (Syke's Ryhti register needs a converter) | | |
| Homes | none yet | | |
```

## 4. What didn't work, and what is left

- **Addresses.** Ryhti is a paged WFS in EPSG:3067 with no bulk file, so `address_points` is left
  out. A reader would need: a paged fetch into one cache file (39 requests of
  `count=100000&startIndex=…&sortBy=address_key&outputFormat=csv&srsName=EPSG:4326`, about 1 GB,
  about 40 minutes); the point parsed from the WKT column `location_geometry_data`; one row per
  distinct address (the register has one point per building, so addresses repeat); the Swedish
  street and post-town names (`address_swe`, `postal_office_swe`) written as second entries at the
  same point; the house number built from `number_part_of_address_number` and
  `subdivision_letter_of_address_number` (8% have no number); and a table of municipality names,
  since the register has only `municipality_number` (needed to choose the two hold-outs by `municipality_number`: a mid-sized town and a rural municipality). The output would be one
  delimited file the `csv` schema reads. Postcodes could then also come from it, which would add
  the delivery postcodes Paavo lacks.
- **Homes.** No verified template takes a point or a box (research rungs 3 and 4), so I made no
  portal requests and left `home_links` empty. **Finland cannot ship until the listings adapter
  exists** (repo rule: no region without homes), or `roughLink` learns a municipality placeholder
  for `https://www.vuokraovi.com/vuokra-asunnot/<slug>` and `https://www.etuovi.com/myytavat-asunnot/<slug>`.
- **Postcodes** are Paavo's 3,018 only: PO-box and company codes ("00102 Eduskunta") won't be found.
- Not checked: the names in the known-places and search snippets against the real extract (it
  was not downloaded when I finished); `ruff` is not installed in the pipeline environment, so
  the new files were not linted.
