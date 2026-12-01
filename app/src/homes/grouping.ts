/** Which pins fit: price pills where there is room, a count where homes would pile up. Pure. */

import type { Listing } from "./types";

/** Gap kept between two pins, in px. */
const GAP = 3;
export const PILL_H = 28;
const COUNT_D = 32;
const DOT_D = 22;
interface Box {
  x0: number;
  y0: number;
  x1: number;
  y1: number;
}

export interface Group {
  /** the home the group is drawn at */
  anchor: Listing;
  members: Listing[];
  x: number;
  y: number;
}

/** A stable shuffle, so which homes get a pill doesn't change as the map moves. */
function rank(id: string): number {
  let h = 2166136261;
  for (let i = 0; i < id.length; i++) h = Math.imul(h ^ id.charCodeAt(i), 16777619);
  return h >>> 0;
}

export const pillWidth = (text: string | null): number => (text ? Math.round(text.length * 7.2) + 20 : DOT_D);

const overlap = (a: Box, b: Box): boolean => a.x0 < b.x1 + GAP && b.x0 < a.x1 + GAP && a.y0 < b.y1 + GAP && b.y0 < a.y1 + GAP;

/**
 * Which pins to draw for homes at these screen positions. Greedy: a home whose pill would
 * overlap one already placed joins that one's group. The picked home always keeps its own pill.
 * If that still leaves more than `max` pins, everything is packed more loosely and tried again.
 */
export function groupPins(homes: { home: Listing; x: number; y: number; text: string | null }[], picked: string | null, max: number): Group[] {
  const order = [...homes].sort((a, b) => Number(b.home.id === picked) - Number(a.home.id === picked) || rank(a.home.id) - rank(b.home.id));
  for (let spread = 1; ; spread *= 1.6) {
    const placed: (Group & { box: Box; fixed: boolean })[] = [];
    for (const c of order) {
      const w = pillWidth(c.text) * spread;
      const h = (c.text ? PILL_H : DOT_D) * spread;
      const box = { x0: c.x - w / 2, y0: c.y - h / 2, x1: c.x + w / 2, y1: c.y + h / 2 };
      const fixed = c.home.id === picked;
      const into = fixed ? undefined : placed.find((p) => !p.fixed && overlap(p.box, box));
      if (into) into.members.push(c.home);
      else placed.push({ anchor: c.home, members: [c.home], x: c.x, y: c.y, box, fixed });
    }
    if (placed.length <= max || spread > 8) return placed.map(({ anchor, members, x, y }) => ({ anchor, members, x, y }));
  }
}
