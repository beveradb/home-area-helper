/**
 * Property-portal search links. Each portal takes a single drawn area as a Google encoded
 * polyline. To keep excluded areas (holes) excluded we cut a "keyhole": a hairline slit from
 * the outer ring to each hole, giving one ring that traces around the hole. Each separate
 * part of the result gets its own link.
 */

import polyline from "@mapbox/polyline";
import type { MultiPolygon, Position } from "geojson";
import { LocalProjection, type LngLat } from "./geo";
import { ringArea } from "./contour";
import { simplifyRing } from "./simplify";
import { effective, sourceParams, withLegacy } from "./homeFilters";

export type PortalId = "zoopla" | "rightmove" | "onthemarket" | "funda" | "finn" | "immoweb" | "fotocasa" | "athome" | "boligsiden" | "immoscout" | "bienici" | "imovirtual" | "otodom" | "idealista";

export interface PropertyPrefs {
  channel: "buy" | "rent";
  propertyType: "any" | "flats" | "houses";
  minBeds?: number;
  maxBeds?: number;
  minPrice?: number;
  maxPrice?: number;
  includeShared?: boolean;
  includeRetirement?: boolean;
  keywords?: string;
  /** home filters by their id in listings/hah_listings/filters.json */
  more?: Record<string, boolean | string | number>;
}

/**
 * Max characters for the URL-encoded polyline, per portal. Measured 2026-11-28 in Chrome: all
 * three accepted ~2,700-character polylines (438 vertices) and returned listings; Zoopla and
 * OnTheMarket honour keyhole holes, Rightmove ignores them (see docs/OPERATIONS.md).
 */
// (FINN's area is written out point by point, about 17 characters each; its budget is in the same
// measure as the others, the escaped polyline, at about 6 characters a point. A 300-point ring,
// 5,159 characters, came back whole on 2026-12-08: the budget is about 250 points)
export const POLYLINE_BUDGET: Record<PortalId, number> = { zoopla: 3500, rightmove: 3500, onthemarket: 3500, funda: 1450, finn: 1500, immoweb: 2200, fotocasa: 1500, athome: 520, boligsiden: 1500, immoscout: 1500, bienici: 1450, imovirtual: 1500, otodom: 1500 , idealista: 1250};
/** Portals that list only one channel (Boligsiden: homes for sale). Others take both. */
export const ONLY_CHANNEL: Partial<Record<PortalId, PropertyPrefs["channel"]>> = { boligsiden: "buy" };
export const MAX_PARTS = 8;
/** Portals that respect keyhole holes; others search the whole outer ring. */
export const HONOURS_HOLES: Record<PortalId, boolean> = { zoopla: true, rightmove: false, onthemarket: true, funda: false, finn: false, immoweb: false, fotocasa: false, athome: false, boligsiden: false, immoscout: false, bienici: false, imovirtual: false, otodom: false , idealista: false};

export interface PortalLink {
  portal: PortalId;
  part: number; // 1-based, largest first
  parts: number;
  areaKm2: number;
  url: string;
  vertices: number;
}

/** Join holes into the outer ring with zero-width slits; returns one closed ring. */
export function keyhole(rings: Position[][]): Position[] {
  const open = (r: Position[]) => (r.length > 1 && r[0][0] === r[r.length - 1][0] && r[0][1] === r[r.length - 1][1] ? r.slice(0, -1) : r.slice());
  let ring = open(rings[0]);
  // attach holes from the east so earlier slits don't block later ones
  const holes = rings.slice(1).map(open).sort((a, b) => Math.max(...b.map((p) => p[0])) - Math.max(...a.map((p) => p[0])));
  for (const hole of holes) {
    let bi = 0;
    let bj = 0;
    let bd = Infinity;
    for (let i = 0; i < ring.length; i++)
      for (let j = 0; j < hole.length; j++) {
        const d = (ring[i][0] - hole[j][0]) ** 2 + (ring[i][1] - hole[j][1]) ** 2;
        if (d < bd) {
          bd = d;
          bi = i;
          bj = j;
        }
      }
    const around = [...hole.slice(bj), ...hole.slice(0, bj), hole[bj]];
    ring = [...ring.slice(0, bi + 1), ...around, ...ring.slice(bi)];
  }
  return [...ring, ring[0]];
}

