import type { Methodology } from "../types";

export const methodology: Methodology = {
  measure: {
    title: "Economic hardship",
    kind: "own",
    summary:
      "A score of each urban census zone made by homearea.info from three figures in the 2024 census of INE, Chile's " +
      "statistics institute: how long adults spent at school, how many workers are managers, professionals or " +
      "technicians, and unemployment. It is not an official index. Housing is a separate filter beside it.",
    why:
      "Chile's published small-area index, the Observatorio de Ciudades UC's ISMT (Índice Socio Material " +
      "Territorial), is built on the 2017 census and 2017's zones, which don't match the 2024 census map, and no " +
      "2024 edition had been published by December 2026. The Ministry of Social Development's Índice de Prioridad " +
      "Social covers whole communes, and only in the Santiago region. So homearea.info builds its own from the 2024 " +
      "census.",
    ingredients: [
      {
        name: "Schooling",
        what: "The average years of schooling of people aged 18 and over.",
      },
      {
        name: "Skilled work",
        what:
          "The share of workers who are managers, professionals or technicians. The census doesn't ask about income, " +
          "and this is the usual stand-in for it in Chilean indices.",
      },
      {
        name: "Unemployment",
        what: "The share of people working or looking for work who have no job.",
      },
    ],
    combined:
      "Each figure is put on one scale (how far a zone is above or below the average of Chile's urban zones), turned " +
      "so that higher is better off, and the three are averaged with equal weights.",
    leftOut:
      "Nothing about indigenous peoples, migrants or nationality, religion, disability, age, sex, marital status or " +
      "household make-up goes into it. The housing filter (overcrowded homes, homes beyond repair, and households " +
      "living in someone else's home for want of their own) stands beside the score, not in it.",
    areas:
      "INE's urban census zones (zonas censales) of 2024, a few thousand people each: 4,835 zones are ranked. Zones " +
      "of under 100 people are not ranked. Zones are numbered, so each is named after the nearest neighbourhood " +
      "mapped in OpenStreetMap and its commune.",
    ranking: {
      scope: "region",
      text:
        "Every urban zone is compared with every other in Chile and split into ten equal groups: 1 is the tenth with " +
        "the most hardship, 10 the tenth with the least.",
    },
    years: "Censo de Población y Vivienda 2024 (figures by zone published in December 2025).",
    checks:
      "Averaged over each commune, it puts communes in much the same order as the ISMT built on the 2017 census (a " +
      "rank correlation of 0.72 over 316 communes, where 1 would be the same order).",
    limits: [
      "Towns and cities only: rural Chile is counted in localities of about a hundred people, too small for this, " +
        "and is left unshaded. The urban zones hold 16 million of the 18.5 million people the census counted.",
      "There is no income figure in it: the census doesn't ask about income, so schooling and kinds of work stand in.",
      "It says nothing about crime or safety.",
    ],
    sources: [
      {
        name: "Censo de Población y Vivienda 2024",
        publisher: "INE (Instituto Nacional de Estadísticas, Chile's statistics institute)",
        url: "https://www.ine.gob.cl",
      },
    ],
  },
  travel: {
    roads:
      "Roads and paths come from OpenStreetMap. Where a road's speed limit is mapped, driving uses it (up to a quarter above " +
      "the usual speed for that kind of road); elsewhere it assumes a typical limit for that kind of road: 120 km/h on autopistas, 100 on other highways, 60 to 70 on city " +
      "avenues, 50 in town and 40 on residential streets. These are free-flowing speeds, with no allowance for " +
      "traffic or parking, so in heavy traffic, as in Santiago, driving takes longer than shown. Driving times here have not been measured against " +
      "another route planner. Walking is about 4.8 km/h and cycling about 16 km/h.",
    publicTransport:
      "Santiago's timetable comes from its transport authority (DTPM): Red buses, the Metro, EFE's Tren Nos and the " +
      "trains to Rancagua, and the airport bus. City buses in 19 other towns and cities, among them Valparaíso, Concepción, " +
      "Temuco, Antofagasta, Iquique and Puerto Montt, come from the Ministry of Transport's regional public transport " +
      "office; most of their files ended on 31 December 2025, so each is read on the same weekday inside its own dates. FlixBus's " +
      "coaches are included. Times are for arriving by 9:00 on Tuesday 15 December 2026, using services that run " +
      "between 7:00 and 9:00. Rancagua, Talca, La Serena–Coquimbo and Arica have no city bus timetable, and no " +
      "regional train has one.",
  },
  search:
    "Addresses come from INE's census address list (through OpenAddresses), written the Chilean way: the number " +
    "after the street, then the commune. Street names take the spelling OpenStreetMap uses nearby. Chile's postcodes " +
    "are hardly ever written, so there is no postcode search. INE's addresses in Vitacura and Ñuñoa are held back to " +
    "test the search, so addresses there come from OpenStreetMap and may be less exact.",
};
