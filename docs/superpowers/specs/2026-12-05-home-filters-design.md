# Home filters: every filter the data allows — design (2026-12-05)

Status: for Andrew's approval (builder check done). Research notes: `docs/research/home-filters/`.

## Why

Andrew rented in Austin looking for a whole house, not an apartment. "Show homes" near UT Austin with
rent ≤ $1,500 and 1+ bed gave 385 homes in view; the cached lookup held 1,287 rentals, and about
3 or 4 of them were a whole standalone house. The rest were apartments, duplex and fourplex units that
Redfin types as "house" (130 of its 147 "houses" have "Apt C" or "Unit D" in the address), student
blocks that rent by the bed (about 200 mention UT or students), income-restricted and 55+ communities,
and rooms in shared houses.

Andrew's rule (2026-12-05): **"if we have data which could possibly enable letting the user filter for
XYZ, give them that filter"**, and make it a UX job to offer all of it without overwhelming people,
learning from what Redfin, Zillow, Rightmove and the rest already do. On Redfin's request budget: **keep
it, and accept that unusual filter combinations load more slowly**, but take care over how people are
told, so it still feels good.

## Goals

- Every filter that some source can apply for us (upstream) or that we can check from a listing's own
  fields, for each region and channel where it works.
- A person with a specific need (a whole house; no students; pets; parking; a 55+ community; furnished,
  short let) can say so once and see only homes that fit.
- A first-time visitor still sees a short form: rent/buy, price, beds, type, and one way into the rest.
- Slow answers are explained, partial answers are labelled, and nothing is silently missing.
- Great Britain gets the same filters as deep links into the portals, wherever their URLs take them.

## Non-goals

