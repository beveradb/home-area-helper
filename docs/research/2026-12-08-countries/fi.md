# Finland (`fi`): data sources, researched 2026-12-08

Everything below was fetched in this session with curl (generic User-Agent) unless marked
**unverified**. Scratch downloads: `docs/research/2026-12-08-countries/fi/`.

Overall: **medium**. Addresses, postcodes, timetables and OSM are easy (one national open source
each, CC BY 4.0, no key). Homes are workable (Oikotie's and Vuokraovi's searches answered plain
curl with coordinates on every listing). The index is the weak part: there is no official
deprivation index, the only open small-area statistics are for postcode areas, and those are too
coarse in the cities (median 7,600 people per area in Helsinki). The fine grid is paid.

---

## 1. Neighbourhood measure

### No official deprivation index

I found no published small-area deprivation index for Finland. The ingredients are Statistics
Finland's Paavo tables. An own index (the `acs.py` pattern) is the route.

### Recommended: Paavo postal code area statistics 2026 (Statistics Finland)

- **Publisher:** Statistics Finland (Tilastokeskus).
- **Download (WFS, no key, no registration):**
  `https://geo.stat.fi/geoserver/postialue/wfs?service=WFS&version=2.0.0&request=GetFeature&typeNames=postialue:pno_tilasto_2026&outputFormat=csv`
  - CSV with WKT geometry: 200, 26,960,952 bytes.
  - `outputFormat=application/json`: 200, 24,961,357 bytes (GeoJSON).
  - `outputFormat=SHAPE-ZIP`: 200, 8,159,049 bytes.
  - Add `&srsName=EPSG:4326` for WGS84 (tested: returns lon/lat MultiPolygons).
- **Layers** (GetCapabilities, 39 layers, all default CRS EPSG:3067): `pno_tilasto_<year>`
  (statistics + geometry cut at the coastline), `pno_<year>` (boundaries only, coastline),
  `pno_meri_<year>` (boundaries extended over the sea), years 2015 to 2026, plus unsuffixed
  `pno`, `pno_meri`, `pno_tilasto` (latest). `pno_meri_2026` as GeoJSON: 7,301,808 bytes.
- **Areas:** 3,018, covering the whole country including Åland (32 areas `22xxx`).
- **Year:** edition 2026 (`vuosi=2026`, 2026 postcode areas, published January 2026). Statistics
  are for 31 Dec 2024 in every group except workplaces (TP). The next edition is due January 2027.
- **Licence:** CC BY 4.0. Statistics Finland's terms of use page
  (`https://stat.fi/en/about-us/get-to-know-statistics-finland/legislation/terms-of-use`): "Statistics
  Finland's open data materials and public content of the web service are covered by the Creative
  Commons Attribution 4.0 International licence"; credit "Source: Statistics Finland". The page
  gives a postcode-boundary citation example with "licence CC BY 4.0".
- **User manual (variable definitions):** `https://stat.fi/media/uploads/tup/paavo/paavo2026_kuvaus_en.pdf`
  (200, 634 kB; read).
- **Form:** raw counts and euro amounts, no ranks or deciles. 104 variables in 8 groups.
  Suppressed values are `-1` (population under 30; under 10 for workplaces and dwellings).

**How coarse (computed from the download):** total population 5,557,765.

| Measure | Value |
|---|---|
| Median population per area | 435 |
| Quartiles | 152 / 1,991 |
| Largest area | 31,156 |
| Areas over 5,000 people | 354 (57.8% of all people live in them) |
| Areas over 10,000 people | 103 (25.9% of people) |
| Share of people in areas over 3,000 | 73.7% |
| Helsinki | 84 areas, median 7,587 people |
| Median land area | 52 km² (largest 7,144 km²) |

So most areas are small rural ones, but most people live in areas of 5,000 to 30,000: about
district size in the cities, well above the 500 to 3,000 target. It can say "this district, not
that one", not "this side of the district".

**Columns that matter (clean ingredients):**

