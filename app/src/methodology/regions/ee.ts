import type { Methodology } from "../types";

export const methodology: Methodology = {
  measure: {
    title: "Hardship",
    kind: "own",
    summary:
      "homearea.info's own index of hardship for Estonia's villages, towns and town districts, made from the 2021 " +
      "census. Half of it is how many people of working age have a job, from the census on a grid of 1 km squares; " +
      "the other half is the municipality's (or Tallinn district's) census figures for unemployment and education. " +
      "It is not an official index, and neither Statistics Estonia nor Eurostat publishes or endorses it.",
    why:
      "Estonia publishes no index of deprivation, and no census figures on work, education or income below the " +
      "municipality, apart from Tallinn's eight districts and a few towns counted on their own. The one finer " +
      "economic figure is employment on Eurostat's 1 km census grid, so the index pairs it with the municipality's " +
      "figures.",
    ingredients: [
      {
        name: "Employment, area by area",
        what:
          "People in work for every person aged 15 to 64, from the 2021 census on Eurostat's 1 km grid. Each square's " +
          "people are shared among the areas it touches by where the homes are, using the national address register. " +
          "This is half of the index.",
      },
      {
        name: "Unemployment",
        what:
          "The unemployment rate of people aged 15 to 64 in the municipality, Tallinn or Kohtla-Järve district, or " +
          "town the census counts on its own, from Statistics Estonia's 2021 census.",
      },
      {
        name: "Education",
        what:
          "Of people aged 25 to 64 (so students and pensioners don't set the figure), the share with basic education " +
          "or less and the share with higher education, in the same municipality, district or town. From the 2021 " +
          "census.",
      },
    ],
    combined:
      "The municipality's three figures (unemployment and the two education shares) are each put on the same scale " +
      "(how far a place is above or below the average, allowing for how spread out the figure is), turned so that " +
      "higher is better, and averaged with equal weights. That makes one half; the area's own employment rate, on the same kind of scale, is the other. The two halves are " +
      "averaged with equal weights.",
    leftOut:
      "The grid's columns on age, sex, country of birth and moving home aren't read, nor any census table about " +
      "ethnic nationality, mother tongue, citizenship, religion, disability, households or families. Main source of " +
      "income was looked at and not used: its \"benefits\" include students' allowances, so it would mark Tartu, a " +
      "university town, as poor.",
    areas:
      "Statistics Estonia's settlement units: villages, small towns and towns, about 4,600 areas in all. Tallinn, " +
      "Tartu, Pärnu, Narva, Viljandi, Rakvere, Elva, Võru and a few more towns are split into their asumid, the " +
      "neighbourhoods people use (84 in Tallinn, 33 in Tartu), as mapped by the Land and Spatial Development Board.",
    ranking: {
      scope: "region",
      text:
        "Areas are put in order across the whole of Estonia and cut into tenths of the country's people aged 15 to 64, " +
        "not tenths of areas: otherwise four thousand villages would fill the tenths and Tallinn would crowd into the " +
        "top two. 1 is the tenth of people in the areas with the most hardship, 10 the least.",
    },
    years: "The 2021 census.",
    limits: [
      "Only employment changes from area to area within a municipality; unemployment and education are one value " +
        "per municipality (or Tallinn district, or town counted on its own), so they can't tell the parts of Tartu, " +
        "Pärnu or Narva apart.",
      "Grid squares are 1 km across, so inside Tallinn and Tartu neighbouring asumid share squares and come out alike.",
      "Eurostat slightly alters small counts on the grid to protect privacy, so villages with fewer than 100 people " +
        "aged 15 to 64 are pooled with the other small villages of their municipality and share one employment figure.",
      "There is no income figure: none is published for areas this small.",
      "The figures are from the 2021 census.",
    ],
    sources: [
      {
        name: "Population and housing census 2021, and its settlement units",
        publisher: "Statistics Estonia (Statistikaamet)",
        url: "https://andmed.stat.ee/en/stat/rahvaloendus__rel2021",
      },
      {
        name: "Census 2021 population grid, 1 km",
        publisher: "Eurostat (© European Union)",
        url: "https://ec.europa.eu/eurostat/web/gisco/geodata/population-distribution/population-grids",
      },
      {
        name: "Unofficial areas (asumid) and the address data system",
        publisher: "Maa- ja Ruumiamet (Land and Spatial Development Board)",
      },
    ],
  },
  travel: {
    roads:
      "Roads and paths come from OpenStreetMap. Where a road has a speed limit recorded, driving uses it; where it " +
      "doesn't, a speed for that kind of road is assumed, set at or a step below Estonia's general limits (50 km/h " +
      "in built-up areas, 90 outside them): 100 km/h on roads mapped as motorways, 90 on other major roads, 80 down " +
      "to 50 on smaller roads as they get smaller, and 40 on residential streets. These are free-flowing speeds with no allowance for traffic, and they " +
      "haven't yet been checked against real journey times.",
    publicTransport:
      "Timetables come from the national feed of the Ministry of Regional Affairs and Agriculture (the data behind " +
      "peatus.ee): every bus, Elron's and Tallinn's trains, Tallinn's trams and the island ferries, with FlixBus's " +
      "coaches beside it. Journeys are worked out for an ordinary Tuesday (not in a holiday week) in the timetables " +
      "current when the data was built, arriving by 9 in the morning.",
  },
  search:
    "Addresses come from the national address system. Streets are written as people write them: \"Uus 15\" rather " +
    "than \"Uus tn 15\", and \"Narva mnt\" for maantee. Each five-digit postcode is placed at the middle of its " +
    "addresses. Places are shown with their county (\"Otepää, Valga maakond\").",
};
