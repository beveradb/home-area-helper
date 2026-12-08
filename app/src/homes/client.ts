/**
 * Talks to the listings service: a session (one human check, good for 30 minutes), then
 * lookups. Knows nothing about the map or React; `fetch`, the clock and the human check are
 * handed in, so the whole exchange can be tested.
 */

import { entry } from "./filters";
import type { Attribution, Listing, ListingsResponse, LookupRequest } from "./types";

/**
 * The address, if it is a whole https one; otherwise null. Everything a listing can make the
 * page link to or load (its page, its photo, the credit) goes through this, so a `javascript:`
 * or `data:` address from a source never becomes something to press.
 */
export function safeUrl(u: unknown): string | null {
  if (typeof u !== "string") return null;
  try {
    return new URL(u).protocol === "https:" ? u : null;
  } catch {
    return null;
  }
}

const isRecord = (v: unknown): v is Record<string, unknown> => !!v && typeof v === "object" && !Array.isArray(v);
const str = (v: unknown): string | undefined => (typeof v === "string" ? v : undefined);
const num = (v: unknown): number | undefined => (typeof v === "number" && Number.isFinite(v) ? v : undefined);
const TYPES: readonly NonNullable<Listing["type"]>[] = ["house", "flat", "townhouse", "land", "other"];

/** Only the fields that are given, so `"beds" in listing` means what it says. */
function defined<T extends object>(o: T): T {
  return Object.fromEntries(Object.entries(o).filter(([, v]) => v !== undefined)) as T;
}

/**
 * A listing as it may be shown: one with an id, a place on the map, a source and an https page.
 * Every other field is kept only when it has the type the page expects: an address that's an
 * object would stop React drawing the card, and a latitude that isn't a number would make the
 * map throw when the pin is placed. A photo that isn't https is left out.
 */
export function cleanListing(raw: unknown): Listing | null {
  if (!isRecord(raw)) return null;
  const { id, lat, lon, url, source, units } = raw;
  if (typeof id !== "string" || !id || typeof source !== "string" || !safeUrl(url)) return null;
  if (num(lat) === undefined || num(lon) === undefined || Math.abs(lat as number) > 90 || Math.abs(lon as number) > 180) return null;
  return defined<Listing>({
    id,
    lat: lat as number,
    lon: lon as number,
    url: url as string,
    source,
    price: num(raw.price),
    currency: str(raw.currency),
    pricePeriod: raw.pricePeriod === "month" || raw.pricePeriod === "week" ? raw.pricePeriod : undefined,
    beds: num(raw.beds),
    baths: num(raw.baths),
    type: TYPES.includes(raw.type as never) ? (raw.type as Listing["type"]) : undefined,
    address: str(raw.address),
    sqft: num(raw.sqft),
    lotSqft: num(raw.lotSqft),
    yearBuilt: num(raw.yearBuilt),
    daysOnMarket: num(raw.daysOnMarket),
    status: str(raw.status),
    photo: safeUrl(raw.photo) ?? undefined,
    remarks: str(raw.remarks),
    units: isRecord(units) ? defined({ minPrice: num(units.minPrice), maxPrice: num(units.maxPrice), minBeds: num(units.minBeds), maxBeds: num(units.maxBeds) }) : undefined,
    hoa: num(raw.hoa),
    stories: num(raw.stories),
    garage: num(raw.garage),
    parking: num(raw.parking),
    availableFrom: typeof raw.availableFrom === "string" && /^\d{4}-\d{2}-\d{2}$/.test(raw.availableFrom) ? raw.availableFrom : undefined,
    tags: Array.isArray(raw.tags) ? raw.tags.filter((t): t is string => typeof t === "string" && t.length <= 40).slice(0, 100) : undefined,
    extra: isRecord(raw.extra) ? raw.extra : undefined,
  });
}

/** The answer's notes on the filters: only known filter ids, only counts that are counts. */
export function cleanNotes(body: Record<string, unknown>): Pick<ListingsResponse, "without" | "unchecked" | "lookupsLeft"> {
  const without = isRecord(body.without)
    ? Object.fromEntries(Object.entries(body.without).filter(([k, v]) => entry(k) && Number.isInteger(v) && (v as number) > 0) as [string, number][])
    : {};
  const unchecked = Array.isArray(body.unchecked) ? body.unchecked.filter((k): k is string => typeof k === "string" && !!entry(k)) : [];
  const left = num(body.lookupsLeft);
  return defined({ without: Object.keys(without).length ? without : undefined, unchecked: unchecked.length ? unchecked : undefined, lookupsLeft: left !== undefined && left >= 0 ? Math.floor(left) : undefined });
}

