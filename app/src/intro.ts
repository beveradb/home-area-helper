/**
 * What a first-time visitor is told the site is, who it's for and what's coming (Andrew,
 * 2026-12-06: "it's not obvious what purpose the site serves, who it serves, why people might
 * want to try using it"). One place for the words, so the first screen and "How this works"
 * stay in step, and a feature that ships moves out of COMING_SOON in one edit.
 *
 * These words are read before a region is chosen, so they avoid anything spelt differently in
 * Britain and America ("neighbourhood", "colour"): "area" and "part of town" do the work.
 */

/** Who it's for, as the question they'd answer yes to; then the idea. */
export const PITCH = {
  who: "Looking for a place to rent or buy?",
  idea: "Find the right area first.",
  how: "Tell us where you need to get to and what you want nearby, and leave out the rough parts of town. The map shows every area that fits, then the homes for rent or sale in each one.",
  terms: "Free. No sign-up. Your search stays in your browser.",
};

/** The journey in three steps, in order: the order is the information. */
export const HOW_IT_WORKS: { title: string; detail: string }[] = [
  {
    title: "Say what matters to you",
    detail: "How long a trip to work, a school or a station, on foot, by bike or by car. How walkable it should be. Which parts of town to leave out. Skip anything you don’t mind about.",
  },
  {
    title: "See every area that fits",
    detail: "Drawn and named on the map in seconds. Tap anywhere else to see why it missed out.",
  },
  {
    title: "Find homes there",
    detail: "Homes for rent or sale inside each area, on our map or on the main property sites.",
  },
];

/**
 * Planned, not built (Andrew, 2026-12-06: "include everything on the roadmap as we'll be
 * shipping fast"). Always shown under the words "Coming soon", never as something that works
 * today. Delete a line here when it ships, and say it in HOW_IT_WORKS instead.
 */
export const COMING_SOON: string[] = [
  "bus, train and tram journeys",
  "email alerts when a home that fits is listed",
  "a profile that keeps your searches",
  "more countries and US states, with Germany, France, Italy, Spain, Sweden and Norway next",
  "a city finder, for when you don’t yet know which city",
];

/** localStorage key: set once someone has seen an answer, so the pitch isn't repeated to them. */
export const INTRO_SEEN_KEY = "homearea.introSeen";

/** localStorage can throw (blocked storage): then the pitch simply shows again next visit. */
export function introSeen(): boolean {
  try {
    return localStorage.getItem(INTRO_SEEN_KEY) === "1";
  } catch {
    return false;
  }
}

export function markIntroSeen(): void {
  try {
    localStorage.setItem(INTRO_SEEN_KEY, "1");
  } catch {
    /* best-effort */
  }
}
