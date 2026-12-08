# Spain (`es`): implementation report, 2026-12-08

Worktree: `the repo`. New files only, nothing existing edited, no git commands:

- `pipeline/hah/zones/es.py` (the index and its readers)
- `pipeline/hah/regions/es.py` (the `Country`)
- `pipeline/tests/test_es.py` (22 tests; `uv run pytest -q tests/test_es.py tests/test_country.py`: 32 passed)
- `pipeline/scripts/make_cartociudad_csv.py` (**a fourth file, not in the brief**: the address file can't be read as published, see "Addresses")

Built into `pipeline/out/es/`: `zones.pmtiles` (32.6 MB), `zones-meta.json`, `transit/` (13 MB), `transit-meta.json`. Roads, geocode, walkability and basemap not run.

## 1. What was built, with the numbers

### Zones: our own economic-hardship index per census section

| | |
|---|---|
| Sections in INE's `seccionado_2025` | 36,554 (the published total) |
| In scope (without provinces 35, 38, 51, 52) | 35,047 |
| **Written to the tiles (have an index)** | **33,390** (95.3% of those in scope) |
| No index (fewer than 4 of the 5 measures) | 1,657: small sections where INE withholds income, poverty or the census figures |
| Scored sections with no boundary | 0 |
| Indicators | `overall` 33,390, `income` 34,951, `education` 34,347, `employment` 33,469 |
| Build time | 47 s once the sources are cached |

Sources fetched (all INE, CC BY 4.0):

- **ADRH 2024** through the JSON service, 48 provinces x 2 requests = 96 responses, 100 MB, cached in `hah-data-cache/es/adrh/<table>-<income|poverty>-2024.json`. One request at a time with a 1.5 s pause; the whole fetch took about 13 minutes (two runs: it resumes from the cache). The service takes filters, which the research hadn't tried: `tv=482:284048&tv=482:382441` (net income per person, median income per consumption unit) and `tv=18:451&tv=848:322972` (both sexes together, below 60% of the median). So the tables by sex are never downloaded beyond "Total", and Madrid's 147 MB thresholds table is a 5 MB answer.
- **Censo anual 2024**, the two national CSVs, both downloaded whole on the first attempt: `66594` 375,646,266 bytes (8 min), `66592` 354,083,656 bytes (7 min). The JSON service refuses these two ("No puede mostrarse por restricciones de volumen"). What is read (2024, both sexes, sections in scope) is kept as `es/censo/66594-2024.json` and `66592-2024.json`; **the 730 MB of raw CSV can be deleted** if disk is needed (the build reads the small files).
- **Boundaries** `seccionado_2025.zip` (60 MB). GDAL can't open the zip (its folder name isn't UTF-8), so the reader unpacks it beside the zip and runs `ogr2ogr` on the `.shp` (EPSG:25830 to WGS84, `CPRO NOT IN ('35','38','51','52')`).

Measures (figures per section): net income 34,951; median income per unit 33,591; poverty 33,405; unemployment 33,469; low education and no degree 34,347. National medians: net income per person 15,091 euros, unemployment 10.3%, at risk of poverty 18.9%.

**Validation against IP2011** (Sociedad Española de Epidemiología; validation only, not published): Spearman **0.83** over the 31,939 sections whose code exists in both (2011 sections against 2025 ones, 13 years apart). Each measure alone: low education 0.83, no degree 0.81, median income 0.78, net income 0.72, poverty 0.69, unemployment 0.58.

Spot checks (overall tenths, 10 = least hardship):

| Area | Sections | Result |
|---|---|---|
| Madrid, Salamanca district | 124 | 119 at 10, 5 at 9 |
| Barcelona, Sarrià-Sant Gervasi | 98 | 97 at 10, 1 at 9 |
| Getxo (Bizkaia) | 66 | mean 9.3 |
| Madrid, Puente de Vallecas | 174 | mean 3.6; 108 of them at 1 to 3 |
| Níjar (Almería) | 12 | 10 at 1, 2 at 2 |
| Sevilla (city) | 521 | split: 123 at 1, 91 at 10 |
| Lowest net income in the country | | sections of Alicante's district 04, Albacete 07-011, Elx 02-011: all 1 on every indicator |

