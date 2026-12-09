/**
 * Where to pin each explanatory layer's label ("Drive · 20 min", "Ruled out") on the map:
 * on the shape's own edge, inside the visible map, each label pulled a different way from the
 * middle of the screen so they spread out instead of stacking. Works in screen pixels: the
 * caller projects the rings and turns the spot back into a map position.
 */
export type Px = [number, number];
/** pixels between the points tried along a side */
const STEP = 16;

export interface EdgeShape {
  id: string;
  /** outer rings, in screen pixels */
  rings: Px[][];
}

export interface PlaceOptions {
  width: number;
  height: number;
  /** a gap kept between a label and the map's edges */
  margin?: number;
  /** a label's box, to keep two from overlapping */
  box?: { w: number; h: number };
}

/** The way the k-th of n labels is pulled from the centre: first up, then round the clock. */
export function direction(k: number, n: number): Px {
  const a = -Math.PI / 2 + (k * 2 * Math.PI) / Math.max(1, n);
  return [Math.cos(a), Math.sin(a)];
}

/** One spot per shape (or null when none of its edge is in view), in screen pixels. */
export function placeEdgeLabels(shapes: EdgeShape[], o: PlaceOptions): Record<string, Px | null> {
  const box = o.box ?? { w: 150, h: 34 };
  // labels are centred on their spot, so keep the spot half a label in from each edge
  const mx = box.w / 2 + (o.margin ?? 8);
  const my = box.h / 2 + (o.margin ?? 8);
  const cx = o.width / 2;
  const cy = o.height / 2;
  const placed: Px[] = [];
  const out: Record<string, Px | null> = {};
  shapes.forEach((s, k) => {
    const [dx, dy] = direction(k, shapes.length);
    const inView: { p: Px; score: number }[] = [];
    const consider = (p: Px) => {
      if (p[0] < mx || p[1] < my || p[0] > o.width - mx || p[1] > o.height - my) return;
      inView.push({ p, score: (p[0] - cx) * dx + (p[1] - cy) * dy });
    };
    // along each side, not just at corners: a long straight side can cross the screen
    for (const ring of s.rings)
      for (let i = 1; i < ring.length; i++) {
        const [a, b] = [ring[i - 1], ring[i]];
        const steps = Math.min(200, Math.ceil(Math.hypot(b[0] - a[0], b[1] - a[1]) / STEP));
        for (let j = 0; j < steps; j++) consider([a[0] + ((b[0] - a[0]) * j) / steps, a[1] + ((b[1] - a[1]) * j) / steps]);
      }
    inView.sort((a, b) => b.score - a.score);
    const clear = (p: Px) => placed.every((q) => Math.abs(q[0] - p[0]) > box.w || Math.abs(q[1] - p[1]) > box.h);
    const spot = inView.find((c) => clear(c.p))?.p ?? null;
    if (spot) placed.push(spot);
    out[s.id] = spot;
  });
  return out;
}
