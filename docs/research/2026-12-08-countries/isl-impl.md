# Iceland (`isl`): implementation report, 2026-12-08

Region id is **`isl`** (not `is`: a Python keyword). Worktree:
`the repo`.

Files created (nothing else touched, no git commands that change anything):

- `pipeline/hah/zones/isl.py`
- `pipeline/hah/regions/isl.py`
- `pipeline/scripts/make_isl_addresses_csv.py`
- `pipeline/tests/test_isl.py`

Cache written: `hah-data-cache/isl/` (3 PX tables, boundaries, register 38 MB, postcode towns,
the converted `stadfangaskra.csv` 12 MB), `hah-data-cache/osm/iceland-latest.osm.pbf` (65 MB,
data to 2026-12-07T21:21Z), `hah-data-cache/transit/isl/straeto.zip` (21 MB).
Built: `pipeline/out/isl/zones.pmtiles` (2.3 MB), `zones-meta.json`, `transit/` (340 kB),
`transit-meta.json`. Roads, geocode, walkability and basemap were not run (lead's job).

Checks run: `uv run pytest -q tests/test_isl.py tests/test_country.py` → 26 passed.
`hah build isl --only zones` (4 s) and `--only transit` (9 s) both ran clean. Not run: the rest
of the test suite, and a linter (`ruff` is not installed in the pipeline's environment).

---

## 1. What was built, and the numbers

### Zones

- **205 of 205** smásvæði written (published total 205; `IS` and `s9999`, the unplaced, are left
  out). All 205 table codes join the WFS layer's `smsv`. The polygons add up to 102,623 km²
  (Iceland's land is about 103,000), so they are cut at the coast.
- Indicators: `overall` "Economic hardship" (featured, hardship levels), `income` "Household
  income" (featured, income levels), `education` (featured), `employment` (not featured).
  Each tenth has 20 or 21 areas.
- Sources: three PC-Axis files from `px.hagstofa.is` (CEN1604 56 kB, CEN1402 113 kB, CEN1304
  134 kB; the file route, one GET each, no refusals) and one WFS GET (5.5 MB GeoJSON, already
  longitude-first WGS84, read with `json`: no ogr2ogr needed).
- Measures across the 205 areas (min / median / max): mean equivalised monthly income
  490,631 / 686,043 / 1,205,000 ISK; share of households in the national lowest fifth
  0.082 / 0.187 / 0.424; registered unemployment 16-74 0.010 / 0.062 / 0.433; basic education
  only, 25+ 0.078 / 0.287 / 0.514; degree, 25+ 0.132 / 0.343 / 0.655.
- Correlation of each domain score with the overall: income 0.87, employment 0.73, education
  0.71. Income with education 0.48, income with employment 0.52.
- **Spot checks** (overall / income / education / employment):
  - Reykjanesbær: Njarðvíkur, Ásbrú og Hafnir `s3002` (the old base, Ásbrú): 1 / 1 / 2 / 1
    (43% unemployed, 42% of households in the lowest fifth). The lowest in the country.
  - Reykjavík: Efra og neðra Breiðholt `s0803`: 1 / 1 / 2 / 2.
  - Garðabær `s1811`: 10 / 10 / 10 / 8; Seltjarnarnes `s2302`: 10 / 10 / 10 / 8 (the highest).
  - Reykjavík: Miðborg `s0303` (the city centre): 1 / 1 / 5 / 1: educated, but low incomes and
    22% unemployed in January 2021 (hotels and restaurants).

### Transit

- Service date **2026-12-15** (a Tuesday). One feed, `straeto`: **12,087 connections, all bus**
  (coach, rail, metro, tram, ferry: 0), 1,213 stops, 525 trips in the morning window; timezone
  Atlantic/Reykjavik, shift 0. Modes: bus, transit.
- Checked against the feed by hand: 2,659 trips run that day, 554 of them start between 05:00
  and 08:59, which fits 525 in the window.
- Feeds skipped: none. Not in any feed (so absent): Ísafjörður's and Vestmannaeyjar's town buses,
  the ferries (Herjólfur, Baldur, Hrísey, Grímsey), airport coaches, domestic flights. No rail
  exists. FlixBus doesn't run in Iceland (not probed).

### Addresses (converter run, geocode not built)

- `make_isl_addresses_csv.py`: 140,094 register rows → 113,003 numbered addresses →
  **194,395 rows** (112,972 nominative + 81,423 dative; the two forms differ on 72% of numbered
  addresses). 24,278 rows dropped for having no house number (farms, summer houses, plots:
  names, not numbers), 2,813 repeats of a number already written (other entrances). 20 rows have
  no postcode and so no town. 176 postcodes; 175 have a town in Byggðastofnun's table.
- Held out: Akranes (`SVFNR` 3000; 2,285 addresses, 3,472 rows) and Dalabyggð (3811;
  312 addresses, 509 rows).

### Homes link, re-verified with one request

`https://myigloo.is/listings?sw_lat=65.66&sw_lng=-18.15&ne_lat=65.70&ne_lng=-18.05` (Akureyri):
200; the page's payload carried count 13, and all 13 locations inside the box (65.663 to 65.692,
-18.150 to -18.090), first item "Smárahlíð 8". Template set in `home_links` with
`{south} {west} {north} {east}`, `shape: "box"`.

### OSM, checked in the extract

Level 2: one relation, `name=Ísland`. Level 5: 8 regions. Level 6: 61 municipalities. Level 8:
1 (Álftanes, a leftover). Level 9: 16. Level 10: 117. So `admin_levels=(2, 5, 6)`,
`show_level=6`, `home="Ísland"`.

---

## 2. Decisions for the owner to check

Lead's decisions, recorded in the docstrings: own index from the 2021 census (income,
unemployment, education; equal weights; 10 = least hardship); the box; profile `no` standing in;
`language=None`; the register through a converter with both case forms; Akranes and Dalabyggð
held out; Strætó's feed alone; Igloo's box link for renting and the apology for buying.

Mine:

1. **Tenure left out** (the lead left it to judgement). Three in four households own; renting
   marks the centre, students and the newly arrived more than hardship, and counting tenants
   against an area would steer people looking to rent away from where the rentals are.
2. **How the three domains are made.** Income = mean equivalised income (up) and the share of
   households in the national lowest fifth (down). Education = basic education only (down) and
   degree (up), people 25+, "unknown" (73 people nationally) out of the denominator. Employment =
   registered unemployment, unemployed / (employed + unemployed), ages 16-74. The overall score
   is the mean of the three standardised domain scores, so each domain weighs a third and the
   overall is exactly the three filters shown. An area needs all three for an overall figure
   (all 205 have them).
3. **The age band and "both sexes" rows are read as denominators only.** `Px.series` refuses any
   request that leaves a dimension open, so a split by sex or age can't be summed or read by
   accident; a test changes every split cell and shows the ranks don't move.
4. **Left out as protected or proxies:** age and sex (CEN1104 and the splits), immigrants and
   background (CEN1204, CEN1410), family and household type (CEN1501, CEN1502, CEN1510,
   CEN1515); households with no adult in work (CEN1612: counts people on disability pension);
   cars (CEN1616). Overcrowding (CEN1707) is not used: it would be a `housing` indicator, and it
   follows household size.
5. **The pandemic shows in the result, and it is not small.** The census date is 1 January 2021.
   Unemployment runs from 1% to 43%, and the top of that range is tourism: Suðurnes, central
   Reykjavík, and `s2502` Skaftafells- og Rangárvallasýslur (Vík and the south coast), which
   lands in the bottom tenth overall mostly on 26% unemployment. Those places are likely ranked
   lower than they would be today. The employment help text says so; `employment` is not
   featured. Options if this bothers you: drop employment from the overall, or halve its weight.
   I kept the lead's three-domain recipe.
6. **Only 205 areas.** Outside the capital region a town or a whole district is one zone
   (Akureyri has several, Selfoss a few, the Westfjords a handful). The coverage note says so.
7. **Area names are Statistics Iceland's Icelandic labels as published**, with the serial:
   "Reykjavík: Vesturbær norður - 0101". Not tidied.
8. **`show_level=6`** shows the municipality after a place, whose name is often not the town's
   ("Sveitarfélagið Árborg" for Selfoss, "Akureyrarbær", "Reykjavíkurborg"). The alternative,
   level 5, shows the region ("Suðurland"). Register addresses carry the postal town.
9. **Unnumbered places are not in the address index** (24,278 farms, summer houses and plots
   with a name and no number): the `csv` reader needs a number. They are found only if
   OpenStreetMap has them as places.
10. **Town names from Byggðastofnun** with the notes cut off ("Akureyri, dreifbýli" → "Akureyri").
    It calls 815 and 816 "Ölfus" where people say Þorlákshöfn, and 230/260/262 "Reykjanesbær"
    where many say Keflavík or Njarðvík.
11. **Default view** `center [-19.0, 64.95], zoom 6` (the whole island). Two thirds of people
    live round Reykjavík, so a capital-centred view is the alternative.

---

## 3. Snippets for the lead session

### What an `is` entry in `LANGUAGES` needs (`app/src/geocode.ts`)

- The number follows the street ("Laugavegur 12", letter attached "Bragagata 34B"); the postcode
  goes before the town ("101 Reykjavík").
- Street endings, counted in the register's nominative column (rows): -gata 10,393; -braut
  9,793; -vegur 9,278; -stígur 2,129; -stræti 1,398; -tröð 847; -sund 746; -torg 106. Those eight
  are safe. Not safe (towns and farms share them): -holt, -tún, -hlíð, -ás, -land, -staðir,
  -gerði, -vellir, -nes, -bær, -vík.
- The regex is tested on folded text, and people type the dative as often as the nominative, so
  it needs both forms:

```ts
  // Icelandic: one word, the number after; the nominative and the dative an address is written in
  is: { numberAfter: true, streetEnd: /(?:gata|gotu|vegur|vegi|braut|stigur|stig|straeti|trod|sund|sundi|torg|torgi)$/ },
```

- Folding is already there: `FOLDED` maps ð → d, þ → th, æ → ae, and NFKD takes ö → o and the
  accents (check `FOLD` in `pipeline/hah/geocode.py` has the same three).
- **Nominative or dative.** The register has both: `HEITI_NF` "Laugavegur", `HEITI_TGF`
  "Laugavegi". Signs, maps and OpenStreetMap use the nominative; envelopes and most listings use
  the dative ("Laugavegi 26, 101 Reykjavík"). People type either, so **both are indexed as two
  rows** for one point (done in the converter). Streets that are only in OpenStreetMap have the
  nominative alone; the regular patterns would cover most (-gata → -götu, -vegur → -vegi,
  -stígur → -stíg, -tún → -túni, -holt → -holti), not done.
- Then: `language="is"` in `regions/isl.py`; add `"is"` to the `after` set in
  `make_search_corpus.py` `held_out_addresses` (without it the corpus writes "5 Kirkjubraut");
  and to the language list in `country.py`'s comment.

### `pipeline/hah/known_places.json`

```json
 "isl": [
  {"index": "names", "name": "Reykjavík", "kind": "city"},
  {"index": "names", "name": "Akureyri", "kind": "city"},
  {"index": "names", "name": "Háskóli Íslands", "kind": "university"},
  {"index": "pc", "code": "101"},
  {"index": "pc", "code": "640"},
  {"index": "find", "name": "Hallgrímskirkja"},
  {"index": "addr", "name": "Laugavegur", "town": "Reykjavík"}
 ]
```

(Not checked against a built index: geocode wasn't run. Akureyri may be tagged `town` in OSM.)

### `app/src/config.ts` REGIONS

```ts
  isl: { path: "/is", blurb: "The whole island, with Vestmannaeyjar and Grímsey" },
```

(`path: "/isl"` if the path must equal the id.)

### `app/src/examples.ts`

```ts
  isl: {
    caption: "Within a 20 minute cycle of the University of Iceland, in the lower half for hardship",
    image: reykjavik,
    search: {
      targets: [newTarget({ id: "example", label: "Háskóli Íslands", at: [-21.9493, 64.1405], modes: { cycle: 20 } })],
      combine: "all",
      filters: { deprivation: { overall: 6 }, walkability: 0 },
      area: null,
      prefs: { ...DEFAULT_PREFS },
    },
  },
```

### `make_overview_map.py` COUNTRY_REGIONS

```python
    "isl": ("ISL", (-24.7, 63.2, -13.3, 66.7)),
```

### `make_search_corpus.py` COUNTRIES

```python
    "isl": lambda: country_cases("isl", "IS", bbox=[-24.7, 63.2, -13.3, 66.7]),
```

Postcodes are shown as they are ("101": no `show`).

### `app/src/search.data.test.ts`

Coordinates are from the register. Labels are what I expect, not tested against a build.

```ts
  isl: [
    { q: "Reykjavík", expect: { label: "Reykjavík" }, near: [-21.9355, 64.1457], km: 5 },
    // typed without the Icelandic keyboard
    { q: "Hafnarfjordur", expect: { label: "Hafnarfjörður" }, near: [-21.95, 64.07], km: 5 },
    { q: "640", expect: { label: "640", kind: "postcode" }, near: [-17.3397, 66.0424], km: 3 },
    // the street as on the sign, and as an address is written (the dative); the number after
    { q: "Laugavegur 26, 101 Reykjavík", expect: { label: "Laugavegur 26", kind: "address" }, near: [-21.92825, 64.14538], km: 0.3 },
    { q: "Laugavegi 26, Reykjavík", expect: { label: "Laugavegi 26", kind: "address" }, near: [-21.92825, 64.14538], km: 0.3 },
    { q: "Austurvegur 13, 800 Selfoss", expect: { label: "Austurvegur 13", kind: "address" }, near: [-20.99832, 63.93746], km: 0.3 },
    { q: "Háskóli Íslands", expect: (r) => /Háskóli Íslands/.test(r.label), near: [-21.9493, 64.1405], km: 2 },
  ],
```

The address cases need the `is` language entry (number after the street). Hafnarfjörður's point
is approximate (not from the register).

### DATA-SOURCES.md

**Iceland (`isl`)**

The island with Vestmannaeyjar and Grímsey, box `[-24.7, 63.2, -13.3, 66.7]`
(`pipeline/hah/regions/isl.py`). The id is `isl` because `is` is a Python keyword.

**Statistics Iceland, Census 2021 by smásvæði: adopted, as our own index.** Hagstofa Íslands'
register-based census of 1 January 2021 for 205 small areas (821 to 3,166 people). Three PC-Axis
files, one GET each, keyless:
`https://px.hagstofa.is/pxen/Resources/PX/Databases/Ibuar/manntal/2021/<folder>/<TABLE>.px`
(`6_tekjurheimila/CEN1604` income, `4_vinnumarkadur/CEN1402` activity, `3_menntun/CEN1304`
attainment; ISO-8859-15). The PX-Web API answered 429 for ten minutes during research; the file
route never refused. Licence, from `https://statice.is/publications/open-data-access`: CC BY 4.0,
and "If statistics from Statistics Iceland are altered in any way, the institution should not be
credited as the source for the changes made to the data". Index (`zones/isl.py`): income (mean
equivalised income; share of households in the national lowest fifth), employment (registered
unemployment, 16-74), education (basic only; degree; 25+), each standardised, the three averaged
with equal weights, ranked into tenths, 10 the least hardship. 205 of 205 areas. Not read: age,
sex, immigrants and background, family and household type; tenure (a marker of the centre and
of students, not hardship); households with no adult in work (counts disability pensions); cars.
Limits: January 2021 was mid-pandemic, so unemployment is high where tourism is (Suðurnes 43% in
one area, central Reykjavík, the south coast); 205 areas is few outside the capital. No health
or crime figures exist below the eight regions.

**Smásvæði 2021 boundaries: adopted.** Statistics Iceland on the national geoserver, one WFS GET
(5.5 MB GeoJSON, WGS84 on request):
`https://gis.is/geoserver/Hagstofan/wfs?service=WFS&version=1.1.0&request=GetFeature&typeName=Hagstofan:smasvaedi_2021&outputFormat=application/json&srsName=EPSG:4326`.
Catalogue record `26cf063e-51b3-459e-afd2-934b55250d48`: "No conditions apply to access and
use". Join key `smsv`, 205 of 205. Cut at the coast (102,623 km² in all).

**Staðfangaskrá (HMS): adopted for addresses and postcodes.** The national address register,
whole, as one CSV from HMS's geoserver (38 MB, 140,094 points, updated daily):
`https://gis.fasteignaskra.is/geoserver/wfs?service=WFS&version=2.0.0&request=GetFeature&typeNames=public:Stadfangaskra&outputFormat=csv`.
Licence, from the catalogue record (`A879D973-CA98-49D7-AA50-7BC35047E461`): the Icelandic
government's open licence, modelled on the UK OGL v3; credit "Byggir á upplýsingum frá HMS".
Coordinates in degrees (`E_HNIT_WGS84`, `N_HNIT_WGS84`). `scripts/make_isl_addresses_csv.py`
writes each numbered address in both forms of its street, nominative (`HEITI_NF`) and dative
(`HEITI_TGF`): 113,003 addresses, 194,395 rows. 24,278 unnumbered places are left out. Held out:
Akranes (3000) and Dalabyggð (3811). 176 three-digit postcodes, each at the middle of its
addresses. The old `skra.is` and `fasteignaskra.is` CSV links are dead.

**Byggðastofnun postcode table: adopted, for the town of each postcode.** WFS layer
`byggdastofnun:postnumer` as CSV with `propertyName=postnumer,stadur,flokkun_postnumera` (10 kB,
201 rows, 176 codes). Licence from its catalogue record: free to copy, reuse and publish; credit
"Byggt á gögnum frá Byggðastofnun". Its polygons (5.8 MB) are not used yet: they would turn a
drawn area into a postcode list for the for-sale portal.

**GeoNames IS: rejected for postcode points** (195 rows but 82 distinct points; 26 codes share
one Reykjavík point). Still the corpus's source of place names.

**Strætó GTFS: adopted.** `https://opendata.straeto.is/data/gtfs/gtfs.zip` (21 MB, keyless).
Licence read on `https://www.straeto.is/en/open-data`: modelled on the UK OGL; free, perpetual,
commercial use; credit the source. Capital buses, the country routes, Akureyri's and
Reykjanesbær's town buses. 2026-12-15: 12,087 connections, all bus, 1,213 stops. Not in any
feed: Ísafjörður and Vestmannaeyjar town buses, ferries, airport coaches.

**Roads.** Geofabrik `europe/iceland` (65 MB). No profile yet: `no` stands in. General limits
(Umferðarlög 77/2019): 50 built-up, 90 paved rural, 80 gravel; no motorways. A profile also
needs something low for `highway=track` and the highland F-roads (closed in winter).

Homes ladder row:

| isl | none found: HMS publishes sales and leases, not homes on the market | not built: Igloo's own search JSON (`rent-api.myigloo.is/api/listings/` with `sw_lat`, `sw_lng`, `ne_lat`, `ne_lng`; keyless; returns count, items with price, size, rooms, address, coordinates and photos, and every match's point with `include_locations=true`) answers plain requests (a later job, renting only). To buy: fasteignir.visir.is answers by postcode list only, with no coordinates in results; mbl.is: Cloudflare challenge | none: no Icelandic portal takes a polygon | **what buying ships with** (no link takes a box or a point). Renting has a rough link: **Igloo** by box (`myigloo.is/listings?sw_lat=…`; the Akureyri box returned 13 homes, all inside; 2026-12-08) |