### Transit

- **Service date 2026-12-15** (a Tuesday; it suits 83 of the 90 feeds that state dates).
- **689,628 connections**, 101,562 stops, 48,633 trips. Bus 643,866; rail 18,115; metro 16,637; tram 10,260; coach 619; other 126; ferry 5. Modes offered: bus, coach, train, any public transport. Largest tile 1.9 MB. Build 30 s with the feeds cached (710 MB of feeds in `hah-data-cache/transit/es/`).
- **111 feeds listed, 98 with connections on the day, 12 with none, 1 unreadable.**
- Rail: Renfe Cercanías 8,053 rail connections in the two-hour window (plus 252 of its bus links), Renfe AVE/long/medium distance 1,369, FGC 2,903, Euskotren 1,295, Mallorca 402, and 4,088 inside Barcelona's ATM feed (Rodalies and FGC again).
- Largest feeds: ATM Barcelona 151,760; EMT Madrid 111,339; CRTM interurban 79,704; ALSA 41,591; Xunta de Galicia 32,281; Asturias 28,304; CRTM urban 25,661; EMT València 21,525.

Feeds with nothing on the day, and why:

| Feed | Why |
|---|---|
| `crtm-metro` (Metro de Madrid) | The only published file ended 2026-05-27. **Madrid has no metro in the build**: the biggest gap. |
| `vitrasa-vigo` | Vigo publishes one rolling week (calendar dates 2026-12-08 to 12-14); the service date is a week ahead, so it never matches. |
| `mdb-2785` Ouigo | The mirror's copy ends 2026-12-10/12. |
| `mdb-2721` Andalusia's metropolitan consortia (Sevilla, Málaga, Granada, Cádiz interurban buses) | **Unreadable**: `stops.txt` isn't UTF-8, so the step sees no `stop_lon` column ("Binder Error"). A real gap for Andalusia. |
| `mdb-2814` Baleària, `mdb-2727` AECFA, `mdb-1316`, `2765`, `2778`, `2779`, `2795`, `2805`, `3081` | No connection in the window. Not checked one by one: probably mirrored copies that have expired (as Ouigo's has) or, for the ferries, nothing sailing in the two morning hours. |

Two things found in the first transit run and dealt with in `regions/es.py`:

1. **EMT Madrid lists every run with its real times and also gives each trip a `frequencies.txt` row** (the line's headway that hour). Read to the letter that made 1,615,537 connections (two thirds of the country's) and a 19.6 MB tile. Checked on line 1: trips start at 06:30, 06:35, 06:45… each with its own stop times. `emt_madrid()` makes a copy of the published zip without `frequencies.txt` (once, in the cache) and the build reads that: 111,339 connections. CRTM's own copy of EMT has the same fault.
2. **Barcelona was in four times.** ATM's integrated feed (`mdb-2826`, 198 operators: TMB, AMB, both trams, FGC, Rodalies, the Generalitat's intercity buses, most Catalan city buses) is kept; its smaller twin `mdb-2832`, TMB `mdb-2359`, AMB `mdb-892`, TRAM `mdb-1003/1004` and the Generalitat's `mdb-2796/2926` are skipped (`CATALONIA_IN_ATM`). Total went from 2.40 million to 0.69 million connections.

Still duplicated, knowingly: FGC's own file and Renfe's Rodalies are also inside ATM's (a few thousand rail connections; no journey changes), and some small Catalan operators' own access-point files.

### Addresses and postcodes

