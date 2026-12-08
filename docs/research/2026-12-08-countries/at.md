# Austria (`at`): data sources, researched 2026-12-08

Everything below was fetched in this session with `curl` (generic User-Agent) unless marked
**unverified**. Downloads were inspected under `research/at/` and the big ones deleted.

Overall: **medium to hard**. Addresses (with a statistical-district code on every address),
postcodes and boundaries are easy. The portals' search pages answered a plain fetch with
coordinates in the page, so homes look feasible. Two things are hard: there is **no keyless
national GTFS** (the national feed needs registration and a licence agreement; only Vienna's
network and ÖBB rail are keyless), and the **neighbourhood measure is open only per commune**
(Vienna as 23 districts): everything finer (Zählsprengel, 250 m grid, incomes) is sold.

## 1. Neighbourhood measure

There is no published Austrian deprivation index for small areas.

| Candidate | Open? | Finest area | Verdict |
|---|---|---|---|
| **Statistik Austria, commune results of the register-based labour-market statistics** (`OGDEXT_AEST_GEMTAB_1`) | **Yes, CC BY 4.0** | commune, Vienna by district (2,115 units) | **Recommended**: ingredients for an own index |
| Statistik Austria regional statistical grid (100 m … 1 km) | **Geometry only** is open (`OGDEXT_RASTER_1`); the data are sold | 250 m for income | Price list read (below): ruled out by the paywall |
| Statistik Austria Zählsprengel data packages | Boundaries open (`OGDEXT_ZSP_1`); **data sold**, minimum order | Zählsprengel (8,842; about 1,000 people) | Ruled out by the paywall. The right geography if Andrew ever buys |
| Wage-tax statistics (Lohnsteuerstatistik) per commune | **Not found as open data.** The OGD catalogue has wage- and income-tax tables by Bundesland only; WKO republishes district (Bezirk) PDFs; per-commune figures are in STATatlas / "Ein Blick auf die Gemeinde" (page `https://www.statistik.at/blickgem/gemDetail.do?gemnr=10101` answered 200 but lists no files without JavaScript) | commune | **Unverified** whether a bulk download exists (STATcube guest access not tried) |
| Stadt Wien open data per district | Yes | 23 districts | Income, unemployment, education CSVs verified below; same grain as the national table gives Vienna |
| Stadt Wien per Zählbezirk (250) | Only register-census counts (buildings, dwellings, enterprises, workplaces), births, deaths, forecasts | 250 Zählbezirke | No income, unemployment or education found at this level. "Sozialraum Monitoring" has no open dataset in the catalogue (search returned nothing relevant) |

### Recommended: an own index from `OGDEXT_AEST_GEMTAB_1`

