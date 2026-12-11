import type { Methodology } from "../types";

export const methodology: Methodology = {
  measure: {
    title: "Overall deprivation",
    kind: "published",
    summary:
      "The New Zealand Index of Multiple Deprivation 2023 (IMD23), made by the Health Geography and Deprivation group " +
      "at the University of Auckland. It ranks every neighbourhood on seven kinds of deprivation and on all of them " +
      "together. The overall index and each of the seven are filters here, used as the university publishes them.",
    why:
      "IMD23 is New Zealand's current small-area deprivation index with separate domains, so it is used as published. " +
      "The better-known NZDep2023 from the University of Otago has smaller areas, but one of its nine ingredients is " +
      "people in sole-parent families, and only its combined figure is published, so that ingredient can't be taken out.",
    ingredients: [
      {
        name: "Employment",
        what: "How many people aged 15 to 64 receive Jobseeker Support, the benefit for people who want work and can't get it.",
      },
      {
        name: "Income",
        what: "How much the state pays out in income-tested benefits for each 1,000 people living there.",
      },
      {
        name: "Health",
        what:
          "Deaths, emergency and acute hospital admissions and cancers that are more common in poorer areas, " +
          "compared with what the ages of the people living there would lead you to expect.",
      },
      {
        name: "Education",
        what:
          "School leavers who left before 17, without NCEA level 2 or University Entrance, or who did not go on to " +
          "tertiary study; young people not in work, education or training; and working-age adults without " +
          "qualifications.",
      },
      {
        name: "Housing",
        what: "Overcrowded, damp or mouldy homes, homes lacking basic amenities, and how many people rent.",
      },
      {
        name: "Crime",
        what:
          "How many crimes recorded by the police took place there for each 1,000 people, such as theft, robbery, " +
          "assault and burglary.",
      },
      {
        name: "Access to services",
        what:
          "How far it is to the nearest GPs, supermarkets, petrol stations, primary schools and early childhood " +
          "centres. Rural " +
          "areas rank lowest: it measures distance, not hardship.",
      },
    ],
    combined:
      "The university combines the seven domains into one index with set weights, the same as in its 2013 and 2018 " +
      "editions: employment and income count 28% each, health and education 14% each, housing 9%, crime 5% and access " +
      "2%. It publishes ranks and tenths, not scores. homearea.info uses its tenths as they are, turned round so that " +
      "10 is the least deprived.",
    leftOut:
      "No domain measures race, ethnicity, immigration, religion, age, disability, family make-up or language.",
    areas:
      "Statistical Area 2 (SA2) areas from 2023, those under 400 people merged with a neighbour, about 2,000 " +
      "people each on average: 2,285 areas. Lakes and uninhabited " +
      "islands have no figure, and the Chatham Islands are outside the map.",
    ranking: {
      scope: "region",
      text:
        "Every area is compared with the rest of New Zealand: 1 is the most deprived tenth, 10 the least, as the " +
        "university ranks them (its own scale runs the other way round). Each domain is ranked the same way.",
    },
    years: "The 2023 edition (IMD23): mostly figures for March 2023 and the 2023 Census, on 2023's areas; published in 2025.",
    limits: [
      "An SA2 is the size of a suburb, so one value covers streets that can differ a lot.",
      "It was made in Stats NZ's Integrated Data Infrastructure, and Stats NZ notes the results are not official " +
        "statistics.",
      "Access to services is about remoteness: a well-off rural area can rank low on it.",
    ],
    sources: [
      {
        name: "New Zealand Index of Multiple Deprivation 2023 (IMD23)",
        publisher: "University of Auckland, Health Geography and Deprivation group",
        url: "https://hgd.auckland.ac.nz/data/",
      },
      {
        name: "Statistical Area 2 2023 boundaries",
        publisher: "Stats NZ",
        url: "https://www.stats.govt.nz",
      },
    ],
  },
  travel: {
    roads:
      "Roads and paths come from OpenStreetMap. Where a road's speed limit is mapped, driving uses it (up to a quarter above " +
      "the usual speed for that kind of road); elsewhere it assumes a typical limit for that kind of road: 100 km/h on motorways and the main highways, 60 to 85 on other " +
      "through roads and 45 on residential streets. These are free-flowing speeds, with no allowance for " +
      "traffic or parking, and driving times here have not been measured against another route planner. Walking is " +
      "about 4.8 km/h and cycling about 16 km/h.",
    publicTransport:
      "There is no national timetable. Nine regional councils' timetables are read from their own sites (Auckland, " +
      "Wellington's Metlink, Waikato, Otago, Bay of Plenty, Hawke's Bay, Northland, Nelson and Taranaki), and " +
      "Christchurch's, Manawatū-Whanganui's and one coach service from the Mobility Database (a public catalogue of " +
      "transit timetables). They are read for arriving by 9:00 on an ordinary Tuesday, using services that run " +
      "between 7:00 and 9:00. Suburban trains in Auckland and Wellington and the Te Huia train are included. " +
      "InterCity coaches, KiwiRail's long-distance trains and the Cook Strait ferries publish no timetable feed, and " +
      "none was found for Invercargill, Gisborne, Timaru, Marlborough or the West Coast.",
  },
  search:
    "There is no separate address register here yet: addresses come from OpenStreetMap, which holds about 96% of " +
    "LINZ's official addresses. Postcodes come from GeoNames, one point for each code.",
};
