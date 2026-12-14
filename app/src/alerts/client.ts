/**
 * Email alerts for new homes: the app's side of the listings service's /v1/alerts routes
 * (listings/hah_listings/alerts.py). Only what the form shows is sent: the email address, the
 * search (region, rent or buy, the area, the filters) and the link to it.
 */
import type { Channel, ListingFilters, LookupRequest } from "../homes/types";

export interface RegionSlots {
  available: boolean;
  /** YYYY-MM-DD, when a slot frees (only when none is free) */
  freesOn?: string;
}

export type CreateResult =
  | { ok: true }
  | { ok: false; why: "full"; freesOn?: string }
  | { ok: false; why: "exists" | "rate" | "check" | "unavailable" | "bad_email" | "unsupported" | "too_big" | "bad" | "offline" };

export interface AlertState {
  status: "pending" | "active";
  region: string;
  /** the region's money, for prices in the search's summary */
  currency?: string | null;
  channel: Channel;
  filters: ListingFilters & { type?: string };
  polygon: { type: "Polygon"; coordinates: number[][][] };
  link?: string | null;
  email: string;
  /** ISO time */
  expires: string;
  actions: ("confirm" | "keep" | "delete")[];
}

export type Action = "confirm" | "keep" | "delete";
export type PageResult = { ok: true; state: AlertState | { status: "deleted" } } | { ok: false; why: "ended" | "rate" | "offline" | "unavailable" };

const base = (url: string) => url.replace(/\/$/, "");

async function post(url: string, body: unknown, fetchImpl: typeof fetch): Promise<Response | null> {
  try {
    return await fetchImpl(url, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body), credentials: "omit" });
  } catch {
    return null;
  }
}

/** Which regions offer alerts and whether a slot is free. An empty map when the service can't say. */
export async function alertRegions(service: string, fetchImpl: typeof fetch = fetch): Promise<Record<string, RegionSlots>> {
  try {
    const r = await fetchImpl(`${base(service)}/v1/alerts/regions`, { credentials: "omit" });
    if (!r.ok) return {};
    const j = (await r.json()) as unknown;
    return j && typeof j === "object" ? (j as Record<string, RegionSlots>) : {};
  } catch {
    return {};
  }
}

const POLYGON_ERRORS = new Set(["too_wide", "too_many_vertices", "outside_region", "invalid"]);

export async function createAlert(
  service: string,
  body: { turnstileToken: string; email: string; request: LookupRequest; link?: string },
  fetchImpl: typeof fetch = fetch,
): Promise<CreateResult> {
  const r = await post(`${base(service)}/v1/alerts`, { ...body, email: body.email.trim() }, fetchImpl);
  if (!r) return { ok: false, why: "offline" };
  if (r.status === 202) return { ok: true };
  let code = "";
  let freesOn: string | undefined;
  try {
    const j = (await r.json()) as { error?: string; freesOn?: string };
    code = j.error ?? "";
    freesOn = j.freesOn;
  } catch {
    // no body
  }
  if (r.status === 409 && code === "full") return { ok: false, why: "full", freesOn };
  if (r.status === 409) return { ok: false, why: "exists" };
  if (r.status === 429) return { ok: false, why: "rate" };
  if (r.status === 401) return { ok: false, why: "check" };
  if (code === "bad_email") return { ok: false, why: "bad_email" };
  if (code === "unsupported_region") return { ok: false, why: "unsupported" };
  if (POLYGON_ERRORS.has(code)) return { ok: false, why: "too_big" };
  if (r.status === 400 || r.status === 413) return { ok: false, why: "bad" };
  return { ok: false, why: "unavailable" };
}

export async function resendLink(service: string, body: { turnstileToken: string; email: string }, fetchImpl: typeof fetch = fetch): Promise<boolean> {
  const r = await post(`${base(service)}/v1/alerts/resend`, { ...body, email: body.email.trim() }, fetchImpl);
  return !!r && r.status === 202;
}

async function page(r: Response | null): Promise<PageResult> {
  if (!r) return { ok: false, why: "offline" };
  if (r.status === 404) return { ok: false, why: "ended" };
  if (r.status === 429) return { ok: false, why: "rate" };
  if (!r.ok) return { ok: false, why: "unavailable" };
  return { ok: true, state: (await r.json()) as AlertState };
}

/** The token goes in the body: it never appears in a URL the service or anything between sees. */
export async function viewAlert(service: string, token: string, fetchImpl: typeof fetch = fetch): Promise<PageResult> {
  return page(await post(`${base(service)}/v1/alerts/view`, { token }, fetchImpl));
}

export async function actOnAlert(service: string, token: string, action: Action, fetchImpl: typeof fetch = fetch): Promise<PageResult> {
  return page(await post(`${base(service)}/v1/alerts/act`, { token, action }, fetchImpl));
}

/** The page's address: /alerts#<token>, or #<token>:<action> from an email's button. */
export function parseFragment(hash: string): { token: string; intent: Action | "stop" | null } | null {
  const raw = decodeURIComponent(hash.replace(/^#/, ""));
  const m = /^([A-Za-z0-9_-]{1,40}\.[0-9a-f]{32})(?::(confirm|keep|stop))?$/.exec(raw);
  if (!m) return null;
  const intent = (m[2] ?? null) as Action | "stop" | null;
  return { token: m[1], intent };
}

/** "To rent · up to £1,400 · 2+ beds" */
export function searchSummary(channel: Channel, f: ListingFilters & { type?: string }, money: (n: number) => string): string {
  const parts = [channel === "rent" ? "To rent" : "For sale"];
  if (f.minPrice != null && f.maxPrice != null) parts.push(`${money(f.minPrice)}–${money(f.maxPrice)}`);
  else if (f.maxPrice != null) parts.push(`up to ${money(f.maxPrice)}`);
  else if (f.minPrice != null) parts.push(`from ${money(f.minPrice)}`);
  if (f.minBeds) parts.push(f.maxBeds != null && f.maxBeds !== f.minBeds ? `${f.minBeds}–${f.maxBeds} beds` : f.maxBeds === f.minBeds ? `${f.minBeds} beds` : `${f.minBeds}+ beds`);
  else if (f.maxBeds != null) parts.push(`up to ${f.maxBeds} beds`);
  const more = Object.values(f.more ?? {}).filter((v) => v !== "either").length;
  if (more) parts.push(`${more} more filter${more === 1 ? "" : "s"}`);
  return parts.join(" · ");
}

/** 9 January (2027 only when it isn't this year) */
export function dateWords(iso: string, now = new Date()): string {
  const d = new Date(iso.length === 10 ? `${iso}T12:00:00Z` : iso);
  if (Number.isNaN(d.getTime())) return iso;
  const opts: Intl.DateTimeFormatOptions = { day: "numeric", month: "long", timeZone: "UTC" };
  if (d.getUTCFullYear() !== now.getUTCFullYear()) opts.year = "numeric";
  return new Intl.DateTimeFormat("en-GB", opts).format(d);
}
