/**
 * Decides when to ask for homes and what to show: the area clipped to the map view, asked for
 * a short pause after the map stops, with anything older cancelled. No React, no map.
 */

import { HomesError, isAbort, type LookupResult } from "./client";
import { type BBox, type Attribution, type Channel, type Listing, type ListingFilters, type LookupRequest } from "./types";
import { bboxOf, contains, inBox, planLookup, pointInArea, type Rings, simplifyArea } from "./geometry";

export type Status =
  | { kind: "idle" }
  /** `more`: some homes are in and the rest are being fetched */
  | { kind: "loading"; more: boolean }
  | { kind: "ready" }
  /** the view is too wide for one lookup */
  | { kind: "zoom"; fitsArea: boolean; centre: [number, number]; zoomBy: number }
  /** none of the area is on screen */
  | { kind: "away" }
  /** asked too often; `until` is when to try again (ms since epoch), if the service said */
  | { kind: "limit"; until: number | null }
  | { kind: "unavailable" }
  | { kind: "offline" }
  | { kind: "check" };

export interface HomesState {
  status: Status;
  /** every home held for this area and these filters (the map draws these) */
  homes: Listing[];
  /** the ones inside the current view (the count and the list) */
  inView: Listing[];
  truncated: boolean;
  incomplete: boolean;
  attribution: Attribution | null;
}

export interface ControllerDeps {
  lookup(req: LookupRequest, opts: { signal?: AbortSignal; onProgress?(soFar: Listing[]): void }): Promise<LookupResult>;
  region: string;
  regionBBox: BBox;
  emit(state: HomesState): void;
  debounceMs?: number;
  now?: () => number;
}

/** Wait this long after the last change before asking. */
export const DEBOUNCE_MS = 600;
/** Homes kept while panning; past this the ones farthest from the view are dropped. */
export const MAX_HELD = 2000;
const KEEP_AFTER_TRIM = 1500;

export class HomesController {
  private rings: Rings = [];
  private channel: Channel = "buy";
  private filters: ListingFilters = {};
  private view: BBox | null = null;
  private running = false;
  private timer: ReturnType<typeof setTimeout> | undefined;
  private abort: AbortController | null = null;
  private gen = 0;
  private held = new Map<string, Listing>();
  /** views already answered in full for the current area and filters */
  private covered: BBox[] = [];
  private state: HomesState = { status: { kind: "idle" }, homes: [], inView: [], truncated: false, incomplete: false, attribution: null };
  private readonly debounceMs: number;
  private readonly now: () => number;

  constructor(private readonly deps: ControllerDeps) {
    this.debounceMs = deps.debounceMs ?? DEBOUNCE_MS;
    this.now = deps.now ?? (() => Date.now());
  }

  get current(): HomesState {
    return this.state;
  }

  private set(patch: Partial<HomesState>): void {
    const homes = patch.homes ?? this.state.homes;
    const v = this.view;
    this.state = { ...this.state, ...patch, homes, inView: v ? homes.filter((h) => inBox(h.lon, h.lat, v)) : [] };
    this.deps.emit(this.state);
  }

  private forget(): void {
    this.held.clear();
    this.covered = [];
    this.set({ homes: [], truncated: false, incomplete: false });
  }

  /** The area whose homes to show (one polygon of the answer: outer ring, then holes). */
  setArea(rings: Rings): void {
    this.rings = simplifyArea(rings);
    this.forget();
    this.schedule();
  }

  /** For sale or to rent, and the price and bedroom limits. A change is a new question. */
  setQuery(channel: Channel, filters: ListingFilters): void {
    const same = channel === this.channel && JSON.stringify(filters) === JSON.stringify(this.filters);
    this.channel = channel;
    this.filters = filters;
    if (same) return;
    this.forget();
    this.schedule();
  }

  /** The map's visible box. Call when the map has stopped moving. */
  setView(view: BBox): void {
    this.view = view;
    this.set({}); // what is already held shows for the new view at once
    this.schedule();
  }

  /** Begin asking (someone pressed "Show homes"). The first lookup doesn't wait. */
  start(): void {
    this.running = true;
    this.schedule(0);
  }

  /** Stop everything: no timers, no requests in flight, nothing held. */
  stop(): void {
    this.running = false;
    clearTimeout(this.timer);
    this.abort?.abort();
    this.abort = null;
    this.gen++;
    this.held.clear();
    this.covered = [];
    this.state = { status: { kind: "idle" }, homes: [], inView: [], truncated: false, incomplete: false, attribution: null };
    this.deps.emit(this.state);
  }

  /** The map has started moving: nothing is asked until it stops. */
  moving(): void {
    clearTimeout(this.timer);
  }

  /** Ask again now (a "Try again" button, or the connection coming back). */
  retry(): void {
    if (this.running) this.schedule(0);
  }

