# What our three sources give us today (from adapters + recorded fixtures, 2026-12-05)

## Redfin rentals (rentals endpoint) — kept vs dropped
Kept: price range, beds range, baths range, sqft range, propertyType (6 house, 5 apt, 3 condo, 13 townhouse — 13 also used for some apartment buildings; 4 multi-family; 8 land), address, description, propertyName, availableUnits, dateAvailable.
**Dropped:** isIncomeRestricted, isSeniorLiving, isStudent, isMilitary, rentalDetailsPageType,
isTotalPrice / isInTotalPriceState, status, lastUpdated, freshnessTimestamp, feedSource / feedOriginalSource (e.g. ZILLOW),
isCommercialPaid, leadRequiresMoveInDate, hasAttFiber, URL kind (/apartment/ building vs /home/ unit).

## Redfin sales (gis endpoint) — kept vs dropped
Kept: price, beds, baths, uiPropertyType, address, sqft, lot, year built, dom, mlsStatus, remarks, photo (v0 only), extra{hoa, pricePerSqFt, stories, newConstruction, listingTags, neighborhood}.
**Dropped:** fullBaths/partialBaths, skGarageSpaces, skParkingSpaces, skPoolType, keyFacts, sashes (open house, price drop, etc.),
listingType, searchStatus, isHot, has3DTour/hasVideoTour/hasVirtualTour/hasInteractiveFloorplan, isNewConstruction (kept in extra), timeOnRedfin, soldDate, hideSalePrice.

## Realtor.com (our GraphQL field set; more fields exist — see zillow_realtor.md)
tags[] (e.g. central_air, dining_room, family_room, two_or_more_stories), flags.is_pending/is_contingent/is_new_construction,
description.type/sub_type/stories/garage/lot_sqft/year_built/baths_full/half, hoa.fee, pet_policy, county, list_date, price_per_sqft.

## RentCast
propertyType (Single Family, Condo, Townhouse, Manufactured, Multi-Family, Apartment, Land), listingType (Standard, New Construction, Foreclosure, Short Sale),
hoa.fee, lotSize, yearBuilt, daysOnMarket, history (price changes → "price reduced"), mlsName.

## Austin cached rentals (1,287, max $1,500, 1+ bed, Redfin only)
- types: flat 698, other 435, house 147 (130 of them have Apt/Unit in the address), townhouse 4, land 3
- /apartment/ (building pages) 209, /home/ 1,078
- remarks mention: student/UT 197, specials/free rent 81, income-restricted/affordable 39, furnished/short-term 15, room in shared house 13, "rent by the bed" 4, 55+ 1
- genuine whole standalone houses: ~3–4
