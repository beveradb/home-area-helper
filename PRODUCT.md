# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

Public-first: design for a house-hunter who arrives cold (from search or a shared link),
knows nothing about the tool, and decides within seconds whether it is useful. They are looking
in one of the 80 regions the site has data for (since 2026-12-11): Great Britain, Northern
Ireland, every US state and DC, Canada, and 26 other countries and territories across Europe,
Oceania, Asia and Latin America (Coverage, below). The owner's own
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
own map where the region has a listings service (most regions, the US states among them), and
by handing the area to a property portal in a link where a portal takes one (Great Britain,
and many countries alongside the pins).

Success today: the user sees an area that matches what they care about and opens a real
listing from it: from a pin (Redfin or Realtor.com in a US state, Funda, ImmoScout24 and the
rest elsewhere), or through the area's portal link (Zoopla, Rightmove or OnTheMarket in Great
Britain).

## Positioning

- Starts from the person's criteria and draws the area, where portals start from a place name
  the user must already know.
- Commute, walkability and deprivation are independent and optional: a search can have no
  commute at all.
- Static and private: every search is computed in the browser from open data, with no
  accounts, no API keys and no cookies. Visits are counted, never what anyone searched for, and nothing
  personal (`docs/ANALYTICS.md`). Nothing about a search is sent anywhere, with one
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
  leaving out the rough parts of town) and how it works in three steps. No roadmap: nothing
  is promised on the home screen (2026-12-13, as Andrew starts on those items).
  It shows every time, to everyone, including after Start again (`app/src/intro.ts`). Andrew,
  2026-12-09: the site needs one consistent home screen, a returning visitor may need the
  reminder, and a demo shouldn't need "Clear and start again" first. The pitch sits on the very
  first question only: once a country has been picked, step 1 keeps How it works, which covers
  the same ground.
