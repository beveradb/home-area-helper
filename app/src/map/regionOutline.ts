/**
 * The region's own outline on its map (the state, or Great Britain): a quiet ink line, so a map
 * with no answer yet still says where the region is. It fades out as you zoom in: the job is
 * orientation, not a border to measure by. Nothing outside it is dimmed: each region's map
 * reaches about 30 miles past its line, and an answer can be there.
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

export interface Outline {
  line: GeoJSON.FeatureCollection;
}

const close = (r: Ring): Ring => [...r, r[0]];

/** Every ring (outer pieces, lakes and enclaves alike) as one line feature. */
export function outlineFrom(rings: Ring[]): Outline | null {
  if (!rings.length) return null;
  return { line: { type: "FeatureCollection", features: [{ type: "Feature", properties: {}, geometry: { type: "MultiLineString", coordinates: rings.map(close) } }] } };
}

const FILES = import.meta.glob<{ rings: number[][] }>("../data/outlines/*.json", { import: "default" });

/** Whether a region has an outline file (its key in "Why these areas?" shows only then). */
export const hasOutline = (id: string) => `../data/outlines/${id}.json` in FILES;

/** The region's outline, or null when there is no file for it. */
export async function regionOutline(id: string): Promise<Outline | null> {
  const load = FILES[`../data/outlines/${id}.json`];
  return load ? outlineFrom(decodeRings((await load()).rings)) : null;
}
