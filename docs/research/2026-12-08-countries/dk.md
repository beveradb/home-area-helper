# Denmark (`dk`): data sources, researched 2026-12-08

Everything below was fetched in this session with curl / WebFetch / WebSearch unless marked
**unverified**. No browser, no paid API. Scratch files: `docs/research/2026-12-08-countries/dk/`.

**The headline:** Denmark's open-data plumbing changed in 2026. **DAWA (`api.dataforsyningen.dk`)
closed on 1 October 2026** and now answers `401 Unauthorized` to everything. The official address
register (DAR) and the parish boundaries (DAGI) now live only on Datafordeleren, where every file
download needs a **free account and an API key**. No keyless official download of either was found.
OpenStreetMap carries the whole address register (a bot syncs it daily), so addresses and postcodes
are fine without a key; **parish boundaries are the one thing that needs the key**.

---

## 1. Neighbourhood measure

### 1a. No published small-area deprivation index

None found. Statistics Denmark (DST) publishes no deprivation index. The government's list of
"udsatte boligområder" / "parallelsamfund" covers a few dozen housing estates and its criteria
include the share of residents of non-Western origin (a protected characteristic): **note only, not
usable, not fetched (unverified)**.

### 1b. Ingredients: DST StatBank tables at parish (sogn) level

API: `https://api.statbank.dk/v1` (keyless, no registration). Table list fetched:
`https://api.statbank.dk/v1/tables?lang=en&format=JSON` (2,317 tables). Every table with a `parish`
variable was listed; these are the useful ones:

| Table | Content | Variables (ids) | Years | Use |
|---|---|---|---|---|
| **KMSTA005** | Population 15+ by socioeconomic status | `SOGN` (2,299), `SOCIO` (001 Employed, 002 Unemployed, 003 Outside the labour force, 004 Not stated), `FKMED` (F/U church member), `Tid` | 2016–2025 | **employment / unemployment** |
| **KMST007A** | Population 15+ by highest education completed | `SOGN`, `UDDANNELSEF` (H10 Primary, H20 Upper secondary, H30 Vocational, H35 Qualifying, H40 Short-cycle higher, H50 Vocational bachelor, H60 Bachelor, H70 Master, H80 PhD, H90 Not stated), `FKMED`, `Tid` | 2015–2025 | **education** |
| KMSTA009 | Population 15+ by commuting (night population, in, out, day population) | `SOGN`, `PENDLING`, `FKMED`, `Tid` | 2016–2025 | context only |
| SOGN1 | Population 1 January by sex and single year of age | `SOGN`, `KØN`, `ALDER` (126), `Tid` | 2010–2026 | population denominator (age itself is protected) |
| KMSTA001 | Population by **ancestry** and church membership | | 2008–2026 | **protected: do not use** |
| KM1, KM5, KMGALDER, KMSTA003, KM2–KM4 | church membership, age, births/deaths, ceremonies | | | not useful (religion, age: protected) |

**There is no income table at parish level**, and none at postcode level either (POSTNR1/POSTNR2
are population by sex and age for 1,063 postcodes). Income, poverty, crime, health and housing are
published by municipality (98 areas) only: too coarse.

Real queries run (CSV, keyless, one GET each):
- `https://api.statbank.dk/v1/data/KMSTA005/CSV?lang=en&SOGN=*&SOCIO=*&FKMED=*&Tid=2025` → 200,
  1.66 MB, 18,392 rows, columns `SOGN;SOCIO;FKMED;TID;INDHOLD` (semicolon, UTF-8 with BOM; `SOGN` is
  "7001 Vor Frue (København Municipality)": the first four digits are the sognekode).
- `https://api.statbank.dk/v1/data/KMST007A/CSV?lang=en&SOGN=*&UDDANNELSEF=*&FKMED=*&Tid=2025` →
  200, 4.76 MB, 45,980 rows.
- Table metadata: `https://api.statbank.dk/v1/tableinfo/KMSTA005?lang=en&format=JSON` (KMSTA005
  updated 2026-02-27, KMST007A 2026-05-01: yearly).