  private schedule(delay = this.debounceMs): void {
    if (!this.running) return;
    clearTimeout(this.timer);
    // whatever was being fetched is for a question nobody is asking any more
    this.abort?.abort();
    this.abort = null;
    this.gen++;
    this.timer = setTimeout(() => void this.run(), delay);
  }

  private request(polygon: Rings): LookupRequest {
    const f = this.filters;
    const filters: ListingFilters = {};
    for (const k of ["minPrice", "maxPrice", "minBeds", "maxBeds"] as const) if (f[k] != null) filters[k] = f[k];
    return {
      region: this.deps.region,
      channel: this.channel,
      polygon: { type: "Polygon", coordinates: polygon },
      ...(Object.keys(filters).length ? { filters } : {}),
    };
  }

  private hold(listings: Listing[]): void {
    // the service trims to the polygon; this guards against anything outside the area anyway
    for (const l of listings) if (Number.isFinite(l.lat) && Number.isFinite(l.lon) && pointInArea(l.lon, l.lat, this.rings)) this.held.set(l.id, l);
    if (this.held.size > MAX_HELD && this.view) {
      const cx = (this.view[0] + this.view[2]) / 2;
      const cy = (this.view[1] + this.view[3]) / 2;
      const byDistance = [...this.held.values()].sort((a, b) => Math.hypot(a.lon - cx, a.lat - cy) - Math.hypot(b.lon - cx, b.lat - cy));
      this.held = new Map(byDistance.slice(0, KEEP_AFTER_TRIM).map((l) => [l.id, l]));
      this.covered = []; // some of what those views held is gone
    }
  }

  private async run(): Promise<void> {
    if (!this.running || !this.view || !this.rings.length) return;
    const view = this.view;
    const cur = this.state.status;
    if (cur.kind === "limit" && cur.until !== null && cur.until > this.now()) return;
    const plan = planLookup(this.rings, view, this.deps.regionBBox);
    if (plan.kind === "away") return this.set({ status: { kind: "away" } });
    if (plan.kind === "wide") {
      // nothing is drawn while the view is too wide: a few leftover pins would look like the answer
      this.held.clear();
      this.covered = [];
      return this.set({ status: { kind: "zoom", fitsArea: plan.fitsArea, centre: plan.centre, zoomBy: plan.zoomBy }, homes: [], truncated: false, incomplete: false });
    }
    if (this.covered.some((c) => contains(c, view))) return this.set({ status: { kind: "ready" } });

    const gen = this.gen;
    const abort = (this.abort = new AbortController());
    const live = () => gen === this.gen && !abort.signal.aborted;
    let truncated = false;
    let incomplete = false;
    this.set({ status: { kind: "loading", more: false } });
    try {
      for (const piece of plan.pieces) {
        const res = await this.deps.lookup(this.request(piece), {
          signal: abort.signal,
          onProgress: (soFar) => {
            if (!live()) return;
            this.hold(soFar);
            this.set({ status: { kind: "loading", more: true }, homes: [...this.held.values()] });
          },
        });
        if (!live()) return;
        this.hold(res.listings);
        truncated ||= res.truncated;
        incomplete ||= res.incomplete;
        this.set({ status: { kind: "loading", more: true }, homes: [...this.held.values()], attribution: res.attribution?.text ? res.attribution : this.state.attribution });
      }
      // answered in full: this view needs no asking again, and if all of the area was in it, nor does any other
      if (!truncated && !incomplete) this.covered = contains(view, bboxOf(this.rings[0])) ? [[-Infinity, -Infinity, Infinity, Infinity]] : [...this.covered.slice(-7), view];
      this.set({ status: { kind: "ready" }, truncated, incomplete });
    } catch (e) {
      if (isAbort(e) || !live()) return;
      if (!(e instanceof HomesError)) {
        console.error("homes lookup failed", e);
        return this.set({ status: { kind: "unavailable" } });
      }
      if (e.code) console.warn(`homes: the listings service answered "${e.code}"`);
      if (e.kind === "too_wide") return this.set({ status: { kind: "zoom", fitsArea: false, centre: [(view[0] + view[2]) / 2, (view[1] + view[3]) / 2], zoomBy: 1 }, homes: [] });
      if (e.kind === "limit") {
        const until = e.retryAfter ? this.now() + e.retryAfter * 1000 : null;
        // a short wait is sat out for the person; a long one is theirs to come back from
        if (e.retryAfter && e.retryAfter <= 90) {
          clearTimeout(this.timer);
          this.timer = setTimeout(() => void this.run(), e.retryAfter * 1000 + 250);
        }
        return this.set({ status: { kind: "limit", until } });
      }
      this.set({ status: { kind: e.kind } });
    }
  }
}
