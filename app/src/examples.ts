/**
 * One worked search per region for the example card on the first screen. A region without an
 * entry doesn't show the card; nor does a cut-down build of a region (the test regions) that
 * doesn't reach the example's places. Each image is a capture of this app's own map for that search
 * (see `assets/README.md`).
 */

import leeds from "./assets/example-gb.jpg";
import raleigh from "./assets/example-us-nc.jpg";
import charleston from "./assets/example-us-sc.jpg";
import austin from "./assets/example-us-tx.jpg";
import nyu from "./assets/example-us-ny.jpg";
import berkeley from "./assets/example-us-ca.jpg";
import utrecht from "./assets/example-nl.jpg";
import auckland from "./assets/example-nz.jpg";
import brno from "./assets/example-cz.jpg";
import helsinki from "./assets/example-fi.jpg";
import sydney from "./assets/example-au.jpg";
import luxembourg from "./assets/example-lu.jpg";
import stockholm from "./assets/example-se.jpg";
import reykjavik from "./assets/example-isl.jpg";
import leuven from "./assets/example-be.jpg";
import oslo from "./assets/example-no.jpg";
import dublin from "./assets/example-ie.jpg";
import belfast from "./assets/example-nir.jpg";
import { type AnySearch, DEFAULT_PREFS, newTarget } from "./state/types";

export interface Example {
  search: AnySearch;
  /** what the picture shows, in the words the chips would use */
  caption: string;
  image: string;
}

