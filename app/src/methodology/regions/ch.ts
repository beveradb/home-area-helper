import type { Methodology } from "../types";

export const methodology: Methodology = {
  measure: {
    title: "Income",
    kind: "published",
    summary:
      "Switzerland's communes are compared on one official figure: the net income of the middle taxpayer in each " +
      "commune, adjusted for the size of the household, from the Federal Tax Administration's statistics of the " +
      "federal income tax. It is a single statistic, not an index of several things, and homearea.info does nothing " +
      "to it except rank the communes from lowest to highest.",
    why:
      "Switzerland publishes no open deprivation index. The one small-area index, Swiss-SEP, is released only to " +
      "researchers under a signed agreement, and nothing open on income, education or work is published for anything " +
      "smaller than a commune. Of the tax figures, the middle (median) taxpayer's income is used rather than the " +
      "average, because a few very rich taxpayers can pull the average far up (in Wollerau it is three times the " +
      "median), and the household-adjusted figure makes a family's income comparable with a single person's.",
    ingredients: [
      {
        name: "Net income of the middle taxpayer",
        what:
          "Half of a commune's taxpayers have more, half less. Net income is income as assessed for the federal tax " +
          "before the social deductions are taken off, and it is adjusted for the number of people in the household. All taxpayers are counted, " +
          "whether or not they owe any tax. From the Federal Tax Administration, for tax year 2022.",
      },
    ],
    combined:
      "There is only one figure, so nothing is combined: the communes are put in order of that income and cut into tenths.",
    leftOut:
      "The file holds incomes and nothing about who earns them: nothing here measures race, ethnicity, migration, " +
      "religion, age, disability, family status or language.",
    areas:
      "Communes: the 2,148 that existed in 2022, on swisstopo's boundaries of January 2022, the same list as the tax " +
      "figures. Communes merged since then show as their old parts, each with its own figure. Most are small (the " +
      "middle one has about 1,700 people), but a city is one commune however large: Zürich, with 420,000 people, is a " +
      "single area, as are Geneva, Basel, Bern and Lausanne. A commune's share of a lake is part of it.",
    ranking: {
      scope: "region",
      text:
        "Each commune is compared with every other commune in Switzerland and placed in a tenth, with roughly the same " +
        "number of communes in each (about 215): 1 is the tenth with the lowest incomes, 10 the highest.",
    },
    years: "Incomes for tax year 2022; commune boundaries of January 2022.",
    limits: [
      "A town has one value from edge to edge, so this can't tell a well-off district of Zürich or Geneva from a poorer one.",
      "It is income alone: it says nothing directly about education, work, health or housing.",
      "People taxed at source, many of them foreign workers without a settlement (C) permit, aren't in the tax statistics, " +
        "so communes where many of them live are described by their other residents only.",
      "Tenths are counted in communes, so a village of a few hundred people weighs as much in the ranking as Zürich.",
      "The figures stop at the Swiss border: the map shows no scores in the neighbouring countries.",
    ],
    sources: [
      {
        name: "Statistische Kennzahlen direkte Bundessteuer, natürliche Personen, tax year 2022",
        publisher: "Eidgenössische Steuerverwaltung (ESTV, the Federal Tax Administration)",
        url: "https://www.estv.admin.ch/de/statistiken-zur-direkten-bundessteuer",
      },
      {
        name: "swissBOUNDARIES3D, January 2022",
        publisher: "swisstopo (the Federal Office of Topography)",
        url: "https://www.swisstopo.admin.ch/en/terms-of-use-free-geodata-and-geoservices",
      },
    ],
  },
  travel: {
    roads:
      "Roads and paths come from OpenStreetMap. Where a road has a speed limit recorded, driving uses it; where it " +
      "doesn't, a typical speed for that kind of road is assumed, a step below Switzerland's general limits (50 km/h " +
      "in built-up areas, 80 outside them, 120 on motorways): 120 on motorways, 90 on motorroads, 75 on main roads, " +
      "down to 50 on minor roads and 30 on residential streets. " +
      "Mountain roads and passes are taken at the speed their kind of road suggests, without allowing for bends and " +
      "climbs, so drives over the Alps may come out faster than they really are. These are free-flowing speeds with no allowance for traffic, and they haven't yet " +
      "been checked against real journey times.",
    publicTransport:
      "Timetables come from Switzerland's national timetable on opentransportdata.swiss, which holds every operator: " +
      "SBB, BLS, PostBus, the city networks, boats, cable cars and funiculars. FlixBus coaches are added from " +
      "FlixBus's own feed. Journeys are worked out for Tuesday 12 January 2027, in the timetable that starts on 13 " +
      "December 2026, arriving by 9 in the morning. The train option also includes trams, the metro and cable cars. " +
      "So few coaches run in that morning window that there is no separate coach option, but they count under any " +
      "public transport.",
  },
  search:
    "Addresses come from swisstopo's official directory of building addresses. German, French and Italian addresses " +
    "are all understood, and places can be found by their German, French, Italian or Romansh names (\"Genf\" finds " +
    "Genève). A canton's two letters can follow a place (\"Buchs SG\"). Each four-digit postcode is placed at the " +
    "middle of its addresses, or at swisstopo's point for the locality where no address carries it.",
};
