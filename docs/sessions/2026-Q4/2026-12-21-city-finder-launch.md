# City Finder: launch and follow-ups (lane F): 2026-12-18 to 21

**Project:** homearea.info   **Branch/commit:** main @ 1c01ec7 (app 2.70.0, pipeline 2.7.1)   **Status:** done

The build-up (towns data, the journey rule, the station ride, the first Compare towns) is in
[2026-12-17-city-finder.md](2026-12-17-city-finder.md). This record covers the release and what
Andrew asked for after trying it.

## Summary
Released #178, #179 and #181 in order, once Andrew said yes in this session. Then four rounds of
his feedback, each shipped and checked on the live site:
1. Cycling to the station "didn't work": the engine was right, the rule wasn't what he meant. A ride now comes on top of the limit.
2. Cheaper places by type of home: a "Type of home" choice with Land Registry prices per type.
3. Areas stuck on "Working it out…" when a place had no way to travel: now it asks for one.
4. Steer people to the right tool: two ways in on the first screen, plus nudges.

## What changed
| PR | What | Version |
|---|---|---|
| #178, #179, #181 | released (squash, `--match-head-commit`; #179 and #181 rebased onto main with `git rebase --onto`) | app 2.65.0 to 2.67.0 |
| #182 | CLAUDE.md: public transport counts the quickest journey arriving in the half hour before `arriveBy` (Andrew's yes) | docs |
| #183 | a ride to the station comes on top of the time limit, which is the train's | app 2.68.0 |
| #184 | Compare towns: "Type of home", `prices.json` beside `towns.json` | app 2.69.0, pipeline 2.7.0 |
| #185 | backfill scripts refuse uploads 03:15 to 06:30 UTC by the clock (`--force-window`) | pipeline 2.7.1 |
| #186 | Areas with a placed target but no mode asks "How would you get to X?" | app 2.69.1 |
| #187 | first screen: "Not sure which town yet?" row above the progress bar; nudges on "No, just a good area" and on a region-wide commute's Areas view (journey carried over) | app 2.70.0 |

External state: `gb/2026-12-11/prices.json` added to R2 (new file, 1,136 of 1,314 towns) with
`pipeline/scripts/backfill_prices.py --upload`.

**Live checks** (Pixel 7 size):
- Peterborough station reads 53 min by train to King's Cross, both in the list and in "Why here?".
- Old links give the same answer.
- King's Cross by train within 60 min, cycling to the station, terraced houses up to £250k: 6 towns. Peterborough £190k, Kettering £190k, Rothwell £176k.
- The first-screen row is visible without scrolling, and opens `/gb/cities`.

## Decisions & rationale
- **Ride on top of the limit (Andrew, 12-18).** He thinks in "within an hour's train ride". Before, the limit covered the whole journey: Peterborough's train used 58 of 60 minutes, so a bike added nothing.
  - Now a station counts if its train fits the limit. The ride is capped at 20 min by bike and 30 by car, with no parking time.
  - Each street shows the quickest train it can ride to, and the words say "plus a cycle to the station".
  - **Cost:** areas are 2 to 3 times bigger and slower. Grand Central by car takes 10.6 s on a Mac, King's Cross by car 7.3 s (`docs/ACCURACY.md`, roadmap 07).
- **Type-of-home prices live now, not at January's refresh (Andrew).** The prices are a separate file (`prices.json`), because a live `towns.json` can't be replaced (the CDN keeps it for a year).
- **The app asks for `prices.json` only where the towns name it** (`criterion.byType`), or for gb, whose live towns came before that field (`PRICES_BEFORE_NAMED`). The CDN also caches 404s, so asking on the chance could hide a file added later. (The lead's review.)
- **Two ways in, option B plus nudges (Andrew agreed).** The question card stays as it was, so no step is added. Dozens of tests, including the nightly live personas owned by another session, press "Yes, one place" on the first screen. The row renders from the start, so nothing moves down.

## Learnings / gotchas
- **I uploaded at 04:24 UTC, inside the no-upload window, after misreading the time.** That day's refresh had finished, so there was no harm. The scripts now check the clock (#185). Always run `date -u` before any R2 upload.
- **This Mac's IPv6 is down.** Chromium (Playwright and headless) fails with ERR_SOCKET_NOT_CONNECTED on homearea.info and data.homearea.info, while curl falls back to IPv4. Workaround: `--host-resolver-rules=MAP data.homearea.info 104.21.10.149, MAP homearea.info 172.67.163.155`.
- **Playwright reuses a server already on port 4317.** A stray `vite preview` there makes region-pages tests fail. Kill it before `npx playwright test`.
- **Review finding in the ride search:** pairing the fastest train with another station's spare ride drew roads at times they can't reach. `RideResult.alt` keeps, for each junction, the station with the most ride left at its own train time.
- **Float32 can't hold 1e9 precisely.** A test used 1e9 as "unlimited" and gave spurious mismatches; use 1e6.
- A timetable refresh copies the whole live version, so side files such as `prices.json` come along. A whole build whose towns step fails now keeps the live `prices.json` with the live towns.

## Open threads & next steps
- **Phone speed with a ride to the station** (roadmap 07). Measure on a real phone; the car cap (30 min) is the lever.
- **Full fibre by constituency**, labelled "across the constituency", with a link to Ofcom's address checker. US broadband (FCC). Scotland has no house prices.
- Tauranga's fix arrives at nz's next whole refresh. Two Watsonvilles in California still read the same in the list.
- **Not tested:** a screen reader, or a real phone.

## Related docs
- [2026-12-17-city-finder.md](2026-12-17-city-finder.md); `docs/DATA.md` ("towns.json", "prices.json"); `DESIGN.md` "Compare towns"; `docs/ACCURACY.md` (station ride); `docs/roadmap/07-hardening.md`.
