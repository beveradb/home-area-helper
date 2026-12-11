import type { Methodology } from "../types";

export const methodology: Methodology = {
  measure: {
    title: "Socio-economic deprivation",
    kind: "published",
    summary:
      "Germany's areas are compared on the German Index of Socioeconomic Deprivation (GISD), made by the Robert Koch " +
      "Institute, the federal public health agency. It gives every municipality one score from figures on education, " +
      "work and income. homearea.info uses its 2023 figures as published, including its own ranking into tenths.",
    why:
      "GISD is the only official deprivation index for the whole of Germany, and it is openly licensed. The census grid " +
      "from 2022 is finer, but it has no income, unemployment or education figures: only rents, empty homes, ownership " +
      "and living space. Rent measures prices rather than hardship and follows each local housing market, so it isn't used.",
    ingredients: [
      {
        name: "Education",
        what:
          "The share of employees with a university degree, the share of employees without a vocational qualification, " +
          "and the share of school leavers without a leaving certificate.",
      },
      {
        name: "Employment",
        what: "The unemployment rate, the employment rate and gross wages.",
      },
      {
        name: "Income",
        what:
          "Income tax paid per head, household net income, and the share of adults with serious debts they can't repay.",
      },
    ],
    combined:
      "The Robert Koch Institute condenses the figures in each of the three areas (education, employment, income) " +
      "into one sub-score, then combines the three, each counting about a third, into a single score per municipality. " +
      "homearea.info doesn't recalculate anything.",
    leftOut:
      "None of the nine figures measures race, ethnicity, migration, religion, age, disability, family status or " +
      "language. The index's three sub-scores aren't published, so only the overall score is shown.",
    areas:
      "Municipalities (Gemeinden): 10,775 of them, on the Federal Agency for Cartography and Geodesy's boundaries at " +
      "31 December 2023, the same ones the index uses. Most are villages and small towns, but a city is one " +
      "municipality however large: Berlin, Hamburg, Munich and Cologne are each a single area. About 200 unpopulated " +
      "forest districts have no score.",
    ranking: {
      scope: "region",
      text:
        "Each municipality is compared with every other municipality in Germany. The tenths are the Robert Koch " +
        "Institute's own, counted over municipalities (about 1,078 in each), not over people. The institute numbers " +
        "them with 10 the most deprived; homearea.info turns them round so that 1 is the most deprived tenth and 10 " +
        "the least, without re-ranking.",
    },
    years: "GISD release 2026, figures for 2023; municipal boundaries at 31 December 2023.",
    limits: [
      "A city has one value from edge to edge, so this can't tell a well-off district of Berlin or Munich from a poor one.",
      "Only three of the nine figures (unemployment, the employment rate and income tax) are measured for each " +
        "municipality; the other six are measured for the surrounding district (Kreis) and shared by every " +
        "municipality in it.",
      "Tenths are counted in municipalities, so a village of a few hundred people weighs as much in the ranking as Berlin.",
      "The figures describe 2023; changes since then don't show.",
    ],
    sources: [
      {
        name: "German Index of Socioeconomic Deprivation (GISD), release 2026",
        publisher: "Robert Koch-Institut",
        url: "https://github.com/robert-koch-institut/German_Index_of_Socioeconomic_Deprivation_GISD",
      },
      {
        name: "VG250-EW, administrative areas with population, 31 December 2023",
        publisher: "Bundesamt für Kartographie und Geodäsie (BKG, the Federal Agency for Cartography and Geodesy)",
        url: "https://gdz.bkg.bund.de",
      },
    ],
  },
  travel: {
    roads:
      "Roads and paths come from OpenStreetMap. Where a road has a speed limit recorded, driving uses it; where it " +
      "doesn't, a typical speed for that kind of road is assumed from Germany's general limits (50 km/h in built-up " +
      "areas, 100 outside them): 90 to 100 on main roads, down to 60 on minor roads, 30 on residential " +
      "streets, and 50 where a road is marked only as being in a built-up area. Motorways have no general limit, so 130 km/h, the " +
      "advised speed, is used, also where a stretch is mapped as unlimited. These are free-flowing speeds with no " +
      "allowance for traffic, and they haven't yet been checked against real journey times.",
    publicTransport:
      "Timetables come from gtfs.de's copy of Germany's national timetable (gathered by DELFI), which holds every " +
      "operator in it: trains, S-Bahn, U-Bahn, trams, buses and ferries. FlixBus coaches are added from FlixBus's own " +
      "feed. Journeys are worked out for Tuesday 15 December 2026, arriving by 9 in the morning. So few coaches run " +
      "in that morning window that there is no separate coach option, but they count under any public transport.",
  },
  search:
    "Addresses are the official house coordinates published by fifteen of the sixteen Länder. Bavaria doesn't publish " +
    "its own openly, so its addresses come from OpenStreetMap alone and some may be missing. Each five-digit postcode " +
    "is placed at the middle of its addresses where the Land's file carries postcodes, and at GeoNames' point for it " +
    "elsewhere. Umlauts can be written out (\"Koeln\" finds Köln).",
};
