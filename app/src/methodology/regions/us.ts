import type { Methodology } from "../types";

/** Every US state and the District of Columbia: one method, given the state's name ("South Carolina"). */
export function methodology(state: string): Methodology {
  const place = state === "District of Columbia" ? "the District of Columbia" : state;
  return {
    measure: {
      title: "Economic hardship",
      kind: "own",
      summary:
        "A score of each neighborhood's economic circumstances, made by homearea.info from ten measures in the Census " +
        "Bureau's American Community Survey: income, poverty, unemployment, education, food assistance, crowded homes, " +
        "and access to a car, the internet and health insurance. It is not an official index, and the Census Bureau " +
        "doesn't endorse it.",
      why:
        "No published US index could be used. The CDC's Social Vulnerability Index counts race and ethnicity, age, " +
        "disability, single parents and English ability in its overall figure, and a home search shouldn't rank " +
        "places by who lives there. The Area Deprivation Index from the University of Wisconsin–Madison may not be " +
        "republished without permission. So homearea.info builds its own from the Census Bureau's survey figures, " +
        "using only measures of economic circumstances.",
      ingredients: [
        {
          name: "Low income",
          what: "The share of people whose income is under one and a half times the federal poverty line.",
        },
        {
          name: "Household income",
          what: "The median household income (the household in the middle). Lower income counts as more hardship.",
        },
        {
          name: "Unemployment",
          what: "The share of people in the civilian labor force (working or looking for work) who have no job.",
        },
        {
          name: "No high school diploma",
          what: "The share of adults aged 25 and over without a high school diploma or equivalent.",
        },
        {
          name: "No bachelor's degree",
          what: "The share of adults aged 25 and over without a bachelor's degree.",
        },
        {
          name: "Food assistance",
          what: "The share of households that received SNAP (food stamps) in the past year.",
        },
        {
          name: "Crowded homes",
          what: "The share of homes with more than one person per room.",
        },
        {
          name: "No car",
          what: "The share of households without a vehicle.",
        },
        {
          name: "No internet",
          what: "The share of households without an internet subscription.",
        },
        {
          name: "No health insurance",
          what: "The share of people aged 19 to 64 without health insurance.",
        },
      ],
      combined:
        `Each measure is put on one scale: how far an area is above or below the average for ${place}, in standard ` +
        "steps (extreme values are capped at three steps either way, so one odd figure can't dominate). The ten are " +
        "then averaged with equal weights. Where the survey has no figure for one measure, the surrounding census " +
        "tract's figure is used, or failing that the state's middle value; an area missing more than two measures " +
        "gets no score.",
      leftOut:
        "Nothing about race, ethnicity, age, disability, family make-up or language goes into the score. Home values " +
        "and rents are not in it either.",
      areas:
        "Census block groups, the smallest areas the survey's figures are published for: parts of a census tract, " +
        "generally drawn to hold between 600 and 3,000 people. Block groups with fewer than 100 people or 30 " +
        "households are not scored, and are left unshaded.",
      ranking: {
        scope: "state",
        text:
          `Every scored block group in ${place} is ranked by its score and split into ten equal groups: 1 is the tenth ` +
          `with the most hardship, 10 the tenth with the least. Areas are compared only with the rest of ${place}, so ` +
          "a 7 here and a 7 in another state are not the same level of hardship.",
      },
      years:
        "American Community Survey 5-year estimates for 2020–2024 (answers gathered over those five years); 2024 " +
        "block group boundaries.",
      checks:
        "When it was first built, for South Carolina, it put areas in much the same order as the socioeconomic theme of the " +
        "CDC's Social Vulnerability Index 2022, which is published for the larger census tracts (a rank correlation " +
        "of 0.85, where 1 would be the same order).",
      limits: [
        "The survey asks a sample of households, so figures for areas this small are estimates with a wide margin of " +
          "error: treat one area's rank as approximate.",
        "The figures are an average of 2020 to 2024, not a snapshot of today.",
        `The score stops at the state line: places in a neighboring state are left out when you filter by it, and ` +
          `areas in ${place} can't be compared with areas elsewhere.`,
        "It says nothing about crime, schools or home prices.",
      ],
      sources: [
        {
          name: "American Community Survey 5-Year Estimates, 2020–2024",
          publisher: "U.S. Census Bureau",
          url: "https://www.census.gov/programs-surveys/acs",
        },
        {
          name: "Cartographic Boundary Files 2024 (block groups)",
          publisher: "U.S. Census Bureau",
        },
      ],
    },
    travel: {
      roads:
        "Roads and paths come from OpenStreetMap. Where a road's speed limit is mapped, driving uses it (up to a quarter above the usual speed for that kind of road); elsewhere " +
        "it assumes a typical limit for that kind of road: 65 mph on freeways, 45 to 55 on main roads, 30 to 40 on " +
        "smaller roads and 25 on residential streets. These are free-flowing speeds, with no allowance for traffic " +
        "or parking, and US driving times have not yet been measured against another route planner. Walking is " +
        "about 3 mph and cycling about 10 mph.",
      publicTransport:
        "Timetables come from every active feed in the Mobility Database (a public catalog of transit timetables) " +
        "whose area reaches the state and the 30 miles or so around it, so commuter lines from a neighboring state " +
        "count. Where the catalog's copy of an agency's timetable is out of date, the agency's own file is read " +
        "instead, and FlixBus and Greyhound, where they run, come from their own feed. They are read for an ordinary Tuesday (not in " +
        "a holiday week), for arriving by 9:00 a.m. local time, using services that run between 7:00 and 9:00. " +
        "Where an agency's file had already ended, it is read on a Tuesday inside its own dates. Many smaller " +
        "towns publish no timetable, so they have no public transit here. Intercity buses run too rarely in the " +
        "morning to be offered on their own; where they run, they count under any public transit.",
    },
    search:
      "Street addresses come from address points published by the state or its counties and cities (most of them " +
      "gathered by OpenAddresses), the Census Bureau's address ranges and OpenStreetMap. ZIP codes are the Census " +
      "Bureau's ZIP Code Tabulation Areas, which approximate the Postal Service's ZIP codes; ZIPs used only for PO " +
      "boxes can't be found. In two counties or ZIP codes of each state the address points are held back to test the " +
      "search, so addresses there are placed from the Census ranges and OpenStreetMap instead, a little less exactly.",
  };
}
