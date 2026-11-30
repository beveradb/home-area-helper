/**
 * One worked search per region for the example card on the first screen. A region without an
 * entry doesn't show the card. Each image is a capture of this app's own map for that search
 * (see `assets/README.md`).
 */

import leeds from "./assets/example-gb.jpg";
import { type AnySearch, DEFAULT_PREFS, newTarget } from "./state/types";

export interface Example {
  search: AnySearch;
  /** what the picture shows, in the words the chips would use */
  caption: string;
  image: string;
}

export const EXAMPLES: Record<string, Example> = {
  gb: {
    caption: "Within a 30 minute cycle of Leeds station, very walkable, in the better half for deprivation",
    image: leeds,
    search: {
      targets: [newTarget({ id: "example", label: "Leeds station", at: [-1.5476, 53.7949], modes: { cycle: 30 } })],
      combine: "all",
      filters: { deprivation: { overall: 6 }, walkability: 70 },
      area: null,
      prefs: { ...DEFAULT_PREFS },
    },
  },
};
