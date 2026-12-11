import type { Methodology } from "../types";

export const methodology: Methodology = {
  measure: {
    title: "Economic hardship",
    kind: "own",
    summary:
      "homearea.info's own index of economic hardship for Iceland's 205 small areas, made from Statistics Iceland's " +
      "2021 census. It puts together household income, unemployment and education. It is not an official index, and " +
      "Statistics Iceland doesn't publish or endorse it.",
    why:
      "Iceland publishes no index of deprivation. Statistics Iceland does publish its 2021 census for 205 small " +
      "areas (smásvæði), and three of its tables describe people's economic circumstances without touching protected " +
      "characteristics, so the index is built from those.",
    ingredients: [
      {
        name: "Household income",
        what:
          "The average monthly household income, adjusted for the size and make-up of each household, and " +
          "the share of households among the lowest-income fifth in Iceland. From the 2021 census.",
      },
      {
        name: "Unemployment",
        what:
          "The registered unemployed as a share of people aged 16 to 74 who work or want to work, on 1 January 2021. " +
          "From the 2021 census.",
      },
      {
        name: "Education",
        what:
          "Two shares of people aged 25 and over: those with compulsory schooling only, and those with a degree. From " +
          "the 2021 census.",
      },
    ],
    combined:
      "Each figure is put on the same scale (how far an area is above or below the average area, allowing for how " +
      "spread out the figure is) and turned so that higher is better. The two income figures make one income score " +
      "and the two education figures one education score. Income, unemployment and education are then averaged with " +
      "equal weights.",
    leftOut:
      "Age, sex, immigration and background, and family and household type are never read. Some census figures are " +
      "left out on purpose: renting (most households own, and renting marks town centres, students and " +
      "newcomers more than hardship, so counting it would steer people away from places with homes to rent); " +
      "households with no adult in work (it counts people on disability pensions); having no car (in central " +
      "Reykjavík that is often a choice); and overcrowding (it follows household size closely). No health or crime " +
      "figures exist for areas this small.",
    areas:
      "Statistics Iceland's small areas (smásvæði 2021): 205 of them, about 1,700 people in a typical one (from about " +
      "800 to about 3,200). In the capital region an area is a neighbourhood; elsewhere a whole town, or several " +
      "villages and the countryside between them, is one area.",
    ranking: {
      scope: "region",
      text:
        "Each area is compared with the other 204 in Iceland and placed in a tenth, with roughly the same number of " +
        "areas in each: 1 is the tenth with the most economic hardship, 10 the least.",
    },
    years: "The census of 1 January 2021.",
    limits: [
      "The census was taken in the first winter of the pandemic, when unemployment was unusually high, and highest " +
        "where tourism is the main employer (Suðurnes, round the airport).",
      "With only 205 areas, outside the capital region a whole town is one figure, so differences within it don't show.",
      "The figures are from 2021, and Iceland has changed quickly since.",
    ],
    sources: [
      {
        name: "Census 2021: household income (CEN1604), activity status (CEN1402) and educational attainment (CEN1304) by small area",
        publisher: "Statistics Iceland (Hagstofa Íslands)",
        url: "https://px.hagstofa.is/pxen/pxweb/en/Ibuar/Ibuar__manntal__2021/",
      },
      {
        name: "Smásvæði 2021 (small area boundaries)",
        publisher: "Statistics Iceland (Hagstofa Íslands)",
      },
    ],
  },
  travel: {
    roads:
      "Roads and paths come from OpenStreetMap. Where a road has a speed limit recorded, driving uses it; where it " +
      "doesn't, a speed is assumed from the kind of road, up to Iceland's open-road limit of 90 km/h: 90 on the " +
      "biggest roads, then 85, 75 and 65 on smaller ones, 55 on minor roads and 40 in residential streets. Whether an " +
      "unsigned road is in a town or not isn't known. The law says 80 on gravel, but a road's surface isn't taken into account, so " +
      "gravel roads come out a little fast. These are free-flowing speeds with no allowance for traffic or weather, " +
      "and they haven't yet been checked against real journey times.",
    publicTransport:
      "Timetables come from Strætó: the capital region's buses, the country buses it runs, and the town buses of " +
      "Akureyri and Reykjanesbær. Journeys are worked out for an ordinary Tuesday (not in a holiday week) in the timetable " +
      "period current when the data was built, arriving by 9 in the morning. " +
      "It is buses only: Iceland has no railway, and ferries, the Westfjords' and Vestmannaeyjar's own buses and " +
      "airport coaches aren't in any timetable we have.",
  },
  search:
    "Addresses come from Iceland's national address register (Staðfangaskrá, from HMS), in both forms of a street's " +
    "name: \"Laugavegur 26\" and \"Laugavegi 26\" both work. Each three-digit postcode is placed at the middle of its " +
    "addresses.",
};
