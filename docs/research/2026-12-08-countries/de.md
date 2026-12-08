# Germany (`de`): data sources, researched 2026-12-08

Everything marked "verified" was fetched in this session with curl (HEAD, ranged GET or full
download) or WebFetch. "Unverified" means recalled or seen only in a search result. Downloads
looked at are under `docs/research/2026-12-08-countries/de/`.

Overall: **medium-hard**. Transit, OSM, postcodes and boundaries are easy. Addresses are better
than the brief assumed (open official house coordinates for 15 of 16 Länder, in 15 separate
files). The neighbourhood measure is the hard part: Germany has no official small-area
deprivation index and no small-area income data; the only official index (GISD) is flat inside
every big city. Homes: the two big portals both bot-check plain fetches.

## 1. Neighbourhood measure

### 1a. GISD (German Index of Socioeconomic Deprivation), Robert Koch-Institut — official, but too coarse in cities

- Repo: `https://github.com/robert-koch-institut/German_Index_of_Socioeconomic_Deprivation_GISD`
  (verified via the GitHub API). Current release "GISD Release 2026 v0.1", data to **2023**.
- File: `https://raw.githubusercontent.com/robert-koch-institut/German_Index_of_Socioeconomic_Deprivation_GISD/main/GISD_Bund.tsv`
  (verified, downloaded: 32.9 MB, TSV, UTF-8). Also `GISD_Bundesland.tsv` (18.5 MB, scores
  normalised within each Land: not comparable across Länder; excludes Berlin, Hamburg, Bremen)
  and `GISD_Release_aktuell/00_GISD_Bund.xlsx` (24 MB).
- Columns: `region_type, region_id, region_name, year, gisd_score, gisd_5, gisd_10, gisd_k`.
  `gisd_score` 0 (least deprived) to 1 (most deprived); `gisd_5` quintile, `gisd_10` decile
  (**higher = more deprived**), `gisd_k` 1/2/3 (lowest quintile / middle three / highest).
  Years 1998-2023, all in one file: filter `year == 2023` and `region_type`.
- Rows for 2023 by `region_type` (counted): Gemeinde 10,775 (`region_id` = 8-digit AGS, e.g.
  `01001000`); Gemeindeverband 4,391 (9-digit); Kreis 400 (5-digit); Raumordnungsregion 96;
  NUTS2 38; **PLZ_5 8,168**; PLZ_4 3,119; PLZ_3 671; PLZ_2 95.
