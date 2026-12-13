/**
 * What the site is and who it's for (Andrew, 2026-12-06: "it's not obvious what
 * purpose the site serves, who it serves, why people might want to try using it"). Shown on the
 * first screen every time, to everyone (Andrew, 2026-12-09: it is the site's home screen, a
 * returning visitor may need it again, and a demo shouldn't need a reset first). One place for the words, so the first screen and "How this works"
 * stay in step. No roadmap here (2026-12-13, as Andrew starts on those items): a promise on the home screen ages badly.
 *
 * These words are read before a region is chosen, so they avoid anything spelt differently in
 * Britain and America ("neighbourhood", "colour"): "area" and "part of town" do the work.
 */

/** Who it's for, as the question they'd answer yes to; then the idea. */
export const PITCH = {
  who: "Looking for a place to rent or buy?",
  idea: "Find the right area first.",
  how: "Tell us where you need to get to and what you want nearby, and leave out the rough parts of town. The map shows every area that fits, then the homes for rent or sale in each one.",
  terms: "Free. No sign-up. No tracking.",
};

/** The journey in three steps, in order: the order is the information. */
export const HOW_IT_WORKS: { title: string; detail: string }[] = [
  {
    title: "Say what matters to you",
    detail: "How long a trip to work, a school or a station, on foot, by bike, by car, or by bus and train. How walkable it should be. Which parts of town to leave out. Skip anything you don’t mind about.",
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
