/**
 * "About the data in <region>": a few lines at the foot of a region's first screen saying what
 * the score is, how travel times are worked out and where the homes come from. The same words
 * are in the region's pre-rendered page (`page.tsx`), so people and search engines read the
 * same thing (Andrew, 2026-12-13: show it in the app too). Every line is taken from what the app
 * already says elsewhere: the region's explainer (`methodology/regions/<id>.ts`) and its manifest.
 * It describes; it never ranks places.
 */

import type { Mode, RegionManifest } from "@homearea/engine";
import type { Methodology } from "../methodology/types";
import { andList, portalNames } from "../portalNames";
import { byMode, clock } from "../words";

/** What the page needs to know about a region: its manifest, or its entry in `regions.json` here. */
export interface RegionFacts {
  name: string;
  locale: string;
  units: "imperial" | "metric";
  arriveBy: string;
  walkability: boolean;
  /** the ways of travelling a search can use */
  modes: string[];
  /** property sites an area's outline is handed to */
  portals: string[];
  /** homes shown on the map: "buy", "rent" */
  listings: string[];
  /** rough links for finding homes ("Igloo: homes to rent") */
  homeLinks: string[];
}

export function factsOf(m: RegionManifest): RegionFacts {
  return {
    name: m.name,
    locale: m.locale ?? "en-GB",
    units: m.units,
    arriveBy: m.arriveBy,
    walkability: !!m.walkability,
    modes: (Object.entries(m.modes) as [Mode, { enabled: boolean }][]).filter(([, v]) => v.enabled).map(([k]) => k),
    portals: m.portals ?? [],
    listings: m.listings?.channels ?? [],
    homeLinks: (m.homeLinks ?? []).map((l) => l.name),
  };
}

/** Names that take "the" in a sentence: "in the Netherlands". */
const THE = new Set(["Netherlands", "District of Columbia"]);
export const inName = (name: string): string => (THE.has(name) ? `the ${name}` : name);

export interface About {
  heading: string;
  /** label, then the sentence(s) */
  parts: { label: string; text: string }[];
}

const TRANSIT: string[] = ["bus", "coach", "train"];

export function aboutRegion(f: RegionFacts, method: Methodology | null): About {
  const us = f.locale === "en-US";
  const parts: About["parts"] = [];

  if (method) parts.push({ label: method.measure.title, text: method.measure.summary });

  // "on foot, by bike, by car and by bus or train", arriving by the region's time
  const road = (["walk", "cycle", "drive"] as Mode[]).filter((m) => f.modes.includes(m)).map((m) => byMode(m, f.locale));
  const pt = TRANSIT.filter((m) => f.modes.includes(m)).map((m) => byMode(m as Mode, f.locale).replace(/^by /, ""));
  const ways = andList([...road, ...(pt.length ? [`by ${pt.join(pt.length > 2 ? ", " : " or ").replace(/, ([^,]*)$/, " or $1")}`] : [])]);
  const timetables = pt.length && method ? ` ${timetableLine(method.travel.publicTransport)}` : "";
  parts.push({
    label: "Travel times",
    text: `${ways}, to arrive by ${clock(f.arriveBy, f.locale)} on a weekday. Roads and paths come from OpenStreetMap.${timetables}`.replace(/^./, (c) => c.toUpperCase()),
  });

  if (f.walkability)
    parts.push({
      label: "Walkability",
      text: `A score from 0 to 100 for ${f.units === "imperial" ? "every square of about 330 feet" : "every 100-metre square"}: how many everyday places, such as ${us ? "grocery stores, cafés and parks" : "food shops, cafés and parks"}, are within walking distance.`,
    });

  const homes = homesLine(f);
  if (homes) parts.push({ label: "Homes", text: homes });

  return { heading: `About the data in ${inName(f.name)}`, parts };
}

function homesLine(f: RegionFacts): string | null {
  const what = f.listings.includes("buy") && f.listings.includes("rent") ? "Homes for sale and to rent" : f.listings.includes("buy") ? "Homes for sale" : f.listings.includes("rent") ? "Homes to rent" : null;
  const sites = portalNames(f.portals);
  if (what) return `${what} are shown on the map inside each area${sites.length ? `, and each area links to ${andList(sites)} with its outline drawn in` : ""}.`;
  if (sites.length) return `Each area links to ${andList(sites)} with its outline drawn in, to see the homes for sale and to rent there.`;
  const rough = [...new Set(f.homeLinks.map((l) => l.split(":")[0].trim()))];
  if (rough.length) return `Each area links to ${andList(rough)} for the homes around it.`;
  return null;
}

/** The sentences of a paragraph (each ends at a full stop followed by a space). */
const sentences = (p: string): string[] => p.split(/(?<=\.)\s+/);

/** Whose timetables: the explainer's first sentence, or two when the first only says there's no national one. */
function timetableLine(p: string): string {
  const s = sentences(p);
  return (/^There is no national timetable/.test(s[0]) ? s.slice(0, 2) : s.slice(0, 1)).join(" ");
}
