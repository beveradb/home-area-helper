# App images

- `example-gb.jpg`: the example on the first screen. A capture of this app's own map for the
  search in `../examples.ts` (30 minute cycle to Leeds station, very walkable, better half for
  deprivation), taken 2026-11-29 from the GB data build of that day. Map data © OpenStreetMap
  contributors; basemap by Protomaps. Retake it if the map styling changes:
  on a 390 px wide screen at 2x, open the example, set the map panel to the card's own shape
  (362 x 158), zoom in until the largest areas fill about a third of the frame, hide any name
  that is cut by the edge, and capture the map panel (724 x 316).
- `example-us-sc.jpg`: the same for South Carolina (20 minute bike ride to the College of
  Charleston, very walkable), taken 2026-11-30 from the us-sc data build of that day, in the
  same way and at the same size. Map data © OpenStreetMap contributors; basemap by Protomaps.
- `example-us-nc.jpg`: the same for North Carolina (20 minute bike ride to NC State University,
  very walkable: Raleigh from the university to downtown, and College Park), taken 2026-12-04
  from the us-nc data build of that day, in the same way and at the same size. Map data ©
  OpenStreetMap contributors; basemap by Protomaps.
- `example-us-tx.jpg`: the same for Texas (20 minute bike ride to the University of Texas at
  Austin, very walkable: from Hyde Park down through the campus to downtown), taken 2026-12-04
  from the us-tx data build of that day, in the same way and at the same size. Map data ©
  OpenStreetMap contributors; basemap by Protomaps.
- `example-us-ny.jpg`: the same for New York (20 minute bike ride to New York University, very
  walkable: lower and Midtown Manhattan, Dumbo and Williamsburg over the East River), taken
  2026-12-05 from the us-ny data build of that day, in the same way and at the same size. Map
  data © OpenStreetMap contributors; basemap by Protomaps.
- `example-us-ca.jpg`: the same for California (20 minute bike ride to UC Berkeley, very
  walkable: Berkeley from Albany down to Emeryville), taken 2026-12-05 from the us-ca data build
  of that day, in the same way and at the same size. Map data © OpenStreetMap contributors;
  basemap by Protomaps.
- `example-nl.jpg`: the same for the Netherlands (20 minute bike ride to Utrecht Centraal, in the
  better half for liveability: the old town, east to the Wilhelminapark and south to Lunetten),
  taken 2026-12-05 from the nl data build of that day, headless, at the same size, one zoom step
  in, with only the largest area's name shown. Map data © OpenStreetMap contributors; basemap by
  Protomaps.

- `example-at.jpg`: Austria (30 minutes from Wien Hauptbahnhof by public transport, in the lower
  half for hardship), taken 2026-12-09 headless with `scripts/capture-example.mjs` from the
  build of run `20261209-215556-2f4d`. Map data © OpenStreetMap contributors; basemap by Protomaps.
- `example-pl.jpg`: Poland (30 minutes from Kraków Główny by public transport, in the lower half
  for hardship), taken 2026-12-11 headless with `scripts/capture-example.mjs` against the published
  `pl/2026-12-11`. Map data © OpenStreetMap contributors; basemap by Protomaps.

- `example-cl.jpg`: Chile (30 minutes from the Universidad de Chile's Casa Central by public
  transport, in the lower half for hardship), taken 2026-12-10 headless with
  `scripts/capture-example.mjs` from the build of runs `20261210-225419-e024` and
  `20261210-232359-8f87`. Map data © OpenStreetMap contributors; basemap by Protomaps.

- `example-it.jpg`: Italy (30 minutes from Roma Termini by public transport, in the lower half for
  hardship), taken 2026-12-11 headless with `scripts/capture-example.mjs` against the published
  data (`it/2026-12-11`). Map data © OpenStreetMap contributors; basemap by Protomaps.
- `example-sg.jpg`: Singapore (30 minutes from Raffles Place by public transport, in the upper
  half for type of home), taken 2026-12-10 headless with `scripts/capture-example.mjs` from the
  build of run `20261211-030021-3204`. Map data © OpenStreetMap contributors; basemap by Protomaps.

- `example-br.jpg`: Brazil (30 minutes from the MASP on Avenida Paulista, São Paulo, by public
  transport, in the lower half for hardship), taken 2026-12-11 headless with
  `scripts/capture-example.mjs` from the build of run `20261211-022648-8644`. Map data ©
  OpenStreetMap contributors; basemap by Protomaps.

- `example-us-<st>.jpg` for the states added from 2026-12-08: the same for each (20 minute bike
  ride to the university named in `STATE_EXAMPLES` in `../examples.ts`, very walkable), taken
  headless with `scripts/capture-example.mjs` from that day's build of the state, fitted to the
  largest area. Map data © OpenStreetMap contributors; basemap by Protomaps.

To retake one without the live site: serve the build (`docs/ADDING-A-REGION.md`, step 6), run
the app against it on its own port (`VITE_DATA_URL=http://localhost:<port> npx vite --port 5180`),
open `/us/nc` at 390 px wide and 2x, press "See an example first", set `.map-wrap` and `.map`
to 158 px high, zoom, hide `.maplibregl-ctrl`, `.map-why` and `.target-pin`, and capture `.map`.

`../../public/share.jpg` (1200 x 630) is the picture a link to the site shows when it is pasted
into a chat or a social post (`og:image` in `index.html`): `docs/images/areas-desktop.jpg` scaled
to 1200 wide and cropped from the centre (`magick … -resize 1200x -gravity center -crop 1200x630+0+0`),
made 2026-12-06. Retake it when that picture is retaken.
