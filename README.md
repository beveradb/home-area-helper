# Home Area Helper

**https://homearea.info**: for anyone looking for a place to rent or buy. Find the right area
first, by commute, walkability and neighbourhood (leaving out the rough parts of town), then see
the homes for rent or sale in each area: on the site's own map, or on a property site such as
Zoopla, Rightmove, Funda or ImmoScout24.

![The Areas screen on a desktop: named areas listed beside a map where they are the only strong colour](docs/images/areas-desktop.jpg)

<p>
  <img src="docs/images/questions-phone.jpg" alt="The first of three questions on a phone" width="260">
  <img src="docs/images/areas-phone.jpg" alt="The Areas screen on a phone: the map above a card per area" width="260">
</p>

You answer three questions (is there somewhere you need to get to, where and how, and what the
neighbourhood should be like). The map then shows where you could live as named areas, and each
area's **Homes** button shows the homes there, on the site's map or on a property site. There is no "run" button: the map follows
your answers.

Use any mix of three criteria:
- **Commute:** the places you need to get to (a workplace, a station, a school) and how long
  you're willing to travel to arrive there by 9am (walking, cycling, driving, and by bus, train
  or any public transport from each region's timetables).
- **Walkability:** how many everyday places (shops, food, cafés, parks, schools) are a short
  walk away, scored 0–100 like Walk Score, from OpenStreetMap.
- **Deprivation:** how deprived you're willing for the neighbourhood to be, overall or on any
  of the official domains (income, crime, health, education, access to services, housing,
  living environment).

Without a commute, look around a town ("the most walkable parts of Bristol") or across the
area the map shows. The site draws the areas that meet everything you chose, names them, and
shows the homes in each one, on its own map or through a property-portal link that carries the
area, so you can set up alerts for new listings there.

It covers 80 regions (since 2026-12-11): Great Britain (England IoD2025, Wales WIMD 2025, Scotland
SIMD 2020v2), Northern Ireland, Ireland, every US state and DC (each with the site's own
economic-hardship index from Census survey data), Canada, the Netherlands, most of the rest of
Europe, Australia, New Zealand, Hong Kong, Singapore, Mexico, Chile and Brazil. Each region's
measure, homes and portal links: `PRODUCT.md`, "Coverage"; its sources: `docs/DATA.md` and
`docs/DATA-SOURCES.md`.

## How it works

Everything is static and free to host:

- A **data pipeline** (`pipeline/`, Python) turns open data (OpenStreetMap roads and places,
  the deprivation indices, ONS/Scottish Government boundaries, OS Code-Point Open postcodes,
  a Protomaps basemap) into compact files, published to Cloudflare R2 at `data.homearea.info`.
- A **routing engine** (`engine/`, TypeScript) runs in a Web Worker in your browser. It
  searches backwards from each target over tiled road graphs to find how long it takes to
  arrive from every point, rasterises that onto a grid together with the deprivation zones,
  combines targets, and draws the result as polygons.
- The **app** (`app/`, React + MapLibre) is a static site on Cloudflare Pages.

No accounts, no API keys, no cookies, and nothing you search for is sent anywhere. The site
counts visits and which steps people use, without cookies or anything personal (`docs/ANALYTICS.md`). The one
exception is yours to choose: in a region with homes on the map (most of them), pressing
"Show homes" sends that area's outline and your rent-or-buy, price and bedroom choices to a
small listings service (`listings/`, on the author's home server), after a Cloudflare check
that you're a person; listing photos then load from the property sites. Everything else keeps
working if that service, and every third party, is down. See
[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Repository layout

| Path | What |
|---|---|
| `pipeline/` | `hah` CLI: build, serve and publish region data ([docs/PIPELINE.md](docs/PIPELINE.md)) |
| `engine/` | Routing, rasters, contours, portal links; unit tests and the accuracy benchmark |
| `app/` | The website; unit tests and Playwright end-to-end tests |
| `PRODUCT.md`, `DESIGN.md` | Who the site is for and what it must do; the design system the UI follows |
| `docs/` | Architecture, data contract, [data sources](docs/DATA-SOURCES.md), operations, accuracy, adding regions, legacy app; **`docs/roadmap/`** (what's next) and **`docs/handoff/`** (latest session handoff) |

## Development

```bash
npm ci                                   # engine + app
(cd pipeline && uv sync)                 # pipeline (needs osmium-tool, tippecanoe, pmtiles, gdal: brew install ...)

npm test                                 # engine + app unit tests
(cd pipeline && uv run pytest)           # pipeline tests
(cd app && npx playwright test)          # end-to-end, against a committed test region

# Run the app against real data you've built locally:
(cd pipeline && uv run hah build gb && uv run hah serve)         # data on :8788
(cd app && VITE_DATA_URL=http://localhost:8788 npm run dev)       # app on :5173
```

A quick development build of one county: `HAH_OSM_PBF=<county>.osm.pbf uv run hah build gb --out out-dev`.

## History

The 2019–2025 version was a Flask app using the TravelTime, Google and Mapbox APIs. It's
documented in [docs/legacy/LEGACY-APP.md](docs/legacy/LEGACY-APP.md) and preserved at the git
tag `legacy-flask-v0.7`. Links and saved searches made with it still open in the new site.

## Licence

Code: MIT. Data: see the site's "Data sources" section; OpenStreetMap data is © OpenStreetMap
contributors (ODbL); deprivation data and boundaries are under the Open Government Licence v3.
