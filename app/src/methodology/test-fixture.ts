import type { Methodology } from "./types";

/** A small but complete explainer, for the loader and the sheet. */
export const FIXTURE: Methodology = {
  measure: {
    title: "Economic hardship",
    kind: "own",
    summary: "A score of how much economic hardship each neighbourhood has.",
    why: "No current small-area index is published.",
    ingredients: [
      { name: "Income", what: "The middle household income, from the 2022 census." },
      { name: "Work", what: "The share of adults out of work." },
    ],
    combined: "Each figure is put on a common scale and averaged with equal weights.",
    leftOut: "Nothing about race, religion, age or disability goes in.",
    areas: "Census sectors, small ones merged until each holds 1,000 people.",
    ranking: { scope: "state", text: "Each sector is compared only with sectors in the same state." },
    years: "2022 census.",
    checks: "It puts areas in much the same order as the official 2010 index.",
    limits: ["It can't tell streets apart inside one sector.", "Census figures are three years old."],
    sources: [
      { name: "Censo Demográfico 2022", publisher: "IBGE", url: "https://www.ibge.gov.br/censo" },
      { name: "An old page", publisher: "Someone", url: "http://example.com/old" },
      { name: "A printed report", publisher: "Someone else" },
    ],
  },
  travel: { roads: "Roads come from OpenStreetMap.", publicTransport: "Timetables from the city's buses." },
  search: "Addresses come from the national register.",
};

