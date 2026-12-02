# Handoff: test everything we've built, the way people use it (written 2026-12-02)

For a new session whose whole job is making homearea.info robust: realistic personas walked
through every journey with real inputs against real data, adversarial testing, and an evidence-
based look at whether to keep our own place search or adopt an open-source geocoder. Read this, then `PRODUCT.md` (personas),
`docs/ARCHITECTURE.md`, `docs/DATA.md` and `app/e2e/`.

## Why this session exists

On 2026-12-02 the new place search shipped (app 2.5.0) and within hours Andrew typed his own home
address, "612 joan st, columbia", and got "Nothing in South Carolina matches that". Every test
passed. How that happened:

1. **The tests checked the code, not the data.** Unit tests feed the geocoder fixture shards
   written to match the code; the e2e suite runs on a tiny fake "Peterborough (test region)"
   (even its "South Carolina" is in Peterborough). Nothing ran a search against a real built
   region, so nothing could notice that a real street was missing.
2. **The hand-picked queries were biased towards success.** The queries tried while building
   (the Welsh Humanities Building, "1620 College St", "main st columbia", Starbucks) were all in
   central Columbia, where OpenStreetMap is detailed. The UX critique's reviewers were handed
   the same list. Nobody tried an ordinary suburban house.
3. **Coverage was measured but not questioned.** The build reported 858k OSM addresses for the
   South Carolina region. That is perhaps a third of the real number, and the gap was never
   checked against an outside count or a random sample of real addresses.
4. **A design gap no test could reveal.** Streets were indexed only through their numbered
   addresses, so a street with no numbers in OSM (Joan Street) didn't exist at all. Fixed in
   2.5.1: every named OSM street is indexed, and US regions add Census TIGER address ranges to
   place unmapped numbers.

The general lesson: **for a product whose answer depends on open data, the data is part of the
system under test.** Each feature needs at least one check that runs real user inputs through
real built data, and the inputs must come from outside the author's head.

## What exists now

- Unit tests (engine, app, pipeline): code paths against small fixtures. Good at logic, blind to
  data coverage.
- `app/e2e/` (Playwright): journeys on the fixture region: questions, results, links, saved
  searches, homes with a stub listings service, region switching, why-not-here.
- `app/src/search.data.test.ts` (new in 2.5.1): about 20 real queries per region against a built
  region or the live data host. Skipped unless `HAH_DATA_URL` is set. This is the seed to grow.
- The accuracy benchmark for travel times (`docs/ACCURACY.md`).

## The work, in priority order

1. **A real-world search corpus, scored.** For each region, a few hundred queries from sources
   that aren't us, each with the right answer:
   - US: a random sample of real addresses with coordinates (OpenAddresses county files where
     licensed, or county E911 address points; Census TIGER is now part of the index, so it can't
     also be the answer key). Include rural, suburban and apartment addresses, with "Apt 3",
     ZIP+4 and "SC"/"South Carolina" endings.
   - GB: OS Open Names (places, roads), a sample of Code-Point postcodes, well-known buildings
     and stations, and real addresses with flats ("Flat 2, 10 High Street").
   - Map links in every shape Google, Apple and OSM produce (desktop, mobile, share sheets),
     Plus Codes, coordinates in each format, typos and missing apostrophes.
   Score it: share found in the top 1 and top 5, distance from the right point. Record the numbers
   in `docs/ACCURACY.md` beside the travel-time ones, and make a drop fail the build.
2. **Run it against live data on a schedule.** A GitHub Action (nightly, and after each data
   publish) running `HAH_DATA_URL=https://data.homearea.info npx vitest run src/search.data.test.ts`
   and the corpus. Alert through the existing ntfy topic (`homelab-andrew`; see the notifications
   rule). That also catches a bad publish (missing shards, wrong manifest).
3. **Journey matrix against real data.** Playwright against `hah serve` with a real region (or a
   real county cut down: a real, not invented, slice), covering each persona in `PRODUCT.md`:
   - one place, two places ("all" and "any"), none (look around a town); each travel mode and the
     time limits at both ends; walkability and every measure at each level;
   - every kind of place input (address, building, postcode or ZIP, town, coordinates, link,
     current location with geolocation mocked), including one from the other region;
   - results: area cards, Homes (stub), share link opened fresh, saved search reopened, Why
     these areas?, Why not here? on a point that misses each criterion in turn;
   - phone and desktop, keyboard only, and a screen reader pass on the main path.
4. **Data checks after every build** (`hah validate <region>` or a step in `build`): counts
   compared with the last published version (no silent halving), largest shard sizes, every
   manifest path resolving, a handful of known places found. Fail before publishing.
5. **Parser robustness.** Property-based tests for `coords.ts` and the address splitter (random
   valid coordinates in every format round-trip; random junk never throws).
6. **Visual regression** at 390x844 and desktop for each step and sheet, so layout breaks show
   up (the header overflow on 2026-12-02 was caught only by luck).
