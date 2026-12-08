# Czechia (`cz`): data sources, researched 2026-12-08

"Verified" = fetched in this session (curl HEAD/GET, HTTP range reads of zips, or WebFetch).
"Unverified" = memory or a search snippet only.

Overall: **medium, leaning easy**. Addresses, postcodes, boundaries and homes are among the best
found for any country (RÚIAN is complete and CC BY 4.0; Sreality's JSON search takes a bounding
box without a key). Transit has no official national GTFS but a daily community conversion of
the national timetable register exists. The compromise is the neighbourhood measure: the census
publishes education, unemployment and tenure only down to municipality and city borough, so the
big cities without boroughs are one area each unless the 1 km grid is blended in.

## 1. Neighbourhood measure

### 1a. ČSÚ census 2021 open data: municipality (obec) and city borough (recommended base)

- Publisher: Český statistický úřad. Page (verified): `https://csu.gov.cz/produkty/vysledky-scitani-2021-otevrena-data`
  (about 110 CSV datasets, each with a metadata JSON). Files are at
  `https://csu.gov.cz/docs/107508/<uuid>/<name>.csv?version=1.0`; the exact links are saved in
  `docs/research/2026-12-08-countries/cz/csvlinks.txt`.
- Format: CSV, UTF-8, comma, quoted, long form: one row per (indicator, category, area).
  Common columns: `idhod, hodnota` (the value), `ukaz_kod`, `<dimension>_cis, <dimension>_kod`,
  `uzemi_cis` (the level), `uzemi_kod` (the area's code), `sldb_rok, sldb_datum, ukaz_txt,
  <dimension>_txt, uzemi_txt` (and `uzemi_typ` in some files).
- **Levels in every socio-economic file** (`uzemi_cis`; counted in three downloaded files):
  `43` municipality (**6,254**), `44` městský obvod / městská část (**142**: Prague's 57 city
  parts, Brno's 29, Ostrava's 23, Plzeň's 10, …), `65` ORP (206), `72` Prague's 22 administrative
  districts, `101` okres (77), `100` kraj (14), `99`, `97` state.
  `uzemi_kod` at level 43 is the RÚIAN municipality code (`OBCE_P.KOD`, e.g. 500852); level 44
  should be the RÚIAN MOMC code (not cross-checked).
- Files opened:
  - `sldb2021_vzdelani.csv` (9.4 MB, 53,792 rows): residents 15+ by education: `Bez vzdělání`,
    `Základní vč. neukončeného`, `Střední vč. vyučení (bez maturity)`, `Úplné střední (s
    maturitou)…`, `Vyšší odborné, konzervatoř`, `Vysokoškolské`, `Nezjištěno`, and blank = total.
  - `sldb2021_aktivita_pohlavi.csv` (52 MB, 282,408 rows): economic activity by sex: `Pracovní
    síla`, `Zaměstnaní`, **`Nezaměstnaní`**, `Mimo pracovní sílu`, `Nepracující důchodci`,
    `Žáci, studenti`, … (take `pohlavi_txt` blank = both sexes).
  - `sldb2021_byty_uzivani.csv` (6.8 MB): occupied dwellings by tenure: `ve vlastním domě`,
    `v osobním vlastnictví`, **`nájemní/pronajatý`**, `družstevní`, …
  - Also listed, not opened: `sldb2021_byty_plyn/vodovod/vytapeni…` (dwelling amenities),
    `sldb2021_byty_osoby`, `sldb2021_byty_mistnosti` (overcrowding can be derived),
    `sldb2021_klasif_pohlavi` (occupation classes).
- **Protected: leave out** `sldb2021_narodnost*` (ethnicity), `_obcanstvi*` (citizenship),
  `_vira*` (religion), `_jazyk*` (mother tongue), `_stav*` (marital status), `_vek*` (age),
  `_pocetdeti`, `_domacnosti_*` (family status), `_bydlnaroz` (birthplace). Clean: education,
  economic activity (unemployment share of the labour force), tenure, dwelling amenities,
  occupation.
- No income in the census (Czechia has no small-area income data that I found).
- Size of areas: Czech municipalities are tiny (median a few hundred people), so most of the
  country is finer than needed. The problem is cities: Prague 57 parts (Praha 4 has 130,000
  people), Brno 29, Ostrava 23, Plzeň 10; **cities with no boroughs in the data** (e.g. Olomouc,
  České Budějovice, Hradec Králové, about 100,000 each) are a single area.
- Higher/lower: counts; we standardise and rank ourselves (`acs.py` recipe: low education,
  unemployment, renting, dwellings without amenities).
- Licence: not read on the page in this session (ČSÚ open data is generally CC BY 4.0: unverified).

### 1b. Below the municipality: only population

- `sldb2021_obyv_byt_cob_zsj.csv` (20 MB, 156,388 rows, verified): population and dwellings for
  část obce (15,104), **základní sídelní jednotka, ZSJ (23,583)**, and their "díl" splits
  (24,342 / 15,165). Indicators: `Počet obyvatel s obvyklým pobytem`, `Počet bytů`. Nothing
  socio-economic at ZSJ level is published as open data (the lead's hope does not hold).
- **Eurostat Census 2021 1 km grid** (verified; details in
  `docs/research/2026-12-08-countries/ee.md` section 1a):
  `https://gisco-services.ec.europa.eu/census/2021/Eurostat_Census-GRID_2021_V3.zip`. Czechia:
  80,134 cells, 44,323 populated, population 10,587,323; `EMP` (employed) present in 42,474
  populated cells; cell population median 44, 90th percentile 454, max 23,252; 670 cells over
  3,000 people hold 3.68M. Employment rate `EMP / Y_1564` is the one usable ingredient; `NAT/
  EU_OTH/OTH` (birthplace) and age must be left out. This is the way to split Prague's big
  parts and the borough-less cities.

### 1c. Published index: Index sociálního vyloučení (municipality only; a validation target)

- Publisher: Agentura pro sociální začleňování (Ministry of Regional Development). Report for
  2023 read (PDF, verified): `https://mmr.gov.cz/getmedia/56ad22e8-10d9-4683-a56b-9d60641aa9db/ASZ_zprava_ISV_2023.pdf.aspx?ext=.pdf`.
- A 30-point scale, **30 = most excluded**; per municipality, yearly; five dimensions: housing
  benefit (příspěvky na bydlení), subsistence benefit (příspěvky na živobytí), people in debt
  enforcement (osoby v exekuci), registered job seekers, early school leaving. All five are
  clean (none is a protected characteristic). 539 municipalities scored 8+ in 2023.
- **A per-municipality data download was not found** (the report has maps and tables by region;
  the site `socialni-zaclenovani.cz` was not explored). If the table can be had, it is the
  official index for 6,254 municipalities, but it says nothing inside a city. Use it to validate
  an own index (rank correlation), or as the measure outside the big cities.

### Recommendation

Own index from 1a (education, unemployment, tenure/amenities) on municipalities + boroughs;
inside Prague, Brno and the borough-less cities, refine with the grid employment rate (1b) or
accept coarse areas for a first version. Validate against 1c if its table can be obtained.

### Boundaries: RÚIAN (ČÚZK), verified

- **Shapefile export of the whole state, rebuilt daily: `https://services.cuzk.gov.cz/shp/stat/epsg-5514/1.zip`**
  (252.9 MB, Last-Modified 2026-12-07; `services.cuzk.cz` serves the same). Read by range requests:
  12 layers: `OBCE_P` (municipalities, 6,258; fields `KOD, NAZEV, POU_KOD, ORP_KOD, OKRES_KOD,
  LAU1_KOD, LAU2_KOD, NUTS3_KOD, VUSC_KOD, STATUS_KOD, …`), **`ZSJ_P` (23,604 basic settlement
  units; `KOD, NAZEV, KATUZE_KOD, OBEC_KOD, …`; 139 MB shp)**, `KATUZE_P` (cadastral areas),
  `OKRESY_P`, `VUSC_P` (regions), `ORP_P`, `POU_P`, `STATY_P`, `REGION_P`, `VO_P`, `STU_P`, `PRARES_P`.
  CRS S-JTSK / Krovak East North (EPSG:5514); DBF encoding cp1250.
- **The city boroughs (MOMC, level 44) are not in this export.** They are in RÚIAN's VFR (XML/GML)
  files and in the address CSV as a code per address (`Kód MOMC`); a polygon file for them was
  not located (try the VFR state file "ST_UKSH" or ČÚZK's INSPIRE AU download; OSM has them as
  `admin_level=10`… per the wiki table level 9 "městské části / městské obvody": a workable fallback).
- Join: `OBCE_P.KOD` = census `uzemi_kod` (level 43); `ZSJ_P.KOD` = `uzemi_kod` (level 47).
- Licence: CC BY 4.0 (ČÚZK's terms page and geoportal metadata, via search summary; ČÚZK's own
  page not opened this session).

## 2. Addresses: RÚIAN address points. Excellent.

- **`https://vdp.cuzk.gov.cz/vymenny_format/csv/<YYYYMMDD>_OB_ADR_csv.zip`** where the date is the
  last day of the previous month (verified HEAD: `20261130_…` 63.4 MB, `20261031_…` 63.4 MB;
  `vdp.cuzk.cz` 302s to `vdp.cuzk.gov.cz`). The server was slow (a full download stalled at
  15 MB); read by range requests instead.
- Contents: **6,258 CSV files**, one per municipality (`CSV/20261130_OB_<kód obce>_ADR.csv`),
  355 MB uncompressed. Row count not totalled (about 3 million by size: unverified).
- Format: semicolon, **cp1250**, header in Czech:
  `Kód ADM;Kód obce;Název obce;Kód MOMC;Název MOMC;Kód obvodu Prahy;Název obvodu Prahy;Kód části obce;Název části obce;Kód ulice;Název ulice;Typ SO;Číslo domovní;Číslo orientační;Znak čísla orientačního;PSČ;Souřadnice Y;Souřadnice X;Platí Od`
  e.g. `8053324;500020;Petrov nad Desnou;;;;;119792;Petrov nad Desnou;;;č.p.;1;;;78814;559166.46;1075134.09;2013-12-03T00:00:00`.
- CRS: S-JTSK. **`Souřadnice Y` and `X` are positive S-JTSK values (Y westing, X southing): for
  EPSG:5514 use easting = −Y, northing = −X.**
- Czech numbering: `Číslo domovní` is the building number (`Typ SO` `č.p.` descriptive or
  `č.ev.` registration), `Číslo orientační` (+ letter in `Znak`) the street number. People write
  "Vinohradská 1896/46" or just "Vinohradská 46"; villages have no street: "Petrov nad Desnou 1".
  Index both numbers.
- Licence: CC BY 4.0 (as above). Hold-out by municipality is trivial (one file each).
- OSM's Czech addresses were imported from RÚIAN (OSM wiki "Cs:Import adres z RUIAN", search only).

## 3. Postcodes

- Format: PSČ, 5 digits written "110 00", before the town: "Vinohradská 46, 120 00 Praha 2".
  In RÚIAN without the space (`78814`).
- Source: the `PSČ` column of the address file (every address has one): centre of each code's
  addresses, as for nl.
- GeoNames `https://download.geonames.org/export/zip/CZ.zip` (verified, 213 kB): 15,507 rows,
  **2,694 distinct codes**, full 5-digit, written "100 00". A cross-check only.

## 4. Public transport (GTFS)

No official national GTFS. The national timetable register (CIS JŘ, Ministry of Transport)
publishes raw data openly, and a community project converts it daily:

| Feed | URL (all verified HEAD 200, keyless) | Size | Notes |
|---|---|---|---|
| **All trains (CZPTT)** | `https://motis.obehy.cz/get-feeds/cz-czptt-gtfs.zip` | 93.4 MB | 43 agencies (České dráhy, RegioJet…, plus cross-border ŽSR, ÖBB, DB, PKP IC), 9,437 routes; feed_info: "Oběhy project (via jrutil-rs)", valid 2025-12-14 to 2026-12-20 (the timetable year; a new year starts mid-December). shapes 347 MB unzipped. |
| **National buses (JDF)** | `https://motis.obehy.cz/get-feeds/cz-jdf-filtered-gtfs.zip` | 25.8 MB | 215 agencies, 4,015 routes (regional and long-distance buses, some trams/trolleybuses); "filtered" = with the systems that publish their own feeds taken out (per Mobility Database's note on the older copy: PID, IDS JMK, FlixBus, PMDP). stop_times 300 MB unzipped. |
| Prague + Central Bohemia (PID) | `https://data.pid.cz/PID_GTFS.zip` | 53.5 MB | official; licence page `https://pid.cz/o-systemu/opendata/` (CC BY per memory: unverified this session) |
| South Moravia (IDS JMK, Brno) | `https://www.arcgis.com/sharing/rest/content/items/379d2e9a7907460c8ca7fda1f3e84328/data` | 9.0 MB | official, via data.brno.cz |
| Zlín region (IDZK) | `https://hoermalmeister.github.io/gtfs-rehost/idzk/id-zk-all.zip` | 1.5 MB | community rehost |
| Olomouc (DPMO) | `https://www.dpmo.cz/doc/dpmo-olomouc-cz.zip` | (200, no length) | official |

- The Oběhy feeds are listed in Transitous's `feeds/cz.json` (verified:
  `https://raw.githubusercontent.com/public-transport/transitous/main/feeds/cz.json`) with
  licence **CC0-1.0**; obehy.cz's own licence statement was not read.
- Raw official data (verified, open directory, no login): `https://portal.cisjr.cz/pub/` →
  `JDF/JDF.zip` (130.5 MB, bus timetables in the Czech JDF format, updated daily),
  `draha/celostatni/szdc/<year>/` (rail, XML), `netex/` (NeTEx). So the lead's "needs
  registration" is out of date. Not GTFS: would need jrutil or similar.
- Dead or broken: Mobility Database's "Czech national bus feed JDF" (mdb-2904,
  `owncloud.cesnet.cz/…/IMvVXZIHOuORDrB/download`) **404**; Plzeň PMDP `https://jizdnirady.pmdp.cz/jr/gtfs`
  **500**; Liberec `https://www.dpmlj.cz/gtfs.zip` **404**.
