# Launch readiness

Andrew, 2026-12-25: prepare for a launch, with end-to-end tests "for a wide variety [of]
hypothetical user personas / user flows in a variety of geographic areas". The site had never been
shared; this is what was rehearsed, what it found, and what is still true on the day.

## The rehearsal (`app/e2e/launch/`)

| File | What |
|---|---|
| `people.ts` + `launch.spec.ts` | 66 people, every country, 17 US states and DC: what they'd type, on their own device (iPhone, Pixel, desktop Chrome, Safari, Firefox), from the first question to the ways to see homes. Checks that the place found is the real one (coordinates from general knowledge, not our data), that a second place's minutes are what a local would say, that nothing runs off the side, no script errors, and every area has a name and a way to homes |
| `flows.spec.ts` | Everything else people do: arriving from eight time zones, comparing towns in 12 regions, a shared link, refresh, Back, saving, a place in another country, nonsense, asking for too much, slow 4G on a cheap phone, the signal dropping, a 320 px phone, the keyboard alone |
| `landmarks.ts` + `scripts/landmarks.ts` | 174 well-known places as a newcomer types them: is the famous one first? |

```sh
cd app
npx playwright test -c playwright.launch.config.ts            # against homearea.info
HAH_RUN=mine HAH_WORKERS=2 HAH_APP_URL=http://localhost:4318 npx playwright test -c playwright.launch.config.ts   # a build here
npx tsx scripts/landmarks.ts [region…]
```
Results and screenshots: `test-results/launch/<HAH_RUN>/`. Run it before a launch or after a big
change to search or the first screens; it isn't in CI (it needs live data and some judgement). It
never counts as a visit and never presses "Show homes". The phones press with taps, not clicks
(`fingers.ts`): headless Safari's mouse can land off the page. If Chrome can't reach the site (this Mac's IPv6), set
`HAH_CHROME_ARGS="--host-resolver-rules=MAP data.homearea.info 104.21.10.149, MAP homearea.info 172.67.163.155"`.

## What it found on 2026-12-25, and what was done (app 2.71.0)

| Found | Now |
|---|---|
| Of two places with one name, a small town's came first: "Nørreport Station" was in Aarhus, "Plaça de Catalunya" in Sabadell, "Gare de Luxembourg" in Pétange, "Hospital La Fe, Valencia" in Pego. Famous places first: 87% | The big city's comes first (`cityPoints` in `geocode.ts`); local words for station and hospital are understood: 94% |
| "Eiffel Tower, Paris" typed in Great Britain offered Eiffelton Place, New Zealand | A big city named in the search says which country to ask first |
| Most of London was called "Around Greenwich", Paris "15e Arrondissement", Atlanta "Around Decatur" | Named after the city people know |
| On a phone, the areas and their Homes buttons sat under two side prompts | The areas come first |
| In regions with property-site links only (Great Britain, Norway, Belgium, Luxembourg), a phone showed a long filter form before the links | Rent or buy, folded filters, then the links (as the other regions since #152) |
| When the signal dropped: "Failed to fetch", and no way to try again | "We couldn't load the map data. Check your connection, then try again.", with Try again |
| A shared link pasted into a tab already on the site did nothing, on every browser | It opens, with Undo for the search it replaced (2.71.1) |
| Google knew none of the region pages: nothing linked to them | "Every place we cover" at the foot of the first screen: a real link to each |

## What was fine
- Every country gave an answer on every device; the slowest took 3.3 s on this Mac, half under 1.8 s.
- Homes came back in 19 of 20 second cities tried once each (New York to Wellington). Guadalajara's
  first source timed out; Casas y Terrenos stands behind it.

## Limits on launch day
- **Homes in the USA and Canada run out first.** Redfin takes 400 lookups a day from us and Realtor.com
  200, for everyone together; looking at an area takes one to four. That is some 150 to 300 people a
  day before "Homes aren't available right now" (until midnight UTC). Elsewhere most sources take 100
  to 300. Great Britain has no such limit: its links go to the property sites.
- **Email alerts:** 10 places for the USA and Canada together, 3 in most other regions.
- **A slow connection:** 45 minutes of public transport round Canary Wharf took 62 s on slow 4G (1.6 Mbit/s)
  with a cheap phone's processor, against 2 s on broadband. It says it is working. Roadmap 07.
- **Not rehearsed:** Cloudflare's check for a person (it stops automated browsers by design; Andrew's
  Pixel passed it on 2026-12-13), a real iPhone, a screen reader.

The search scorecard (80 regions, `docs/TESTING.md`) was run on the final code: every floor holds. Two cases
had their radius corrected, not a floor lowered: Reisterstown, MD (2.05 to 2.1 km) and Olivet, NJ (2 to 2.2).
In both the right place is first, as before; the case had been passing on a school or church further down.

## Known misses in search
"University of Bristol" offers its Langford site first; "Politecnico di Milano" its Piacenza one;
"Tec de Monterrey" Ciudad Obregón's; "Avenida Faria Lima" (short for Avenida Brigadeiro Faria Lima)
Jacareí's; "Ángel de la Independencia" San Luis Potosí's; "Downtown Dallas" Irving's station; "Sorbonne"
a restaurant; "Pioneer Courthouse Square" (Portland) finds nothing. The right one is in the list for all
but the last. Most need the index, not the app.

## On the day
1. `gh run list -w live-checks.yml --limit 3`: green.
2. `curl -s https://listings.homearea.info/healthz | jq .health`: no source `failing`.
3. Run the rehearsal against the live site.
4. Share with a few people first. Ask what they typed and where they stopped.
5. "A homearea usage summary" (`docs/ANALYTICS.md`) a day later; new `feedback` issues on GitHub.

## A post, to edit

> I kept starting house searches from a town name I already had to know. So I built the other way
> round: say where you need to get to and how, what the neighbourhood should be like, and it draws every
> area that fits, then shows the homes in them.
>
> When I left London for somewhere cheaper, I listed every town within an hour by train by hand, and
> ended up in Peterborough. This does that in a few seconds.
>
> It covers Great Britain, Ireland, most of western Europe, every US state, Canada, Australia, New Zealand
> and a few more. It's free, there's no sign-up and no cookies, and the code is on GitHub.
>
> https://homearea.info
>
> I'd most like to know what you typed that it got wrong. There's a "Report a problem" link in the app.

(The Peterborough story is Andrew's, from the City Finder design; check the wording is true to it.)
