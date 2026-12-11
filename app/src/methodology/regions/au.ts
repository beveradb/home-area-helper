import type { Methodology } from "../types";

export const methodology: Methodology = {
  measure: {
    title: "Socio-economic disadvantage",
    kind: "published",
    summary:
      "The Australian Bureau of Statistics' Index of Relative Socio-economic Disadvantage (IRSD), part of SEIFA 2021 " +
      "(Socio-Economic Indexes for Areas): one score per neighbourhood from fifteen 2021 Census measures, used as the " +
      "Bureau publishes it. Beside it are the Bureau's Index of Education and Occupation, also as published, and two " +
      "plain Census figures that homearea.info ranks itself: household income and unemployment.",
    why:
      "The IRSD is Australia's official small-area measure of disadvantage, so it is used as published, tenths and " +
      "all. SEIFA's other broad indexes were left aside: the Index of Relative Socio-economic Advantage and " +
      "Disadvantage ranks areas almost the same way and adds only the well-off end, which income and education " +
      "already show; the Index of Economic Resources is built from income, rent and home ownership, and income is here as a plain figure.",
    ingredients: [
      {
        name: "Income",
        what: "People in households with low incomes (roughly the lowest fifth of household incomes, allowing for household size).",
      },
      {
        name: "Work",
        what:
          "Unemployment; families with children under 15 where no parent has a job; and people working as labourers, " +
          "machinery operators and drivers, or in lower-skilled service jobs.",
      },
      {
        name: "Education",
        what: "People whose schooling stopped at Year 11 or earlier (counting those with only a basic certificate), and people with no formal schooling at all.",
      },
      {
        name: "Housing",
        what: "Overcrowded homes (too few bedrooms for the household), homes rented for less than $250 a week, and households with no car.",
      },
      {
        name: "Personal circumstances",
        what:
          "People under 70 with a disability who need help with everyday activities, one-parent families, people who " +
          "are separated or divorced, and people who speak English poorly.",
      },
    ],
    combined:
      "The Bureau combines the fifteen measures into one score with principal component analysis, a statistical " +
      "method that weights each measure by how strongly it moves with the others, then ranks every area in Australia " +
      "into tenths. homearea.info keeps those tenths exactly as published.",
    leftOut:
      "The IRSD counts four protected characteristics among its measures: disability, one-parent families, " +
      "separation and divorce, and poor English. They can't be taken out of the published score, so the app shows a " +
      "short caution beside the filter while you use it. The Index of Education and Occupation has none of these, " +
      "and the income and unemployment figures homearea.info adds use nothing about who lives in an area.",
    areas:
      "The 2021 Census's Statistical Areas Level 1 (SA1s), about 400 people each: 59,408 areas in the states, the " +
      "Northern Territory and the ACT. Areas the Bureau didn't score (too few people, or too many in institutions or " +
      "not stated) are left out.",
    ranking: {
      scope: "region",
      text:
        "Every area is compared with the rest of Australia: 1 is the most disadvantaged tenth and 10 the least, as " +
        "the Bureau publishes it. Household income and unemployment are ranked by homearea.info the same way, across " +
        "the whole country.",
    },
    years: "2021 Census; SEIFA 2021 was published in 2023.",
    limits: [
      "It measures disadvantage only: a 10 means few signs of disadvantage, not wealth. Use income or education to " +
        "tell comfortable areas from well-off ones.",
      "The figures are from the 2021 Census; SEIFA from the 2026 Census is not out yet.",
      "Norfolk Island, Christmas Island, the Cocos Islands and Jervis Bay are not covered.",
      "There are no national small-area figures for crime or health: each state's police reports crime for its own " +
        "areas.",
    ],
    sources: [
      {
        name: "Socio-Economic Indexes for Areas (SEIFA) 2021",
        publisher: "Australian Bureau of Statistics",
        url: "https://www.abs.gov.au/statistics/people/people-and-communities/socio-economic-indexes-areas-seifa-australia/latest-release",
      },
      {
        name: "Census of Population and Housing 2021, General Community Profile",
        publisher: "Australian Bureau of Statistics",
        url: "https://www.abs.gov.au/census/find-census-data/datapacks",
      },
    ],
  },
  travel: {
    roads:
      "Roads and paths come from OpenStreetMap. Where a road's speed limit is mapped, driving uses it (up to a " +
      "quarter above the usual speed for that kind of road); elsewhere it assumes a typical limit for that kind of " +
      "road: 110 km/h on motorways and major highways, 60 to 90 on other main roads, 50 on minor town roads and 45 on " +
      "residential streets. These are free-flowing speeds, with no allowance for traffic or parking, and Australian " +
      "driving times have not been measured against another route planner. Walking is about 4.8 km/h and cycling " +
      "about 16 km/h.",
    publicTransport:
      "There is no national timetable. Each state's own is read: Transport for NSW (every operator in New South " +
      "Wales), Transport Victoria, Translink (South East Queensland and regional Queensland towns), Transperth, Adelaide " +
      "Metro, Metro Tasmania (Launceston and Burnie) and Darwin's buses, with smaller services from the Mobility " +
      "Database (Canberra's light rail, SkyBus and a few others). Each is read on its own local clock, for arriving by " +
      "9:00 on an ordinary Tuesday, using services that run between 7:00 and 9:00. Canberra's buses are missing (their " +
      "feed needs a key), and so are Hobart's (Metro Tasmania's Hobart file has expired). No long-distance coach " +
      "company publishes a timetable, so coaches are only those inside the state feeds.",
  },
  search:
    "Addresses come from G-NAF, the national address file (Geoscape Australia). Each postcode is placed at the middle " +
    "of its addresses. The addresses in postcodes 7250 (Launceston) and 2671 (West Wyalong) are held back to test the " +
    "search, so addresses there come from OpenStreetMap and may be less exact.",
};
