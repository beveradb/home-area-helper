/**
 * Places written as numbers, read without any service: coordinates in the usual ways people
 * copy them, links from map sites (Google, Apple, OpenStreetMap, Bing, `geo:`), and Plus Codes
 * (the "XX6C+W8" Google Maps shows for places without an address).
 */

import type { LngLat } from "@homearea/engine";

export type ParsedPlace =
  /** a point; `label` when the link names the place */
  | { kind: "point"; at: LngLat; label?: string; alt?: LngLat }
  /** a link that names a place but has no point in it: search for the name instead */
  | { kind: "text"; text: string }
  /** a short link (maps.app.goo.gl): only the map site can say where it goes */
  | { kind: "short-link" }
  /** a Plus Code without its first four characters: needs a nearby place to complete it */
  | { kind: "short-plus-code"; code: string; locality: string };

const NUM = String.raw`[-+]?\d{1,3}(?:[.,]\d+)?`;

const okLat = (v: number) => Number.isFinite(v) && Math.abs(v) <= 90;
const okLng = (v: number) => Number.isFinite(v) && Math.abs(v) <= 180;

function point(lat: number, lng: number, label?: string): ParsedPlace | null {
  if (!okLat(lat) || !okLng(lng)) return null;
  return { kind: "point", at: [round(lng), round(lat)], ...(label ? { label } : {}) };
}

const round = (v: number) => Math.round(v * 1e6) / 1e6;

/** "33.9988, -81.0245", "33.9988 -81.0245", "33.9988° N, 81.0245° W" (or º), "(33.99, -81.02)", "34, -81". */
function decimalPair(text: string): ParsedPlace | null {
  const re = new RegExp(String.raw`^\(?\s*(${NUM})\s*[°º]?\s*([NSns])?\s*(?:([,;])|\s)\s*(${NUM})\s*[°º]?\s*([EWew])?\s*\)?$`);
  const m = re.exec(text.trim());
  if (!m) return null;
  const [, n1, h1, sep, n2, h2] = m;
  // "12 34" is more likely the start of something else: coordinates have decimals, N/S/E/W, or a comma between them
  if (!/[.]/.test(n1 + n2) && !h1 && !h2 && !sep) return null;
  const a = parseFloat(n1.replace(",", "."));
  const b = parseFloat(n2.replace(",", "."));
  let lat = /s/i.test(h1 ?? "") ? -Math.abs(a) : a;
  let lng = /w/i.test(h2 ?? "") ? -Math.abs(b) : b;
  if (!h1 && !h2 && !okLat(lat) && okLat(lng)) [lat, lng] = [lng, lat]; // written longitude first
  const p = point(lat, lng);
  // with no letters to say which is which, either order may be meant: the caller checks both
  if (p?.kind === "point" && !h1 && !h2 && okLat(lng) && okLng(lat)) p.alt = [round(lat), round(lng)];
  return p;
}

/** 33°59'55.9"N 81°01'28.4"W, and the same with spaces, ′ ″ or decimal minutes. */
function dms(text: string): ParsedPlace | null {
  const part = String.raw`(\d{1,3})\s*[°º:d ]\s*(\d{1,2}(?:\.\d+)?)?\s*['′m:]?\s*(\d{1,2}(?:\.\d+)?)?\s*["″s]?\s*`;
  const re = new RegExp(String.raw`^([NSns])?\s*${part}([NSns])?\s*[,;]?\s*([EWew])?\s*${part}([EWew])?$`);
  const m = re.exec(text.trim());
  if (!m) return null;
  const [, h1, d1, m1, s1, h2, h3, d2, m2, s2, h4] = m;
  const ns = h1 ?? h2;
  const ew = h3 ?? h4;
  if (!ns || !ew) return null; // without hemispheres it's a plain pair of numbers
  const deg = (d: string, mi?: string, s?: string) => +d + (mi ? +mi / 60 : 0) + (s ? +s / 3600 : 0);
  const lat = deg(d1, m1, s1) * (/s/i.test(ns) ? -1 : 1);
  const lng = deg(d2, m2, s2) * (/w/i.test(ew) ? -1 : 1);
  return point(lat, lng);
}

/** Short links, by host and path: only the map site itself knows where they lead. */
const SHORT_LINKS: [RegExp, RegExp][] = [
  [/^maps\.app\.goo\.gl$/, /./],
  [/^goo\.gl$/, /^\/maps\b/],
  [/^g\.co$/, /^\/kgs\b/],
  [/^maps\.apple$/, /^\/p\b/],
  [/^osm\.org$/, /^\/go\b/],
];
/** The map sites whose links are read: the whole host, or a subdomain of it. */
const MAP_HOST = /(?:^|\.)(?:google\.[a-z]{2,3}(?:\.[a-z]{2})?|apple\.com|openstreetmap\.org|osm\.org|bing\.com|here\.com|waze\.com)$/;