/** The region's example, when it has one and its places are inside the region's own data. */
export function exampleFor(manifest: { id: string; bbox: [number, number, number, number] }): Example | undefined {
  const ex = EXAMPLES[manifest.id];
  if (!ex) return undefined;
  const [w, s, e, n] = manifest.bbox;
  const inside = (at: [number, number] | null | undefined) => !at || (at[0] >= w && at[0] <= e && at[1] >= s && at[1] <= n);
  if (!ex.search.targets.every((t) => inside(t.at))) return undefined;
  if (ex.search.area?.kind === "circle" && !inside(ex.search.area.at)) return undefined;
  return ex;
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
  "us-sc": {
    caption: "Within a 20 minute bike ride of the College of Charleston, very walkable",
    image: charleston,
    search: {
      targets: [newTarget({ id: "example", label: "College of Charleston", at: [-79.9378, 32.7837], modes: { cycle: 20 } })],
      combine: "all",
      filters: { deprivation: {}, walkability: 70 },
      area: null,
      prefs: { ...DEFAULT_PREFS },
    },
  },
  "us-nc": {
    caption: "Within a 20 minute bike ride of NC State University, very walkable",
    image: raleigh,
    search: {
      targets: [newTarget({ id: "example", label: "NC State University", at: [-78.6635, 35.7861], modes: { cycle: 20 } })],
      combine: "all",
      filters: { deprivation: {}, walkability: 70 },
      area: null,
      prefs: { ...DEFAULT_PREFS },
    },
  },
  "us-tx": {
    caption: "Within a 20 minute bike ride of the University of Texas at Austin, very walkable",
    image: austin,
    search: {
      targets: [newTarget({ id: "example", label: "University of Texas at Austin", at: [-97.7394, 30.2862], modes: { cycle: 20 } })],
      combine: "all",
      filters: { deprivation: {}, walkability: 70 },
      area: null,
      prefs: { ...DEFAULT_PREFS },
    },
  },
  "us-ca": {
    caption: "Within a 20 minute bike ride of UC Berkeley, very walkable",
    image: berkeley,
    search: {
      targets: [newTarget({ id: "example", label: "University of California, Berkeley", at: [-122.2585, 37.8719], modes: { cycle: 20 } })],
      combine: "all",
      filters: { deprivation: {}, walkability: 70 },
      area: null,
      prefs: { ...DEFAULT_PREFS },
    },
  },
  nl: {
    caption: "Within a 20 minute bike ride of Utrecht Centraal, in the better half for liveability",
    image: utrecht,
    search: {
      targets: [newTarget({ id: "example", label: "Utrecht Centraal", at: [5.1104, 52.0894], modes: { cycle: 20 } })],
      combine: "all",
      filters: { deprivation: { overall: 6 }, walkability: 0 },
      area: null,
      prefs: { ...DEFAULT_PREFS },
    },
  },
  ie: {
    caption: "Within a 20 minute cycle of Trinity College Dublin, in the lower half for hardship",
    image: dublin,
    search: {
      targets: [newTarget({ id: "example", label: "Trinity College Dublin", at: [-6.2546, 53.3438], modes: { cycle: 20 } })],
      combine: "all",
      filters: { deprivation: { overall: 6 }, walkability: 0 },
      area: null,
      prefs: { ...DEFAULT_PREFS },
    },
  },
  nir: {
    caption: "Within a 20 minute cycle of Queen's University Belfast, in the better half for deprivation",
    image: belfast,
    search: {
      targets: [newTarget({ id: "example", label: "Queen's University Belfast", at: [-5.9342, 54.5844], modes: { cycle: 20 } })],
      combine: "all",
      filters: { deprivation: { overall: 6 }, walkability: 0 },
      area: null,
      prefs: { ...DEFAULT_PREFS },
    },
  },
  be: {
    caption: "Within a 20 minute cycle of Leuven station, in the upper half for income",
    image: leuven,
    search: {
      targets: [newTarget({ id: "example", label: "Leuven station", at: [4.7157, 50.8814], modes: { cycle: 20 } })],
      combine: "all",
      filters: { deprivation: { income: 6 }, walkability: 0 },
      area: null,
      prefs: { ...DEFAULT_PREFS },
    },
  },
  no: {
    caption: "Within a 20 minute cycle of Oslo Central Station, in the upper half for income",
    image: oslo,
    search: {
      targets: [newTarget({ id: "example", label: "Oslo S", at: [10.7528, 59.9111], modes: { cycle: 20 } })],
      combine: "all",
      filters: { deprivation: { income: 6 }, walkability: 0 },
      area: null,
      prefs: { ...DEFAULT_PREFS },
    },
  },
  isl: {
    caption: "Within a 20 minute cycle of Hallgrímskirkja in Reykjavík, in the lower half for hardship",
    image: reykjavik,
    search: {
      targets: [newTarget({ id: "example", label: "Hallgrímskirkja", at: [-21.9267, 64.1418], modes: { cycle: 20 } })],
      combine: "all",
      filters: { deprivation: { overall: 6 }, walkability: 0 },
      area: null,
      prefs: { ...DEFAULT_PREFS },
    },
  },
  se: {
    caption: "Within a 20 minute cycle of Stockholm Central, in the better half for socio-economic conditions",
    image: stockholm,
    search: {
      targets: [newTarget({ id: "example", label: "Stockholms centralstation", at: [18.0577, 59.3303], modes: { cycle: 20 } })],
      combine: "all",
      filters: { deprivation: { overall: 6 }, walkability: 0 },
      area: null,
      prefs: { ...DEFAULT_PREFS },
    },
  },
  lu: {
    caption: "Within a 20 minute cycle of Luxembourg station",
    image: luxembourg,
    search: {
      targets: [newTarget({ id: "example", label: "Gare de Luxembourg", at: [6.1342, 49.5999], modes: { cycle: 20 } })],
      combine: "all",
      filters: { deprivation: {}, walkability: 0 },
      area: null,
      prefs: { ...DEFAULT_PREFS },
    },
  },
  au: {
    caption: "Within a 20 minute cycle of the University of Sydney, in the lower half for hardship",
    image: sydney,
    search: {
      targets: [newTarget({ id: "example", label: "The University of Sydney", at: [151.188, -33.8889], modes: { cycle: 20 } })],
      combine: "all",
      filters: { deprivation: { overall: 6 }, walkability: 0 },
      area: null,
      prefs: { ...DEFAULT_PREFS },
    },
  },
  fi: {
    caption: "Within a 20 minute cycle of Helsinki Central Station, in the lower half for hardship",
    image: helsinki,
    search: {
      targets: [newTarget({ id: "example", label: "Helsingin päärautatieasema", at: [24.9414, 60.1719], modes: { cycle: 20 } })],
      combine: "all",
      filters: { deprivation: { overall: 6 }, walkability: 0 },
      area: null,
      prefs: { ...DEFAULT_PREFS },
    },
  },
  cz: {
    caption: "Within a 20 minute cycle of Brno main station, in the lower half for hardship",
    image: brno,
    search: {
      targets: [newTarget({ id: "example", label: "Brno hlavní nádraží", at: [16.6128, 49.1906], modes: { cycle: 20 } })],
      combine: "all",
      filters: { deprivation: { overall: 6 }, walkability: 0 },
      area: null,
      prefs: { ...DEFAULT_PREFS },
    },
  },
  nz: {
    caption: "Within a 20 minute cycle of the University of Auckland, in the better half for deprivation",
    image: auckland,
    search: {
      targets: [newTarget({ id: "example", label: "University of Auckland", at: [174.77, -36.8523], modes: { cycle: 20 } })],
      combine: "all",
      filters: { deprivation: { overall: 6 }, walkability: 0 },
      area: null,
      prefs: { ...DEFAULT_PREFS },
    },
  },
  "us-ny": {
    caption: "Within a 20 minute bike ride of New York University, very walkable",
    image: nyu,
    search: {
      targets: [newTarget({ id: "example", label: "New York University", at: [-73.9965, 40.7295], modes: { cycle: 20 } })],
      combine: "all",
      filters: { deprivation: {}, walkability: 70 },
      area: null,
      prefs: { ...DEFAULT_PREFS },
    },
  },
};
