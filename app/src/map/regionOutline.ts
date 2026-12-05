/**
 * The region's own outline on its map (the state, or Great Britain): a quiet ink line, and the
 * world outside it dimmed a shade, so a map with no answer yet still says where the region is.
 * Both fade out as you zoom in: the job is orientation, not a border to measure by.
 *
 * Each region's outline is its own small file (`data/outlines/<id>.json`, from
 * `pipeline/scripts/make_overview_map.py`: Census state outlines and Natural Earth, simplified to
 * about 300 m), bundled and loaded only with that region. A region without one has no outline.
 */

type Ring = [number, number][];

/** `{"rings": [[x0, y0, dx, dy, ...], ...]}` in whole thousandths of a degree, back to [lon, lat]. */
export function decodeRings(rings: number[][]): Ring[] {
  return rings.map((flat) => {
    const out: Ring = [];
    let [x, y] = [0, 0];
    for (let i = 0; i + 1 < flat.length; i += 2) {
      [x, y] = i === 0 ? [flat[0], flat[1]] : [x + flat[i], y + flat[i + 1]];
      out.push([x / 1000, y / 1000]);
    }
    return out;
  });
}

function inside([px, py]: [number, number], ring: Ring): boolean {
  let hit = false;
  for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
    const [xi, yi] = ring[i];
    const [xj, yj] = ring[j];
    if (yi > py !== yj > py && px < ((xj - xi) * (py - yi)) / (yj - yi) + xi) hit = !hit;
  }
  return hit;
}

const close = (r: Ring): Ring => [...r, r[0]];

/** Twice the signed area: positive when the ring runs anticlockwise (longitude east, latitude north). */
export function signedArea(r: Ring): number {
  let a = 0;
  for (let i = 0, j = r.length - 1; i < r.length; j = i++) a += (r[j][0] - r[i][0]) * (r[j][1] + r[i][1]);
  return a;
}

/** A hole winds clockwise against the anticlockwise world (MapLibre reads a ring wound like the outer one as another polygon). */
const clockwise = (r: Ring): Ring => (signedArea(r) > 0 ? [...r].reverse() : r);

export interface Outline {
  line: GeoJSON.FeatureCollection;
  mask: GeoJSON.FeatureCollection;
}

/**
 * The outline (every ring, as a line) and the mask (the world with the region's pieces cut
 * out). A ring inside another is a lake or an enclave: drawn as a line, not cut from the mask.
 */
export function outlineFrom(rings: Ring[]): Outline | null {
  if (!rings.length) return null;
  const outer = rings.filter((r, i) => !rings.some((o, j) => j !== i && inside(r[0], o)));
  const world: Ring = [
    [-180, -85],
    [180, -85],
    [180, 85],
    [-180, 85],
  ];
  return {
    line: { type: "FeatureCollection", features: [{ type: "Feature", properties: {}, geometry: { type: "MultiLineString", coordinates: rings.map(close) } }] },
    mask: { type: "FeatureCollection", features: [{ type: "Feature", properties: {}, geometry: { type: "Polygon", coordinates: [close(world), ...outer.map((r) => close(clockwise(r)))] } }] },
  };
}

const FILES = import.meta.glob<{ rings: number[][] }>("../data/outlines/*.json", { import: "default" });

/** The region's outline, or null when there is no file for it. */
export async function regionOutline(id: string): Promise<Outline | null> {
  const load = FILES[`../data/outlines/${id}.json`];
  return load ? outlineFrom(decodeRings((await load()).rings)) : null;
}