/** A link from a map site: the point in it, or the place it names. */
function mapLink(text: string): ParsedPlace | null {
  const t = text.trim();
  if (/^geo:/i.test(t)) {
    // geo:0,0?q=34,-81(Columbia) names its place in q; geo:34,-81 is the point itself
    const q = /[?&]q=([^&]*)/i.exec(t)?.[1];
    if (q) {
      let v = q;
      try {
        v = decodeURIComponent(q.replace(/\+/g, " "));
      } catch {
        // read as it is
      }
      const c = /^\s*(-?\d+(?:\.\d+)?)\s*,\s*(-?\d+(?:\.\d+)?)\s*(?:\((.*)\))?\s*$/.exec(oneSpace(v));
      if (c) return point(+c[1], +c[2], c[3]?.trim() || undefined);
      return v.trim() ? { kind: "text", text: v.trim() } : null;
    }
    const m = /^geo:(-?\d+(?:\.\d+)?),(-?\d+(?:\.\d+)?)/i.exec(t);
    return m ? point(+m[1], +m[2]) : null;
  }
  let url: URL;
  try {
    url = new URL(/^https?:\/\//i.test(t) ? t : `https://${t}`);
  } catch {
    return null;
  }
  const host = url.hostname.toLowerCase();
  if (SHORT_LINKS.some(([h, path]) => h.test(host) && path.test(url.pathname))) return { kind: "short-link" };
  if (!MAP_HOST.test(host)) return null;
  let whole = url.href;
  try {
    whole = decodeURIComponent(url.href);
  } catch {
    // a stray "%" in a link: read it as it is
  }
  const name = placeName(url);
  // Google's pin ("!3d…!4d…") is where the place is; "@lat,lng" is only the map's centre
  const pin = /!3d(-?\d+\.\d+)!4d(-?\d+\.\d+)/.exec(whole);
  if (pin) return point(+pin[1], +pin[2], name);
  for (const key of ["q", "query", "ll", "sll", "destination", "daddr", "center", "coordinate", "cp", "where1"]) {
    const v = url.searchParams.get(key);
    const m = v && /^\s*(-?\d+(?:\.\d+)?)\s*[,~ ]\s*\+?(-?\d+(?:\.\d+)?)\s*$/.exec(oneSpace(v));
    if (m) return point(+m[1], +m[2], name);
  }
  const mlat = url.searchParams.get("mlat");
  const mlon = url.searchParams.get("mlon");
  if (mlat && mlon) return point(+mlat, +mlon, name);
  const osm = /#map=\d+(?:\.\d+)?\/(-?\d+(?:\.\d+)?)\/(-?\d+(?:\.\d+)?)/.exec(whole);
  if (osm) return point(+osm[1], +osm[2], name);
  const search = /\/maps\/search\/(-?\d+(?:\.\d+)?),\s*\+?(-?\d+(?:\.\d+)?)/.exec(whole);
  if (search) return point(+search[1], +search[2], name);
  // "@lat,lng" is where the map was looking, not where the named place is: search the name
  const at = /@(-?\d+\.\d+),(-?\d+\.\d+)/.exec(whole);
  if (name) return { kind: "text", text: name };
  if (at) return point(+at[1], +at[2]);
  return null;
}

/** The place a map link names: Google's "/place/<name>/", or a text "q=" or "address=". */
function placeName(url: URL): string | undefined {
  const m = /\/place\/([^/]+)/.exec(url.pathname);
  let text: string | undefined;
  if (m) {
    // a path is still percent-encoded; query values come decoded already (decoding twice breaks "100%")
    try {
      text = decodeURIComponent(m[1].replace(/\+/g, " "));
    } catch {
      text = m[1].replace(/\+/g, " ");
    }
  } else text = url.searchParams.get("q") ?? url.searchParams.get("query") ?? url.searchParams.get("address") ?? url.searchParams.get("name") ?? undefined;
  text = text?.trim();
  if (!text) return undefined;
  return text && !/^-?\d+(?:\.\d+)?\s*,\s*-?\d+(?:\.\d+)?$/.test(text) ? text : undefined;
}

// --- Plus Codes (Open Location Code), decoded here: the algorithm is public and small ---

const OLC = "23456789CFGHJMPQRVWX";
const PAIR_RES = [20, 1, 0.05, 0.0025, 0.000125];
const FULL_CODE = /^([23456789CFGHJMPQRVWX]{2}[23456789CFGHJMPQRVWX0]{6})\+([23456789CFGHJMPQRVWX]{0,3})$/i;
/** A code with 2, 4 or 6 leading characters dropped (the spec allows all three). */
const SHORT_CODE = /^((?:[23456789CFGHJMPQRVWX]{2}){1,3})\+([23456789CFGHJMPQRVWX]{2,3})$/i;

/** The centre of a full Plus Code ("87C4XX6C+W8"), as [lng, lat]. */
export function decodePlusCode(code: string): LngLat | null {
  const m = FULL_CODE.exec(code.trim());
  if (!m) return null;
  const head = m[1].toUpperCase();
  // padding ("0") only in whole pairs at the end, and none after "+" then
  const pad = /0+$/.exec(head)?.[0].length ?? 0;
  if (head.slice(0, 8 - pad).includes("0") || pad % 2 || (pad && m[2])) return null;
  // the first pair is 20-degree squares: latitude 0-8 and longitude 0-17 are the only real ones
  if (OLC.indexOf(head[0]) > 8 || OLC.indexOf(head[1]) > 17) return null;
  const digits = (head.slice(0, 8 - pad) + m[2]).toUpperCase();
  let lat = -90;
  let lng = -180;
  let latRes = 20;
  let lngRes = 20;
  for (let i = 0; i < Math.min(digits.length, 10); i += 2) {
    const r = PAIR_RES[i / 2];
    lat += OLC.indexOf(digits[i]) * r;
    lng += OLC.indexOf(digits[i + 1] ?? "2") * r;
    latRes = lngRes = r;
  }
  if (digits.length > 10) {
    // the 11th character splits the last square into 4 rows by 5 columns
    const v = OLC.indexOf(digits[10]);
    latRes /= 5;
    lngRes /= 4;
    lat += Math.floor(v / 4) * latRes;
    lng += (v % 4) * lngRes;
  }
  if (digits.length % 2 === 1 && digits.length < 10) return null;
  const at: LngLat = [round(lng + lngRes / 2), round(lat + latRes / 2)];
  return okLng(at[0]) && okLat(at[1]) ? at : null;
}

/** The first ten characters of the Plus Code for a point, enough to complete a short code. */
export function encodePlusCode([lng, lat]: LngLat): string {
  let la = Math.min(Math.max(lat, -90), 89.9999999) + 90;
  let lo = (((lng + 180) % 360) + 360) % 360;
  let out = "";
  for (const r of PAIR_RES) {
    const a = Math.floor(la / r);
    const b = Math.floor(lo / r);
    out += OLC[a] + OLC[b];
    la -= a * r;
    lo -= b * r;
    if (out.length === 8) out += "+";
  }
  return out;
}

/** A short Plus Code completed with a point near it (the town written after it, or the region). */
export function recoverPlusCode(short: string, near: LngLat): LngLat | null {
  const code = short.trim().toUpperCase();
  const sep = code.indexOf("+");
  if (sep < 0 || sep >= 8 || sep % 2) return decodePlusCode(code);
  const missing = 8 - sep;
  const res = 20 ** (2 - missing / 2);
  const full = encodePlusCode(near).slice(0, missing) + code;
  const at = decodePlusCode(full);
  if (!at) return null;
  let [lng, lat] = at;
  // the nearest square to the reference with these last digits
  if (lat - near[1] > res / 2) lat -= res;
  else if (near[1] - lat > res / 2) lat += res;
  if (lng - near[0] > res / 2) lng -= res;
  else if (near[0] - lng > res / 2) lng += res;
  // across the antimeridian from the reference: back onto the map ([179, 10] near [-179, 10] was -181)
  lng = ((((lng + 180) % 360) + 360) % 360) - 180;
  return okLat(lat) ? [round(lng), round(lat)] : null;
}

function plusCode(text: string): ParsedPlace | null {
  const [first, ...rest] = text.trim().split(/[\s,]+/);
  if (FULL_CODE.test(first)) {
    const at = decodePlusCode(first);
    return at ? { kind: "point", at } : null;
  }
  if (SHORT_CODE.test(first)) return { kind: "short-plus-code", code: first.toUpperCase(), locality: rest.join(" ") };
  return null;
}

/**
 * Runs of spaces as one. The patterns here allow spaces in several places next to each other,
 * and a long run of them makes the regex engine try every way of sharing it out: "1", ten
 * thousand spaces and "x" took longer than a minute before this (it was typed into a search box).
 */
const oneSpace = (s: string) => s.trim().replace(/\s+/g, " ");

/** Longer than any way of writing a pair of coordinates (map links can be much longer). */
const MAX_COORDS = 100;

/** A place written as coordinates, a map link or a Plus Code; null for anything else. */
export function parsePlace(text: string): ParsedPlace | null {
  const t = text.trim();
  if (t.length < 3) return null;
  const link = mapLink(t);
  if (link) return link;
  const short = oneSpace(t);
  if (short.length > MAX_COORDS) return null;
  return plusCode(short) ?? decimalPair(short) ?? dms(short);
}

/** "33.99883, -81.02447" */
export function formatPoint([lng, lat]: LngLat): string {
  return `${lat.toFixed(5)}, ${lng.toFixed(5)}`;
}

export function inBBox([lng, lat]: LngLat, [w, s, e, n]: [number, number, number, number]): boolean {
  return lng >= w && lng <= e && lat >= s && lat <= n;
}