- New listing sources, or fetching past a source's cap (approach C, below).
- Paying for a source or raising `budget_redfin` (400 a day) for this.
- Filters drawn from our own neighbourhood data (that is the area search's job), except where a source
  offers one about the home itself.

## Anti-goals (failure even if it works)

- A wall of controls on first sight, or a phone sheet that covers the map (The Map Is The Answer Rule).
- A filter that quietly hides homes the source never sent us, or shows a home that the listing says
  breaks it.
- Anything written on a home's pin or card that its listing didn't say (DESIGN.md "Don't").
- Redfin blocking the service's address because filters multiplied the requests.
- A filter shown in a region whose sources can't apply it.

## Constraints (from the code and earlier decisions)

- **The cap.** A Redfin request returns at most 350 homes (Realtor.com 200, RentCast 500). One Austin
  cell came back with 348; a city-wide unfiltered rental search matched 6,738 and returned 347, all
  apartments, in Redfin's "recommended" order. A filter applied after the fetch can't find homes that
  weren't sent.
- **Budget and pace.** 400 Redfin requests a day, one at a time, 2 s apart; at most 4 upstream calls per
  lookup; 30 lookups per session, 120 per address a day. A view is up to 16 cells of 0.05°.
- **The cache key is `channel|filters`** (`filters_key` in `service.py`): every distinct upstream filter
  set is its own set of cached cells (fresh 12 h, stale 7 days).
- **Some filters exist only upstream.** Redfin rental records have no field for furnished, utilities
  included or short-term lease; only the upstream filter can apply them.
- **Some fields exist only in some records.** `keyFacts` (pets, laundry, A/C…) carries only the top-ranked
  three or so facts per home, so it can't be used to exclude a home; `dateAvailable` is on 5–18% of rentals.
- **Formats shared across languages change together** (CLAUDE.md): the app (TypeScript), the service
  (Python) and the GB portal links (`engine/src/portals.ts`).
- Existing rules hold: no requests before "Show homes"; e2e uses `app/e2e/stub-listings.mjs`;
  controls ≥ 44 px; indigo only for what can be pressed; share links carry the search (`state/url.ts`).
- The data-source rule: findings about sources go into `docs/DATA-SOURCES.md`.

## What the research found (details in `docs/research/home-filters/`)

| Source / site | What we learned |
|---|---|
| Redfin rentals | Every panel filter captured with its upstream parameter: type `uipt` (1 house, 2 condo, 3 townhouse, 4 apartment), beds incl. Studio (`num_beds=0`), baths, sqft, move-in date, dogs, cats, A/C, dishwasher, furnished, in-unit laundry, laundry facility, hookups, parking, pool, utilities included, income-restricted, senior, student, military, short-term lease, deals, 3D tour, minimum walk/transit/bike score and school rating. Records carry `isStudent`, `isIncomeRestricted`, `isSeniorLiving`, `isMilitary` on every home; `keyFacts` only with `includeKeyFacts=true`; deals and tours in `sashes`; per-bedroom prices with `includeBedToPriceUnitData=true`. |
| Redfin sales | Records carry garage and parking spaces, pool type, HOA, stories, lot, year built, days on market, new construction, tags, key facts, sashes (open house, price drop), tour flags. **Upstream parameter names not captured yet** (the site blocked the browser after ~70 requests). |
| Realtor.com | Blocked (HTTP 429) before any capture. Our fixtures show `tags` (snake_case amenities: `central_air`, `pets_allowed`, `garage_2_or_more`…), `pet_policy`, garage, stories, HOA, contingent/pending flags. Filter variables unconfirmed. |
| RentCast | Property type, listing type (standard, new construction, foreclosure, short sale), HOA, lot, year built, days on market, price history (so "price reduced"). |
| Zillow | Blocked after first paint. Seen: four dropdowns plus one "Filters" panel; "Total monthly price" including required fees; rooms for rent labelled; badges ("Income restricted", "8 weeks free"); one amenity per card with its local rarity ("Rare in Austin (7%)"). |
| Rightmove | URL names confirmed: property types (detached, semi, terraced, flat, bungalow, land, park home, student halls), baths, furnished/part/unfurnished, short-term let, added within 1/3/7/14 days, include let agreed / under offer, tenure, **must have** garden, parking, house share, retirement, student, built-for-renters, new home, shared ownership, auction, and **don't show** for the same categories. Filters panel = sections that open and close, with a live "2,006 results" count beside Done. |
| OnTheMarket | Same shape: "Only show" (shared, student, retirement, accessible features, greener choice, pet friendly, recently reduced) and "Don't show" lists; let length; furnished; added to site. URL names unconfirmed. Zoopla: Cloudflare challenge, not surveyed. |

## Approaches considered

- **A. One filter catalogue, shared (chosen by Andrew).** A single list says, for each filter, its
  label and kind, which channels and sources support it, how each source applies it (an upstream
  parameter, a check on a field, or a portal URL parameter), its default and its section. The app
  builds the panel from it, the service applies it, the GB links read it. A new filter is data, not
  a component, like `criteria.ts`.
- **B. Filter only in the browser.** Cheap and fast, but with the cap it hides homes Redfin never sent,
  and it can't do furnished, utilities or short-term at all. Rejected.
- **C. Fetch past the cap, then filter ourselves.** Most complete, but many more requests per area and a
  real risk of a block on the service's address. Rejected.

## Design

### 1. The catalogue

One JSON file is the source of truth, read by the app at build time and by the service at start (where
it lives so both builds can reach it is the builder's call; `listings/` has its own Docker image).
An entry:

```jsonc
{
  "id": "pets.dogs",
  "label": "Dogs allowed",
  "kind": "flag",              // flag | range | choice | category (three-way: only / hide / either)
  "section": "musthave",       // basics | size | musthave | kinds | listing | nearby
  "channels": ["rent"],
  "default": null,
  "apply": {
    "redfin": { "upstream": { "rent": "dogs_allowed=true" } },
    "realtor": { "field": "tags contains pets_allowed" },   // to be confirmed, see Research still to do
    "rightmove": null
  }
}
```

- `upstream`: the source applies it (the parameter and value, per channel).
- `field`: we check it on a listing field the adapter keeps; the check states what an unknown value
  does (see 3).
- Portal entries (`rightmove`, `zoopla`, `onthemarket`): the URL parameter for the GB links.
- A filter is shown in a region when the region's **first** source for that channel can apply it
  (upstream or by a field check); otherwise it is left out of that region's panel. Fallback sources
  (used only while the first is paused or out of budget) follow the rules in 3. (My call: requiring
  every source would leave the US panel with price and beds only, since RentCast can apply almost none.)
- The app knows a region's sources from the region's listings config, or a small table beside `REGIONS`
  in `app/src/config.ts` (builder's call; the service's `config.py` `REGIONS` is the truth).

### 2. The first filter set

**United States, rent (Redfin first):**

| Section | Filters |
|---|---|
| Basics (always visible) | Rent or buy · price · beds (Studio counts) · **Type**: House, Townhouse, Condo, Apartment (multi-select pills) |
| Size | Baths · square feet · **Whole house only** (our check: a house with no unit in its address and not a building page; hides duplex, fourplex and garage units, which Redfin types as houses) |
| Must haves | Dogs · cats · parking · in-unit laundry · laundry on site · hookups · A/C · dishwasher · pool · furnished · utilities included |
| Kinds of housing (three-way: only / hide / either) | Student housing · income-restricted · senior (55+) · military (Redfin's flags) · rooms in a shared home or by the bed (our check on the listing's description and property name: "room for rent", "private room", "rooms available", "shared home/house", "roommate(s)", "co-living", "rent(s) by the bed", "per bed", "individual lease"; tested against the Austin fixture for false positives) |
| The listing | Move in by (date) · short-term lease · has a deal or offer · has a 3D or video tour |
| Nearby, from the listing site | Minimum walk score · transit score · bike score · school rating |

**United States, buy:** basics; size (baths, square feet, lot, year built, stories); must haves (garage,
parking spaces, pool, basement, A/C, from fields and tags); HOA (none / at most $N a month); the listing
(new construction, days on market, open house, price reduced, include pending and contingent); kinds
(55+ community). The upstream names are captured before this part is built (see Research still to do).

**Great Britain (deep links):** basics plus Rightmove's set: detached, semi-detached, terraced, flat,
bungalow, park home, land; baths; furnished, part-furnished, unfurnished; short-term let; added within
N days; include let agreed / under offer; tenure; must have garden, parking, new home; kinds as three-way:
house share, student, retirement, shared ownership, auction, built for renters; OnTheMarket's pet
friendly, accessible features, greener choice where its URL takes them. A filter a portal can't carry
is noted under that portal's button ("Rightmove can't filter by pets: check each listing").

### 3. How a filter is applied, and what "unknown" means

- **Push to the source when it can**, so the cap applies to the homes that fit.
- **Check locally instead when that loses nothing:** when the cell's cached answer under a broader key
  was **not capped**, every field-checkable filter can be answered from it with no new request. When
  the cached cell was capped, the filter goes upstream (if the source can) so the narrower answer is
  complete. This is what keeps the default search and most changes on cached cells.
- **The cache key holds only what went upstream**, so local checks never fragment the cache.
- **Unknown values:** price and beds keep today's rule (an unknown is kept). A *must have* keeps only
  homes the source or the listing says have it. A *hide* category hides only homes the listing says are
  in it. An *only* category shows only those it says are. We act on what the listing says, never on a guess,
  except the two checks named as ours ("Whole house only", "rooms in a shared home"), whose labels say so
  in the panel's hint.
- **Fallback sources.** When Redfin is paused and a cell is served by Realtor.com or RentCast, the same
  unknown rules apply to their homes: a *must have* or *only* filter they can't check leaves those homes
  out, and the sheet says so (see 5); a *hide* category keeps them, since their listings don't say
  otherwise. So the default search never empties while Redfin is paused. (My call.)

### 4. Defaults

For US rentals, **student housing, income-restricted and senior communities start on "hide"**,
matching what GB's links already do for house shares and retirement. Rooms in a shared home start on
"either": it is our guess from the text, and a guess shouldn't hide real homes on first load. They're
local checks on flags every Redfin rental carries, so the default costs no extra requests on uncapped
cells. **Andrew (2026-12-05): hidden by default, made clear and easy for people to know and to show
them if they want.** So the hiding is never silent: the Kinds of housing row is visible in the collapsed
"More filters" summary ("Hiding: students, income-restricted, 55+"), the count says what's hidden when
it hides any ("38 homes · 12 student, income-restricted or 55+ hidden · Show"), and one press shows them.

### 5. Telling people what's happening

- **Instant first.** When a filter changes, the homes already loaded are filtered at once, so the map and
  count respond immediately. If the change needs new lookups, the sheet says what it's doing in the
  region's words: "Checking for more homes that allow dogs…", with the ink "Finding homes…" pill and
  today's "12 homes so far…".
- **A live count in the panel**, as Rightmove does ("38 homes"), computed from what's loaded, with
  "…checking for more" while lookups run.
- **Active filters stay visible.** The collapsed phone sheet shows them as a line of removable chips
  under the count ("House · Dogs · No students ×"), so a short list is never a mystery.
- **When nothing fits, say why.** "No homes here match. Without *Whole house only* there would be 41."
  Computed locally from what's loaded, for local filters; for upstream ones, suggest the filter that was
  added last.
- **Partial answers are labelled**, extending today's states: "Some homes here couldn't be checked for
  *Furnished*, so they're left out" (fallback source); "Showing some of the homes here. Zoom in to see
  them all" (capped).
- **Lookups left.** Unusual combinations spend the session's 30 lookups faster. Say nothing until five
  are left, then a t1 hint by the Filters button: "A few more lookups left this visit. Filters that
  narrow what's loaded don't use them." The existing limit state takes over at zero.
- **The card shows what the filters rely on**, as the listing says it: "Student housing", "Income
  restricted", "Deal: 8 weeks free", "Pets welcome", "Garage: 2". Soft Ink detail line; nothing invented.

### 6. Layout (to be shaped with `/ux`, Impeccable `shape` first)

```
Homes in Austin                                  ×
( Rent )( Buy )
Price  [ min ] – [ 1500 ]      Beds [ 1 ] – [ max ]
Type   ( House ✓ )( Townhouse )( Condo )( Apartment )
──────────────────────────────────────────────────
More filters · 4 on                            ⌄
  ▸ Size              Whole house only ✓
  ▸ Must haves        Dogs ✓
  ▸ Kinds of housing  Hiding: students, income-restricted, 55+, rooms
  ▸ The listing
  ▸ Nearby
──────────────────────────────────────────────────
Clear                       38 homes · checking for more     Done
```

Sections open one at a time on a phone; each closed section's row summarises what's set in it. The
three-way categories are a segmented control per row (Only · Either · Hide), not two checkbox lists.
Phones keep the existing Filters / List / Hide homes row, and the Filters panel scrolls inside the
`edit` sheet's height limit.

### 7. Share links and old state

Filters go into the share link's `p` object (`state/url.ts`) by catalogue id. Unknown ids and bad values
are dropped one by one (the fuzz tests extend). The current `propertyType` (any / flats / houses) maps
onto the new Type pills, and `includeShared` / `includeRetirement` onto the GB categories.

### 8. Testing

- Catalogue: every entry valid; every upstream parameter covered by an adapter test against a recorded
  request; every field check by a service test.
- Service: local-versus-upstream choice (uncapped vs capped cell), cache keys, the unknown rules,
  fallback-source omissions.
- App: panel built from the catalogue per region and channel; chips; zero-result suggestion; e2e
  through `stub-listings.mjs` with a fixture holding students, units and duplexes; `mobile.spec.ts` for
  44 px and the map staying clear.
- A persona journey on live data: "whole house to rent near UT Austin, no students".

### 9. Research still to do (before the parts that need it)

1. **Redfin sale filter names:** the same browser capture as for rentals, after Redfin's block on this
   Mac lifts, paced well below 70 requests in 3 minutes.
2. **Redfin "hide" upstream:** whether `is_student=false` (and the others) excludes, or only `true` is
   honoured. Until known, hiding is local, and a capped cell says it may have fewer homes than exist.
3. **Realtor.com variables and tags.**

How (Andrew, 2026-12-05): **a handful of spaced probes from hf2 is allowed**, stopping at the first
refusal; and look at other ways first. Ways that ask the sites nothing new, in order:
- **Read the sites' own JavaScript.** Redfin's search page bundle names every stingray parameter it can
  send (sale filters included); Realtor.com's bundle holds its GraphQL search query and filter variables.
  One or two static file fetches each, not searches.
- **Read open-source clients.** HomeHarvest (MIT) and others carry Realtor.com's query and filter shapes.
- **Firecrawl** (Andrew has credentials): fetches a page through its own infrastructure; useful for a
  page's HTML or bundle URLs, not for watching the site's own search requests.
- **ProxyEmpire residential proxies** (Andrew has credentials): would let a research browser reach a site
  that has blocked this Mac. That is getting round a block, which the listings service's own rule forbids
  ("never try to pass a challenge… don't work around a block", listings/README.md, OPERATIONS.md), so it
  needs Andrew's explicit yes before use, for research or for the service.
Then the hf2 probes for whatever is still unknown.
4. **OnTheMarket and Zoopla URL names** for the GB links.
5. `docs/DATA-SOURCES.md` gains what was learnt (filters, flags, the browser blocks).

### 10. Order of work

1. Catalogue, service support (upstream/local/unknown rules, cache key), Redfin rentals adapter changes
   (`includeKeyFacts`, the flags, sashes, `uipt`), US rent panel, defaults, the messages in 5.
2. US buy, once 9.1 is done.
3. GB deep links from the catalogue.
4. Realtor.com and RentCast mappings, once 9.3 is done.

## Decided by Andrew

- Use all the data there is; one filter for anything it allows; solve overwhelm with design (2026-12-05).
- Approach A, a shared catalogue (2026-12-05).
- Keep Redfin's budget; unusual combinations may be slower, explained well (2026-12-05).
- Student, income-restricted and 55+ rentals hidden by default in the US, made clear and easy to show (2026-12-05).
- Research may use a handful of spaced probes from hf2, stopping at the first refusal; investigate other
  ways too, such as Firecrawl and ProxyEmpire (2026-12-05).

## Calls to check (mine)

- Room shares start on "either" (our guess from the text, so not hidden by default).
- "Whole house only" and "rooms in a shared home" as our own checks, labelled as such.
- Must-haves keep only homes known to have the feature; unknowns are left out.
- Neighbourhood scores from the listing site are offered, though our own area search covers similar ground.

## Left to the builder

Where the catalogue file lives and how each build reads it; the exact JSON shape; how the app learns a
region's sources; the wording of each label (in the region's English); the order of filters in each
section.
