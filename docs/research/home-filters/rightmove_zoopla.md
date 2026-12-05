# UK portals: filters and deep-link URL names (2026-12-05, Leeds)

Zoopla: Cloudflare "Just a moment…" (HTTP 403) on first load from the signed-out Firefox; not surveyed.
OnTheMarket: filter panel read; URL names not confirmed (Apply didn't change the URL in automation).

## Rightmove — URL names confirmed (rent link built from them; page title read them back)

| Filter | Rent | Buy | URL |
|---|---|---|---|
| Property type | Detached, Semi-detached, Terraced, Flat, Bungalow, Land, Park home, Student Halls | same minus Student Halls | `propertyTypes=detached,semi-detached,terraced,flat,bungalow,land,park-home,private-halls` |
| Bathrooms | 1–5 min/max | same | `minBathrooms`, `maxBathrooms` |
| Furnished | Furnished, Part-furnished, Unfurnished | — | `furnishTypes=furnished,partFurnished,unfurnished` |
| Type of let | Any / Short term | — | `letType=shortTerm` |
| Date added | Anytime, 24 h, 3, 7, 14 days | same | `maxDaysSinceAdded=1|3|7|14` |
| Include let agreed / Under offer, SSTC | checkbox | checkbox | `includeLetAgreed=true` / `includeSSTC=true` |
| Move-in by date | DD/MM/YYYY | — | (not confirmed) |
| Tenure | — | Freehold, Leasehold, Share of freehold | (not confirmed; ids FREEHOLD etc.) |
| Must haves | Garden, Parking, House share, Retirement home, Student accommodation, Built for renters | Garden, Parking, New home, Retirement, Shared ownership, Auction | `mustHave=garden,parking,houseShare,retirement,student,buildToRent,newHome,sharedOwnership,auction` |
| Don't show | House share, Retirement, Student, Built for renters | New home, Retirement, Shared ownership, Auction | `dontShow=…` same values |
| Keywords | "Add keywords" (AI keywords switch on) | same | (not confirmed) |

UX: top bar = location, radius, price min/max, beds min/max, **Filters**. The Filters panel is an accordion of
sections (Property type, Bathrooms, Furnished type, Type of let, Property details, Must haves, Don't show),
footer **Clear · "2,006 results" live count · Done**. The same category appears in both Must haves and
Don't show: a three-way choice (only / hide / either) expressed as two checkbox lists.

## OnTheMarket — "More filters" dialog (rent)
Channel (sale/rent/new homes), radius, price, beds, Property types (Detached, Semi, Terraced, Bungalow,
Flats/apartments, Farms/land, Park homes), Keywords, Include let agreed,
**Only show**: Shared accommodation, Student, Retirement, Accessible features, Greener choice, Pet friendly, Recently reduced;
**Don't show**: Shared, Student, Retirement; Let length (Any/Long/Short); Furnished (Any/Furnished/Part/Unfurnished);
Added to site (any/24h/3d/7d). Footer: Clear all · Apply.

## Our deep links today (engine/src/portals.ts)
Send: channel, polygon, price, beds, propertyType any/flats/houses (Rightmove houses = detached,semi,terraced,bungalow),
dontShow houseShare/sharedOwnership/retirement (Zoopla include_* flags). Could add: baths, furnish types, let type,
date added, include let agreed/SSTC, must-have garden/parking/new home/auction/buildToRent, dontShow student/auction/newHome,
finer property types (detached vs semi vs terraced vs bungalow), tenure. OTM: pet friendly, accessible, greener choice.
