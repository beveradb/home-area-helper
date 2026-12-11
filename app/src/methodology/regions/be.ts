import type { Methodology } from "../types";

export const methodology: Methodology = {
  measure: {
    title: "Income",
    kind: "published",
    summary:
      "Belgium's neighbourhoods are compared on one official figure: the median net taxable income per tax " +
      "declaration in each statistical sector, published by Statbel, the Belgian statistical office. It is a single " +
      "statistic, not an index of several things, and homearea.info does nothing to it except rank the areas from " +
      "lowest to highest. There is no overall deprivation score for Belgium.",
    why:
      "Belgium publishes no current index of deprivation. The only one with several parts, the Belgian Indices of " +
      "Multiple Deprivation, describes 2011, is drawn on statistical sectors that were redrawn in 2025 (about half no " +
      "longer match), measures crime only for whole municipalities, and counts people out of work because of a " +
      "disability in its employment part, which can't be taken out of the published score. No open table of " +
      "unemployment or education by statistical sector was found, so income stands alone.",
    ingredients: [
      {
        name: "Median net taxable income",
        what:
          "The net taxable income on the middle tax declaration in the sector (half of declarations show more, half " +
          "less), in euros, for the income year 2024. From Statbel's fiscal statistics on income by statistical sector.",
      },
    ],
    combined:
      "There is only one figure, so nothing is combined: the sectors are put in order of that income and cut into tenths.",
    leftOut:
      "The figure is about incomes only: nothing in it measures race, ethnicity, immigration, religion, age, " +
      "disability, family status or language.",
    areas:
      "Statbel's statistical sectors, as drawn on 1 January 2026: small areas within each municipality, typically a " +
      "few hundred people each (the middle one has about 320). Of about 20,800 sectors, 18,196 have a figure and are " +
      "on the map. A sector is named with its municipality, such as \"Kuip, Gent\"; in Brussels both the French and " +
      "Dutch names are given.",
    ranking: {
      scope: "region",
      text:
        "Each sector is compared with every other sector in Belgium that has a figure, across Flanders, Wallonia and " +
        "Brussels alike, and placed in a tenth with roughly the same number of sectors in each: 1 is the tenth with " +
        "the lowest incomes, 10 the highest.",
    },
    years: "Incomes for the income year 2024; sector outlines of 1 January 2026.",
    checks:
      "Where a sector's code is unchanged since 2011 (9,588 of them), the income tenths put sectors in broadly the same " +
      "order as the 2011 Belgian Indices of Multiple Deprivation (a rank correlation of 0.67, where 1 would be the " +
      "same order). The two are 13 years apart, so this is a check of direction only.",
    limits: [
      "It is income alone: it says nothing directly about work, education, health, housing or crime.",
      "The figure is per tax declaration, not per household: a single person files one, and a married or legally " +
        "cohabiting couple files one between them. It isn't adjusted for how many people live on it.",
      "Sectors where many students or pensioners live read lower than their residents' circumstances would suggest.",
      "Sectors with too few declarations for Statbel to publish a figure, and sectors where nobody lives, have no " +
        "figure and are left off the map.",
      "The figures stop at Belgium's border.",
    ],
    sources: [
      {
        name: "Fiscal statistics on income by statistical sector",
        publisher: "Statbel (Statistics Belgium)",
        url: "https://statbel.fgov.be/en/open-data/fiscal-statistics-income-statistical-sector",
      },
      {
        name: "Statistical sectors 2026",
        publisher: "Statbel (Statistics Belgium)",
        url: "https://statbel.fgov.be/en/open-data/statistical-sectors-2026",
      },
    ],
  },
  travel: {
    roads:
      "Roads and paths come from OpenStreetMap. Where a road has a speed limit recorded, driving uses it; where it " +
      "doesn't, a typical speed for that kind of road is assumed: 120 km/h on motorways, 75 on main roads, down to 50 " +
      "on minor roads and 30 on residential streets. On open roads the law says 70 in Flanders and Brussels and 90 in " +
      "Wallonia; where a road is marked with its region's limit that is used, and where it is marked only as an open " +
      "road, 80 is assumed. These are free-flowing speeds with no allowance for traffic, and they haven't yet been " +
      "checked against real journey times.",
    publicTransport:
      "Timetables come from GTFS.be's national feed, which brings together SNCB/NMBS trains, De Lijn, TEC and " +
      "STIB/MIVB (with Eurostar and a few other rail operators) in one file. Journeys are worked out for an ordinary " +
      "Tuesday away from holidays, 15 December 2026, arriving by 9 in the morning. Trains, metro and trams are one " +
      "option. There are no coach timetables for Belgium, so there is no coach option.",
  },
  search:
    "Addresses come from BeST Address, the federal merge of the Flemish, Brussels and Walloon address registers. " +
    "Streets are in the municipality's language; in Brussels both the French and Dutch names are found (\"Rue de la " +
    "Loi\" and \"Wetstraat\"). Each four-digit postcode is placed at the middle of its addresses. Some Walloon " +
    "addresses have no position in the register and are found only where OpenStreetMap has them.",
};
