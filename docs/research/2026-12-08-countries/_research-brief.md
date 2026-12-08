# Research brief: data sources for a new country on homearea.info

homearea.info helps someone find where to live: they give a place they must reach (work), a travel
time and mode, and neighbourhood criteria; the site draws the area that fits and then shows homes
for rent or sale in it. Each country is a "region" built offline from open data by a Python
pipeline in the repo at the repo
(read-only for you: do NOT edit anything there). Read `docs/DATA-SOURCES.md` lines 1347-1749
(the playbook, the checklist, "Homes for a new region") and `pipeline/hah/regions/nl.py` (the
Netherlands, the template for a country) before starting, so you know what a usable source looks like.

Your job: find and VERIFY the sources for the country you are given, and write them up. You are
researching, not building. Roads, basemap, walkability, place names and streets come from
OpenStreetMap and need no research beyond the extract URL.

## What to find (in this order of importance)

1. **Neighbourhood measure (the hard part).** A small-area index of how well-off / deprived an
   area is, ideally an official published deprivation index with domains (income, employment,
   education, health, crime, housing…), for areas of roughly 500-3,000 people. If none exists,
   the statistics office's small-area tables that could make one (median income, poverty rate,
   unemployment, education). For each candidate: publisher, exact download URL (verified with a
   HEAD or small GET), file format, size, the column names that matter (download it into your
   scratch folder and look, if under ~200 MB), how many areas, year, licence as written on the
   publisher's own page, whether a higher value means more or less deprived, whether it comes as
   deciles/ranks/scores. List its ingredients and flag any that measure a protected
   characteristic (race, ethnicity, immigration, religion, age, disability, family status,
   language): those must be left out, so say which domains are clean.
   And the **boundaries** for those areas: download URL, format, CRS, the id column that joins
   to the index, size.
2. **Addresses.** An open national address register with coordinates (URL, format, size, CRS,
   column names, row count, licence). If none, say so (OSM addresses will be used) and estimate
   how complete OSM addresses are there if you can find a figure.
3. **Postcodes.** The postcode format, and an open postcode-to-point file (national, else
   GeoNames `download.geonames.org/export/zip/<CC>.zip` — check whether GeoNames has full codes
   for this country and how many rows).
4. **Public transport timetables (GTFS).** A national feed if one exists; national rail; else
   how to get every agency's feed (the Mobility Database catalogue CSV
   `https://files.mobilitydatabase.org/feeds_v2.csv` — count the active feeds for the country
   and name the biggest). Direct download URLs that need no login or API key are what matter;
   say clearly when a feed needs a key or registration. Verify each URL responds, and its size.
   FlixBus-style coach feeds if any.
5. **Homes (required: no region ships without a way to find homes).** Work down the ladder in
   DATA-SOURCES.md "Homes for a new region": (1) an official listings API with a free tier that
   needs no approval; (2) the main property portals for rent and for sale and whether their
   search pages could be fetched for a drawn area (a JSON/search endpoint that takes a polygon or
   a bounding box); (3) whether a portal takes a drawn area (encoded polygon, list of
   coordinates) in a shareable URL; (4) at minimum, URL templates on the main portals that open
   a map search at a latitude/longitude with a radius or a bounding box. For rungs 3 and 4 give
   exact URL templates and say how you verified each (a real fetch that returned listings for
   that area, the site's own JS bundle, its help pages, or "unverified"). Probing rules: plain
   `curl` or the firecrawl skill, a handful of spaced requests per site, stop at the first
   refusal (403/429/captcha) and record it. Do NOT try to get round blocks.
6. **OSM specifics:** the Geofabrik (or openstreetmap.fr) extract URL and size; which OSM
   `admin_level`s the country uses (from the OSM wiki table) and which level people write after
   a place name; implied speed limits (urban / rural / motorway, km/h or mph) and `maxspeed`
   conventions (e.g. `DE:urban`); the country's time zone(s); the words for street types and
   their abbreviations if not English, and whether the house number goes before or after the street.
7. **A bounding box** for the country [west, south, east, north] (mainland plus near islands,
   leave out distant territories) and 5 places for a sanity check (two cities, a university, a
   small town, a postcode).

## Rules

- No pop-up browsers: do not use Playwright or any browser tool. Use curl, WebSearch, WebFetch
  and the firecrawl skill.
- Never call TravelTime, Google Maps or any paid/metered API.
- Licences: record them honestly from the publisher's own page; a restrictive licence does not
  rule a source out (the owner's standing decision is to use anything publicly reachable), but a
  login, API key, paywall or block does (say which).
- Downloads go under your own scratch folder only:
  docs/research/2026-12-08-countries/<cc>/ . Keep it under 500 MB; delete big files when you
  have looked at them. Run Python that reads downloaded files with `python3 -I`.
- Don't give the owner's name, email or project name to outside services (a generic User-Agent is fine).
- Verify, don't recall: every URL in your report must have been fetched by you in this session
  (say "unverified" where it wasn't). Say plainly what you could not find.

## Output

Write the full findings to docs/research/2026-12-08-countries/<cc>.md (one file per country,
sections numbered as above, exact URLs, column names, counts, licences, how verified), then
return a summary of under 400 words per country: the recommended source for each need, what is
missing, and how hard the country is overall (easy / medium / hard) with the reason.
