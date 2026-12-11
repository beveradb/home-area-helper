import type { Methodology } from "../types";

export const methodology: Methodology = {
  measure: {
    title: "Household income",
    kind: "published",
    summary:
      "Norway's neighbourhoods are compared on one official figure: the income after tax of the middle household in " +
      "each area, published by Statistics Norway. It is a single statistic, not an index of several things, and " +
      "homearea.info does nothing to it except rank the areas from lowest to highest.",
    why:
      "Norway publishes no index of deprivation for small areas, and this is the only open social or economic figure " +
      "that goes below the municipality. Low income, education and overcrowding are published only for whole " +
      "municipalities and the districts of the four largest cities. A newer set of living-conditions areas from the " +
      "Norwegian Directorate of Health covers only part of the country so far, so it isn't used yet.",
    ingredients: [
      {
        name: "Household income after tax",
        what:
          "The income after tax of the middle household in the area (half of households have more, half less), in " +
          "kroner, for all households together. From Statistics Norway's table 06944, for 2024.",
      },
    ],
    combined:
      "There is only one figure, so nothing is combined: the areas are put in order of that income and cut into tenths.",
    leftOut:
      "Statistics Norway also splits the figure by type of household (people living alone, couples, single parents). " +
      "That is family status, so the split isn't read at all. Nothing here measures race, ethnicity, immigration, " +
      "religion, age, disability or language.",
    areas:
      "Delområder: groups of neighbouring basic statistical units, drawn by Statistics Norway. A typical one holds " +
      "about 1,100 households, but they range from a few dozen to over 16,000, and Oslo has only 60 of them. The " +
      "outlines are Kartverket's basic statistical units, joined into delområder by homearea.info.",
    ranking: {
      scope: "region",
      text:
        "Each area is compared with every other delområde in Norway (1,545 with a figure) and placed in a tenth, " +
        "with roughly the same number of areas in each: 1 is the tenth with the lowest household incomes, 10 the highest.",
    },
    years: "Income for 2024; area outlines from Kartverket's 2026 file.",
    limits: [
      "It is income alone: it says nothing directly about education, work, health or housing.",
      "The figure isn't adjusted for household size, so areas where many people live alone, such as town centres and " +
        "student areas, rank lower than their residents' circumstances would suggest.",
      "A delområde can be large, so one figure covers many streets; differences inside it don't show.",
      "Two small areas in Oslo (Filipstad and Øyene) have no figure, and Svalbard is not covered.",
    ],
    sources: [
      {
        name: "Table 06944: Households' income, by region, type of household, contents and year (median income after tax, all households, by delområde)",
        publisher: "Statistisk sentralbyrå (Statistics Norway)",
        url: "https://www.ssb.no/statbank/table/06944",
      },
      {
        name: "Statistiske enheter grunnkretser (basic statistical units)",
        publisher: "Kartverket (the Norwegian Mapping Authority)",
        url: "https://www.kartverket.no",
      },
    ],
  },
  travel: {
    roads:
      "Roads and paths come from OpenStreetMap. Where a road has a speed limit recorded, driving uses it; where it " +
      "doesn't, a speed is assumed from the kind of road, set a step below Norway's general limits (80 km/h outside " +
      "built-up areas, 110 on motorways): 110 on motorways, 85 on the biggest other roads, then 75, 65 and 55 on " +
      "smaller ones, 50 on minor roads and 40 in residential streets. Whether an unsigned road is in a town or not " +
      "isn't known. These are free-flowing speeds with no allowance for traffic, and they haven't yet been checked " +
      "against real journey times.",
    publicTransport:
      "Timetables come from Entur's national feed, which holds every Norwegian operator: trains, Oslo's metro, trams, " +
      "buses, ferries and express coaches. Journeys are worked out for an ordinary Tuesday (not in a " +
      "holiday week) in the timetable period current when the data was built, arriving by 9 in the morning. The feed files express coaches (NOR-WAY, Vy Buss, FlixBus) as ordinary buses, so they count as buses " +
      "and there is no separate coach option.",
  },
  search:
    "Addresses and postcodes come from Kartverket's official address register. Each four-digit postcode is placed at " +
    "the middle of its addresses. Letters such as ø needn't be typed exactly (\"Tromso\" finds Tromsø).",
};