7. **Production smoke test after each deploy** (`/shipit` step 10, automated): load the site,
   answer the questions with a real address, get areas, open Why not here.

## Personas that mean something

`PRODUCT.md` has four personas. They describe *goals*; tests need *people*, each with a real
place, real words and a definition of success. Write each as a script (`app/e2e/personas/`), with
inputs taken from real places, not invented ones, and the answer they should get. Start with:

- **Andrew** (real): moving from Britain to Columbia, SC; works in the John R. Welsh Humanities
  Building; lives at 612 Joan St (29203); bikes; wants walkable, lower-hardship areas within 20
  minutes; copies everything from Google Maps (names, full addresses, links). Used the site in
  GB before.
- **Single-commute relocator, US:** a nurse starting at Prisma Health Richland, driving, 30 min,
  rent under $1,600, two bedrooms; types the hospital's name, then a ZIP code.
- **Two-commute couple, GB:** one cycles to Leeds station, one drives to a business park off the
  M62 by postcode; "near both"; then "near either".
- **Family, GB:** a primary school by name (two schools share it in different towns), commute by
  car, least deprived and good education; checks Homes on Rightmove.
- **Neighbourhood-first, no commute:** "the most walkable parts of Charleston", via Why not here?
  on a street they like.
- **Car-free student:** walk only, 15 minutes to a campus building by Plus Code.
- **Phone in the street:** "Use where I am now", one-handed, slow 4G, interrupted halfway.
- **Screen-reader user:** the main journey by keyboard and VoiceOver/NVDA only.
- **Someone opening a partner's link:** on another device and region, then changes one thing.
- **Not a native English speaker:** "Collage St", "Charleston SC 29401 USA", British and American
  spellings swapped, accents in names.

For each: the exact inputs, the expected place (coordinates), what the areas should broadly
contain or exclude (a sanity bound, not exact polygons), and the time it takes.

## Adversarial testing

Two kinds, both worth doing:

1. **Agents that try to make it fail.** Give independent agents the live site and one job: find
   realistic inputs that give a wrong or empty answer, by persona and by region, using sources
   the builders didn't use (random addresses from county records, places from Wikipedia lists,
   real estate listings' addresses, Google Maps share links from different devices). Every
   failure found becomes a case in the corpus. Run it again after each fix: if it stops finding
   failures, give it harder sources.
2. **Hostile and broken inputs.** Fuzz and red-team what the app reads:
   - the search box: 10,000-character input, emoji, right-to-left text, control characters,
     only punctuation, a thousand commas, a URL with odd percent-encoding;
   - share links (`#s=`): malformed base64, huge arrays, out-of-range coordinates and minutes,
     unknown regions and modes, old formats (v2, 2019) with odd values;
   - data treated as untrusted: OSM names containing HTML or script (`<img onerror>` in a shop
     name must render as text everywhere, including MapLibre popups and area labels); a
     manifest or shard that's truncated, missing or the wrong type;
   - the listings service: abuse patterns against its rate limits and the human check (on a test
     instance, not production);
   - the CSP: no page state should ever fetch anything off the allow-list
     (`app/src/csp.test.ts` checks the header; add a runtime check in e2e).

## Should we keep our own place search?

Open-source geocoders already do this: **Photon** (OSM, typo-tolerant type-ahead, needs
OpenSearch), **Pelias** (OSM plus OpenAddresses plus gazetteers, libpostal address parsing,
heavier), **Nominatim** (OSM's own; public instance forbids type-ahead). All need a server. We
built a static index because the site may fetch only static files from its own data host, so a
search sends nothing anywhere. That keeps it private, free and serverless, but we have
reinvented parts of what these do, less well: address parsing, typo tolerance, ranking.

Decide on evidence, after the corpus exists:
- Run the same corpus against (a) our static index, (b) Photon on hf2 built from the same OSM
  extracts, (c) Pelias with OpenAddresses if feasible. Compare top-1 and top-5 hit rates, distance
  errors, latency on a phone, and the running cost and upkeep.
- Options include: keep static and borrow ideas (libpostal-style parsing, a typo index);
  self-host Photon as a named exception like the listings service (queries would then leave the
  browser, though only to our own server: a change to "Nothing you enter leaves your browser"
  that Andrew must agree to); or a mix (static first, a server fallback when nothing is found).
- Separately, check **OpenAddresses** for US address points (more accurate than interpolating
  Census ranges; licences vary by county) and what GB has openly beyond OSM.

## Constraints to keep

- No live calls to third parties in CI except our own data host. The listings service and
  Turnstile stay stubbed (`app/e2e/stub-listings.mjs`).
- Keep the fixture-based e2e suite fast for PRs; the real-data runs can be nightly.
- Don't use Census TIGER as the answer key for addresses (it's in the index now).
- Ask Andrew before adding paid services or accounts (e.g. a geocoding API as an oracle).
