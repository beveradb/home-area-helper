import { useEffect, useMemo, useRef, useState } from "react";
import type { RegionEntry } from "../data/region";
import { useApp } from "../state/store";

/**
 * The map beside "Where are you looking?" on a desktop: the land of North America and Europe,
 * with every published region drawn in the action colour. Pressing a region chooses it, like its
 * row in the list; pressing anywhere else says there is no map there yet. The list is the way
 * for a keyboard, a screen reader and a phone (where the map pane is hidden during the question),
 * so the picture is hidden from assistive technology.
 *
 * Drawn from `data/overview-map.json` (pipeline/scripts/make_overview_map.py: Natural Earth and
 * Census outlines, bundled; nothing is fetched from anywhere), loaded only when it is shown.
 */
export interface OverviewData {
  units: number;
  bounds: [number, number, number, number];
  land: [string, string][];
  states: Record<string, [string, string]>;
  regions: Record<string, string>;
}

/** Map units for a longitude and latitude (the projection the pipeline drew the shapes in). */
export function project(lon: number, lat: number, units = 10): [number, number] {
  const phi = (Math.max(-85, Math.min(85, lat)) * Math.PI) / 180;
  const y = (Math.log(Math.tan(Math.PI / 4 + phi / 2)) * 180) / Math.PI;
  return [lon * units, -y * units];
}

/** A region's shape: its own (Great Britain), or its state's ("us-tx" is Texas). */
export function shapeFor(data: OverviewData, id: string): string | undefined {
  if (data.regions[id]) return data.regions[id];
  const m = /^us-([a-z]{2})$/.exec(id);
  return m ? data.states[m[1].toUpperCase()]?.[1] : undefined;
}

/** The bounds of a path the pipeline wrote (an absolute move, then relative lines): [x0, y0, x1, y1]. */
export function pathBounds(d: string): [number, number, number, number] {
  let [x0, y0, x1, y1] = [Infinity, Infinity, -Infinity, -Infinity];
  let [x, y] = [0, 0];
  for (const m of d.matchAll(/([MlLz])\s*(-?\d+(?:\.\d+)?)?\s*(-?\d+(?:\.\d+)?)?/g)) {
    const [, c, a, b] = m;
    if (c === "z") continue;
    if (c === "l") [x, y] = [x + Number(a), y + Number(b)];
    else [x, y] = [Number(a), Number(b)];
    [x0, y0, x1, y1] = [Math.min(x0, x), Math.min(y0, y), Math.max(x1, x), Math.max(y1, y)];
  }
  return [x0, y0, x1, y1];
}

/**
 * The view: every region's shape with room round it, widened to the pane's shape so nothing is
 * cut off and no edge is empty. Given shapes' bounds in map units; returns [x, y, width, height].
 */
export function frameFor(data: OverviewData, shapes: [number, number, number, number][], aspect: number): [number, number, number, number] {
  let [x0, y0, x1, y1] = [Infinity, Infinity, -Infinity, -Infinity];
  for (const [ax, ay, bx, by] of shapes) [x0, y0, x1, y1] = [Math.min(x0, ax), Math.min(y0, ay), Math.max(x1, bx), Math.max(y1, by)];
  if (!Number.isFinite(x0)) [x0, y0, x1, y1] = data.bounds;
  // room round the regions: a tenth of their span, and never closer than about 4 degrees, so the
  // regions are as big as they can be (South Carolina was a 31 px target with a fifth)
  const pad = Math.max(0.1 * Math.max(x1 - x0, y1 - y0), 4 * data.units);
  [x0, y0, x1, y1] = [x0 - pad, y0 - pad, x1 + pad, y1 + pad];
  let [w, h] = [x1 - x0, y1 - y0];
  const a = Math.max(0.3, aspect || 1.4);
  if (w / h < a) {
    const grow = h * a - w;
    [x0, w] = [x0 - grow / 2, h * a];
  } else {
    const grow = w / a - h;
    [y0, h] = [y0 - grow / 2, w / a];
  }
  // keep to the land the file has: shift back inside its bounds where the view fits in them
  const [bx0, by0, bx1, by1] = data.bounds;
  if (w <= bx1 - bx0) x0 = Math.min(Math.max(x0, bx0), bx1 - w);
  if (h <= by1 - by0) y0 = Math.min(Math.max(y0, by0), by1 - h);
  return [x0, y0, w, h];
}

export function OverviewMap({ regions }: { regions: RegionEntry[] }) {
  const [data, setData] = useState<OverviewData | null>(null);
  const [aspect, setAspect] = useState(1.4);
  const [note, setNote] = useState<string | null>(null);
  const hover = useApp((s) => s.regionHover);
  const setHover = (id: string | null) => useApp.setState({ regionHover: id });
  const choose = useApp((s) => s.chooseRegion);
  // when changing region, the one you're in now
  const now = useApp((s) => (s.regionAsk?.from === "change" && s.manifest ? s.regionId : null));
  const box = useRef<HTMLDivElement>(null);

  // pressing a shape closes the question with the pointer still on it: no mouseleave comes
  useEffect(() => () => useApp.setState({ regionHover: null }), []);

  useEffect(() => {
    let live = true;
    void import("../data/overview-map.json").then((m) => live && setData(m.default as unknown as OverviewData));
    return () => {
      live = false;
    };
  }, []);

  useEffect(() => {
    const el = box.current;
    if (!el || typeof ResizeObserver === "undefined") return;
    const ro = new ResizeObserver(() => el.clientHeight && setAspect(el.clientWidth / el.clientHeight));
    ro.observe(el);
    return () => ro.disconnect();
  }, []);

  const shown = useMemo(() => (data ? regions.map((r) => ({ r, d: shapeFor(data, r.id) })).filter((x): x is { r: RegionEntry; d: string } => !!x.d) : []), [data, regions]);
  const covered = useMemo(() => new Set(shown.map((x) => x.r.id)), [shown]);
  const bounds = useMemo(() => shown.map((x) => pathBounds(x.d)), [shown]);
  const view = data ? frameFor(data, bounds, aspect) : null;
  const hoverName = regions.find((r) => r.id === hover)?.name;
  // (no "colour"/"color": the question comes before a region, so before its spelling)
  const caption = hoverName ? hoverName : note ? `No map of ${note} yet` : "Press a highlighted place to start there";

  return (
    <div className="overview" ref={box} aria-hidden="true" onMouseLeave={() => setHover(null)}>
      {data && view && (
        <svg viewBox={view.join(" ")} preserveAspectRatio="xMidYMid meet" className="overview-map">
          <rect x={view[0]} y={view[1]} width={view[2]} height={view[3]} className="overview-sea" onClick={() => setNote(null)} />
          {data.land.map(([name, d]) => (
            <path key={name} d={d} className="overview-land" onClick={() => setNote(name)} />
          ))}
          {Object.entries(data.states).map(([abbr, [name, d]]) =>
            covered.has(`us-${abbr.toLowerCase()}`) ? null : <path key={abbr} d={d} className="overview-land" onClick={() => setNote(name)} />,
          )}
          {shown.map(({ r, d }) => (
            <path
              key={r.id}
              d={d}
              className="overview-region"
              data-hover={hover === r.id ? "1" : undefined}
              data-now={now === r.id ? "1" : undefined}
              data-region={r.id}
              onMouseEnter={() => setHover(r.id)}
              onMouseLeave={() => setHover(null)}
              onClick={() => void choose(r.id)}
            />
          ))}
        </svg>
      )}
      <p className="overview-caption">{caption}</p>
    </div>
  );
}
