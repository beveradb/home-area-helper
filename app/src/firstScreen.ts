/**
 * Words of the first screen that the region's pre-rendered page (`seo/page.tsx`) repeats before
 * the app starts: the first question, its answers and the tabs. One place, so the two can't drift.
 */
import type { SearchKind, View } from "./state/store";

export const FIRST_QUESTION = {
  title: "Is there somewhere you need to get to regularly?",
  lede: "A few quick questions and the map shows where you could live.",
};

/** `detail` is left out where it names kinds of place, which differ by region (see words.ts). */
export const KINDS: { kind: SearchKind; label: string; detail?: string }[] = [
  { kind: "one", label: "Yes, one place" },
  { kind: "many", label: "Yes, two or more", detail: "Both our workplaces, for example" },
  { kind: "none", label: "No, just a good area", detail: "Pick a town to look in" },
];

export const TABS: { view: View; label: string; icon: string }[] = [
  { view: "search", label: "Search", icon: "search" },
  { view: "areas", label: "Areas", icon: "areas" },
  { view: "saved", label: "Saved", icon: "saved" },
];
