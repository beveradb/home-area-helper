/** How a home is put into words: on its pin, in its card, in the list and to a screen reader. */

import { cap, type Phrases } from "../words";
import { ENTRIES } from "./filters";
import type { Listing } from "./types";

const SOURCES: Record<string, string> = { redfin: "Redfin", realtor: "Realtor.com", rentcast: "RentCast", homesnz: "homes.co.nz", viewau: "view.com.au", homeq: "HomeQ", bienici: "Bien'ici", sreality: "Sreality", daft: "Daft.ie", propertypal: "PropertyPal", boligsiden: "Boligsiden", boligportal: "BoligPortal", fotocasa: "Fotocasa", immoscout: "ImmoScout24", centaline: "Centaline", casasapo: "Casa Sapo", flatfox: "Flatfox", city24: "City24", inmuebles24: "Inmuebles24", casasyterrenos: "Casas y Terrenos", willhaben: "willhaben", goplaceit: "Goplaceit", portalinmobiliario: "Portal Inmobiliario", otodom: "Otodom", subito: "Subito", ninetynine: "99.co", quintoandar: "QuintoAndar", zapimoveis: "ZAP Imóveis" };

/** The name people know a source by. */
export const sourceName = (source: string): string => SOURCES[source] ?? cap(source);

/** What the one button on a home says. RentCast has no listing page: its link is a web search. */
export const viewLabel = (l: Listing): string => (l.source === "rentcast" ? "Search for this address" : `View on ${sourceName(l.source)}`);

/** The price to sort and filter by: the home's own, or where a rental building's prices start. */
export const priceOf = (l: Listing): number | undefined => l.price ?? l.units?.minPrice ?? undefined;

const isRange = (l: Listing): boolean => l.price == null && l.units?.minPrice != null;

function money(n: number, l: Listing, w: Phrases): string {
  try {
    // the sign alone ("$720", not "NZ$720"): every home in a region is in that region's money
    return new Intl.NumberFormat(w.locale, { style: "currency", currency: l.currency || w.currencyCode, currencyDisplay: "narrowSymbol", maximumFractionDigits: 0 }).format(n);
  } catch {
    // a currency code the browser doesn't know
    return `${w.currency}${Math.round(n).toLocaleString(w.locale)}`;
  }
}

/** "$835,000", "$1,450/mo", "From $1,450/mo", "$720 pw"; null when the listing gives no price. */
export function priceText(l: Listing, w: Phrases): string | null {
  const p = priceOf(l);
  if (p == null) return null;
  const text = `${money(p, l, w)}${l.pricePeriod === "month" ? w.perMonth : l.pricePeriod === "week" ? w.perWeek : ""}`;
  return isRange(l) ? `From ${text}` : text;
}

// where a source's money isn't the locale's: its currency sign, and a rent it quotes by the week
const MONEY: Record<string, { sign: string; rentPer?: "week" }> = {
  funda: { sign: "€" },
  homesnz: { sign: "$", rentPer: "week" },
  viewau: { sign: "$", rentPer: "week" },
  oikotie: { sign: "€" },
  homeq: { sign: "kr" },
  bienici: { sign: "€" },
  sreality: { sign: "Kč" },
  daft: { sign: "€" },
  propertypal: { sign: "£" },
  boligsiden: { sign: "kr" },
  boligportal: { sign: "kr" },
  fotocasa: { sign: "€" },
  casasapo: { sign: "€" },
  immoscout: { sign: "€" },
  centaline: { sign: "$" },
  flatfox: { sign: "CHF" },
  city24: { sign: "€" },
  // Mexican pesos: "$", as Mexico writes them
  inmuebles24: { sign: "$" },
  casasyterrenos: { sign: "$" },
  willhaben: { sign: "€" },
  // Brazilian reais
  quintoandar: { sign: "R$" },
  zapimoveis: { sign: "R$" },
  // Chilean pesos: "$", as Chile writes them
  goplaceit: { sign: "$" },
  portalinmobiliario: { sign: "$" },
  otodom: { sign: "zł" },
  subito: { sign: "€" },
  // Singapore dollars: "S$", as Singapore writes them
  ninetynine: { sign: "S$" },
};

/** What the price fields of the filter form are called: "Rent, $ per week", "Price, €". */
export function priceLabel(source: string | null, rent: boolean, w: Phrases): string {
  const m = source ? MONEY[source] : undefined;
  const sign = m?.sign ?? w.currency;
  return rent ? `Rent, ${sign} per ${m?.rentPer ?? "month"}` : `Price, ${sign}`;
}

const trim = (n: number): string => String(Math.round(n * 10) / 10);

/** The few characters that fit on a pin: "$835k", "$1.2M", "$1,450", "from $1,450". Null with no price. */
export function pinText(l: Listing, w: Phrases): string | null {
  const p = priceOf(l);
  if (p == null) return null;
  // the symbol alone, as the locale writes it
  const symbol = money(0, l, w).replace(/[\d\s.,]/g, "") || w.currency;
  let short: string;
  if (l.pricePeriod || p < 10_000) short = `${symbol}${Math.round(p).toLocaleString(w.locale)}`;
  else if (p < 999_500) short = `${symbol}${Math.round(p / 1000)}k`;
  else short = `${symbol}${trim(p / 1_000_000)}M`;
  return isRange(l) ? `from ${short}` : short;
}

