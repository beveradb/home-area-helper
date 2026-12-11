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
import toronto from "./assets/example-ca.jpg";
import brno from "./assets/example-cz.jpg";
import copenhagen from "./assets/example-dk.jpg";
import heidelberg from "./assets/example-de.jpg";
import lyon from "./assets/example-fr.jpg";
import hongKong from "./assets/example-hk.jpg";
import helsinki from "./assets/example-fi.jpg";
import sydney from "./assets/example-au.jpg";
import luxembourg from "./assets/example-lu.jpg";
import stockholm from "./assets/example-se.jpg";
import reykjavik from "./assets/example-isl.jpg";
import leuven from "./assets/example-be.jpg";
import oslo from "./assets/example-no.jpg";
import dublin from "./assets/example-ie.jpg";
import belfast from "./assets/example-nir.jpg";
import madrid from "./assets/example-es.jpg";
import bern from "./assets/example-ch.jpg";
import porto from "./assets/example-pt.jpg";
import vienna from "./assets/example-at.jpg";
import krakow from "./assets/example-pl.jpg";
import rome from "./assets/example-it.jpg";
import mexicoCity from "./assets/example-mx.jpg";
import santiago from "./assets/example-cl.jpg";
import tartu from "./assets/example-ee.jpg";
import saoPaulo from "./assets/example-br.jpg";
import singapore from "./assets/example-sg.jpg";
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
  pl: {
    caption: "Within 30 minutes of Kraków Główny by public transport, in the lower half for hardship",
    image: krakow,
    search: {
      targets: [newTarget({ id: "example", label: "Kraków Główny", at: [19.9476, 50.0677], modes: { transit: 30 } })],
      combine: "all",
      filters: { deprivation: { overall: 6 }, walkability: 0 },
      area: null,
      prefs: { ...DEFAULT_PREFS },
    },
  },
  at: {
    caption: "Within 30 minutes of Wien Hauptbahnhof by public transport, in the lower half for hardship",
    image: vienna,
    search: {
      targets: [newTarget({ id: "example", label: "Wien Hauptbahnhof", at: [16.3752, 48.1852], modes: { transit: 30 } })],
      combine: "all",
      filters: { deprivation: { overall: 6 }, walkability: 0 },
      area: null,
      prefs: { ...DEFAULT_PREFS },
    },
  },
  cl: {
    caption: "Within 30 minutes of the Universidad de Chile by public transport, in the lower half for hardship",
    image: santiago,
    search: {
      targets: [newTarget({ id: "example", label: "Universidad de Chile, Casa Central", at: [-70.6505, -33.4438], modes: { transit: 30 } })],
      combine: "all",
      filters: { deprivation: { overall: 6 }, walkability: 0 },
      area: null,
      prefs: { ...DEFAULT_PREFS },
    },
  },
  it: {
    caption: "Within 30 minutes of Roma Termini by public transport, in the lower half for hardship",
    image: rome,
    search: {
      targets: [newTarget({ id: "example", label: "Roma Termini", at: [12.5016, 41.9009], modes: { transit: 30 } })],
      combine: "all",
      filters: { deprivation: { overall: 6 }, walkability: 0 },
      area: null,
      prefs: { ...DEFAULT_PREFS },
    },
  },
  br: {
    caption: "Within 30 minutes of the MASP on Avenida Paulista by public transport, in the lower half for hardship",
    image: saoPaulo,
    search: {
      targets: [newTarget({ id: "example", label: "MASP, Avenida Paulista", at: [-46.6558, -23.5614], modes: { transit: 30 } })],
      combine: "all",
      filters: { deprivation: { overall: 6 }, walkability: 0 },
      area: null,
      prefs: { ...DEFAULT_PREFS },
    },
  },
  ch: {
    caption: "Within a 20 minute cycle of Bern station, in the upper half for income",
    image: bern,
    search: {
      targets: [newTarget({ id: "example", label: "Bern station", at: [7.4391, 46.949], modes: { cycle: 20 } })],
      combine: "all",
      filters: { deprivation: { income: 6 }, walkability: 0 },
      area: null,
      prefs: { ...DEFAULT_PREFS },
    },
  },
  de: {
    caption: "Within a 20 minute cycle of Heidelberg's main station, in the less deprived half",
    image: heidelberg,
    search: {
      targets: [newTarget({ id: "example", label: "Heidelberg Hauptbahnhof", at: [8.6756, 49.4035], modes: { cycle: 20 } })],
      combine: "all",
      filters: { deprivation: { overall: 6 }, walkability: 0 },
      area: null,
      prefs: { ...DEFAULT_PREFS },
    },
  },
  hk: {
    caption: "Within 30 minutes of Central station by public transport, in the better-off half",
    image: hongKong,
    search: {
      targets: [newTarget({ id: "example", label: "Central", at: [114.1582, 22.2819], modes: { transit: 30 } })],
      combine: "all",
      filters: { deprivation: { overall: 6 }, walkability: 0 },
      area: null,
      prefs: { ...DEFAULT_PREFS },
    },
  },
  sg: {
    caption: "Within 30 minutes of Raffles Place by public transport, in the upper half for type of home",
    image: singapore,
    search: {
      targets: [newTarget({ id: "example", label: "Raffles Place", at: [103.8514, 1.284], modes: { transit: 30 } })],
      combine: "all",
      filters: { deprivation: { overall: 6 }, walkability: 0 },
      area: null,
      prefs: { ...DEFAULT_PREFS },
    },
  },
  ee: {
    caption: "Within a 20 minute cycle of Tartu's Town Hall Square, in the half with less hardship",
    image: tartu,
    search: {
      targets: [newTarget({ id: "example", label: "Raekoja plats, Tartu", at: [26.7225, 58.3801], modes: { cycle: 20 } })],
      combine: "all",
      filters: { deprivation: { overall: 6 }, walkability: 0 },
      area: null,
      prefs: { ...DEFAULT_PREFS },
    },
  },
  dk: {
    caption: "Within a 20 minute cycle of Copenhagen Central Station, in the upper half for work and education",
    image: copenhagen,
    search: {
      targets: [newTarget({ id: "example", label: "København H", at: [12.5649, 55.6727], modes: { cycle: 20 } })],
      combine: "all",
      filters: { deprivation: { overall: 6 }, walkability: 0 },
      area: null,
      prefs: { ...DEFAULT_PREFS },
    },
  },
  fr: {
    caption: "Within a 20 minute cycle of Lyon Part-Dieu station, in the less deprived half",
    image: lyon,
    search: {
      targets: [newTarget({ id: "example", label: "Gare de Lyon Part-Dieu", at: [4.8594, 45.7606], modes: { cycle: 20 } })],
      combine: "all",
      filters: { deprivation: { overall: 6 }, walkability: 0 },
      area: null,
      prefs: { ...DEFAULT_PREFS },
    },
  },
  es: {
    caption: "Within a 20 minute cycle of the Universidad Complutense de Madrid, in the lower half for hardship",
    image: madrid,
    search: {
      targets: [newTarget({ id: "example", label: "Universidad Complutense de Madrid", at: [-3.7285, 40.449], modes: { cycle: 20 } })],
      combine: "all",
      filters: { deprivation: { overall: 6 }, walkability: 0 },
      area: null,
      prefs: { ...DEFAULT_PREFS },
    },
  },
  pt: {
    caption: "Within 30 minutes of Porto's São Bento station by public transport, in the lower half for hardship",
    image: porto,
    search: {
      targets: [newTarget({ id: "example", label: "Porto - São Bento", at: [-8.6107, 41.1456], modes: { transit: 30 } })],
      combine: "all",
      filters: { deprivation: { overall: 6 }, walkability: 0 },
      area: null,
      prefs: { ...DEFAULT_PREFS },
    },
  },
  mx: {
    caption: "Within 30 minutes of Bellas Artes in Mexico City by public transport, in the less marginalised half",
    image: mexicoCity,
    search: {
      targets: [newTarget({ id: "example", label: "Bellas Artes, Mexico City", at: [-99.1413, 19.4352], modes: { transit: 30 } })],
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
  ca: {
    caption: "Within a 20 minute bike ride of Union Station in Toronto, in the less deprived half for situational vulnerability",
    image: toronto,
    search: {
      targets: [newTarget({ id: "example", label: "Union Station", at: [-79.3806, 43.6453], modes: { cycle: 20 } })],
      combine: "all",
      filters: { deprivation: { vulnerability: 6 }, walkability: 0 },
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

/**
 * The states added on 2026-12-08, all the same search: a 20 minute bike ride of a university in
 * one of the state's cities, very walkable. [state, the place as the search names it, as the
 * caption says it, lon, lat]. A state appears once its picture is in `assets/`.
 */
const STATE_EXAMPLES: [string, string, string, number, number][] = [
  ["ak", "University of Alaska Anchorage", "the University of Alaska Anchorage", -149.826, 61.19],
  ["al", "University of Alabama at Birmingham", "the University of Alabama at Birmingham", -86.8036, 33.5021],
  ["ar", "University of Arkansas", "the University of Arkansas", -94.1748, 36.0687],
  ["az", "Arizona State University", "Arizona State University", -111.934, 33.4242],
  ["co", "University of Denver", "the University of Denver", -104.9627, 39.6771],
  ["ct", "Yale University", "Yale University", -72.9223, 41.3163],
  ["dc", "Georgetown University", "Georgetown University", -77.0723, 38.9076],
  ["de", "University of Delaware", "the University of Delaware", -75.7527, 39.678],
  ["fl", "University of Florida", "the University of Florida", -82.3549, 29.6436],
  ["ga", "Georgia Tech", "Georgia Tech", -84.4031, 33.7708],
  ["hi", "University of Hawai\u02bbi at M\u0101noa", "the University of Hawai\u02bbi at M\u0101noa", -157.818, 21.298],
  ["ia", "University of Iowa", "the University of Iowa", -91.541, 41.6309],
  ["id", "Boise State University", "Boise State University", -116.2029, 43.6036],
  ["il", "The University of Chicago", "the University of Chicago", -87.5959, 41.7905],
  ["in", "Indiana University Bloomington", "Indiana University Bloomington", -86.5264, 39.1682],
  ["ks", "University of Kansas", "the University of Kansas", -95.2526, 38.9543],
  ["ky", "University of Kentucky", "the University of Kentucky", -84.504, 38.0307],
  ["la", "Tulane University", "Tulane University", -90.1207, 29.9403],
  ["ma", "Harvard University", "Harvard University", -71.1167, 42.377],
  ["md", "Johns Hopkins University", "Johns Hopkins University", -76.6205, 39.3299],
  ["me", "University of Southern Maine Portland Campus", "the University of Southern Maine in Portland", -70.2757, 43.6621],
  ["mi", "University of Michigan", "the University of Michigan", -83.7382, 42.278],
  ["mn", "Augsburg University", "Augsburg University", -93.2413, 44.9662],
  ["mo", "Saint Louis University", "Saint Louis University", -90.2338, 38.6366],
  ["ms", "University of Mississippi", "the University of Mississippi", -89.5384, 34.3647],
  ["mt", "University of Montana", "the University of Montana", -113.9847, 46.8619],
  ["nd", "North Dakota State University", "North Dakota State University", -96.801, 46.8978],
  ["ne", "Creighton University", "Creighton University", -95.9476, 41.2659],
  ["nh", "Dartmouth College", "Dartmouth College", -72.2887, 43.7044],
  ["nj", "Princeton University", "Princeton University", -74.6551, 40.3431],
  ["nm", "University of New Mexico", "the University of New Mexico", -106.6191, 35.0843],
  ["nv", "University of Nevada, Reno", "the University of Nevada, Reno", -119.8163, 39.5442],
  ["oh", "The Ohio State University", "Ohio State University", -83.0305, 40.0067],
  ["ok", "University of Oklahoma", "the University of Oklahoma", -97.4457, 35.2059],
  ["or", "University of Oregon", "the University of Oregon", -123.0726, 44.0448],
  ["pa", "University of Pennsylvania", "the University of Pennsylvania", -75.1932, 39.9522],
  ["ri", "Brown University", "Brown University", -71.4025, 41.8268],
  ["sd", "Augustana University", "Augustana University", -96.7386, 43.5247],
  ["tn", "Vanderbilt University", "Vanderbilt University", -86.8027, 36.1447],
  ["ut", "University of Utah", "the University of Utah", -111.8421, 40.7649],
  ["va", "University of Virginia", "the University of Virginia", -78.508, 38.0336],
  ["vt", "University of Vermont", "the University of Vermont", -73.1965, 44.4779],
  ["wa", "University of Washington", "the University of Washington", -122.3035, 47.6553],
  ["wi", "Marquette University", "Marquette University", -87.929, 43.0389],
  ["wv", "West Virginia University", "West Virginia University", -79.9559, 39.635],
  ["wy", "University of Wyoming", "the University of Wyoming", -105.5666, 41.3149],
];
const pictures = import.meta.glob<string>("./assets/example-us-*.jpg", { eager: true, import: "default" });
for (const [code, label, said, lon, lat] of STATE_EXAMPLES) {
  const image = pictures[`./assets/example-us-${code}.jpg`];
  if (!image || EXAMPLES[`us-${code}`]) continue;
  EXAMPLES[`us-${code}`] = {
    caption: `Within a 20 minute bike ride of ${said}, very walkable`,
    image,
    search: {
      targets: [newTarget({ id: "example", label, at: [lon, lat], modes: { cycle: 20 } })],
      combine: "all",
      filters: { deprivation: {}, walkability: 70 },
      area: null,
      prefs: { ...DEFAULT_PREFS },
    },
  };
}
