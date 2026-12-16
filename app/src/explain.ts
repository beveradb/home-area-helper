/**
 * "Why not here?" in words: one row per part of the search, each met or not, from the facts the
 * engine reads at a point (`QueryEngine.explain`). Criteria and their wording come from the
 * manifest (criteria.ts), so a region with other measures needs nothing here.
 */

import type { Mode, PointFacts, RegionManifest } from "@homearea/engine";
import { buildCriteria, getLevel, levelLabel } from "./criteria";
import { FROM_STATION, type SearchState, stationRide } from "./state/types";
import { byMode, distance } from "./words";

export interface ExplainRow {
  /** true met, false not met, null for a fact that wasn't part of the search */
  met: boolean | null;
  text: string;
}

export interface Explanation {
  /** the one-line answer */
  verdict: string;
  /** what this spot misses, then what it meets, then facts the search didn't ask about */
  rows: ExplainRow[];
}

const lower = (s: string) => s.charAt(0).toLowerCase() + s.slice(1);

/** "12 min by bike to Work", or what it misses by. */
function travelRow(f: PointFacts["targets"][number], label: string, locale?: string | null, ride?: "cycle" | "drive" | null): ExplainRow {
  const row = travelWords(f, label, locale);
  const byStation = ride && f.modes.some((m) => FROM_STATION.includes(m.mode));
  return byStation ? { ...row, text: `${row.text}, ${ride === "drive" ? "driving" : "cycling"} to the station` } : row;
}

function travelWords(f: PointFacts["targets"][number], label: string, locale?: string | null): ExplainRow {
  const modes = f.modes;
  if (!modes.length) return { met: f.ok, text: f.ok ? `Close enough to ${label}` : `Too far from ${label}` };
  if (f.beyondRadius) return { met: false, text: `Further from ${label} than the distance you set` };
  const within = modes.filter((m) => m.minutes !== null && m.minutes <= m.limitMin).sort((a, b) => a.minutes! - b.minutes!);
  if (f.ok && within.length) {
    const m = within[0];
    return { met: true, text: `${m.minutes} min ${byMode(m.mode, locale)} to ${label} (up to ${m.limitMin} is fine)` };
  }
  if (f.ok) return { met: true, text: `Within reach of ${label}: it’s surrounded by places that are` };
  const one = (m: (typeof modes)[number]) => (m.minutes !== null ? `${m.minutes} min ${byMode(m.mode, locale)}` : `more than ${m.limitMin} min ${byMode(m.mode as Mode, locale)}`);
  const up = (t: string) => t.charAt(0).toUpperCase() + t.slice(1);
  if (modes.length === 1) {
    const m = modes[0];
    return { met: false, text: `${up(one(m))} to ${label}${m.minutes !== null ? `, over your ${m.limitMin}` : ""}` };
  }
  // several ways of travelling: each with the limit it misses
  return { met: false, text: `Too far from ${label}: ${modes.map((m) => `${one(m)}${m.minutes !== null ? ` (you said ${m.limitMin})` : ""}`).join(", ")}` };
}

export function explainPoint(facts: PointFacts, manifest: RegionManifest, search: SearchState): Explanation {
  const imperial = manifest.units !== "metric";
  const rows: ExplainRow[] = [];
  const placed = search.targets.filter((t) => t.at);

  // 1. Getting there
  const travel = facts.targets.map((f, i) => travelRow(f, placed[i]?.label || f.label || "your place", manifest.locale, placed[i] && stationRide(placed[i])));
  if (facts.combine === "any" && travel.length > 1) {
    // one is enough: met when any is, and said that way
    const anyOk = facts.targets.some((t) => t.ok);
    for (const r of travel) rows.push({ met: anyOk ? r.met || null : false, text: r.text });
  } else rows.push(...travel);

  // 2. Where you chose to look
  if (facts.extent) {
    const a = search.area;
    const where = a?.kind === "circle" ? `${distance(a.miles, imperial)} of ${a.label || "the place you chose"}` : "the map area you chose";
    rows.push({ met: facts.extent.inside, text: facts.extent.inside ? `Within ${where}` : `Outside ${where}` });
  }

  // 3. The neighbourhood: every criterion in use, then the others as plain facts
  const criteria = buildCriteria(manifest);
  const asked: ExplainRow[] = [];
  const also: ExplainRow[] = [];
  for (const c of criteria) {
    const want = getLevel({ deprivation: facts.filters.deprivation ?? {}, walkability: facts.filters.walkability ?? 0 }, c);
    if (c.kind === "walkability") {
      if (!manifest.walkability) continue;
      const here = facts.walkability;
      if (want > 0)
        asked.push({
          met: here !== null && here >= want,
          text: here === null ? `No walkability score here (you asked for ${lower(levelLabel(c, want))})` : `Walkability ${here} here (you asked for ${want}+, ${lower(levelLabel(c, want))})`,
        });
      else if (here !== null) also.push({ met: null, text: `Walkability ${here} out of 100` });
      continue;
    }
    const d = facts.zone?.deciles[c.id];
    const scale = `1 is ${lower(c.scale[0])}, 10 ${lower(c.scale[1])}`;
    if (want > 0) {
      if (d === undefined)
        asked.push({ met: false, text: `No ${lower(c.label)} figures here${c.coverageNote ? "" : ", so it can’t meet your choice"}${c.coverageNote ? `. ${c.coverageNote}` : ""}` });
      else asked.push({ met: d >= want, text: `${c.label}: ${d} out of 10 here (${scale}). You asked for ${lower(levelLabel(c, want))}, ${want} or more.` });
    } else if (d !== undefined && c.featured) also.push({ met: null, text: `${c.label}: ${d} out of 10 (${scale})` });
  }
  rows.push(...asked);

  const misses = rows.filter((r) => r.met === false);
  // misses, then what it meets, then the other places when one of several was enough, then facts
  const ordered = [...misses, ...rows.filter((r) => r.met === true), ...rows.filter((r) => r.met === null), ...also];
  let verdict: string;
  if (facts.inResult) verdict = "This spot is in your areas: it meets everything you asked for.";
  else if (!misses.length)
    verdict = "It meets everything, but it’s part of a patch too small to show, or right on the edge of an area.";
  else if (misses.length === 1) verdict = "It misses one thing:";
  else verdict = `It misses ${misses.length} things:`;
  return { verdict, rows: ordered };
}
