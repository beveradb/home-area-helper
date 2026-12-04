/**
 * Places written as numbers, read without any service: coordinates in the usual ways people
 * copy them, links from map sites (Google, Apple, OpenStreetMap, Bing, `geo:`), and Plus Codes
 * (the "XX6C+W8" Google Maps shows for places without an address).
 */

import type { LngLat } from "@homearea/engine";

export type ParsedPlace =
  /**
   * a point; `label` when the link names the place. `alt`: the other way round, when nothing
   * said which number is which; `bare`: no N/S/E/W or minus sign was given on the longitude, so
   * a forgotten minus ("34.0, 81.0" for South Carolina) is possible.
   */
  | { kind: "point"; at: LngLat; label?: string; alt?: LngLat; bare?: boolean }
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

/**
 * "33.9988, -81.0245", "33.9988 -81.0245", "33.9988° N, 81.0245° W" (or º), "(33.99, -81.02)",
 * "[33.99, -81.02]", "34, -81", "51,5007 -0,1246" (decimal commas), "Latitude: 33.99 Longitude:
 * -81.02", "lat 33.99 lng -81.02".
 */
function decimalPair(input: string): ParsedPlace | null {
  let text = input.trim();
  // labelled: "lat … lng …" (or the other way round)
  const label = /^(?:(lat(?:itude)?)|(lo?ng(?:itude)?|lon))\s*[:=]?\s*(\S+?)\s*[,;]?\s*(?:(lat(?:itude)?)|(lo?ng(?:itude)?|lon))\s*[:=]?\s*(\S+)$/i.exec(text);
  if (label) {
    const [, la1, lo1, v1, la2, lo2, v2] = label;
    if (!((la1 && lo2) || (lo1 && la2))) return null;
    text = la1 ? `${v1}, ${v2}` : `${v2}, ${v1}`;
  }
  const re = new RegExp(String.raw`^[([]?\s*(${NUM})\s*[°º]?\s*([NSns])?\s*(?:([,;])|\s)\s*(${NUM})\s*[°º]?\s*([EWew])?\s*[)\]]?$`);
  const m = re.exec(text);
  if (!m) return null;
  const [, n1, h1, sep, n2, h2] = m;
  // "12 34" is more likely the start of something else: coordinates have decimals, N/S/E/W, or a comma between them
  if (!/[.,]/.test(n1 + n2) && !h1 && !h2 && !sep) return null;
  const a = parseFloat(n1.replace(",", "."));
  const b = parseFloat(n2.replace(",", "."));
  let lat = /s/i.test(h1 ?? "") ? -Math.abs(a) : a;
  let lng = /w/i.test(h2 ?? "") ? -Math.abs(b) : b;
  if (!h1 && !h2 && !okLat(lat) && okLat(lng)) [lat, lng] = [lng, lat]; // written longitude first
  const p = point(lat, lng);
  // with no letters to say which is which, either order may be meant: the caller checks both
  if (p?.kind === "point" && !h1 && !h2 && okLat(lng) && okLng(lat)) p.alt = [round(lat), round(lng)];
  if (p?.kind === "point" && !h2 && !/^-/.test(n2) && !label) p.bare = true;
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
/** Listing sites whose links carry the home's address in their path. */
const LISTING_HOST = /(?:^|\.)(?:zillow\.com|redfin\.com|realtor\.com|trulia\.com|homes\.com)$/;

/** "1100-Gervais-St-Columbia-SC-29201" and the like, as an address to search for. */
function listingAddress(url: URL): string | null {
  const host = url.hostname.toLowerCase();
  const segs = url.pathname.split("/").filter(Boolean).map((p) => {
    try {
      return decodeURIComponent(p);
    } catch {
      return p;
    }
  });
  const words = (s: string) => s.replace(/[-_+]+/g, " ").trim();
  // a flat or unit ("…-Apt-2-…", "…_Unit-4B_…") isn't part of the street or the town
  const unit = /(?:^|-)(?:apt|unit|ste|suite|#)-?[a-z0-9]+(?=-|$)/gi;
  // realtor.com/realestateandhomes-detail/1100-Gervais-St_Columbia_SC_29201_M12345-67890
  const realtor = segs.find((p) => /_[A-Z]{2}_\d{5}/.test(p));
  if (/realtor\.com$/.test(host) && realtor) {
    const parts = realtor.split("_").filter((x) => !/^M\d/.test(x) && !/^(?:apt|unit|ste|suite)-/i.test(x));
    return parts.length >= 3 ? `${words(parts[0])}, ${parts.slice(1, -2).map(words).join(" ")}, ${parts.at(-2)} ${parts.at(-1)}` : null;
  }
  // redfin.com/SC/Columbia/1100-Gervais-St-29201/home/12345678
  if (/redfin\.com$/.test(host) && segs.length >= 3 && /^[A-Z]{2}$/.test(segs[0])) {
    const street = segs[2].replace(/-\d{5}$/, "").replace(unit, "");
    const zip = /-(\d{5})$/.exec(segs[2])?.[1];
    return `${words(street)}, ${words(segs[1])}, ${segs[0]}${zip ? ` ${zip}` : ""}`;
  }
  // zillow.com/homedetails/1100-Gervais-St-Columbia-SC-29201/12345678_zpid/, trulia and homes.com alike
  const seg = segs.find((p) => /^\d+[a-z]?-.*-[A-Za-z]{2}-\d{5}$/.test(p));
  return seg ? words(seg.replace(unit, "")) : null;
}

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
  if (LISTING_HOST.test(host)) {
    const address = listingAddress(url);
    return address ? { kind: "text", text: address } : null;
  }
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
  // HERE: share.here.com/l/34.0003,-81.0327,State%20House
  const here = /\/l\/(-?\d+(?:\.\d+)?),(-?\d+(?:\.\d+)?)(?:,([^/?]+))?/.exec(whole);
  if (here && /here\.com$/.test(host)) return point(+here[1], +here[2], here[3]?.replace(/\+/g, " ").trim() || name);
  for (const key of ["q", "query", "ll", "sll", "destination", "daddr", "center", "coordinate", "cp", "where1", "to", "map", "route"]) {
    let v = url.searchParams.get(key);
    if (!v) continue;
    if (key === "route") v = v.split(";").at(-1) ?? v; // OSM directions: "from;to", the destination
    if (key === "to") v = v.replace(/^ll\./, ""); // Waze: "to=ll.51.5,-0.12"
    if (key === "map") v = v.split(",").slice(0, 2).join(","); // HERE WeGo: "map=lat,lng,zoom,style"
    const m = /^\s*(-?\d+(?:\.\d+)?)\s*[,~ ]\s*\+?(-?\d+(?:\.\d+)?)\s*$/.exec(oneSpace(v));
    if (m) return point(+m[1], +m[2], name);
  }
  const mlat = url.searchParams.get("mlat");
  const mlon = url.searchParams.get("mlon");
  if (mlat && mlon) return point(+mlat, +mlon, name);
  const osm = /#map=\d+(?:\.\d+)?\/(-?\d+(?:\.\d+)?)\/(-?\d+(?:\.\d+)?)/.exec(whole);
  if (osm) return point(+osm[1], +osm[2], name);
  const search = /\/maps\/search\/(-?\d+(?:\.\d+)?),\s*\+?(-?\d+(?:\.\d+)?)/.exec(whole);
  if (search) return point(+search[1], +search[2], name);
  // directions: "/maps/dir/Current+Location/34.0003,-81.0331": the last stop
  const dir = [...whole.matchAll(/\/maps\/dir\/(?:[^@]*\/)?(-?\d+(?:\.\d+)?),\s*\+?(-?\d+(?:\.\d+)?)(?=\/|$|\?)/g)].at(-1);
  if (dir) return point(+dir[1], +dir[2], name);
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
export function parsePlace(text: string, opts: { grid?: boolean } = {}): ParsedPlace | null {
  const t = text.trim();
  if (t.length < 3) return null;
  const link = mapLink(t);
  if (link) return link;
  const short = oneSpace(t);
  if (short.length > MAX_COORDS) return null;
  return plusCode(short) ?? (opts.grid === false ? null : gridRef(short)) ?? decimalPair(short) ?? dms(short);
}

// --- British National Grid references, converted here (the OS's published method) ---

/**
 * "TQ 30270 79641", "TQ302796", "TQ 3079", or eastings and northings in metres ("530270,
 * 179641"): the middle of the square the reference names, as WGS84 [lng, lat].
 */
function gridRef(text: string): ParsedPlace | null {
  const t = text.trim().toUpperCase();
  const full = /^(\d{6})\s*[,\s]\s*(\d{6,7})$/.exec(t);
  let e: number;
  let n: number;
  if (full) {
    e = +full[1] + 0.5;
    n = +full[2] + 0.5;
  } else {
    const m = /^([HNOST])([A-HJ-Z])\s*(\d+)(?:\s+(\d+))?$/.exec(t);
    if (!m) return null;
    const digits = m[4] !== undefined ? [m[3], m[4]] : [m[3].slice(0, m[3].length / 2), m[3].slice(m[3].length / 2)];
    const [de, dn] = digits;
    // four digits at least: "SO14" and "NE12" are postcode districts, not 10 km squares
    if (de.length !== dn.length || de.length < 2 || de.length > 5 || (m[4] === undefined && m[3].length % 2)) return null;
    let l1 = m[1].charCodeAt(0) - 65;
    let l2 = m[2].charCodeAt(0) - 65;
    if (l1 > 7) l1--;
    if (l2 > 7) l2--;
    const e100 = ((l1 - 2) % 5) * 5 + (l2 % 5);
    const n100 = 19 - Math.floor(l1 / 5) * 5 - Math.floor(l2 / 5);
    if (e100 < 0 || e100 > 6 || n100 < 0 || n100 > 12) return null;
    const unit = 10 ** (5 - de.length);
    e = e100 * 100_000 + +de * unit + unit / 2;
    n = n100 * 100_000 + +dn * unit + unit / 2;
  }
  const at = osgbToWgs84(e, n);
  return at ? { kind: "point", at } : null;
}

/** OSGB36 eastings and northings to WGS84 longitude and latitude (good to about 5 m). */
export function osgbToWgs84(E: number, N: number): LngLat | null {
  if (!(E >= 0 && E <= 700_000 && N >= 0 && N <= 1_300_000)) return null;
  // Airy 1830 and the National Grid's projection
  const a = 6377563.396;
  const b = 6356256.909;
  const F0 = 0.9996012717;
  const lat0 = (49 * Math.PI) / 180;
  const lon0 = (-2 * Math.PI) / 180;
  const N0 = -100_000;
  const E0 = 400_000;
  const e2 = 1 - (b * b) / (a * a);
  const n = (a - b) / (a + b);
  const meridian = (lat: number) =>
    b *
    F0 *
    ((1 + n + (5 / 4) * n ** 2 + (5 / 4) * n ** 3) * (lat - lat0) -
      (3 * n + 3 * n ** 2 + (21 / 8) * n ** 3) * Math.sin(lat - lat0) * Math.cos(lat + lat0) +
      ((15 / 8) * n ** 2 + (15 / 8) * n ** 3) * Math.sin(2 * (lat - lat0)) * Math.cos(2 * (lat + lat0)) -
      (35 / 24) * n ** 3 * Math.sin(3 * (lat - lat0)) * Math.cos(3 * (lat + lat0)));
  let lat = lat0;
  let M = 0;
  do {
    lat = (N - N0 - M) / (a * F0) + lat;
    M = meridian(lat);
  } while (Math.abs(N - N0 - M) >= 0.00001);
  const s = Math.sin(lat);
  const nu = (a * F0) / Math.sqrt(1 - e2 * s * s);
  const rho = (a * F0 * (1 - e2)) / (1 - e2 * s * s) ** 1.5;
  const eta2 = nu / rho - 1;
  const t = Math.tan(lat);
  const sec = 1 / Math.cos(lat);
  const dE = E - E0;
  const VII = t / (2 * rho * nu);
  const VIII = (t / (24 * rho * nu ** 3)) * (5 + 3 * t * t + eta2 - 9 * t * t * eta2);
  const IX = (t / (720 * rho * nu ** 5)) * (61 + 90 * t * t + 45 * t ** 4);
  const X = sec / nu;
  const XI = (sec / (6 * nu ** 3)) * (nu / rho + 2 * t * t);
  const XII = (sec / (120 * nu ** 5)) * (5 + 28 * t * t + 24 * t ** 4);
  const XIIA = (sec / (5040 * nu ** 7)) * (61 + 662 * t * t + 1320 * t ** 4 + 720 * t ** 6);
  const phi = lat - VII * dE ** 2 + VIII * dE ** 4 - IX * dE ** 6;
  const lam = lon0 + X * dE - XI * dE ** 3 + XII * dE ** 5 - XIIA * dE ** 7;
  // OSGB36 to WGS84: through Cartesian coordinates, with the OS's Helmert transformation
  const nuA = a / Math.sqrt(1 - e2 * Math.sin(phi) ** 2);
  const x1 = nuA * Math.cos(phi) * Math.cos(lam);
  const y1 = nuA * Math.cos(phi) * Math.sin(lam);
  const z1 = (1 - e2) * nuA * Math.sin(phi);
  const sec2rad = Math.PI / (180 * 3600);
  const tx = 446.448;
  const ty = -125.157;
  const tz = 542.06;
  const sc = -20.4894e-6;
  const rx = 0.1502 * sec2rad;
  const ry = 0.247 * sec2rad;
  const rz = 0.8421 * sec2rad;
  const x2 = tx + (1 + sc) * x1 - rz * y1 + ry * z1;
  const y2 = ty + rz * x1 + (1 + sc) * y1 - rx * z1;
  const z2 = tz - ry * x1 + rx * y1 + (1 + sc) * z1;
  const aW = 6378137;
  const bW = 6356752.3142;
  const e2W = 1 - (bW * bW) / (aW * aW);
  const p = Math.hypot(x2, y2);
  let latW = Math.atan2(z2, p * (1 - e2W));
  for (let i = 0; i < 10; i++) {
    const nuW = aW / Math.sqrt(1 - e2W * Math.sin(latW) ** 2);
    latW = Math.atan2(z2 + e2W * nuW * Math.sin(latW), p);
  }
  const lngW = Math.atan2(y2, x2);
  return [round((lngW * 180) / Math.PI), round((latW * 180) / Math.PI)];
}

/** "33.99883, -81.02447" */
export function formatPoint([lng, lat]: LngLat): string {
  return `${lat.toFixed(5)}, ${lng.toFixed(5)}`;
}

export function inBBox([lng, lat]: LngLat, [w, s, e, n]: [number, number, number, number]): boolean {
  return lng >= w && lng <= e && lat >= s && lat <= n;
}

/** Whether a ring of [lon, lat] corners (closed or not) holds a point, by the even-odd rule. */
export function inRing([lng, lat]: LngLat, ring: readonly (readonly [number, number])[]): boolean {
  let inside = false;
  for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
    const [xi, yi] = ring[i];
    const [xj, yj] = ring[j];
    if (yi > lat !== yj > lat && lng < ((xj - xi) * (lat - yi)) / (yj - yi) + xi) inside = !inside;
  }
  return inside;
}

/** A region as far as "is this point in it?" goes: a manifest, or its entry in `regions.json`. */
export interface RegionExtent {
  bbox: [number, number, number, number];
  /** where the data is, when that is less than the box (the manifest's `area`) */
  area?: readonly (readonly [number, number])[];
}

/**
 * Whether a region has data at a point: inside its box, and inside its area when it names one
 * (North Carolina's box takes in Atlanta and Columbia; its roads stop at a ring round the state).
 */
export function inRegion(at: LngLat, region: RegionExtent): boolean {
  return inBBox(at, region.bbox) && (!region.area || inRing(at, region.area));
}