- Publisher: Statistik Austria, open.data portal. Metadata:
  `https://data.statistik.gv.at/ogd/json?dataset=OGDEXT_AEST_GEMTAB_1` ("Gemeindeergebnisse der
  Abgestimmten Erwerbsstatistik und Arbeitsstättenzählung ab 2011"; licence "Creative Commons
  Namensnennung 4.0 International"; modified 2026-06-09).
- File: `https://data.statistik.gv.at/data/OGDEXT_AEST_GEMTAB_1.csv` (200, **2,824,540 bytes**;
  CSV, `;`, decimal comma, UTF-8 with BOM; 30,693 rows = 14 years × about 2,100 units).
- Years 2011–**2024** (reference day 31 October; full register count, not a sample).
- Columns: `JAHR`, `GCD` (5-digit commune code; Vienna's districts are `90101`…`92301`),
  `GEM_NAME`, `BEV_ABSOLUT` (population), `BEV_UNTER15` (% under 15), `BEV_UEBER65` (% 65+),
  `AUSL_STAATSB` (% foreign nationals), **`EWTQ_15BIS64`** (employment rate 15–64, %),
  **`ALQ_15PLUS`** (unemployment rate, %), **`EDU_15_SEK`** (% of 15+ with upper-secondary as
  highest education), **`EDU_15_TER`** (% with tertiary), `AUSPENDLER` (% commuting out), `PHH`
  (households), `HH_SIZE`, `FAMILIEN`, `UNT`, `AST`, `BESCH_AST` (enterprises, workplaces, jobs).
- 2024: **2,115 units** (2,092 communes + Vienna's 23 districts), 9,189,929 people; **median
  unit 1,870 people**; 109 units over 10,000 hold 4.46 million (49%). Vienna's districts run
  from 16,264 (Innere Stadt) to 226,829 (Donaustadt); 2024 unemployment 4.8% (1st) to 16.9%
  (Favoriten): real contrast, but far coarser than a neighbourhood.
- **Clean ingredients:** `ALQ_15PLUS` (higher = more deprived), `EWTQ_15BIS64` (higher =
  better), `EDU_15_TER` (higher = better), and the share with compulsory schooling only
  (`100 − EDU_15_SEK − EDU_15_TER`, higher = more deprived). **Leave out** `AUSL_STAATSB`
  (nationality), `BEV_UNTER15`, `BEV_UEBER65` (age), `HH_SIZE`, `FAMILIEN` (family status).
  The employment rate is partly an age effect (students, early retirement): weight it lightly
  or drop it.
- Rates, not ranks: standardise, equal weights, rank into tenths (the `acs.py` pattern). No
  income in it: say so. Validate against Vienna's district incomes (below) and WKO's district
  net incomes.

### Vienna's own district figures (verified, for validation or a Vienna-only income layer)

Stadt Wien, data.gv.at (CC BY 4.0 is Vienna's standard OGD licence; the API response carried no
licence field: **licence unverified here**). CSV, `;`, a title line then a header line.

- Net income per employee: `https://www.wien.gv.at/gogv/l9ogdviebezbizecnincsex2002f` →
  `https://www.wien.gv.at/data/ogd/ma23/vie-bez-biz-ecn-inc-sex-2002f.csv` (200, 32 kB): `NUTS`,
  `DISTRICT_CODE` (`90100`…`92300`), `SUB_DISTRICT_CODE`, `REF_YEAR` (2002…**2021**),
  `REF_DATE`, `INC_TOT_VALUE`, `INC_MAL_VALUE`, `INC_FEM_VALUE` (thousand euro; wage-tax statistics).
- Registered unemployed per 1,000: `https://www.wien.gv.at/gogv/l9ogdviebezbizempsexuep2002f`
  (200, 76 kB; to 2023): `SEX`, `UEP_VALUE`, `UEP_DENSITY`.
- Education of 25–64-year-olds: `https://www.wien.gv.at/gogv/l9ogdviebezbizeduatt2008f` (200,
  34 kB): `EDU_ALL` (compulsory only), `EDU_LEH`, `EDU_BMS`, `EDU_AHS`, `EDU_BHS`, `EDU_KOL`,
  `EDU_ACA`, `EDU_UNI`, `EDU_AKA`.
- Zählbezirk boundaries (if data ever appear): `https://data.wien.gv.at/daten/geo?service=WFS&request=GetFeature&version=1.1.0&typeName=ogdwien:ZAEHLBEZIRKOGD&srsName=EPSG:4326&outputFormat=csv`
  (200, 5.5 MB, 250 polygons as WKT; `BEZNR`, `ZBEZNR`, `BEZ`, `ZBEZ`).

### What is sold (price lists read, dated 2026-07-01)

- `https://www.statistik.at/fileadmin/pages/454/RegionalstatistischeRasterDatenPreise.pdf`:
  packages on the grid: counts; population by age, sex, **birthplace, nationality**; buildings
  and dwellings; economic status; education; households; and "Integrierte Lohn- und
  Einkommensteuer" (number of earners, total and net income: sum, mean, trimmed mean; per
  person and per household). Income is offered at **250 m, 500 m, 1 km**; price for all of
  Austria at 250 m **€9,267.30** per package (500 m €4,776.10; 1 km €2,530.60) plus a fixed
  €354 base fee, "internal or exclusively scientific use" (publishing on a website would be a
  different tariff: not read).
- `https://www.statistik.at/fileadmin/pages/454/RegionaleDatenpaketeDatenPreise.pdf`: the same
  packages per commune, postcode area, Zählsprengel…; Zählsprengel can be bought selectively
  (minimum order). Geometry is free.

### Boundaries (all Statistik Austria, CC BY 4.0, **EPSG:31287** MGI / Austria Lambert; a WFS that returns a zipped shapefile; the URL redirects from `statistik.gv.at` to `statistik.at`, so follow redirects)

- **Communes 2026** (`OGDEXT_GEM_1`):
  `https://www.statistik.gv.at/gs-open/GEODATA/ows?service=WFS&version=1.0.0&request=GetFeature&typeName=GEODATA:STATISTIK_AUSTRIA_GEM_20260101&outputFormat=SHAPE-ZIP&format_options=CHARSET:UTF-8`
  (200, 26,646,200 bytes; **2,114 polygons**; columns `g_id` = 5-digit code, joins `GCD`;
  `g_name`). Vienna is one polygon (`90001`): its 23 districts must come from
  `OGDEXT_POLBEZ_1` (political districts; **not downloaded**: check its Vienna codes) or from
  Vienna's own district boundaries. Yearly layers back to 2011 (`…GEM_20250101` …): use the
  layer of the data year, or map merged communes.
- **Zählsprengel 2026** (`OGDEXT_ZSP_1`): the same URL with
  `typeName=GEODATA:STATISTIK_AUSTRIA_ZSP_20260101` (200, 42,869,052 bytes; **8,842 polygons**;
  `g_id` = 8 digits: commune code + 3; `g_name`).
- **Grid** (`OGDEXT_RASTER_1`): e.g.
  `https://data.statistik.gv.at/data/OGDEXT_RASTER_1_STATISTIK_AUSTRIA_L001000_LAEA.zip` (200;
  85,705 one-km cells; `gid`, `cellcode`, `code_su`, `code_inspi`; EPSG:3035); 250 m, 500 m,
  100 m and a GeoPackage beside it. Cells only, no figures.
- Attribution: "Statistik Austria" (CC BY 4.0), with the data's date.

## 2. Addresses

**Österreichisches Adressregister** (BEV, Bundesamt für Eich- und Vermessungswesen), product
"Adresse Relationale Tabellen – Stichtagsdaten".

- **Current file:** `https://data.bev.gv.at/download/Adressregister/Adresse_Relationale_Tabellen_Stichtagsdaten.zip`
  (200, **118,545,233 bytes**, last-modified 2026-10-12: the October 2026 extract; two a year,
  April and October). Not the lead's `bev.gv.at/…/Adresse_Relationale_Tabellen-Stichtagsdaten.zip`
  (404), and BEV's own product page
  (`https://www.bev.gv.at/Services/Downloads/Produktbezogene-Downloads/Unentgeltliche-Produkte/Adressregister.html`)
  answered **403** to curl: use the `data.bev.gv.at` URL.
- Archive of dated extracts (the one opened here):
  `https://data.bev.gv.at/download/Adressregister/Archiv_Adressregister/Adresse_Relationale_Tabellen_Stichtagsdaten_20260401.zip`
  (200, 98,187,906 bytes).
- Contents (April 2026; CSV, `;`, quoted, UTF-8 with BOM):
  - `ADRESSE.csv` (327 MB, **2,523,036 addresses**): `ADRCD` (address id), `GKZ` (commune),
    `OKZ` (locality), `PLZ`, `SKZ` (street id), **`ZAEHLSPRENGEL`** (8-digit statistical
    district: joins the open Zählsprengel boundaries), `HAUSNRTEXT`, `HAUSNRZAHL1`,
    `HAUSNRBUCHSTABE1`, `HAUSNRVERBINDUNG1`, `HAUSNRZAHL2`, `HAUSNRBUCHSTABE2`, `HAUSNRBEREICH`,
    `HNR_ADR_ZUSAMMEN` (the number as written), `GNRADRESSE`, `HOFNAME` (farm name), `RW`, `HW`
    (easting, northing), **`EPSG`**, `QUELLADRESSE`, `BESTIMMUNGSART`.
  - `STRASSE.csv`: `SKZ`, `STRASSENNAME`, `STRASSENNAMENZUSATZ`, `SZUSADRBEST`, `GKZ`,
    `ZUSTELLORT` (postal town), `ZUSTELLORT_ID`. Street ids are per commune: join on `GKZ`+`SKZ`.
  - `GEBAEUDE.csv` (2,532,282 buildings with their own coordinates and sub-numbers:
    Stiege/Tür-style `HAUSNRZAHL3/4`), `GEBAEUDE_FUNKTION.csv`, `ADRESSE_GST.csv` (parcels),
    `GEMEINDE.csv`, `ORTSCHAFT.csv` (`GKZ`, `OKZ`, `ORTSNAME`), `ZAEHLSPRENGEL.csv` (8,843 names),
    the format PDF (V1.5), licence texts.
- **Coordinates are in three Gauss-Krüger zones, named per row:** `EPSG` = **31254** (MGI
  GK West, 237,451 rows), **31255** (GK Central, 995,614), **31256** (GK East, 1,289,971).
  Every address has coordinates. The reader must project each row from its own zone (MGI needs
  the 7-parameter datum shift: use PROJ, not a hand formula). 19,118 rows have no number
  (farm or plot addresses: see `HOFNAME`, `GNRADRESSE`); 2,232 distinct postcodes.
- Licence (the zip's `Licensing_Conditions.txt`): "The unlimited right to use the product …
  shall be granted under the condition that all kinds of releases and follow-up products must
  quote … as follows: **"© Österreichisches Adressregister, data of the record date
  01.04.2026"**". data.gv.at lists it as CC BY 4.0.
- Hold-out for the corpus: by `GKZ`.
- Vienna writes addresses as "Gasse 12/3/14" (house/staircase/door): only the first part is in
  `ADRESSE`.

## 3. Postcodes

- Format: **4 digits**, before the town ("1010 Wien", "6020 Innsbruck"); the first digit is the
  region. Vienna's are `1` + district + `0` (1010…1230).
- **Best: points from the address register** (`PLZ` on every address; 2,232 codes), as for the
  Netherlands.
- GeoNames `https://download.geonames.org/export/zip/AT.zip` (200, 260,652 bytes): 18,890 rows
  (one per locality), 2,500 distinct 4-digit codes: full codes, more than the register has
  (PO-box and large-recipient codes). Not needed.
- Österreichische Post's own PLZ list: **not fetched**.

## 4. Public transport (GTFS)

**No keyless national feed.**

| Feed | Access | Checked |
|---|---|---|
| **National, every operator** (Mobilitätsverbünde Österreich OG, via `https://mobilitydata.gv.at/daten/soll-fahrplandaten-gtfs`) | **Registration + licence agreement.** Page read: "Lizenzmodell: Lizenz mit kostenloser Nutzung", "Beispielvertrag: Lizenzvereinbarung_DBP_v1.1.pdf"; delivered "pro Datenlieferant" in GTFS for VOR, Verbund Linie (Steiermark), VVT, VMOBIL, ÖBB, Linz AG and the other Verbünde; valid 2025-12-01 to 2026-12-12; the site has "Anmelden / Registrieren" | Free of charge but behind a login and a signed agreement: **ruled out unless Andrew registers** and accepts its terms (the agreement was not read) |
| **Wiener Linien + Wiener Lokalbahnen** | **Keyless**: `https://www.wienerlinien.at/ogd_realtime/doku/ogd/gtfs/gtfs.zip` (the `http://` form 302s to it) | 200, **99,069,423 bytes**, files dated 2026-12-07 (daily); `agency.txt`: "Wiener Linien GmbH & Co KG" (`04`), "Wiener Lokalbahnen GmbH" (`03`); `stop_times.txt` 780 MB, shapes included. Vienna's metro, trams, city buses and the Badner Bahn only: **no S-Bahn, no regional buses**. Listed on data.gv.at (Stadt Wien OGD, CC BY 4.0: licence field not returned by the API) |
| **ÖBB** (rail; `https://data.oebb.at/de/datensaetze~soll-fahrplan-gtfs~`, page read: "Creative Commons Attribution 4.0 International (CC BY 4.0)") | **Keyless**: `https://static.oebb.at/open-data/soll-fahrplan-gtfs/GTFS_Fahrplan_2026.zip` (301 → `static.web.oebb.at`) | 200, **173,582,700 bytes**, dated 2025-12-12: a **once-a-year snapshot** of the 2026 timetable year, which ends 2026-12-12. `GTFS_Fahrplan_2027.zip` → **404 today** (expect it around 12 December; the file name changes each year). Folder `GTFS_Fahrplan_2026/` inside the zip (files are not at the root: the reader must allow a subfolder); `agency.txt` is 412 bytes (a handful of agencies; not read before the file was deleted), `stop_times.txt` 16 MB, `shapes.txt` 666 MB, `pathways.txt`, `levels.txt`. The Mobility Database's entry points at the stale `GTFS_OP_2024_obb.zip` (still 200, 233 MB, October 2024) and is marked inactive |
| Linz AG, Graz, Salzburg, Innsbruck (IVB/VVT), Klagenfurt, Vorarlberg, Postbus, regional buses | data.gv.at's Linz entry points to the national platform; no other keyless GTFS found in the catalogue ("GTFS" returns 3 datasets: Wiener Linien, ÖBB, Linz) | **Not available keyless**, as far as found |
| Mobility Database (`feeds_v2.csv`) | Active GTFS schedule feeds tagged AT: **Wiener Linien** and **Bean Shuttle** (`https://www.beanshuttle.com/gtfs.zip`, an airport shuttle; not fetched). OVapi's Dutch aggregate is mis-tagged AT; ÖBB and Optima Express are inactive | — |
| FlixBus | The existing Flix feed handling applies (**not checked for Austria**) | — |

So a keyless build gives **Vienna's city network plus ÖBB trains nationally** (S-Bahn, regional
and long-distance rail): fair for Vienna and for rail commuters, and nothing for Graz's trams,
Linz, Salzburg, Innsbruck or any regional bus. The honest options: (a) ship that and say so;
(b) Andrew registers at mobilitydata.gv.at / data.mobilitaetsverbuende.at and signs the free
licence (then one feed per Verbund); (c) TravelTime where ours is missing (his agreement; budgeted).

## 5. Homes

### Rung 1: an API

None found open to an outside site (no search made beyond the portals themselves).

### Rung 2: the portals' search pages (each answered one or two plain `curl` requests with 200; no block met)

| Portal | Probe | What the page carries |
|---|---|---|
| **willhaben.at** (the market leader; rent and sale) | `https://www.willhaben.at/iad/immobilien/mietwohnungen/mietwohnung-angebote?areaId=900&rows=5` → 200 (418 kB); `https://www.willhaben.at/iad/immobilien/eigentumswohnung/eigentumswohnung-angebote?areaId=117223&rows=90&page=1` → 200 | `<script id="__NEXT_DATA__">` → `props.pageProps.searchResult`: `rowsFound` (5,611 rentals in Vienna; 296 flats for sale in the 1st district), `rowsReturned`, `advertSummaryList.advertSummary[]`, each with attributes **`COORDINATES`** ("48.24813,16.423458"; present on 90 of 90), `PRICE`, `POSTCODE`, `LOCATION`, `ESTATE_SIZE/LIVING_AREA`, `NUMBER_OF_ROOMS`, `PROPERTY_TYPE`, `HEADING`, `SEO_URL`, `ALL_IMAGE_URLS`, `PUBLISHED`, `ORGNAME`, `ISPRIVATE`. `rows=90` and `page=` work. **Search is by `areaId`** (900 = Wien; 117223 = Wien 1. Bezirk; states are 1–9, districts and communes have their own ids): no box or polygon parameter was found in the page. An adapter would pick the `areaId`s the drawn area touches, page through them, and clip by `COORDINATES` |
| **ImmoScout24.at** (`immobilienscout24.at`) | `/regional/wien/wien/wohnung-mieten` → 200 (401 kB) | `window.__INITIAL_STATE__` with each result's `location: {type: "POINT", lat, lon}`, `headline`, `meta.transferType` (`RENT`/`BUY`); the state mentions `radius`, `shapeId`, `geoHierarchy` (a radius search exists; its URL form was not worked out) |
| **derStandard Immobilien** | `/immobiliensuche/i/mieten/wohnung/wien` → redirects to `https://immobilien.derstandard.at/suche/wien/mieten-wohnung`, 200 (1.2 MB) | React server payload with `geoEntry`, `geoCenter {lat, lon}`, `relatedLocations` (by OSM id), `ViewportBoundary`; listing coordinates not confirmed |
| **immowelt.at** | `/suche/wien/wohnungen/mieten` → redirects to `/suche/mieten/wohnung/wien/wien-1010/ad08at2093`, 200 (973 kB) | `__UFRN_FETCHER__` JSON (161 kB) with the results; no coordinates seen in a quick search of the page |

willhaben first (largest, coordinates on every listing, simple paging), ImmoScout24.at second.
Terms were not read; under Andrew's standing decision that does not stop rung 2. Probe again
from hf2 before building (these fetches were from the Mac).

### Rung 3: a drawn area in a link

**None found.** willhaben's search is by `areaId` only; no polygon or box parameter appeared in
any of the four portals' pages. ImmoScout24.at's `shapeId` and derStandard's `ViewportBoundary`
hint at map searches whose URL forms need a look in a normal browser (**unverified**).

### Rung 4: rough links (place-based, verified to return listings)

- willhaben, rent: `https://www.willhaben.at/iad/immobilien/mietwohnungen/mietwohnung-angebote?areaId={areaId}`
- willhaben, buy: `https://www.willhaben.at/iad/immobilien/eigentumswohnung/eigentumswohnung-angebote?areaId={areaId}`
  (`areaId` is willhaben's own id, not a coordinate: `roughLink` has no slot for it today, so
  this needs a small table from commune/district to `areaId`, or the state's id (Wien 900) as a
  crude fallback. Houses have their own paths, e.g. `haus-kaufen`, `haus-mieten`: **unverified**.)
- No portal link taking a latitude/longitude with a radius or a box was verified.

## 6. OSM specifics

- Extract: `https://download.geofabrik.de/europe/austria-latest.osm.pbf` (307 →
  `austria-261207.osm.pbf`, **817,481,799 bytes**).
- `admin_level` (OSM wiki `Template:Admin_level`, fetched): **4** Bundesland; **6** political
  district (Politischer Bezirk; code = first three digits of the commune code); **8** commune
  (Gemeinde, 5-digit Gemeindekennzahl); 9 city districts (Vienna's and Graz's
  Stadt-/Gemeindebezirke); 10 Stadtteile / Katastralgemeinden (optional). People disambiguate
  with the **Bundesland** or the district ("St. Johann in Tirol", "Neusiedl, Burgenland"): pass
  `(4, 6, 8)`, show 4. In Vienna people write the district ("1070 Wien", "Wien 7",
  "Wien-Neubau"): level 9 and the postcode carry that.
- Speeds (OSM wiki `Default_speed_limits`, fetched): urban **50**, rural **100**, motorroad
  (Autostraße) **100**, motorway **130** km/h; living street (Wohnstraße) walking pace; cycle
  street 30. Tags (`Key:maxspeed`): `AT:urban`, `AT:rural`, `AT:trunk`, `AT:motorway`, also
  `AT:zone` (with a number: `AT:zone:30`), `AT:city_limit`, `AT:living_street`,
  `AT:bicycle_road`, `AT:shared_zone`. Some motorway sections carry the air-quality limit
  (IG-L 100): signed, so tagged.
- Time zone: `Europe/Vienna`.
- Street words: as German, **number after the street** ("Mariahilfer Straße 12"); Austria
  keeps **ß** ("Straße"; fold `ß`/`ss`): `-straße`/`Straße` (`Str.`, `-str.`), `-gasse`/`Gasse`
  (`G.`, `-g.`: the commonest in Vienna), `-weg`, `-platz` (`Pl.`), `-ring`, `-allee`, `-zeile`,
  `-steig`, `-stiege`, `-kai`, `-lände`, `-gürtel` (`Gürtel`), `-promenade`, `-markt`, `-hof`,
  `-siedlung`, `-ufer`, `-berg`; "Am …", "An der …", "Im …" names. Rural addresses are often
  **locality + number with no street** ("Oberdorf 27": the `ORTSCHAFT` table) or a farm name
  (`HOFNAME`). Country names to drop: Österreich, Oesterreich, Austria, AT, A- (old "A-1010").

## 7. Bounding box and sanity places

- Bbox `[9.45, 46.35, 17.20, 49.05]`.
- Sanity places: Wien (48.2083, 16.3725); Graz (47.0707, 15.4395); Universität Innsbruck,
  Innrain 52, 6020 Innsbruck (47.2632, 11.3840); Hallstatt (small town, 47.5622, 13.6493);
  postcode **5020** (Salzburg, about 47.80, 13.04). Extra: "Stephansplatz 1, 1010 Wien";
  "St. Johann in Tirol" vs "St. Johann im Pongau".

## What could not be found or checked

- No open income figure below the Bundesland in Statistik Austria's OGD portal; per-commune
  wage-tax figures exist on its website but no bulk file was found.
- Nothing socio-economic and open below commune / Vienna-district level.
- The national GTFS licence agreement (behind registration) was not read; ÖBB's 2027 file is
  not out yet; ÖBB's `agency.txt` was not read.
- `OGDEXT_POLBEZ_1` (for Vienna's 23 district polygons) was not downloaded.
- Portal terms; radius/box URL forms on ImmoScout24.at and derStandard; willhaben's `areaId` table.
- BEV's product page (403 to curl); the address format PDF inside the zip was not read.
