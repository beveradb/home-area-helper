import { useEffect, useMemo, useRef, useState } from "react";
import { COUNTRIES } from "../config";
import { countryOf, type RegionEntry } from "../data/region";
import { useApp } from "../state/store";
import { Icon } from "./Icon";

/**
 * The map beside "Where are you looking?" on a desktop, in two levels. First the countries of
 * North America and Europe: a country that is a region (Great Britain) is chosen by pressing it,
 * like its row in the list, and a country split into regions (the USA, `COUNTRIES` in config)
 * opens the second level, that country with its parts, where a published state is pressed to
 * choose it. Pressing anywhere else says there is no map there yet. The list is the way for a
 * keyboard, a screen reader and a phone (where the map pane is hidden during the question), so
 * the picture is hidden from assistive technology, and its "All countries" button is for a pointer.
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
  /** a country split into regions: its whole shape, and the view of its parts ([x0, y0, x1, y1]) */
  countries: Record<string, [string, [number, number, number, number]]>;
}

/** What `regionHover` holds when a whole country is pointed at: its rows light up together. */
export const countryHover = (code: string) => `country:${code}`;

/** Whether a row or shape for region `id` lights up when `hover` is pointed at. */
export function lit(hover: string | null, id: string): boolean {
  return !!hover && (hover === id || hover === countryHover(countryOf(id)));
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

/** The level the map opens at: the world, or, when changing from a state, that state's country. */
export function startLevel(now: string | null): string | null {
  return now && COUNTRIES[countryOf(now)] && now.includes("-") ? countryOf(now) : null;
}

const plural = (n: number, word: string) => `${n} ${word}${n === 1 ? "" : "s"}`;

/** The view eased from where it was to where it is going (a level changed), or set at once. */
function useEased(target: [number, number, number, number] | null, level: string | null) {
  const [view, setView] = useState(target);
  const from = useRef(target);
  const last = useRef(level);
  useEffect(() => {
    if (!target) return;
    const start = from.current;
    const moved = last.current !== level;
    last.current = level;
    const still = typeof window.matchMedia !== "function" || window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (!moved || !start || still || typeof requestAnimationFrame !== "function") {
      from.current = target;
      setView(target);
      return;
    }
    const t0 = performance.now();
    const ms = 450;
    let raf = 0;
    const step = (t: number) => {
      const k = Math.min(1, (t - t0) / ms);
      const e = 1 - Math.pow(2, -10 * k); // ease-out (exponential)
      const v = start.map((a, i) => a + (target[i] - a) * (k === 1 ? 1 : e)) as [number, number, number, number];
      from.current = v;
      setView(v);
      if (k < 1) raf = requestAnimationFrame(step);
    };
    raf = requestAnimationFrame(step);
    return () => cancelAnimationFrame(raf);
    // a new array each render: compare by value
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [target?.join(" "), level]);
  return view;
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
  // null: the world's countries; a country code: that country's parts
  const [level, setLevel] = useState<string | null>(() => startLevel(now));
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

  const go = (to: string | null) => {
    setNote(null);
    setHover(null);
    setLevel(to);
  };

  // a country split into regions, with at least one published: drawn whole at the first level
  const split = useMemo(
    () => (data ? Object.keys(data.countries).filter((c) => COUNTRIES[c] && regions.some((r) => r.id.includes("-") && countryOf(r.id) === c)) : []),
    [data, regions],
  );
  // states away from the country's shape (Alaska): not in it at the first level, so drawn there
  // on their own, as land (saying so when pressed) or, once published, as a region
  const apart = useMemo(() => {
    const us = data?.countries.us?.[1];
    if (!data || !us) return new Set<string>();
    const out = Object.entries(data.states).filter(([, [, d]]) => {
      const [x0, y0, x1, y1] = pathBounds(d);
      return x1 < us[0] || x0 > us[2] || y1 < us[1] || y0 > us[3];
    });
    return new Set(out.map(([abbr]) => `us-${abbr.toLowerCase()}`));
  }, [data]);
  // the regions drawn at this level: whole countries at the first, the country's parts at the second
  const shown = useMemo(() => {
    if (!data) return [];
    const here = regions.filter((r) => (level ? r.id.includes("-") && countryOf(r.id) === level : !split.includes(countryOf(r.id)) || apart.has(r.id)));
    return here.map((r) => ({ r, d: shapeFor(data, r.id) })).filter((x): x is { r: RegionEntry; d: string } => !!x.d);
  }, [data, regions, level, split, apart]);
  const covered = useMemo(() => new Set(shown.map((x) => x.r.id)), [shown]);
  const target = useMemo(() => {
    if (!data) return null;
    const [cx0, cy0, cx1, cy1] = level ? (data.countries[level]?.[1] ?? data.bounds) : [0, 0, 0, 0];
    // the second level: the country's view, and any published state away from it (Alaska)
    const frames: [number, number, number, number][] = level
      ? [[cx0, cy0, cx1, cy1], ...shown.filter((x) => apart.has(x.r.id)).map((x) => pathBounds(x.d))]
      : [...shown.map((x) => pathBounds(x.d)), ...split.map((c) => data.countries[c][1])];
    return frameFor(data, frames, aspect);
  }, [data, shown, split, apart, level, aspect]);
  const view = useEased(target, level);

  const hoverRegion = regions.find((r) => r.id === hover);
  const hoverCountry = hover?.startsWith("country:") ? hover.slice(8) : null;
  const count = (c: string) => regions.filter((r) => r.id.includes("-") && countryOf(r.id) === c).length;
  const part = level ? COUNTRIES[level]?.part : null;
  // (no "colour"/"color": the question comes before a region, so before its spelling)
  const caption = hoverRegion
    ? hoverRegion.name
    : hoverCountry && COUNTRIES[hoverCountry]
      ? `${COUNTRIES[hoverCountry].name}: maps of ${plural(count(hoverCountry), COUNTRIES[hoverCountry].part)}`
      : note
        ? `No map of ${note} yet`
        : `Press a highlighted ${part ?? "place"} to start there`;

  return (
    <div className="overview" ref={box} aria-hidden="true" data-level={level ?? "world"} onMouseLeave={() => setHover(null)}>
      {data && view && (
        <svg viewBox={view.join(" ")} preserveAspectRatio="xMidYMid meet" className="overview-map">
          <rect x={view[0]} y={view[1]} width={view[2]} height={view[3]} className="overview-sea" onClick={() => setNote(null)} />
          {data.land.map(([name, d]) => (
            <path key={name} d={d} className="overview-land" onClick={() => setNote(name)} />
          ))}
          {/* a split country: one shape at the first level, its parts at its own */}
          {Object.entries(data.countries).map(([c, [d]]) =>
            c === level ? null : split.includes(c) ? (
              <path
                key={c}
                d={d}
                className="overview-region"
                data-country={c}
                data-hover={hover && (hover === countryHover(c) || (hoverRegion && countryOf(hoverRegion.id) === c)) ? "1" : undefined}
                data-now={now && countryOf(now) === c ? "1" : undefined}
                onMouseEnter={() => setHover(countryHover(c))}
                onMouseLeave={() => setHover(null)}
                onClick={() => go(c)}
              />
            ) : (
              <path key={c} d={d} className="overview-land" onClick={() => setNote(COUNTRIES[c]?.name ?? c.toUpperCase())} />
            ),
          )}
          {!level &&
            Object.entries(data.states).map(([abbr, [name, d]]) =>
              apart.has(`us-${abbr.toLowerCase()}`) && !covered.has(`us-${abbr.toLowerCase()}`) ? <path key={abbr} d={d} className="overview-land" onClick={() => setNote(name)} /> : null,
            )}
          {level === "us" &&
            Object.entries(data.states).map(([abbr, [name, d]]) =>
              covered.has(`us-${abbr.toLowerCase()}`) ? null : <path key={abbr} d={d} className="overview-land" onClick={() => setNote(name)} />,
            )}
          {shown.map(({ r, d }) => (
            <path
              key={r.id}
              d={d}
              className="overview-region"
              data-hover={lit(hover, r.id) ? "1" : undefined}
              data-now={now === r.id ? "1" : undefined}
              data-region={r.id}
              onMouseEnter={() => setHover(r.id)}
              onMouseLeave={() => setHover(null)}
              onClick={() => void choose(r.id)}
            />
          ))}
        </svg>
      )}
      <div className="overview-bar">
        {level && (
          // for a pointer only: the list beside the map is the keyboard's way, and has every region
          <button type="button" className="overview-back" tabIndex={-1} onClick={() => go(null)}>
            <Icon name="back" />
            All countries
          </button>
        )}
        <p className="overview-caption">{caption}</p>
      </div>
    </div>
  );
}
