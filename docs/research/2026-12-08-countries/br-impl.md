# Brazil (`br`): implementation report, 2026-12-10

Branch `feat/sess-20261210-add-br` (worktree `home-area-helper-br`). Built only in the cloud
(`hah cloud`, one or two steps a run). The research report is `br.md`; what shipped is in
`DATA-SOURCES.md` and `DATA.md`, "Brazil (`br`)".

## Decisions (session's, for Andrew to check)

1. **The whole country as one region** (Andrew's whole-countries rule), not the research's five IBGE
   regions. Every step fitted a large builder (64 GB) except geocode, run on an xlarge (128 GB)
   on demand to be safe: 1 h 50 min for 52 million doors. Fernando de Noronha and Trindade are out.
2. **Our own hardship index** from IBGE's 2022 census per sector (no current index is published:
   IVS, IDHM and CIDACS's IBP are 2010): income of the heads of household (log), literacy, basic
   services (mains water, sewer, rubbish collection, a bathroom of the home's own). No protected
   ingredient, no caution.
3. **Sectors merged** to at least 1,000 people (median sector 414; 468,099 sectors became 146,104
   areas), only within a municipality, never across a favela's edge or between town and
   countryside. `zones.pmtiles` is 183 MB; central São Paulo's z8 tile about 700 kB (Paris 280 kB).
4. **Ranked within each state**, not across Brazil: ranked nationally, nearly all of central São
   Paulo was in the top tenth, so the filter couldn't tell its districts apart (Canada ranks within
   each province for the same reason). The help and the decile note say so.
5. **Addresses: CNEFE 2022**, 51.8 million doors with a number (of 111 million rows), title-cased
   without accents (IBGE writes none; OSM's spelling is shown where OSM has the street). Brasília's
   superquadra addresses have no numbers in CNEFE: the Federal District keeps 17,663 doors.
   **Held out: Cruz Alta (RS) and Mucuri (BA)**, where OSM numbers 98% and 97% of the doors.
6. **CEPs from CNEFE** (GeoNames has one per town), last in an address; the first five digits are
   an area of their own.
7. **Search** reads Brazilian addresses in the shared Portuguese tidy-up (`tidyBrazilian`): parts
   after a hyphen, the state's two letters, the bairro between street and town, "apto/bloco/casa",
   "CEP", a code before the town, and "Rod.", "Cel.", "Mal.", "N. Sra." and the like.
8. **Timetables**: SPTrans (with Metrô and CPTM lines), ARTESP (EMTU's metropolitan lines), Rio's
   buses and BRT, BHTRANS, Curitiba, Grande Recife, METROFOR, Porto Alegre (EPTC, 2025 file) and
   Ceará's intercity buses, read for Tuesday 2026-12-15 (`TRANSIT_DATE`). **Fortaleza's buses come
   from ETUFOR's 2022-23 file**: the current one has no weekday trips. **Natal's community feed is
   left out** (made from Moovit's data, a median 40.6 km/h as the crow flies). Nothing keyless for
   Brasília, Salvador, Campinas' city buses, Goiânia, Manaus, Belém, Rio's metro, trains or VLT.
   **Rebuild transit in January** (BHTRANS, Curitiba and ARTESP files end 2026-12-31; ARTESP's URL
   changes with each file).
9. **Homes: QuintoAndar on the map** (keyless box search; robots.txt allows it), **ZAP Imóveis**
   after it only through a Brazilian proxy (Cloudflare; standing yes, 100 a day), ZAP and VivaReal
   box links. Mercado Livre (reCAPTCHA) and OLX (ignores the area) not usable.

## Numbers

- Runs: converter `20261210-222349-a958`; zones `20261210-234818-0008`; roads `20261210-223330-17f2`;
  walkability `20261210-231041-458e`; geocode `20261210-234504-2f8e`; basemap/transit
  `20261210-233800-690d`/`20261210-234230-4712`; validated `20261211-022648-8644` (26 checks, 0
  failed). Published as `br/2026-12-10` (run `20261211-030854-063e`: validated against live, `hah
  plausible` 0 blocking); live corpus 91.4% and the named searches pass against data.homearea.info.
  The publish's CDN cache purge failed ("Authentication error"): regions.json caught up after its 5 minutes.
- 146,104 zones; 51.7 million doors (35,601 held out) and 1.66 million OSM addresses; 862,840 CEPs;
  2,232,578 connections (no feed at 0); geocode 3.2 GB, the whole build 5.1 GB.
- `hah plausible`: 0 blocking; Salvador `no-timetable` accepted. São Paulo transit 30 = 4.2× walk 30.
- Corpus 91.4% first right of 660 (addresses 81–86%: the held-out towns' OSM addresses are filed
  under districts, Itabatã for Mucuri; towns 99%; CEPs 100%).
- Search fixes for every region (`geocode.ts`): when "<word>-<town>" keys fill every lookup try,
  the rarest word on its own is looked up too ("Rua Procópio Gomes 211, Cruz Alta" found nothing);
  a place under its own name gets a tenth more rank than one with it only as an old name ("Paraty"
  was Araquari). Live corpus of every published region (70 of them, 2026-12-11) and the live named searches (701) re-run with them: all above their floors.

## Gotchas

- `hah cloud --cache` takes folders only: a file's path ("osm/brazil-latest.osm.pbf") makes an
  empty folder of that name on the builder, and the step then fails reading it ("Is a directory").
- IBGE's FTP is slow from AWS: the converter took 30 minutes, mostly downloading 4.8 GB.
- `git stash` in a worktree with nothing to stash pops another branch's stash (the list is shared).

## Left undone

- TravelTime references (ask Andrew). Brasília's addresses (a converter for SQS/SQN/QI forms).
- Salvador's 2024 unofficial timetable copy; Imovelweb through a Brazilian IP.