- Mobility Database: 9 feeds tagged CZ, 6 active (PID, Olomouc, IDS JMK, the dead JDF link,
  Plzeň, and a Norwegian aggregate mis-tagged).
- Overlap to handle: PID trains are in both PID and CZPTT; pick one per operator.
- FlixBus / RegioJet coaches: not checked (RegioJet buses are in JDF).

## 5. Homes

1. **API with a free tier: none official found** (not searched beyond the portals).
2. **Sreality.cz (Seznam; the dominant portal): its public JSON search takes a bounding box. Verified.**
   - The lead's `…/api/cs/v2/estates` is gone (**404**). The current endpoint:
     `https://www.sreality.cz/api/v1/estates/search?category_main_cb=<1 flats|2 houses>&category_type_cb=<1 sale|2 rent>&limit=<n>&offset=<n>&lat_min=<s>&lat_max=<n>&lon_min=<w>&lon_max=<e>`
   - Test (plain curl, browser User-Agent, no key or cookie): rent, flats, a box over central
     Brno (49.18–49.21, 16.59–16.63) → HTTP 200 JSON, `pagination.total` 279, 60 results, **all
     60 inside the box**. Without a box: total 12,342 rentals nationally.
   - Each result: `hash_id`, `advert_name` ("Pronájem bytu 2+1 112 m²"), `price`, `price_czk`,
     `price_czk_m2`, `price_unit_cb` (per month), `category_*_cb`, `advert_images` (`//d18-a.sdn.cz/…`),
     `locality` {`gps_lat`, `gps_lon`, `street`, `housenumber`, `citypart`, `city`, `district`,
     `region`, `inaccuracy_type` ("street" when the point is the street, not the house)},
     distances to POIs, `premise` (agency). Listing page:
     `https://www.sreality.cz/detail/…/<hash_id>` (exact path pattern not checked).
   - No polygon parameter found (the page data mentions `locality_radius` only): fetch the
     area's box and clip to the polygon ourselves. Three requests made in total; no refusal.
   - Sreality's terms were not read.
   - **Bezrealitky.cz** (owner-direct listings): search page fetched once (200):
     `https://www.bezrealitky.cz/vyhledat?offerType=PRONAJEM&estateType=BYT&regionOsmIds=R<osm relation id>`;
     its `__NEXT_DATA__` holds listings with `gps {lat, lng}`, address, price, charges, surface.
     Areas are OSM relation ids, not boxes; its GraphQL API (`api.bezrealitky.cz`) may take a
     boundary: unverified.
   - **Reality.iDNES.cz**: `https://reality.idnes.cz/s/pronajem/byty/brno/` fetched once (200, 29
     listings in the HTML); has a radius parameter `s-rd`; map/box parameters not found.
