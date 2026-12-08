import { type MouseEvent, type PointerEvent, type ReactElement, useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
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
 * the picture is hidden from assistive technology, and its "All countries" button is for a pointer
 * (the list has its own). The level is the store's `regionLevel`: the list beside it shows the same.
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

/** A path's rings: each starts with an absolute move. */
export function rings(d: string): string[] {
  return d.split(/(?=M)/).filter((r) => r.trim());
}

/**
 * A shape less any ring across the antimeridian from its biggest one. Alaska's westernmost
 * Aleutians are drawn at the far east of the map, beside Russia: framing them made the view of
 * the United States the whole world, and they don't belong in Alaska's inset.
 */
export function mainPath(d: string, units = 10): string {
  const rs = rings(d);
  if (rs.length < 2) return d;
  const b = rs.map(pathBounds);
  const size = ([x0, y0, x1, y1]: number[]) => (x1 - x0) * (y1 - y0);
  const big = b.reduce((best, r, i) => (size(r) > size(b[best]) ? i : best), 0);
  const cx = (b[big][0] + b[big][2]) / 2;
  return rs.filter((_, i) => Math.abs((b[i][0] + b[i][2]) / 2 - cx) <= 180 * units).join("");
}

/** The bounds of a shape as it is seen: without rings across the antimeridian (`mainPath`). */
export const frameBounds = (d: string, units = 10) => pathBounds(mainPath(d, units));

/** [x, y, width, height] in map units, as an svg viewBox. */
export type View = [number, number, number, number];

/** How far in the map can be zoomed, against the level's own view. */
export const MAX_ZOOM = 16;

const clamp = (v: number, lo: number, hi: number) => Math.min(Math.max(v, lo), hi);

/** The map point under a screen point, for an svg drawn with "xMidYMid meet". */
export function toMap(v: View, rect: { left: number; top: number; width: number; height: number }, x: number, y: number): [number, number] {
  const k = Math.max(v[2] / (rect.width || 1), v[3] / (rect.height || 1));
  return [v[0] - (rect.width * k - v[2]) / 2 + (x - rect.left) * k, v[1] - (rect.height * k - v[3]) / 2 + (y - rect.top) * k];
}

/** `v` moved back inside `home` (the level's view): zooming never shows more than it. */
export function within(v: View, home: View): View {
  return [clamp(v[0], home[0], home[0] + home[2] - v[2]), clamp(v[1], home[1], home[1] + home[3] - v[3]), v[2], v[3]];
}

/**
 * `v` zoomed by `f` (below 1 is in) about the map point `p`, which stays under the pointer;
 * between `home` and MAX_ZOOM times closer. Null when it is back at `home`.
 */
export function zoomView(v: View, home: View, f: number, p: [number, number]): View | null {
  const w = clamp(v[2] * f, home[2] / MAX_ZOOM, home[2]);
  if (w >= home[2] * 0.999) return null;
  const k = w / v[2];
  return within([p[0] - (p[0] - v[0]) * k, p[1] - (p[1] - v[1]) * k, w, v[3] * k], home);
}

/**
 * Where a state away from the country (Alaska, Hawaii) is drawn at the country's level: in the
 * sea to its west, smaller, Alaska above Hawaii, as on most maps of the United States. Returns
 * the svg transform and the box it fills, or null for any other state.
 */
export function insetFor(country: [number, number, number, number], abbr: string, d: string, units = 10): { transform: string; box: View } | null {
  const slot = abbr === "AK" ? { width: 0.3, top: 0 } : abbr === "HI" ? { width: 0.14, top: 0.68 } : null;
  if (!slot) return null;
  const [cx0, cy0, cx1, cy1] = country;
  const [W, H] = [cx1 - cx0, cy1 - cy0];
  const [bx0, by0, bx1, by1] = frameBounds(d, units);
  const s = (slot.width * W) / (bx1 - bx0 || 1);
  const [w, h] = [(bx1 - bx0) * s, (by1 - by0) * s];
  const [x, y] = [cx0 - 0.04 * W - w, cy0 + slot.top * H];
  return { transform: `translate(${x} ${y}) scale(${s}) translate(${-bx0} ${-by0})`, box: [x, y, w, h] };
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

const plural = (n: number, word: string) => `${n} ${word}${n === 1 ? "" : "s"}`;

/** The view eased from where it was to where it is going (a level changed), or set at once. */
function useEased(target: [number, number, number, number] | null, level: string | null, seen?: () => View | null) {
  const [view, setView] = useState(target);
  const from = useRef(target);
  const last = useRef(level);
  useEffect(() => {
    if (!target) return;
    const moved = last.current !== level;
    // a new level eases from what was on screen, zoomed or not
    const start = (moved && seen?.()) || from.current;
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
  // the view zoomed in by a wheel, a pinch, a drag or the buttons (null: the level's own view)
  const [zoom, setZoom] = useState<View | null>(null);
  const hover = useApp((s) => s.regionHover);
  const setHover = (id: string | null) => useApp.setState({ regionHover: id });
  const choose = useApp((s) => s.chooseRegion);
  // when changing region, the one you're in now
  const now = useApp((s) => (s.regionAsk?.from === "change" && s.manifest ? s.regionId : null));
  // null: the world's countries; a country code: that country's parts (shared with the list)
  const level = useApp((s) => s.regionLevel);
  const setLevel = useApp((s) => s.setRegionLevel);
  const box = useRef<HTMLDivElement>(null);
  const svg = useRef<SVGSVGElement>(null);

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
    setLevel(to);
  };
  // the list can change the level too: a note about the other level's land goes
  useEffect(() => setNote(null), [level]);

  // a country split into regions, with at least one published: drawn whole at the first level
  const split = useMemo(
    () => (data ? Object.keys(data.countries).filter((c) => COUNTRIES[c] && regions.some((r) => r.id.includes("-") && countryOf(r.id) === c)) : []),
    [data, regions],
  );
  // states away from the country's shape (Alaska): not in it at the first level, so drawn there
  // on their own, as land (saying so when pressed) or, once published, as a region; at the
  // country's level they are drawn small, in the sea beside it (`insetFor`)
  const apart = useMemo(() => {
    const us = data?.countries.us?.[1];
    if (!data || !us) return new Set<string>();
    const out = Object.entries(data.states).filter(([, [, d]]) => {
      const [x0, y0, x1, y1] = frameBounds(d, data.units);
      return x1 < us[0] || x0 > us[2] || y1 < us[1] || y0 > us[3];
    });
    return new Set(out.map(([abbr]) => `us-${abbr.toLowerCase()}`));
  }, [data]);
  const insets = useMemo(() => {
    const out = new Map<string, { transform: string; box: View; d: string }>();
    const us = data?.countries.us?.[1];
    if (!data || !us || level !== "us") return out;
    for (const [abbr, [, d]] of Object.entries(data.states)) {
      const id = `us-${abbr.toLowerCase()}`;
      const inset = apart.has(id) ? insetFor(us, abbr, d, data.units) : null;
      if (inset) out.set(id, { ...inset, d: mainPath(d, data.units) });
    }
    return out;
  }, [data, apart, level]);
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
    // the second level: the country's view, with its insets
    const frames: [number, number, number, number][] = level
      ? [[cx0, cy0, cx1, cy1], ...[...insets.values()].map(({ box: [x, y, w, h] }) => [x, y, x + w, y + h] as [number, number, number, number])]
      : [...shown.map((x) => frameBounds(x.d, data.units)), ...split.map((c) => data.countries[c][1])];
    return frameFor(data, frames, aspect);
  }, [data, shown, split, insets, level, aspect]);
  // wheel, drag and pinch, read through refs so the listeners see the view as it is now
  const live = useRef<{ view: View | null; home: View | null }>({ view: null, home: target });
  const eased = useEased(target, level, () => live.current.view);
  // a new level or a new pane starts from its own view (before paint: no frame of the old zoom)
  const targetKey = target?.join(" ");
  useLayoutEffect(() => setZoom(null), [level, targetKey]);
  const view = zoom ?? eased;
  live.current = { view, home: target };
  // events can come faster than renders (a pinch moves two fingers a frame): each reads the last
  const setZ = (next: View | null) => {
    live.current = { ...live.current, view: next ?? eased };
    setZoom(next);
  };
  const pointers = useRef(new Map<number, [number, number]>());
  const dragged = useRef(false);
  const start = useRef<[number, number] | null>(null);
  const rect = () => svg.current?.getBoundingClientRect();
  const zoomAt = (f: number, x?: number, y?: number) => {
    const { view: v, home } = live.current;
    const r = rect();
    if (!v || !home || !r) return;
    const p = x === undefined || y === undefined ? ([v[0] + v[2] / 2, v[1] + v[3] / 2] as [number, number]) : toMap(v, r, x, y);
    const next = zoomView(v, home, f, p);
    setZ(next);
    return next?.join(" ") !== v.join(" ");
  };
  useEffect(() => {
    const el = svg.current;
    if (!el) return;
    // not passive: the wheel zooms the map rather than scrolling the page
    const onWheel = (e: WheelEvent) => {
      e.preventDefault();
      const lines = e.deltaMode === 1 ? 16 : e.deltaMode === 2 ? 400 : 1;
      zoomAt(Math.exp(clamp(e.deltaY * lines, -200, 200) * 0.0015), e.clientX, e.clientY);
    };
    el.addEventListener("wheel", onWheel, { passive: false });
    return () => el.removeEventListener("wheel", onWheel);
    // eslint-disable-next-line react-hooks/exhaustive-deps
    // the svg is drawn once there is data and a view
  }, [!!(data && view)]);
  const onPointerDown = (e: PointerEvent<SVGSVGElement>) => {
    // the main button only: a right or ctrl-click opens a menu, and its pointerup may never come
    if (e.pointerType === "mouse" && e.button !== 0) return;
    pointers.current.set(e.pointerId, [e.clientX, e.clientY]);
    if (pointers.current.size === 1) {
      dragged.current = false;
      start.current = [e.clientX, e.clientY];
    }
  };
  const onPointerMove = (e: PointerEvent<SVGSVGElement>) => {
    const ps = pointers.current;
    const was = ps.get(e.pointerId);
    if (!was) return;
    // a mouse let go somewhere we didn't hear about
    if (e.pointerType === "mouse" && !(e.buttons & 1)) {
      ps.delete(e.pointerId);
      return;
    }
    const before = [...ps.values()];
    ps.set(e.pointerId, [e.clientX, e.clientY]);
    const { view: v, home } = live.current;
    const r = rect();
    if (!v || !home || !r) return;
    if (ps.size >= 2) {
      // a pinch: the distance between two fingers, about the point between them
      const after = [...ps.values()];
      const dist = (a: [number, number][]) => Math.hypot(a[0][0] - a[1][0], a[0][1] - a[1][1]) || 1;
      if (zoomAt(dist(before) / dist(after), (after[0][0] + after[1][0]) / 2, (after[0][1] + after[1][1]) / 2)) dragged.current = true;
      return;
    }
    // nothing to pan at the level's own view: a shaky press is still a press
    if (!zoom) return;
    const [sx, sy] = start.current ?? was;
    if (!dragged.current && Math.hypot(e.clientX - sx, e.clientY - sy) < 6) return;
    if (!dragged.current) {
      dragged.current = true;
      try {
        svg.current?.setPointerCapture?.(e.pointerId);
      } catch {
        /* the pointer is already gone */
      }
    }
    const k = Math.max(v[2] / (r.width || 1), v[3] / (r.height || 1));
    setZ(within([v[0] - (e.clientX - was[0]) * k, v[1] - (e.clientY - was[1]) * k, v[2], v[3]], home));
  };
  const onPointerEnd = (e: PointerEvent<SVGSVGElement>) => {
    pointers.current.delete(e.pointerId);
  };
  // a drag ends with a click on whatever is under it: that isn't a choice
  const onClickCapture = (e: MouseEvent) => {
    if (!dragged.current) return;
    dragged.current = false;
    e.stopPropagation();
    e.preventDefault();
  };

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
  const closest = !!zoom && !!target && zoom[2] <= (target[2] / MAX_ZOOM) * 1.001;

  // a state drawn at the country's level in its inset, or in place
  const placed = (id: string, d: string, el: (d: string) => ReactElement) => {
    const inset = insets.get(id);
    return inset ? (
      <g key={id} transform={inset.transform}>
        {el(inset.d)}
      </g>
    ) : (
      el(d)
    );
  };

  return (
    <div className="overview" ref={box} aria-hidden="true" data-level={level ?? "world"} data-zoomed={zoom ? "1" : undefined} onMouseLeave={() => setHover(null)}>
      {data && view && (
        <svg
          ref={svg}
          viewBox={view.join(" ")}
          preserveAspectRatio="xMidYMid meet"
          className="overview-map"
          onPointerDown={onPointerDown}
          onPointerMove={onPointerMove}
          onPointerUp={onPointerEnd}
          onPointerCancel={onPointerEnd}
          onLostPointerCapture={onPointerEnd}
          onPointerLeave={(e) => !svg.current?.hasPointerCapture?.(e.pointerId) && onPointerEnd(e)}
          onClickCapture={onClickCapture}
        >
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
          {/* the insets' frames: these states are drawn away from where they are */}
          {[...insets.values()].map(({ box: [x, y, w, h] }) => {
            const pad = 0.06 * Math.max(w, h);
            return <rect key={`${x} ${y}`} x={x - pad} y={y - pad} width={w + 2 * pad} height={h + 2 * pad} className="overview-inset" />;
          })}
          {level === "us" &&
            Object.entries(data.states).map(([abbr, [name, d]]) => {
              const id = `us-${abbr.toLowerCase()}`;
              return covered.has(id) ? null : placed(id, d, (dd) => <path key={abbr} d={dd} className="overview-land" onClick={() => setNote(name)} />);
            })}
          {shown.map(({ r, d }) =>
            placed(r.id, d, (dd) => (
              <path
                key={r.id}
                d={dd}
                className="overview-region"
                data-hover={lit(hover, r.id) ? "1" : undefined}
                data-now={now === r.id ? "1" : undefined}
                data-region={r.id}
                onMouseEnter={() => setHover(r.id)}
                onMouseLeave={() => setHover(null)}
                onClick={() => void choose(r.id)}
              />
            )),
          )}
        </svg>
      )}
      <div className="overview-bar">
        {level && (
          // for a pointer only: the list beside the map is the keyboard's way, with its own way back
          <button type="button" className="overview-back" tabIndex={-1} onClick={() => go(null)}>
            <Icon name="back" />
            All countries
          </button>
        )}
        <p className="overview-caption">{caption}</p>
      </div>
      {data && (
        // for a pointer too: small places (Luxembourg) are easier to press closer in
        <div className="overview-zoom">
          <button type="button" tabIndex={-1} aria-label="Zoom in" disabled={closest} onClick={() => zoomAt(0.5)}>
            <Icon name="plus" />
          </button>
          <button type="button" tabIndex={-1} aria-label="Zoom out" disabled={!zoom} onClick={() => zoomAt(2)}>
            <Icon name="minus" />
          </button>
        </div>
      )}
    </div>
  );
}
