import type { Methodology } from "../types";

export const methodology: Methodology = {
  measure: {
    title: "Type of home",
    kind: "own",
    summary:
      "A score of the homes the people of each subzone live in, from small public flats to landed houses, made by " +
      "homearea.info from the Department of Statistics' General Household Survey 2025. It is not an official index " +
      "and not a measure of income, though it follows income closely.",
    why:
      "Singapore publishes no small-area index of deprivation or income. The only academic one is per planning area " +
      "and from the 2010 census. Income, education and work are published only for the 55 planning areas, some with " +
      "over 250,000 people. For the smaller subzones only the type of dwelling, the floor area of the home, age and " +
      "sex, and ethnic group are published. Type of dwelling is the usual open stand-in for a household's means in " +
      "Singapore, so the score is built from that.",
    ingredients: [
      {
        name: "Type of dwelling",
        what:
          "How many of a subzone's residents live in each type of home (General Household Survey 2025): HDB flats of " +
          "1 and 2 rooms, 3 rooms, 4 rooms, and 5 rooms or executive flats; condominiums and other private flats; and " +
          "landed houses. Other homes, such as shophouses and hostels, are left out.",
      },
    ],
    combined:
      "Each type of home is a step on a ladder: 1- and 2-room HDB flats 1, 3-room 2, 4-room 3, 5-room and executive " +
      "flats 4, condominiums and other private flats 5, landed houses 6. A subzone's score is the average step of its " +
      "residents' homes.",
    leftOut:
      "The subzone tables by ethnic group and by age and sex are not used. Floor area was tried as a second " +
      "ingredient and made the score follow income less closely, so it is left out.",
    areas:
      "The Urban Redevelopment Authority's subzones (Master Plan 2019): 217 of the 332 have 500 or more residents " +
      "and are scored. A typical one holds about 9,000 residents and some over 100,000. Industrial estates, the " +
      "airport and the islands have too few residents to score.",
    ranking: {
      scope: "region",
      text:
        "Every scored subzone is compared with the rest of Singapore and split into ten equal groups: 1 is the tenth " +
        "with the smallest, most public homes, 10 the tenth with the largest and most private.",
    },
    years: "General Household Survey 2025.",
    checks:
      "The same score worked out for each planning area puts them in much the same order as the share of working " +
      "households earning S$15,000 a month or more (a rank correlation of 0.74 over 29 planning areas, where 1 would " +
      "be the same order). It follows the share of graduates less closely (0.46): young graduates often live in new " +
      "HDB towns.",
    limits: [
      "It describes homes, not people: a household in a large HDB flat may earn more than one in a small condominium.",
      "Subzones are large, so a whole HDB town centre or estate shares one value.",
      "It says nothing about crime, schools or health.",
    ],
    sources: [
      {
        name: "General Household Survey 2025: residents by subzone and type of dwelling",
        publisher: "Department of Statistics Singapore",
        url: "https://data.gov.sg/datasets/d_59f9cd511cc4ba054f4007f9c3bbe405/view",
      },
      {
        name: "Master Plan 2019 subzone boundaries",
        publisher: "Urban Redevelopment Authority",
        url: "https://data.gov.sg/datasets/d_8594ae9ff96d0c708bc2af633048edfb/view",
      },
    ],
  },
  travel: {
    roads:
      "Roads and paths come from OpenStreetMap. Where a road's speed limit is mapped, driving uses it (up to a quarter above " +
      "the usual speed for that kind of road); elsewhere it assumes Singapore's general limit of 50 km/h, 90 on expressways, 60 to 70 on major roads and 40 on minor " +
      "and residential streets. These are " +
      "free-flowing speeds, with no allowance for traffic or parking, and driving times here have not been measured " +
      "against another route planner. Walking is about 4.8 km/h and cycling about 16 km/h.",
    publicTransport:
      "Singapore publishes no open timetable feed with times, so the timetable used here is homearea.info's own estimate. Bus " +
      "routes, the order of their stops, the distances along the road between them and each service's first and " +
      "last bus come from the Land Transport Authority's DataMall (through busrouter.sg's copy, refreshed in " +
      "December 2026). Buses are timed at about 16 km/h along those distances. How often each service runs comes " +
      "from a 2021 timetable feed, and services new since then are assumed to run every 12 minutes. MRT and LRT " +
      "lines and stations come from OpenStreetMap, with running times estimated from distance; they match the " +
      "published end-to-end times of the long lines. Times are for arriving by 9:00 on an ordinary weekday, using " +
      "services that run between 7:00 and 9:00. Because the times are estimated, treat public transport areas here " +
      "as approximate.",
  },
  search:
    "Addresses come from OneMap, the Singapore Land Authority's map: its current answers for about 41,000 postal " +
    "codes looked up in December 2026, its 2020 list for the rest, and HDB's own list for blocks built since. " +
    "Condominium, building and estate names can be searched. Postal codes are six digits, one for each building. The " +
    "register's addresses in Clementi and Serangoon are held back to test the search, so addresses there come from " +
    "OpenStreetMap and may be less exact.",
};