function encode(ringLngLat: Position[]): string {
  return polyline.encode(ringLngLat.map(([lon, lat]) => [lat, lon] as [number, number]), 5);
}

/**
 * Simplify a polygon (in lon/lat) until its keyholed, encoded, URL-escaped ring fits `budget`.
 * Holes that would collapse are dropped (they're smaller than the tolerance).
 */
export function fitPolygon(rings: Position[][], budget: number): { ring: Position[]; encoded: string } {
  const proj = new LocalProjection(rings[0][0] as LngLat);
  const ringsM = rings.map((r) => r.map((p) => proj.toXY(p as LngLat) as Position));
  let tol = 0;
  for (let attempt = 0; attempt < 40; attempt++) {
    const simplified = ringsM.map((r) => simplifyRing(r, tol));
    const kept = [simplified[0], ...simplified.slice(1).filter((h) => h.length >= 4 && Math.abs(ringArea(h)) > tol * tol * 4)];
    const ring = keyhole(kept).map(([x, y]) => proj.toLngLat(x, y) as Position);
    const encoded = encode(ring);
    if (encodeURIComponent(encoded).length <= budget) return { ring, encoded };
    tol = tol === 0 ? 10 : tol * 1.4;
  }
  throw new Error("could not simplify polygon to fit the URL budget");
}

const qs = (params: Record<string, string | number | undefined | null>) =>
  Object.entries(params)
    .filter(([, v]) => v !== undefined && v !== null && v !== "")
    .map(([k, v]) => `${k}=${encodeURIComponent(String(v))}`)
    .join("&");

/**
 * Funda (the Netherlands): `custom_area` is a Google encoded polyline with LONGITUDE first
 * (tested in Chrome, 2026-12-06: koop and huur; a 301-point ring, 1,461 characters escaped, came
 * back whole; 1,450 is the budget). Price and bedrooms as `min-max`, as Funda's own search pages
 * write them (pyfunda's web search). Holes: untested, so not relied on.
 */
export function fundaUrl(_enc: string, p: PropertyPrefs, ring: Position[]): string {
  const range = (min?: number, max?: number) => (min === undefined && max === undefined ? undefined : `${min ?? ""}-${max ?? ""}`);
  return (
    `https://www.funda.nl/zoeken/kaart/${p.channel === "buy" ? "koop" : "huur"}?` +
    qs({
      custom_area: polyline.encode(ring.map(([lon, lat]) => [lon, lat] as [number, number]), 5),
      price: range(p.minPrice, p.maxPrice),
      bedrooms: range(p.minBeds, p.maxBeds),
    })
  );
}

/**
 * FINN.no (Norway): `polylocation` is the ring written out, longitude first: "lon lat,lon lat,…",
 * closed by repeating the first point (fetched 2026-12-08: a square over Grünerløkka came back as
 * "Egendefinert utsnitt" with 75 homes for sale and 107 to rent, every one inside it). Four
 * decimals (about 10 m) keep the link short. Holes: untested, so not relied on.
 */
export function finnUrl(_enc: string, p: PropertyPrefs, ring: Position[]): string {
  const pts = ring.map(([lon, lat]) => `${lon.toFixed(4)}+${lat.toFixed(4)}`).join("%2C");
  return `https://www.finn.no/realestate/${p.channel === "buy" ? "homes" : "lettings"}/search.html?polylocation=${pts}`;
}

/**
 * Boligsiden (Denmark, homes for sale only): `polygon` is the ring written out, longitude first:
 * "lon,lat|lon,lat|…", closed (checked 2026-12-08 through a Danish IP: the page said "Se 467
 * boliger til salg", the count Boligsiden's API gave for the same polygon). Five decimals.
 */
export function boligsidenUrl(_enc: string, _p: PropertyPrefs, ring: Position[]): string {
  const pts = ring.map(([lon, lat]) => `${lon.toFixed(5)}%2C${lat.toFixed(5)}`).join("%7C");
  return `https://www.boligsiden.dk/tilsalg?polygon=${pts}`;
}

