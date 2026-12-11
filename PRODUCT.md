# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

Public-first: design for a house-hunter who arrives cold (from search or a shared link),
knows nothing about the tool, and decides within seconds whether it is useful. They are looking
in a region the site has data for: Great Britain, the Netherlands, or a US state (the first five, South
Carolina, North Carolina, Texas, New York and California, and since 2026-12-08 every other state and DC). The owner's own
power-user needs (several targets, fine-grained filters) must stay reachable, but not in the
stranger's way. House-hunting happens on phones, so mobile is the primary device; there is no
traffic data to say otherwise.

Confirmed personas (Andrew, 2026-11-29). All four are real; none may be a second-class path.

- **Neighbourhood-first explorer (the owner's own persona).** Works remotely or is car-free.
  Deprivation and walkability are the primary criteria; there is no commute target. "The most
  walkable parts of Leeds", "this town, minus the rough bits".
- **Single-commute relocator.** New job, one workplace, a commute limit. Wants a shortlist of
  areas and portal alerts quickly. Little interest in deprivation domains.
- **Two-commute couple.** Two workplaces, possibly different travel modes. "Near both", and the
  trade-offs between them.
- **Family: schools plus commute.** A commute plus a good neighbourhood (least deprived, the
  education domain), maybe walkability for the kids.

Cross-cutting situations: a returning user with a saved search, and someone opening a link
their partner shared.

## Product Purpose

Answer "where could I live?" on a map, from any mix of three independent criteria (commute,
walkability, deprivation), then show the homes in each matching area: as pins on the site's
own map where the region has a listings service (the US states), or by handing the area to
a property portal where it does not (Great Britain).

Success today: the user sees an area that matches what they care about and opens a real
listing from it, on Redfin or Realtor.com from a pin, or on Zoopla, Rightmove or OnTheMarket
through the area's portal link.

## Positioning

- Starts from the person's criteria and draws the area, where portals start from a place name
  the user must already know.
- Commute, walkability and deprivation are independent and optional: a search can have no
  commute at all.
- Static and private: every search is computed in the browser from open data, with no
  accounts, no API keys and no tracking. Nothing about a search is sent anywhere, with one
  exception the person chooses: pressing "Show homes" sends that area's outline, rent or buy,
  and the price and bedroom limits to homearea.info's own listings server, after a Cloudflare
  check that a person is asking; listing photos then load from the property sites.
- Free, with open and inspectable methods (OSM-based walkability, official deprivation indices).

## Operating Context

- Used alongside property portals: the portal links carry the result area's outline.
  Zoopla and OnTheMarket honour holes in the area; Rightmove ignores them.
- Searches are shared as links (format v3; v2 and 2019 links still import) and saved in the
  browser.
- The first screen says what the site is before asking anything more than the first question: who
  it is for (anyone looking for a place to rent or buy), the idea (find the right area first,
  leaving out the rough parts of town), how it works in three steps, and what is coming soon.
  It shows every time, to everyone, including after Start again (`app/src/intro.ts`). Andrew,
  2026-12-09: the site needs one consistent home screen, a returning visitor may need the
  reminder, and a demo shouldn't need "Clear and start again" first. The pitch sits on the very
  first question only: once a country has been picked, step 1 keeps How it works, which covers
  the same ground.
- A search computes in the browser in seconds, and re-runs automatically when inputs change.
- Coverage: Great Britain, with deprivation from England (IoD2025), Wales (WIMD 2025) and
  Scotland (SIMD 2020v2); the Netherlands, with the government's Leefbaarometer 2024
  (liveability, and its five dimensions) ranked among Dutch neighbourhoods, in English and in
  kilometres; and US states (South Carolina, North Carolina, Texas, New York and California, then from
  2026-12-08 every other state and DC, built the same way from one command), each with the site's own
  economic-hardship index from Census survey data, ranked within the state. Each region is a
  separate data build with its own address (`/gb`, `/nl`, `/us/sc`, `/us/nc`, `/us/tx`, `/us/ny`, `/us/ca`, and `/us/<state>` for every other state). Each state's map
  reaches about 30 miles over its line, so the two Carolinas overlap around Charlotte. On a
  first visit to the bare address the app asks "Where are you looking?"; after
  that the choice is remembered, and a share link always opens in its own region (a link with
  no region is Great Britain's). Saved searches are kept per region. The region shows in the
  header on every screen and changes from there. Someone who used the site before regions
  existed is assumed to be in Great Britain, unless their browser's clock says they are in the
  Americas or the Netherlands, in which case they are asked. The question lists a country's regions together, by
  name; in the Americas the US states come first (the clock can't tell one state from another),
  and on Amsterdam time the Netherlands.
- More countries since 2026-12-08, each one region with its own address, in English and
  kilometres, each with public transport from its timetables: **New Zealand** (`/nz`: the
  University of Auckland's Index of Multiple Deprivation 2023, overall and seven domains with
  crime among them, ranked among New Zealand's neighbourhoods; homes on the site's map from
  homes.co.nz); **Ireland** (`/ie`: the whole island's roads, and for the Republic the Pobal HP
  Deprivation Index 2022 per Small Area, with education and employment from the 2022 census;
  Eircode areas); **Northern Ireland** (`/nir`, in miles: the official NIMDM 2017,
  overall and seven domains with crime, over 4,537 Small Areas; BT postcodes; no timetables
  yet). Ireland and Northern Ireland have no source of homes yet: their Homes button says so
  and asks for one. **Norway** (`/no`: household income after tax per delområde, from
  Statistics Norway, the only open small-area figure; every address from the national register;
  FINN.no links that carry the drawn area) and **Belgium** (`/be`: the middle tax declaration's
  income per statistical sector, from Statbel; addresses in Dutch, French and German from the
  national register; Immoweb links that carry the drawn area). **Australia** (`/au`: the ABS's
  SEIFA 2021 Index of Relative Socio-economic Disadvantage per SA1, with SEIFA's education and
  occupation index, income and employment; every G-NAF address; homes on the site's map from
  view.com.au, rents by the week); **Sweden** (`/se`: Statistics Sweden's socio-economic
  ingredients per DeSO; rentals on the site's map from HomeQ; nothing yet for buying);
  **Finland** (`/fi`: the site's own index from Statistics Finland's postcode-area figures;
  homes on the site's map from Oikotie); **Iceland** (`/is`: the site's own index for the 205
  census small areas; a rental link by map box; nothing yet for buying); **Luxembourg**
  (`/lu`: salaries and unemployment per commune; athome.lu links that carry the drawn area);
  **Czechia** (`/cz`: the site's own index per municipality and city borough; every RÚIAN
  address; homes on the site's map from Sreality); **Denmark** (`/dk`: the site's own index of
  work and education per parish from Statistics Denmark; every DAR address; homes for sale on the
  site's map from Boligsiden, rentals from BoligPortal, Boligsiden links that carry the drawn area);
  **France** (`/fr`, the mainland and Corsica: the French European Deprivation Index (F-EDI 2021)
  per IRIS, with a caution, and Insee's income, education and employment; every Base Adresse
  Nationale address; homes to rent and buy on the site's map from Bien'ici, and Bien'ici links
  that carry the drawn area);
  **Spain** (`/es`: the mainland and the Balearic Islands; the site's own index of
  income, poverty, work and education per census section from INE; every CartoCiudad address;
  homes to rent and buy on the site's map from Fotocasa, and Fotocasa links that carry the drawn area);
  **Germany** (`/de`: the Robert Koch Institute's GISD per municipality, as published, one value
  for a whole city; the official house coordinates of fifteen Länder, OpenStreetMap's in Bavaria;
  homes to rent and buy on the site's map from ImmoScout24, and ImmoScout24 links that carry the
  drawn area); **Portugal** (`/pt`: the mainland; the site's own index of income, work, education
  and overcrowding per parish from INE, coarse in Lisbon and Porto; INE's 2.3 million addresses;
  homes to rent and buy on the site's map from Casa Sapo, and Imovirtual links that carry the drawn
  area). **Estonia** (`/ee`: our own index of hardship, half from the 2021 census's employment
  rate on a 1 km grid shared out by where homes are, half from each municipality's or Tallinn
  district's unemployment and education, ranked in tenths of people; every address in the
  national address system; homes on the site's map from City24, to rent and for sale). **Switzerland** (`/ch`: the Federal Tax Administration's median equivalised net
  income per commune, one value for a whole town; every address in swisstopo's official
  directory, read in German, French and Italian; homes on the site's map from Flatfox, mostly to
  rent, and Flatfox links for the box round the drawn area). **Austria** (`/at`: the site's own
  index of unemployment and education per commune, Vienna by district, from Statistik Austria;
  every address in the national address register; Vienna's city network and ÖBB's trains, no
  regional buses; homes to rent and buy on the site's map from willhaben, and willhaben links
  nearest the drawn area first). **Poland** (`/pl`: the site's own index of hardship, half from
  the 2021 census's employment rate on a 1 km grid (each square its own area in the bigger towns),
  half from each gmina's or Warsaw district's unemployment, education and income tax; every
  address in the national register of address points; every train and the timetables of 33 city
  networks; homes to rent and buy on the site's map from Otodom, and Otodom links that carry the
  drawn area). **Hong Kong** (`/hk`: the Health Bureau's household economic status index (GHESI)
  nearest the drawn area first). **Italy** (`/it`: the site's own index of employment and schooling
  for areas of about 1,500 to 3,000 people, from ISTAT's census sections, with income per commune
  beside it; every address in ANNCSU, the national archive of house numbers; Trenitalia, Italo and
  sixty city and regional networks; homes to rent and buy on the site's map from Subito, and
  Idealista links that carry the drawn area). **Hong Kong** (`/hk`: the Health Bureau's household economic status index (GHESI)
  per small area, as published; every building in the government's address file, with its estate
  and building names; MTR, buses, minibuses, trams and ferries; homes to rent and buy on the site's
  map from Centaline, no portal link). **Mexico** (`/mx`: CONAPO's urban marginalisation index per
  census tract (AGEB), as published, towns and cities only; INEGI's 12.9 million addresses; Mexico
  City's Metro, Metrobús and buses, Guadalajara's, Mérida's, Querétaro's and a dozen smaller
  networks; homes to rent and buy on the site's map from Inmuebles24, and Mercado Libre links for
  the box round the drawn area). **Chile** (`/cl`: the mainland and Chiloé, opening on Santiago;
  the site's own index of schooling, skilled work and unemployment per urban census zone from the
  2024 census, towns and cities only; INE's 3.6 million addresses; Santiago's Metro, buses and
  trains, the city buses of 18 other cities (2025's timetables) and FlixBus; homes to rent and buy
  on the site's map from Goplaceit and Portal Inmobiliario, and Portal Inmobiliario links for the
  box round the drawn area). **Singapore** (`/sg`: the site's own score of the type of home
  people live in per URA subzone, from the General Household Survey 2025 (no income figures are
  published for areas this small); OneMap's buildings and HDB's blocks, with condominium and estate
  names and six-digit postal codes; buses, MRT and LRT on a timetable the site estimates from open
  data (no official one is published); homes to rent and buy on the site's map from 99.co, and
  99.co links round the drawn area). **Brazil** (`/br`, the whole country as one region: the site's own
  index of income, literacy and basic services per census sector from IBGE's 2022 census, small
  sectors merged to about 1,000 people, favelas kept apart; IBGE's 52 million census addresses and
  every CEP; São Paulo's buses, metro and trains, the state's metropolitan buses, Rio's buses and
  BRT, Belo Horizonte, Curitiba, Recife, Fortaleza and Porto Alegre, nothing for Brasília or
  Salvador; homes to rent and buy on the site's map from QuintoAndar, then ZAP Imóveis, and ZAP and
  VivaReal links for the box round the drawn area). **Canada** (`/ca`, the whole country since 2026-12-09; `/ca/on`, Ontario alone before it, redirects
  there), each province ranked within itself: Statistics Canada's
  Canadian Index of Multiple Deprivation 2021 per dissemination area (its four dimensions), with
  income, education and employment from the 2021 census, every address from the
  National Address Register, postal codes, homes for sale on the site's map from Redfin.ca and
  a Kijiji link for rentals. A clock in one of these countries puts it first in "Where are you looking?".
  How each was chosen and built: `docs/DATA-SOURCES.md`, "Countries added on 2026-12-08".
- The US states have no property-portal links (no US portal takes a drawn area in a link);
  their homes come from the site's own listings service and are shown on its map.
- The Netherlands has both (since 2026-12-06): Funda links that carry the drawn area, and Funda
  homes on the site's map through the listings service (`docs/DATA-SOURCES.md`, "Funda").

## Capabilities and Constraints

- Commute: one or more targets (workplace, station, school), minutes per mode (walk, cycle,
  drive, and where the region has timetables bus, coach, train and any public transport),
  combined as "near all" or "near any". Travel time means arriving at the target by 09:00 on a
  weekday; public transport times follow one ordinary Tuesday's timetable and include the wait.
- Driving times are less accurate than walking and cycling (see `docs/ACCURACY.md`).
- Finding a place: one box takes what people copy from a map app (an address, a business or
  building, a postcode or ZIP code, a town, coordinates, a map link, a Plus Code) or "where I
  am now", all from the region's own files. A place in another region is offered there.
  Google's short links can't be read without asking Google, so the app says how to get the
  full link.
- "Where to look": around a place with a radius, or the current map view. Required when there
  is no commute target.
- Walkability: a 0 to 100 score like Walk Score, from OpenStreetMap; minimum-score filter and
  map shading.
- Deprivation: deciles relative within each nation (10 = least deprived), overall and by
  domain (income, crime, health, education, access to services, housing, living environment).
  In a US state the one measure is economic hardship: deciles among that state's census
  block groups (10 = least hardship), which stops at the state line. A region's measures, and
  the words for them, come from its data manifest. Where a region has a published index we use
  it (Andrew, 2026-12-08); where its score counts something like disability, lone parents or
  ethnicity, a one-line reminder sits under that filter while it is in use: use it to
  understand an area, not to rule people out.
- Results: the matching area as polygons, areas ruled out by filters, per-area portal links
  for rent or buy.
- Why not here: tap anywhere on the map, or look a place up, to see each part of the search
  met or missed at that spot, in plain words ("26 min by bike to Leeds station, over your 20",
  "Overall deprivation: 3 out of 10 here … You asked for better half, 6 or more").
- Homes on the map, where a region's manifest names a listings service: for sale or to rent,
  by price and bedrooms, for the part of an area that is in the map view. Each home opens
  its listing on the source's site. There are no saved homes, alerts or accounts yet: alerts for
  new homes that fit and a profile are planned, and the first screen lists them as coming soon.
- Independence is preferred, but a good experience comes first (Andrew, 2026-12-06): build on
  open data we publish where it answers as well; use a live service where it can't (TravelTime's
  API is allowed: Andrew has an agreement with them). **Every call to a third-party API goes
  through the backend** (hf2), which caps it below the provider's limits (TravelTime: about 10 a
  day of its 100 a month), records every raw response and reuses it for the same request
  (Andrew, 2026-12-07). Today the app fetches from its own origin and `data.homearea.info`, plus,
  after "Show homes", the listings service (and listing photos from the sources' image hosts)
  and Cloudflare Turnstile. Every host is in the CSP (`app/public/_headers`). Fonts, tiles and
  icons are self-hosted.
- Share links v3, and the v2 and 2019 imports, must keep working.
- Undecided: listings for Great Britain.

## Brand Commitments

- Names: "Home Area Helper", homearea.info.
- No visual identity is binding. The owner dislikes the current look, form length, layout
  (results below the form) and flow, and wants the redesign to start from people and jobs.
- Voice: plain English in the region's own spelling (British for Great Britain, American for
  the USA), no jargon without explanation (for example "deciles"). A measure describes itself
  and does not rank places or people as "best" and "worst" in a new region.

## Evidence on Hand

- Walkability checked against 13,414 real Walk Scores in Austin: Pearson 0.91, mean difference
  7.6 points (`docs/ACCURACY.md`). Agreement in GB is unmeasured.
- Travel-time accuracy against TravelTime reference isochrones: walk 0.80 and cycle 0.81 median
  IoU; drive 0.54.
- There are no usage analytics, testimonials or user research. Do not invent any.

## Product Principles

1. Start from what the person cares about, not from the tool's data model.
2. Every criterion is optional; no persona's path is a detour through another's.
3. The map is the answer. Inputs exist to change it, and should never hide it.
4. Low cognitive load: sensible defaults, few decisions before the first result, detail on demand.
5. Honest about limits: say what the numbers mean and where they are approximate.

## Accessibility & Inclusion

WCAG 2.2 AA. Keyboard paths for every control, labelled inputs, visible focus, touch targets
of at least 44 px, and reduced-motion support.