function cleanAttribution(raw: unknown): Attribution {
  const a = raw && typeof raw === "object" ? (raw as Partial<Attribution>) : {};
  return { text: typeof a.text === "string" ? a.text : "", url: safeUrl(a.url) ?? "" };
}

/** What went wrong, in the terms the interface speaks in. */
export type HomesErrorKind =
  /** asked too often, or the allowance is spent: wait `retryAfter` seconds */
  | "limit"
  /** the service, or every source behind it, can't answer now */
  | "unavailable"
  /** the polygon covers more than one request may */
  | "too_wide"
  | "offline"
  /** the human check failed or didn't load */
  | "check";

export class HomesError extends Error {
  constructor(
    readonly kind: HomesErrorKind,
    /** seconds */
    readonly retryAfter?: number,
    /** the service's own word for it, for the console */
    readonly code?: string,
  ) {
    super(`homes: ${kind}${code ? ` (${code})` : ""}`);
    this.name = "HomesError";
  }
}

export const isAbort = (e: unknown): boolean => e instanceof DOMException && e.name === "AbortError";

export interface ClientDeps {
  /** the service's address, from the region manifest */
  url: string;
  /** a fresh Turnstile token; each is good for one session request */
  humanCheck(): Promise<string>;
  fetch?: typeof fetch;
  now?: () => number;
  online?: () => boolean;
  sleep?: (ms: number, signal?: AbortSignal) => Promise<void>;
}

/** A request that answers `partial` is repeated at most this many times. */
export const MAX_REPEATS = 4;
/** The pause before each of those repeats, so a dense area isn't asked for in a burst. */
export const PARTIAL_PAUSE_MS = 400;
/** A session this close to its end is renewed before use rather than after a refusal. */
const EXPIRY_MARGIN_MS = 15_000;

export interface LookupResult extends Omit<ListingsResponse, "listings"> {
  listings: Listing[];
}

const defaultSleep = (ms: number, signal?: AbortSignal): Promise<void> =>
  new Promise((resolve, reject) => {
    if (signal?.aborted) return reject(new DOMException("Aborted", "AbortError"));
    const stop = () => {
      clearTimeout(h);
      reject(new DOMException("Aborted", "AbortError"));
    };
    const h = setTimeout(() => {
      signal?.removeEventListener("abort", stop);
      resolve();
    }, ms);
    signal?.addEventListener("abort", stop, { once: true });
  });

interface Reply {
  status: number;
  body: Record<string, unknown>;
}

export class ListingsClient {
  private session: { token: string; expiresAt: number } | null = null;
  private opening: Promise<string> | null = null;
  private readonly doFetch: typeof fetch;
  private readonly now: () => number;
  private readonly online: () => boolean;
  private readonly sleep: (ms: number, signal?: AbortSignal) => Promise<void>;

  constructor(private readonly deps: ClientDeps) {
    this.doFetch = deps.fetch ?? ((...a) => fetch(...a));
    this.now = deps.now ?? (() => Date.now());
    this.online = deps.online ?? (() => (typeof navigator === "undefined" ? true : navigator.onLine !== false));
    this.sleep = deps.sleep ?? defaultSleep;
  }

  /** True once a human check has been passed and its session is still good. */
  get hasSession(): boolean {
    return !!this.session && this.session.expiresAt - EXPIRY_MARGIN_MS > this.now();
  }

  private async post(path: string, body: unknown, token: string | null, signal?: AbortSignal): Promise<Reply> {
    let res: Response;
    try {
      res = await this.doFetch(`${this.deps.url}${path}`, {
        method: "POST",
        headers: { "Content-Type": "application/json", ...(token ? { Authorization: `Bearer ${token}` } : {}) },
        body: JSON.stringify(body),
        signal,
        // no cookies, and the service is told nothing about the page that asked
        credentials: "omit",
        referrerPolicy: "no-referrer",
      });
    } catch (e) {
      if (isAbort(e) || signal?.aborted) throw new DOMException("Aborted", "AbortError");
      throw new HomesError(this.online() ? "unavailable" : "offline", undefined, "network");
    }
    let parsed: unknown = null;
    try {
      parsed = await res.json();
    } catch {
      // an error page from something in between: the status says enough
    }
    return { status: res.status, body: parsed && typeof parsed === "object" ? (parsed as Record<string, unknown>) : {} };
  }