/**
 * ImmoScout24 (Germany): `shape` is a Google encoded polyline, latitude first, the ring left open,
 * then base64 with `+` written `_`, `/` written `-` and `=` written `.` (the site's own drawn-area
 * links; fredy's notes). Checked 2026-12-08 through Firecrawl: the page said "… im gezeichneten
 * Suchgebiet" for `wohnung-mieten`, `haus-kaufen` and `immobilie-mieten`, its search
 * (`lastSearchApiUrl`) held our polyline whole for a 300-point ring (a 1,460 character `shape`, 1,510
 * escaped as a polyline), and it obeyed `price=-900000.0` and `numberofrooms=4.0-`. Rooms count the
 * living room, so bedrooms go as rooms less one. Holes: untested, so not relied on.
 */
export function immoscoutUrl(_enc: string, p: PropertyPrefs, ring: Position[]): string {
  const open = ring.length > 1 && ring[0][0] === ring[ring.length - 1][0] && ring[0][1] === ring[ring.length - 1][1] ? ring.slice(0, -1) : ring;
  const line = polyline.encode(open.map(([lon, lat]) => [lat, lon] as [number, number]), 5);
  const shape = btoa(line).replace(/\+/g, "_").replace(/\//g, "-").replace(/=/g, ".");
  const kind = p.propertyType === "flats" ? "wohnung" : p.propertyType === "houses" ? "haus" : "immobilie";
  const range = (min?: number, max?: number) => (min === undefined && max === undefined ? undefined : `${min === undefined ? "" : min.toFixed(1)}-${max === undefined ? "" : max.toFixed(1)}`);
  return (
    `https://www.immobilienscout24.de/Suche/shape/${kind}-${p.channel === "buy" ? "kaufen" : "mieten"}?shape=${shape}` +
    [["price", range(p.minPrice, p.maxPrice)], ["numberofrooms", range(p.minBeds === undefined ? undefined : p.minBeds + 1, p.maxBeds === undefined ? undefined : p.maxBeds + 1.5)]]
      .filter(([, v]) => v !== undefined)
      .map(([k, v]) => `&${k}=${encodeURIComponent(v as string)}`)
      .join("")
  );
}

/**
 * Immoweb (Belgium): `geoSearchAreas` is a Google encoded polyline, latitude first, the ring
 * closed (fetched 2026-12-08: a box round central Leuven returned 154 rentals, every one inside
 * it; the same ring longitude first returned none). A 401-point ring round Ghent (a 2,311 character
 * link) came back whole, and `minPrice`, `maxPrice` and `minBedroomCount` were obeyed (rentals,
 * 2026-12-08). Holes: untested, so not relied on.
 */
export function immowebUrl(enc: string, p: PropertyPrefs): string {
  return (
    `https://www.immoweb.be/en/search/house-and-apartment/${p.channel === "buy" ? "for-sale" : "for-rent"}?` +
    qs({ countries: "BE", geoSearchAreas: enc, minPrice: p.minPrice, maxPrice: p.maxPrice, minBedroomCount: p.minBeds, page: 1, orderBy: "relevance" })
  );
}

/**
 * athome.lu (Luxembourg): `geopolygon` is JSON, `{"polygon": [[lat, lon], …]}`, the ring closed
 * (fetched 2026-12-08: a 100-point ring, a 2,784 character link, returned rentals all inside it;
 * rings of 200 and 300 points returned an empty page, not an error, so the budget keeps a ring to
 * about 85 points). Four decimals (about 10 m). Holes: untested, so not relied on.
 */
export function athomeUrl(_enc: string, p: PropertyPrefs, ring: Position[]): string {
  const polygon = ring.map(([lon, lat]) => [Number(lat.toFixed(4)), Number(lon.toFixed(4))]);
  return `https://www.athome.lu/en/srp/?tr=${p.channel === "buy" ? "buy" : "rent"}&geopolygon=${encodeURIComponent(JSON.stringify({ polygon }))}`;
}

/**
 * Bien'ici (France): `limite` is a Google encoded polyline, latitude first, the ring closed, under
 * `/recherche/{location|achat}/zone-recherchee`; `camera` (zoom_lon_lat) is needed, or the site
 * searches its default view instead. Checked 2026-12-08 in headless Chrome: the page sent the
 * polyline unchanged as its search's `limit` for rings of 40, 200 and 300 points (a 1,409
 * character polyline), and a pentagon round central Lyon gave 514 rentals and 1,592 homes for
 * sale. Price and bedroom filters: not checked, so not passed. Holes: not relied on.
 */
export function bieniciUrl(enc: string, p: PropertyPrefs, ring: Position[]): string {
  const lons = ring.map((q) => q[0]);
  const lats = ring.map((q) => q[1]);
  const [w, e, s, n] = [Math.min(...lons), Math.max(...lons), Math.min(...lats), Math.max(...lats)];
  // a zoom that shows the whole area (a 256-pixel tile, a window about 1,000 pixels wide)
  const span = Math.max(e - w, (n - s) * 1.5, 1e-4);
  const zoom = Math.max(5, Math.min(16, Math.floor(Math.log2((360 * 4) / span))));
  const camera = `${zoom}_${((w + e) / 2).toFixed(5)}_${((s + n) / 2).toFixed(5)}`;
  return `https://www.bienici.com/recherche/${p.channel === "buy" ? "achat" : "location"}/zone-recherchee?limite=${encodeURIComponent(enc)}&camera=${camera}`;
}

/**
 * Idealista (Italy): `shape` is `((…))` round a Google encoded polyline, latitude first, the ring
 * closed, on the drawn-area path (`/aree/affitto-case/`, `/aree/vendita-case/`), as the site's own
 * "Disegna la tua zona" writes it. Fetched 2026-12-10 through Firecrawl: a 2 by 1 km box in central
 * Milan gave "607 case in affitto nella tua zona disegnata", every address on the page inside it; a
 * 251-point ring (1,272 characters escaped) gave "2.327 case in vendita nella tua zona disegnata" and
 * came back whole in the page's canonical link, so the budget stays under that. Homes of every kind
 * (`case`): the flats-only and price paths were not checked, so not passed. Holes: not relied on.
 */
export function idealistaUrl(enc: string, p: PropertyPrefs): string {
  return `https://www.idealista.it/aree/${p.channel === "buy" ? "vendita" : "affitto"}-case/?shape=%28%28${encodeURIComponent(enc)}%29%29`;
}

const FOTOCASA_DIGITS = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_-";

/**
 * Imovirtual (Portugal): `geometry` is a Google encoded polyline, latitude first, the ring closed, on
 * the whole country's results (`todo-o-pais`), as the site's own "Desenhar no mapa" writes it (its
 * search page reads `geometry` into `filterLocations.byGeometry`). Fetched 2026-12-09: a box of central
 * Lisbon gave "Casas e apartamentos para arrendar: Desenho no mapa", 980 rentals, all in the box's
 * parishes; a 300-point ring (1,559 characters escaped) came back whole, 1,975 flats for sale. The
 * path's kind (apartamento, moradia) narrows it: "any" asks for flats, most of the homes. Price and
 * bedroom filters: not checked, so not passed. Holes: not relied on.
 */
export function imovirtualUrl(enc: string, p: PropertyPrefs): string {
  const kind = p.propertyType === "houses" ? "moradia" : "apartamento";
  return `https://www.imovirtual.com/pt/resultados/${p.channel === "buy" ? "comprar" : "arrendar"}/${kind}/todo-o-pais?geometry=${encodeURIComponent(enc)}`;
}

/**
 * Otodom (Poland): the same platform as Imovirtual, so the same `geometry` (a Google encoded polyline,
 * latitude first, the ring closed) on the whole country's results (`cala-polska`). Fetched 2026-12-10: a
 * box of central Warsaw (20.99 to 21.03, 52.225 to 52.245) gave 966 flats to rent (the whole country has
 * about 25,700), the page's own `filterLocations` echoing the box; a 301-point ring (1,420 characters
 * escaped) came back whole, 247 houses for sale. The path's kind (mieszkanie, dom) narrows it: "any" asks
 * for flats, most of the homes. Price and room filters: not checked in a link, so not passed. robots.txt
 * disallows `/api/query` and `?…map=1`, not `geometry=`. Holes: not relied on.
 */
export function otodomUrl(enc: string, p: PropertyPrefs): string {
  const kind = p.propertyType === "houses" ? "dom" : "mieszkanie";
  return `https://www.otodom.pl/pl/wyniki/${p.channel === "buy" ? "sprzedaz" : "wynajem"}/${kind}/cala-polska?geometry=${encodeURIComponent(enc)}`;
}

/**
 * Fotocasa's code for a ring: Bing Maps' point compression, longitude first. Each point's
 * difference from the one before (in 1/100,000 degrees) is zig-zagged so it isn't negative, the
 * pair joined into one number, and that written in base 32, lowest digit first, 32 added to every
 * digit but the last. (The joined number passes 2^32: plain arithmetic, not bit shifts.)
 */
export function fotocasaCode(ring: Position[]): string {
  let out = "";
  let px = 0;
  let py = 0;
  for (const [lon, lat] of ring) {
    const x = Math.round(lon * 1e5);
    const y = Math.round(lat * 1e5);
    const zig = (n: number) => (n < 0 ? -2 * n - 1 : 2 * n);
    const a = zig(x - px);
    const b = zig(y - py);
    px = x;
    py = y;
    let d = ((a + b) * (a + b + 1)) / 2 + a;
    while (d > 0) {
      let q = d % 32;
      d = (d - q) / 32;
      if (d > 0) q += 32;
      out += FOTOCASA_DIGITS[q];
    }
  }
  return out;
}

/**
 * Fotocasa (Spain): `searchArea` is the ring in its own code (`fotocasaCode`), on the
 * whole-country path, so no place name is needed (fetched 2026-12-08: a 301-point ring over
 * Valencia, a 990 character link, returned homes for sale all inside it; a 101-point one rentals).
 * Holes: untested, so not relied on.
 */
export function fotocasaUrl(_enc: string, p: PropertyPrefs, ring: Position[]): string {
  return `https://www.fotocasa.es/es/${p.channel === "buy" ? "comprar" : "alquiler"}/viviendas/espana/todas-las-zonas/l?searchArea=${fotocasaCode(ring)}`;
}

export function zooplaUrl(enc: string, p: PropertyPrefs): string {
  const ch = p.channel === "buy" ? "for-sale" : "to-rent";
  const type = p.propertyType === "any" ? "property" : p.propertyType;
  return (
    `https://www.zoopla.co.uk/${ch}/map/${type}/uk/?` +
    qs({
      q: "",
      search_source: ch,
      radius: 0,
      price_frequency: p.channel === "rent" ? "per_month" : undefined,
      price_min: p.minPrice,
      price_max: p.maxPrice,
      beds_min: p.minBeds,
      beds_max: p.maxBeds,
      include_shared_accommodation: p.channel === "rent" ? String(!!p.includeShared) : undefined,
      include_shared_ownership: String(!!p.includeShared),
      include_retirement_home: String(!!p.includeRetirement),
      keywords: p.keywords,
      polyenc: enc,
    })
  );
}

export function rightmoveUrl(enc: string, p: PropertyPrefs): string {
  const ch = p.channel === "buy" ? "for-sale" : "to-rent";
  // every other filter from the catalogue (filters.json's "rightmove" templates), defaults and old preferences included
  const more = effective(withLegacy(p, "rightmove"), "rightmove", p.channel);
  return (
    `https://www.rightmove.co.uk/property-${ch}/find.html?` +
    `locationIdentifier=${encodeURIComponent(`USERDEFINEDAREA^{"polylines":"${enc}"}`)}&` +
    qs({
      minBedrooms: p.minBeds,
      maxBedrooms: p.maxBeds,
      minPrice: p.minPrice,
      maxPrice: p.maxPrice,
      ...Object.fromEntries(sourceParams("rightmove", p.channel, more)),
      keywords: p.keywords,
    })
  );
}

export function onthemarketUrl(enc: string, p: PropertyPrefs): string {
  const ch = p.channel === "buy" ? "for-sale" : "to-rent";
  const type = p.propertyType === "any" ? "property" : p.propertyType;
  return (
    `https://www.onthemarket.com/${ch}/${type}/uk/?` +
    qs({
      "min-bedrooms": p.minBeds,
      "max-bedrooms": p.maxBeds,
      "min-price": p.minPrice,
      "max-price": p.maxPrice,
      retirement: p.includeRetirement ? undefined : "false",
      "shared-ownership": p.includeShared ? undefined : "false",
      polygons0: enc,
      view: "map-list",
    })
  );
}

const BUILDERS: Record<PortalId, (enc: string, p: PropertyPrefs, ring: Position[]) => string> = {
  zoopla: zooplaUrl,
  rightmove: rightmoveUrl,
  onthemarket: onthemarketUrl,
  funda: fundaUrl,
  finn: finnUrl,
  immoweb: immowebUrl,
  fotocasa: fotocasaUrl,
  athome: athomeUrl,
  boligsiden: boligsidenUrl,
  immoscout: immoscoutUrl,
  bienici: bieniciUrl,
  imovirtual: imovirtualUrl,
  otodom: otodomUrl,
  idealista: idealistaUrl,
};

/** Links for one polygon of a result (one area), one per portal that can take it. */
export function areaLinks(rings: Position[][], prefs: PropertyPrefs, portals: PortalId[] = ["zoopla", "rightmove", "onthemarket"]): { portal: PortalId; url: string }[] {
  const out: { portal: PortalId; url: string }[] = [];
  for (const portal of portals) {
    if (ONLY_CHANNEL[portal] && ONLY_CHANNEL[portal] !== prefs.channel) continue;
    try {
      const fitted = fitPolygon(rings, POLYLINE_BUDGET[portal]);
      out.push({ portal, url: BUILDERS[portal](fitted.encoded, prefs, fitted.ring) });
    } catch {
      // a polygon that can't be simplified enough gets no link for this portal
    }
  }
  return out;
}

export function portalLinks(result: MultiPolygon, prefs: PropertyPrefs, portals: PortalId[] = ["zoopla", "rightmove", "onthemarket"]): PortalLink[] {
  if (!result.coordinates.length) return [];
  const withArea = result.coordinates.map((rings) => {
    const proj = new LocalProjection(rings[0][0] as LngLat);
    const area = rings.reduce((a, r, i) => a + (i ? -1 : 1) * Math.abs(ringArea(r.map((p) => proj.toXY(p as LngLat)))), 0);
    return { rings, area };
  });
  withArea.sort((a, b) => b.area - a.area);
  const parts = withArea.slice(0, MAX_PARTS);
  const links: PortalLink[] = [];
  parts.forEach(({ rings, area }, k) => {
    for (const portal of portals) {
      if (ONLY_CHANNEL[portal] && ONLY_CHANNEL[portal] !== prefs.channel) continue;
      let fitted: { ring: Position[]; encoded: string };
      try {
        fitted = fitPolygon(rings, POLYLINE_BUDGET[portal]);
      } catch {
        continue; // a pathological part that can't be simplified enough: no link rather than a crash
      }
      const { ring, encoded } = fitted;
      links.push({
        portal,
        part: k + 1,
        parts: withArea.length,
        areaKm2: area / 1e6,
        url: BUILDERS[portal](encoded, prefs, ring),
        vertices: ring.length,
      });
    }
  });
  return links;
}

/**
 * A rough link for a region with no site that takes an area's shape (`manifest.homeLinks`): a URL
 * template filled with the area's middle (`{lat}`, `{lon}`), the radius from there to its farthest
 * point (`{km}`, `{miles}`, or `{km:1,5,10}` rounded up to one the site offers) and its box
 * (`{west}`, `{south}`, `{east}`, `{north}`). Only templates tested against the site belong in a
 * manifest: a circle or box loses the area's shape, and the app says so.
 */
export function roughLink(template: string, rings: Position[][]): string {
  const outer = rings[0];
  const lons = outer.map((p) => p[0]);
  const lats = outer.map((p) => p[1]);
  const [west, east, south, north] = [Math.min(...lons), Math.max(...lons), Math.min(...lats), Math.max(...lats)];
  const mid: LngLat = [(west + east) / 2, (south + north) / 2];
  const proj = new LocalProjection(mid);
  const km = Math.max(...outer.map((p) => Math.hypot(...proj.toXY(p as LngLat)))) / 1000;
  const r = (v: number, d: number) => String(Math.round(v * 10 ** d) / 10 ** d);
  const values: Record<string, string> = {
    lat: r(mid[1], 5), lon: r(mid[0], 5), km: r(Math.ceil(km * 10) / 10, 1), miles: r(Math.ceil((km / 1.609344) * 10) / 10, 1),
    west: r(west, 5), south: r(south, 5), east: r(east, 5), north: r(north, 5),
  };
  return template.replace(/\{(\w+)(?::([\d.,]+))?\}/g, (all, name: string, steps?: string) => {
    if (name === "km" && steps) {
      const offered = steps.split(",").map(Number).filter((v) => v > 0).sort((a, b) => a - b);
      return String(offered.find((v) => v >= km) ?? offered[offered.length - 1]);
    }
    return name in values ? encodeURIComponent(values[name]) : all;
  });
}

