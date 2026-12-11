import type { Methodology } from "../types";

export const methodology: Methodology = {
  measure: {
    title: "Economic hardship",
    kind: "own",
    summary:
      "homearea.info's own index of economic hardship for the parishes (freguesias) of mainland Portugal, made from " +
      "figures published by Portugal's statistics office, INE: the 2021 census and income declared on tax returns " +
      "for 2024. It is not an official index, and INE doesn't publish or endorse it.",
    why:
      "INE publishes no deprivation index. The only one for small areas, the Portuguese version of the European " +
      "Deprivation Index, is built on the 2011 census, too old to show. The 2021 census publishes education, work and " +
      "housing figures per parish but not for anything smaller (its small areas carry only counts of buildings, " +
      "homes and people by sex and age), so parishes are the finest areas possible.",
    ingredients: [
      {
        name: "Typical income",
        what:
          "The median gross income declared per taxpayer in 2024, before tax. INE publishes it only for parishes with " +
          "at least 2,000 taxpayers; a smaller parish takes its municipality's figure.",
      },
      {
        name: "Unemployment",
        what: "The unemployed as a share of people who are working or looking for work. From the 2021 census.",
      },
      {
        name: "Degree",
        what: "The share of residents aged 21 and over with a completed higher-education degree. From the 2021 census.",
      },
      {
        name: "Nine years of school",
        what:
          "The share of residents aged 15 and over who finished at least lower secondary school (the 3º ciclo, nine " +
          "years). From the 2021 census.",
      },
      {
        name: "Overcrowding",
        what:
          "The share of households living in a home with fewer rooms than they need. INE works out the rooms a " +
          "household needs from how many people live in it and who they are. From the 2021 census.",
      },
    ],
    combined:
      "Each figure is put on the same scale (how far a parish is above or below the average parish, allowing for how " +
      "spread out the figure is), turned so that higher means less hardship, and the five are averaged with equal " +
      "weights. A parish needs at least four of the five figures to get a score.",
    leftOut:
      "None of the ingredients is a protected characteristic, and INE's figures by nationality, religion, " +
      "disability, age group, marital status or household type aren't read. Overcrowding is a measure of the home, " +
      "not of the family: the household's size only sets how many rooms it needs. It is kept because cramped " +
      "housing is one of the plainest signs of hardship, though large households are more likely to count.",
    areas:
      "Parishes (freguesias) of mainland Portugal, 2,874 of them, from a few dozen people to about 70,000. They are " +
      "large in the two big cities: Lisbon has 24 and Porto 7, so one figure covers many streets there. The outlines " +
      "are INE's 2021 census geography, joined up by parish.",
    ranking: {
      scope: "region",
      text:
        "Each parish is compared with every other parish of mainland Portugal and placed in a tenth, with roughly " +
        "the same number of parishes in each: 1 is the tenth with the most economic hardship, 10 the least. Madeira " +
        "and the Azores aren't part of this map yet, so they aren't in the comparison.",
    },
    years: "Census 2021; income declared on tax returns for 2024.",
    checks:
      "It agrees only loosely with the 2011 Portuguese deprivation index, parish by parish (a rank correlation of " +
      "0.33). Ten years, a new census and different ingredients lie between them, so that is a weak check.",
    limits: [
      "Parishes in Lisbon and Porto are large, so differences between streets inside one don't show.",
      "Most parishes have too few taxpayers for INE to publish their income, so they share their municipality's " +
        "figure.",
      "Education, work and housing are from the 2021 census.",
      "Older people tend to have fewer years of school, so the two education figures lean a little against parishes " +
        "where many old people live.",
      "Large households are more likely to be counted as overcrowded, so that figure leans a little against parishes " +
        "with many big families.",
    ],
    sources: [
      {
        name: "Census 2021 (Censos 2021) and local income statistics from tax returns, 2024",
        publisher: "INE (Instituto Nacional de Estatística, Statistics Portugal)",
        url: "https://censos.ine.pt",
      },
      {
        name: "BGRI 2021 (census geography), mainland",
        publisher: "INE (Instituto Nacional de Estatística, Statistics Portugal)",
      },
    ],
  },
  travel: {
    roads:
      "Roads and paths come from OpenStreetMap. Where a road has a speed limit recorded, driving uses it; where it " +
      "doesn't, a speed is assumed from the kind of road, stepped down from Portugal's general limits (120 km/h on " +
      "motorways, 100 on roads for motor vehicles only, 90 on open roads, 50 in towns): 120 on motorways, 100 on " +
      "main trunk roads, 80 on main roads, 70 and 60 on smaller ones, 50 on minor roads and 40 on residential " +
      "streets. A recorded limit counts up to a quarter above that assumed speed. These are free-flowing speeds " +
      "with no allowance for traffic, and they haven't yet been checked against real journey times.",
    publicTransport:
      "Portugal has no single open timetable feed, so timetables are gathered from their publishers: CP's trains " +
      "(with Lisbon's and Porto's suburban lines), Metro de Lisboa, Metro do Porto, Porto's STCP buses, Carris " +
      "Metropolitana and Fertagus, plus Lisbon's Carris buses and trams, Metro Sul do Tejo, the Tagus ferries and the " +
      "networks of Barreiro, Cascais, Braga and the Algarve from the Mobility Database, and FlixBus's coaches. " +
      "Journeys are worked out for Tuesday 15 December 2026, arriving by 9 in the morning (STCP's from a Tuesday " +
      "within its latest timetable, which ended in November). Missing: Rede Expressos' coaches, the regional buses " +
      "of the north and centre, and Porto's suburban buses.",
  },
  search:
    "Addresses come from INE's building register, about 2.3 million doors on the mainland. Postcodes are seven " +
    "digits (\"1000-289\"), usually one street or part of one, each placed at the middle of its addresses; the " +
    "first four digits alone find a wider area. Places are shown with their municipality (\"Carcavelos, Cascais\").",
};