3. **Drawn polygon in a link: not found** on any of the three (not tested in a browser).
4. **Box link (verified by fetch): Sreality's own search page takes the same box with hyphens:**
   `https://www.sreality.cz/hledani/<pronajem|prodej>/<byty|domy>?lat-min={south}&lat-max={north}&lon-min={west}&lon-max={east}`
   The page's embedded data showed total **279** for the Brno box (the same as the API); with
   underscores (`lat_min=`) the box is ignored (12,335 national). Whether the page then shows
   a map or a list was not seen (no browser).

Ladder result: rung 2 (Sreality JSON by box) and rung 4 (Sreality box link) are both ready;
rung 3 open.

## 6. OSM specifics

- Extract (verified): `https://download.geofabrik.de/europe/czech-republic-latest.osm.pbf`, 955 MB (2026-12-07).
- `admin_level` (OSM wiki, verified): 2 state; 4 regions (kraje, 14); 5 districts (okresy) and
  Prague's municipal districts; 6 ORP; 7 POÚ; **8 municipalities (obce)**; 9 boroughs of
  statutory cities (městské části / obvody); 10 local committees. People write "Telč, okres
  Jihlava" or the region; Czech town names repeat a lot, and the district is the usual
  disambiguator: use (6 or 5, 8), showing **5 (okres)** with the region (4) as an alternative. Test with real queries.
