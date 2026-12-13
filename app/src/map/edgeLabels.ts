/**
 * Where to pin each explanatory layer's label ("Drive · 20 min", "Ruled out") on the map:
 * on the shape's own edge, inside the visible map, each label pulled a different way from the
 * middle of the screen so they spread out instead of stacking. Works in screen pixels: the
 * caller projects the rings and turns the spot back into a map position.
 */
export type Px = [number, number];
/** pixels between the points tried along a side */
const STEP = 16;
/** a part of a shape at least this share of its biggest part's size can carry the label */
const BIG_PART = 0.3;

export interface EdgeShape {
  id: string;
  /** outer rings, in screen pixels */
  rings: Px[][];
  /** this label's own size, when known (a place's name makes some twice as wide as others) */
  box?: { w: number; h: number };
}

export interface PlaceOptions {
  width: number;
  height: number;
  /** a gap kept between a label and the map's edges */
  margin?: number;
  /** a label's box, to keep two from overlapping */
  box?: { w: number; h: number };
  /** parts of the map covered by something else (a sheet), or that a label must not hide (a pin), in the same pixels */
  avoid?: Box | Box[] | null;
}

export interface Box {
  x0: number;
  y0: number;
  x1: number;
  y1: number;
}

/** The part of segment a→b inside the box, as fractions along it (Liang–Barsky), or null. */
function clip(a: Px, b: Px, x0: number, y0: number, x1: number, y1: number): [number, number] | null {
  const dx = b[0] - a[0];
  const dy = b[1] - a[1];
  let t0 = 0;
  let t1 = 1;
  for (const [p, q] of [
    [-dx, a[0] - x0],
    [dx, x1 - a[0]],
    [-dy, a[1] - y0],
    [dy, y1 - a[1]],
  ]) {
    if (p === 0) {
      if (q < 0) return null;
      continue;
    }
    const r = q / p;
    if (p < 0) t0 = Math.max(t0, r);
    else t1 = Math.min(t1, r);
    if (t0 > t1) return null;
  }
  return [t0, t1];
}

/** The way the k-th of n labels is pulled from the centre: first up, then round the clock. */
export function direction(k: number, n: number): Px {
  const a = -Math.PI / 2 + (k * 2 * Math.PI) / Math.max(1, n);
  return [Math.cos(a), Math.sin(a)];
}

/** One spot per shape (or null when none of its edge is in view), in screen pixels. */
export function placeEdgeLabels(shapes: EdgeShape[], o: PlaceOptions): Record<string, Px | null> {
  const fallback = o.box ?? { w: 150, h: 34 };
  const cx = o.width / 2;
  const cy = o.height / 2;
  const placed: { p: Px; box: { w: number; h: number } }[] = [];
  const out: Record<string, Px | null> = {};
  shapes.forEach((s, k) => {
    const box = s.box ?? fallback;
    // labels are centred on their spot, so keep the spot half a label in from each edge
    const mx = box.w / 2 + (o.margin ?? 8);
    const my = box.h / 2 + (o.margin ?? 8);
    const [dx, dy] = direction(k, shapes.length);
    const inView: { p: Px; score: number }[] = [];
    const avoid = o.avoid ? (Array.isArray(o.avoid) ? o.avoid : [o.avoid]) : [];
    const consider = (p: Px) => {
      // centred on its spot, a label must clear whatever covers the map, and every pin
      if (avoid.some((av) => p[0] > av.x0 - box.w / 2 && p[0] < av.x1 + box.w / 2 && p[1] > av.y0 - box.h / 2 && p[1] < av.y1 + box.h / 2)) return;
      inView.push({ p, score: (p[0] - cx) * dx + (p[1] - cy) * dy });
    };
    // the shape's big parts only: a reach is often one large area and many small islands
    // (the streets round each far-off station), and a label on an island explains little
    const size = (ring: Px[]) => {
      let [x0, y0, x1, y1] = [Infinity, Infinity, -Infinity, -Infinity];
      for (const [x, y] of ring) [x0, y0, x1, y1] = [Math.min(x0, x), Math.min(y0, y), Math.max(x1, x), Math.max(y1, y)];
      return Math.hypot(x1 - x0, y1 - y0);
    };
    const sizes = s.rings.map(size);
    const biggest = Math.max(0, ...sizes);
    const rings = s.rings.filter((_, i) => sizes[i] >= biggest * BIG_PART);
    // along each side, not just at corners, and only the part of it on screen: a long straight
    // side (a box, or any side when zoomed in) can cross the screen with both ends off it
    for (const ring of rings)
      for (let i = 1; i < ring.length; i++) {
        const [a, b] = [ring[i - 1], ring[i]];
        const part = clip(a, b, mx, my, o.width - mx, o.height - my);
        if (!part) continue;
        const len = Math.hypot(b[0] - a[0], b[1] - a[1]) * (part[1] - part[0]);
        const steps = Math.max(1, Math.ceil(len / STEP));
        for (let j = 0; j <= steps; j++) {
          const f = part[0] + ((part[1] - part[0]) * j) / steps;
          consider([a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f]);
        }
      }
    inView.sort((a, b) => b.score - a.score);
    // two labels clear each other by half of each one's size, plus a little air
    const clear = (p: Px) => placed.every((q) => Math.abs(q.p[0] - p[0]) > (q.box.w + box.w) / 2 + 4 || Math.abs(q.p[1] - p[1]) > (q.box.h + box.h) / 2 + 4);
    const spot = inView.find((c) => clear(c.p))?.p ?? null;
    if (spot) placed.push({ p: spot, box });
    out[s.id] = spot;
  });
  return out;
}
