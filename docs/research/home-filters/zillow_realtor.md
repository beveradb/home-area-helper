# Zillow and Realtor.com filter survey: Austin, TX (2026-12-05)

**Status: mostly blocked.** Both sites put up a bot wall on the first page load in the pooled
Chrome profile (signed in to Google, not to either site). As instructed, neither was passed;
browsing stopped on each site at once. Total page loads: Zillow 1, Realtor.com 1.

| Site | URL loaded | What happened |
|---|---|---|
| Zillow | `https://www.zillow.com/austin-tx/rentals/` | Page rendered (24,118 rentals), then a PerimeterX **"Before we continue… Press & Hold"** modal (`iframe#px-captcha-modal`) covered it and intercepted every click before the first filter menu could open. Screenshot: `/Users/andrew/Projects/beveradb/home-area-helper/.playwright-mcp/zr/zillow_block.png` |
| Realtor.com | `https://www.realtor.com/apartments/Austin_TX` | **HTTP 429**, blank page, then "This is taking longer than usual. Please refresh the page… contact unblockrequest@realtor.com" (Request_ID 0b65eec2-1505-450e-9ecd-a6a36d01adde). No `frontdoor/graphql` request was made by the page. |

Not attempted because of the blocks: Zillow buy page, Realtor.com buy page, any filter menu on
either site, any GraphQL capture. **So `realtor_rent_sample.json`, `realtor_sale_sample.json`
and `realtor_query.txt` were not written** — there was nothing captured from the site to put in
them. Note: the browser profile pool is shared, and another session was browsing Redfin from the
same pool at the same time (its snapshot appeared in `.playwright-mcp/`), which may not have helped.

## Zillow: what could be read without interacting

Read passively from the already-loaded page (`__NEXT_DATA__`), no extra requests.

### Filter bar (rent), always visible, left to right
`[Austin TX search box]` · **For rent** (listing-type dropdown, pressed) · **Price** ·
**Beds & baths** · **Property type** · **Filters** (with a sliders icon — the "More" menu is now
called "Filters") · **Save search** (primary button). On the map: **Schools** dropdown and a
**Remove Boundary** chip; "500 of 24,118 homes" count pill. Results header has
**Sort: Recommended**.

So Zillow shows four dropdowns plus one catch-all "Filters" panel; everything else (pets,
parking, laundry, amenities, move-in date, keywords, etc.) lives behind "Filters". The contents
of each dropdown could not be opened.

### URL / state filter keys seen (`searchPageState.queryState.filterState`, rent page)
`sortSelection: priorityscore`, `isForRent: true`, and these explicitly **false** by default on
the rentals page: `isForSaleByAgent`, `isForSaleByOwner`, `isNewConstruction`,
`isActiveStatus`, `isComingSoonStatus`, `isZillowPreview`, `isAuction`,
`isForSaleForeclosure`, `isMultiFamily`, `isLotLand`, `isManufactured`. (The `isMultiFamily`,
`isLotLand`, `isManufactured` = false defaults mean the rent page hides those home types unless
the user turns them on.)

### What a rental card carries (`listResults[]`)
Keys: `zpid, id, providerListingId, imgSrc, hasImage, detailUrl, statusType (FOR_RENT),
statusText, address, addressStreet/City/State/Zipcode, units[] {price, beds, roomForRent},
latLong, listCardRecommendation {flexFieldRecommendations[] {displayString, contentType},
ctaRecommendations[], zovInsight {amenityType, rarity, regionName}}, buildingName, isBuilding,
availabilityCount, marketingTreatments[], listPriceIncludesRequiredMonthlyFees,
totalRequiredMonthlyMinFee/MaxFee, minBaseRent/maxBaseRent, isInstantTourEnabled, has3DModel,
isFeaturedListing, isPaidBuilderNewConstruction`.

UX notes from the cards:
- **"Total monthly price"** is a button on every card: price includes required monthly fees
  (`listPriceIncludesRequiredMonthlyFees`), with base rent kept separately.
- Buildings show per-bedroom price chips: "$1,022+ Studio · $1,153+ 1bd · $1,509+ 2bd+".
- `units[].roomForRent` — Zillow models **rooms for rent** as a unit flag.
- Card badges (contentType `frSpecialOffer`, `frUnitsAvailable`, …): "Special offer", "8 Weeks
  Free", "$1,000 Off", "N available units", "3D Tour", **"Income restricted"**, plus marketing
  blurbs.
