import type { Methodology } from "../types";

export const methodology: Methodology = {
  measure: {
    title: "Deprivation",
    kind: "published",
    summary:
      "The Pobal HP Deprivation Index 2022, made by Trutz Haase and Jonathan Pratschke for Pobal. " +
      "It gives every small neighbourhood in the Republic one score of affluence or disadvantage, " +
      "built from the 2022 census. Beside it, Education and Employment are census figures that homearea.info " +
      "ranks itself.",
    why:
      "It is Ireland's best-known measure of affluence and disadvantage. homearea.info uses its score as published and only ranks it into tenths. What goes into it is " +
      "the publisher's choice.",
    ingredients: [
      {
        name: "Ten census measures (the Deprivation score)",
        what:
          "Adults with only basic schooling, adults with a degree, people in professional and managerial jobs, " +
          "people in semi-skilled and unskilled jobs, men's and women's unemployment, lone-parent families, " +
          "persons per room (crowding), population change, and the share of children and older people compared " +
          "with people of working age (age dependency), all from the 2022 census.",
      },
      {
        name: "Education (shown on its own)",
        what:
          "Adults whose schooling stopped at lower secondary (around 15 or 16) or earlier, and adults without a " +
          "degree, from the Central Statistics Office's Census 2022 figures for each Small Area.",
      },
      {
        name: "Employment (shown on its own)",
        what:
          "Unemployed people, and people looking for their first job, as a share of everyone working or looking " +
          "for work, from the Census 2022 figures.",
      },
    ],
    combined:
      "Pobal's authors combine ten census measures, in three dimensions (demographic vitality, social class " +
      "composition and labour market situation), into one score with the " +
      "national average at 0: above 0 is more affluent, below is more disadvantaged. homearea.info ranks that " +
      "score. For Education and Employment, homearea.info puts each census rate on a common scale and averages " +
      "the two education rates with equal weight; an area needs at least 20 people answering for a rate to count.",
    leftOut:
      "Pobal's index includes lone parents and the share of children and older people, which describe who lives " +
      "in an area; it is used as published, so use it to understand an area, not to rule people out. The " +
      "Education and Employment figures read nothing about age, marital status, families, migration, ethnicity, " +
      "religion, the Irish language, disability or health.",
    areas:
      "The 18,919 Small Areas of the 2022 census, about 270 people each. Small Areas have no names, so each is " +
      "shown under the name of its Electoral Division; several share a name.",
    ranking: {
      scope: "region",
      text:
        "Each Small Area is ranked against every other in the Republic of Ireland. For deprivation, 1 is the most " +
        "disadvantaged tenth and 10 the most affluent. Education and Employment are ranked the same way, 10 the " +
        "most education and the least unemployment.",
    },
    years: "Census 2022, for all three.",
    limits: [
      "Northern Ireland has its own map on this site; places north of the border have no figure here and are left out when you use these filters.",
      "The census has no income question and recorded crime is only published by Garda station, so there is no income or crime filter.",
      "A few Small Areas that are mostly student halls or institutions have no Education or Employment figure.",
      "The figures are from April 2022 and areas can change.",
      "Tenths show how an area compares with the rest of the Republic, not by how much.",
    ],
    sources: [
      {
        name: "Pobal HP Deprivation Index 2022 (Small Areas)",
        publisher: "Pobal; Trutz Haase and Jonathan Pratschke",
        url: "https://www.pobal.ie/pobal-hp-deprivation-index/",
      },
      {
        name: "Census 2022 Small Area Population Statistics",
        publisher: "Central Statistics Office",
        url: "https://www.cso.ie/en/census/census2022/census2022smallareapopulationstatistics/",
      },
      {
        name: "CSO Small Areas: National Statistical Boundaries 2022",
        publisher: "Tailte Éireann",
        url: "https://data-osi.opendata.arcgis.com/datasets/9472cff586d74f2ba3c240d4344c5720",
      },
    ],
  },
  travel: {
    roads:
      "Roads and paths come from OpenStreetMap for the whole island. Walking is at 4.8 km/h and cycling at about " +
      "16 km/h, slower on unpaved paths and tracks. Driving uses each road's speed limit as mapped, or a usual " +
      "speed for its kind of road where none is mapped (120 km/h on motorways, 40 km/h on residential " +
      "streets); a rural local road mapped with Ireland's general limit counts at 60 km/h, the limit since 2025. Drives are at those speeds without traffic, and Ireland's " +
      "driving times haven't yet been checked against another service.",
    publicTransport:
      "Timetables come from the National Transport Authority's national feed: Dublin Bus, Bus Éireann, Go-Ahead " +
      "Ireland, Irish Rail with the DART, the Luas, TFI Local Link, private coach companies, and cross-border " +
      "services to Belfast and Derry. They are read for an ordinary Tuesday away from public holidays, for " +
      "journeys arriving by 9am, with up to 15 minutes' walk at each end (or a ride to the station, where you choose one). Translink's services inside Northern " +
      "Ireland aren't included. The feed lists coaches as buses, so there's no separate coach option.",
  },
  search:
    "There is no open file of full Eircodes, so an Eircode finds the middle of its routing area (\"D02 X285\" " +
    "finds D02). Street addresses are the ones mapped in OpenStreetMap, which has a house number for only about " +
    "one home in six; many rural addresses are found by their townland's name.",
};