What the 2025 KMSTA005 file holds: 2,299 parish codes, of which **195 are zero (abolished or merged
parishes kept in the code list), so about 2,104 live parishes**; 5,061,253 people aged 15+;
3,111,684 employed; 78,046 unemployed. Parish size (15+): median 766, 10th percentile 86, 90th
6,824, largest 39,481; 398 parishes have fewer than 200 adults. So parishes are neighbourhood-sized
in the countryside and small towns but **coarse in the cities** (several of 20,000–40,000), and
tiny ones will be noisy.

Shape of the data: counts (not scores, ranks or deciles). An own index would be built the `acs.py`
way: standardise, equal weights, rank, 10 = least deprived.

Protected characteristics:
- `FKMED` (member of the National Church) splits every parish table: it is **religion**. Always sum
  over F and U; never use it as an ingredient.
- KMSTA001 (ancestry: Danish origin, immigrants, descendants): **immigration/ethnicity, leave out**.
- SOGN1 and KMGALDER (age): protected; use only as a denominator.
- "Outside the labour force" (SOCIO 003) is mostly pensioners and students, so it tracks age: prefer
  unemployed ÷ (employed + unemployed) over an employment rate of everyone 15+.
- Education of everyone 15+ also leans on age (older people have less schooling, students are
  mid-way): usable, with that caveat.
- Clean ingredients, then: **unemployment share of the labour force (KMSTA005)** and **education
  (KMST007A: share with primary only, share with higher education H40–H80)**. That is a thin,
  two-ingredient index with no income: say so honestly and don't call it a deprivation index.