- `zovInsight`: one amenity with its local rarity, shown as "Valet trash • Rare in Austin (7%)"
  / "Lounge 15%". A cheap, striking way to surface what's unusual about a listing.

## Realtor.com

Nothing captured from the site. What the repo already knows (not new):

### Our own query (listings/hah_listings/adapters/realtor.py)
`home_search(query: {status: for_rent|for_sale, nearby: {coordinates, radius}, list_price: {min,max}, beds: {min,max}}, limit: 200, offset)`.
Only `list_price` and `beds` are sent upstream today, and README says even those are not
confirmed by a probe.

### Field paths in a home record (from repo fixtures, Charleston SC, our field selection only)
Source: `/Users/andrew/Projects/beveradb/home-area-helper/listings/tests/fixtures/realtor_rent.json`
and `realtor_sale.json` (5 homes each). These are only the fields our query asks for, not the
site's full selection.

| Path | Example |
|---|---|
| property_id / listing_id | "9845267587" / "3002538025" |
| href / permalink | realtor.com/rentals/details/… / "58-12-Broad-St_Charleston_SC_29401_M98452-67587" |
| status / mls_status | "for_rent" / "Active" |
| list_date | "2026-10-27T17:34:20.000000Z" |
| list_price, list_price_min, list_price_max, price_per_sqft | 14500, 3495, 11850, 6 |
| tags[] | ["central_air","dining_room",…] |
| flags.is_pending / is_contingent / is_new_construction | null / true / true |
| description.type | single_family, condos, townhomes, apartment, multi_family, land |
| description.sub_type | "townhouse", "condo", null |
| description.name / text | "Society at Laurens" / remarks |
| description.beds, beds_min, beds_max | 4, 1, 2 |
| description.baths, baths_full, baths_half, baths_min, baths_max | 3, 3, 1, 1, 2.5 |
| description.sqft, sqft_min, sqft_max, lot_sqft | 2382, 825, 2304, 2178 |
| description.year_built, stories, garage | 1754, 3, null |
| hoa.fee | 0 |
| pet_policy.cats / pet_policy.dogs | true / true (often whole object null) |
| source.id / source.listing_id | "CHSC" / "26029244" |
| location.address.line, unit, city, state_code, postal_code | "58 1/2 Broad St", "Apt 108", … |
| location.address.coordinate.lat / lon | 32.776923 / -79.929748 |
| location.county.name, location.neighborhoods[].name | "Charleston", null |
| primary_photo.href | https://ap.rdcpix.com/… |

**`tags` values seen in the 10 fixture homes:** carport, central_air, central_heat,
community_elevator, community_gym, community_no_fee, community_outdoor_space, den, dining_room,
family_room, fireplace, forced_air, granite_kitchen, hardwood_floors, master_suite,
pets_allowed, rental_property, shopping, two_or_more_stories. Tags are snake_case amenity
keywords, so a tag filter is the likely mechanism behind most "features" checkboxes — but the
full allowed list and the exact query variable were **not** confirmed.

## Not determined
- Every Zillow dropdown and "Filters" panel option (home types, pets, parking, laundry, AC,
  pool, furnished, utilities, income-restricted, 55+, short-term, move-in date, keywords, days
  on Zillow, tours, sqft, lot, year built, basement, stories, views, waterfront, HOA), and the
  buy page entirely.
- Every Realtor.com filter label, the GraphQL variables each filter produces, the allowed `tags`
  list, and a full site-selected home record.

## Suggested ways forward
1. Retry later from a different, fresh pool profile with a long gap and one page at a time;
   both blocks may be rate or reputation based (another session was hitting Redfin from the
   same pool at the same moment).
2. For Realtor.com variables, use our own endpoint access instead of the website: the probe CLI
   (`python -m hah_listings.cli probe realtor …`) with one filter at a time (e.g. `beds`,
   `baths`, `sqft`, `lot_sqft`, `year_built`, `hoa_fee`, `tags`, `pets`, `type`) and check
   whether `total` changes, within the 200/day budget. A GraphQL error message for an unknown
   input field usually names the field, which also tells you what is accepted.
3. Public, documented sources for the filter lists without touching the sites: the open-source
   HomeHarvest project (MIT) carries Realtor.com query inputs, and archived help pages describe
   Zillow's filter panel.