### DATA.md

**Iceland (`isl`)**

The island with Vestmannaeyjar and Grímsey (box `[-24.7, 63.2, -13.3, 66.7]`;
`pipeline/hah/regions/isl.py`). Kilometres. The id is `isl`: `is` is a Python keyword.

- **Zones:** 205 of Statistics Iceland's 205 smásvæði (about 1,700 people each), boundaries from
  its WFS layer (CC BY 4.0). Four indicators from the 2021 census (CC BY 4.0): `overall`
  "Economic hardship" (homearea.info's own index: income, unemployment and education, equal
  weights), `income`, `education` (all three featured) and `employment`. Ranked among Iceland's
  small areas, 10 the least hardship. Each area carries Statistics Iceland's name for it. The
  census is of 1 January 2021: unemployment is high where tourism is.
- **Roads, places, walkability:** Geofabrik `europe/iceland` (65 MB), speed profile `no`
  (standing in; untuned). Admin levels 2, 5 and 6: the municipality is shown after a place name.
- **Addresses:** HMS's Staðfangaskrá (government open licence), through
  `scripts/make_isl_addresses_csv.py`: 113,003 numbered addresses as 194,395 rows, one for each
  form of the street's name ("Laugavegur 26" and "Laugavegi 26"), with the postal town from
  Byggðastofnun. Akranes (3000) and Dalabyggð (3811) are held out for the search answer key.
