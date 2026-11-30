/**
 * Homes drawn on the map. Each is a real button (so it can be reached by keyboard and has a
 * name), but there are never more buttons than fit: where price pills would overlap, the homes
 * are gathered into one round count that zooms in when pressed.
 */

import * as maplibregl from "maplibre-gl";
import type { Map as MLMap } from "maplibre-gl";
import type { Phrases } from "../words";
import { homeName, homesCount, pinText, sortHomes } from "./format";
import type { Attribution, Listing } from "./types";

/** Gap kept between two pins, in px. */
const GAP = 3;
const PILL_H = 28;
const COUNT_D = 32;
const DOT_D = 22;
/** At this zoom a count that is pressed opens its homes rather than zooming further. */
const OPEN_ZOOM = 17.5;
/** Homes this close together on screen (px) share one spot: zooming won't part them. */
const SAME_SPOT_PX = 10;

const reduced = (): boolean => typeof matchMedia === "function" && matchMedia("(prefers-reduced-motion: reduce)").matches;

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

const pillWidth = (text: string | null): number => (text ? Math.round(text.length * 7.2) + 20 : DOT_D);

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

export class HomePins {
  private markers = new Map<string, maplibregl.Marker>();
  private homes: Listing[] = [];
  private picked: string | null = null;
  private hot: string | null = null;
  private credit: HTMLElement | null = null;
  private readonly relayout = () => this.layout();

  constructor(
    private readonly map: MLMap,
    private readonly opts: { words: Phrases; onPick(ids: string[]): void },
  ) {
    map.on("moveend", this.relayout);
    map.getContainer().classList.add("homes-on");
  }

  /** The homes to draw, the one whose card is open, and one to draw attention to (from the list). */
  set(homes: Listing[], picked: string | null, hot: string | null): void {
    const same = homes === this.homes && picked === this.picked;
    this.homes = homes;
    this.picked = picked;
    this.hot = hot;
    if (same) this.paint();
    else this.layout();
  }

  /** "Listings via Redfin" in the map's corner, wherever homes are drawn. */
  setCredit(a: Attribution | null): void {
    this.credit?.remove();
    this.credit = null;
    if (!a?.text) return;
    const box = document.createElement("div");
    box.className = "maplibregl-ctrl homes-credit";
    if (/^https:\/\//.test(a.url)) {
      const link = document.createElement("a");
      link.href = a.url;
      link.target = "_blank";
      link.rel = "noopener noreferrer";
      link.textContent = a.text;
      box.appendChild(link);
    } else box.textContent = a.text;
    this.map.getContainer().querySelector(".maplibregl-ctrl-bottom-left")?.appendChild(box);
    this.credit = box;
  }

  /** Put keyboard focus on a home's pin (or the count it has been gathered into). */
  focus(id: string): void {
    for (const [key, m] of this.markers) if (key.split("|").includes(id)) return m.getElement().focus();
  }

  destroy(): void {
    this.map.off("moveend", this.relayout);
    this.markers.forEach((m) => m.remove());
    this.markers.clear();
    this.setCredit(null);
    this.map.getContainer().classList.remove("homes-on");
  }

  private paint(): void {
    for (const [key, m] of this.markers) m.getElement().classList.toggle("hot", !!this.hot && key.split("|").includes(this.hot));
  }

  private press(g: Group): void {
    const { map } = this;
    if (g.members.length === 1) return this.opts.onPick([g.anchor.id]);
    const pts = g.members.map((m) => map.project([m.lon, m.lat]));
    const spread = Math.max(...pts.map((p) => Math.hypot(p.x - pts[0].x, p.y - pts[0].y)));
    // homes at one address (a building), or nowhere further to zoom: open them, cheapest first
    if (spread < SAME_SPOT_PX || map.getZoom() >= OPEN_ZOOM) return this.opts.onPick(sortHomes(g.members).map((m) => m.id));
    const b = new maplibregl.LngLatBounds([g.anchor.lon, g.anchor.lat], [g.anchor.lon, g.anchor.lat]);
    g.members.forEach((m) => b.extend([m.lon, m.lat]));
    const side = Math.min(map.getContainer().clientWidth, map.getContainer().clientHeight);
    map.fitBounds(b, { padding: Math.round(side * 0.22), maxZoom: 18, duration: reduced() ? 0 : 500 });
  }

  private layout(): void {
    const { map } = this;
    const w = this.opts.words;
    const size = map.getContainer();
    const margin = 40;
    const onScreen = this.homes
      .map((home) => ({ home, ...map.project([home.lon, home.lat]), text: pinText(home, w) }))
      .filter((p) => p.x > -margin && p.y > -margin && p.x < size.clientWidth + margin && p.y < size.clientHeight + margin);
    // roughly one pin per 64 x 44 px of map, so a phone never carries a desktop's worth
    const max = Math.max(12, Math.round((size.clientWidth * size.clientHeight) / 2800));
    const groups = groupPins(onScreen, this.picked, max);
    const seen = new Set<string>();
    for (const g of groups) {
      const one = g.members.length === 1;
      const picked = one && g.anchor.id === this.picked;
      // the key names every home in the pin, so the same pin is kept (and keeps focus) across moves
      const key = one ? g.anchor.id : [g.anchor.id, ...g.members.slice(1).map((m) => m.id)].join("|");
      seen.add(key);
      let marker = this.markers.get(key);
      if (!marker) {
        const el = document.createElement("button");
        el.type = "button";
        const text = one ? pinText(g.anchor, w) : String(g.members.length);
        el.className = one ? (text ? "home-pin" : "home-pin dot") : "home-pin count";
        if (text) el.textContent = text;
        el.setAttribute("aria-label", one ? homeName(g.anchor, w) : `${homesCount(g.members.length)} here`);
        el.addEventListener("click", (ev) => {
          ev.stopPropagation(); // the map underneath must not take this as a tap on the area
          this.press(g);
        });
        marker = new maplibregl.Marker({ element: el, anchor: "center" }).setLngLat([g.anchor.lon, g.anchor.lat]).addTo(map);
        this.markers.set(key, marker);
      }
      const el = marker.getElement();
      el.classList.toggle("sel", picked);
      if (one) el.setAttribute("aria-pressed", String(picked));
    }
    for (const [key, m] of this.markers)
      if (!seen.has(key)) {
        m.remove();
        this.markers.delete(key);
      }
    this.paint();
  }
}
