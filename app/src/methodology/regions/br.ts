import type { Methodology } from "../types";

export const methodology: Methodology = {
  measure: {
    title: "Economic hardship",
    kind: "own",
    summary:
      "A score of each neighbourhood made by homearea.info from three things in the 2022 census of IBGE, Brazil's " +
      "statistics office: the income of the heads of household, how many adults can't read and write, and how many " +
      "homes lack basic services. It is not an official index. Each of the three is also a filter of its own.",
    why:
      "No current small-area index is published for Brazil. IPEA's Social Vulnerability Index (IVS), Atlas Brasil's " +
      "Municipal Human Development Index (IDHM) and CIDACS's Brazilian Deprivation Index (IBP) are all built on the " +
      "2010 census. So homearea.info builds its own from the 2022 census.",
    ingredients: [
      {
        name: "Income",
        what:
          "The average monthly income of the heads of household who have an income. Lower income counts as more " +
          "hardship, on a scale where each doubling of income counts the same.",
      },
      {
        name: "Literacy",
        what: "The share of people aged 15 or over who can't read and write.",
      },
      {
        name: "Basic services",
        what:
          "The shares of homes without mains water, without a sewer (or a septic tank joined to one), without rubbish " +
          "collection and without a bathroom of their own, averaged together.",
      },
    ],
    combined:
      "Each part is put on one scale (how far an area is above or below the average across Brazil) and the three are " +
      "averaged with equal weights. An area needs at least two of the three to get a score.",
    leftOut:
      "None of the ingredients is a protected characteristic. The census tables on colour or race, indigenous and " +
      "quilombola peoples, family make-up and age are not read at all. One thing to know: older people are less " +
      "often literate, so the literacy part leans a little against places where many older people live.",
    areas:
      "IBGE's 2022 census sectors, which hold a median of about 400 people. Smaller ones are merged with their " +
      "neighbours until each group holds at least 1,000 people: only within one municipality, never across the edge " +
      "of a favela, and never mixing town and countryside, because that edge is what the score is for. That makes " +
      "146,104 areas. Sectors where nobody lives (parks, industry) and areas whose figures IBGE withholds are left " +
      "unshaded.",
    ranking: {
      scope: "state",
      text:
        "Each area is ranked among the areas of its own state (or the Federal District) and split into ten equal " +
        "groups: 1 is the tenth with the most hardship, 10 the least. Ranked across the whole country, nearly all of " +
        "central São Paulo fell in the top tenth and the filter couldn't tell its districts apart. So a 7 in Bahia " +
        "and a 7 in São Paulo are not the same level of hardship.",
    },
    years: "Censo Demográfico 2022.",
    limits: [
      "Income is the average for heads of household who have an income; households whose head has none are not in " +
        "that figure.",
      "Areas can't be compared across state borders: each state is ranked on its own.",
      "It says nothing about crime or safety.",
    ],
    sources: [
      {
        name: "Censo Demográfico 2022, Agregados por Setores Censitários",
        publisher: "IBGE (Instituto Brasileiro de Geografia e Estatística, Brazil's statistics office)",
        url: "https://www.ibge.gov.br/estatisticas/sociais/trabalho/22827-censo-demografico-2022.html",
      },
    ],
  },
  travel: {
    roads:
      "Roads and paths come from OpenStreetMap. Where a road's speed limit is mapped, driving uses it (up to a quarter above " +
      "the usual speed for that kind of road); elsewhere it assumes a typical limit for that kind of road, from Brazil's traffic code: 110 km/h on dual carriageways " +
      "outside towns, 100 on other highways, 40 to 70 on other main roads and 30 on local streets. These are free-flowing " +
      "speeds, with no allowance for traffic or parking, so in heavy traffic, as in São Paulo and Rio, driving takes longer than shown. Driving times " +
      "here have not been measured against another route planner. Walking is about 4.8 km/h and cycling about 16 km/h.",
    publicTransport:
      "There is no national timetable. Every open timetable found is read: São Paulo's buses with the Metrô and CPTM " +
      "trains (SPTrans), São Paulo state's metropolitan buses (EMTU, through ARTESP), Rio de Janeiro's buses and BRT, " +
      "Belo Horizonte, Curitiba, Greater Recife, Porto Alegre, Fortaleza and Ceará's intercity buses. São Paulo's and " +
      "Rio's give how often each route runs rather than exact departures. Fortaleza's buses come from the 2022–23 " +
      "timetable, and Porto Alegre's and Ceará's intercity buses from 2025 files, each read inside its own dates. Times are for arriving by 9:00 on " +
      "Tuesday 15 December 2026, using services that run between 7:00 and 9:00, each on its own local clock. There is " +
      "no open timetable for Brasília, Salvador, Campinas' city buses, Goiânia, Manaus or Belém, nor for Rio's metro, " +
      "trains or light rail.",
  },
  search:
    "Addresses come from IBGE's national address list of the 2022 census (CNEFE): every door the census visited, with " +
    "its CEP. Each CEP is placed at the middle of its addresses, and its first five digits find the wider area. In " +
    "Brasília, CNEFE gives most superquadra addresses no number. IBGE's addresses in Cruz Alta and Mucuri are held back " +
    "to test the search, so addresses there come from OpenStreetMap and may be less exact.",
};