  private fail({ status, body }: Reply): HomesError {
    const code = typeof body.error === "string" ? body.error : `http_${status}`;
    const retryAfter = typeof body.retryAfter === "number" && body.retryAfter > 0 ? body.retryAfter : undefined;
    if (status === 429) return new HomesError("limit", retryAfter, code);
    if (code === "too_wide") return new HomesError("too_wide", undefined, code);
    if (code === "turnstile") return new HomesError("check", undefined, code);
    return new HomesError("unavailable", retryAfter, code);
  }

  /**
   * A session token, opening a session (one human check) when there is none or it has run out.
   * Opening is not tied to the lookup that wanted it: that lookup may be overtaken by a map
   * move a moment later, and the next one needs the same session.
   */
  private async token(signal?: AbortSignal): Promise<string> {
    if (!(this.session && this.hasSession)) {
      this.session = null;
      this.opening ??= this.open().finally(() => {
        this.opening = null;
      });
    }
    const token = this.session ? this.session.token : await this.opening!;
    if (signal?.aborted) throw new DOMException("Aborted", "AbortError");
    return token;
  }

  private async open(): Promise<string> {
    // a refused check is tried once more with a new token (the first may have gone stale)
    for (let attempt = 0; ; attempt++) {
      const turnstileToken = await this.deps.humanCheck();
      const reply = await this.post("/v1/session", { turnstileToken }, null);
      if (reply.status === 200 && typeof reply.body.token === "string") {
        const expiresAt = typeof reply.body.expiresAt === "number" ? reply.body.expiresAt * 1000 : this.now() + 30 * 60_000;
        this.session = { token: reply.body.token, expiresAt };
        return reply.body.token;
      }
      const err = this.fail(reply);
      if (err.kind !== "check" || attempt > 0) throw err;
    }
  }

  private async ask(req: LookupRequest, signal: AbortSignal | undefined, state: { renewed: boolean; waited: boolean }): Promise<ListingsResponse> {
    for (;;) {
      const token = await this.token(signal);
      const reply = await this.post("/v1/listings", req, token, signal);
      if (reply.status === 200 && Array.isArray(reply.body.listings)) {
        // the one place an answer comes in: nothing unsafe to link to or load gets past here
        const listings = reply.body.listings.map(cleanListing).filter((l): l is Listing => l !== null);
        const { without: _w, unchecked: _u, lookupsLeft: _l, ...rest } = reply.body as Record<string, unknown>;
        return { ...(rest as unknown as ListingsResponse), ...cleanNotes(reply.body as Record<string, unknown>), listings, attribution: cleanAttribution(reply.body.attribution) };
      }
      if (reply.status === 401 && reply.body.error === "session" && !state.renewed) {
        // the session ran out (or the network changed): one new one, quietly, then ask again
        state.renewed = true;
        this.session = null;
        continue;
      }
      if (reply.status === 503 && reply.body.error === "busy" && !state.waited) {
        state.waited = true;
        await this.sleep(Math.min(10, Number(reply.body.retryAfter) || 5) * 1000, signal);
        continue;
      }
      throw this.fail(reply);
    }
  }

  /**
   * The homes inside one polygon. A `partial` answer is asked for again (each repeat fetches
   * more of the area) up to `MAX_REPEATS` times, a short pause before each; `onProgress` gets
   * what has arrived so far.
   */
  async lookup(req: LookupRequest, opts: { signal?: AbortSignal; onProgress?(soFar: Listing[]): void } = {}): Promise<LookupResult> {
    const state = { renewed: false, waited: false };
    const seen = new Map<string, Listing>();
    let last: ListingsResponse;
    let truncated = false;
    for (let repeat = 0; ; repeat++) {
      last = await this.ask(req, opts.signal, state);
      for (const l of last.listings) seen.set(l.id, l);
      truncated ||= !!last.truncated;
      if (!last.partial || repeat >= MAX_REPEATS) break;
      opts.onProgress?.([...seen.values()]);
      await this.sleep(PARTIAL_PAUSE_MS, opts.signal);
    }
    // still partial after every repeat: say so as "some homes couldn't be loaded"
    return { ...last, truncated, incomplete: !!last.incomplete || !!last.partial, partial: false, listings: [...seen.values()] };
  }
}
