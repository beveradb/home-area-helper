/**
 * Decides when to ask for homes and what to show: the area clipped to the map view, asked for
 * a short pause after the map stops, with anything older cancelled. No React, no map.
 */

import { HomesError, isAbort, type LookupResult } from "./client";
import { type BBox, type Attribution, type Channel, type Listing, type ListingFilters, type LookupRequest } from "./types";
import { passes } from "./filters";
import { bboxOf, clipArea, contains, fitsInOneRequest, inBox, planLookup, pointInArea, type Rings, simplifyArea } from "./geometry";
import { track } from "../analytics";

export type Status =
  | { kind: "idle" }
  /** `more`: some homes are in and the rest are being fetched */
  | { kind: "loading"; more: boolean }
  | { kind: "ready" }
  /** the view is too wide for one lookup */
  | { kind: "zoom"; fitsArea: boolean; centre: [number, number]; zoomBy: number }
  /** none of the area is on screen */
  | { kind: "away" }
  /**
   * asked too often; `until` is when to try again (ms since epoch), if the service said.
   * `over`: that time has come, and trying again is now the person's to ask for
   */
  | { kind: "limit"; until: number | null; over: boolean }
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
  /** for each filter, how many more homes there would be without it alone (the last answer's) */
  without?: Record<string, number>;
  /** filters some homes couldn't be checked for, so were left out */
  unchecked?: string[];
  /** lookups this visit may still make, when the service has said */
  lookupsLeft?: number;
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
/** A wait this short (seconds) is sat out for the person; a longer one ends with "Try again". */
export const AUTO_RETRY_S = 90;
/** Asked this long after the service said to wait until, to be sure of being past it. */
const LIMIT_MARGIN_MS = 250;
/** Zooms closer than this apart are the same zoom. */
const SAME_ZOOM = 0.01;

/** Exactly what a lookup sends (and what the live checks send to /v1/check: app/scripts/listings-contract.ts). */
export function lookupBody(region: string, channel: Channel, polygon: Rings, f: ListingFilters): LookupRequest {
  const filters: ListingFilters = {};
  for (const k of ["minPrice", "maxPrice", "minBeds", "maxBeds"] as const) if (f[k] != null) filters[k] = f[k];
  if (f.more && Object.keys(f.more).length) filters.more = f.more;
  return { region, channel, polygon: { type: "Polygon", coordinates: polygon }, ...(Object.keys(filters).length ? { filters } : {}) };
}