- Licence (from the repo's Readme, "Lizenz"): **CC BY 4.0**, credit Robert Koch-Institut.
- Ingredients (Readme table): education (employees with a degree; employees without a
  vocational qualification; school leavers without a certificate), employment (unemployment;
  employment rate; gross wage), income (income tax per head; household net income; debtor rate
  from Creditreform's Schuldneratlas). Three sub-scores by PCA, each about a third. **No
  ingredient is a protected characteristic.** Only three of the nine are measured at Gemeinde
  level (unemployment, employment rate, income tax); the other six are Kreis values.
- **The problem, measured:** the index is built at Gemeinde level and the PLZ values are
  population-weighted from Gemeinden. Berlin, Hamburg and Munich are one Gemeinde each, so every
  postcode inside them has the city's value: of Berlin's 191 PLZ_5 rows, all have score
  0.4952x; of Munich's 75, all 0.071x. The Readme says the same: "Innerhalb der Stadtstaaten
  kann bisher nicht regional differenziert werden." GISD tells Starnberg from Duisburg, and one
  village from the next; it cannot tell Neukölln from Zehlendorf.
- Sub-scores (education / employment / income) are not in the published files, only the total.
- Use: a clean, citable **between-municipality** layer. Median Gemeinde is small (10,775 for 83 M
  people, but half the population lives in the few hundred largest).

### 1b. Zensus 2022 grid (Statistische Ämter des Bundes und der Länder) — the only national small-area data

- Page: `https://www.zensus2022.de/DE/Ergebnisse-des-Zensus/_inhalt.html` (verified; all links
  below scraped from it). Files at `https://www.destatis.de/static/DE/zensus/gitterdaten/<name>.zip`.
  Each zip has three CSVs (10 km, 1 km, 100 m grid; `;` separated, decimal comma, UTF-8) and an
  Excel description. Census day 15 May 2022. Server sends no Content-Length; sizes below are
  what was downloaded.
- Licence (the page): "zur freien Nutzung (mit Namensnennung) als OpenData"; the geodata
  section names **Datenlizenz Deutschland – Namensnennung – Version 2.0** (dl-de/by-2-0).
  Credit: "© Statistische Ämter des Bundes und der Länder, 2024/2025".
- Cell id: `GITTER_ID_1km` like `CRS3035RES1000mN2691000E4341000`, `GITTER_ID_100m` like
  `CRS3035RES100mN2691700E4341100`; plus `x_mp_*`, `y_mp_*` = cell midpoint in **EPSG:3035**
  (ETRS89-LAEA). No boundary file needed: a cell is the square around its midpoint (the id gives
  the south-west corner). A grid shapefile exists too (`Shapefile_Zensus2022.zip` is actually
  the Gemeinde/Kreis boundaries at census date; verified 200).
- Disclosure control: cell-key method (small perturbations); values on fewer than a threshold of
  cases are blank ("–"); `werterlaeuternde_Zeichen = KLAMMERN` marks values of limited
  reliability.
- Downloaded and counted (population from `Zensus2022_Bevoelkerungszahl.zip`, 18.5 MB,
  column `Einwohner`: 210,556 populated 1 km cells, 3,088,037 populated 100 m cells, 82.7 M people):

| Topic (zip name) | Zip | Value column | 1 km: cells with a value / share of population | 100 m: cells / share of population | 1 km p10 / median / p90 |
|---|---|---|---|---|---|
| Average net cold rent per m² (`Zensus2022_Durchschn_Nettokaltmiete`) | 9.4 MB | `durchschnMieteQM` (€/m²) | 136,024 / **98.1%** | 1,287,342 / 73.9% | 4.10 / 5.69 / 8.11 |
| Ownership rate (`Eigentuemerquote_in_Gitterzellen`) | 17.0 MB | `Eigentuemerquote` (%) | 184,818 / 99.6% | 2,125,385 / 80.0% | 43 / 73 / 100 |
| Vacancy rate (`Leerstandsquote_in_Gitterzellen`) | 15.5 MB | `Leerstandsquote` (%) | 91,775 / 93.3% | 265,235 / 20.6% | 2.2 / 5.4 / 15.8 |
| Market-active vacancy (`Marktaktive_Leerstandsquote_in_Gitterzellen`) | 14.9 MB | `marktaktive_Leerstandsquote` | same row count as vacancy | | not computed |
| Living space per resident (`Durchschnittliche_Wohnflaeche_je_Bewohner_in_Gitterzellen`) | 19.3 MB | `durchschnFlaechejeBew` (m²) | 196,261 / 99.9% | 2,554,606 / 96.4% | 49 / 63 / 80 |

- Other grid topics on the page (URLs verified present in the page, not downloaded): rent by
  building age and flat size, rent + number of flats, flat size, rooms, building type/size,
  building age, heating type and energy source, building ownership form
  (`Gebaeude_nach_Eigentumsform_100mGitter.zip`: private persons / housing companies /
  municipal / co-operative: possibly useful, unexamined).
- **Leave out (protected characteristics), all offered as grids:** age groups, average age,
  share under 18 / over 65, foreigners' share (`Auslaenderanteil*`), nationality
  (`Staatsangehoerigkeit*`), country of birth (`Geburtsland`), religion (`Religion.zip`),
  marital status (`Familienstand`), household/family type, family size, senior households.
  Average household size (`Durchschnittliche_Haushaltsgroesse`) is family status by proxy: leave out.
- **What is not in the grid at all:** income, unemployment, education, occupation. The 2022
  census took those from a 10% household sample; they are published only for Gemeinden of
  10,000+ (`Regionaltabelle_Bildung_Erwerbstaetigkeit.xlsx`, verified 200, not opened). So no
  grid ingredient measures deprivation directly.
- **Which are clean and useful:** rent per m² is the strongest single signal inside a city
  (it is what people pay to live there) and covers 98% of people at 1 km. But it measures price,
  not deprivation, and it follows the regional market (Munich's cheapest cell costs more than
  Chemnitz's dearest), so it must be ranked within a housing-market area (Kreis, or the travel
  box), not nationally. Vacancy is a decline signal in the east and rural areas but is suppressed
  for 80% of people at 100 m; usable at 1 km only. Ownership rate and space per person mostly
  measure urban vs suburban: weak as "better area" and would bias toward suburbs; I would not use them.

### 1c. Recommendation

An **own index, honestly named** (the `acs.py` pattern), on the **1 km Zensus grid** (about
196,000 valued cells; a 1 km cell in a city holds 5,000-15,000 people, in the country a few
hundred; the 100 m rent grid can sharpen cities, where it covers most people):

1. GISD 2023 Gemeinde score (official, clean, CC BY) for the municipality the cell is in, and
2. the cell's rent per m² ranked within its Kreis (and vacancy at 1 km where present),

shown as deciles with 10 = best. This needs the owner's decision: it is a price-based proxy,
not a deprivation index, and in big cities the second term is the only thing that varies.
Alternative: ship GISD by Gemeinde alone (official, simple) and accept flat cities.

Validation keys (city extras, both verified): **Berlin Monitoring Soziale Stadtentwicklung 2025**,
WFS `https://gdi.berlin.de/services/wfs/mss_2025` (layers `mss2025_indizes_542`,
`mss2025_indexind_542`, `mss2025_kontextind_542`; 542 Planungsräume of about 7,000 people;
EPSG:25833; properties `plr_id, plr_name, ew, si_n` (status index class 1-4), `di_n` (dynamics),
`sdi_n`; licence in the capabilities: **Datenlizenz Deutschland – Zero – 2.0**). Its index
indicators are unemployment, transfer receipt and child poverty (the last is age-linked: check
before using as more than a validation key). **Hamburg Sozialmonitoring**: 270 hits on
`suche.transparenz.hamburg.de` (CKAN API verified), yearly reports as PDF, dl-de/by-2-0; a data
table per Statistisches Gebiet was not located in this session.

Not usable: **BBSR Innerstädtische Raumbeobachtung** (district data for about 55 cities: usage
restricted, no cartographic display allowed, per a BBSR paper found by search; no open download
found). **INKAR** (BBSR) is open but stops at Gemeinde/Gemeindeverband. infas360 / microm /
GfK purchasing power: commercial.

### 1d. Boundaries

- Grid cells: none needed (see 1b).
- **BKG VG250** (Gemeinden, Kreise, Länder), directory listing verified:
  `https://daten.gdz.bkg.bund.de/produkte/vg/vg250_ebenen_0101/aktuell/vg250_01-01.utm32s.gpkg.ebenen.zip`
  (70.6 MB, GeoPackage, EPSG:25832, state 1 Jan 2026, modified 2026-07-21); also
  `.utm32s.shape.ebenen.zip` (67.4 MB), `.gk3.shape…`, `.tm32.shape…`. The version with
  population, state 31 Dec:
  `https://daten.gdz.bkg.bund.de/produkte/vg/vg250-ew_ebenen_1231/aktuell/vg250-ew_12-31.utm32s.gpkg.ebenen.zip`
  (70.7 MB; this is the one GISD itself uses, Gebietsstand 31.12.2023: take the matching year
  from the product's archive folder if `aktuell` has moved on). Layer `VG250_GEM`, join column
  `AGS` (8 digits) to GISD `region_id` (layer and column names from memory: unverified, the zip
  was not opened). Licence: dl-de/by-2-0, "© GeoBasis-DE / BKG (year)" (unverified this
  session; BKG's standard open-data terms).
- Postcode polygons: see 3.

## 2. Addresses

No national open register (BKG's "Hauskoordinaten Deutschland" / "Georeferenzierte Adressdaten"
are paid: unverified this session). **But 15 of 16 Länder now publish official house coordinates
(ALKIS Hauskoordinaten) openly**, and OpenAddresses' `sources/de/` lists them all (read from
`github.com/openaddresses/openaddresses/sources/de/<land>/statewide.json`; each URL below
checked with HEAD or a ranged GET):

| Land | URL (publisher's, or OpenAddresses' cached upload where the publisher has no stable file) | Size | Licence (per OA source) | Check |
|---|---|---|---|---|
| Berlin | `https://gdi.berlin.de/data/adressen_berlin/atom/HKO_EPSG25833.zip` | 9.8 MB | dl-de/zero-2-0 | downloaded: `adressen-be.txt`, **395,153** rows, `;` separated, no header, EPSG:25833; has postcode in OA's variant `adressen-be_mitPLZ.txt` |
| Brandenburg | `https://data.openaddresses.io/cache/uploads/jeffdefacto/2026-08-04-8nmor/adressen-bb.txt.zip` | 18.1 MB | dl-de/by-2-0 | 206 |
| Baden-Württemberg | `https://opengeodata.lgl-bw.de/data/hk/hk_bw.zip` | 73.2 MB | dl-de/by-2-0 | 200; CSV `adressen-bw.txt`, fields `oid, str, hnr, adz, gmd, ostwert, nordwert`, EPSG:25832 |
| Bremen | `https://gdi2.geo.bremen.de/inspire/download/ALKIS_Gebaeudeadressen/data/GEBAEUDEADRESSEN_SHP_FHB.zip` | 11.0 MB | CC BY 4.0 | 200 (shapefile) |
| Hessen | `https://gds.hessen.de/downloadcenter/20261018/Liegenschaftskataster/Hauskoordinaten ohne Postalische Angaben (txt)/…-2026-01.zip` | ? | dl-de/zero-2-0 | **404**: the path carries a date; find the current one at gds.hessen.de's download centre. "ohne postalische Angaben": no postcode |
| Hamburg | `https://daten-hamburg.de/opendata/ALKIS_Adressen/ALKIS_Adressen_HH_2026-10-02.zip` | 12.2 MB | dl-de/by-2-0 | 200 (dated file name) |
| Mecklenburg-Vorpommern | `https://data.openaddresses.io/cache/uploads/jeffdefacto/2026-11-17-narbu/mv_alkis_addresses.csv.zip` | 8.2 MB | CC BY 4.0 | 206 |
| Niedersachsen | `https://data.openaddresses.io/cache/uploads/jeffdefacto/2026-08-04-e51tq/ni_alkis_addresses.csv.zip` | 47.4 MB | CC BY 4.0 | 206 |
| Nordrhein-Westfalen | `https://www.opengeodata.nrw.de/produkte/geobasis/lk/akt/gebref_txt/gebref_EPSG25832_ASCII.zip` | 90.3 MB | dl-de/zero-2-0 | 200; `gebref.txt`, no header, street col 15, number 16+17, E 19, N 20, EPSG:25832; **no postcode** |
| Rheinland-Pfalz | `https://geobasis-rlp.de/data/hk/current/zip/HAUSKOORDINATEN_RP.zip` | 26.6 MB | dl-de/by-2-0 | 200 |
| Schleswig-Holstein | `https://data.openaddresses.io/cache/uploads/jeffdefacto/2026-08-04-kzl3h/adressen-sh.txt.zip` | 18.1 MB | CC BY 4.0 | 206 |
| Saarland | `https://data.openaddresses.io/cache/uploads/jeffdefacto/2026-09-30-7qhpm/Saarland.zip` | 13.1 MB | dl-de/by-2-0 | 206 |
| Sachsen | `https://geocloud.landesvermessung.sachsen.de/public.php/dav/files/B3HnXbDDgAkw69a/hk_sn_ascii.zip` | 22.2 MB | dl-de/by-2-0 | 206 on GET (HEAD says 401) |
| Sachsen-Anhalt | `https://www.lvermgeo.sachsen-anhalt.de/datei/anzeigen/id/258997,501/gebaeudereferenzen.zip` | 17.5 MB | dl-de/by-2-0 | 200 |
| Thüringen | `https://geoportal.geoportal-th.de/hausko_umr/HK-TH.zip` | ? | dl-de/by-2-0 | returned a 970-byte "Serviceinformation" HTML page today: retry; fields per OA `oid, str, hnr, adz, gmd, kreis, postplz` |
| **Bayern** | none: OA has only building outlines (`hausumringe`, CC BY 4.0) per Regierungsbezirk | | | Bavarian house coordinates are not open → OSM |

- Most are the national "HK" text layout (`;`, no header, UTM 32N or 33N); a few are CSV with
  headers or shapefiles. One reader with a per-Land column map (OA's `conform` blocks give
  each). Several lack postcodes (NRW, Hessen): fill from the PLZ polygons.
- Licences were read from OpenAddresses' source JSON, not from each Land's page: confirm on
  the publisher pages (the `website` field in each JSON) before shipping. Row counts: only
  Berlin counted.
- **OSM fallback and completeness.** Geofabrik's taginfo (verified, data to 2026-11-30):
  **20.9 M** objects with `addr:housenumber` in Germany (16.8 M ways, 4.1 M nodes); Bayern 2.68 M,
  NRW 4.55 M, Berlin 454k, Hamburg 296k. Germany has roughly 22-23 M official building
  addresses (unverified, from memory), so OSM is around 85-90% nationally; Berlin's OSM count
  (454k, including shops as nodes) exceeds the official 395k. Uneven in rural areas. OSM alone
  is a workable first build (as GB), with the Länder files as the upgrade and as the
  independent answer key (hold out a Kreis).

## 3. Postcodes

- Format: **5 digits**, leading zeros matter (`01067` Dresden), written before the town:
  "Hauptstraße 1, 10115 Berlin". About 8,170 delivery-area codes (GISD lists 8,168 PLZ_5);
  more exist for PO boxes and large recipients.
- **GeoNames** `https://download.geonames.org/export/zip/DE.zip` (verified, downloaded: 388 kB;
  `DE.txt` 23,296 rows, **10,815 distinct full 5-digit codes**; columns country, code, place,
  Land, Land code, Regierungsbezirk, …, Kreis, Kreis code, lat, lon, accuracy; e.g.
  `10115 Berlin 52.5323 13.3846`). CC BY 4.0. Full codes: fine as a point file.
- **Better: OSM's own postcode areas.** `boundary=postal_code` relations are in the Germany
  extract (taginfo: 8,327 relations): centroids and polygons from the pbf the pipeline already
  reads, ODbL. A ready-made extract: `https://github.com/yetzt/postleitzahlen/releases/download/2026.02/postleitzahlen.geojson.br`
  (verified 200, 24.4 MB brotli GeoJSON; from OSM via Overpass, so ODbL; the repo's licence
  field says "Other").
- `suche-postleitzahl.org/downloads`: the page was rewritten (dated 2026-11-08) and now only
  links to GeoNames and GovData; the old `downloads.suche-postleitzahl.org` host no longer
  resolves. Dead lead.
- Deutsche Post's own PLZ data is paid (unverified).

## 4. Public transport (GTFS)

- **gtfs.de "Germany Full" (free)**: `https://download.gtfs.de/germany/free/latest.zip`
  (verified, downloaded: **370 MB**, no key, no login; rebuilt 2026-12-05). Built from DELFI's
  NeTEx. Licence on `gtfs.de/en/feeds/de_full/`: "Creative Commons 4.0", linking to
  **CC BY 4.0**. Contents: 546 agencies, 24,999 routes (23,249 bus, 1,160 rail, 429 tram,
  94 metro, 59 ferry), `stop_times.txt` 2.83 GB unzipped, 677k stops, 2.4 M trips (their
  figures). `feed_info`: "gtfs.de - GTFS für Deutschland, Daten bereitgestellt von DELFI e.V.".
  Calendar runs 2026-12-05 to 2027-01-04: the site says the free feeds have "a limited validity
  of 7 days", "updated daily"; the full timetable period and shapes are in the paid versions.
  **No shapes.txt.** Fine for the transit step if rebuilt often; take the build's reference week
  from inside the window.
- Splits (verified 200): `…/germany/fv_free/latest.zip` long-distance rail, 0.5 MB;
  `…/germany/rv_free/latest.zip` regional rail, 15.3 MB; `…/germany/nv_free/latest.zip`
  local transit, 355 MB.
- **DELFI's own national GTFS** (opendata-oepnv.de, "Deutschlandweite Sollfahrplandaten
  (GTFS)"): the page (verified) shows "Bitte Anmelden" and a licence tick-box; **registration
  required**; CC BY; updated Mondays; data to 2027-03-31. Out under the rules, unless the
  owner registers.
- A keyless mirror of unknown standing: `https://de.data.public-transport.earth/gtfs-germany.zip`
  → redirects to `https://scraped.data.public-transport.earth/de/gtfs.zip` (verified 200,
  636 MB, modified 2026-12-06). Listed in the Mobility Database (mdb-784). No licence page
  found; larger than gtfs.de's, so possibly the full DELFI period. Worth a look if 30 days is
  too short.
- **Mobility Database** (`feeds_v2.csv`, verified, 3.2 MB): 252 German rows; **38 active GTFS
  feeds**, none needing a key except DELFI's (registration). Biggest: NVBW Baden-Württemberg
  aggregate `https://www.nvbw.de/fileadmin/user_upload/service/open_data/fahrplandaten_mit_liniennetz/bwgesamt.zip`
  (verified, 700 MB), VBB Berlin-Brandenburg `https://unternehmen.vbb.de/fileadmin/user_upload/VBB/Dokumente/API-Datensaetze/gtfs-mastscharf/GTFS.zip`
  (verified, 82.7 MB), MVG Munich `https://www.mvg.de/static/gtfs/google_transit.zip`
  (verified, 18.1 MB), plus VRS, VGN, HVV, RNV, KVV, MDV, AVV, VMT (not fetched). Useful as
  better-quality regional replacements with shapes; not needed for coverage.
- **FlixBus/FlixTrain:** `https://gtfs.gis.flix.tech/gtfs_generic_eu.zip` (verified 200,
  34.5 MB, modified 2026-12-06; the same Europe-wide feed the project already uses elsewhere).
- Time zone: `Europe/Berlin` (one zone; `agency_timezone` in the feed confirms).

## 5. Homes

**Rung 1, API:** ImmoScout24 has a documented API (`api.immobilienscout24.de`, pages read):
search endpoints `/search/radius` with `geocoordinates=lat;lon;radiusKm` and `/search/region`
with `geocodes=`; OAuth 1.0 client credentials from a developer account, a sandbox, and an
"API Permission Request" step (its page 404'd; the query-parameters page says some options
"need a special permission"). Whether an outside site gets search access for free is
**unverified**; it is not a no-approval free tier. No polygon parameter is documented in the
API. No other official listings API found (Immowelt/AVIV: none public; Kleinanzeigen: none).

**Rung 2, scraping on demand** (one plain curl each from this Mac, Chrome User-Agent, 2026-12-08):

| Portal | Request | Result |
|---|---|---|
| ImmoScout24 (rent + sale, the market leader) | `/Suche/radius/wohnung-mieten?centerofsearchaddress=Berlin;;;;;&geocoordinates=52.52;13.405;2.0` | **401**, "Ich bin kein Roboter" interstitial. Stopped. |
| Immowelt (rent + sale; Immonet merged into it: `immonet.de` redirects to `immowelt.de/#x-sunset-redirect=imn`, verified) | `/classified-search?distributionTypes=Rent&estateTypes=Apartment&locations=AD08DE8634` | **403**, DataDome ("Please enable JS and disable any ad blocker"). Stopped. |
| Kleinanzeigen (classifieds; large private-landlord rental stock, also sales) | `/s-wohnung-mieten/berlin/c203l3331` | **200**, 27 ads in the HTML (`data-adid`). With radius `/s-wohnung-mieten/10115/c203l3331r5`: 200, "1 - 25 von 3.445 Mietwohnungen in Berlin und Umgebung". Location is Kleinanzeigen's own id (`l3331` = Berlin), not coordinates; without it the search is national (114,831). No coordinates in the list HTML. |
| WG-Gesucht (flats and shared flats, rent only) | `/wohnungen-in-Berlin.8.2.1.0.html` | **200**, 28 offers in the HTML. City id in the path; no radius or coordinates seen. |

So: both major portals need a browser-grade transport (the service's `curl_cffi` / ProxyEmpire /
Firecrawl route, which needs the owner's explicit yes for Germany as it did for NL);
Kleinanzeigen and WG-Gesucht answer plain fetches but search by their own location ids, so an
adapter would search the town(s) under the polygon and place results by postcode
(our PLZ points), then filter to the polygon. Third-party scrapers (Apify actors) show IS24's
web search results carry coordinates and that IS24 has a mobile API (unverified).

**Rung 3, a drawn area in a link: ImmoScout24 does it.**
`https://www.immobilienscout24.de/Suche/shape/wohnung-mieten?shape=<S>` (and
`/Suche/shape/wohnung-kaufen`, `haus-mieten`, `haus-kaufen` by the site's naming: only the two
`wohnung-` forms were seen) where **S = base64 of a Google encoded polyline, latitude first,
precision 5**. Verified by decoding a public sample from a scraper's documentation
(`shape=e3NvX0lrd3NwQXtoQWVVbEVzfUF8aEFxRWBVc31B` → base64 → `{so_IkwspA{hAeUlEs}A|hAqE\`Us}A`
→ (52.51406, 13.37734), (52.52588, 13.38089), (52.52485, 13.39603), (52.51302, 13.39708),
(52.50949, 13.41222): a patch of Berlin-Mitte/Tiergarten). **Not verified against the live site**
(robot check): confirm in a normal browser that a link built by us opens the drawn area, whether
the ring must be closed, and the length limit, before shipping. This is the Funda pattern
(`fundaUrl` in `engine/src/portals.ts`) with base64 on top and lat/lon order swapped.
Immowelt: no polygon or coordinate parameter found in any public source (its `locations=` takes
opaque ids like `AD08DE8634`); unverified whether its map view can be linked.

**Rung 4, rough links:**
- ImmoScout24 radius: `https://www.immobilienscout24.de/Suche/radius/wohnung-mieten?centerofsearchaddress=;;;;;&geocoordinates={lat};{lon};{km}`
  (and `wohnung-kaufen`, `haus-kaufen`, `haus-mieten`). Format `lat;lon;km` confirmed by IS24's
  own API docs and by scraper docs for the web URL; the live fetch hit the robot check, so
  **the template is unverified in a browser**.
- Kleinanzeigen: `https://www.kleinanzeigen.de/s-wohnung-mieten/<anything>/c203l<locationId>r<km>`
  (verified by fetch for Berlin, r5; `c203` flats to rent; `c196` flats for sale and `c208`
  houses for sale are from memory: unverified). Needs a location id per town: not fillable from
  lat/lon alone.
- Immowelt, WG-Gesucht: town-based only.

**Recommendation:** ship with the ImmoScout24 shape link (after one check in a real browser)
plus its radius link as the rough fallback; then an on-demand adapter, ImmoScout24 first
(coordinates, both channels) through the browser-grade transports with German proxy IPs,
Kleinanzeigen as the plain-fetch second source.

## 6. OSM specifics

- **Extract:** Geofabrik `https://download.geofabrik.de/europe/germany-latest.osm.pbf`
  (verified: redirects to a GWDG mirror, **4,898,699,947 bytes = 4.56 GiB**, daily).
  openstreetmap.fr `https://download.openstreetmap.fr/extracts/europe/germany-latest.osm.pbf`
  (verified, 5.95 GB: reaches over the borders, as NL's did).
- **Bundesland extracts** (`https://download.geofabrik.de/europe/germany/<name>-latest.osm.pbf`,
  each HEAD-verified): nordrhein-westfalen 877 MB, bayern 820, baden-wuerttemberg 625,
  niedersachsen 488, hessen 333, brandenburg 284 (Geofabrik's Brandenburg file is said to
  include Berlin: unverified), rheinland-pfalz 265, sachsen 258, sachsen-anhalt 170,
  thueringen 153, schleswig-holstein 152, mecklenburg-vorpommern 123, berlin 96, saarland 53,
  hamburg 52, bremen 20. Sum about 4.75 GB.
- **One region or sixteen?** France's extract is 5.13 GB (verified today) and is being attempted
  as one; Germany's is 5% smaller, so if France builds, Germany builds the same way. Germany
  is denser in roads and addresses per MB than most; the risk is the same as France's (memory
  and time in the roads and find steps, a basemap over 500 MB at z13: size it with
  `pmtiles extract --dry-run`). If it has to be split, Länder are the natural pieces (people
  name them, GISD has per-Land files, the address files are per Land), merging the three
  city-states into their surroundings.
- **Admin levels** (OSM wiki `Tag:boundary=administrative`, Germany row, verified): 2 country,
  **4 Bundesland**, 5 Regierungsbezirk, **6 Landkreis / Kreis / kreisfreie Stadt**,
  7 Gemeindeverband (Amt, Samtgemeinde, Verwaltungsgemeinschaft), **8 Stadt / Gemeinde**,
  9 Stadtbezirk, 10 Stadtteil / Gemarkung, 11 Flur. Suggest `AdminAreas((4, 6, 8), show_level=4,
  home="Deutschland")`. Germans rarely write anything after a town; when they disambiguate it is
  by Land ("Frankfurt, Hessen"), by river or region in the name itself ("Frankfurt (Oder)",
  "Neustadt an der Weinstraße"), or by postcode. Districts of big cities are written before or
  with the city ("Berlin-Kreuzberg", "Kreuzberg, Berlin"): levels 9/10 are worth indexing as places.
  Berlin and Hamburg are at once Land, Kreis and Gemeinde (levels 4/6 coincide).
- **Speed limits** (OSM wiki "Default speed limits", Germany row, verified): urban **50**,
  rural **100**, motorway and dual-carriageway rural roads **no limit** (advisory 130), living
  street walking pace, km/h. Suggest 130 as the motorway default for routing, and treat
  `maxspeed=none` as 130 as well (tune down later against a reference). Tag conventions in use (taginfo Germany, verified counts):
  `source:maxspeed=DE:urban` 240,032, `DE:rural` 75,361, `DE:motorway` 20,879;
  `zone:traffic=DE:urban` 216,679, `DE:rural` 92,453, `DE:motorway` 7,052; `maxspeed=none`
  51,599. Also seen as values: `maxspeed=DE:urban`/`DE:rural`/`DE:zone30`/`DE:living_street`,
  `zone:maxspeed=DE:30`, `maxspeed=walk` (from memory: handle them).
- **Time zone:** Europe/Berlin.
- **Addresses and street words.** The house number comes **after** the street: "Hauptstraße 1",
  "Unter den Linden 77", with letters and ranges ("12a", "12 a", "12-14"). Full form:
  "Hauptstraße 1, 10115 Berlin". Streets are usually one compound word, recognised by the
  ending: **-straße** (also written -strasse, and abbreviated **-str.** / "Str."), **-weg**,
  **-gasse**, **-allee**, **-platz** (-pl.), **-ring**, **-damm**, **-ufer**, **-chaussee**,
  **-steig**, **-stieg**, **-pfad**, **-markt**, **-graben**, **-wall**, **-berg**, **-hof**,
  **-brücke**, **-promenade**, **-zeile**, **-kamp**, **-twiete** (north), **-gässle**/**-gässchen**
  (south-west). Endings shared with town names (-berg, -hof, -markt, -wall, -kamp) should not
  be used alone to classify a query as a street (the Dutch "-dam" lesson). Written apart or
  hyphenated when named after a person or place: "Berliner Straße", "Karl-Marx-Straße",
  "Straße des 17. Juni", "Platz der Republik". Prepositional names with no street word:
  "Am Markt", "An der Alster", "Auf dem Berg", "Im Winkel", "In den Gärten", "Zum Bahnhof",
  "Zur Mühle", "Unter den Linden", "Hinter der Kirche", "Vor dem Tor", "Bei der Kirche".
  Normalise **ß ↔ ss** and **ä/ö/ü ↔ ae/oe/ue** (people type both; note accent folding alone
  maps ü→u, not ue), and "Str." / "Str" / "Strasse" → "Straße", attached or separate
  ("Hauptstr. 1"). Mannheim's centre uses block addresses ("Q7, 24"). Country words to drop
  from the end: "Deutschland", "Germany", "DE", "BRD".

## 7. Bounding box and sanity places

- **Bbox** `[5.85, 47.25, 15.05, 55.10]` (mainland plus Sylt, Helgoland, Rügen, Usedom, Borkum;
  Germany's extremes are about 5.87 E, 47.27 N, 15.04 E, 55.06 N: from memory, check against
  the level-2 relation). Suggested default view: centre `[10.4, 51.2]`, zoom about 5.6.
- Sanity places (coordinates from memory except the postcode; check against the build):
  1. Berlin (city): 52.520, 13.405
  2. München (city): 48.137, 11.575
  3. Universität Heidelberg (Universitätsplatz): 49.410, 8.706
  4. Quedlinburg (small town, Sachsen-Anhalt): 51.789, 11.142
  5. Postcode 10115 (Berlin-Mitte): 52.5323, 13.3846 (GeoNames, verified)

## What could not be found or verified

- Any official small-area deprivation, income or unemployment data below Gemeinde nationally:
  it does not exist as open data.
- Hamburg Sozialmonitoring as a data table; Munich equivalents (not searched).
- The licences of the Länder address files on the publishers' own pages (taken from
  OpenAddresses' JSON); row counts except Berlin; the current Hessen URL; Thüringen's file (down).
- A national total of official addresses to measure OSM against.
- ImmoScout24's shape and radius links on the live site (robot check); its API's terms for an
  outside site; Immowelt's map URL.
- The licence and provenance of the public-transport.earth mirror; BKG VG250's licence text and
  layer names (not opened).
