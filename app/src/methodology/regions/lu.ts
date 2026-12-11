import type { Methodology } from "../types";

export const methodology: Methodology = {
  measure: {
    title: "Economic hardship",
    kind: "own",
    summary:
      "Luxembourg's communes are compared on homearea.info's own index of economic hardship, made from two figures " +
      "that STATEC, Luxembourg's statistics office, publishes for each commune: the median monthly salary and the " +
      "unemployment rate. It is not an official index, and STATEC doesn't endorse it. Each of the two figures can " +
      "also be used on its own, as Salaries and Employment.",
    why:
      "Luxembourg publishes nothing social or economic for areas smaller than a commune. STATEC's 2017 " +
      "socio-economic index of communes was not used: one of its ingredients is the share of single-parent " +
      "households, and its values exist only as a table in a PDF bulletin, not as data. No commune table exists for " +
      "education, for people on the minimum income (REVIS) or for kinds of job, so those couldn't be added.",
    ingredients: [
      {
        name: "Salaries",
        what:
          "The monthly salary of the employee in the middle of the commune's employees (half earn more, half less), " +
          "in euros, for 2025. From STATEC's table of monthly salaries by municipality.",
      },
      {
        name: "Unemployment",
        what:
          "Of the people working or looking for work, the share who are unemployed, for 2025. From STATEC's table of " +
          "employment and unemployment by municipality, built from the social security office (IGSS) and the " +
          "employment agency (ADEM).",
      },
    ],
    combined:
      "Each figure is put on the same scale (how far a commune is above or below the average commune), turned so " +
      "that higher always means less hardship, and the two are averaged with equal weight. A commune needs both figures.",
    leftOut:
      "Nothing in the index measures race, ethnicity, immigration, religion, age, disability, family status or " +
      "language. The 2021 census tables by commune were not read: they are broken down by age, sex, citizenship, " +
      "country of birth, marital status and household type.",
    areas:
      "Communes: all 100 of them, the finest areas anything is published for. Most hold between 1,000 and 10,000 " +
      "people, but the whole of Luxembourg City (about 130,000 people, a fifth of the country) is a single area, and " +
      "so is each of the southern towns.",
    ranking: {
      scope: "region",
      text:
        "Each commune is compared with Luxembourg's other 99 and placed in a tenth, ten communes to a tenth: 1 is " +
        "the tenth with the most economic hardship, 10 the least.",
    },
    years: "Salaries and unemployment for 2025; commune outlines from the Administration du cadastre et de la topographie's current file, updated monthly.",
    limits: [
      "A commune is one area, however large: every street in Luxembourg City gets the same score, so it can't tell " +
        "one part of the capital from another.",
      "With only 100 communes, a tenth is just ten communes, so one step on the scale can be a big jump.",
      "The salary figure is for employees only: pensions, benefits and the self-employed aren't in it. STATEC's " +
        "notes don't say whether it counts people by where they live or where they work; the ranking looks like " +
        "where they live, but this isn't confirmed.",
      "STATEC asks for very careful use of the unemployment figures: people are placed by postcode, and some " +
        "postcodes cross commune borders.",
      "The scores cover Luxembourg only: places over the border in Belgium, France and Germany have none.",
    ],
    sources: [
      {
        name: "Monthly salaries by municipality",
        publisher: "STATEC (Luxembourg's statistics office)",
        url: "https://lustat.statec.lu/vis?df[ds]=ds-release&df[id]=DF_C1600&df[ag]=LU1",
      },
      {
        name: "Employment and unemployment by canton and municipality (from IGSS and ADEM)",
        publisher: "STATEC (Luxembourg's statistics office)",
        url: "https://lustat.statec.lu/vis?df[ds]=ds-release&df[id]=DF_X026&df[ag]=LU1",
      },
      {
        name: "Limites administratives du Grand-Duché de Luxembourg",
        publisher: "Administration du cadastre et de la topographie",
        url: "https://data.public.lu/fr/datasets/limites-administratives-du-grand-duche-de-luxembourg/",
      },
    ],
  },
  travel: {
    roads:
      "Roads and paths come from OpenStreetMap. Where a road has a speed limit recorded, driving uses it; where it " +
      "doesn't, a typical speed for that kind of road is assumed, a step below Luxembourg's general limits (130 km/h " +
      "on motorways, 90 on open roads, 50 in built-up areas): 130 on motorways, 80 on main roads, down to 50 on " +
      "minor roads and 40 on residential streets. The lower motorway limit in wet weather (110) isn't " +
      "used. These are free-flowing speeds with no allowance for traffic, and they haven't yet been checked against " +
      "real journey times. The road map stops just past the border, so drives in from Trier, Arlon or Thionville " +
      "can't be worked out.",
    publicTransport:
      "Timetables come from the national feed of the Administration des transports publics, which holds CFL's " +
      "trains, the Luxtram, the national RGTR buses, Luxembourg City's buses, TICE in the south and the cross-border " +
      "lines. Journeys are worked out for an ordinary Tuesday away from holidays, 12 January 2027, arriving by 9 in " +
      "the morning. Train and tram are one option. There are no coach timetables, so there is no coach option.",
  },
  search:
    "Addresses come from the national register, BD-Adresses, and are written with the village or town rather than " +
    "the commune. Postcodes are found with or without the country's letter (\"L-1468\" or \"1468\"), each placed at " +
    "the middle of its addresses; most cover a single street.",
};