export class HomesController {
  private rings: Rings = [];
  private channel: Channel = "buy";
  private filters: ListingFilters = {};
  private view: BBox | null = null;
  private zoom = 0;
  private running = false;
  /** the pause after the map stops (or none, for a first lookup or a retry) */
  private timer: ReturnType<typeof setTimeout> | undefined;
  /** the wait the service asked for: while it lasts nothing is asked, and `limitTimer` ends it */
  private limit: { until: number; auto: boolean } | null = null;
  private limitTimer: ReturnType<typeof setTimeout> | undefined;
  /** the last wait was sat out and retried without asking; a second in a row is not */
  private autoRetried = false;
  private abort: AbortController | null = null;
  private gen = 0;
  private held = new Map<string, Listing>();
  /** what is held answers an earlier question: shown narrowed by the new filters until the first new answer */
  private stale = false;
  /** views already answered in full for the current area and filters */
  private covered: BBox[] = [];
  /** views answered with only some of their homes (the service's cap), and the zoom they were asked at */
  private capped: { view: BBox; zoom: number }[] = [];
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
    const homes = (patch.homes ?? this.state.homes).filter((h) => passes(h, this.filters));
    const v = this.view;
    this.state = { ...this.state, ...patch, homes, inView: v ? homes.filter((h) => inBox(h.lon, h.lat, v)) : [] };
    this.deps.emit(this.state);
  }

  private forget(): void {
    this.stale = false;
    this.held.clear();
    this.covered = [];
    this.capped = [];
    this.set({ homes: [], truncated: false, incomplete: false });
  }

  /** The area whose homes to show (one polygon of the answer: outer ring, then holes). */
  setArea(rings: Rings): void {
    this.rings = simplifyArea(rings);
    this.forget();
    this.schedule();
  }

  /**
   * For sale or to rent, and the filters. A change is a new question. With the same channel, the
   * homes already held stay on show, narrowed by the new filters, until the new answer comes.
   */
  setQuery(channel: Channel, filters: ListingFilters): void {
    const same = channel === this.channel && JSON.stringify(filters) === JSON.stringify(this.filters);
    const sameChannel = channel === this.channel;
    this.channel = channel;
    this.filters = filters;
    if (same) return;
    if (!sameChannel) this.forget();
    else {
      this.stale = this.held.size > 0;
      this.covered = [];
      this.capped = [];
      this.set({ homes: [...this.held.values()], without: undefined, unchecked: undefined });
    }
    this.schedule();
  }

  /**
   * The map's visible box, and its zoom. Call when the map has stopped moving. Without a zoom,
   * one is worked out from the box's width, so a narrower view counts as closer in.
   */
  setView(view: BBox, zoom?: number): void {
    this.view = view;
    this.zoom = zoom ?? -Math.log2(Math.max(view[2] - view[0], 1e-12));
    this.set({}); // what is already held shows for the new view at once
    this.schedule();
  }

  /**
   * What an email alert would watch: the whole area when it fits one request, else the biggest part of
   * it in the current view that does. Null when neither fits (zooming in makes one).
   */
  alertArea(): { request: LookupRequest; whole: boolean } | null {
    if (!this.rings.length) return null;
    if (fitsInOneRequest(bboxOf(this.rings[0]))) return { request: this.request(this.rings), whole: true };
    if (!this.view) return null;
    const piece = clipArea(this.rings, this.view).find((p) => fitsInOneRequest(bboxOf(p[0])));
    return piece ? { request: this.request(piece), whole: false } : null;
  }

  /** Begin asking (someone pressed "Show homes"). The first lookup doesn't wait. */
  start(): void {
    this.running = true;
    track("homes", this.deps.region);
    this.schedule(0);
  }

  /** Stop everything: no timers, no requests in flight, nothing held. */
  stop(): void {
    this.running = false;
    clearTimeout(this.timer);
    this.timer = undefined;
    this.endLimit();
    this.autoRetried = false;
    this.abort?.abort();
    this.abort = null;
    this.gen++;
    this.held.clear();
    this.covered = [];
    this.capped = [];
    this.state = { status: { kind: "idle" }, homes: [], inView: [], truncated: false, incomplete: false, attribution: null };
    this.deps.emit(this.state);
  }

  /** The map has started moving: nothing is asked until it stops. (A wait for a limit runs on.) */
  moving(): void {
    clearTimeout(this.timer);
    this.timer = undefined;
  }

  /** Ask again now (a "Try again" button, or the connection coming back). */
  retry(): void {
    if (!this.running) return;
    if (!this.waiting()) this.autoRetried = false; // asked for by the person: the next short wait is sat out again
    this.schedule(0);
  }

  /** True while the service has said to wait and that time has not come. */
  private waiting(): boolean {
    return !!this.limit && this.limit.until > this.now();
  }

  private endLimit(): void {
    clearTimeout(this.limitTimer);
    this.limitTimer = undefined;
    this.limit = null;
  }

  /** One timer, for what is left of the wait. Safe to call again: it replaces, never adds. */
  private armLimit(): void {
    if (!this.limit) return;
    clearTimeout(this.limitTimer);
    this.limitTimer = setTimeout(() => this.limitOver(), Math.max(0, this.limit.until - this.now()) + LIMIT_MARGIN_MS);
  }

  private limitOver(): void {
    const auto = !!this.limit?.auto;
    this.endLimit();
    if (!this.running) return;
    if (auto) {
      // a short wait: ask once more without being asked, for wherever the map is now
      this.autoRetried = true;
      return this.schedule(0);
    }
    // a long one: say so (the sheet shows "Try again"), and leave the asking to the person
    this.set({ status: { kind: "limit", until: null, over: true } });
  }

  private schedule(delay = this.debounceMs): void {
    if (!this.running) return;
    clearTimeout(this.timer);
    this.timer = undefined;
    // whatever was being fetched is for a question nobody is asking any more
    this.abort?.abort();
    this.abort = null;
    this.gen++;
    // told to wait: the one thing pending is the end of that wait, which asks for whatever is wanted then
    if (this.waiting()) return this.armLimit();
    this.timer = setTimeout(() => {
      this.timer = undefined;
      void this.run();
    }, delay);
  }

  private request(polygon: Rings): LookupRequest {
    return lookupBody(this.deps.region, this.channel, polygon, this.filters);
  }

  private hold(listings: Listing[]): void {
    if (this.stale) {
      // the first answer to the new question: what was held belonged to the old one
      this.stale = false;
      this.held.clear();
    }
    // the service trims to the polygon; this guards against anything outside the area anyway
    for (const l of listings) if (Number.isFinite(l.lat) && Number.isFinite(l.lon) && pointInArea(l.lon, l.lat, this.rings)) this.held.set(l.id, l);
    if (this.held.size > MAX_HELD && this.view) {
      const cx = (this.view[0] + this.view[2]) / 2;
      const cy = (this.view[1] + this.view[3]) / 2;
      const byDistance = [...this.held.values()].sort((a, b) => Math.hypot(a.lon - cx, a.lat - cy) - Math.hypot(b.lon - cx, b.lat - cy));
      this.held = new Map(byDistance.slice(0, KEEP_AFTER_TRIM).map((l) => [l.id, l]));
      this.covered = []; // some of what those views held is gone
      this.capped = [];
    }
  }

  private async run(): Promise<void> {
    if (!this.running || !this.view || !this.rings.length) return;
    const view = this.view;
    const zoom = this.zoom;
    if (this.waiting()) return this.armLimit();
    const plan = planLookup(this.rings, view, this.deps.regionBBox);
    if (plan.kind === "away") return this.set({ status: { kind: "away" } });
    if (plan.kind === "wide") {
      // nothing is drawn while the view is too wide: a few leftover pins would look like the answer
      this.held.clear();
      this.covered = [];
      this.capped = [];
      return this.set({ status: { kind: "zoom", fitsArea: plan.fitsArea, centre: plan.centre, zoomBy: plan.zoomBy }, homes: [], truncated: false, incomplete: false });
    }
    if (this.covered.some((c) => contains(c, view))) return this.set({ status: { kind: "ready" } });
    // all of this view was asked for before, no closer in than this, and the service gave as many homes
    // as it gives: asking again would get the same ones. Zooming in is what gets the rest.
    if (this.capped.some((c) => contains(c.view, view) && zoom <= c.zoom + SAME_ZOOM)) return this.set({ status: { kind: "ready" }, truncated: true, incomplete: false });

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
        this.set({
          status: { kind: "loading", more: true },
          homes: [...this.held.values()],
          attribution: res.attribution?.text ? res.attribution : this.state.attribution,
          without: res.without,
          unchecked: res.unchecked,
          lookupsLeft: res.lookupsLeft ?? this.state.lookupsLeft,
        });
      }
      // answered in full: this view needs no asking again, and if all of the area was in it, nor does any other
      if (!truncated && !incomplete) this.covered = contains(view, bboxOf(this.rings[0])) ? [[-Infinity, -Infinity, Infinity, Infinity]] : [...this.covered.slice(-7), view];
      else if (truncated && !incomplete) this.capped = [...this.capped.slice(-7), { view, zoom }];
      this.autoRetried = false;
      this.set({ status: { kind: "ready" }, truncated, incomplete });
      if (!this.held.size) track("homes-empty", this.deps.region);
    } catch (e) {
      if (isAbort(e) || !live()) return;
      if (!(e instanceof HomesError)) {
        console.error("homes lookup failed", e);
        track("error", "homes");
        track("homes-failed", this.deps.region);
        return this.set({ status: { kind: "unavailable" } });
      }
      if (e.code) console.warn(`homes: ${e.kind} (${e.code})`);
      if (e.kind === "too_wide") return this.set({ status: { kind: "zoom", fitsArea: false, centre: [(view[0] + view[2]) / 2, (view[1] + view[3]) / 2], zoomBy: 1 }, homes: [] });
      if (e.kind === "limit") {
        this.endLimit();
        if (!e.retryAfter) return this.set({ status: { kind: "limit", until: null, over: false } });
        // a short wait is sat out for the person, once; a long one (or a second in a row) ends with "Try again"
        this.limit = { until: this.now() + e.retryAfter * 1000, auto: e.retryAfter <= AUTO_RETRY_S && !this.autoRetried };
        this.armLimit();
        return this.set({ status: { kind: "limit", until: this.limit.until, over: false } });
      }
      this.set({ status: { kind: e.kind } });
      track("homes-failed", this.deps.region);
    }
  }
}
