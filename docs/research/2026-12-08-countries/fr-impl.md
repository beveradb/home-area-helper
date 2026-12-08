# France (`fr`): implementation report

2026-12-08. Worktree `the repo`. New files only:

- `pipeline/hah/zones/fr.py` (the index per IRIS)
- `pipeline/hah/regions/fr.py` (sources, `fr_feeds`, postcode pass, the `Country`)
- `pipeline/tests/test_fr.py` (12 tests; `uv run pytest -q tests/test_fr.py tests/test_country.py`: 21 passed)

No existing file was edited and no git command that changes anything was run.

## 1. What was built, and the numbers

### Zones (`uv run hah build fr --only zones --out out`: 104 s, `zones.pmtiles` 75.4 MB)

- **46,791 IRIS written of 48,569** in the boundaries (96.3%). INSEE's published total for
  metropolitan France is 48,569; the census bases and the boundaries match code for code.
- 1,778 have no index: 1,413 whole communes too small for a rate (type Z), 175 activity zones
  (A), 120 "diverse" (D), 70 residential (H). Measures per IRIS: four for 46,021, three for 770,
  two for 1,141, one for 235, none for 402.
- Indicators: `overall` "Economic hardship" (featured), `income` (featured; 48,011 IRIS),
  `education` (featured; 47,873), `employment` (46,483). Exactly a tenth of the IRIS in each
  overall decile (4,679 or 4,680).