- A search computes in the browser in seconds, and re-runs automatically when inputs change.
- Coverage: 80 regions, each a separate data build with its own address. A country is one
  region, except the USA, where each state and DC is one (`/us/<state>`). Every region has
  walkability and an area measure from its own official data, ranked within the region (Great
  Britain within each nation, Canada within each province, Brazil within each state). Where a
  region publishes an index we use it as published (Andrew, 2026-12-08); elsewhere the site
  builds its own from census figures. Every region but Northern Ireland has public transport
  from its timetables. Homes come from the site's own listings service (pins on its map), from
  portal links that carry the drawn area, or both. In brief (the full account of each: its
  "How the scores are made" sheet, `app/src/methodology/regions/<id>.ts`; sources and how each
  was chosen: `docs/DATA.md` and `docs/DATA-SOURCES.md`):

  | Region (address) | Area measure | Homes on the site's map | Portal links |
  |---|---|---|---|
  | Great Britain (`/gb`) | IoD2025, WIMD 2025, SIMD 2020v2, by nation | none (undecided) | Zoopla, Rightmove, OnTheMarket |
  | Northern Ireland (`/nir`, no timetables) | NIMDM 2017 | PropertyPal | none |
  | Ireland (`/ie`, the whole island's roads) | Pobal HP Deprivation Index 2022 | Daft, then PropertyPal | none |
  | US states and DC (`/us/<state>`) | our own economic-hardship index, Census ACS | Redfin, Realtor.com | none (no US portal takes a drawn area) |
  | Canada (`/ca`; `/ca/on` redirects) | CIMD 2021, by province | Redfin.ca, for sale | Kijiji, rentals |
  | Netherlands (`/nl`) | Leefbaarometer 2024 | Funda | Funda |
  | New Zealand (`/nz`) | NZ IMD 2023 | homes.co.nz | none |
  | Australia (`/au`) | ABS SEIFA 2021 IRSD | view.com.au, rents by the week | none |
  | Norway (`/no`) | household income after tax | none | FINN.no |
  | Belgium (`/be`) | income per statistical sector | none | Immoweb |
  | Luxembourg (`/lu`) | our own, salaries and unemployment per commune | none | athome.lu |
  | Iceland (`/is`) | our own, 205 census small areas | none | a rental link by map box |
  | Sweden (`/se`) | Statistics Sweden's ingredients per DeSO | HomeQ, to rent only | none |
  | Finland (`/fi`) | our own, postcode areas | Oikotie | none |
  | Czechia (`/cz`) | our own, per municipality and city borough | Sreality | none |
  | Denmark (`/dk`) | our own, work and education per parish | Boligsiden (buy), BoligPortal (rent) | Boligsiden |
  | France (`/fr`, mainland and Corsica) | F-EDI 2021 (with a caution) | Bien'ici | Bien'ici |
  | Spain (`/es`, mainland and Balearics) | our own, per census section | Fotocasa | Fotocasa |
  | Germany (`/de`) | RKI's GISD per municipality | ImmoScout24 | ImmoScout24 |
  | Portugal (`/pt`, mainland) | our own, per parish | Casa Sapo | Imovirtual |
  | Estonia (`/ee`) | our own, census grid and municipality | City24 | none |
  | Switzerland (`/ch`) | median income per commune | Flatfox, mostly rentals | Flatfox, box round the area |
  | Austria (`/at`) | our own, per commune (Vienna by district) | willhaben | willhaben, nearest first |
  | Poland (`/pl`) | our own, census grid and gmina | Otodom | Otodom |
  | Italy (`/it`) | our own, census sections, income per commune | Subito | Idealista |
  | Hong Kong (`/hk`) | GHESI, as published | Centaline | none |
  | Singapore (`/sg`) | our own, type of home per subzone | 99.co | 99.co, round the area |
  | Mexico (`/mx`, towns and cities) | CONAPO urban marginalisation | Inmuebles24 | Mercado Libre, box round the area |
  | Chile (`/cl`, mainland and Chiloé) | our own, 2024 census, towns and cities | Goplaceit, Portal Inmobiliario | Portal Inmobiliario, box |
  | Brazil (`/br`, by state) | our own, 2022 census sectors | QuintoAndar, then ZAP Imóveis | ZAP, VivaReal, box |

  Distances are in miles in Great Britain, Northern Ireland and the USA, kilometres elsewhere;
  the USA reads in American English, everywhere else in British English. Each US state's map
  reaches about 30 miles over its line, so neighbouring states overlap.
- Choosing a region: on a first visit to the bare address the app asks "Where are you
  looking?"; after that the choice is remembered, and a share link always opens in its own
  region (a link with no region is Great Britain's). Saved searches are kept per region. The
  region shows in the header on every screen and changes from there. The question lists
  countries first and a country's regions together, by name; the country the browser's clock
  points to comes first.

## Capabilities and Constraints

- Commute: one or more targets (workplace, station, school), minutes per mode (walk, cycle,
  drive, and where the region has timetables bus, coach, train and any public transport),
  combined as "near all" or "near any". Travel time means arriving at the target by 09:00 on a
  weekday; public transport times follow one ordinary Tuesday's timetable and are the quickest door-to-door
  journey that arrives between 08:30 and 09:00: walks and waits for connections count, the wait after
  arriving doesn't (Andrew, 2026-12-16: "it captures what people generally mean").
- Driving times are less accurate than walking and cycling (see `docs/ACCURACY.md`).
- Finding a place: one box takes what people copy from a map app (an address, a business or
  building, a postcode or ZIP code, a town, coordinates, a map link, a Plus Code) or "where I
  am now", all from the region's own files. A place in another region is offered there.
  Google's short links can't be read without asking Google, so the app says how to get the
  full link.
- City Finder, "Compare towns in <region>" (`/gb/cities`; 2026-12-17, from Andrew's own case: every
  town within an hour by train of London, then the ones he could afford): for someone who doesn't
  know which town yet. Filters, all optional: a journey to one place, size, house price and gigabit
  broadband where a region has them, independent cafés, walkability, better-off neighbourhoods, and
  counts of everyday places. Every town that fits is in a list and on the map with the figures that
  were asked about; "Find areas here" opens the search for that town and keeps the journey. Towns
  are described and put in order by one plain number the person picks: never scored, never "best".
  What is counted, and from where, is said on the page; a figure a town hasn't got is "No figure",
  not a zero.
- The first screen has two ways in (Andrew, 2026-12-19): the questions for people who know roughly
  where they want to live, and "Not sure which town yet?" for those who don't. Picking a town in
  Compare towns hands over to the questions; a commute search over the whole region offers its towns.
- Getting to the station: a journey by train, coach or any public transport can start with a walk, a
  bike ride (up to 20 minutes) or a drive (up to 30). A walk counts inside the time limit; a ride
  comes on top of it, so the limit is the train's ("within an hour's train ride", Andrew,
  2026-12-18). The app says it can't tell whether a station has parking.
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
  its listing on the source's site. There are no saved homes or accounts; a profile is planned
  (`docs/roadmap/README.md`).
- Email alerts for new homes (2026-12-14, design `docs/superpowers/specs/2026-12-13-home-alerts-design.md`):
  once homes show, "Email me new homes here" asks for an email and sends a confirm link; then one
  email a day, only when a home that fits is new in that area. No account. Andrew's decisions:
  coverage may be patchy (only where a homes source can carry it: not GB yet); a few **slots** per
  region (3; the US and Canada share 10), held for 30 days and released unless kept with one click;
  a full region says when a slot frees, no waiting list; Postmark sends; paying for alerts may come
  later. The email and the search are kept only while the alert runs.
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
- Every region's address (`/gb`, `/us/sc`) is a page of its own for search engines and shared
  links: its own title, description and picture, and its first screen readable without
  JavaScript, ending with "About the data in <region>". That block also shows in the app (Andrew,
  2026-12-13). It describes the region's data in the explainer's own words and never ranks places.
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
- Usage is counted from 2026-12-13 (cookieless: Cloudflare Web Analytics, GoatCounter events,
  Search Console; `docs/ANALYTICS.md`). There are no testimonials or user research yet. Do not
  invent any.

## Product Principles

1. Start from what the person cares about, not from the tool's data model.
2. Every criterion is optional; no persona's path is a detour through another's.
3. The map is the answer. Inputs exist to change it, and should never hide it.
4. Low cognitive load: sensible defaults, few decisions before the first result, detail on demand.
5. Honest about limits: say what the numbers mean and where they are approximate.

## Accessibility & Inclusion

WCAG 2.2 AA. Keyboard paths for every control, labelled inputs, visible focus, touch targets
of at least 44 px, and reduced-motion support.
