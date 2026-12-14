import type { Mode, Query, QueryResult, RegionManifest } from "@homearea/engine";

type MultiPolygon = GeoJSON.MultiPolygon;
import { modeLabel } from "../words";
import { MODE_COLOURS, INK } from "./colours";
import { reachKey } from "../state/store";

/** One way of travelling to one place, as "Why these areas?" draws and names it. */
export interface ReachLayer {
  key: string;
  target: number;
  mode: Mode;
  /** "Drive · 20 min", or "Drive to Work · 20 min" when there are several places */
  label: string;
  colour: string;
  geometry: MultiPolygon;
}

/**
 * Every reach shape in a result, in the search's order, named with the time it was given. `query`
 * is the search the result was worked out for (store resultQuery), so its targets line up.
 */
export function reachLayers(result: QueryResult | null, query: Pick<Query, "targets">, manifest: RegionManifest): ReachLayer[] {
  if (!result) return [];
  const placed = query.targets;
  const many = result.targets.length > 1;
  const out: ReachLayer[] = [];
  result.targets.forEach((t, ti) => {
    for (const [mode, geometry] of Object.entries(t.modes) as [Mode, MultiPolygon | undefined][]) {
      if (!geometry?.coordinates.length) continue;
      const minutes = placed[ti]?.modes[mode];
      const name = `${modeLabel(mode, manifest)}${many ? ` to ${t.label}` : ""}`;
      out.push({
        key: reachKey(ti, mode),
        target: ti,
        mode,
        label: minutes ? `${name} · ${minutes} min` : name,
        colour: MODE_COLOURS[mode] ?? INK,
        geometry,
      });
    }
  });
  return out;
}

/**
 * How the answer was made, from what this search had in it: the end of "The coloured areas are
 * where you could live: …". Empty when there's nothing to say.
 */
export function howItsMade(result: QueryResult, layers: ReachLayer[], combine: "all" | "any", neighbourhood = "neighbourhood"): string {
  const parts: string[] = [];
  const places = result.targets.length;
  if (places === 1) {
    const t = result.targets[0];
    parts.push(layers.length > 1 ? `anywhere one of your ways of getting to ${t.label} fits your time` : `anywhere you can get to ${t.label} in your time`);
  } else if (places > 1) parts.push(combine === "all" ? "anywhere you can get to every one of your places in time" : "anywhere you can get to at least one of your places in time");
  if (result.extent) parts.push(places ? "inside the area you chose" : "anywhere inside the area you chose");
  if (result.excluded) parts.push(`not ruled out by your ${neighbourhood} choices`);
  if (!parts.length) return "";
  const last = parts.length > 1 ? `, and ${parts.pop()}` : "";
  return `${parts.join(", ")}${last}`;
}