- The grid: 2.3 million cells summed into 48,466 IRIS; 62,592,655 people (INSEE's total for the
  file: 62.59 M), mean standard of living 25,123 euros and 15.0% poor households (both equal to
  the research's national check). **2 cells (4 people) fell in no IRIS**, after the 500 m
  nearest-IRIS rule.
- **Validation.** Our income measure (grid mean per IRIS) against Filosofi's own IRIS median
  disposable income: **Spearman 0.975** over 14,046 IRIS (of the 14,490 with a median; the rest
  changed code between the 2022 and 2024 geographies). Our overall score, averaged per commune
  weighted by people, against FDep20 (commune level, sign turned): Spearman 0.72 over 33,432
  communes, **0.90 over the 5,292 communes of 2,000 people or more** (small communes are noisy
  in both).
- Spot checks (mean overall decile of a commune's IRIS; 10 = least hardship):
  Neuilly-sur-Seine 10.0 (all 26 IRIS), Paris 7e 10.0, Paris 16e 9.75, Versailles 9.2,
  Marseille 8e 8.0; against Clichy-sous-Bois 1.0, La Courneuve 1.0, Saint-Denis 1.05,
  Marseille 15e 1.2, Roubaix 1.3. Pézenas: Centre Ville 1, Sud 1, Nord 2. Names read
  "Pézenas (Centre Ville)", "Lyon 7e Arrondissement (Pasteur)"; a whole commune is just its name.

### Transit (`uv run hah build fr --only transit --out out`: 22 minutes, mostly downloads; 1.2 GB of feeds, 31 MB of tiles)

- `fr_feeds()` returns **259 feeds** from the catalogue's 568 GTFS resources. Service date
  **Tuesday 2026-12-15** ("no Tuesday suits every feed's dates; 2026-12-15 suits 231 of 236").
- 07:00 to 09:00 window: **1,689,682 connections**, 270,297 stops, 112,735 trips.
  bus 1,502,756 · tram 70,337 · metro 66,942 · **rail 33,546** · coach 13,707 · other 1,929 · ferry 465.
  Modes offered: bus, coach, train, transit.
- The national railway: SNCF's file gives **12,839 rail connections** (plus 1,183 bus and 287
  tram-train); Île-de-France Mobilités another 11,754 rail (RER, Transilien). Not a thin railway.
- Largest feeds (connections): IDFM 424,425 · Nouvelle-Aquitaine aggregate 120,956 · Grand Est
  aggregate 109,698 · Aix-Marseille 82,835 · Pays de la Loire aggregate 73,662 · Bretagne
  aggregate 69,859 · Lyon TCL 66,545 · Normandie aggregate 61,156 · Oùra (Auvergne-Rhône-Alpes)
  57,357 · Centre-Val de Loire aggregate 45,390 · Toulouse 42,982 · Lille 37,133 · Rouen 23,258 ·
  Nice 21,410 · Grenoble 18,735 · Toulon 18,178 · Saint-Étienne 15,856 · SNCF 14,309 ·
  Montpellier 13,206 · Dijon 12,592.
- Coaches: FlixBus 99 connections in the window (98 coach; its times are UTC, shifted by the
  step), BlaBlaCar Bus 12. Most of the "coach" total is the regions' own coaches in the Grand
  Est and Bretagne aggregates (8,276 and 4,539). Eurostar 11, Renfe 7, Trenitalia France 2.
- **Feeds skipped by the step (6):** `tdg-79342` Sophia Antipolis (host `open-share.agglo-casa.fr`
  timed out); `tdg-84271`, `tdg-83906`, `tdg-83905`, `tdg-83903` Le Puy-en-Velay (host
  `geoportail.lepuyenvelay.fr` timed out; each dead host costs about 75 s, twice); `tdg-84018`
  Angers river ferries (no `agency_timezone` column). 15 more read fine but have nothing in the
  window (Corsica and Brittany ferries, ski and seasonal shuttles, the Mont Faron cable car).
- **Left out by `fr_feeds` (306 resources), with reasons kept by `feed_plan()`:** 204 inside a
  regional aggregate; 34 past their validity; 21 a part or twin of another file of the same
  dataset; 18 overseas; 12 GTFS-Flex; 9 copies by someone else of a usable own file; 6 marked
  unavailable; SNCF Transilien (inside IDFM); 1 a région's copy of SNCF's TER (Hauts-de-France).

### Addresses and postcodes

- BAN `adresses-france.csv.gz`: 948,564,436 bytes, **26,130,031 rows** (streaming count),
  25,294,560 inside the region's box, 34,756 communes, every one with a five-digit postcode.
- Column mapping tested on the first 200,000 lines through `read_points`: 199,999 points,
  numbers like `80bis` and `218c`, every postcode five digits, no empty town. No full read was made.
- `fr/ban-postcodes.csv` (175 kB): **6,049 postcodes**, one streaming pass of 101 s. 75011 at
  2.3798, 48.8590; 33000 at -0.5855, 44.8383; 20167 at 8.7870, 41.9784.
- Held out: **Colmar (68066; 11,997 addresses)** and **Florac-Trois-Rivières (48061; 1,397)**.

### Region

- Area ring from `make_country_area.py FRA --home=-5.5,41,10,51.5` (the `=` is needed: argparse
  reads a leading `-5.5` as an option). 23 corners, bounds [-5.5, 41.11, 9.88, 51.34].
  **Corsica is inside** (Ajaccio, Bastia and Bonifacio are tested). The script made the hull
  round mainland and island, so the ring is 923,000 km² for a country of 548,000: it holds the
  sea between, and strips of Spain, Italy, Switzerland, Germany and Belgium with no data.
- Not run (as told): roads, geocode, walkability, basemap. The 5.1 GB extract was not downloaded.

## 2. Decisions for the owner to check

1. **Own index, four measures, equal weights** (lead): mean standard of living and poverty share
   (grid 2021), unemployment and no-diploma share (census 2022). Income is therefore half of the
   overall figure. An IRIS needs three of the four; a rate needs a base of 30 people or
   households. Lowering to two measures would add 1,141 tiny communes (98.7% coverage) on
   income and education alone, where the grid's values are mostly INSEE's imputations: left at three.
2. **Protected characteristics left out**: the grid's age bands, single-parent households and
   household sizes; the census's sex and age breakdowns; the census population and household
   tables (nationality, immigrants, family types) are not downloaded at all. F-EDI is not used
   (four protected ingredients inside one score). Borderline, kept: the no-diploma share falls
   with each generation, so it leans against areas with many old people.
3. **No crime domain**: SSMSI's figures are per commune and suppressed for two communes in
   three; left out. Nothing was mapped to `health`, `access`, `housing`, `environment`.
4. **`home="France"` never matches with levels (4, 6, 8).** Checked in OSM (one Overpass query):
   level 2 is "France" (relation 2202162, with the overseas territories), level 3 is
   "France métropolitaine" (1403916), as the research's wiki reading said. `AdminAreas` compares
   `home` with names at the kept levels only, so as configured every place is marked `away`
   (harmless: ties are then all equal). To make it work: `admin_levels=(3, 4, 6, 8),
   home="France métropolitaine"` (wholly inside the extract; level 2 is probably incomplete in it).
   Norway's `(4, 7)` with `home="Norge"` has the same gap.
5. **Lyon comes from a re-export.** Grand Lyon's own file needs an account and its catalogued
   copy expired in 2022. The catalogue also lists a current "GTFS modifié" re-export whose address
   carries a key published in the catalogue itself. `fr_feeds` takes a copy by someone else only
   when the publisher's own file is unusable, which is this case (66,545 connections). We fetch
   the catalogue's redirect, so no key is in the repo. Say if this should be dropped.
6. **De-duplication rule** (how it tells): a dataset is skipped when its covered area lies in one
   région, that région has an aggregate (the seven tagged `agrégat_region`, plus IDFM), and the
   aggregate names every one of its networks (accents and punctuation ignored; one name's words
   all within the other's). The région test needs two small keyless lookups from
   `geo.api.gouv.fr` (EPCI and département to région), cached beside the catalogue. Not caught:
   TER trains inside the aggregates that SNCF's file has too, and a network under another name.
7. **BAN has one byte that isn't UTF-8** (row 263,306, "Chemin des Glay…res"). The shared
   `csv_rows` decodes strictly and would stop there, so `regions/fr.py` registers a lenient
   codec (`utf-8-lenient`) and names it in `AddressPoints.encoding`. Cleaner: an `errors` field
   on `AddressPoints` passed to `TextIOWrapper` (one line in `address_points.py`), then delete the codec.
8. **Homes: nothing verifiable.** One request to Bien'ici's
   `/recherche/location/zone-recherchee?limite=<polyline>&camera=…` returned the same 15 kB
   shell with no listings (a single-page app), so neither that nor a box form can be verified by
   a plain fetch. `home_links=[]`, `portals=[]`, `listings=None`. France therefore has no way to
   find homes yet: it is not shippable until the Bien'ici adapter or a browser-checked link exists.
9. **Drive profile "nl" stands in.** French general limits: **50** built-up, **80** two-way
   rural, **110** dual carriageway, **130** motorway (wet: 80/100/110; some départements have
   signed roads back to 90). Suggested:
   `"fr": _metric(130, 80, 50, 30) | {"trunk": 110}` and implied limits
   `{"fr:urban": 50, "fr:rural": 80, "fr:trunk": 110, "fr:motorway": 130, "fr:zone30": 30, "fr:30": 30, "fr:living": 20, "fr:walk": 6}`
   (taginfo: `FR:zone30` 103,663, `FR:urban` 65,901, `FR:rural` 26,506, `FR:motorway` 3,814).
10. **BAN writes Paris, Lyon and Marseille by arrondissement** ("Paris 2e Arrondissement" as the
    town). "12 rue de la Paix, Paris" must still find it: worth a search test once geocode is built.
11. **Postcode points are the mean of their addresses**, as for the Netherlands; a code shared by
    several villages sits between them.

### `streetStart` in `app/src/geocode.ts`

Present: rue avenue boulevard allee chemin impasse place quai cours route passage square voie
sentier esplanade promenade faubourg residence lotissement. First word of `nom_voie` over one
row in twenty of metropolitan BAN (multiply by 20): rue 649k, route 127k, chemin 106k, avenue
76k, impasse 62k, allée 44k, place 24k, boulevard 18k, lotissement 10k, résidence 9k: all covered.
**Frequent and missing**: hameau (3,311), ruelle (2,587), clos (2,366), cité (3,350), montée
(2,342), traverse (1,430), domaine (1,211), cour (1,087), sente (877), villa (847), quartier (735),
venelle (522), parc (500), côte (749), chaussée (381), mail (309), corniche (306), boucle (332),
and the regional ones: strada (1,447) and stretta (376) in Corsica, hent (806) in Brittany, camí
(454) and carrer (343) in Roussillon. Also common but not street words: "la", "le", "les"
(place names used as addresses, 37k), "grande"/"grand" ("Grande Rue", 11k), "lieu-dit" (7k).
Suggested addition: `hameau ruelle clos cite montee traverse domaine cour sente villa quartier venelle parc cote chaussee mail corniche boucle strada stretta hent cami carrer`.

## 3. Snippets for the lead session

`pipeline/hah/known_places.json`:

```json
"fr": [
  {"index": "names", "name": "Paris", "kind": "city"},
  {"index": "names", "name": "Lyon", "kind": "city"},
  {"index": "names", "name": "Pézenas"},
  {"index": "names", "name": "Université de Strasbourg", "kind": "university"},
  {"index": "pc", "code": "33000"},
  {"index": "pc", "code": "20167"},
  {"index": "find", "name": "Tour Eiffel"},
  {"index": "addr", "name": "Rue de la Paix", "town": "Paris"}
]
```

`app/src/config.ts` REGIONS: `fr: { path: "/fr", blurb: "The mainland and Corsica" },`

`app/src/examples.ts` (needs an image `example-fr.jpg`):

```ts
fr: {
  caption: "Within a 20 minute bike ride of Lyon Part-Dieu station, in the lower half for hardship",
  image: lyon,
  search: {
    targets: [newTarget({ id: "example", label: "Gare de Lyon Part-Dieu", at: [4.8594, 45.7606], modes: { cycle: 20 } })],
    combine: "all",
    filters: { deprivation: { overall: 6 }, walkability: 0 },
    area: null,
    prefs: { ...DEFAULT_PREFS },
  },
},
```

`make_overview_map.py` COUNTRY_REGIONS: `"fr": ("FRA", (-5.5, 41.0, 10.0, 51.5)),`

`make_search_corpus.py` COUNTRIES: `"fr": lambda: country_cases("fr", "FR", bbox=[-5.5, 41.11, 9.88, 51.34]),`
(postcode shown as five digits before the town: "75011 Paris"; GeoNames' FR file is 14,332
CEDEX rows of 51,611: leave those out of the cases.)

`app/src/search.data.test.ts` (coordinates of the three addresses are BAN's own):

```ts
fr: [
  { q: "Lyon", expect: { label: "Lyon", kind: "city" }, near: [4.835, 45.764], km: 5 },
  { q: "Pézenas, Hérault", expect: { label: "Pézenas" }, near: [3.423, 43.461], km: 3 },
  { q: "33000", expect: { label: "33000", kind: "postcode" }, near: [-0.5855, 44.8383], km: 3 },
  // the number first, "bis" after it; the postcode before the town
  { q: "12 rue de la Paix, 75002 Paris", expect: (r) => /Rue de la Paix/.test(r.label), near: [2.3313, 48.8691], km: 0.3 },
  { q: "4 rue Blaise Pascal, Strasbourg", expect: (r) => /Rue Blaise Pascal/.test(r.label), near: [7.7666, 48.5807], km: 0.3 },
  { q: "15 cours de l'Intendance, Bordeaux", expect: (r) => /Cours de l'Intendance/.test(r.label), near: [-0.5758, 44.8421], km: 0.3 },
  { q: "Tour Eiffel", expect: (r) => /Eiffel/.test(r.label), near: [2.2945, 48.8584], km: 1 },
],
```

### `docs/DATA-SOURCES.md` entries

**France: neighbourhood measure (adopted: our own index per IRIS).**
INSEE Filosofi 2021 200 m grid (https://www.insee.fr/fr/statistiques/8735162; 91.6 MB zip,
2,298,582 metropolitan cells; `ind`, `men`, `men_pauv`, `ind_snv` read), census 2022 IRIS bases
for activity (https://www.insee.fr/fr/statistiques/8647006, 35.9 MB) and diplomas
(https://www.insee.fr/fr/statistiques/8647010, 13.1 MB). Licence Ouverte 2.0 as read on INSEE's
legal page; credit "Insee". Four measures, equal weights, ranked among the 48,569 IRIS of
metropolitan France: 46,791 scored. Checked against Filosofi's IRIS medians (Spearman 0.975,
14,046 IRIS) and FDep20 per commune (0.72; 0.90 for communes of 2,000+). insee.fr serves about
under 0.5 MB/s and does not resume. **Rejected**: F-EDI 2021 per IRIS (four protected ingredients in
one score); FDep20 (communes only, no licence stated; used as a check); Filosofi per IRIS
(14,490 IRIS only; used as a check); SSMSI crime (communes, two thirds suppressed).

**France: boundaries (adopted).** IGN and INSEE, Contours… IRIS 2024, GeoPackage in Lambert-93
(https://data.geopf.fr/telechargement/resource/CONTOURS-IRIS; 42.3 MB `.7z`, unpacked with
`7zz`, `7z` or `bsdtar`). 48,569 polygons, `code_iris`. Licence Ouverte 2.0 (data.gouv.fr record).

**France: addresses and postcodes (adopted).** Base Adresse Nationale,
https://adresse.data.gouv.fr/data/ban/adresses/latest/csv/adresses-france.csv.gz (949 MB,
rebuilt daily; 26,130,031 rows on 2026-12-08, 25,294,560 in metropolitan France). Licence
Ouverte 2.0. Read through the `csv` schema; one non-UTF-8 byte in the file. 6,049 postcodes at
the mean of their addresses. Colmar and Florac-Trois-Rivières held out. **Not needed**: La
Poste's Hexasmal (no coordinates), GeoNames FR (commune centroids, a quarter CEDEX).

**France: timetables (adopted).** No national feed. transport.data.gouv.fr's dataset API
(https://transport.data.gouv.fr/api/datasets, keyless, 2.6 MB) lists 568 GTFS resources in 494
datasets; `fr_feeds` keeps 259 (SNCF national, IDFM, seven regional aggregates, the networks
outside them, FlixBus's European file, BlaBlaCar Bus). Licences per dataset: 182 Licence
Ouverte 2.0, 61 ODbL, 2 "licence mobilités", 14 not stated. Build of 2026-12-08: 1,689,682
connections for Tuesday 2026-12-15, 6 feeds unreadable (two hosts timing out, one malformed).
FlixBus's `gtfs_generic_fr.zip` answers 403: the `eu` file is used. EPCI and département to
région from https://geo.api.gouv.fr (Licence Ouverte 2.0).

**Homes ladder row, France.** Rung 1 (API): none. Rung 2 (on demand): Bien'ici's
`realEstateAds.json` honours a polygon (research, two requests): **adapter not written**. Rung 3
(link with the area): Bien'ici `limite=<polyline>` from its bundle, unverifiable by fetch (one
request, empty shell); needs one look in a browser. Rung 4: none verified (Leboncoin, SeLoger,
PAP, Logic-Immo all refuse a plain fetch). Status: **no homes yet**.

### `docs/DATA.md` section

**France** (`fr`): metropolitan France with Corsica; area ring of 23 corners, box
[-5.5, 41.11, 9.88, 51.34]. Zones: 46,791 IRIS of 48,569, four indicators (economic hardship,
income, education, employment), `zones.pmtiles` 75.4 MB. Transit: 259 feeds, 270,297 stops,
1,689,682 connections (07:00 to 09:00, 2026-12-15), 31 MB. Address register: 25.3 million
points (not yet built into the index); 6,049 postcodes. Cache: `hah-data-cache/fr` 1.2 GB
(BAN 949 MB, grid 92 MB, boundaries as GeoJSON lines 174 MB), `hah-data-cache/transit/fr` 1.2 GB.
Still to build: roads, walkability, geocode, basemap (Geofabrik `europe/france`, 5.1 GB).

## 4. What didn't work

- insee.fr downloads don't resume (`curl -C -` produced a truncated grid zip once; downloaded
  again whole). `fetch` downloads whole files, so the build is not affected.
- Five feeds on two dead hosts add about 12 minutes of connect timeouts to a transit build.
- Bien'ici's link could not be verified without a browser (see decision 8).
- `geofabrik("europe/france")` was not fetched and no OSM-dependent step was run, so
  `home`, the admin levels and the address search are untested against the extract.
- The 26 million addresses have not been through `read_points` in full: memory at that size is
  for the lead to watch when geocode runs.
