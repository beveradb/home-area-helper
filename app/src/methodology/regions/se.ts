import type { Methodology } from "../types";

export const methodology: Methodology = {
  measure: {
    title: "Socio-economic conditions",
    kind: "own",
    summary:
      "homearea.info's own score, worked out for Sweden's 6,160 small statistical areas (DeSO) from Statistics Sweden " +
      "(SCB) figures, following the formula of SCB's socio-economic index: the average of three percentages that " +
      "describe how many people in an area face economic difficulty. SCB publishes its index only for 3,363 larger " +
      "areas; the figures for the smaller ones here are homearea.info's, not SCB's, and SCB doesn't endorse them.",
    why:
      "SCB's socio-economic index is Sweden's official measure of an area's socio-economic conditions, the one behind " +
      "the country's segregation barometer, but it is published only for the larger areas. Working it out one level " +
      "finer shows differences inside them. Not every ingredient is published for the smaller areas in the form SCB " +
      "uses, so one is replaced by a close stand-in and another uses a slightly different age band (see below).",
    ingredients: [
      {
        name: "Low income",
        what:
          "The share of people, of all ages, who live in a household with less than 60% of Sweden's middle income, " +
          "allowing for the household's size. From SCB, 2024.",
      },
      {
        name: "Education",
        what:
          "The share of people aged 25 to 65 who have only compulsory schooling (nine years or fewer). From SCB, 2024. " +
          "This is the age band SCB publishes for the small areas; SCB's own description of its index gives 20 to 64.",
      },
      {
        name: "Unemployment",
        what:
          "The share of people aged 20 to 65 who are unemployed, from SCB, 2024. SCB's own index uses people on social " +
          "assistance for ten months or more or unemployed for over six months, which isn't published for areas this " +
          "small, so this is a stand-in.",
      },
    ],
    combined:
      "Following SCB's formula, the three percentages are simply averaged, each counting the same. A higher average " +
      "means harder conditions; the areas are then ranked on it.",
    leftOut:
      "None of the three ingredients is a protected characteristic. SCB publishes figures for these areas by Swedish " +
      "or foreign background, country of birth, citizenship, age, civil status, household type and disability " +
      "benefits: none of them is read. The index has nothing on crime, health or housing.",
    areas:
      "DeSO areas, Statistics Sweden's small areas for demographic statistics: about 1,700 people in a typical one " +
      "(from about 230 to about 3,000). A DeSO has a code and no name, so each is shown under the name of the larger " +
      "area it sits in (\"Rinkeby\", \"Djursholm södra\").",
    ranking: {
      scope: "region",
      text:
        "Each area is compared with every other DeSO area in Sweden and placed in a tenth, with roughly the same " +
        "number of areas in each: 1 is the tenth with the greatest challenges, 10 the tenth with the best conditions.",
    },
    years: "Figures for 2024 (the official index's latest year), on the 2025 area outlines.",
    checks:
      "Added back up to SCB's larger areas, homearea.info's figures follow SCB's published index almost exactly (a correlation " +
      "of 0.997 across 3,362 areas, and on average about half a point away on the index's scale). The unemployment " +
      "stand-in is the least exact part, and it still follows SCB's ingredient closely.",
    limits: [
      "The third ingredient is a stand-in: it counts anyone unemployed, not people out of work or on social " +
        "assistance for a long time.",
      "It describes economic circumstances only: crime, health, housing and services aren't in it.",
      "Figures are for 2024; an area that has changed fast since then won't show it.",
    ],
    sources: [
      {
        name: "Low economic standard (TAB6685), education (TAB6534) and labour market status (TAB6680) by DeSO, 2024",
        publisher: "Statistics Sweden (SCB)",
        url: "https://www.statistikdatabasen.scb.se/",
      },
      {
        name: "DeSO 2025 boundaries",
        publisher: "Statistics Sweden (SCB)",
        url: "https://www.scb.se/vara-tjanster/oppna-data/oppna-geodata/demografiska-statistikomraden-deso/",
      },
    ],
  },
  travel: {
    roads:
      "Roads and paths come from OpenStreetMap. Where a road has a speed limit recorded, driving uses it; where it " +
      "doesn't, a speed is assumed from the kind of road: 110 km/h on motorways, 90 on the biggest other roads, then " +
      "80, 70 and 60 on smaller ones, 50 on minor roads and 40 in residential streets (Sweden's base limit outside " +
      "towns is 70, but many roads are signed higher). Whether an unsigned road is in a town or not isn't known. " +
      "These are free-flowing speeds with no allowance for traffic, and they haven't yet been checked against real " +
      "journey times.",
    publicTransport:
      "Timetables come from Samtrafiken's national feed, GTFS Sverige 2, which holds every Swedish operator: SJ, SL, " +
      "Västtrafik, Skånetrafiken and every other county's services, ferries and FlixBus. Journeys are worked out for " +
      "an ordinary Tuesday (not in a holiday week) in the timetable period current when the data was built, arriving " +
      "by 9 in the morning. Express coaches are filed as buses in the feed, so " +
      "they count as buses and there is no separate coach option.",
  },
  search:
    "Sweden's official address register isn't openly available, so street addresses come only from OpenStreetMap, " +
    "which holds about a quarter of them. Postcodes come from GeoNames and are placed at their town, not their " +
    "street: a postcode finds the town.",
};