Licence (read on DST's page `https://www.dst.dk/en/presse/kildeangivelse`, 200): "All statistics on
Statistikbanken.dk and the website dst.dk can be used free of charge commercially as well as
non-commercially. It is, however, required to indicate the source. This corresponds to the license
known as Creative Commons, CC 4.0 BY". Derived figures must be labelled as own calculations
(search result of the same page; logo not to be used).

### 1c. Anything finer

- **DST kvadratnet (100 m / 1 km / 10 km grid statistics): paid.** Product page
  `https://www.dst.dk/en/TilSalg/produkter/geodata/kvadratnet` (200): ordered by form, DST makes an
  offer and contract; cells under 50–150 households are merged. Not open.
- "KOMGEO": nothing open found under that name (**not found**).
- Nothing else open below municipality was found (commercial segmentations such as Geomatic's
  exist: not looked at).

### 1d. Boundaries for parishes (DAGI `Sogneinddeling`): **API key needed**

- Official source: **DAGI Fildownload on Datafordeleren**,
  `https://datafordeler.dk/dataoversigt/danmarks-administrative-geografiske-inddeling-dagi/dagi-fildownload/`
  (200). Page says: access "API-key~OAuth"; formats JSON, GPKG, GML, CSV; entities include
  `Sogneinddeling`, `Kommuneinddeling`, `Postnummerinddeling`, `Regionsinddeling`. You must "logge på
  Datafordelerens Administration, oprette en bruger og et IT-system med tilhørende API key"; a user is
  created "med MitID eller e-mail/adgangskode" (so an e-mail sign-up works, no MitID needed).
- Probed without a key: `https://api.datafordeler.dk/FileDownloads/GetFile?Register=DAR&type=current&LatestTotalDump=true&format=csv`
  → **401**; `https://api.datafordeler.dk/FileDownloads/GetAvailableFileDownloads?Register=DAR` → 401
  (URL forms taken from search results of Datafordeler's guides; the exact DAGI file URL is
  **unverified** until someone has a key).
- Old keyless routes, all dead: `https://api.dataforsyningen.dk/sogne?format=geojson` → **401**
  (DAWA closed); `https://services.datafordeler.dk/DAGIM/DAGI_10MULTIGEOM_GMLSFP/1.0.0/WFS` → 503
  "deliberately (and temporarily) taken out of service"; `https://wfs.datafordeler.dk/DAGI/DAGI_10MULTIGEOM_WFS/1.0.0/WFS` → 401.
- Join column: `sognekode` (4 digits) = the first four characters of StatBank's `SOGN` label.
  CRS: Danish basic data is ETRS89 / UTM 32N (EPSG:25832) (the DAR service returned UTM 32
  coordinates; the DAGI file itself was not inspected). Size: unknown (not downloadable here).
- Licence: CC BY 4.0. Datafordeler's terms page
  (`https://datafordeler.dk/vejledning/brugervilkaar/danmarks-adresseregister-dar/`): "CC BY 4.0
  licens gælder for frie grunddata … Du skal kreditere Danmarks Meteorologiske Institut, Kort og
  Grunddata på et passende sted." The DAGI page names Klimadatastyrelsen as rights holder; the
  DAGI/geodata terms page (`https://datafordeler.dk/vejledning/brugervilkaar/dmikg-geografiske-data/`,
  200) was fetched but not read in detail.
- **Keyless substitutes found, none good:**
  - OSM has **no parish boundaries** for Denmark (taginfo, `boundary=*` values: no `civil_parish`
    or religious boundaries; admin levels are 2, 4, 7 only).
  - CRAN package `dagirlite` 0.1.0 (`https://cran.r-project.org/src/contrib/dagirlite_0.1.0.tar.gz`,
    200, 4.4 MB, MIT, published 2021-09-14): simplified DAGI parishes (2,141 per its docs) as R
    `.rdata`. Five years old (parishes merge every year) and simplified: a last resort only.
  - DigDag (`https://digdag.dk/`, Rigsarkivet's historical atlas): running in a limited form, no
    downloads offered.
  - A workaround that needs no boundary file: every DAR house number carries its parish
    (`sogneinddeling.sognekode`, seen in the old DAR REST service below), so parish polygons could
    be dissolved from address points. But the DAR file needs the same API key, and the old keyless
    REST service closes on 15 January 2027.

**So the index needs one decision from the owner: create a free Datafordeler account (e-mail and
password) and an API key.** With it, DAGI parishes (and DAR) are scriptable downloads.

---

## 2. Addresses

- **DAR (Danmarks Adresseregister)** is the national register, CC BY 4.0 (terms quoted above).
- **DAWA is closed.** Dataforsyningen's news item
  `https://dataforsyningen.dk/news/distribution-af-registre-fra-dawa-lukker` (dated 12.06.26):
  DAGI, Matriklen and GeoDanmark data stopped updating on 30 June 2026 and "Alle services lukker
  1. oktober 2026". Confirmed: `https://api.dataforsyningen.dk/adgangsadresser?format=csv&struktur=mini&per_side=3`,
  `/postnumre`, `/autocomplete`, `/sogne` all → **401** `www-authenticate: Bearer error="invalid_token"`.
  `dawadocs.dataforsyningen.dk` and `dawa.aws.dk` no longer resolve. The replacement for address
  autocomplete is "Adressevælgeren" (needs a Dataforsyningen token; keys made under a personal
  account live 14 days since 30 November 2026, per
  `https://dataforsyningen.dk/news/api-ngler-og-organisationer-p-dataforsyningens-nye-driftsplatform`).
- **DAR on Datafordeleren:** file download and GraphQL
  (`https://datafordeler.dk/dataoversigt/danmarks-adresseregister-dar/dar-graphql/`, 200) both need
  the API key (401 without). Account: MitID Erhverv or an e-mail user
  (`https://datafordeler.dk/vejledning/brugeradgang/brugeroprettelse/`).
- **An old keyless service still answers, but is about to close:**
  `https://services.datafordeler.dk/DAR/DAR/3.0.0/rest/husnummer?pagesize=1` → 200 JSON without any
  credentials (fields: `adgangsadressebetegnelse` "Hospitalsringen 68, 5260 Odense S",
  `husnummertekst`, `navngivenVej.vejnavn`, `kommuneinddeling.kommunekode`,
  `sogneinddeling.sognekode`, `afstemningsområde`, ids; geometry in UTM 32). `/adresse` and
  `/postnummer?postnr=8000` also 200. Datafordeler's parallel running of the old platform ends
  **15 January 2027** (Klimadatastyrelsen notice of 2026-06-25, from search results; the notice page
  itself returned 429). Not something to build on.
- **Recommended, keyless: OpenStreetMap.** Denmark's OSM addresses are the official register: the
  `autoAWS` bot synchronises every Danish address daily, and it was moved from DAWA to
  Datafordeler's GraphQL in October 2026 (OSM wiki `AutoAWS`, raw page fetched: "deployed v2.1.4 on
  2026-10-18"). Taginfo for the Denmark extract (data to 2026-11-30):
  `addr:housenumber` 2,616,196 (2,616,034 nodes), `osak:identifier` (the DAR id) 2,615,992,
  `addr:street` 2,616,196 (51,395 distinct), `addr:postcode` 2,616,184 (1,094 distinct),
  `addr:city` 2,616,184, `addr:municipality` 2,616,028. That is in effect 100% of access addresses
  (house numbers); OSM holds no floor/door units, which the search doesn't need. ODbL.
  The total was not checked against a DAR count (no key).
- Answer key: with OSM addresses in the index, hold out whole municipalities
  (`addr:municipality` is on every node), as the Netherlands does with the BAG.

---

## 3. Postcodes

- Format: **4 digits** (0800–9990), written before the town: "8000 Aarhus C". About 1,060–1,090 in
  use (DST's POSTNR1 has 1,063; OSM addresses have 1,094 distinct; GeoNames 1,159 including
  Copenhagen's per-street codes and special ones).
- National file: DAWA's `postnumre` (centroids, polygons) is gone (401). DAGI
  `Postnummerinddeling` polygons are on Datafordeleren (API key). PostNord's postcode-file page
  `https://www.postnord.dk/kundeservice/kundeservice-erhverv/om-postnumre/postnummerkort-postnummerfiler/`
  → 403 to curl (not pursued).
- **Recommended: build postcode points from the OSM addresses** (the middle of each postcode's
  addresses, as `build_nl_postcodes` does from the BAG): every address node has `addr:postcode`.
- Fallback: GeoNames `https://download.geonames.org/export/zip/DK.zip` (200, 17 kB): `DK.txt`,
  1,159 rows, 1,159 distinct full 4-digit codes, every row with coordinates (accuracy 1, 4 or 6),
  columns as usual (country, code, place, region, …, lat, lon, accuracy). CC BY 4.0.

---

## 4. Public transport (GTFS)

- **National feed: Rejseplanen**, `https://www.rejseplanen.info/labs/GTFS.zip`: keyless, no
  registration, 200, **53.4 MB** zipped (last-modified 2026-11-30). Downloaded and read:
  `stop_times.txt` 228 MB, `shapes.txt` 108 MB, 166,318 trips, 36,310 stops, service
  2026-11-30 to 2027-02-24 (about 12 weeks ahead: refetch monthly), `agency_timezone`
  Europe/Copenhagen. **26 agencies:** DSB, DSB S-tog, Metroselskabet, Movia, Midttrafik, NT,
  Sydtrafik, FYNBUS, Bornholms Trafik (BAT), Lokaltog, Odense Letbane, Hovedstadens Letbane,
  Mols-Linien, island ferries (Ærø, Samsø, Fanø, Svendborg), Skånetrafiken, Snälltåget, Thinggaard
  Express, and a Greenland bus company (Nuup Bussii). Route types: 1,397 bus (3), 157 extended 715
  (demand-responsive bus), 32 rail (2), 7 rail 109 (suburban), 7 bus 700, 13 ferry (4), 4 tram (0),
  4 metro (1). No agency is named Arriva or GoCollective (the regional train operators): their
  trains may sit under the traffic companies or DSB; **check a Jutland regional line when building**.
  Stops reach lat 47.3–64.2, lon −51.7–18.1 (international trains, Greenland): clip to the bbox.
  Extended route types (109, 700, 715) need mapping.
  Licence: not in the feed (`attributions.txt`: Rejseplanen, producer). Rejseplanen Labs' help
  centre says "Adgang til Rejseplanens data sker under Creative Commons BY 4.0 licens" and "Use it –
  don't abuse it!" (**from a search-result snippet of `labs.rejseplanen.dk/hc/da/articles/21553298043165`;
  the page itself is behind a Cloudflare check: unverified by direct fetch**). The Mobility Database
  lists no licence for it.
- **Mobility Database** (`https://files.mobilitydatabase.org/feeds_v2.csv`, 200, 3.2 MB): for
  `DK`, **one active GTFS schedule feed** (`mdb-1292`, Rejseplanen "Denmark Aggregate", the URL
  above, no authentication); `mdb-3264` Kombardo Expressen (via Samtrafiken, needs a key) is
  inactive; `mdb-1075` is a mis-tagged German feed (deprecated). The rest are bike/scooter GBFS
  feeds (Donkey Republic, Dott).
- **FlixBus:** `https://gtfs.gis.flix.tech/gtfs_generic_eu.zip` → 200, 34.5 MB, last-modified
  2026-12-06, keyless (the Europe-wide feed; filter to Danish stops). Licence not stated at the URL.
- Kombardo Expressen (long-distance coaches) is not in Rejseplanen's agency list: a gap, small.

---

## 5. Homes

Probes: plain curl, a browser-like User-Agent, a handful of spaced requests per site, stopped at
the first refusal.

### Rung 1: official API with a free tier
None found (not searched exhaustively). Boligsiden's API below is the site's own, undocumented.

### Rung 2: search endpoints that take an area

| Portal | Channel | What happened |
|---|---|---|
| **Boligsiden** (`api.boligsiden.dk`), the estate agents' national portal | **sale** | **Works, keyless, takes a polygon.** `GET https://api.boligsiden.dk/search/cases?per_page=3` → 200 JSON, `totalHits` 41,634 (all Denmark). `…/search/cases?per_page=3&polygon=10.36,55.38|10.42,55.38|10.42,55.41|10.36,55.41|10.36,55.38` (**lon,lat pairs joined with `|`**, URL-encoded `%7C`) → 200, `totalHits` **218**, all in Odense C inside the box. `municipalities=Odense&addressTypes=villa` → 422 hits. An unknown parameter is ignored silently (`mapBounds=` returned all 41,635), so always check `totalHits`. Each case: `coordinates {lat, lon, type: EPSG4326}`, `address` (`roadName`, `houseNumber`, `zipCode`, `cityName`, `municipality`), `priceCash`, `housingArea`, `lotArea`, `numberOfRooms`, `yearBuilt`, `energyLabel`, `addressType` (villa, …), `daysOnMarket`, `images[].imageSources[].url` (on `images.boligsiden.dk`), `realtor.name`, `slug`, `caseID`. Then a 4th path guess (`/search/rentals`) → **403 Cloudflare "Just a moment..."**: stopped there. Whether that was the unknown path or the start of a block is unknown: re-probe gently from hf2. Boligsiden's website (`www.boligsiden.dk/tilsalg/...`) → 403 Cloudflare challenge on the first request. Sale only. |
| **Findboliger.dk** | **rent** | `https://findboliger.dk/lejebolig/odense` → 200, server-rendered (Next.js), title "Lejebolig i Odense ➤ 435 ledige". The page carries **JSON-LD `RealEstateListing` items with `streetAddress`, `geo.latitude/longitude`, `price` (DKK), `floorSize`, `numberOfBedrooms`, image, URL**. Searches are by city/municipality slug (`/lejebolig/<slug>`; slugs like `odense`, `kobenhavn`, `copenhagen-municipality-1572` seen in the page data), not by polygon: fetch the municipalities the area touches and filter by the coordinates. Its robots text disallows `/ads-map/` (a map view exists; not probed). |
| **Lejebolig.dk** | rent | `https://www.lejebolig.dk/lejeboliger/odense` → 200 HTML, "501 ledige", per-postcode pages (`/lejeboliger/fyn/…/5000-odense-c`). Cards show only type, district, rent, m²; newest listings and addresses are locked behind a free login; no coordinates. Poor for a map. |
| **BoligPortal** (the biggest rental portal) | rent | `https://www.boligportal.dk/lejeboliger/odense/` → **403** (Cloudflare block page). Stopped. |
| **Boliga** | sale | `https://api.boliga.dk/api/v2/search/results?…latMin…` → **403** Cloudflare challenge; `https://www.boliga.dk/resultat?…` → 403. Stopped. |
| Boligzonen | rent | `https://boligzonen.dk/lejebolig/odense` → 403 Cloudflare. Stopped. |
| EDC, home.dk (agent chains) | sale (EDC some rent) | pages fetch (200); see rung 3 for EDC. Not analysed as scrape sources. |

So: **sale from Boligsiden's API with the polygon; rent from Findboliger's pages** (smaller than
BoligPortal, which is blocked). Getting round BoligPortal's or Boliga's Cloudflare would need the
owner's explicit yes.

### Rung 3: links that carry the drawn area

- **EDC** (largest agent chain; its own listings only): the search page reads a drawn area from the
  URL. Verified **in EDC's own JS** (`https://www.edc.dk/assets/polygonSerialization.f13cee34.js`,
  imported by `CaseSearch.185023e1.js`; page config has `"polygonSearchEnabled":true` and UI strings
  "Tegn et område"): parameter name **`polygon`**, value = **`lat,lon,lat,lon,…`** comma-joined, at
  least 3 points, the closing point left off (the parser closes the ring). Template:
  `https://www.edc.dk/soeg/?polygon={lat1},{lon1},{lat2},{lon2},…`. A fetch of
  `https://www.edc.dk/soeg/?polygon=55.38,10.36,55.38,10.42,55.41,10.42,55.41,10.36` returned 200
  but results render client-side, so **the result set was not confirmed: test once by hand in a
  normal browser**. (`n-omr` in the same config is a different thing: a named "Nærområde".)
- **Boligsiden's website:** it very probably takes the same `polygon` as its API, but the site is
  behind a Cloudflare challenge and no documentation was found: **unverified**; check by hand.
- BoligPortal, Boliga: not checkable (blocked).

### Rung 4: rough links (place or box)

- Boligsiden: `https://www.boligsiden.dk/kommune/{slug}/tilsalg` and `/tilsalg?page=2` (from
  third-party scraper docs: **unverified**, site blocked).
- Findboliger: `https://findboliger.dk/lejebolig/{city-slug}` (verified, 200, listings for that city).
- Lejebolig.dk: `https://www.lejebolig.dk/lejeboliger/{city}` (verified; `/lejebolig/odense`
  redirects there).
- No lat/lon+radius or bbox URL template was verified on any portal.

---

## 6. OSM specifics

- **Extract:** Geofabrik `https://download.geofabrik.de/europe/denmark-latest.osm.pbf` (redirects to
  the dated file; **499 MB**, `Content-Length: 499161748`, 2026-12-08). openstreetmap.fr
  `https://download.openstreetmap.fr/extracts/europe/denmark-latest.osm.pbf` (200, **550 MB**,
  2026-12-07). Check whether the extract includes the Faroes (Geofabrik's Denmark does not include
  Greenland; clip to the bbox either way).
- **admin_level** (OSM wiki `Template:Admin_level`, raw): **4 = Regioner** (5), **7 = Kommuner**
  (98), 9 = Christiansø administration; 3, 5, 6, 8 unused. Taginfo agrees (7: 117 relations,
  4: 9). OSM names are "Hedensted Kommune", "Region Midtjylland". Danes write an address as
  "Street 1, 8722 Hedensted": the postcode and postal town, not the municipality or region. For
  `AdminAreas` use `(2, 4, 7)`, show level 7 (strip " Kommune"), `home="Danmark"`.
- **Speed limits** (OSM wiki "Default speed limits", DK rows; taginfo): urban 50, rural 80,
  motorroad (motortrafikvej) 80, motorway 130 (many signed 110), living street 15, cycle street 30;
  km/h. `source:maxspeed` values in the extract: `DK:urban` 62,037, `DK:rural` 29,033,
  `DK:motorway` 1,169, `DK:zone:40` 2,172, `DK:zone:30` 412, `DK:zone40`, `DK:zone30`, `sign`
  32,942; `maxspeed:type` has the same vocabulary (2,800 `DK:urban`). Explicit `maxspeed` is
  mostly numeric (50: 84,539; 80: 34,283; 60; 40; 70; 110; 130).
- **Time zone:** Europe/Copenhagen (as in the GTFS).
- **Street words:** `vej` (road), `gade` (street), `allé`/`alle`, `plads` (square), `stræde`,
  `vænge`, `boulevard`, `torv`, `sti`, `park`, `have`, `bakke`, `toft`, `gård`/`gården`, `parken`,
  `vangen`, `stien`, `kaj`, `bro`. Usually **one word with the name** ("Hovedgaden",
  "Nørrebrogade", "Åsumvej", "Hospitalsringen") and often in the definite form (-gaden, -vejen),
  but also two words ("Søndre Boulevard", "Dalumgårds Allé"). Abbreviations people type: "Boulevard"
  → "Blvd."/"Boul.", "Allé" → "Alle" (no accent), "Sankt" → "Skt."/"Sct.", "Nørre/Søndre/Vester/Øster"
  → "Nr./Sdr./Vr./Ør.", "Gammel" → "Gl.", "Ny" stays. Fold æ/ø/å and their transliterations
  (ae/oe/aa: "Aarhus"/"Århus", "Aabenraa"). (Word list from knowledge and from addresses seen in
  this session, not from a reference page.)
- **Number after the street:** "Hovedgaden 1", letters attached ("667B", "38C"), then floor and
  door: "2. tv" (venstre), "th" (højre), "mf" (midtfor), "st." (stuen, ground floor), "kl."
  (kælder), or a door number ("3. 2"). Then postcode and town: "Åsumvej 667B, 5240 Odense NØ".
  Postal towns carry compass or letter suffixes ("Odense C", "Odense NØ", "København K", "Aarhus N").
  Supplementary town names (`supplerende bynavn`) can sit on a line between street and postcode.
- Country names to strip: "Danmark", "Denmark", "DK".

---

## 7. Bounding box and sanity places

- **bbox `[7.9, 54.5, 15.3, 57.8]`** (west, south, east, north): Jutland, the islands, Skagen
  (57.75 N), Gedser (54.56 N), Blåvand (8.07 E), Bornholm and Christiansø (15.19 E). Leaves out
  the Faroes and Greenland. It takes in a strip of Schleswig-Holstein and Skåne (Malmö): expected.
- Sanity places (coordinates from Nominatim in this session):
  1. København (city): 55.6761, 12.5686
  2. Aarhus (city): 56.1496, 10.2134
  3. Danmarks Tekniske Universitet, Kongens Lyngby (university): 55.7854, 12.5202
  4. Skagen (small town, Frederikshavn Kommune, 9990): 57.7260, 10.5845
  5. Postcode **5000** (Odense C): about 55.3997, 10.3852

---

## What is missing / open questions

1. **Parish boundaries need a Datafordeler API key** (free account, e-mail sign-up). Without it
   there is no current boundary file and so no neighbourhood layer. This is the blocker.
2. **No income (or crime, health, housing) below municipality** in open data: the index would rest
   on unemployment and education only, and parishes are coarse in the big cities.
3. Rejseplanen's GTFS licence read only from a search snippet (CC BY 4.0).
4. Rentals: BoligPortal (the main portal) blocks automated fetches; Findboliger is the workable
   source. Boligsiden's API gave one 403 on an unknown path after four good answers.
5. EDC's polygon link and any Boligsiden website polygon link need one manual browser check.
6. Arriva/GoCollective trains: confirm they are in Rejseplanen's feed.

## Difficulty: **medium**

Easy parts: OSM gives roads and a complete, officially sourced address set with postcodes; one
keyless national GTFS; a keyless JSON API for homes for sale that takes a polygon. Hard parts: no
deprivation index and only two usable small-area ingredients (no income); the boundaries for those
areas sit behind an API key since DAWA closed; rentals come from a second-tier portal.
