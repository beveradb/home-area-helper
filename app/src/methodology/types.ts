/**
 * How a region's scores and travel times are made, in plain words, for people who want to know
 * (the "How the scores are made" sheet). One module per region, or per family of regions (every
 * US state shares one, given the state's name). Written from the pipeline's own modules
 * (`pipeline/hah/zones/<cc>.py`, `pipeline/hah/regions/<cc>.py`) and `docs/DATA-SOURCES.md`:
 * every statement must be true of the data that region publishes today.
 *
 * Words: plain English in the region's spelling (American for US states), sentence case, no
 * jargon ("decile", "z-score", "LSOA") without saying what it means beside it, no marketing voice.
 * Numbers people can check (years, counts, sizes) are welcome; internal file or variable names are not.
 */

/** A source of the measure, as its publisher names it. */
export interface MethodSource {
  /** "English Indices of Deprivation 2019", "Censo Demográfico 2022" */
  name: string;
  /** "Ministry of Housing, Communities and Local Government", "IBGE (Brazil's statistics office)" */
  publisher: string;
  /** the publisher's page for it (https only), where there is a stable one */
  url?: string;
}

/** One thing that goes into the score. */
export interface Ingredient {
  /** short name: "Income", "Literacy", "Basic services" */
  name: string;
  /** one or two sentences: what is counted, of whom, and from where ("The average monthly income of
   * the person in charge of each household, from the 2022 census.") */
  what: string;
}

/** How a region's areas are compared: across the whole region, or within each part of it. */
export type RankingScope = "region" | "nation" | "state" | "province";

export interface Methodology {
  /** the neighbourhood score (deprivation, hardship, "type of home"…) */
  measure: {
    /** what the app calls it, as in the region's criteria ("Overall deprivation", "Economic hardship") */
    title: string;
    /** "published": an official index used as its publisher made it (maybe several, one per nation).
     * "own": homearea.info's own index, built from official figures because no current one is published. */
    kind: "published" | "own";
    /** two or three sentences: what the score is and who made it */
    summary: string;
    /** why this one: for "published", that it is the official measure (and anything adapted); for "own",
     * what was looked for and why it couldn't be used (too old, too coarse, none) */
    why: string;
    /** what goes in, in the order of importance; for a published index, its domains */
    ingredients: Ingredient[];
    /** how the ingredients become one score (for "own": put on one scale, averaged with equal weights…;
     * for "published": in a sentence, as the publisher does it) */
    combined: string;
    /** what is deliberately left out (protected characteristics: race, ethnicity, migration, religion,
     * age, disability, family status, language), or what a published index includes that we flag */
    leftOut: string;
    /** what an "area" is here and roughly how many people live in one ("census sectors, small ones merged
     * with neighbours until each holds at least 1,000 people") */
    areas: string;
    /** how areas are ranked into the 1 to 10 scale, and against whom */
    ranking: { scope: RankingScope; text: string };
    /** the years the figures describe ("2022 census; income tax 2023") */
    years: string;
    /** for "own": how it was checked against published figures, with the result in words a person can
     * follow ("Where both exist, it puts communes in much the same order as Chile's 2017 official index"),
     * optionally the number; omit when nothing was checked */
    checks?: string;
    /** honest limits, one sentence each (what it can't tell apart, what's missing, how old) */
    limits: string[];
    sources: MethodSource[];
  };
  /** travel times */
  travel: {
    /** roads and paths: OpenStreetMap, the speeds assumed, anything region-specific (rush hour tuning…) */
    roads: string;
    /** public transport: whose timetables, which day they're read for, what's missing or estimated */
    publicTransport: string;
  };
  /** anything region-specific about addresses and place search worth knowing (optional) */
  search?: string;
}
