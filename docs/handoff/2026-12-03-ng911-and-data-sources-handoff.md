# Handoff: SC 911 address points in the index, and a data sources catalogue (written 2026-12-03)

Two jobs for one session. Start by reading, in order: the newest session record
(`docs/sessions/2026-Q4/2026-12-03-search-quality.md`), `docs/TESTING.md`, `docs/DATA.md`,
`docs/ACCURACY.md` (place search), `docs/ADDING-A-REGION.md` and `docs/roadmap/05-new-regions.md`.
Work in a worktree (`/start`).

---

## Job 1: try South Carolina's 911 address points in the search index, and ship them if they're worth it

**Andrew's decision (2026-12-03):** "sounds worth trying, comparing, deciding and adding/publishing
if proven worthwhile." So this session may build, measure and, if the evidence is good, ship
(app and data, as `/shipit` does), without asking again. If the evidence is mixed, write up the
numbers and ask him.

### What it is
South Carolina's statewide NG911 address points: about 3.1 million points, each on the building or
driveway, kept by the state for emergency dispatch. Obtained via OpenAddresses (source
`us/sc/statewide`). Already on this Mac:
- `~/Projects/beveradb/hah-data-cache/corpus/sc-statewide-ng911.zip` (702 MB, the original GDB)
- `~/Projects/beveradb/hah-data-cache/corpus/sc-addresses-all.csv` (325 MB, every point as CSV;
  how it was made is in the docstring of `pipeline/scripts/make_search_corpus.py`)

Terms: public record. SC Code 30-2-50 forbids using personal information from public records for
commercial solicitation. We don't solicit; the points carry no names; OpenAddresses already
redistributes the whole file. Andrew accepted republishing it in our data on 2026-12-03, if the
trial proves it worthwhile.

### Today
SC addresses come from OSM (858k addresses in the region, perhaps a third of reality) and Census
TIGER address ranges (`pipeline/hah/tiger.py`), which place a number along its block and show
"approximate position". Live 2026-12-03: SC corpus 85% right first. By kind: Google's pasted
address 82%, address with town 83%, typed without commas 86%, number and street only 85%.
The 911 points are used **only** as the corpus's answer key (600 sampled in
`app/corpus/search/us-sc.jsonl`).

### The plan
1. **A new answer key first.** The corpus must not be graded against its own index
   (`docs/TESTING.md`, "Rules"). Hold out a whole county, or a few spread across the state
   (one urban such as Richland, one rural), from what goes into the index. Re-sample the SC corpus's
   address cases from the held-out counties only (`make_search_corpus.py`), plus the current
   cases as a "before" reference. Write down the choice and why in `app/corpus/search/README.md`.
   Without that new answer key, any gain can't be trusted.
2. **Measure the baseline** on the new answer key with today's index (local build, `hah serve`;
   not on ports 8799/8797, the fixture e2e reuses them).
3. **Add the points to the `addr` index** (`pipeline/hah/find.py` `group_streets`, which already
   merges OSM addresses, OSM street lines and Census ranges by name and nearness). Watch for:
   - street name spellings that differ between 911, OSM and the Census ("N Hwy 17A", "North Highway
     17A"): normalise with `street_words`; check the merged street count, so one street doesn't
     become two rows;
   - units and suites (keep or drop?); points with no street name; duplicates of OSM addresses;
   - the town and ZIP in each 911 point: use them for each street's context (they may beat OSM's);
   - a mapped point should beat a Census-range estimate, and both should still work where 911
     has nothing (the 30-mile strip in NC and GA).
   Keep it region-agnostic: a source of address points per region (the next US state will have its
   own), not an SC special case.
4. **Measure again**, both regions, every kind (the GB corpus must not move): first result right,
   top five, median distance, and empty answers on the held-out key, plus the old corpus and the
   adversarial backlog (`HAH_CORPUS_DIR=../docs/handoff/2026-12-02-search-failures`). Also
   measure the costs: SC `addr` total size and largest file (`hah validate` limits it to 3 MB;
   it was 2.4 MB, `creek_`), file count, build time, and time to first result for an address
   search on a phone-sized throttled connection (the live persona journeys log time to answer).
5. **Decide on the evidence.** Worth shipping if SC address accuracy rises clearly (a few points or
   more on the held-out key, or a big drop in "approximate position" answers and in empty
   answers) without a size or speed cost a phone would feel. If files get too big, split shards
   further before giving up.
6. **If yes:** tests (pipeline fixtures with a few 911-shaped points; app unchanged if the row
   format holds), docs (`DATA.md` sources and sizes, `ACCURACY.md` before/after, the corpus
   README), raise floors, `/shipit` (publish `us-sc` first: today's app must read the new data,
   so check that), verify live, `/wrap`. **If no:** record the numbers and the reason in
   `ACCURACY.md` and the catalogue (Job 2), and stop.

---