- **Postcodes:** 176 three-digit codes, written before the town ("101 Reykjavík"), each at the
  middle of its addresses in the register.
- **Timetables:** Strætó's feed, service date 2026-12-15: 12,087 connections, all bus, 1,213
  stops. No rail exists; ferries and some town buses are in no feed.
- **Homes:** a rough link to Igloo (rentals, by box). Nothing for buying yet.

Outputs so far (`pipeline/out/isl`, 2026-12-08): `zones.pmtiles` 2.3 MB, `zones-meta.json` 6 kB,
`transit/` 340 kB. Roads, geocode, walkability and basemap not yet built.

---

## 4. What didn't work, and what isn't verified

- Nothing failed. The first test run had one failure of my own (a wrong import name in the
  test), fixed.
- Not verified: the known-places entries, the example and the five searches (no geocode build);
  the `is` regex (written from the register's counts, not run in the app); the corpus with
  `language=None` will write held-out addresses number-first until the `is` entry exists.
- The address converter must be run before the geocode step on another machine
  (`uv run python scripts/make_isl_addresses_csv.py`); on this Mac the file is already in the
  cache. `postcodes()` raises `ManualDownloadRequired` with that command if it is missing.
- Igloo's and visir's terms of use were not read (as in the research).
- A scratch folder of mine was deleted; the research folder is untouched.