- OpenAddresses' countrywide file is public, **no login needed** (`data.openaddresses.io/…/es_addresses.csv.zip` redirects to a signed R2 URL; 481,514,459 bytes; the `.env` key was not read or used).
- **Streaming row count: 15,662,297 rows.** 190,925 are road kilometre posts (`tipo` = PK), 545,138 are in the Canaries, Ceuta or Melilla, 303,945 have no number ("S-N"). **14,622,289 doors**, of which 1,253,924 are a second door of the same number (the `extension` letter); **13,368,365 rows written**, one per number per street per municipality.
- The file can't be read with the `csv` schema as published: the street is in two columns (`tipo_vial` "CALLE", `nombre_via` "EMBUDOS LOS": capitals, no accents, article last) and the kilometre posts would become house numbers on roads. So `scripts/make_cartociudad_csv.py` streams the zip once (about 4 minutes, nothing unpacked) into `es/cartociudad-addresses.csv.gz` (169 MB: `street, number, city, postcode, lon, lat, ine_mun`) and `es/cartociudad-postcodes.csv`. **Both are already made in the cache.** `ADDRESS_POINTS` reads the first with `schema="csv"`; `build_geocode` stops with the command to run if it is missing.
- Street names it writes: "Calle los Embudos", "Calle del Carmen", "Urbanización los Pinos", "Elexondo kalea" (Basque kinds after the name), "Sol del Camp" (for `DISEMINADOS`, `ENTITATEA`, `TERRENOS`: not part of the address). Accents the cadastre drops stay dropped ("Calle Colon"): OpenStreetMap's spelling wins in the index wherever it has the street.
- Mapping tested on the first 200,000 converted rows through `parse_csv_rows`: 200,000 points, all inside the ring. No full `read_points` was run.
- **Held out** (`ine_mun`): **Logroño `26089`** (8,820 rows; a provincial capital of 150,000) and **Cangas de Onís `33012`** (2,645 rows; mountain municipality in Asturias, mostly hamlets: "Lugar Coviella 65").
- **Postcodes: 10,460 codes** at the median of their doors (the Canaries', Ceuta's and Melilla's are not among them). Checks: 28013 at -3.70845, 40.41856 (Sol/Ópera); 41004 at -5.99089, 37.38792; 37008 at -5.67648, 40.95113 (inside Salamanca: GeoNames has it in the next town). GeoNames ES is the fallback when the file is absent.

### Homes: Fotocasa, verified

Two requests, both 200, stopped there (the third wasn't needed):

| Ring over central Valencia (-0.3763, 39.4699) | URL length | Result |
|---|---|---|
| 100 points + closing point, radius 1.5 km, rent | **443 characters** | `count` 1,004; 31 listings on the page, **31 inside the ring**; the page echoed the ring |
| 300 points + closing point, radius 3 km, sale | **990 characters** | `count` 3,241; 31 listings, **31 inside**; all 301 points echoed back |

Fetched with curl and a Safari User-Agent, no cookies, 20 s apart. Details for the link builder are in section 3.

## 2. Decisions for the owner to check

Made by the lead and recorded in the docstrings:

- **Scope**: peninsula and Balearics. Canaries a second region later; Ceuta and Melilla left out.
- **Own index**, five measures, equal weights, at least four needed, ranked among the sections in scope.
- **Protected characteristics left out**: nationality, country of birth, age, sex, household type. Never requested: ADRH's tables by nationality and by age, its demographic indicators, its income sources (the pension share stands in for age); census tables 66593 and 66595; every Hombres/Mujeres row. Not used from the activity table: pensioners, students, other inactivity.

Made by me:

1. **Which income figure goes in the index.** The median income per consumption unit is in the index (it adjusts for household size and is what the poverty line is defined on); the `income` indicator on its own is the net income per person, as asked. Using net income in the index instead changes almost nothing (rank correlation between the two versions 0.9985; 33,455 scored instead of 33,390).
2. **Education measures**: "first stage of secondary or less" (the usual low-attainment line) and "no higher education". Both lean a little against sections with many old people; said in the docstring.
3. **4.7% of sections have no index.** Requiring three measures instead of four would score 34,297 (97.9%) at a slightly lower agreement with IP2011 (0.818 against 0.828). I kept four, as Finland does. Easy to change (`MIN_MEASURES`).
4. **Rates over fewer than 50 people are missing** (`MIN_BASE`; the census's own publishing threshold).
5. **The ring has one corner moved by hand.** `make_country_area.py ESP --home=-9.5,35.9,4.5,43.9` put a corner at [-5.51, 35.54]: 25 km south of Tarifa is Ceuta and Morocco. It is [-5.2, 35.96] here, so the line runs through the Strait 5 km south of Tarifa and 4 km north of Ceuta. Tested: Tarifa, Gibraltar, Mallorca, Menorca, Ibiza, Formentera, Llívia in; Ceuta, Melilla, Tangier, Lisbon, Porto, Toulouse out. Box `[-9.77, 35.91, 4.77, 44.17]`. (The uninhabited Columbretes and Alborán are outside.)
6. **Section names** "Madrid (01-001)" from `NMUN` with the article put back in front ("La Acebeda", "A Coruña", "l'Atzúbia").
7. **A stray section doesn't stop the build.** Balears' income table carries one section of Alicante's. A table is refused only if under 90% of its sections are its province's; a stray fills a gap only.
8. **The address converter** and its naming rules (above), and dropping the `extension` letter.
9. **EMT Madrid without `frequencies.txt`**, and **Catalonia from ATM's feed** (above).
10. **Feed licences**: only Renfe's (CC BY 4.0) was read on its publisher's page. The others' `licence` says "not stated" or names the terms page with "not read". Nothing was dropped for its licence.
11. **"Coach" is offered on 619 connections**, 585 of them routes ATM files as coaches and 34 FlixBus. It is over the 200 threshold but thin outside Catalonia. ALSA (41,591 connections) files its routes as buses; marking that feed `coach=True` would make Coach real, at the price of its urban services counting as coaches too. Not done.
12. **Profile `nl`** stands in. Spain's general limits: **50 urban (30 on streets with one lane each way, 20 on single-level streets, since 2021), 90 rural, 120 motorway** (autopista and autovía). The Dutch profile's 80 rural and 100 motorway are both low for Spain.

## 3. Snippets for the lead session

### Fotocasa link builder (`portals=["fotocasa"]`)

URL templates (the `espana/todas-las-zonas` path needs no place name):

```
rent: https://www.fotocasa.es/es/alquiler/viviendas/espana/todas-las-zonas/l?searchArea=<code>
sale: https://www.fotocasa.es/es/comprar/viviendas/espana/todas-las-zonas/l?searchArea=<code>
```

The algorithm, in plain words (Bing Maps' point compression, longitude first):

1. Take the ring's points as [longitude, latitude] and close it (the first point again at the end).
2. For each point, multiply both by 100,000 and round to whole numbers.
3. Take the difference from the previous point's whole numbers (the first point's difference is from 0, 0).
4. Zig-zag each difference so it is not negative: `n << 1`, and if n was negative, flip every bit (`(n << 1) ^ (n >> 31)`).
5. Join the pair into one number: with a = longitude's and b = latitude's, `(a + b) * (a + b + 1) / 2 + a`.
6. Write that number in base 32, lowest digit first; add 32 to every digit except the last one written; each digit is one character of `ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_-`.
7. Concatenate. The result needs no URL escaping.

In JavaScript the joined number is far past 2^32 for the first point (about 5 x 10^13, still exact in a double): take digits with `d % 32` and `Math.floor(d / 32)`, not with `>>`. The zig-zag step is fine with 32-bit operators (the differences are under 2^24). A point whose difference is 0, 0 writes nothing (so repeated points vanish, harmlessly).

The Python port, verbatim from `es_scripts/fc.py`:

```python
A="ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_-"
def enc(pts):
    r="";i=a=0
    for p in pts:
        s=round(p[0]*1e5);l=round(p[1]*1e5);c=s-i;u=l-a;i=s;a=l
        c=(c<<1)^(c>>31);u=(u<<1)^(u>>31)
        d=(c+u)*(c+u+1)//2+c
        while d>0:
            q=d&31;d=(d-q)//32
            if d>0:q+=32
            r+=A[q]
    return r
```

Test vectors (rings as [lon, lat], already closed):

| Ring | Code |
|---|---|
| `[-3.71,40.43],[-3.69,40.43],[-3.69,40.415],[-3.71,40.415],[-3.71,40.43]` (central Madrid; the research confirmed this one on the site) | `-xin50iujBwrq0HkippEvum0H8-rpE` |
| `[-0.01,39.99],[0.02,40.0],[0.0,40.03],[-0.01,39.99]` (crosses the Greenwich meridian) | `v2-pmqqjdw47we3k71vB4tv1vB` |
| `[2.6402,39.5667],[2.6611,39.5598],[2.6689,39.5743],[2.6523,39.5852],[2.6377,39.5791],[2.6402,39.5667]` (Palma) | `ii8u0y9sgB4833O2s0vJhiztOu3tlIqlvnE` |

URL budget: the first point costs about 10 characters; after that about 3 a point when points are 30 to 100 m apart (the two tests: 4.4 and 3.3 characters a point overall) and up to 7 when they are tens of kilometres apart. 990 characters and 301 points are accepted; nothing longer was tried. Whether holes are honoured: not tested (assume not). `robots.txt` doesn't disallow these paths; the site's terms were not read.

### `pipeline/hah/known_places.json`

```json
"es": [
 {"index": "names", "name": "Madrid", "kind": "city"},
 {"index": "names", "name": "Barcelona", "kind": "city"},
 {"index": "names", "name": "Sevilla", "kind": "city"},
 {"index": "names", "name": "Universidad de Salamanca", "kind": "university"},
 {"index": "pc", "code": "28013"},
 {"index": "pc", "code": "07001"},
 {"index": "find", "name": "Museo del Prado"},
 {"index": "addr", "name": "Calle de Alcalá", "town": "Madrid"}
]
```

(The names are as I expect OpenStreetMap to have them; none was checked against a built index, since geocode wasn't run. "Museo Nacional del Prado" is the likely alternative.)

### `app/src/config.ts` REGIONS

```ts
es: { path: "/es", blurb: "The mainland and the Balearic Islands" },
```

### `app/src/examples.ts`

```ts
es: {
  caption: "Within a 20 minute bike ride of the Universidad Complutense de Madrid, in the lower half for hardship",
  image: madrid,
  search: {
    targets: [newTarget({ id: "example", label: "Universidad Complutense de Madrid", at: [-3.7285, 40.449], modes: { cycle: 20 } })],
    combine: "all",
    filters: { deprivation: { overall: 6 }, walkability: 0 },
    area: null,
    prefs: { ...DEFAULT_PREFS },
  },
},
```

(Coordinates: the middle of Avenida Complutense's numbers in CartoCiudad, Ciudad Universitaria. Copy the caption's wording from another hardship-index region's example.)

### `make_overview_map.py` COUNTRY_REGIONS

```python
"es": ("ESP", (-9.5, 35.9, 4.5, 43.9)),
```

(The home box leaves out the Canaries, Ceuta and Melilla, as the area script's did.)

### `make_search_corpus.py` COUNTRIES

```python
"es": lambda: country_cases("es", "ES", bbox=[-9.77, 35.91, 4.77, 44.17]),
```

Postcodes are shown as five digits with no space ("28013"): no `show`. Held-out addresses for the answer key: `ine_mun` 26089 and 33012 in `es/cartociudad-addresses.csv.gz`.

### `app/src/search.data.test.ts`

```ts
es: [
  { q: "Madrid", expect: { label: "Madrid", kind: "city" }, near: [-3.7038, 40.4168], km: 6 },
  { q: "Barcelona", expect: { label: "Barcelona", kind: "city" }, near: [2.1734, 41.3851], km: 6 },
  { q: "28013", expect: (r) => /28013/.test(r.label), near: [-3.7085, 40.4186], km: 2 },
  { q: "Calle de Alcalá 45, Madrid", expect: { kind: "address" }, near: [-3.69628, 40.41911], km: 0.5 },
  { q: "Calle Sierpes 30, 41004 Sevilla, España", expect: { kind: "address" }, near: [-5.99466, 37.39117], km: 0.5 },
  // the register has no accents: people type them or not
  { q: "Rua do Franco 10, Santiago de Compostela", expect: { kind: "address" }, near: [-8.54538, 42.87865], km: 0.5 },
  { q: "Universidad de Salamanca", expect: (r) => /Salamanca/.test(r.label), near: [-5.6667, 40.9614], km: 2 },
],
```

Address coordinates are CartoCiudad's own for those doors. The University of Salamanca's point is the research's, from memory: check it once the index is built.

### `LANGUAGES.es.streetStart` (`app/src/geocode.ts`) against CartoCiudad

Counted over all 14,622,289 doors by kind of street (`tipo_vial`): the current list (`calle avenida plaza paseo carrer camino carretera ronda travesia rambla via avinguda placa passeig rua kalea glorieta pasaje`) covers **85%** of doors. CALLE alone is 9,754,140 (67%).

Frequent kinds **not** in the list (doors):

| Kind | Doors | Note |
|---|---|---|
| lugar | 695,887 | Galicia, Asturias: "Lugar Coviella 65" |
| diseminados / diseminado | 342,807 | not said in an address: the converter drops the word |
| urbanizacion | 249,123 | |
| barrio | 222,706 | |
| partida | 122,049 | Valencian countryside |
| aldea | 72,847 | |
| auzo (auzoa) | 48,683 | Basque "barrio"; written after the name |
| poblado | 46,599 | |
| caserio | 40,088 | |
| calleja 23,862, callejon 10,864 | 34,726 | |
| poligono | 17,102 | |
| sector 13,951, arrabal 13,347, paraje 12,487, grupo 11,791 | | |
| bide 9,926, etorbidea 9,312, errepide 3,030 | 22,268 | Basque, after the name ("Vitoria etorbidea") |
| cuesta 8,887, carril 7,603 | | |
| travessia 4,991, travessera 3,319 | | Catalan |
| bajada 3,536, subida 2,962, prolongacion 3,418, vereda 3,083, cañada 2,885 | | |

Not visible in CartoCiudad (the cadastre files most Catalan and Galician streets under CALLE, PLAZA, CAMINO) but what people type: Catalan **camí, passatge, baixada, riera**; Galician **praza, estrada, camiño**; Basque **kale, plaza, pasealekua, bidea, errepidea** (after the name). `carrer`, `passeig`, `avinguda`, `plaça`, `rúa`, `kalea` are already there.

Suggested additions to both `LANGUAGES.es.streetStart` and `LANGUAGE_GENERIC["es"]`: `urbanizacion callejon calleja cuesta carril poligono travessera travessia cami passatge praza estrada etorbidea bidea errepidea`. I would leave `lugar`, `barrio`, `aldea`, `partida`, `poblado`, `caserio` out of `LANGUAGE_GENERIC`: with those the name after them is a place's, and treating them as generic is right for filing but they also start plenty of place names. Abbreviations people write, for `STREET_WORDS`: `c/`, `cl`, `av`, `avda`, `pza`, `pl`, `pº`, `ctra`, `trav`, `urb`, `pg` (passeig), `rbla`.

One thing to watch when geocode is built: the cadastre's "CALLE GRAN VIA" becomes "Calle Gran Via" while OpenStreetMap has "Gran Vía", so the two may not merge into one street (both are filed under "gran").

### `docs/DATA-SOURCES.md` entries

**Spain: INE Atlas de distribución de renta de los hogares (ADRH) — adopted.** Income and poverty per census section from tax records (experimental statistic), 2024 figures on the sections of 2025-01-01. `https://www.ine.es/dynt3/inebase/index.htm?padre=7132`. No national file: per province, through the JSON service `https://servicios.ine.es/wstempus/js/ES/DATOS_TABLA/<table>?nult=1&tip=AM&tv=<variable>:<value>` (table ids in `zones/es.py`, `ADRH_TABLES`; Gipuzkoa's thresholds table 37742 breaks the "+5" pattern). Filters used: `tv=482:284048`, `tv=482:382441`, `tv=18:451&tv=848:322972`. 96 responses, 100 MB, 13 minutes at one request at a time. Licence: CC BY 4.0 (INE's Aviso legal: credit INE, don't suggest endorsement). 34,951 sections with a net income, 33,405 with a poverty share. Figures are capped at both ends (net income 5,828 to 40,089 euros). Left unrequested: tables by nationality and age, demographic indicators, income sources.

**Spain: INE Censo anual de población, tables 66594 and 66592 — adopted.** People aged 16+ by relation with activity and aged 15+ by level of studies, per section, 2021 to 2024. `https://www.ine.es/jaxiT3/files/t/es/csv_bdsc/66594.csv` (375.6 MB) and `…/66592.csv` (354.1 MB); the JSON service refuses them for volume. CC BY 4.0. 34,409 sections in scope with figures; 79 of their codes are not in `seccionado_2025` (a slightly different vintage: 0.2%). 66593 and 66595 (by country of birth) not used.

**Spain: INE census section boundaries — adopted.** `https://www.ine.es/prodyser/cartografia/seccionado_2025.zip` (60.3 MB; shapefile, EPSG:25830; 36,554 sections, 35,047 in scope). CC BY 4.0. The zip's folder name is not UTF-8: unpack with Python, not `/vsizip/`.

**Spain: SEE Índice de Privación 2011 — validation only.** `https://www.seepidemiologia.es/documents/dummy/IP2011_RE.xlsx` (34,539 sections outside the Canaries, Ceuta and Melilla). No licence stated. Too old to show; our index agrees with it at Spearman 0.83 over 31,939 sections. The sheet declares one column: read with `reset_dimensions()`.

**Spain: CartoCiudad addresses through OpenAddresses' countrywide file — adopted.** `https://data.openaddresses.io/cache/uploads/jeffdefacto/2026-11-11-5r8yr/es_addresses.csv.zip` (481.5 MB, no login; 15,662,297 rows; 14,622,289 doors in scope; 13,368,365 after one per number per street). CC BY 4.0, credit "CartoCiudad, © Sistema Cartográfico Nacional (scne.es)". Converted by `scripts/make_cartociudad_csv.py`. A one-off upload dated 2026-11-11: a refresh means CNIG's 52 packages by hand (its download form blocks scripts) or the WFS. Postcodes: 10,460 from the same file. Held out: Logroño 26089, Cangas de Onís 33012.

**Spain: GeoNames ES postcodes — fallback only.** Most points are a municipality's centre.

**Spain: timetables — adopted, with gaps.** Publishers' own files: Renfe Cercanías and AVE/LD/MD (`ssl.renfe.com`, CC BY 4.0), CRTM Madrid (interurban, urban, Metro Ligero, Metro), EMT Madrid (read without `frequencies.txt`), FGC, EMT València, Metrovalencia, Generalitat Valenciana, Bizkaibus, Metro Bilbao, EMT Málaga, TIB Mallorca, Vitrasa. The rest from the Mobility Database's mirror (`files.mobilitydatabase.org/<id>/latest.zip`), which serves its copies of the national access point's feeds without a key: 94 catalogue feeds after duplicates. FlixBus: `gtfs_generic_es.zip` answers 403; `gtfs_generic_eu.zip` is read (34 connections in Spain in the window). 2026-12-15: 689,628 connections; 98 of 111 feeds with service. Gaps: **Metro de Madrid** (file ended 2026-05-27), **Andalusia's consortia** (`mdb-2721`, not UTF-8), Vigo (rolling week), Ouigo and iryo (expired or thin), former FEVE lines. A free account at nap.transportes.gob.es would give current copies of most (the owner's call: it is a login).

**Homes ladder row:**

| Region | 1 API | 2 Scrape on demand | 3 Area link | 4 Rough links | Shipped |
|---|---|---|---|---|---|
| Spain | None open (Idealista's needs approval) | Fotocasa answers plain curl with listings and coordinates as JSON in the page; not built | **Fotocasa `searchArea=<code>`**, rent and sale, verified with 101-point (443 characters) and 301-point (990 characters) rings over Valencia, every listing inside. Idealista's `shape=` format is known but its site answered 403 | Not needed | `portals=["fotocasa"]` |

### `docs/DATA.md` section

**Spain (`es`)**: the peninsula and the Balearic Islands; ring of 44 corners, box `[-9.77, 35.91, 4.77, 44.17]`. No Canaries, Ceuta or Melilla.

- Zones: 33,390 census sections with homearea.info's economic-hardship index (INE ADRH 2024 and Censo anual 2024; boundaries `seccionado_2025`), of 35,047 in scope; indicators overall, income (34,951), education (34,347), employment (33,469). `zones.pmtiles` 32.6 MB. Build 47 s cached; first fetch about 30 minutes (ADRH 13, census files 15).
- Transit: 111 feeds, service date 2026-12-15, 689,628 connections (bus 643,866, rail 18,115, metro 16,637, tram 10,260, coach 619), 101,562 stops; 13 MB; largest tile 1.9 MB.
- Addresses: CartoCiudad, 13.37 million points (`es/cartociudad-addresses.csv.gz`, 169 MB); 10,460 postcodes.
- Cache: `hah-data-cache/es/` 1.7 GB (730 MB of it the two raw census CSVs), `transit/es/` 710 MB.
- Roads, geocode, walkability, basemap: not built yet (lead).

## 4. What didn't work, or is unfinished

- **Madrid's metro is missing** (no current feed anywhere keyless), and Andalusia's interurban buses are unreadable. With these, "Train, metro & tram" in Madrid is Cercanías and Metro Ligero only. Worth a line in the coverage text, or the NAP account.
- **Two things `transit.py` could do, which I worked round or couldn't**: ignore `frequencies.txt` rows for trips that are each timetabled (worked round for EMT Madrid by copying the zip; Metro de Madrid's file is built the same way, so a fresh one will need it too); read a feed that publishes only a rolling week by using the same weekday inside its dates (Vigo: not worked round); read `stops.txt` in Latin-1 (`mdb-2721`: not worked round).
- **The mirror's copies of access-point feeds go stale silently.** Ten of them had no service on the day (Ouigo's checked: expired; the rest not checked). ATM Barcelona's calendar rows mostly end 2026-12-31: rebuild and check after the new year.
- **Census 2024 section codes**: 79 don't match `seccionado_2025`; not investigated.
- **No ruff in the environment** (`uv run ruff` fails to spawn): the new files weren't linted. Several lines are long, as in the sibling modules.
- **Nothing in geocode was run**, so `known_places.json`, the named searches and the "Gran Vía" merge are untested guesses.
- **Idealista link** not added (its site refused the research's one fetch; no retry).