| Column | Meaning | Valid areas |
|---|---|---|
| `postinumeroalue` | 5-digit code, the join key | 3,018 |
| `nimi`, `namn` | area name in Finnish / Swedish | |
| `kunta` | municipality code (3 digits) | |
| `euref_x`, `euref_y` | a point inside the area on land (EPSG:3067) | |
| `pinta_ala` | land area, m² | |
| `he_vakiy` | inhabitants | 3,018 |
| `hr_mtu` | median disposable income of inhabitants 18+, € | 2,944 (74 suppressed) |
| `hr_ktu` | mean income, € | 2,944 |
| `hr_tuy` | inhabitants 18+ (denominator for HR) | |
| `hr_pi_tul` / `hr_ke_tul` / `hr_hy_tul` | inhabitants in national income deciles 1-2 / 3-8 / 9-10 | 2,944 |
| `tr_mtu`, `tr_ktu` | median / mean household income (TR) | 2,830 (188 suppressed) |
| `tr_pi_tul` | households in the lowest two equivalised-income deciles; `tr_kuty` = households | 2,830 |
| `ko_ika18y` | inhabitants 18+ (denominator for KO) | |
| `ko_perus` | basic level only (no post-basic qualification) | 2,944 |
| `ko_yl_kork`, `ko_al_kork` | higher / lower tertiary degree | 2,944 |
| `pt_tyott`, `pt_tyoll` | unemployed, employed (unemployment rate = tyott / (tyoll + tyott)) | 2,954 (64 suppressed) |
| `te_omis_as`, `te_vuok_as` | owner-occupier / renting households | 2,830 |
| `te_as_valj`, `ra_as_kpa` | floor area per person, average dwelling size | |

A workable index: median income (`hr_mtu`), share in the lowest income category
(`hr_pi_tul / hr_tuy`), unemployment rate, share with basic education only
(`ko_perus / ko_ika18y`); standardise, equal weights, rank, 10 = least deprived. Higher income is
better; the other three are "higher = more deprived". Nothing to validate it against (no
published index).

**Protected or to leave out:**
- Age and sex: all of `he_*` except the total (`he_miehet`, `he_naiset`, `he_kika` average age,
  `he_0_2` … `he_85_`), `pt_0_14`.
- Age by proxy: `pt_elakel` (pensioners), `te_elak` (pensioner households).
- Family status: the household life-stage group `te_*` (`te_laps` with children, `te_plap`,
  `te_aklap`, `te_klap`, `te_teini`, `te_yhlap`, `te_nuor`, `te_eil_np`, `te_aik`, `te_yks`).