## Job 2: write `docs/DATA-SOURCES.md`, a catalogue of every data source, for this app and for future regions

**Andrew's goal (2026-12-03), in his words:** to make it easier for future Claude sessions to
understand how the app works and to document data sources thoroughly; and to make it easier to add
new geographies (more US states, European countries, countries around the world and states within
them), "making the most of learnings from current and future data source research so we can
identify common patterns and ideas which worked in one location and apply them to speed up our
ability to find and validate data sources for additional geos later on rather than reinventing
the wheel. Eventually I'd like to get as close to global coverage as is realistically possible."

So this document is both a record and a playbook. Write it so a session that has never seen the
repo could plan a new country from it.

### What to cover
**Every source we have tested, ruled in, ruled out, used or published, for GB and South Carolina**,
across every part of the app: roads and travel times, zones and indicators (deprivation, the SC
hardship index, crime, education), walkability, the basemap, place search (postcodes and ZIPs,
gazetteer, named things, addresses, admin areas), listings (Redfin, Realtor.com, RentCast, the
portals that were tested and rejected), the test answer keys (Land Registry, OS Open Names, Code-Point,
NG911, the ZCTA gazetteer), and anything researched but not used (ADI, CDC SVI, Photon, Pelias,
Nominatim, Google Places, Walk Score, OpenAddresses, crime data, transit feeds, Rail Data Marketplace).

For each source, one entry with:
- what it is, who publishes it, its URL, and the exact file/endpoint/version we use;
- geography and coverage (and its known gaps, e.g. OSM addresses are about a third of reality in SC);
- licence and terms, attribution needed, and whether we may republish it (and anything Andrew decided);
- size, format, update frequency, how it's fetched and cached (`pipeline/hah/sources.py`, the
  cache path in `hah-data-cache/`);
- what the app uses it for, and which code reads it (pipeline module, data files, app code);
- status: in use / answer key only / tested and rejected / researched, not tried; with **why**,
  and the evidence (numbers from ACCURACY.md, the session records, the roadmap);
- quirks and gotchas learned the hard way (the session records' "Learnings" sections are full of
  these: e.g. the Census API needing a key while the bulk files don't, Redfin's polygon
  parameters, Code-Point quality-90 rows without coordinates).

**Then the playbook for a new geography**, drawn from the above:
- for each thing the app needs (roads, a neighbourhood index, walkability inputs, a basemap, a
  gazetteer, postcodes, addresses, admin areas, listings, test answer keys), what kinds of source
  have worked, where to look first, and what to check (licence, coverage, accuracy against an
  independent key);
- what's global and works anywhere (OSM via Geofabrik, OSM admin boundaries, Overture?), what's
  national and usually exists (statistics offices' small-area deprivation or census tables,
  postal-code centroids, national address registers, 911-style address points), and where it gets
  hard (deprivation-like indices, crime, listings);
- known equivalents to look for, as a starting list to verify, not facts: e.g. other US states'
  NG911/statewide address points, Census ACS for any state, European national address registers
  and census grids; and the questions to ask of each;
- a checklist for deciding a source is good enough, including how to build an independent answer
  key for a new region (the corpus approach in `docs/TESTING.md`);
- what's region-specific in the code today and would need generalising (e.g. `GENERIC_STREET`'s
  "us sc", region modules in `pipeline/hah/regions/`), with pointers to `ADDING-A-REGION.md`.

### How
- Gather from the repo first: `pipeline/hah/sources.py` and `pipeline/hah/regions/*.py` (every
  `Source(...)`), `docs/DATA.md`, `docs/ACCURACY.md`, `docs/roadmap/*.md` (especially
  `05-new-regions.md`), `docs/ADDING-A-REGION.md`, `listings/README.md`,
  `app/corpus/search/README.md`, every `docs/sessions/` record and `docs/handoff/` file, and the
  manifest attribution lists. Check licence URLs and terms against the publishers' pages: don't
  restate from memory.
- Don't duplicate: DATA.md keeps file formats; ADDING-A-REGION.md keeps the steps. Link to them, and
  link back from them (and from `CLAUDE.md`'s reading list and `README.md`) to the new document.
- Keep it maintainable: a short table of all sources at the top (source, region, used for, status,
  licence), detail below. Add a rule to `CLAUDE.md`: any session that tests, adopts or rejects a
  data source updates `docs/DATA-SOURCES.md` with what it found and why.
- Include Job 1's outcome (the NG911 entry, with numbers, either way).

### Done when
- `docs/DATA-SOURCES.md` exists, covers every source above with status and reasons, has the
  playbook, and is linked from `CLAUDE.md`, `README.md`, `DATA.md` and `ADDING-A-REGION.md`.
- A reviewer subagent, given only that document and `ADDING-A-REGION.md`, can draft a credible
  source plan for a sample new region (say North Carolina, or the Netherlands) and names what's
  missing from the document. Fix those gaps.
