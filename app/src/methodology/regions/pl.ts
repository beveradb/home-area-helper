import type { Methodology } from "../types";

export const methodology: Methodology = {
  measure: {
    title: "Hardship",
    kind: "own",
    summary:
      "homearea.info's own index of hardship for Poland. Half of it is how many people of working age have a job, " +
      "measured on a grid of 1 km squares from the 2021 census; the other half is the gmina's (or Warsaw district's) " +
      "figures from Statistics Poland (GUS) for unemployment, education and income. It is not an official index, and " +
      "neither GUS nor Eurostat publishes or endorses it.",
    why:
      "Poland publishes no index of deprivation for small areas. GUS's poverty maps stop at the powiat (county), " +
      "older academic studies of local deprivation are reports on the 2011 census, and GUS's own census grid has " +
      "only population by sex and age. The finest open figures are GUS's Local Data Bank, one value per gmina, and " +
      "Eurostat's 1 km census grid, which carries employment.",
    ingredients: [
      {
        name: "Employment, square by square",
        what:
          "People in work for every person aged 15 to 64 living in the area, from the 2021 census on Eurostat's 1 km " +
          "grid. This is half of the index.",
      },
      {
        name: "Registered unemployment",
        what:
          "The registered unemployed as a share of people of working age in the gmina (or Warsaw district), 2024. " +
          "From GUS's Local Data Bank.",
      },
      {
        name: "Education",
        what:
          "Two figures: the share of people aged 13 and over with higher education, and the share with primary " +
          "education or less, of those whose education is known, in the gmina (or Warsaw district). From the 2021 " +
          "census, via GUS's Local Data Bank. Counting from 13 includes pupils, so where many children live the share " +
          "with higher education reads a little lower and the share with primary or less a little higher.",
      },
      {
        name: "Income",
        what:
          "The part of its residents' personal income tax that the gmina receives, in złoty per resident, for 2023. " +
          "It isn't income itself, but it follows what people there earn. In cities that are also counties, the " +
          "county's part is taken out so they compare with other gminas. One figure per gmina: Warsaw has one for the " +
          "whole city. From GUS's Local Data Bank.",
      },
    ],
    combined:
      "The gmina's four figures (unemployment, the two education shares and income tax) are each put on the same " +
      "scale (how far a gmina is above or below the average, allowing for how spread out the figure is), turned so " +
      "that higher is better, and averaged with equal weights, so education counts twice within this half. That " +
      "makes one half; the area's own employment rate, on the same kind of scale, is the other. The two halves are averaged " +
      "with equal weights.",
    leftOut:
      "The grid's columns on age, sex, country of birth and moving home aren't read, nor any GUS figure split by " +
      "sex, age, nationality, religion, disability or household type. Social assistance is left out too: it says as " +
      "much about a gmina's own policy as about need.",
    areas:
      "Outside the bigger towns, an area is a gmina, or the town or rural part of a mixed gmina, and the 1 km squares " +
      "are shared among them by where their homes are. Warsaw is split into its 18 districts and Kraków and Łódź into " +
      "their old districts. Any town, Warsaw district or old district with at least 30,000 people aged 15 to 64 is " +
      "divided into its 1 km squares, each cut to the town's edge and an area of its own, because the statistics " +
      "have nothing finer. About 15,000 areas in all.",
    ranking: {
      scope: "region",
      text:
        "Areas are put in order across the whole of Poland and cut into tenths of the country's people aged 15 to 64, " +
        "not tenths of areas: each tenth holds about a tenth of the people. 1 is the tenth of people in the areas with " +
        "the most hardship, 10 the least.",
    },
    years: "Employment and education from the 2021 census; registered unemployment 2024; income tax 2023.",
    limits: [
      "Only employment changes from square to square; unemployment, education and income are one value per gmina " +
        "(unemployment and education per district in Warsaw), so they are the same everywhere in Wrocław, Poznań " +
        "or Gdańsk.",
      "Kraków's and Łódź's old districts have no figures of their own in GUS's data, so they take their city's.",
      "A square is 1 km across: a street of villas and an estate of blocks in the same square share a value.",
      "Eurostat slightly alters small counts on the grid to protect privacy, and in the divided towns a square " +
        "with fewer than 100 people aged 15 to 64 takes its town's employment rate.",
      "Income tax for 2023 is used because a new law changed how it is shared from 2024.",
    ],
    sources: [
      {
        name: "Bank Danych Lokalnych (Local Data Bank)",
        publisher: "GUS (Statistics Poland)",
        url: "https://bdl.stat.gov.pl/bdl/start",
      },
      {
        name: "Census 2021 population grid, 1 km",
        publisher: "Eurostat (© European Union)",
        url: "https://ec.europa.eu/eurostat/web/gisco/geodata/population-distribution/population-grids",
      },
      {
        name: "Państwowy Rejestr Granic (register of boundaries) and address points",
        publisher: "GUGiK (Head Office of Geodesy and Cartography)",
      },
    ],
  },
  travel: {
    roads:
      "Roads and paths come from OpenStreetMap. Where a road has a speed limit recorded, driving uses it; where it " +
      "doesn't, a speed for that kind of road is assumed, set at or a step below Poland's general limits (50 km/h " +
      "in built-up areas, 90 outside them, 140 on motorways): 140 km/h on motorways, 110 on expressways and other " +
      "major roads, 80 down to 50 on smaller roads as they get smaller, and 40 on residential streets. These are free-flowing speeds with no " +
      "allowance for traffic, and they haven't yet been checked against real journey times.",
    publicTransport:
      "Poland has no national timetable feed, so timetables are gathered one by one: every train (from PKP PLK's " +
      "data), Warsaw's WKD line, over thirty city networks (among them Warsaw, Upper Silesia, Kraków, Łódź, Wrocław, Poznań, " +
      "Gdańsk, Gdynia and Szczecin) and FlixBus's coaches. Journeys are worked out for an ordinary Tuesday (not in a " +
      "holiday week) chosen when the data was built, arriving by 9 in the morning; a timetable that ends before that " +
      "day, as WKD's can, is read for its own last Tuesday. Almost no regional bus companies publish timetables, so " +
      "country buses are mostly missing, and some towns (Bielsko-Biała, Grudziądz among them) have none.",
  },
  search:
    "Addresses come from the national register of address points. In a village without street names the village " +
    "stands in for the street (\"Wierzbiec 12\"). Addresses can be typed the Polish way, with \"ul.\" or \"al.\" and " +
    "a flat after a slash (\"Marszałkowska 10/12\"). Each postcode (\"00-001\") is placed at the middle of its addresses.",
};
