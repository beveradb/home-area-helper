/** Plain-language phrases shared by chips, cards and sheets. */

import type { AreaInfo, Mode, RegionManifest } from "@homearea/engine";
import { activeCriteria, chipText, type Criterion } from "./criteria";
import type { AreaDraft, NeighbourhoodFilters, TargetDraft } from "./state/types";

export const MINUTE_CHOICES = [5, 10, 15, 20, 25, 30, 40, 45, 50, 60, 75, 90, 105, 120];
export const DEFAULT_MINUTES: Partial<Record<Mode, number>> = { walk: 20, cycle: 30, drive: 30 };

const BY: Record<string, string> = { walk: "on foot", cycle: "by bike", drive: "by car", bus: "by bus", coach: "by coach", train: "by train", transit: "by public transport" };
const NOUN: Record<string, string> = { walk: "walk", cycle: "cycle", drive: "drive", bus: "bus", coach: "coach", train: "train", transit: "public transport" };

export const byMode = (m: Mode): string => BY[m] ?? m;

export function areaSize(km2: number, imperial: boolean): string {
  const x = imperial ? km2 / 2.58999 : km2;
  return `${x.toFixed(x < 10 ? 1 : 0)} ${imperial ? "sq miles" : "km²"}`;
}

/** "30 min cycle to Leeds station" (or "Leeds station" until a way to travel is chosen). */
export function targetChip(t: TargetDraft, manifest?: RegionManifest): string {
  // ways of travelling the region can't answer yet (from older links) are left out of the words
  const modes = (Object.entries(t.modes) as [Mode, number][]).filter(([m, v]) => v > 0 && manifest?.modes[m]?.enabled !== false);
  const place = t.label || "a place";
  if (!modes.length) return place;
  return `${modes.map(([m, v]) => `${v} min ${NOUN[m] ?? m}`).join(" or ")} to ${place}`;
}

export function areaChip(a: AreaDraft, imperial: boolean): string {
  if (a.kind === "bbox") return "In the map area";
  const unit = imperial ? (a.miles === 1 ? "mile" : "miles") : "miles";
  return `Within ${a.miles} ${unit} of ${a.label || "a place"}`;
}

export function neighbourhoodChip(f: NeighbourhoodFilters, criteria: Criterion[]): string {
  const on = activeCriteria(f, criteria);
  if (!on.length) return "Any neighbourhood";
  const first = on.slice(0, 2).map((x) => chipText(x.criterion, x.value));
  return on.length > 2 ? `${first.join(", ")} +${on.length - 2}` : first.join(", ");
}

/** "from 14 min by bike", naming the place when there are several. */
export function journeyText(area: AreaInfo, targets: { label: string }[]): string {
  if (!area.minutes.length) return "";
  const many = targets.length > 1;
  return area.minutes.map((m) => `${many ? "" : "from "}${m.minutes} min ${byMode(m.mode)}${many ? ` to ${targets[m.target]?.label ?? "your place"}` : ""}`).join(", ");
}

/** "Homes in Headingley", "Homes near Yaxley", "Homes 2 miles north of Leeds". */
export function homesIn(name: string): string {
  return /^(\d|Around |Near )/.test(name) ? `Homes ${name.charAt(0).toLowerCase()}${name.slice(1)}` : `Homes in ${name}`;
}

export function comingSoon(manifest: RegionManifest): string | null {
  const off = (Object.entries(manifest.modes) as [Mode, { label: string; enabled: boolean }][]).filter(([, m]) => !m.enabled);
  return off.length ? "Bus, coach and train journeys are coming." : null;
}