- Paavo has **no** language, nationality, origin, religion or disability variable (the Swedish
  `namn` is only the area's name), so nothing of that kind can leak in.
- Education, income, unemployment and tenure are clean. `pt_opisk` (students) is not protected
  but distorts student districts; leave it out.

**PxWeb alternative:** `https://pxdata.stat.fi/PXWeb/api/v1/en/Postinumeroalueittainen_avoin_tieto/`
(200: folders per publication year 2015 to 2026) has the same tables as time series from 2010.
Deeper table paths I guessed returned 400; a search result says identifiers changed on
8 June 2026 (unverified). The WFS is simpler and carries the geometry.

### Is anything finer open? No.

- **Grid database (Ruututietokanta), 250 m / 1 km / 5 km:** the real answer for small areas
  (income, education, households, main activity per cell), but **paid** ("Maksullinen"), download
  for subscribers with a username and password, and basic licences forbid passing data on.
  Page read: `https://stat.fi/fi/palvelut/tilastodatapalvelut/paikkatietoaineistot/ruututietokanta`
  (data 2020 to 2025, updated 25.11.2026). Ruled out by the login/paywall.
- **Open population grid** (`https://geo.stat.fi/geoserver/vaestoruutu/wfs`): layers
  `vaki<year>_1km`, `vaki<year>_1km_kp`, `vaki<year>_5km`, 2005 and 2010 to 2025. Columns of
  `vaki2025_1km` (DescribeFeatureType): `grd_id`, `id_nro`, `xkoord`, `ykoord`, `kunta`,
  `vaesto`, `miehet`, `naiset`, `ika_0_14`, `ika_15_64`, `ika_65_`. Population, sex and three
  age bands only: no deprivation content, and sex and age are protected. Useful only for
  population weighting.
- City-level small-area statistics (Helsinki region) and the Eurostat 1 km census grid were not
  checked.

### Boundaries

Same WFS, same file as the statistics (`pno_tilasto_2026`), or boundaries alone:
`…typeNames=postialue:pno_2026` (coastline) / `pno_meri_2026` (over the sea, 7.3 MB GeoJSON).
Native CRS **EPSG:3067** (ETRS89-TM35FIN); `srsName=EPSG:4326` reprojects server-side. Id column
**`postinumeroalue`**. MultiPolygon. Use the coastline version for the map. Note from the manual:
these are *statistical* postcode areas generalised from buildings' postcodes; a building's real
postcode can differ near a boundary.

---

## 2. Addresses

### Recommended: Ryhti building addresses (Syke), CC BY 4.0

The lead in the brief is out of date. **DVV's "Rakennusten osoitetiedot ja äänestysalueet" ended
on 14.3.2025** (its readme: "aineiston jakelu päättyy 14.3.2025"; afterwards only DVV's paid
services). The catalogue name `rakennusten-osoitetiedot-koko-suomi` now returns 404 on
`avoindata.suomi.fi` (avoindata.fi redirects there). Its successor is the Built Environment
Information System **Ryhti**, run by the Finnish Environment Institute (Syke), which took the
building addresses over from the Population Information System.

- **Catalogue entry:** `rakennetun-ympariston-tietojarjestelman-rakennusten-osoitetiedot`
  (found via `https://avoindata.suomi.fi/data/api/3/action/package_search?q=rakennusten+osoitetiedot`),
  licence `cc-by-4.0`: "The open data content of the dataset is part of SYKE's open data (CC BY 4.0)".
  Caveat in the entry: quality varies by municipality; the data is "not publicly reliable".
- **Service (no key):** GeoServer at `https://paikkatiedot.ymparisto.fi/geoserver/ryhti_building/`
  - OGC API Features: `…/ogc/features/v1/collections/open_address/items?f=application/geo%2Bjson&limit=N&startIndex=N`
    (200; `numberMatched` **3,877,163**). `f=csv` is refused there.
  - WFS with CSV and reprojection (what to script):
    `…/wfs?service=WFS&version=2.0.0&request=GetFeature&typeNames=ryhti_building:open_address&count=100000&startIndex=0&sortBy=address_key&outputFormat=csv&srsName=EPSG:4326`
    Tested: 100,000 rows, 27.4 MB, 60 s. The whole set is about 39 pages, about 1.06 GB of CSV,
    about 40 minutes. `CQL_FILTER` works (e.g. `municipality_number='091'`).
  - No single bulk file found. Other collections: `open_building` (3,815,171 building points with
    use, year, floor area, `voting_district_number`), `open_address_deleted`.
- **CRS:** stored in EPSG:3067; served as WGS84 on request.
- **Columns:** `address_key`, `building_key`, `address_fin` ("Ulvilantie 2"), `address_swe`
  ("Ulfsbyvägen 2"), `address_name_fin`, `address_name_swe`, `number_part_of_address_number`,
  `number_part_of_address_number2` (end of a range), `subdivision_letter_of_address_number`
  (+`2`), `address_number` (order of the address on its building), `postal_code`,
  `postal_office_fin`, `postal_office_swe`, `municipality_number`, `location_geometry_data`
  (POINT), `modified_timestamp_utc`. Field doc: `https://geoportal.ymparisto.fi/meta/julkinen/dokumentit/Ryhti_rakennustiedot.pdf` (200).
- **What the 100k sample showed:** every row has a postcode and a point; 17% have a Swedish
  street name; 8% have no house number; 9% have a letter ("41a", lower case, no space); ranges
  as "2-26"; a few junk street names. One point per building, so the same address repeats on
  several buildings (dedupe). No municipality name (number only) and no flat numbers
  (stair/flat "A 12" is not in the open data).
- **Coverage:** Helsinki 66,697, Espoo 64,584, Mariehamn (Åland) 4,660: Åland is included.
  DVV's last file had 3,872,156 buildings, so the count is consistent.
- **Updates:** continuous (timestamps to 2026-12-03).

### Alternatives

- **OpenAddresses** `fi/countrywide-fi` and `fi/countrywide-sv` (`https://batch.openaddresses.io/api/data?source=fi`):
  the same Syke data, already as one file each (about 255 MB, run 2026-10-30, source cache
  uploaded 2026-09-30, licence CC BY 4.0 attribution "Syke"). Fits the existing `openaddresses`
  schema reader, but downloads need the OpenAddresses account and it lags the service.
- **DVV's final file, mirrored by CSC/Funet:** `https://www.nic.funet.fi/index/geodata/dvv/osoitteet/2025/`
  shapefile `osoiteet_2025.{shp 105M, dbf 832M, shx 30M}`, EPSG:3067, UTF-8, **3,931,654 rows**
  (dbf header read), extracted 3.2.2025. Fields: `rakennustu` (building id), `sijaintiku`
  (municipality), `sijaintima` (region), `rakennusty`, `osoitenume`, `katunimi_f`, `katunimi_s`,
  `katunumero`, `postinumer`, `aanestysal`, `aan_al_fi`, `aan_al_se`, `kiinteisto`. Frozen: good
  as an independent, held-out answer key, not as the index source.
- **National Land Survey (Maanmittauslaitos):** geocoding and OGC API both return **401** without
  an API key (`avoin-paikkatieto.maanmittauslaitos.fi`). Ruled out as keyed.
- **Digiroad address ranges:** not examined (the publication folder redirects; unverified).
- **OSM address completeness:** not measured (Geofabrik's taginfo answered 429; I did not retry).
  With 3.9M open address points there is no need to rely on it.

---

## 3. Postcodes

- **Format:** 5 digits (`00100`); first two digits are the region of the postal network. Åland
  is `22xxx`. Written before the post town: "00100 Helsinki".
- **Recommended:** build postcode points as the middle of each postcode's Ryhti addresses (the
  `build_nl_postcodes` pattern): real delivery postcodes, about the same source as the addresses.
- **Paavo** gives 3,018 area polygons plus an on-land inside point (`euref_x`, `euref_y`), CC BY 4.0.
  It has only codes with residents' buildings.
- **GeoNames:** `https://download.geonames.org/export/zip/FI.zip` (200, 55 kB): **3,576 rows**,
  full 5-digit codes, columns as usual (code, place, region, sub-region, municipality, lat, lon,
  accuracy), CC BY 4.0. It includes PO-box and organisation codes (e.g. `00102 Eduskunta`): 592
  codes not in Paavo. **Åland is not in FI.zip**: it is `AX.zip` (200, 37 rows). 2,984 codes are
  in both Paavo and GeoNames; 34 Paavo codes are missing from FI.zip (mostly Åland).
- **Posti:** `https://www.posti.fi/webpcode/` lists weekly files, no login: `PCF_20261207.zip`
  (200, 92 kB; 3,788 fixed-width rows: code, name in Finnish and Swedish, municipality, region,
  type; **no coordinates**), `BAF_20261205.zip` (4.4 MB, street-to-postcode ranges), `POM_…`.
  Posti's terms page was not readable (301); licence unverified. Useful only as a complete list
  of valid codes and their bilingual names.

---

## 4. Public transport (GTFS)

### Recommended: Fintraffic's national GTFS dump (one file, no key, CC BY 4.0)

- **`https://mobility.mobility-database.fintraffic.fi/static/finland_gtfs.zip`**: 206/200,
  **516,424,195 bytes**, rebuilt daily (Last-Modified 2026-12-08 03:07). Older versions by
  `?versionId=`; checksum at `.sha256`.
- Index page (client-rendered; read with firecrawl): "GTFS national database dump", compiled from
  the national access point (Finap). Stated there: **246 agencies, 184 source feeds, 4,729 routes,
  68,079 stops, 598,817 trips**; "Approved Agreement to Terms of Service: CCBY4.0"; development,
  testing and commercial use free. Realtime and timetable APIs need credentials; the static zips
  do not.
- I read its zip directory and small members by HTTP range (too big for the scratch limit):
  `agency.txt` 246 agencies; `routes.txt` by type: bus 3,574, rail 472 (102/109) + others,
  ferry 54, tram 31, metro 4. It includes **VR trains (545 routes), HSL (443), Föli/Turku (129),
  Nysse/Tampere, Oulu, OnniBus (129), FlixBus Finland, Finferries** and the small operators.
  `stop_times.txt` is **2.56 GB** uncompressed (353 MB compressed), `shapes.txt` 387 MB,
  `translations.txt` 115 MB. `feed_info`: publisher Fintraffic, 20261208 to 20801231.
- Check before relying on it: whether the same service appears twice (the dump merges 184 feeds;
  HSL and Waltti cities may overlap with operator feeds). Not checked.
- Related subsets at the same host (all 206, no key): `digitransit_new.zip` (42.5 MB: 149
  agencies, 1,869 routes, 8,058 trips of regional and long-distance buses, what Digitransit calls
  "MATKA"), `Digitransit_main.zip` (585 MB, "Suomen GTFS"), `finland_gtfs_stops.zip` (1.4 MB),
  `ferries_cars.zip` (1.8 MB), `lautat_new.zip`, `vr_bussit.zip`, `viro.zip` (Estonia, 70 MB),
  `flixbus_only.zip` (3.3 kB, tiny), `Kela_suuret.zip` (366 MB), `finland_netex.zip` (16 MB NeTEx).

### National rail: Digitraffic (Fintraffic), no key

- `https://rata.digitraffic.fi/api/v1/trains/gtfs-passenger.zip` (5.2 MB; 5 agencies incl. VR,
  573 routes, 1,317 stops, 16,435 trips; calendar 20261201 to 20271231) and
  `…/gtfs-all.zip` (14.0 MB; includes freight: 11 agencies, 23,468 trips), also
  `…/gtfs-passenger-stops.zip` (3.1 MB, what Digitransit uses).
- **Gotcha:** plain requests get **406**. They need `Accept-Encoding: gzip` (curl `--compressed`);
  Digitraffic also asks for a `Digitraffic-User` header. With both: 200. Time zone Europe/Helsinki.
  Licence CC BY 4.0 per Digitraffic (not re-read this session: unverified).

### Per-agency feeds (if the dump is not used)

- **HSL (Helsinki region):** `https://infopalvelut.storage.hsldev.com/gtfs/hsl.zip` (206,
  87,659,761 bytes, updated daily; `http://dev.hsl.fi/gtfs/hsl.zip` is the same file);
  `hsl_google_transit.zip` 88 MB. No key.
- **Waltti cities** (no key, updated nightly): `https://tvv.fra1.digitaloceanspaces.com/<id>.zip`
  Jyväskylä 209 (4.1 MB), Oulu 229 (13.0 MB), Lahti 223 (8.4 MB), Kuopio 221 (3.3 MB),
  Kajaani 211, Rovaniemi 237, Raasepori 232 (all 206). Listed but not fetched: Hämeenlinna 203,
  Joensuu 207, Kotka 217, Kouvola 219, Lappeenranta 225, Mikkeli 227, Pori 231, Salo 239, Vaasa 249.
  (The bucket root does not list: 403.)
- **Turku (Föli):** `http://data.foli.fi/gtfs/gtfs.zip` (200, 17.3 MB).
- **Tampere (Nysse):** `http://data.itsfactory.fi/journeys/files/gtfs/latest/gtfs_tampere.zip`
  (206, 16.5 MB, 2026-12-01; marked inactive in the Mobility Database). Digitransit's own
  Tampere URL (`ekstrat.tampere.fi`) did not answer.
- **Matkahuolto (coaches):** per-operator files `https://minfoapi.matkahuolto.fi/gtfs/<id>/gtfs.zip`
  answer (e.g. 458: 185 kB), but the national file `…/gtfs/kokomaa-fi/gtfs.zip` is **403**
  (Digitransit's config uses basic auth for it). The national dump covers the coaches instead.
- **Digitransit routing data** (`api.digitransit.fi/routing-data/v3/...`): **401**, needs a
  subscription key. Not needed. Its open config lists the sources above:
  `https://raw.githubusercontent.com/HSLdevcom/OpenTripPlanner-data-container/v3/configs/finland/config.js`.
- **Mobility Database** (`https://files.mobilitydatabase.org/feeds_v2.csv`, 200): 64 rows for FI;
  GTFS schedule feeds: **21 active**, 5 inactive, 4 deprecated (one "active" is a mislabelled
  German feed, so 20). Biggest: HSL. Dead in the catalogue: Kuopio's old URL (no answer),
  `lautta.net` ferries (404). The catalogue does not list the Fintraffic national dump.
- **FlixBus:** inside the national dump ("FlixBus Finland Oy"); the separate `flixbus_only.zip`
  is nearly empty.

---

## 5. Homes

### Rung 1 (official API): none open to us

- **Oikotie** documents an API (`https://docs.asunnot.oikotie.fi/`, read): keys are for real
  estate companies only ("The api is not available for private users"; a key is created by a
  company admin; the cards endpoint `/api/5.0/cards/:brokerCompanyId` returns one broker's own
  listings). Not a market-wide search.
- **Etuovi / Vuokraovi (Alma Media):** no public API found; Alma Insights sells data services
  (search result only, unverified). Third-party "APIs" are scrapers (Apify).

### Rung 2 (fetch the portal's search on demand): looks workable on two portals

**Oikotie Asunnot** (`asunnot.oikotie.fi`, sale and rent; the largest portal by its own title:
51,997 for sale, 27,943 to rent). 7 requests in total, none refused.
- The search page `https://asunnot.oikotie.fi/myytavat-asunnot` (200 to plain curl) carries three
  meta tags: `api-token`, `loaded`, `cuid`.
- `GET https://asunnot.oikotie.fi/api/search?cardType=100&limit=…&offset=…&sortBy=published_sort_desc&locations=[[64,6,"Helsinki"]]`
  with headers `OTA-token`, `OTA-loaded`, `OTA-cuid` from those tags: **200 JSON**, `found: 7779`,
  each card with `url`, price, size, rooms, `roomConfiguration`, build year, address, district,
  `zipCode`, **`latitude`/`longitude`**, image URLs (`cdn.asunnot.oikotie.fi`), `published`.
  `cardType=100` sale, `101` rent (verified).
- Location lookup: `GET /api/3.0/location?query=00250` returned
  `{"card":{"name":"00250","cardId":14705,"cardType":5,…}}`. Search by that postcode,
  `locations=[[14705,5,"00250"]]`, `cardType=101`, `limit=200`: 119 found, 119 returned, all in
  00250, all with coordinates. So `limit` of 200 works and location levels are 6 = municipality,
  5 = postcode (4 = district, from the page's own examples; my made-up district id returned mixed
  results, so treat level 4 as unverified).
- **No bounding-box or polygon parameter found** (not in the two bundles I read; the search code
  is in lazy chunks I did not download). An adapter would search by the postcodes (or
  municipalities) the drawn area touches and filter by the polygon itself, using the coordinates.
- `robots.txt` disallows `/api*` for every agent and blocks AI crawlers by name. Recorded, not a
  technical block.

**Vuokraovi** (`www.vuokraovi.com`, rent, Alma Media). 1 request, not refused.
- `https://www.vuokraovi.com/vuokra-asunnot/helsinki`: 200 to plain curl, 546 kB, server-rendered
  Next.js. `__NEXT_DATA__ → props.pageProps.initialAnnouncements`: `countOfAllResults` 4,577 and
  30 `announcements`, each with `friendlyId` (page `/kohde/<friendlyId>`), `addressLine1`,
  `addressLine2`, **`latitude`, `longitude`**, `searchRent`, `area`, `roomStructure`,
  `mainImageUri`, office. Location terms are codes like `FI_UUSIMAA_HELSINKI`, with district
  codes (`FI_UUSIMAA_HELSINKI_MALMI_ALAMALMI`) listed in the page. Paging not tested.

**Etuovi** (`www.etuovi.com`, sale, Alma Media, same platform). 2 requests (page + one script).
- `https://www.etuovi.com/myytavat-asunnot/helsinki`: 200 to plain curl, 1.0 MB, with
  `window.__INITIAL_STATE__` (30 listings with ids; `countOfAllResults` 7,109).
- Its client script names the endpoints: `POST /api/v2/announcements/search/listpage`,
  `POST /api/v2/announcements/mapsearch/clustermarkers`, `POST /api/v2/announcements/mapsearch/marker/<geohash>`,
  `GET /api/v2/location/suggestions?q=`. The state has `mapBoundingBox` and `mapSearchGeoJson`, so
  the map search takes a box, but I did not read the request body's shape or call it: **unverified**.
- `robots.txt` blocks named AI crawlers; the pages mention reCAPTCHA only for the lead form.

Not probed: Tori, Kiinteistömaailma, landlord sites (Lumo, SATO), Jokakoti.

### Rung 3 (links that carry the drawn area): none found

No portal was found to take a polygon or a box in a shareable URL. Oikotie and Etuovi have map
views (`/vuokra-asunnot-kartalla/<kunta>` on Vuokraovi is linked from its page), but their URL
parameters for a drawn area were not found without a browser. **Unverified either way**: needs a
look in a real browser (with the owner's OK).

### Rung 4 (rough links): by place, not by lat/lon

No radius or lat/lon template was found. What works:
- Vuokraovi: `https://www.vuokraovi.com/vuokra-asunnot/<municipality-slug>` (fetched: listings for Helsinki).
- Etuovi: `https://www.etuovi.com/myytavat-asunnot/<municipality-slug>` (fetched: listings for Helsinki).
- Oikotie: `https://asunnot.oikotie.fi/vuokra-asunnot?pagination=1&locations=[[<id>,<level>,"<name>"]]&cardType=101`
  (and `/myytavat-asunnot?…&cardType=100`). The page returned 200 but renders client-side, so the
  filter was confirmed only through the API with the same `locations` value. Needs Oikotie's
  location id per postcode or municipality (from `/api/3.0/location`), which could be captured
  once into the build.
These need a slug or id, not `{lat}`/`{lon}`: `roughLink` would need a "municipality slug"
placeholder, or the rung is skipped in favour of rung 2.

---

## 6. OSM specifics

- **Extract:** `https://download.geofabrik.de/europe/finland-latest.osm.pbf` (301 to
  `/europe/finland/finland-latest.osm.pbf`, then to the dated file): **779,905,908 bytes**
  (744 MiB), daily. Its `.poly` spans 19.02 to 31.62 E, 59.29 to 70.10 N, so Åland is inside.
  Mirror: `https://download.openstreetmap.fr/extracts/europe/finland-latest.osm.pbf`
  (200, 854,754,486 bytes, but dated 2026-11-23: stale on the day checked).
- **Admin levels** (OSM wiki `Template:Admin_level`, raw read): 2 country; 3 main areas
  (Manner-Suomi / Åland); **4 regions (maakunnat)**; 5 and 6 unused; 7 sub-regions (seutukunnat);
  **8 municipalities (kunnat / kaupungit)**; 9 villages / major districts; 10 city districts
  (kaupunginosat). The brief's "maakunta 6" is wrong: it is 4. People write the municipality after
  a place or street ("Kallio, Helsinki"; "Otakaari 1, 02150 Espoo"), so `show_level=8` with 4 as
  the level above: `AdminAreas((4, 8), show_level=8, home="Suomi")` (check the country
  relation's `name`: "Suomi / Finland" variants). Names are bilingual: `name`, `name:fi`,
  `name:sv`; Swedish-majority municipalities carry the Swedish name in `name`.
- **Speed limits** (OSM wiki "Default speed limits", citing the Road Traffic Act 729/2018 §9):
  **urban 50 km/h, elsewhere 80 km/h** unless signed; living street and pedestrian zone 20.
  There is no separate statutory motorway default in the table: motorways are signed (commonly
  120 in summer, 100 in winter: from general knowledge, unverified). Units km/h. Tag values in
  use (global taginfo, `FI:` prefix): `maxspeed:type` = `FI:zone40` 3,055, `FI:zone30` 2,859,
  `FI:urban` 768, `FI:rural` 241, `FI:zone50` 225, `FI:living_street` 65;
  `source:maxspeed` = `FI:urban` 1,080, `FI:rural` 168; `maxspeed=FI:urban` only 14. So `maxspeed`
  is almost always numeric; a `fi` roads profile needs km/h defaults and `FI:urban` → 50,
  `FI:rural` → 80, `FI:zoneNN` → NN.
- **Time zone:** `Europe/Helsinki` (confirmed in the GTFS `agency_timezone`). Åland's zone name
  is `Europe/Mariehamn`, same clock (from general knowledge).
- **Street words** (counted on 41,813 distinct Finnish and 10,088 Swedish street names in the
  Ryhti sample). Finnish names are one word with the type as the ending: **-tie** 62%, **-katu**
  9%, **-kuja** 8%, **-polku** 4%, then -raitti, -ranta, -kaari, -rinne, -mäki, -kaarre, -väylä,
  -aukio, -kierto, -portti, -puistikko; about 10% end in none of these (-saari, -niemi and bare
  place names are used as addresses in the countryside). About 4% have a space, usually a
  genitive plus the type as its own word ("Otto Mannisen tie", "Hämeen valtatie", "Vanhan-Mankkaan tie").
  Swedish: **-vägen** 52%, **-gatan** 9%, **-gränden / -gränd** 10%, **-stigen** 4%, -backen,
  -brinken, -bågen, -svängen, -stranden, -esplanaden, -allén, and "… väg" / "… gata" as separate
  words. Abbreviations people type ("k." for katu, "t." for tie, "g." / "v." in Swedish) are from
  general knowledge, not counted here.
- **Address order:** street then number: "Mannerheimintie 30"; then stair letter and flat:
  "Mannerheimintie 41 a 12" / "Rusthollarinkuja 9 A 07" (seen in listings); postcode before the
  town: "00100 Helsinki". The register writes number letters without a space ("19b"). Every
  bilingual municipality has two names for the same street ("Ulvilantie 2" = "Ulfsbyvägen 2"),
  and two post-town names ("Helsinki" / "Helsingfors"): both must find the same point.
  Country names to drop from the end of a query: "Suomi", "Finland", "FI".
- Search needs, compared with `nl`: number after the street (same), one-word streets recognised
  by ending (new list; avoid endings towns share: -saari, -niemi, -järvi, -lahti, -kylä, -mäki),
  Swedish aliases for streets and towns (new), ä/ö/å folding (accents already folded).

---

## 7. Bounding box and sanity places

- **bbox [19.0, 59.4, 31.7, 70.2]** (west, south, east, north): mainland plus Åland. Geofabrik's
  poly is 19.02 / 59.29 / 31.62 / 70.10; the address sample spans 19.48 to 31.45 E, 59.78 to
  70.09 N. Without Åland the west edge would be about 20.5.
- Sanity places (coordinates from the data fetched):
  1. **Helsinki** (city): Mannerheimintie 30, 00100, 60.1726 N 24.9330 E (Ryhti).
  2. **Tampere** (city): postcode 33100 at 61.4942, 23.7817 (GeoNames).
  3. **Aalto University**, Otakaari 1, 02150 Espoo: 60.1861, 24.8283 (Ryhti; Swedish alias
     "Otsvängen 1"). Second: University of Oulu, Pentti Kaiteran katu 1, 90570: 65.057, 25.468.
  4. **Mariehamn** (small town, Åland, Swedish-speaking): 22100 at 60.1007, 19.9438 (GeoNames
     AX.zip); tests the Åland edge and Swedish-only names. Or Rovaniemi 96100: 66.5317, 25.6993.
  5. **Postcode 00250** (Helsinki, Töölö): 119 Oikotie rentals; Oikotie's point 60.1789, 24.8857.

---

## What is missing or unverified

- No deprivation index; Paavo is too coarse in cities; the 250 m / 1 km grid is paid.
- No bulk address file from the publisher: a paged WFS (about 40 minutes), or the OpenAddresses copy.
- Whether the national GTFS dump double-counts services; Digitraffic's licence text.
- Whether Oikotie or Etuovi accept a box or polygon (API or URL); Etuovi's map-search body.
- Posti file terms; OSM address completeness; Digiroad; motorway default speeds.
- Not probed: Tori, Kiinteistömaailma, landlord sites.
