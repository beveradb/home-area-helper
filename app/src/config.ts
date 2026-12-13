import usHomes from "./data/us-home-outlines.json";

/** Where region data lives. Production: R2 behind data.homearea.info. Dev: `hah serve`. */
export const DATA_URL: string = (import.meta.env.VITE_DATA_URL as string | undefined) ?? "https://data.homearea.info";

/** The region a share link or a saved search means when it names none (all of them, before 2026-12). */
export const DEFAULT_REGION = "gb";

/**
 * What the app knows about each region beyond its data: its address on the site, and the small
 * line under its name on the "Where are you looking?" card. Names come from `regions.json`.
 * A region missing here still works; it just has no address of its own. Keep the paths in step
 * with `app/public/_redirects`.
 *
 * `home`: a coarse outline of the place the region is named for (the state itself, not the
 * margin its data reaches into), as a ring of [lon, lat]. Neighbouring regions overlap by
 * design, so "which region is this point's?" asks the outlines first (`regionAt` in
 * `data/elsewhere.ts`): Greenville is South Carolina's though North Carolina's data reaches it.
 * A region with no neighbour that is also a region needs none.
 * The US outlines are in `data/us-home-outlines.json`, by state code, made for every state at
 * once by `pipeline/scripts/make_home_outline.py --json …` (Census cartographic state boundaries;
 * within about two kilometres of the line two states share, pushed out to sea along the coast).
 * Don't edit them by hand: run the script again (its docstring has the command).
 */
export const REGIONS: Record<string, { path: string; blurb: string; home?: [number, number][] }> = {
  gb: { path: "/gb", blurb: "England, Scotland and Wales" },
  nl: { path: "/nl", blurb: "All twelve provinces" },
  // countries added 2026-12-08 (pipeline/hah/regions/country.py), alphabetical by id
  at: { path: "/at", blurb: "All nine Länder" },
  au: { path: "/au", blurb: "All states and territories" },
  be: { path: "/be", blurb: "Flanders, Wallonia and Brussels" },
  br: { path: "/br", blurb: "All 26 states and the Federal District" },
  // the whole country since 2026-12-08; /ca/on (Ontario alone, the first Canadian region) redirects here
  ca: { path: "/ca", blurb: "All ten provinces and the three territories" },
  ch: { path: "/ch", blurb: "All 26 cantons" },
  cl: { path: "/cl", blurb: "Mainland Chile and Chiloé" },
  cz: { path: "/cz", blurb: "Bohemia, Moravia and Silesia" },
  de: { path: "/de", blurb: "All sixteen Länder" },
  dk: { path: "/dk", blurb: "Jutland, the islands and Bornholm" },
  ee: { path: "/ee", blurb: "The mainland, Saaremaa and Hiiumaa" },
  es: { path: "/es", blurb: "The mainland and the Balearic Islands" },
  pt: { path: "/pt", blurb: "The mainland" },
  fi: { path: "/fi", blurb: "The mainland and Åland" },
  fr: { path: "/fr", blurb: "Mainland France and Corsica" },
  hk: { path: "/hk", blurb: "Hong Kong Island, Kowloon and the New Territories" },
  ie: { path: "/ie", blurb: "All 26 counties" },
  it: { path: "/it", blurb: "The mainland, Sicily, Sardinia and the small islands" },
  isl: { path: "/is", blurb: "The whole island" },
  lu: { path: "/lu", blurb: "All 100 communes" },
  mx: { path: "/mx", blurb: "All 31 states and Mexico City" },
  nir: { path: "/nir", blurb: "All six counties, and just over the border" },
  no: { path: "/no", blurb: "The mainland and coastal islands" },
  nz: { path: "/nz", blurb: "North, South and Stewart Islands" },
  pl: { path: "/pl", blurb: "All sixteen voivodeships" },
  se: { path: "/se", blurb: "All 21 counties" },
  sg: { path: "/sg", blurb: "The main island, Sentosa, Pulau Ubin and Pulau Tekong" },
  // Alaska and Hawaii: no outline (neither has a neighbour that is a region)
  "us-ak": { path: "/us/ak", blurb: "United States" },
  "us-hi": { path: "/us/hi", blurb: "United States" },
  // every US state the outlines file holds (the lower 48 and DC), published or not: "/us/sc"
  ...Object.fromEntries(
    Object.entries(usHomes as unknown as Record<string, [number, number][]>).map(([code, home]) => [`us-${code}`, { path: `/us/${code}`, blurb: "United States", home }]),
  ),
};

/**
 * Countries whose regions are parts of them (a US state is "us-sc"), rather than the country
 * itself (Great Britain is "gb"). On a desktop, "Where are you looking?" shows the world's
 * countries first, and pressing one of these opens a second view of its parts; the list groups
 * shows that country's regions. `part` names one of them, for "maps of 3 states"; `the`: "Where
 * in the United States?"; `whole`: what to say once every part has a map ("maps of 51 states"
 * reads wrong when one of them is DC).
 */
export const COUNTRIES: Record<string, { name: string; part: string; the?: boolean; whole?: { count: number; words: string } }> = {
  us: { name: "United States", part: "state", the: true, whole: { count: 51, words: "every state and DC" } },
};

/** "3 states", "1 state", or, once every part has a map, "every state and DC". */
export function partsOf(country: string, n: number): string {
  const c = COUNTRIES[country];
  if (c.whole && n >= c.whole.count) return c.whole.words;
  return `${n} ${c.part}${n === 1 ? "" : "s"}`;
}

/** localStorage key for the region last chosen. */
export const REGION_KEY = "homearea.region";

/**
 * In-site listings (a region's manifest names the service in `listings.url`). Development and
 * the e2e tests may point somewhere else, such as `e2e/stub-listings.mjs`.
 */
export const LISTINGS_URL: string | null = (import.meta.env.VITE_LISTINGS_URL as string | undefined) || null;

/** Cloudflare Turnstile site key for the listings service's human check. Public by design. */
export const TURNSTILE_SITE_KEY = "0x4AAAAAAGaPe-iw1hojtmwr";
