# 2026-12-14 to 17: City Finder (lane F)

"Compare towns" helps someone who doesn't know which town to live in: filter a region's towns by what
matters, then hand one to the area search. Andrew's own case set the target: an hour by train from
London, cheaper, with fast broadband, which led him to Peterborough.

## Pull requests
| PR | What | Version |
|---|---|---|
| #176, #177, #180 | every region's towns and what is in them; suburbs, borders, gigabit; Canberra | pipeline 2.5.0 to 2.6.1 |
| #178 | public transport time is the journey, not the wait before 9:00 | app 2.65.0 |
| #179 | cycle or drive to the station | app 2.66.0 |
| #181 | Compare towns | app 2.67.0 |

`towns.json` was added to the live version of all 80 regions without rebuilding them.

## Decisions (Andrew)
- A town is an urban area from the Global Human Settlement Layer, split between towns that have grown together.
- Every region, not only Great Britain.
- Public transport counts the quickest journey arriving 8:30 to 9:00. Areas get 18 to 50% larger on most searches.
- Launch with gigabit broadband. Full fibre comes later, by constituency and labelled that way, with a link to Ofcom's address checker.

## Worth knowing
- The CDN keeps region files for a year once fetched with a GET; a HEAD says DYNAMIC and misleads. That
  is why the file is `towns.json`: six faulty `cities.json` files are live and unused.
- A town's journey is timed from the best spot within 800 m of its middle, not the exact middle.
- The rule for what is a town was tuned on two countries and failed on others (US suburbs, Canberra,
  border cities). Check every region against GeoNames after changing it.
- The map is held near its region. Compare towns lifts that only where the towns would not fit.

## Left
- Full fibre by constituency and the Ofcom link; broadband for the US (FCC).
- Tauranga's fix arrives with New Zealand's next whole refresh.
- Two Watsonvilles in California still read the same in the list.
- Speed on phones: `docs/roadmap/07-hardening.md`.
- Not tested with a screen reader or on a real phone.
