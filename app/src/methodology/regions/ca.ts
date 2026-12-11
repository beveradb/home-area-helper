import type { Methodology } from "../types";

export const methodology: Methodology = {
  measure: {
    title: "Situational vulnerability",
    kind: "published",
    summary:
      "Statistics Canada's Canadian Index of Multiple Deprivation 2021 (CIMD) scores every neighbourhood on four " +
      "separate dimensions: situational vulnerability, economic dependency, residential instability and " +
      "ethno-cultural composition. Each is its own filter here, situational vulnerability first. Beside them are " +
      "three plain figures from the 2021 Census that homearea.info ranks itself: household income, education and " +
      "unemployment.",
    why:
      "The CIMD is the official small-area index, so it is used as Statistics Canada made it. It has no overall " +
      "score, and homearea.info doesn't make one. Statistics Canada computed it once for the whole country and again " +
      "for each part: Quebec, Ontario and British Columbia each have their own version, the four Atlantic provinces " +
      "share one and the three Prairie provinces share another. Each province's areas use the version for their part " +
      "of the country.",
    ingredients: [
      {
        name: "Situational vulnerability",
        what:
          "Adults aged 25 to 64 without a high school diploma, homes needing major repairs, single-parent families, " +
          "Indigenous identity and home values.",
      },
      {
        name: "Economic dependency",
        what:
          "How much income comes from government transfers, how many people are in work or the labour force, and " +
          "how many are aged 65 and over or are children and older people for each adult of working age.",
      },
      {
        name: "Residential instability",
        what:
          "Apartments, rented homes, people who moved in the last five years, people living alone, people not " +
          "married or living common-law, and lower household incomes.",
      },
      {
        name: "Ethno-cultural composition",
        what:
          "Recent immigrants, people born outside Canada, visible minorities, people who speak neither English nor " +
          "French, and people per room. It measures immigration and language more than hardship: in Ontario it is " +
          "not lower where incomes are lower.",
      },
      {
        name: "Household income (beside the index)",
        what: "The median after-tax income of households in 2020, from the 2021 Census.",
      },
      {
        name: "Education (beside the index)",
        what:
          "How many people aged 25 to 64 have no certificate, diploma or degree, and how many have one from college, " +
          "a trade or university, from the 2021 Census, weighted equally.",
      },
      {
        name: "Employment (beside the index)",
        what: "The share of people working or looking for work who had no job in May 2021, from the 2021 Census.",
      },
    ],
    combined:
      "Statistics Canada makes each dimension's score with principal component analysis, a statistical method that " +
      "finds the pattern a group of measures share and weights each measure by how strongly it follows that pattern. " +
      "The ingredients above are those of the national version; each part's version keeps a slightly different set " +
      "(Quebec's situational vulnerability, for instance, adds young people not in school and leaves out home values). The four dimensions are kept apart, as published.",
    leftOut:
      "Each CIMD dimension includes protected characteristics: Indigenous identity and single-parent families " +
      "(situational vulnerability), age (economic dependency), living alone and marital status (residential " +
      "instability), and immigration, birthplace, visible minorities and language (ethno-cultural composition; in " +
      "Ontario's and British Columbia's versions, religion too). They " +
      "can't be separated from the published scores, so the app shows a short caution beside each dimension while you " +
      "use it. The three Census figures homearea.info adds use nothing about age, family, marital status, Indigenous " +
      "identity, visible minorities, immigration, language, religion or disability.",
    areas:
      "The 2021 Census's dissemination areas, drawn to hold 400 to 700 people on average. Areas with fewer than 40 people " +
      "or withheld figures have no CIMD score; the Census figures are used only for areas with at least 100 people.",
    ranking: {
      scope: "province",
      text:
        "Each score is ranked among the dissemination areas of the same province and split into ten equal groups: 10 " +
        "is the least deprived tenth (or the highest incomes, most qualifications or least unemployment), 1 the other " +
        "end. A 7 in Alberta and a 7 in Ontario are not the same level.",
    },
    years: "2021 Census (incomes for 2020; work in May 2021); the CIMD 2021 was published in 2023.",
    limits: [
      "Yukon, the Northwest Territories and Nunavut have no index.",
      "Incomes are for 2020, when pandemic benefits lifted the lowest incomes, and the work figures are for May 2021.",
      "Census counts are randomly rounded to the nearest 5, and education and work come from the long-form census, " +
        "a one-in-four sample: one small area's rank is approximate.",
      "The figures are from 2021; the 2026 Census's figures for small areas are not out yet.",
      "There are no national small-area figures for crime or health: police forces report crime for their own areas.",
    ],
    sources: [
      {
        name: "The Canadian Index of Multiple Deprivation, 2021 (catalogue no. 45-20-0001)",
        publisher: "Statistics Canada",
        url: "https://www150.statcan.gc.ca/n1/en/catalogue/45200001",
      },
      {
        name: "Census Profile, 2021 Census of Population",
        publisher: "Statistics Canada",
        url: "https://www12.statcan.gc.ca/census-recensement/2021/dp-pd/prof/index.cfm",
      },
    ],
  },
  travel: {
    roads:
      "Roads and paths come from OpenStreetMap. Where a road's speed limit is mapped, driving uses it (up to a quarter above " +
      "the usual speed for that kind of road); elsewhere it assumes a typical limit for that kind of road: 100 km/h on motorways, 55 to 90 on main roads, 50 " +
      "in town and 40 on residential streets. These are free-flowing speeds, with no allowance for traffic or " +
      "parking, and Canadian driving times have not been measured against another route planner. Walking is about " +
      "4.8 km/h and cycling about 16 km/h. Roads stop at the border with the United States.",
    publicTransport:
      "There is no national timetable. Every active Canadian feed in the Mobility Database (a public catalogue of " +
      "transit timetables) is read: city and regional buses, subways, light rail, commuter rail and VIA Rail, with " +
      "FlixBus and other intercity coaches. Each feed is read on its own local clock, for arriving by 9:00 on an " +
      "ordinary Tuesday, using services that run between 7:00 and 9:00. Towns whose transit agency publishes no " +
      "open timetable have no public transport here, and US transit agencies across the border are not included.",
  },
  search:
    "Addresses come from Statistics Canada's National Address Register (June 2026) for the ten provinces; the " +
    "territories' addresses come from OpenStreetMap only. Each postal code is placed at the middle of its addresses; " +
    "codes with no address in the register (offices and other large mail receivers) come from GeoNames. The register's " +
    "addresses in Peterborough and Chatsworth (Ontario), Sherbrooke (Quebec) and Kamloops (British Columbia) are held " +
    "back to test the search, so addresses there come from OpenStreetMap and may be less exact.",
};
