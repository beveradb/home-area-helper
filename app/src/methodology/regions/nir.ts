import type { Methodology } from "../types";

export const methodology: Methodology = {
  measure: {
    title: "Overall deprivation",
    kind: "published",
    summary:
      "The Northern Ireland Multiple Deprivation Measure 2017, made by NISRA (the Northern Ireland Statistics and " +
      "Research Agency). It scores every small neighbourhood on seven kinds of hardship and combines them into " +
      "one overall measure. homearea.info uses it as published.",
    why:
      "It is Northern Ireland's official deprivation measure and the latest one there is. Nothing is added or " +
      "taken out. NISRA publishes only ranks for each neighbourhood, so homearea.info cuts the ranks into tenths.",
    ingredients: [
      {
        name: "Income",
        what: "How many people live in households with less than 60% of Northern Ireland's middle income.",
      },
      {
        name: "Employment",
        what:
          "How many people of working age are not in paid work or are on out-of-work benefits, including people " +
          "out of work because of illness or disability.",
      },
      {
        name: "Health",
        what:
          "Early deaths, illness, long-term health problems and disability, and mental health among the people " +
          "living there (NISRA's Health Deprivation and Disability domain).",
      },
      {
        name: "Education & skills",
        what:
          "School results and attendance, pupils with special educational needs, young people not in education, " +
          "work or training, and adults with few or no qualifications.",
      },
      {
        name: "Access to services",
        what:
          "How long it takes to reach everyday services such as a GP, a shop and a school, by car and by public " +
          "transport, and how good the broadband is.",
      },
      {
        name: "Living environment",
        what:
          "The condition of homes (disrepair, heating and insulation, overcrowding, disabled people in homes " +
          "without adaptations) and of the surroundings (road defects, road collisions, flood risk).",
      },
      {
        name: "Crime",
        what:
          "Recorded violence, burglary, theft, vehicle crime and criminal damage, with deliberate fires and " +
          "anti-social behaviour, for the number of people living there (NISRA's Crime and Disorder domain).",
      },
    ],
    combined:
      "NISRA scores each domain, then weights the seven together into one overall measure: income and " +
      "employment 25% each, health and education 15% each, access to services 10%, living environment and " +
      "crime 5% each. Every domain is also ranked on its own, so each can be used as a filter.",
    leftOut:
      "Nothing is removed: this is the official measure as published. Some of its measures count disability " +
      "(health, employment and living environment, and so the overall measure) and special educational needs " +
      "(education). Use those scores to understand an area, not to rule people out.",
    areas:
      "Northern Ireland's 4,537 Small Areas from the 2011 census, about 400 people each. Small Areas have no " +
      "names, so each is shown under the name of the larger area it belongs to; several share a name.",
    ranking: {
      scope: "region",
      text:
        "Each neighbourhood is ranked against every other neighbourhood in Northern Ireland, from 1 (the most " +
        "deprived tenth, ranks 1 to 453) to 10 (the least deprived tenth). Great Britain's nations rank their own " +
        "areas the same way, but separately, so a 7 here and a 7 in England or Scotland aren't the same level.",
    },
    years: "Published in 2017, mostly from figures for 2015 and 2016, on 2011 census areas.",
    limits: [
      "The measure is from 2017 and its figures mostly from 2015 and 2016; NISRA hasn't published a newer one.",
      "It stops at the border: the parts of Donegal, Leitrim, Cavan, Monaghan and Louth on the map have no figure.",
      "Tenths show how an area compares with the rest of Northern Ireland, not by how much.",
      "The least deprived tenth has the fewest people in hardship; it isn't necessarily the wealthiest.",
    ],
    sources: [
      {
        name: "Northern Ireland Multiple Deprivation Measure 2017",
        publisher: "NISRA (Northern Ireland Statistics and Research Agency)",
        url: "https://www.nisra.gov.uk/statistics/deprivation/northern-ireland-multiple-deprivation-measure-2017-nimdm2017",
      },
      {
        name: "Small Area boundaries (2011 census)",
        publisher: "NISRA",
        url: "https://www.nisra.gov.uk/support/geography/northern-ireland-small-areas",
      },
    ],
  },
  travel: {
    roads:
      "Roads and paths come from OpenStreetMap, including the counties just over the border. Walking is at 3 mph " +
      "(4.8 km/h) and cycling at about 10 mph (16 km/h), slower on unpaved paths and tracks. Driving uses each " +
      "road's speed limit as mapped, or a usual speed for its kind of road where none is mapped (70 mph on " +
      "motorways). Drives are at those speeds without traffic: the town-traffic allowance tuned for Great Britain " +
      "isn't applied here, and Northern Ireland's driving times haven't been checked against another service.",
    publicTransport:
      "Not yet. Translink publishes its timetables in a format the site can't read yet, and the Republic's national " +
      "timetable reaches only the border counties' own buses, so public transport isn't offered here.",
  },
  search:
    "BT postcodes come from GeoNames, one point for each of about 49,000 postcodes. There is no open address " +
    "register for Northern Ireland, so street addresses are the ones mapped in OpenStreetMap. Places are shown " +
    "with their council district (\"Lisburn and Castlereagh\"), not their county.",
};