- Implied speeds (OSM wiki, verified): living street 20; **urban 50**; **rural 90**; rural
  motorroad 110; **motorway 130**; urban motorway/motorroad 80. `maxspeed` values `CZ:urban`,
  `CZ:rural`, `CZ:motorway`…: unverified.
- Time zone: Europe/Prague.
- Streets: number after the street ("Vinohradská 46", "nám. Míru 9"); most street names carry no
  type word (adjective or genitive forms: "Vinohradská", "Na Příkopě"); words that do appear:
  `ulice` (ul.), `třída` (tř.), `náměstí` (nám.), `nábřeží` (nábř.), `sady`, `alej`, `cesta`.
  Diacritics (á č ď é ě í ň ó ř š ť ú ů ý ž) are often left out when typing: fold them.
  Country names to drop: Česko, Česká republika, Czechia, Czech Republic, CZ, ČR.

## 7. Box and sanity places

- Box [west, south, east, north]: **[12.09, 48.55, 18.86, 51.06]** (from memory of the
  country's extremes; not computed from data).
- Places: Praha (50.088, 14.421); Brno (49.195, 16.608); Masarykova univerzita, Brno
  (Žerotínovo nám. 9; about 49.199, 16.605) or Univerzita Karlova (Ovocný trh 5, Praha); small
  town Telč (49.184, 15.453); postcode 602 00 (Brno-střed) or 788 14 (Petrov nad Desnou, seen
  in the address file). Coordinates from memory.

## Not done / open

- The address file was read by range requests (header and two municipalities), not counted in full.
- Borough (MOMC) polygons: a ready file not located.
- Index sociálního vyloučení: per-municipality table not found.
- Licence texts of ČSÚ open data, ČÚZK, PID and obehy.cz were not opened on the publishers' own pages this session.
- Sreality terms; Bezrealitky's API; a drawn-polygon link on any portal.
