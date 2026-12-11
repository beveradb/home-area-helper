import type { Methodology } from "../types";

export const methodology: Methodology = {
  measure: {
    title: "Deprivation",
    kind: "published",
    summary:
      "France's neighbourhoods are compared on the French European Deprivation Index (F-EDI 2021), made by " +
      "researchers at Inserm in Caen (the MapInMed and Anticipe teams) and published by Santé publique France. It " +
      "gives each neighbourhood one score from ten census measures. Beside it, three plain figures from Insee, the " +
      "national statistics office, can be used on their own: income, education and unemployment.",
    why:
      "F-EDI is the published deprivation index for small areas across France, and homearea.info uses it as its " +
      "publishers made it. The only other index, FDep20, is published for whole communes only. The publishers sort " +
      "neighbourhoods into fifths; homearea.info ranks the same score into tenths.",
    ingredients: [
      { name: "No car", what: "Households without a car." },
      { name: "Overcrowding", what: "Households with more than one person per room." },
      { name: "Not owning", what: "Households that don't own their home." },
      { name: "Unemployment", what: "People out of work and looking for it." },
      { name: "Kind of job", what: "Workers in manual and lower-grade jobs rather than managerial or intermediate ones." },
      { name: "Education", what: "People without a higher-education qualification." },
      { name: "Large households", what: "Households of more than six people." },
      { name: "Single parents", what: "Single-parent households." },
      { name: "Nationality", what: "People of foreign nationality." },
      { name: "Marital status", what: "People who are not married." },
    ],
    combined:
      "The publishers weight the ten census measures into one score for each neighbourhood, using a European " +
      "survey of living conditions (EU-SILC) to set how much each counts; a higher score means more deprived. homearea.info turns it round so that 10 is the least deprived and ranks it into tenths; nothing in " +
      "the score itself is changed.",
    leftOut:
      "F-EDI counts four things that describe who people are rather than their circumstances: large households, " +
      "single parents, foreign nationality and unmarried people. They can't be taken out of a published score, so " +
      "while the filter is on, a note says so: use it to understand an area, not to rule people out. The separate " +
      "income, education and unemployment figures read nothing about age, sex, household type, nationality or origin.",
    areas:
      "Insee's IRIS: towns of 10,000 people or more, and most of 5,000 to 10,000, are cut into districts of about " +
      "2,000 people each; every other commune is one area. There are 48,569 in mainland France and Corsica, on the " +
      "outlines of 1 January 2024. The overseas departments are not covered.",
    ranking: {
      scope: "region",
      text:
        "Each neighbourhood is compared with every other in mainland France and Corsica and placed in a tenth, with " +
        "roughly the same number in each: 1 is the most deprived tenth, 10 the least. The income, education and " +
        "unemployment figures are ranked the same way, each on its own.",
    },
    years:
      "F-EDI 2021 (on 2023's outlines); incomes of 2021 from Insee's Filosofi; education and unemployment from the " +
      "2022 census; neighbourhood outlines of 2024.",
    checks:
      "Wealthy and poor places fall where you would expect: averaged over their neighbourhoods, Neuilly-sur-Seine " +
      "comes out at 8.4 and Versailles 7.8, while La Courneuve is 1.1 and Roubaix 1.4. F-EDI puts neighbourhoods in " +
      "much the same order as unemployment (a rank correlation of 0.76, where 1 would be the same order) and less so as income (0.64). The income figure, built from small squares, puts neighbourhoods " +
      "in almost the same order as Insee's own published medians where those exist (a rank correlation of 0.975).",
    limits: [
      "Because F-EDI counts having no car and renting as deprivation, central Paris and other city centres score " +
        "lower on deprivation than on income: the income filter is there for that.",
      "Outside towns a whole commune is one area, so differences between its villages don't show.",
      "Fifteen neighbourhoods whose code changed when communes merged in 2024 have Insee's figures but no F-EDI score.",
      "Insee's census counts in larger communes are estimates from a sample, so a figure worked out over fewer " +
        "than 30 people or households is left blank rather than shown.",
      "Income is the average income after taxes and benefits, adjusted for household size, built up from Insee's " +
        "200 metre squares; very small squares carry values Insee has estimated from their neighbours.",
      "The scores cover France only: places over the border have none.",
    ],
    sources: [
      {
        name: "French European Deprivation Index (F-EDI) 2021 par IRIS",
        publisher: "MapInMed and Anticipe (Inserm U1086, Caen), published by Santé publique France",
        url: "https://odisse.santepubliquefrance.fr/explore/dataset/french-european-deprivation-index-f-edi-2021-par-iris/",
      },
      {
        name: "Filosofi 2021, données carroyées à 200 m (incomes on a 200 metre grid)",
        publisher: "Insee (France's statistics office)",
        url: "https://www.insee.fr/fr/statistiques/8735162",
      },
      {
        name: "Recensement de la population 2022: activité des résidents (census 2022, employment by IRIS)",
        publisher: "Insee (France's statistics office)",
        url: "https://www.insee.fr/fr/statistiques/8647006",
      },
      {
        name: "Recensement de la population 2022: diplômes et formation (census 2022, education by IRIS)",
        publisher: "Insee (France's statistics office)",
        url: "https://www.insee.fr/fr/statistiques/8647010",
      },
      {
        name: "Contours… IRIS, édition 2024",
        publisher: "IGN and Insee",
        url: "https://geoservices.ign.fr/contoursiris",
      },
    ],
  },
  travel: {
    roads:
      "Roads and paths come from OpenStreetMap. Where a road has a speed limit recorded, driving uses it; where it " +
      "doesn't, a typical speed for that kind of road under France's general limits is assumed: 130 km/h on " +
      "motorways, 110 on dual carriageways, 80 on open roads, 50 in built-up areas and 30 on residential streets. The " +
      "lower limits in rain aren't used. These are free-flowing speeds with no allowance for traffic, and they haven't " +
      "yet been checked against real journey times.",
    publicTransport:
      "France has no single national timetable, so homearea.info reads the national catalogue of public transport " +
      "data (transport.data.gouv.fr) and takes every current timetable from it: SNCF's national file (TGV, " +
      "Intercités and TER), Île-de-France Mobilités, the regions' combined files and the other networks' own, with " +
      "FlixBus and BlaBlaCar Bus as coaches. Journeys are worked out for an ordinary Tuesday away from holidays, " +
      "8 December 2026, arriving by 9 in the morning.",
  },
  search:
    "Addresses come from the Base Adresse Nationale, the national register built from the communes' own address " +
    "files. Each five-digit postcode is placed at the middle of its addresses.",
};