const bedWord = (n: number): string => (n === 0 ? "Studio" : `${trim(n)} ${n === 1 ? "bed" : "beds"}`);

/** "2 beds", "Studio", "Studio to 3 beds" for a building; null when unknown. */
export function bedsText(l: Listing): string | null {
  if (l.beds != null) return bedWord(l.beds);
  const lo = l.units?.minBeds;
  const hi = l.units?.maxBeds;
  if (lo == null && hi == null) return null;
  if (lo == null || hi == null || lo === hi) return bedWord((lo ?? hi)!);
  return `${lo === 0 ? "Studio" : trim(lo)} to ${bedWord(hi)}`;
}

export const bathsText = (l: Listing): string | null => (l.baths != null ? `${trim(l.baths)} ${l.baths === 1 ? "bath" : "baths"}` : null);

export const sizeText = (l: Listing, w: Phrases): string | null =>
  l.m2 != null && l.m2 > 0 ? `${Math.round(l.m2).toLocaleString(w.locale)} m²` : l.sqft != null && l.sqft > 0 ? `${Math.round(l.sqft).toLocaleString(w.locale)} sq ft` : null;

export function typeText(l: Listing, w: Phrases): string | null {
  if (!l.type || l.type === "other") return null;
  return cap({ house: "house", flat: w.flat, townhouse: "townhouse", land: "land" }[l.type]);
}

/** Beds, baths and size, for the line under the price. Only what the listing gives. */
export const factsOf = (l: Listing, w: Phrases): string[] => [bedsText(l), bathsText(l), sizeText(l, w)].filter((x): x is string => !!x);

/** The smaller facts: kind of home, the year it was built, anything but an ordinary "for sale". */
export function detailsOf(l: Listing, w: Phrases): string[] {
  const status = l.status && !/^(active|for sale|for rent)$/i.test(l.status) ? l.status : null;
  return [typeText(l, w), l.yearBuilt ? `Built ${l.yearBuilt}` : null, status].filter((x): x is string => !!x);
}

/** What a pin is called when it can't be seen: "$835,000, 2 beds, 158 Wentworth St". */
export function homeName(l: Listing, w: Phrases): string {
  return [priceText(l, w) ?? "Home", bedsText(l), l.address].filter(Boolean).join(", ");
}

/** Cheapest first; homes with no price last; then by address so the order holds still. */
export function sortHomes(list: Listing[]): Listing[] {
  return [...list].sort((a, b) => {
    const pa = priceOf(a);
    const pb = priceOf(b);
    if (pa != null && pb != null && pa !== pb) return pa - pb;
    if ((pa == null) !== (pb == null)) return pa == null ? 1 : -1;
    return (a.address ?? "").localeCompare(b.address ?? "") || a.id.localeCompare(b.id);
  });
}

/** "23 homes", "1 home" */
export const homesCount = (n: number): string => `${n.toLocaleString()} ${n === 1 ? "home" : "homes"}`;

/** "about 2 minutes", "about an hour": how long until a limit lifts. */
export function waitText(seconds: number): string {
  if (seconds < 90) return "a minute";
  const min = Math.ceil(seconds / 60);
  if (min < 60) return `${min} minutes`;
  const h = Math.round(min / 60);
  return h <= 1 ? "an hour" : `${h} hours`;
}

// tags shown on a card: what the listing itself says, not our inference from the address
const SAYS = new Map(ENTRIES.filter((e) => e.tag && e.id !== "wholeHouse" && e.id !== "bait" && ["musthave", "kinds", "listing"].includes(e.section)).map((e) => [e.tag!, e.label]));

/** "Student housing", "Dogs allowed": what the listing says that the filters go by. */
export const saysText = (l: Listing): string[] => [...new Set((l.tags ?? []).map((t) => SAYS.get(t)).filter((x): x is string => !!x))].slice(0, 6);

/** The listings service's evidence that a rental may be bait (listings/hah_listings/bait.py). */
interface BaitEvidence {
  copies?: number;
  copiesNotFound?: number;
  notFound?: boolean;
  rentShare?: number;
}

const inTen = (share: number | undefined): string => {
  const n = Math.round((share ?? 0) * 10);
  return n >= 10 ? "almost all" : n < 1 ? "some" : `${n} in 10`;
};

/** Why a rental may be a bait listing, in words, with what to do; null when nothing says it is. */
export function baitText(l: Listing): string | null {
  if (!l.tags?.includes("bait")) return null;
  const b = (l.extra?.bait ?? {}) as BaitEvidence;
  const parts = ["This may be a bait listing."];
  if (b.copies) parts.push(`The same words advertise ${b.copies.toLocaleString()} addresses, and ${inTen(b.copiesNotFound)} of them aren’t real addresses.`);
  if (b.notFound) parts.push("This address isn’t in our address data.");
  if (b.rentShare) parts.push(`The rent is ${Math.round(b.rentShare * 100)}% of what homes like it nearby ask.`);
  parts.push("See it in person before paying anything.");
  return parts.join(" ");
}
