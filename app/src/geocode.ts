/**
 * Geocoding from static files on the data host, with no third-party service:
 * - coordinates, map links and Plus Codes, read here (coords.ts);
 * - postcodes (UK: full or outward-only; US: five-digit ZIP codes) and a gazetteer of towns,
 *   stations, universities and hospitals (pipeline/hah/geocode.py);
 * - where the region has them, every other named thing in OpenStreetMap and its street
 *   addresses (pipeline/hah/find.py, which documents the files).
 */

import type { LngLat, RegionManifest } from "@homearea/engine";
import { formatPoint, inRegion, parsePlace, recoverPlusCode } from "./coords";

/** 2 for a number on the map, 1 for one placed along its block (Census ranges), 0 for none */
const numberRank = (n: { approx: boolean } | null) => (n ? (n.approx ? 1 : 2) : 0);

export interface PlaceResult {
  label: string;
  detail: string;
  kind: string;
  at: LngLat;
  /** a point outside this region's map: shown, but it can't be chosen here */
  outside?: boolean;
  /** not a place but a line of advice in the list (a short link we can't open) */
  note?: boolean;
}

export type NearEntry = [name: string, kind: string, lon: number, lat: number, rank: number];
/**
 * `alt`: other names it goes by, "; "-separated ("USC"); `admin`: which county or district it's
 * in, an index into the region's admin table (see AdminTable). Newer data only.
 */
type NameEntry = [name: string, kind: string, lon: number, lat: number, rank: number, ctx: string, alt?: string, admin?: number];

/** The region's admin table (pipeline/hah/admin.py): an entry per combination of county, district and state. */
interface AdminArea {
  names: string[];
  /** the one to show beside a result */
  show?: string;
  /** other names, matched but not shown ("SC", Welsh names) */
  also?: string[];
  /** outside the region's home state: ranked after places at home */
  away?: boolean;
}
interface AdminInfo {
  words: string[];
  show?: string;
  away: boolean;
}
/** How much an "away" place's rank counts: a tie goes to the place at home. */
const AWAY_RANK = 0.1;
/** Words in county names that people leave out or add ("County of Herefordshire", "Richland County"). */
const ADMIN_FILLER = new Set(["county", "borough", "district", "city", "council", "metropolitan", "royal", "parish", "of", "the"]);

/**
 * A lookup table with no prototype: a word from the data ("constructor", "toString") must never
 * find Object's own properties. (Found by comparing against Photon: a street word crashed search.)
 */
const table = <T,>(o: Record<string, T>): Record<string, T> => Object.assign(Object.create(null) as Record<string, T>, o);

/** How well a row's name, or any of its other names, answers the query. */
function bestFit(query: string[], e: NameEntry): number {
  const names = [e[0], ...(e[6] ? e[6].split("; ") : [])];
  return Math.max(...names.map((n) => nameFit(query, n)));
}

/**
 * Like bestFit, judged on the typed words found in the name, when the rest are in its context
 * (its town, county or kind). Words found only in the street of its address can't make it more
 * than a loose match ("Edinburgh Royal Infirmary" is not the Royal Oak on Infirmary Street),
 * unless they were typed after a comma (`afterComma`: "Riverbanks Zoo, 500 Wildlife Pkwy").
 */
function contextFit(query: string[], e: NameEntry, afterComma: string[] = [], whole = false): number {
  const names = [e[0], ...(e[6] ? e[6].split("; ") : [])];
  const ctx = e[5] ?? "";
  const street = ctx.includes(",") ? streetWords(ctx.slice(0, ctx.lastIndexOf(","))) : [];
  const town = streetWords(ctx.includes(",") ? ctx.slice(ctx.lastIndexOf(",") + 1) : ctx);
  return Math.max(
    ...names.map((n) => {
      const words = streetWords(n);
      const own = query.filter((t) => words.some((w) => w.startsWith(t)));
      if (!own.some((t) => !STOP.has(t))) return 0;
      const fit = nameFit(own, n);
      // the place said first ("Clemson University Clemson" is not University Terrace, Clemson):
      // a name is typed before where it is
      const first = query.findIndex((t) => own.includes(t));
      if (query.slice(0, first).some((t) => !STOP.has(t))) return Math.min(fit, 1);
      const onStreet = query.some((t) => !own.includes(t) && !STOP.has(t) && !afterComma.includes(t) && street.some((w) => w.startsWith(t)) && !town.some((w) => w.startsWith(t)));
      if (onStreet) return Math.min(fit, 1);
      // `whole` (named things, whose words include their context and areas): a word typed with the
      // name (before any comma) that the name lacks is at most a strong match, whatever else
      // accounts for it: "Empire State Building" is not the Empire Building, whose state ("New
      // York State") has the word
      const lacking = whole && query.some((t) => !own.includes(t) && !STOP.has(t) && !afterComma.includes(t));
      return lacking ? Math.min(fit, 2) : fit;
    }),
  );
}

const KIND_LABEL: Record<string, string> = table({
  city: "City",
  town: "Town",
  village: "Village",
  suburb: "Area",
  quarter: "Area",
  neighbourhood: "Neighbourhood",
  hamlet: "Hamlet",
  locality: "Place",
  isolated_dwelling: "Hamlet",
  island: "Island",
  county: "County",
  station: "Station",
  university: "University",
  hospital: "Hospital",
});

/** Words that describe a kind of place rather than name it: used to rank, not to match. */
const KIND_HINTS: Record<string, string> = table({
  station: "station", railway: "station", rail: "station", train: "station", stn: "station", tube: "station",
  metro: "station", subway: "station", tram: "station", stop: "station", metrolink: "station", dlr: "station",
  underground: "station", overground: "station",
  hospital: "hospital", university: "university", uni: "university",
});
/**
 * The local words, for names that leave them out: "Gare de Luxembourg" is the station called
 * Luxembourg. Only for the gazetteer: in a street they are its name ("Avenue de la Gare").
 */
const NAME_HINTS: Record<string, string> = table({
  ...KIND_HINTS,
  gare: "station", estacion: "station", estacio: "station", estacao: "station", stazione: "station", bahnhof: "station",
  dworzec: "station", nadrazi: "station", rautatieasema: "station",
  hopital: "hospital", sjukhuset: "hospital", sykehuset: "hospital", sygehus: "hospital", krankenhaus: "hospital",
  ospedale: "hospital", szpital: "hospital", nemocnice: "hospital", ziekenhuis: "hospital",
});
/**
 * Words naming a kind of thing, and the words of our kind labels that answer them ("Stamford
 * Bridge stadium", "BMW plant", "CAE airport"): a typed word that isn't in a name may be its kind.
 */
const KIND_WORDS: Record<string, string[]> = table({
  plant: ["factory", "industrial"], factory: ["factory", "industrial"], works: ["factory", "industrial"],
  airport: ["aerodrome", "airport"], ground: ["stadium"], stadium: ["stadium"], arena: ["stadium", "arena"],
  uni: ["university"], campus: ["university", "college"], base: ["base"], services: ["services"],
  mall: ["mall"], centre: ["mall"], center: ["mall"], park: ["park"], hospital: ["hospital"], school: ["school"],
  college: ["college", "school"], museum: ["museum"], zoo: ["zoo"], tree: ["attraction"], apartments: ["apartments", "residential"],
  estate: ["residential"], subdivision: ["residential"], junction: ["junction"],
});
const kindAnswers = (t: string, kind: string) => {
  const words = normalise(kind).split(" ");
  return (KIND_WORDS[t] ?? [t]).some((k) => words.includes(k));
};
/** Abbreviations of several words, spelled out before searching ("Shaw AFB"). */
const PHRASES: [RegExp, string][] = [
  [/\bafb\b/gi, "air force base"],
  [/\bmcas\b/gi, "marine corps air station"],
  [/\bintl\b/gi, "international"],
];

/** A full UK postcode; a typed "O" for the inward zero ("SW1A OAA") and a hyphen are forgiven. */
const FULL_PC = /\b([A-Z]{1,2}\d[A-Z\d]?)\s*-?\s*([\dO][A-Z]{2})\b/i;
/** A postcode sector ("LS6 1"): the outward code and the inward code's digit. */
const SECTOR_PC = /^([A-Z]{1,2}\d[A-Z\d]?)\s+(\d)$/i;
/** A whole US ZIP code as typed, with or without the +4. */
const ZIP = /^(\d{5})(?:-\d{4})?$/;
/** A ZIP code somewhere in free text ("…, Charleston, SC 29401"). */
const ZIP_IN_TEXT = /\b(\d{5})(?:-\d{4})?\b/;
const OUTWARD_PC = /^([A-Z]{1,2}\d[A-Z\d]?)$/i;
/** A Dutch postcode: four digits, the first not 0, then two letters ("1012 LG", "1012lg"). */
const NL_PC = /\b([1-9]\d{3})\s?([a-z]{2})\b/i;
/** A Dutch postcode's four digits alone: its area ("1012"). */
const NL_PC4 = /^[1-9]\d{3}$/;
/**
 * The end of a Dutch street name written as one word ("Kalverstraat", "Prins Hendrikkade", and
 * "Kalverstr" half-typed): enough to look for a street with no number given.
 */
// (not endings that towns share: "-dam", "-hoven", "-veld", "-park" would make Amsterdam,
// Eindhoven and Vondelpark street searches too)
const DUTCH_STREET_END = /(?:straat|str|weg|laan|plein|gracht|kade|singel|dijk|steeg|dreef|plantsoen|markt|burgwal|baan|allee|boulevard)$/;
/** A Dutch street that starts with an ordinal ("2e Weteringdwarsstraat", "1ste …"): not a house number. */
const DUTCH_ORDINAL = /^\d{1,2}(?:e|ste|de)\s+\D/i;

/**
 * How addresses are written in a language other than English (the manifest's `geocode.language`).
 * `numberAfter`: the house number follows the street ("Damrak 1", "Storgata 5", "Calle Mayor 3").
 * `streetEnd`: the end of a street name written as one word, enough to look for a street with no
 * number given ("Kalverstraat", "Storgata", "Hauptstrasse"); tested on a word with its marks
 * folded ("vägen" is "vagen", "straße" "strasse"), and never an ending towns share. `streetStart`:
 * the kinds of street that come first ("rue de Rivoli", "calle Mayor", "via Roma"): enough to
 * look for a street, and never the word to look one up by (keep in step with LANGUAGE_GENERIC in
 * pipeline/hah/find.py). `ordinal`: a street that starts with one ("2e Weteringdwarsstraat").
 */
interface Language {
  numberAfter?: boolean;
  streetEnd?: RegExp;
  streetStart?: Set<string>;
  ordinal?: RegExp;
  /** a number written "1896/46" is the building's register number, then the number on the street: the second is the address (Czech) */
  streetNumberAfterSlash?: boolean;
  /** short forms written out before the search reads the words ("Hauptstr. 1" is "Hauptstraße 1") */
  shortForms?: [RegExp, string][];
  /** words that start an address in a hamlet rather than on a street ("Lugar Onao 19", "Aldea Granda 11"): such an address is placed at the hamlet when no street answers */
  placeStart?: Set<string>;
  /** the language's articles, which start many place names ("El Ejido", "Sa Pobla"): never the word a name is looked up by (LANGUAGE_NAME_STOP in pipeline/hah/geocode.py) */
  nameStop?: Set<string>;
  /** articles an address register leaves out of street names ("Rua das Flores" filed as "Rua Flores"): typed, they are not missing from the name */
  streetArticles?: Set<string>;
  /**
   * kinds of street that come first and that a name may carry or leave off ("ul. Marszałkowska" is
   * "Marszałkowska", "al. Jerozolimskie" may be "Aleje Jerozolimskie"), each word to the kind it
   * means ("" for the usual kind, which names leave off): typed, never missing from a name; a name
   * of the kind typed is the better answer
   */
  streetKinds?: Map<string, string>;
  /** how people shorten and pad an address in this language, put the way the index has it ("C/ Mayor, 5, 3º B" is "Calle Mayor 5") */
  tidy?: (text: string) => string;
}

/** Spanish (and Catalan, Galician) kinds of street as people shorten them, with or without a full stop. */
const SPANISH_ABBREVIATIONS: [RegExp, string][] = [
  [/(?<![\p{L}\d])c\s*\/\s*/giu, "Calle "], // "C/ Mayor", "c/mayor"
  [/(?<![\p{L}\d])(?:cl|cll|clle)\.?(?=\s)/giu, "Calle"],
  [/(?<![\p{L}\d])(?:avda|avd|avnda|av)\.?(?=\s)/giu, "Avenida"],
  [/(?<![\p{L}\d])(?:pza|plza|pl)\.?(?=\s)/giu, "Plaza"],
  [/(?<![\p{L}\d])(?:p\.?\s?º|pº|pso|po)\.?(?=\s)/giu, "Paseo"],
  [/(?<![\p{L}\d])(?:ctra|crta)\.?(?=\s)/giu, "Carretera"],
  [/(?<![\p{L}\d])(?:trav|trva|tvra)\.?(?=\s)/giu, "Travesía"],
  [/(?<![\p{L}\d])urb\.?(?=\s)/giu, "Urbanización"],
  [/(?<![\p{L}\d])rbla\.?(?=\s)/giu, "Rambla"],
  [/(?<![\p{L}\d])(?:pg|pgde)\.?(?=\s)/giu, "Passeig"],
  [/(?<![\p{L}\d])(?:gta|glta)\.?(?=\s)/giu, "Glorieta"],
  [/(?<![\p{L}\d])(?:cmno|cno)\.?(?=\s)/giu, "Camino"],
  [/(?<![\p{L}\d])(?:pje|psje)\.?(?=\s)/giu, "Pasaje"],
  [/(?<![\p{L}\d])(?:ronda|rda)\.?(?=\s)/giu, "Ronda"],
  // Mexico's ("Blvd. Agua Caliente", "Calz. de Tlalpan", "Priv. Valle Dorado", "Cda. Pino", "Prol. Reforma")
  [/(?<![\p{L}\d])(?:blvd|blvr|bvd|blv)\.?(?=\s)/giu, "Boulevard"],
  [/(?<![\p{L}\d])calz\.?(?=\s)/giu, "Calzada"],
  [/(?<![\p{L}\d])priv\.?(?=\s)/giu, "Privada"],
  [/(?<![\p{L}\d])cda\.?(?=\s)/giu, "Cerrada"],
  [/(?<![\p{L}\d])prol\.?(?=\s)/giu, "Prolongación"],
  [/(?<![\p{L}\d])cto\.?(?=\s)/giu, "Circuito"],
  [/(?<![\p{L}\d])and\.(?=\s)/giu, "Andador"],
  [/(?<![\p{L}\d])(?:cjón|cjon|callejón)\.?(?=\s)/giu, "Callejón"],
  [/(?<![\p{L}\d])rtno\.?(?=\s)/giu, "Retorno"],
  [/(?<![\p{L}\d])c\.\s?p\.?\s*(?=\d{5})/giu, ""], // "C.P. 06600": the postcode
  [/(?<![\p{L}\d])(?:cdmx|c\.d\.m\.x\.?|d\.f\.|ciudad de méxico, cdmx)(?![\p{L}\d])/giu, "Ciudad de México"], // Mexico City, as written
  [/(?<![\p{L}\d])pol\.?(?:\s+ind\.?)?(?=\s)/giu, "Polígono"],
  // Chile's ("Gral. Bustamante", "Pdte. Riesco", "Libertador B. O'Higgins")
  [/(?<![\p{L}\d])gral\.?(?=\s)/giu, "General"],
  [/(?<![\p{L}\d])pdte\.?(?=\s)/giu, "Presidente"],
  [/(?<![\p{L}\d])libertador\s+b\.\s*(?=o.higgins)/giu, "Libertador Bernardo "],
];
/** What follows the number in a Spanish address and isn't the street's: floor and door ("3º 2ª", "2º izq.", "bajo B"), staircase, block. */
/** What follows the number in a Mexican address and isn't the street's: the flat or unit ("Int. 4", "Depto. 302", "Local 5").
 * The word ends at a full stop or a space: "Calle Mayor 12, Torrevieja" keeps its town. */
const MEXICAN_UNIT = /(?<=\d[a-z]?)(?:\s*,\s*|\s+)(?:int|interior|depto|dpto|dto|departamento|depa|local|loc|piso|edif|edificio|torre|of|oficina|block|blk)(?:\.\s*|\s+)[a-z\d-]{1,6}(?=\s*(?:,|$))/giu;
/** Chile's regions as written at the end of an address ("Santiago, Región Metropolitana", "Viña del Mar, V Región", "RM"): not a town. */
const CHILEAN_REGION_PART = /^(?:regi[oó]n\s+(?:metropolitana|de\s+\p{L}.*|del\s+\p{L}.*|\p{L}+)|(?:[ivx]{1,4}|\d{1,2})(?:ª|a)?\s+regi[oó]n|r\.?\s?m\.?)$/iu;
/** Mexico's states as written at the end of an address ("Monterrey, N.L.", "León, Gto."), letters only, lower case. */
const MEXICAN_STATES: Record<string, string> = {
  ags: "Aguascalientes", bc: "Baja California", bcs: "Baja California Sur", camp: "Campeche", chis: "Chiapas", chih: "Chihuahua",
  coah: "Coahuila", dgo: "Durango", gto: "Guanajuato", gro: "Guerrero", hgo: "Hidalgo", jal: "Jalisco", edomex: "Estado de México",
  mex: "Estado de México", mich: "Michoacán", mor: "Morelos", nay: "Nayarit", nl: "Nuevo León",
  oax: "Oaxaca", pue: "Puebla", qro: "Querétaro", qroo: "Quintana Roo", slp: "San Luis Potosí", sin: "Sinaloa", son: "Sonora",
  tab: "Tabasco", tamps: "Tamaulipas", tlax: "Tlaxcala", ver: "Veracruz", yuc: "Yucatán", zac: "Zacatecas",
};
const COLONIA_PART = /^(?:(?:col|colonia|fracc|fraccionamiento|barrio|unidad habitacional|u\.\s?h)\.?\s+\S.*|(?:zona\s+)?centro(?:\s+hist[oó]rico)?)$/iu;
const SPANISH_MONTHS = "enero|febrero|marzo|abril|mayo|junio|julio|agosto|septiembre|setiembre|octubre|noviembre|diciembre";
const SPANISH_DATED_STREET = new RegExp(`^(\\s*(?:\\p{L}[^,\\d]*\\s)?\\d{1,2}(?:\\.?\\s?[ºo°])?\\s+(?:de\\s+)?(?:${SPANISH_MONTHS})(?:\\s+de\\s+\\d{4})?)\\s+(\\d{1,5}[a-z]?)(?![\\p{L}\\d])(.*)$`, "iu");
const SPANISH_FLAT =
  /(?<=\d[a-z]?)(?:(?:\s*,\s*|\s+)(?:(?:\d{1,2}\s?[ºª°]|\d{1,2}(?:er|r|n|t|o|a)\b|piso\s+\d+|planta\s+\d+|bajo|bj|entresuelo|entlo|ático|atico|principal|pral)\.?(?:\s*(?:[a-z]\b|\d{1,2}\s?[ºª°]?|izq(?:uierda|da)?|dcha|dch|der(?:echa)?|centro|ctro|int(?:erior)?|ext(?:erior)?)\.?)*|(?:esc(?:alera)?|bl(?:oque|q)?|pta|puerta|portal|local|apto|apartamento)\.?\s*[a-z\d]{1,3}))+(?=\s*(?:,|$))/giu;

/**
 * A Spanish address as the index has it: abbreviations spelled out ("C/", "Avda.", "Pº"), "nº"
 * dropped, "s/n" (no number) dropped, the number moved up when a comma divides it from its street
 * ("C/ Mayor, 5"), and the floor and door after it left out ("…, 3º 2ª").
 */
export function tidySpanish(text: string): string {
  let t = text.replace(/\s+/g, " ").trim();
  for (const [re, word] of SPANISH_ABBREVIATIONS) t = t.replace(re, word);
  t = t
    // a numbered street with its door after "#" or "No." ("Calle 60 #500", Mérida): the door first, as the
    // street's own number would otherwise be read as the door; and Mérida's cross streets ("x 55 y 57") left out
    .replace(/(?<=\d[a-z]?)\s+(?:x|por)\s+\d{1,3}[a-z]?(?:\s+y\s+\d{1,3}[a-z]?)?(?=\s*(?:,|$))/giu, "")
    .replace(/^(\s*(?:calle|avenida|av\.?|c\.)\s+\d{1,3}[a-z]?(?:\s+(?:norte|sur|oriente|poniente|bis|[ab]))?)\s*(?:#|n[oº°]\.?|núm\.?)\s*(\d{1,5}[a-z]?)(?![\p{L}\d])/iu, "$2 $1")
    .replace(/(?<![\p{L}\d])(?:n\.?\s?º|nº|n°|núm|num|número|numero|no)\.?\s*(?=\d)/giu, "") // "nº 5", "núm. 5"
    .replace(/(?<![\p{L}\d])#\s*(?=\d)/gu, "") // "#12" (Mexico)
    .replace(/(?<![\p{L}\d])s\s*\/\s*n(?![\p{L}\d])\.?/giu, "") // "s/n": sin número
    .replace(/(?<=[\p{L}.])\s*,\s*(\d{1,4}[a-z]?)(?=\s*(?:,|$|\s+\d{1,2}\s?[ºª°]|\s+(?:bajo|piso|planta|esc|pta|puerta)\b))/iu, " $1"); // "Calle Mayor, 5"
  // twice: a Chilean flat is often two parts ("Block 3 Depto. 21")
  t = t.replace(SPANISH_FLAT, "").replace(MEXICAN_UNIT, "").replace(MEXICAN_UNIT, "");
  // a Chilean region as the last part ("…, Santiago, Región Metropolitana"): the town before it is the place
  const lastPart = t.slice(t.lastIndexOf(",") + 1).trim();
  if (t.split(",").length > 2 && CHILEAN_REGION_PART.test(lastPart)) t = t.slice(0, t.lastIndexOf(","));
  // a Mexican address names its colonia between the street and the town ("…, Col. Roma Norte, 06700
  // Ciudad de México"): not a town, and a part that is no town near the street sinks it, so a part
  // marked as a colonia or a district, or the town's "Centro", is left out when a town follows it
  const parts = t.split(",");
  if (parts.length > 2)
    t = [parts[0], ...parts.slice(1, -1).filter((p) => !COLONIA_PART.test(p.trim())), parts[parts.length - 1]].join(",");
  // a state's short form as the last part ("N.L.", "Gto.", "Edo. Méx."): its name
  const last = t.slice(t.lastIndexOf(",") + 1);
  const state = t.includes(",") ? MEXICAN_STATES[last.normalize("NFD").replace(/[^a-z]/gi, "").toLowerCase()] : undefined;
  if (state && /[.]|^\s*[A-Z]{2,5}\s*$/.test(last)) t = t.slice(0, t.lastIndexOf(",") + 1) + " " + state;
  // a street named after a date ("Calle 5 de Mayo 12", "16 de Septiembre 45"): its door number is the
  // last number, put first so that the date stays the street's ("12 Calle 5 de Mayo")
  t = t
    .split(",")
    .map((part) => part.replace(SPANISH_DATED_STREET, (_m, street: string, n: string, rest: string) => `${n} ${street.trim()}${rest}`))
    .join(",");
  return t
    .replace(/\s*,\s*(?:,\s*)*/g, ", ")
    .replace(/^[,\s]+|[,\s]+$/g, "")
    .replace(/\s+/g, " ");
}
/** Portuguese kinds of street and titles as people shorten them ("R. Augusta", "Av. da Liberdade", "Pç. do Comércio", "Dr."). */
const PORTUGUESE_ABBREVIATIONS: [RegExp, string][] = [
  // "R." always; a bare "R" only where it starts the address or a part ("R Augusta 5")
  [/(?<![\p{L}\d])r\.\s*(?=\p{L})/giu, "Rua "],
  [/(?:^|(?<=,\s*))r\s+(?=\p{L}{2})/giu, "Rua "],
  [/(?<![\p{L}\d])(?:av|avd|avda|av\.ª|avª)\.?(?=\s)/giu, "Avenida"],
  [/(?<![\p{L}\d])(?:pç|pça|pc)\.?(?=\s)/giu, "Praça"],
  [/(?<![\p{L}\d])(?:pct|pcta)\.?(?=\s)/giu, "Praceta"],
  [/(?<![\p{L}\d])(?:tv|trav|tvª|tv\.ª)\.?(?=\s)/giu, "Travessa"],
  [/(?<![\p{L}\d])(?:lg|lgo)\.?(?=\s)/giu, "Largo"],
  [/(?<![\p{L}\d])(?:estr|est)\.?(?=\s)/giu, "Estrada"],
  [/(?<![\p{L}\d])(?:cç|calç)\.?(?=\s)/giu, "Calçada"],
  [/(?<![\p{L}\d])al\.(?=\s)/giu, "Alameda"],
  [/(?<![\p{L}\d])bc\.?(?=\s)/giu, "Beco"],
  [/(?<![\p{L}\d])urb\.?(?=\s)/giu, "Urbanização"],
  [/(?<![\p{L}\d])qta\.?(?=\s)/giu, "Quinta"],
  [/(?<![\p{L}\d])(?:b\.º|bº|b\.°)(?=\s)/giu, "Bairro"],
  [/(?<![\p{L}\d])rot\.?(?=\s)/giu, "Rotunda"],
  // titles in a street's name: OpenStreetMap spells them out
  [/(?<![\p{L}\d])dr\.(?=\s)/giu, "Doutor"],
  [/(?<![\p{L}\d])dra\.(?=\s)/giu, "Doutora"],
  [/(?<![\p{L}\d])(?:eng|engº|eng\.º)\.?(?=\s)/giu, "Engenheiro"],
  [/(?<![\p{L}\d])prof\.?(?=\s)/giu, "Professor"],
  [/(?<![\p{L}\d])sto\.(?=\s)/giu, "Santo"],
  [/(?<![\p{L}\d])sta\.(?=\s)/giu, "Santa"],
  [/(?<![\p{L}\d])s\.(?=\s)/giu, "São"],
  [/(?<![\p{L}\d])gen\.(?=\s)/giu, "General"],
  [/(?<![\p{L}\d])cons\.(?=\s)/giu, "Conselheiro"],
  [/(?<![\p{L}\d])visc\.(?=\s)/giu, "Visconde"],
  [/(?<![\p{L}\d])pe\.(?=\s)/giu, "Padre"],
  // Brazil's (2026-12-10): kinds of street and the titles in their names ("Rod. Anhanguera", "R. Cel. Oscar
  // Porto", "Av. Mal. Floriano", "Pça. N. Sra. da Paz", "Jd. Paulista")
  [/(?<![\p{L}\d])rod\.?(?=\s)/giu, "Rodovia"],
  [/(?<![\p{L}\d])(?:cel|cor)\.(?=\s)/giu, "Coronel"],
  [/(?<![\p{L}\d])mal\.(?=\s)/giu, "Marechal"],
  [/(?<![\p{L}\d])(?:pres|presid)\.(?=\s)/giu, "Presidente"],
  [/(?<![\p{L}\d])gov\.(?=\s)/giu, "Governador"],
  [/(?<![\p{L}\d])dep\.(?=\s)/giu, "Deputado"],
  [/(?<![\p{L}\d])sen\.(?=\s)/giu, "Senador"],
  [/(?<![\p{L}\d])des\.(?=\s)/giu, "Desembargador"],
  [/(?<![\p{L}\d])brig\.(?=\s)/giu, "Brigadeiro"],
  [/(?<![\p{L}\d])alm\.(?=\s)/giu, "Almirante"],
  [/(?<![\p{L}\d])cap\.(?=\s)/giu, "Capitão"],
  [/(?<![\p{L}\d])ten\.(?=\s)/giu, "Tenente"],
  [/(?<![\p{L}\d])maj\.(?=\s)/giu, "Major"],
  [/(?<![\p{L}\d])sgt\.(?=\s)/giu, "Sargento"],
  [/(?<![\p{L}\d])mons\.(?=\s)/giu, "Monsenhor"],
  [/(?<![\p{L}\d])n\.\s?(?:sra|s)\.(?=\s)/giu, "Nossa Senhora"],
  [/(?<![\p{L}\d])sra\.(?=\s)/giu, "Senhora"],
  [/(?<![\p{L}\d])jd\.?(?=\s)/giu, "Jardim"],
  [/(?<![\p{L}\d])vl\.(?=\s)/giu, "Vila"],
  [/(?<![\p{L}\d])pq\.(?=\s)/giu, "Parque"],
  // "D." is Dom or Dona: left out, the rest of the name finds the street
  [/(?<![\p{L}\d])d\.\s*(?=\p{L})/giu, ""],
];
/** What follows the number in a Brazilian address and isn't the street's: the flat, block, house or room
 * ("apto 42", "ap. 12B", "bloco A", "bl. 3", "casa 2", "sala 501", "conj. 12", "lote 5", "fundos"). The part
 * must hold a number or a single letter: "…, Casa Verde" is a bairro. */
const BRAZILIAN_UNIT =
  /(?<=\d[a-z]?)(?:(?:\s*,\s*|\s+)(?:(?:apto|apt|ap|apartamento|bloco|bl|casa|cs|sala|sl|conj|conjunto|cj|andar|loja|lj|lote|lt|quadra|qd|torre|box)(?:\.\s*|\s+|(?=\d))(?:\d[\da-z-]{0,5}|[a-z](?![\p{L}\d]))|fundos|t[ée]rreo|cobertura))+(?=\s*(?:,|$))/giu;
/** Brazil's states as written after the town ("São Paulo - SP", "Niterói/RJ"). */
const BRAZILIAN_STATES = "ac|al|ap|am|ba|ce|df|es|go|ma|mt|ms|mg|pa|pb|pr|pe|pi|rj|rn|rs|ro|rr|sc|sp|se|to";
const BRAZILIAN_STATE_PART = new RegExp(`^\\s*(?:${BRAZILIAN_STATES})\\s*$`, "iu");
const BRAZILIAN_CEP = /(?<![\d-])\d{2}\.?\d{3}-\d{3}(?![\d-])/u;
/**
 * A Brazilian address as the index has it (`tidyPortuguese` runs this first): parts divided by a
 * hyphen written as parts ("Rua Augusta, 123 - Consolação, São Paulo - SP, 01305-000"), the state's
 * two letters after the town left out, "CEP" before the code left out and the code put last
 * ("01310-100 São Paulo"), and the bairro between the street and the town left out: an address with
 * a number, then parts, then the town keeps the first and the last.
 */
export function tidyBrazilian(text: string): string {
  let t = text
    .replace(/\s+[-–—]\s+/gu, ", ") // "123 - Consolação", "São Paulo - SP"
    .replace(new RegExp(`(?<=\\p{L})\\s*/\\s*(?:${BRAZILIAN_STATES})(?![\\p{L}\\d])`, "giu"), "") // "Niterói/RJ"
    .replace(/(?<![\p{L}\d])cep\s*:?\s*(?=\d)/giu, ""); // "CEP 01310-100", "CEP: 01310-100"
  const brazilian = BRAZILIAN_CEP.test(t) || t.split(",").slice(1).some((p) => BRAZILIAN_STATE_PART.test(p)) || t !== text;
  if (!brazilian) return text;
  // the state as a part of its own ("…, São Paulo, SP"): left out
  let parts = t.split(",").filter((p, i) => i === 0 || !BRAZILIAN_STATE_PART.test(p));
  // the CEP before the town ("01310-100 São Paulo"): its own part, last
  const cep = parts.map((p) => BRAZILIAN_CEP.exec(p)?.[0]).find(Boolean);
  if (cep) {
    parts = parts.map((p) => p.replace(cep, "").trim()).filter((p, i) => i === 0 || p);
  }
  // the country at the end stays at the end (the search drops it)
  const country = parts.length > 1 && /^\s*(?:brasil|brazil)\s*$/iu.test(parts[parts.length - 1]) ? parts.pop() : undefined;
  // "Rua Augusta, 123, Consolação, São Paulo": the number joins its street (one named with a number too,
  // "Rua 7 de Setembro, 200"; not one that already ends in its number), then the bairro goes
  if (parts.length > 1 && /^\s*\d{1,5}[a-z]?\s*$/iu.test(parts[1]) && /\p{L}/u.test(parts[0]) && !/\d[a-z]?\s*$/iu.test(parts[0])) {
    parts = [`${parts[0].trim()} ${parts[1].trim()}`, ...parts.slice(2)];
  }
  // the flat, block or house after the number ("…, apto 42"), in its own part or not
  parts = parts.join(",").replace(BRAZILIAN_UNIT, "").split(",");
  if (parts.length > 2 && /\d/.test(parts[0])) parts = [parts[0], parts[parts.length - 1]];
  t = [...parts, ...(cep ? [cep] : []), ...(country ? [country] : [])].map((p) => p.trim()).filter(Boolean).join(", ");
  return t;
}
/** What follows the number in a Portuguese address and isn't the street's: floor and side ("2.º Esq.", "r/c Dto", "1º A", "3 Fte"). */
const PORTUGUESE_FLAT =
  /(?<=\d[a-z]?)(?:\s*,\s*|\s+)(?:(?:\d{1,2}\s?\.?\s?[ºª°]|\d{1,2}(?=\s*(?:esq|dto|dt|fte|frente|direito|esquerdo)\b)|r\s*\/\s*c|rc|cave|sub-?cave|loja)\.?(?:\s*(?:esq(?:uerdo)?|dto|dt|dir(?:eito)?|fte|frente|tras|[a-z](?![\p{L}]))\.?)*)(?=\s*(?:,|$))/giu;

const MONTHS = "janeiro|fevereiro|março|marco|abril|maio|junho|julho|agosto|setembro|outubro|novembro|dezembro";
const DATED_STREET = new RegExp(`^(\\s*\\p{L}[^,\\d]*\\b\\d{1,2}(?:\\.?\\s?[ºo°])?\\s+(?:de\\s+)?(?:${MONTHS})(?:\\s+de\\s+\\d{4})?)\\s+(\\d{1,4}[a-z]?)(?![\\p{L}\\d])(.*)$`, "iu");
/**
 * A Portuguese address as the index has it: short forms spelled out ("R.", "Av.", "Dr."), "nº"
 * and "s/n" dropped, the number moved up when a comma divides it from its street ("Rua Augusta,
 * 100"), and the floor and side after it left out ("…, 2.º Esq.").
 */
export function tidyPortuguese(text: string): string {
  let t = tidyBrazilian(text.replace(/\s+/g, " ").trim());
  for (const [re, word] of PORTUGUESE_ABBREVIATIONS) t = t.replace(re, word);
  t = t
    .replace(/(?<![\p{L}\d])(?:n\.?\s?º|nº|n°|nr|núm|num|número|numero)\.?\s*(?=\d)/giu, "") // "nº 5", "n.º 5"
    .replace(/(?<![\p{L}\d])s\s*\/\s*n(?![\p{L}\d])\.?/giu, "") // "s/n": sem número
    .replace(/(?<=[\p{L}.])\s*,\s*(\d{1,4}[a-z]?)(?=\s*(?:,|$|\s+\d{1,2}\s?\.?\s?[ºª°]|\s+r\s*\/\s*c\b))/iu, " $1"); // "Rua Augusta, 100"
  t = t.replace(PORTUGUESE_FLAT, "");
  // a street named after a date ("Rua 5 de Outubro 14", "Avenida 25 Abril 46"): its door number is the
  // last number, put first so that the date stays the street's ("14 Rua 5 de Outubro")
  t = t
    .split(",")
    .map((part) => part.replace(DATED_STREET, (_m, street: string, n: string, rest: string) => `${n} ${street.trim()}${rest}`))
    .join(",");
  return t
    .replace(/\s+,/g, ",")
    .replace(/\s*,\s*(?:,\s*)*/g, ", ")
    .replace(/^[,\s]+|[,\s]+$/g, "")
    .replace(/\s+/g, " ");
}
/**
 * An Austrian address as the index has it: the flat's parts after the house number left out
 * ("Neubaugasse 12/3/14", "Neubaugasse 12/Stiege 2/Top 5", "Hauptstraße 5, Top 3", "Tür 4"), and
 * "A-1010" (the old country prefix) as the postcode alone. The number and its letter stay.
 */
const AUSTRIAN_DOOR = /(?<![\p{L}\d])(?:top|stiege|stg|tür|tuer|türe|whg|wohnung|stock|etage)\.?\s*\d{1,3}[a-z]?(?![\p{L}\d])/giu;
export function tidyAustrian(text: string): string {
  return text
    .replace(/(?<![\p{L}\d])a\s?-\s?(\d{4})(?!\d)/giu, "$1") // "A-1010 Wien"
    .replace(/(\d{1,4}\s?[a-z]?)(?:\s*\/\s*[\p{L}\d.]+(?:\s+\d{1,3}[a-z]?)?)+/giu, "$1") // "12/3/14", "12/Stiege 2/Top 5"
    .replace(AUSTRIAN_DOOR, "")
    .replace(/\s+,/g, ",")
    .replace(/,\s*(?:,\s*)*/g, ", ")
    .replace(/^[,\s]+|[,\s]+$/g, "")
    .replace(/\s+/g, " ");
}
/** What follows the number in a Polish address and isn't the street's: the flat ("10/12", "10 m. 12", "10 lok. 3"). */
const POLISH_FLAT = /(?<=\d[a-z]?)(?:\s*\/\s*\d{1,4}[a-z]?|\s*,?\s*(?:m|lok|lokal|mieszk|mieszkanie)\.?\s*\d{1,4}[a-z]?)(?![\p{L}\d])/giu;
const POLISH_MONTHS = "stycznia|lutego|marca|kwietnia|maja|czerwca|lipca|sierpnia|września|wrzesnia|października|pazdziernika|listopada|grudnia";
const POLISH_DATED_STREET = new RegExp(`^(\\s*(?:\\p{L}[^,\\d]*\\s)?\\d{1,2}\\s+(?:${POLISH_MONTHS}))\\s+(\\d{1,4}[a-z]?)(?![\\p{L}\\d])(.*)$`, "iu");
/**
 * A Polish address as the index has it: "nr" dropped, the flat after the house number left out
 * ("Marszałkowska 10/12", "Długa 5 m. 3", "lok. 4"), and a street named after a date ("ul. 3 Maja
 * 12", "11 Listopada 5") with its number put first, so that the date stays the street's.
 */
export function tidyPolish(text: string): string {
  return text
    .replace(/\s+/g, " ")
    .replace(/(?<![\p{L}\d])nr\.?\s*(?=\d)/giu, "") // "ul. Długa nr 5"
    .replace(POLISH_FLAT, "")
    .split(",")
    .map((part) => part.replace(POLISH_DATED_STREET, (_m, street: string, n: string, rest: string) => `${n} ${street.trim()}${rest}`))
    .join(",")
    .replace(/\s+,/g, ",")
    .replace(/,\s*(?:,\s*)*/g, ", ")
    .replace(/^[,\s]+|[,\s]+$/g, "")
    .replace(/\s+/g, " ");
}
/**
 * Polish kinds of street, as folded, and the kind each means ("" for "ulica", which names leave
 * off). The address register files "ul. Marszałkowska" as "Marszałkowska" and OpenStreetMap writes
 * "Aleje Jerozolimskie" in full: either may be typed for either. ("pl" is "place" once read.)
 */
const POLISH_KINDS = new Map<string, string>([
  ...["ulica", "ul"].map((w): [string, string] => [w, ""]),
  ...["aleja", "aleje", "al"].map((w): [string, string] => [w, "aleja"]),
  ...["plac", "pl", "place"].map((w): [string, string] => [w, "plac"]),
  ...["osiedle", "os"].map((w): [string, string] => [w, "osiedle"]),
  ...["bulwar", "bulw"].map((w): [string, string] => [w, "bulwar"]),
  ...["wybrzeze", "wyb"].map((w): [string, string] => [w, "wybrzeze"]),
  ["rondo", "rondo"],
  ["skwer", "skwer"],
]);
/** Italian kinds of street as people shorten them ("V.le Monza", "P.zza Duomo", "C.so Buenos Aires", "L.go Augusto"). */
const ITALIAN_ABBREVIATIONS: [RegExp, string][] = [
  [/(?<![\p{L}\d])v\.\s?le(?=[\s.])\.?/giu, "Viale"],
  [/(?<![\p{L}\d])(?:p\.\s?zz?a|pzz?a|p\.\s?za)\.?(?=\s)/giu, "Piazza"],
  [/(?<![\p{L}\d])p\.\s?le\.?(?=\s)/giu, "Piazzale"],
  [/(?<![\p{L}\d])p\.\s?tta\.?(?=\s)/giu, "Piazzetta"],
  [/(?<![\p{L}\d])l\.\s?go\.?(?=\s)/giu, "Largo"],
  [/(?<![\p{L}\d])c\.\s?so\.?(?=\s)/giu, "Corso"],
  [/(?<![\p{L}\d])c\.\s?da\.?(?=\s)/giu, "Contrada"],
  [/(?<![\p{L}\d])circ\.\s?ne\.?(?=\s)/giu, "Circonvallazione"],
  [/(?<![\p{L}\d])vic\.(?=\s)/giu, "Vicolo"],
  [/(?<![\p{L}\d])trav\.(?=\s)/giu, "Traversa"],
  [/(?<![\p{L}\d])loc\.(?=\s)/giu, "Località"],
  [/(?<![\p{L}\d])fraz\.(?=\s)/giu, "Frazione"],
  [/(?<![\p{L}\d])str\.(?=\s)/giu, "Strada"],
  // "V. Roma" only where a part starts with it: "V." is also a first name's initial
  [/(?:^|(?<=,\s*))v\.\s*(?=\p{L}{2})/giu, "Via "],
];
/** Italy's provinces as written after the town ("20121 Milano MI", "Rho (MI)"): their two letters, lower case. */
const ITALIAN_PROVINCES = new Set(
  ("ag al an ao ap aq ar at av ba bg bi bl bn bo br bs bt bz ca cb ce ch cl cn co cr cs ct cz en fc fe fg fi fm fr ge go gr im is kr lc le li lo lt lu mb mc me mi mn mo ms mt na no nu or pa pc pd pe pg pi pn po pr pt pu pv pz ra rc re rg ri rm rn ro sa si so sp sr ss su sv ta te tn to tp tr ts tv ud va vb vc ve vi vr vt vv").split(" "),
);
/** What follows the number in an Italian address and isn't the street's: stair, floor, flat ("scala B", "int. 4", "piano 2"). */
const ITALIAN_FLAT = /(?<=\d[a-z]?)(?:\s*,\s*|\s+)(?:(?:(?:scala|interno|piano|palazzina|edificio|lotto)\s*|(?:sc|int|p|pal|ed|apt)\.\s*)[a-z\d]{1,4}(?![\p{L}\d])\s*)+(?=\s*(?:,|$))/giu;
/**
 * An Italian address as the index has it: short forms spelled out ("V.le", "P.zza", "C.so"), "n."
 * and "civico" dropped, "snc" (no number) dropped, the number moved up when a comma divides it from
 * its street ("Via Roma, 12"), a red number ("12 rosso", "12/r") as "12r", the stair and flat after
 * it left out, and the province's letters after the town ("20121 Milano MI", "Rho (MI)") dropped.
 */
export function tidyItalian(text: string): string {
  let t = text.replace(/\s+/g, " ").trim();
  for (const [re, word] of ITALIAN_ABBREVIATIONS) t = t.replace(re, word);
  t = t
    .replace(/(?<![\p{L}\d])(?:n\.?\s?°|n°|nr|num|numero|civico|civ|n)\.?\s*(?=\d)/giu, "") // "n. 12", "civico 12"
    .replace(/(?<![\p{L}\d])s\.?\s?n\.?\s?c\.?(?![\p{L}\d])/giu, "") // "snc": senza numero civico
    .replace(/(?<=\d)\s*(?:\/\s*r|r\.|\s+rosso)(?![\p{L}\d])/giu, "r") // "12/r", "12 rosso": a red number
    .replace(/(?<=[\p{L}.'’])\s*,\s*(\d{1,4}(?:\s?[a-z](?![\p{L}]))?r?)(?=\s*(?:,|$|\s+(?:scala|int|interno|piano)\b))/iu, " $1"); // "Via Roma, 12"
  t = t.replace(ITALIAN_FLAT, "");
  // the province: "Milano MI", "Milano (MI)", "Milano - MI" at the end of a part with a town in it
  t = t
    .split(",")
    .map((part) =>
      part.replace(/(\p{L}{2,}[^,]*?)\s*(?:\(\s*([A-Za-z]{2})\s*\)|-\s*([A-Za-z]{2})|\s([A-Z]{2}))\s*$/u, (m, town: string, a?: string, b?: string, c?: string) =>
        ITALIAN_PROVINCES.has((a ?? b ?? c ?? "").toLowerCase()) ? town : m,
      ),
    )
    .join(",");
  return t
    .replace(/\s+,/g, ",")
    .replace(/\s*,\s*(?:,\s*)*/g, ", ")
    .replace(/^[,\s]+|[,\s]+$/g, "")
    .replace(/\s+/g, " ");
}
/**
 * A Singapore address as the index has it (2026-12-10): "Blk"/"Block" before the number left out
 * ("Blk 123 Ang Mo Kio Ave 3"), the unit ("#05-67", "#05-67A") left out, and the postal code
 * however it is written ("Singapore 560123", "S(560123)", "S560123") as the six digits alone after a
 * comma, so the address is looked up near it. "Singapore" at the end with no code is the country.
 */
export function tidySingapore(text: string): string {
  let t = text.replace(/\s+/g, " ").trim();
  t = t
    .replace(/(?<![\p{L}\d])#\s?\d{1,3}\s?-\s?\d{1,5}[a-z]?(?![\p{L}\d])/giu, " ") // "#05-67"
    .replace(/(?<![\p{L}\d])(?:blk|block|bk)\.?\s*(?=\d)/giu, "") // "Blk 123", "Block 123A"
    .replace(/(?<![\p{L}\d])(?:singapore|spore|s'pore|sg|s)\s*\(?\s*(\d{6})\s*\)?(?!\d)/giu, ", $1") // "Singapore 560123", "S(560123)"
    .replace(/[\s,]+(?:singapore|republic of singapore)$/i, ""); // "…Ave 3 Singapore"
  return t
    .replace(/\s+,/g, ",")
    .replace(/,\s*(?:,\s*)*/g, ", ")
    .replace(/^[,\s]+|[,\s]+$/g, "")
    .replace(/\s+/g, " ");
}
/** Singapore's short forms of street words ("Bt Batok St 21", "Jln Bukit Merah", "Lor 1 Toa Payoh", "Upp Thomson Rd"). */
const SINGAPORE_SHORT: [RegExp, string][] = (
  [
    ["bt", "Bukit"], ["jln", "Jalan"], ["lor", "Lorong"], ["upp", "Upper"], ["ctrl", "Central"], ["ctr", "Centre"], ["nth", "North"],
    ["sth", "South"], ["kg", "Kampong"], ["tg", "Tanjong"], ["hts", "Heights"], ["pk", "Park"], ["c'wealth", "Commonwealth"],
    ["cwealth", "Commonwealth"], ["ind", "Industrial"],
  ] as [string, string][]
).map(([short, full]) => [new RegExp(String.raw`(?<![\p{L}\p{N}'])${short}\.?(?=[\s,]|$)`, "giu"), full]);
const words = (s: string) => new Set(s.split(" "));
export const LANGUAGES: Record<string, Language> = {
  nl: { numberAfter: true, streetEnd: DUTCH_STREET_END, ordinal: DUTCH_ORDINAL },
  de: {
    numberAfter: true,
    streetEnd: /(?:strasse|str|weg|gasse|allee|platz|ring|damm|ufer|chaussee|steig|pfad|markt|promenade)$/,
    // "Hauptstr. 1", "Berliner Str 5": the register writes "Straße" in full
    shortForms: [
      [/(\p{L})str\.?(?=[\s,\d]|$)/giu, "$1straße"],
      [/(?<![\p{L}\p{N}])str\.?(?=[\s,\d]|$)/giu, "Straße"],
    ],
  },
  nb: { numberAfter: true, streetEnd: /(?:gate|gata|gaten|vei|veien|veg|vegen|plass|plassen|alle|stien|bakken|svingen|kroken|brygga|brygge|tunet|faret|ringen|kaia|torget|torg|stubben|gutua|toppen|grenda|lokka|kleiva|gangen|smauet|stredet|veita|terrasse)$/ },
  sv: { numberAfter: true, streetEnd: /(?:gatan|gata|vagen|vag|stigen|stig|grand|granden|torget|torg|allen|backen|leden|kajen|esplanaden|promenaden|slingan|plan|platsen|plats)$/ },
  da: { numberAfter: true, streetEnd: /(?:gade|vej|vejen|alle|straede|plads|boulevard|vaenget|stien|torv|kaj|vaenge)$/ },
  fi: { numberAfter: true, streetEnd: /(?:katu|tie|kuja|polku|vayla|kaari|kaarre|kierto|portti|raitti|rinne|tori|aukio|puistikko|gatan|vagen|gata|vag|granden|grand|stigen|backen|brinken|bagen|svangen|stranden|esplanaden|allen)$/ },
  // Icelandic: one word, the number after; the nominative and the dative an address is written in
  is: { numberAfter: true, streetEnd: /(?:gata|gotu|vegur|vegi|braut|stigur|stig|straeti|trod|sund|sundi|torg|torgi)$/ },
  // Czech: the number after the street; most streets are an adjective with no kind of street at all
  cs: { numberAfter: true, streetStart: words("ulice trida namesti nabrezi"), streetNumberAfterSlash: true },
  fr: { streetStart: words("rue avenue boulevard allee chemin impasse place quai cours route passage square voie sentier esplanade promenade faubourg residence lotissement clos ruelle chaussee venelle hameau cite dreve montee traverse domaine cour sente villa") },
  // Belgium: Dutch, French and German in one country, the number after the street in all three
  be: {
    numberAfter: true,
    streetEnd: /(?:straat|str|weg|laan|plein|gracht|kade|singel|dijk|steeg|dreef|plantsoen|markt|baan|allee|boulevard|lei|vest|steenweg|kouter|plaats|straatje|strasse|gasse|platz)$/,
    streetStart: words("rue avenue boulevard allee chemin impasse place quai cours route passage square voie sentier esplanade promenade faubourg residence lotissement clos ruelle chaussee venelle hameau cite dreve montee traverse domaine cour sente villa steenweg"),
    ordinal: DUTCH_ORDINAL,
  },
  es: { numberAfter: true, tidy: (t) => tidySpanish(t), placeStart: words("lugar aldea caserio barrio poblado"), nameStop: words("el los las lo del al els les dels sa ses es na en da do das dos y i"), streetStart: words("calle avenida plaza paseo carrer camino carretera ronda travesia rambla via avinguda placa passeig rua kalea glorieta pasaje urbanizacion callejon calleja cuesta carril poligono travessera travessia cami passatge praza estrada etorbidea bidea errepidea lugar barrio aldea caserio poblado partida paraje sector diseminado diseminados privada cerrada boulevard bulevar calzada circuito andador prolongacion retorno periferico eje viaducto diagonal libramiento") },
  // Italian: the number after the street ("Via Roma 12"), the kind of street first; Venice's calle, campo and
  // fondamenta; a hamlet written as the street ("Località Pian di Sco 4"). (Keep streetStart in step with
  // LANGUAGE_GENERIC["it"] in pipeline/hah/find.py.)
  it: {
    numberAfter: true,
    tidy: (t) => tidyItalian(t),
    placeStart: words("localita frazione"),
    nameStop: words("il lo la i gli le l"),
    streetStart: words(
      "via viale piazza corso vicolo largo piazzale strada lungomare contrada salita vico piazzetta stradone discesa lungotevere lungarno lungadige calle campo fondamenta borgo rione traversa circonvallazione galleria passeggiata rampa vicoletto localita frazione",
    ),
  },
  // (keep streetStart in step with LANGUAGE_GENERIC["pt"] in pipeline/hah/find.py; "das", "dos" are articles, never the word to look up by)
  pt: {
    numberAfter: true,
    tidy: (t) => tidyPortuguese(t),
    placeStart: words("lugar"),
    nameStop: words("o os as do da dos das e"),
    // articles, and titles before a person's name, which the register and OpenStreetMap give or leave out
    // independently (pipeline/hah/find.py, PT_KEY_DROP)
    streetArticles: words(
      "de da do das dos e d dom dona doutor doutora dr dra drive professor professora prof engenheiro eng general gen coronel capitao tenente comandante almirante conselheiro visconde marques duque padre frei infante senhor presidente brigadeiro major marechal governador deputado vereador senador desembargador ministro sargento monsenhor cel",
    ),
    streetStart: words(
      "rua avenida praca praceta travessa estrada largo alameda calcada calcadinha beco caminho rotunda azinhaga escadinhas escadas ladeira viela rampa urbanizacao bairro impasse vereda quelha das dos rodovia servidao passagem acesso quadra conjunto setor condominio loteamento",
    ),
  },
  // Estonian: the kind of street after its name and the number after the street ("Narva mnt 5", "Uus tn 15",
  // "Kadaka tee 4-12"). The index writes streets as OpenStreetMap does: "tänav" (tn) left off ("Uus 15"),
  // "maantee" and "puiestee" short (mnt, pst), so typed forms are put that way. (LANGUAGE_GENERIC["et"] in
  // pipeline/hah/find.py: the kinds of street never looked up by.)
  et: {
    numberAfter: true,
    shortForms: [
      [/(?<![\p{L}\p{N}])(?:tn|tänav|tanav)\.?(?=[\s,\d]|$)/giu, ""], // "Uus tn 15", "Uus tänav 15"
      [/(?<![\p{L}\p{N}])maantee(?=[\s,\d]|$)/giu, "mnt"], // "Narva maantee 5"
      [/(?<![\p{L}\p{N}])mnt\.(?=[\s,\d]|$)/giu, "mnt"],
      [/(?<![\p{L}\p{N}])puiestee(?=[\s,\d]|$)/giu, "pst"], // "Estonia puiestee 9"
      [/(?<![\p{L}\p{N}])pst\.(?=[\s,\d]|$)/giu, "pst"],
      // an allotment society's lanes: the register writes "Lagle AÜ 9", OpenStreetMap "Lagle aiandusühistu"
      [/(?<![\p{L}\p{N}])aü\.?(?=[\s,\d]|$)/giu, "aiandusühistu"],
    ],
  },
  // Switzerland: German, French, Italian and Romansh street names in one country, the number after
  // the street in all of them ("Bahnhofstrasse 12", "Rue du Rhône 8", "Via Nassa 5"); Swiss German
  // writes "Strasse", never "Straße" (the two read the same once folded)
  // Austria: German streets, mostly one word ("Neubaugasse", "Mariahilfer Straße"); Vienna's kinds
  // too ("Zeile", "Kai", "Lände", "Gürtel"); the flat's parts after the number left out
  at: {
    numberAfter: true,
    streetEnd: /(?:strasse|str|gasse|weg|platz|ring|allee|zeile|steig|stiege|kai|lande|gurtel|promenade|damm|ufer|pfad|siedlung|graben)$/,
    shortForms: [
      [/(\p{L})str\.?(?=[\s,\d]|$)/giu, "$1straße"],
      [/(?<![\p{L}\p{N}])str\.?(?=[\s,\d]|$)/giu, "Straße"],
      [/(\p{L}{2})g\.(?=\s*\d)/giu, "$1gasse"], // "Neubaug. 12"; only before a number: "Salzburg." and "Ing." stay
    ],
    tidy: (t) => tidyAustrian(t),
  },
  // Polish: the kind of street first, mostly short ("ul. Marszałkowska 10", "al. Jerozolimskie 44",
  // "pl. Defilad 1"), the number after; the flat after a slash or "m." (2026-12-10). "Rynek", "Szosa",
  // "Droga", "Trakt" are part of a street's name ("Rynek Główny"), never left off. (LANGUAGE_GENERIC["pl"]
  // in pipeline/hah/find.py: the kinds of street never looked up by.)
  pl: {
    numberAfter: true,
    tidy: (t) => tidyPolish(t),
    streetKinds: POLISH_KINDS,
    streetStart: new Set([...POLISH_KINDS.keys(), ...words("rynek szosa droga trakt")]),
  },
  // Singapore: English, the number first ("123 Ang Mo Kio Avenue 3"); Malay kinds of street come first
  // ("Jalan Bukit Merah", "Lorong 1 Toa Payoh"): never the word to look one up by (pipeline/hah/find.py)
  sg: {
    tidy: (t) => tidySingapore(t),
    streetStart: words("jalan lorong lengkok persiaran taman"),
    shortForms: SINGAPORE_SHORT,
  },
  ch: {
    numberAfter: true,
    streetEnd: /(?:strasse|str|weg|gasse|allee|platz|ring|rain|halde|matte|acker|steig|quai|promenade|markt|damm|ufer|pfad)$/,
    streetStart: words("rue avenue boulevard chemin impasse place cours route passage ruelle sentier allee esplanade faubourg via viale vicolo piazza strada corso salita contrada piazzetta"),
    shortForms: [
      [/(\p{L})str\.?(?=[\s,\d]|$)/giu, "$1strasse"], // "Bahnhofstr. 1"
      [/(?<![\p{L}\p{N}])str\.?(?=[\s,\d]|$)/giu, "Strasse"],
      [/(?<![\p{L}\p{N}])av\.(?=\s)/giu, "Avenue"], // "Av. de la Gare 5"
      [/(?<![\p{L}\p{N}])ch\.(?=\s)/giu, "Chemin"], // "Ch. des Vignes 3"
      [/(?<![\p{L}\p{N}])rte\.?(?=\s)/giu, "Route"], // "Rte de Berne 12"
    ],
  },
};
/**
 * A Dutch street part with its house number after it, and maybe a house letter and an addition:
 * "Damrak 1", "Kalverstraat 92a", "Kalverstraat 92 A", "Keizersgracht 12-2", "Damrak 70 Amsterdam".
 */
const NUMBER_AFTER = /^((?:\d{1,2}(?:e|ste|de)\s+)?[^\d,]*[a-z\u00c0-\u024f.'’)])\s+(\d+)(?:\s?([a-z])(?![a-z]))?(?:\s?[-/]\s?[a-z\d]{1,4}(?![a-z\d])|\s+(?:i{1,3}|iv|hs|bis)(?![a-z]))?(?:\s+(\S.*))?$/i;

/**
 * The house number moved before the street, as the address search reads it ("Damrak 1,
 * Amsterdam" is "1 Damrak, Amsterdam"); a town after the number without a comma gets one. The
 * first part with a number after its street is the address; any other is left alone.
 */
export function numberFirst(text: string): string {
  const parts = text.split(",").map((p) => p.trim()).filter(Boolean);
  const i = parts.findIndex((p) => NUMBER_AFTER.test(p));
  if (i < 0 || parts.slice(0, i).some((p) => HOUSE_NUMBER.test(p))) return text;
  const m = NUMBER_AFTER.exec(parts[i])!;
  const moved = [`${m[2]}${(m[3] ?? "").toLowerCase()} ${m[1].trim()}`, ...(m[4] ? [m[4].trim()] : [])];
  return [...parts.slice(0, i), ...moved, ...parts.slice(i + 1)].join(", ");
}

const FOLDED: Record<string, string> = { ß: "ss", ø: "o", æ: "ae", œ: "oe", ð: "d", þ: "th", ł: "l", đ: "d", ı: "i" };
export function normalise(text: string): string {
  return text
    .replace(/['’`]/g, "") // "McDonald's" is "mcdonalds": an apostrophe joins, it doesn't split
    .replace(/\((m)\)/gi, "$1") // "A1(M)" is "a1m" (as in pipeline/hah/geocode.py)
    .toLowerCase() // before the marks go: "İ" lower-cases to "i" plus a mark
    // letters with no accent to drop, as people type them without the keyboard ("Tromso",
    // "Strasse"): the same table as FOLD in pipeline/hah/geocode.py
    .replace(/[ßøæœðþłđı]/g, (c) => FOLDED[c])
    .normalize("NFKD")
    .replace(/[̀-ͯ]/g, "")
    .replace(/[^a-z0-9]+/g, " ")
    .trim();
}

export function findPostcode(text: string): { outward: string; full: string } | null {
  const m = text.toUpperCase().match(FULL_PC);
  if (!m) return null;
  // "OAA" is "0AA" (the letter is never the inward code's first character); "SO14" keeps its O
  return { outward: m[1], full: m[1] + m[2].replace(/^O/, "0") };
}

export interface GeocoderOptions {
  /** how postcode-like input is read and sharded (the manifest's `geocode.postcode`) */
  postcode?: "uk" | "us-zip" | "nl" | "pattern" | "none";
  /** with `postcode: "pattern"`, how the country writes its codes (the manifest's `geocode.postcodeFormat`) */
  postcodeFormat?: PostcodeFormat;
  /** what people write for the country at the end of an address (the manifest's `geocode.countryNames`) */
  countryNames?: string[];
  /** the language addresses are written in, where it isn't English (the manifest's `geocode.language`) */
  language?: string;
  /** the region's spelling, for the kind of place shown beside a name */
  locale?: string;
  /** the named-things and address index (the manifest's `geocode.find`), where the region has one */
  find?: FindMeta;
  /** the region's box: points outside it are shown but can't be chosen */
  bbox?: [number, number, number, number];
  /** where in the box the region has data (the manifest's `area`): points outside it can't be chosen either */
  area?: [number, number][];
  /** the region's middle, for completing short Plus Codes */
  centre?: LngLat;
  /** the admin table's path (the manifest's `geocode.admin`), where the region has one */
  admin?: string;
  /** a US region's home state (the manifest's `geocode.state`) */
  state?: StateNames;
  /** two-letter name keys split by three letters (the manifest's `geocode.namesSplit`) */
  namesSplit?: string[];
}

/** The names shard a normalised word is filed under (`name_key` in pipeline/hah/geocode.py): its
 * first two letters, or three where the build split that key ("cas"; a two-letter word "ca_"). */
export function nameKey(word: string, split?: ReadonlySet<string> | string[]): string {
  const k = word.slice(0, 2);
  const isSplit = Array.isArray(split) ? split.includes(k) : !!split?.has(k);
  if (!isSplit) return k;
  return word.length >= 3 ? word.slice(0, 3) : `${k}_`;
}

/** A country's postcodes, described by its data (see `PostcodeFormat` in pipeline/hah/regions/country.py). */
export interface PostcodeFormat {
  pattern: string;
  shard: number;
  areas?: number[];
  position: "end" | "before-town";
  label: string;
  areaLabel?: string;
}

/** A typed code as the data files it: letters and digits only, upper case. */
export const patternKey = (code: string) => code.toUpperCase().replace(/[^A-Z0-9]/g, "");

/**
 * A postcode in what was typed, for a country whose format the data describes: the whole text
 * ("2000", "D02 X285"), or a code where the country puts it in an address: last ("12 Smith St,
 * Sydney NSW 2000") or before the town at the end ("12 rue de Rivoli, 75001 Paris", "75001
 * Paris"). Never the number an address starts with where the number comes first. `rest` is the
 * text without it.
 */
export function postcodeInText(text: string, format: PostcodeFormat): { code: string; whole: boolean; rest: string } | null {
  const q = text.trim();
  const whole = new RegExp(`^(?:${format.pattern})$`, "i").exec(q);
  if (whole) return { code: whole[0], whole: true, rest: "" };
  const tail = format.position === "end" ? String.raw`[\s,]*$` : String.raw`(?=[\s,]+[^\d,]+$)`;
  // (before its town a code may start the text, "0150 Oslo": the caller checks it is a real code)
  const lead = format.position === "end" ? String.raw`(?<=[\s,])` : String.raw`(?<=^|[\s,])`;
  const m = new RegExp(String.raw`${lead}(?:${format.pattern})${tail}`, "i").exec(q);
  if (!m) return null;
  const rest = (q.slice(0, m.index) + " " + q.slice(m.index + m[0].length)).replace(/\s+/g, " ").replace(/\s*,\s*(?:,\s*)*/g, ", ").replace(/^[,\s]+|[,\s]+$/g, "");
  return { code: m[0].replace(/[\s,]+$/, ""), whole: false, rest };
}

/** The country's own names dropped from the end of what was typed ("…, Dublin 2, Ireland"). */
export function dropCountry(text: string, names: string[] | undefined): string {
  if (!names?.length) return text;
  // the longest first: "Northern Ireland" whole, not its last word
  const alt = [...names].sort((a, b) => b.length - a.length).map((n) => escape(n)).join("|");
  // (not after "de", "of" and the like with no comma: "Place de Belgique" and "Rue d'Irlande" are streets)
  const out = text.replace(new RegExp(String.raw`(?<!\b(?:de|du|des|of|van|von|der|den|la|le))[\s,]+(?:${alt})[\s,.]*$`, "i"), "");
  return out.trim().length >= 2 ? out : text;
}

export interface FindMeta {
  find: string;
  findKeys: string;
  addr: string;
  addrKeys: string;
}

/**
 * `numbers`: mapped addresses (an empty number marks just where a street is, for streets with
 * none). `ranges`: US Census address ranges, one per side of a block: house numbers `from`..`to`
 * running from the block's first point to its last.
 */
type StreetRow = [
  street: string,
  ctx: string,
  numbers: [number: string, lon: number, lat: number][],
  ranges?: [from: number, to: number, lon1: number, lat1: number, lon2: number, lat2: number][],
  /** the county or district it's in (see NameEntry) */
  admin?: number,
];

/** Where a house number falls along the block whose range holds it (same side: same odd/even). */
export function placeInRanges(n: number, ranges: NonNullable<StreetRow[3]>): LngLat | null {
  for (const [from, to, x1, y1, x2, y2] of ranges) {
    const lo = Math.min(from, to);
    const hi = Math.max(from, to);
    if (n < lo || n > hi) continue;
    if (from % 2 === to % 2 && n % 2 !== from % 2) continue; // the other side of the street
    const t = to === from ? 0.5 : (n - from) / (to - from);
    return [Math.round((x1 + (x2 - x1) * t) * 1e5) / 1e5, Math.round((y1 + (y2 - y1) * t) * 1e5) / 1e5];
  }
  return null;
}

/** Abbreviations people type, spelled out. Keep in step with pipeline/hah/find.py. */
export const STREET_WORDS: Record<string, string> = table({
  st: "street", rd: "road", ave: "avenue", av: "avenue", blvd: "boulevard", dr: "drive", ln: "lane", ct: "court",
  pl: "place", hwy: "highway", pkwy: "parkway", cir: "circle", ter: "terrace", sq: "square", cres: "crescent",
  gdns: "gardens", gr: "grove", cl: "close", mt: "mount", trl: "trail", xing: "crossing", expy: "expressway",
  fwy: "freeway", n: "north", s: "south", e: "east", w: "west", ne: "northeast", nw: "northwest", se: "southeast",
  sw: "southwest", ft: "fort", pt: "point", mtn: "mountain",
});
/** Kinds of street and directions: never the word to look a street up by when it has another. */
const GENERIC_STREET = new Set(
  ("street road avenue boulevard drive lane court place highway parkway circle terrace square crescent gardens " +
    "grove close way trail crossing expressway freeway walk row hill park view mews rise green loop run path pike " +
    "alley north south east west northeast northwest southeast southwest old new the upper lower great little us " +
    // Welsh kinds of street come first ("Heol y Deri"): never the word to look one up by
    "state route county of heol ffordd stryd lon rhodfa").split(" "),
);
/** Kinds of street: when one is typed, the street's name must have it ("main st" isn't Main Avenue). */
const STREET_TYPES = new Set(
  ("street road avenue boulevard drive lane court place highway parkway circle terrace square crescent gardens " +
    "grove close way trail crossing expressway freeway walk row mews rise loop path pike alley").split(" "),
);
/** Words that end street names but aren't kinds of street: enough to look for a street. */
const STREETISH = new Set(["hill", "park", "view", "green", "run", "rise", "gate", "bank", "side", "end", "fields", "meadows", "heights"]);
/** Welsh kinds of street, which come first ("Heol y Deri"): enough to look for a street. */
const WELSH_STREET = new Set(["heol", "ffordd", "stryd", "lon", "rhodfa"]);
/** Directions: when typed, they count towards which street it is ("N Lakewood Dr"). */
const DIRECTIONS = new Set(["north", "south", "east", "west", "northeast", "northwest", "southeast", "southwest"]);
/** Words that are in names but that nobody needs to type. */
// French "les", "des", "du", "aux" too: "Les Granges" is looked up by "granges" (France's
// place names put hundreds of thousands under "le"; pipeline/hah/geocode.py NAME_STOP)
const STOP = new Set(["the", "of", "and", "at", "in", "on", "for", "a", "an", "de", "la", "le", "by", "les", "des", "du", "aux"]);
/** A US region's home state ("South Carolina", "SC"): its name is dropped from the end of what's typed. */
export interface StateNames {
  name: string;
  abbr: string;
}
const escape = (s: string) => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
/** Patterns for one state, made once. */
interface Tails {
  /** a part after a comma that only says which country or state */
  countryPart: RegExp;
  /** the home state's name, normalised: kept as a town right after an address ("…, New York, NY") */
  stateName: string | null;
  /** endings typed without a comma that only say which state or country */
  tail: RegExp[];
  /** the state's full name at the end: part of many names, so dropped only after an address */
  tailState: RegExp | null;
}
const tailsCache = new Map<string, Tails>();
function tailsFor(state?: StateNames): Tails {
  const key = state ? `${state.name}|${state.abbr}` : "";
  let t = tailsCache.get(key);
  if (!t) {
    const name = state ? escape(normalise(state.name)) : null;
    const abbr = state ? normalise(state.abbr) : null;
    // "SC", "S.C.", "S C": the letters with or without stops
    const dotted = abbr ? abbr.split("").map(escape).join(String.raw`\.?\s?`) + String.raw`\.?` : null;
    t = {
      stateName: state ? normalise(state.name) : null,
      countryPart: new RegExp(
        String.raw`^(?:usa?|united states(?: of america)?|uk|united kingdom|great britain|gb|england|scotland|wales|cymru|nederland|(?:the )?netherlands|holland|nl` +
          (state ? `|${name}|${escape(abbr!)}|${abbr!.split("").join(" ")}` : "") +
          String.raw`)(?: \d{5}(?: \d{4})?)?$`,
      ),
      tail: [
        /[\s,]+\d{5}(?:-\d{4})?$/, // a ZIP code
        /[\s,]+(?:usa?|u\.s\.a?\.?|united states(?: of america)?|uk|u\.k\.|united kingdom|nederland|(?:the )?netherlands)$/i,
        // "SC", but not "University of SC"
        ...(dotted ? [new RegExp(String.raw`(?<!\bof)[\s,]+${dotted}$`, "i")] : []),
      ],
      tailState: name ? new RegExp(String.raw`[\s,]+${name.replace(/ /g, String.raw`\s+`)}$`, "i") : null,
    };
    tailsCache.set(key, t);
  }
  return t;
}
/** A part that names a flat or unit ("Flat 2", "Apt 3B", "Suite 100", "#4"): not a place to match. */
const UNIT_PART = /^(?:flat|apt|apartment|unit|suite|ste|room|floor|#)\s*\S*$/i;
/**
 * A house number at the start of an address: "1620", "12a", "10-12", "4/2"; and Wisconsin's grid
 * numbers, a compass letter and three or more digits, sometimes two of them: "W2420", "S2169",
 * "N56W12345" (three digits, so a London postcode district, "N1", "SW19", is never one).
 */
const HOUSE_NUMBER = /^((?:(?:[nsew]\d+)?[nsew]\d{3,}|\d+)[a-z]?(?:\s*[-/]\s*\d+[a-z]?)?)\s+(.+)$/i;

/** Ordinals spelled out, as numbers: "Sixteenth Ave" is OSM's "16th Avenue". */
const ORDINALS = table(
  Object.fromEntries(
    ("first second third fourth fifth sixth seventh eighth ninth tenth eleventh twelfth thirteenth fourteenth fifteenth " +
      "sixteenth seventeenth eighteenth nineteenth twentieth")
      .split(" ")
      .map((w, i) => [w, `${i + 1}${i + 1 === 1 ? "st" : i + 1 === 2 ? "nd" : i + 1 === 3 ? "rd" : "th"}`]),
  ),
);

/** The other way: "9th" is filed under "ninth" where a source spells the street out. */
const SPELLED_ORDINALS = table(Object.fromEntries(Object.entries(ORDINALS).map(([word, numeral]) => [numeral, word])));

export const streetWords = (text: string): string[] =>
  normalise(text)
    .split(" ")
    .filter(Boolean)
    .map((w) => STREET_WORDS[w] ?? ORDINALS[w] ?? w);

/** Every query word must start a word of the row; "of" and "the" may be left out. */
function matchesAll(query: string[], words: string[]): boolean {
  // a number typed is a whole number: "12" isn't "121-147"
  return query.every((t) => STOP.has(t) || words.some((w) => (/^\d+$/.test(t) ? w === t : w.startsWith(t))));
}

/** Words in the name beyond those typed: among equal matches, "University of South Carolina" before its campuses. */
// ("of", "de" and the like don't count: "Calle de Santiago" answers "Calle Santiago" as well as a "Calle Santiago" does)
const extraWords = (query: string[], name: string) => Math.max(0, streetWords(name).filter((w) => !STOP.has(w)).length - query.filter((w) => !STOP.has(w)).length);

/** A tie-break for words beyond those typed, small enough never to drop a match to a lower tier (ranks start at 50). */
const extraPenalty = (query: string[], name: string) => Math.min(49, 10 * extraWords(query, name));

/** How well the name itself (not its town) answers the query: 3 exact, 2 starts with it, 1 all words, 0 otherwise. */
function nameFit(query: string[], name: string): number {
  const words = streetWords(name);
  const q = query.filter((t) => !STOP.has(t));
  const n = words.filter((w) => !STOP.has(w));
  if (q.join(" ") === n.join(" ")) return 3;
  if (n.join(" ").startsWith(q.join(" "))) return 2;
  return matchesAll(q, words) ? 1 : 0;
}

/**
 * The address-search half of a query: house number, street words and the rest (town, ZIP), also
 * as `parts`, one per comma part ("…, Whitchurch, Cardiff": each may name its town).
 */
export function splitAddress(text: string): { number: string; street: string[]; rest: string[]; parts: string[][]; rawLast: string } | null {
  const parts = text.split(",").map((p) => p.trim()).filter(Boolean);
  const i = parts.findIndex((p) => HOUSE_NUMBER.test(p));
  if (i < 0) return null;
  const m = HOUSE_NUMBER.exec(parts[i])!;
  const street = streetWords(m[2]);
  if (!street.some((w) => /[a-z]/.test(w))) return null;
  // parts before the number are a flat or a building's name ("Flat 1, Regatta House, 21 …")
  const rest = parts.filter((p, j) => j > i && !UNIT_PART.test(p));
  const rawLast = normalise(m[2]).split(" ").at(-1) ?? "";
  return { number: m[1].replace(/\s+/g, "").toLowerCase(), street, rest: rest.flatMap(streetWords), parts: rest.map(streetWords).filter((p) => p.length), rawLast };
}

function stripTail(part: string, t: Tails): string {
  let out = part;
  for (let changed = true; changed; ) {
    changed = false;
    for (const re of [...t.tail, ...(t.tailState && HOUSE_NUMBER.test(out) ? [t.tailState] : [])]) {
      const next = out.replace(re, "");
      if (next !== out && next.trim()) {
        out = next;
        changed = true;
      }
    }
  }
  return out;
}

/**
 * The text worth searching: country and state parts dropped ("…, Columbia, SC 29208, USA"),
 * "near" read as a comma ("Grantchester nr Cambridge"), and abbreviations of several words
 * spelled out ("Shaw AFB").
 */
export function cleanQuery(text: string, state?: StateNames, stateIsPlace = false): string {
  const t = tailsFor(state);
  // runs of spaces collapsed first: the end-anchored patterns below are slow on long runs
  let q = text.replace(/\s+/g, " ");
  for (const [re, words] of PHRASES) q = q.replace(re, words);
  q = q.replace(/ (?:nr\.?|near) (?=\S)/gi, ", ");
  const parts = q.split(",").map((p) => p.trim()).filter(Boolean);
  // (`stateIsPlace`: a place in the region has the state's own name, so that name straight after
  // the address is its town: "350 5th Ave, New York, NY 10118" is in New York City. Elsewhere
  // it is the state: "123 Main St, South Carolina")
  const kept = parts.filter(
    (p, i) => i === 0 || !t.countryPart.test(normalise(p)) || (stateIsPlace && normalise(p) === t.stateName && HOUSE_NUMBER.test(parts[i - 1])),
  );
  if (kept.length) kept[kept.length - 1] = stripTail(kept[kept.length - 1], t);
  return kept.join(", ");
}

/** A US ZIP code in an address ("…, SC 29108"): the last five digits that aren't its house number. */
export function zipInAddress(text: string): string | null {
  // not a five-digit house number starting any part ("Welsh Building, 29201 Broad River Rd")
  const starts = new Set<number>();
  let at = 0;
  for (const part of text.split(",")) {
    const lead = part.length - part.trimStart().length;
    if (HOUSE_NUMBER.test(part.trim())) starts.add(at + lead);
    at += part.length + 1;
  }
  const all = [...text.matchAll(/\b(\d{5})(?:-\d{4})?\b/g)].filter((m) => !starts.has(m.index!));
  return all.length ? all[all.length - 1][1] : null;
}

/** Kinds of gazetteer entry that a town part of an address can name. */
const PLACE_KINDS = new Set(["city", "town", "village", "suburb", "quarter", "neighbourhood", "hamlet", "locality", "isolated_dwelling"]);
/**
 * Edits (insert, delete, change, swap two neighbours) from `a` to `b`, or `most + 1` as soon as
 * it's clear there are more than `most`.
 */
export function editDistance(a: string, b: string, most: number): number {
  if (Math.abs(a.length - b.length) > most) return most + 1;
  let prev2: number[] = [];
  let prev = Array.from({ length: b.length + 1 }, (_, j) => j);
  for (let i = 1; i <= a.length; i++) {
    const cur = [i];
    let best = i;
    for (let j = 1; j <= b.length; j++) {
      const cost = a[i - 1] === b[j - 1] ? 0 : 1;
      let v = Math.min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + cost);
      if (i > 1 && j > 1 && a[i - 1] === b[j - 2] && a[i - 2] === b[j - 1]) v = Math.min(v, prev2[j - 2] + 1);
      cur.push(v);
      best = Math.min(best, v);
    }
    if (best > most) return most + 1;
    prev2 = prev;
    prev = cur;
  }
  return prev[b.length];
}

/** Do `words` begin with `typed`, word for word ("of" and "the" aside)? */
function startsWithWords(words: string[], typed: string[]): boolean {
  const w = words.filter((x) => !STOP.has(x));
  const t = typed.filter((x) => !STOP.has(x));
  return t.length > 0 && t.every((x, i) => w[i] === x);
}

/**
 * Cities of 150,000 or more in the countries we cover (scripts/make-big-cities.mjs, from GeoNames).
 * Loaded with the first search.
 */
type BigCity = [lon: number, lat: number, thousands: number, name: string, region: string];
let bigCitiesP: Promise<BigCity[]> | undefined;
export const bigCities = () => (bigCitiesP ??= import("./data/big-cities.json").then((m) => m.default as BigCity[]));

/** Kinds the city's size speaks for. Not villages: Wick is the town in Caithness, not a village outside Bristol. */
/** Thousands of people: below this a city is not "the" city (Colorado Springs has a Sterling Ranch; so has Denver). */
const BIG_CITY = 500;
const CITY_KINDS = new Set(["station", "suburb", "quarter", "neighbourhood", "university", "hospital", "street", "poi"]);

/**
 * Of two places called the same, the one in the bigger city is usually meant: "Nørreport" is
 * Copenhagen's station, not Aarhus's; "Ipanema" is Rio's. Rank points for being in a big city
 * (within 12 km of its middle, fading over the next 15), so they settle equal names only, never a
 * better match, and never lift a shop or a district over a town of its own (`withCity`). They grow
 * with the square of its doublings past 150,000 people: 7,800 for Copenhagen, 27,000 for Rio. A tenth
 * for named things, whose ranks are small: Barcelona's Sagrada Familia, not a nursery in Madrid.
 */
function cityPoints(at: LngLat, kind: string, cities: BigCity[]): number {
  return CITY_KINDS.has(kind) ? cityFor(at, cities).points / (kind === "poi" ? 10 : 1) : 0;
}

/** The big city a place belongs to: its points there, and how far from its middle. */
function cityFor(at: LngLat, cities: BigCity[]): { points: number; km: number } {
  let best = { points: 0, km: Infinity };
  for (const [lon, lat, thousands] of cities) {
    if (thousands < BIG_CITY || Math.abs(lat - at[1]) > 0.4 || Math.abs(lon - at[0]) > 0.8) continue;
    const d = km(at, [lon, lat]);
    const beyond = Math.max(0, d - 12);
    const points = 900 * Math.log2(thousands / 150) ** 2 * Math.exp(-((beyond / 8) ** 2));
    if (points > best.points) best = { points, km: d };
  }
  return best;
}

/** A place found, its score, and what being in a big city adds to it (`withCity`). */
type Scored = { result: PlaceResult; score: number; city?: number; partial?: boolean };
/** From this many points (a city of 5 million) a district may pass a small town of its name: Ipanema is Rio's. */
const MEGACITY = 900 * Math.log2(5000 / 150) ** 2;
/**
 * The big city's points added, best first. They don't lift a district, a station or a shop over a
 * town or village that has the name for its own and stood above it: Salinas is a village before it
 * is a neighbourhood of Málaga, and Essex, IL is not one of Chicago's.
 */
function withCity(found: Scored[]): Scored[] {
  const tier = (s: Scored) => Math.floor(s.score / 1e9);
  const settled = new Map<number, number>();
  for (const s of found) if (PLACE_KINDS.has(s.result.kind) && !DISTRICTS.has(s.result.kind)) settled.set(tier(s), Math.max(settled.get(tier(s)) ?? 0, s.score));
  return found
    .map((s) => {
      const town = settled.get(tier(s)) ?? 0;
      const held = !s.city || (s.score <= town && s.score + s.city > town && !(DISTRICTS.has(s.result.kind) && s.city >= MEGACITY));
      return held ? s : { ...s, score: s.score + s.city! };
    })
    .sort((a, b) => b.score - a.score);
}
const DISTRICTS = new Set(["suburb", "quarter", "neighbourhood"]);

/**
 * A short word with more typed after it is finished: "La Fe, Valencia" is not Ferris. True when such
 * a word only starts one of the row's words.
 */
function cutShort(typed: string[], words: string[]): boolean {
  return typed.slice(0, -1).some((t) => t.length <= 3 && !STOP.has(t) && !/\d/.test(t) && !words.includes(t) && words.some((w) => w.startsWith(t)));
}
const CUT_SHORT = 1e9;

/** The most index files one lookup fetches. */
const MAX_SHARDS = 8;

/** How far from a named place a street can be and still be "in" it, km. */
const TOWN_KM: Record<string, number> = table({ city: 20, town: 10 });

/** Kilometres between two points, near enough for ranking. */
function km(a: LngLat, b: LngLat): number {
  const dx = (a[0] - b[0]) * 111.32 * Math.cos(((a[1] + b[1]) / 2) * (Math.PI / 180));
  const dy = (a[1] - b[1]) * 110.57;
  return Math.hypot(dx, dy);
}

const near = (a: LngLat, b: LngLat) => Math.abs(a[0] - b[0]) < 0.004 && Math.abs(a[1] - b[1]) < 0.003;

export class Geocoder {
  private cache = new Map<string, Promise<unknown>>();
  private readonly zip: boolean;
  /** Dutch postcodes ("1012 LG"), in shards by their four digits */
  private readonly nl: boolean;
  /** how addresses are written where the language isn't English (LANGUAGES): the number after the street, streets as one word */
  private readonly lang: Language | null;
  /** a country whose postcodes its data describes (`postcode: "pattern"`) */
  private readonly format: PostcodeFormat | null;
  /** UK postcodes (districts, sectors, OS grid references) */
  private readonly ukCodes: boolean;
  private readonly kindLabel: Record<string, string>;
  private readonly state?: StateNames;
  private readonly stateWord: string | null;
  constructor(
    private readonly base: string,
    private readonly fetchFn: typeof fetch = (...a) => fetch(...a),
    private readonly opts: GeocoderOptions = {},
  ) {
    this.zip = opts.postcode === "us-zip";
    this.nl = opts.postcode === "nl";
    this.format = opts.postcode === "pattern" ? (opts.postcodeFormat ?? null) : null;
    this.ukCodes = !opts.postcode || opts.postcode === "uk";
    this.lang = (opts.language && LANGUAGES[opts.language]) || null;
    this.kindLabel = opts.locale === "en-US" ? table({ ...KIND_LABEL, neighbourhood: "Neighborhood" }) : KIND_LABEL;
    // data built before 2026-12-03 doesn't name its state; the only US region then was South Carolina
    this.state = opts.state ?? (this.zip ? { name: "South Carolina", abbr: "SC" } : undefined);
    this.stateWord = this.state ? normalise(this.state.abbr) : null;
  }

  /** Set on the copy `search` makes of itself when the query names the home state ("…, NC"). */
  private readonly homeTyped: boolean = false;

  /** where a point can be chosen: the region's box, and its area when it has one */
  private get region(): { bbox: [number, number, number, number]; area?: [number, number][] } | null {
    return this.opts.bbox ? { bbox: this.opts.bbox, area: this.opts.area } : null;
  }

  /**
   * What an away place's rank counts for: a fraction (a tie goes to the place at home), or, when
   * the home state was typed, less than any place at home that fits as well ("Conway, NC" is the
   * town in North Carolina, not the city of that name 30 miles into South Carolina).
   */
  private awayRank(rank: number): number {
    return this.homeTyped ? -1e8 : rank * AWAY_RANK;
  }

  /**
   * A word that says what kind of street it is or which way, never which street: GENERIC_STREET,
   * and the home state's letters ("SC 34", "NC 54": state highways are named that way).
   */
  private generic(w: string): boolean {
    return GENERIC_STREET.has(w) || w === this.stateWord || !!this.lang?.streetStart?.has(w);
  }

  private adminP?: Promise<(AdminInfo | undefined)[]>;
  /** The region's admin table, words worked out once; empty where the data has none. */
  private admin(): Promise<(AdminInfo | undefined)[]> {
    if (!this.opts.admin) return Promise.resolve([]);
    if (!this.adminP) {
      this.adminP = this.getJSON<{ areas: AdminArea[] }>(this.opts.admin)
        .then((t) =>
          (t?.areas ?? []).map((a) => ({
            words: [...new Set([...a.names, ...(a.also ?? [])].flatMap(streetWords))],
            show: a.show,
            away: !!a.away,
          })),
        )
        .catch(() => {
          this.adminP = undefined; // tried again next time
          return [];
        });
    }
    return this.adminP;
  }

  private getJSON<T>(path: string): Promise<T | null> {
    let p = this.cache.get(path) as Promise<T | null> | undefined;
    if (!p) {
      p = this.fetchFn(`${this.base}/${path}`).then((r) => {
        if (r.ok) return r.json() as Promise<T>;
        if (r.status === 404) return null; // no such shard: a real "no results"
        throw new Error(`HTTP ${r.status}`);
      });
      p.catch(() => this.cache.delete(path)); // transient failures can be retried
      this.cache.set(path, p);
    }
    return p;
  }

  async postcode(full: string): Promise<LngLat | null> {
    const outward = full.slice(0, -3);
    const shard = await this.getJSON<Record<string, LngLat>>(`geocode/pc/${outward}.json`).catch(() => null);
    return shard?.[full] ?? null;
  }

  /** A Dutch postcode's point ("1012", "LG"), or its four-digit area's middle without the letters. */
  async nlPostcode(digits: string, letters = ""): Promise<LngLat | null> {
    const shard = await this.getJSON<Record<string, LngLat>>(`geocode/pc/${digits}.json`).catch(() => null);
    return shard?.[`${digits}${letters.toUpperCase()}`] ?? null;
  }

  /**
   * A point for a code of a country whose format the data describes, or null when there is no such
   * code. Where the data holds only a code's area (Ireland: Eircode routing keys are open, full
   * Eircodes aren't), a full code gives its area's point: `area` is then the part that was found.
   */
  async patternPostcode(code: string): Promise<{ at: LngLat; area?: string } | null> {
    if (!this.format) return null;
    const key = patternKey(code);
    const shard = await this.getJSON<Record<string, LngLat>>(`geocode/pc/${key.slice(0, this.format.shard)}.json`).catch(() => null);
    if (!shard) return null;
    if (shard[key]) return { at: shard[key], ...(this.format.areas?.includes(key.length) ? { area: key } : {}) };
    for (const n of [...(this.format.areas ?? [])].sort((a, b) => b - a)) {
      const area = key.slice(0, n);
      if (key.length > n && shard[area]) return { at: shard[area], area };
    }
    return null;
  }

  /** A US ZIP code's point, from the shard named by its first three digits. */
  async zipCode(zip: string): Promise<LngLat | null> {
    const shard = await this.getJSON<Record<string, LngLat>>(`geocode/pc/${zip.slice(0, 3)}.json`).catch(() => null);
    return shard?.[zip] ?? null;
  }

  /** The middle of a postcode district ("LS6"), or of a sector of it ("LS6 1"). */
  async outwardCentre(outward: string, sector?: string): Promise<LngLat | null> {
    const shard = await this.getJSON<Record<string, LngLat>>(`geocode/pc/${outward.toUpperCase()}.json`).catch(() => null);
    if (!shard) return null;
    const head = `${outward.toUpperCase()}${sector ?? ""}`;
    const pts = Object.entries(shard)
      .filter(([k]) => sector === undefined || (k.startsWith(head) && k.length === head.length + 2))
      .map(([, p]) => p);
    if (!pts.length) return null;
    const r5 = (v: number) => Math.round(v * 1e5) / 1e5;
    return [r5(pts.reduce((a, p) => a + p[0], 0) / pts.length), r5(pts.reduce((a, p) => a + p[1], 0) / pts.length)];
  }

  /** Up to 2,000 rank points for being close to where the person is searching (none beyond ~100 km). */
  private closeness(at: LngLat, around?: LngLat): number {
    return around ? 2000 * Math.exp(-km(at, around) / 15) : 0;
  }

  private nameResult(e: NameEntry, area?: AdminInfo): PlaceResult {
    // its county, to tell apart places of the same name, unless the name or context says it
    const show = area?.show && !normalise(`${e[0]} ${e[5]}`).includes(normalise(area.show)) ? area.show : "";
    return {
      label: e[0],
      detail: [this.kindLabel[e[1]] ?? e[1], e[5] ? `near ${e[5]}` : "", show].filter(Boolean).join(", "),
      kind: e[1],
      at: [e[2], e[3]],
    };
  }

  /** Towns, stations, universities and hospitals (the gazetteer), best first. */
  async names(query: string, limit = 8): Promise<PlaceResult[]> {
    return (await this.scoredNames(query)).slice(0, limit).map((s) => s.result);
  }

  /** Each names shard's words, and its names without spaces for the typo check: worked out once. */
  private shardWords = new WeakMap<NameEntry[], { words: string[]; compact: string[] }[]>();
  private wordsOf(shard: NameEntry[]) {
    let w = this.shardWords.get(shard);
    if (!w) {
      w = shard.map((e) => ({
        words: streetWords(`${e[0]} ${e[5] ?? ""} ${e[6] ?? ""}`),
        compact: [e[0], ...(e[6] ? e[6].split("; ") : [])].map((n) => normalise(n).replace(/ /g, "")),
      }));
      this.shardWords.set(shard, w);
    }
    return w;
  }

  /** `fuzzy`: when nothing matches, look for a typo (not when only checking a town's name). */
  /** `afterComma`: words typed after the first comma, which may name where the place is (the caller drops the commas). */
  private async scoredNames(query: string, around?: LngLat, fuzzy = true, afterComma: string[] = []): Promise<Scored[]> {
    // words as the names are compared: "Mt Pleasant" is "mount pleasant", "Ft Mill" "fort mill"
    const all = streetWords(query);
    const hinted = all.map((t) => NAME_HINTS[t]).find(Boolean);
    // hint words only count when they aren't the whole query ("station" alone still searches)
    const tokens = all.filter((t) => !(NAME_HINTS[t] && all.length > 1));
    const articles = this.lang?.nameStop;
    const keyTok = tokens.find((t) => t.length >= 2 && !STOP.has(t) && !articles?.has(t)) ?? tokens.find((t) => t.length >= 2);
    // "the of": nothing to look for
    if (!keyTok || tokens.every((t) => STOP.has(t))) return [];
    // the shard is named by the word as typed (and the expanded word: "mt" is filed under "mo")
    const raw = normalise(query).split(" ").find((t) => t.length >= 2 && !STOP.has(t) && !articles?.has(t) && !(NAME_HINTS[t] && all.length > 1));
    const keys = [...new Set([keyTok, ...(raw ? [raw] : [])].map((w) => nameKey(w, this.opts.namesSplit)))];
    const [shard, areas, cities] = await Promise.all([
      Promise.all(keys.map((k) => this.getJSON<NameEntry[]>(`geocode/names/${k}.json`).catch(() => null))).then((s) => [...new Set(s.flatMap((x) => x ?? []))]),
      this.admin(),
      bigCities(),
    ]);
    const out: Scored[] = [];
    const prepared = this.wordsOf(shard);
    for (const [i, e] of shard.entries()) {
      const words = prepared[i].words;
      const area = e[7] !== undefined ? areas[e[7]] : undefined;
      const inWords = (t: string) => words.some((w) => w.startsWith(t));
      const inArea = (t: string) => !!area?.words.some((w) => w.startsWith(t));
      const missing = tokens.filter((t) => !(STOP.has(t) && all.length > 1) && !inWords(t) && !inArea(t));
      // "Bishopstone, County of Herefordshire": "county" may be missing when the county matched
      if (missing.length && (missing.some((t) => !ADMIN_FILLER.has(t)) || !tokens.some((t) => !ADMIN_FILLER.has(t) && !inWords(t) && inArea(t)))) continue;
      // "university of south carolina" is that university before its branch campuses; a hint
      // word ("station") puts that kind first among equally good names, and other kinds must
      // have the word in their name ("Bath uni" is the university, not Bath)
      const ofKind = !hinted || e[1] === hinted;
      // (a hint word must then be in the name or where it is: "Bath uni" is not Bath)
      let fit =
        bestFit(all, e) ||
        (ofKind ? bestFit(tokens, e) : 0) ||
        // "Wick, South Gloucestershire": the name typed, then where it is
        // (words typed with the name that only its area has cap it below exact: "Orange County" is
        // the county before the city of Orange in it; words after a comma may be the area's)
        (ofKind || all.every((t) => STOP.has(t) || inWords(t) || inArea(t)) ? contextFit(ofKind ? tokens : all, e, afterComma, true) : 0);
      // the kind asked for, with every other word in its name ("Bath uni" is University of Bath):
      // as good as a name typed from its start
      if (hinted && e[1] === hinted && fit === 1 && tokens.every((t) => STOP.has(t) || streetWords(e[0]).some((w) => w.startsWith(t)))) fit = 2;
      const rank0 = area?.away ? this.awayRank(e[4]) : e[4];
      // a place under its own name a little before one that only had it once (Araquari was "Paraty"
      // until 1943; Paraty, Rio de Janeiro, is 40 people smaller): a tenth more of its rank
      const rank = fit > 0 && e[6] && nameFit(all, e[0]) >= fit ? rank0 * 1.1 : rank0;
      out.push({ result: this.nameResult(e, area), score: fit * 1e9 + (hinted && e[1] === hinted ? 5e8 : 0) + rank - (cutShort(tokens, words) ? CUT_SHORT : 0) + this.closeness([e[2], e[3]], around) - extraPenalty(all, e[0]), city: cityPoints([e[2], e[3]], e[1], cities) });
    }
    // nothing at all: a typo? ("Charelston", "Middlesborough", "StokeonTrent"). Names with the
    // same first two letters (this shard) within an edit or two, spaces ignored; never strong.
    // Only for a name typed on its own: not addresses ("main st columbia") or long phrases.
    if (!out.length && fuzzy && tokens.length <= 3 && !tokens.some((t) => /\d/.test(t))) {
      const want = normalise(query)
        .split(" ")
        .filter((t) => !(NAME_HINTS[t] && all.length > 1))
        .join("");
      const most = want.length >= 11 ? 3 : want.length >= 8 ? 2 : want.length >= 5 ? 1 : 0;
      if (most)
        for (const [i, e] of shard.entries()) {
          let d = most + 1;
          for (const n of prepared[i].compact) if (Math.abs(n.length - want.length) <= most) d = Math.min(d, editDistance(want, n, most));
          if (d <= most) {
            const area = e[7] !== undefined ? areas[e[7]] : undefined;
            const rank = area?.away ? this.awayRank(e[4]) : e[4];
            out.push({ result: this.nameResult(e, area), score: 1e9 - d * 1e8 + rank + this.closeness([e[2], e[3]], around) });
          }
        }
    }
    return out.sort((a, b) => b.score - a.score);
  }

  /**
   * Which shards hold the rows for a word (see pipeline/hah/find.py), and how many rows that is.
   * A word that stops at a split key ("sta") means every longer key under it as well as the
   * exact-word shard; when there are too many of those, only the exact word is searched.
   */
  private async leaves(keysPath: string, word: string): Promise<{ keys: string[]; count: number } | null> {
    const keys = await this.getJSON<Record<string, number>>(keysPath.replace("{c}", word[0])).catch(() => null);
    if (!keys) return null;
    let key = word.slice(0, 3);
    while (keys[key] === -1 && word.length > key.length) key = word.slice(0, key.length + 1);
    if (keys[key] !== -1) return keys[key] ? { keys: [key], count: keys[key] } : null;
    const under = Object.keys(keys).filter((k) => k.startsWith(key) && keys[k] > 0);
    const exact = keys[`${key}_`] ? [`${key}_`] : [];
    const chosen = under.length <= 6 ? under : exact;
    return chosen.length ? { keys: chosen, count: chosen.reduce((n, k) => n + keys[k], 0) } : null;
  }

  /**
   * `leaves` for a word in every spelling it is filed under. Typed words become numerals
   * ("ninth" is "9th", as OpenStreetMap usually has it), but a street the data spells out
   * ("Ninth Street", "Second Avenue") is filed under the word: both shards hold rows for it.
   */
  private async leavesOf(keysPath: string, word: string): Promise<{ keys: string[]; count: number } | null> {
    const spelled = SPELLED_ORDINALS[word];
    const [a, b] = await Promise.all([this.leaves(keysPath, word), spelled ? this.leaves(keysPath, spelled) : null]);
    if (!a || !b) return a ?? b;
    return { keys: [...new Set([...a.keys, ...b.keys])], count: a.count + b.count };
  }

  /**
   * The rows filed under the rarest of `words`, and the next rarest (a row isn't filed under its
   * town, so when the rarest word is a town the next one holds the match). Rows from both are
   * returned together, once each.
   */
  private async rows<T extends unknown[]>(keysPath: string, rowsPath: string, words: string[], tries = 2): Promise<T[]> {
    const unique = [...new Set(words)];
    const leaves = await Promise.all(unique.map((w) => this.leavesOf(keysPath, w)));
    const seenKeys = new Set<string>();
    const ranked = leaves
      .map((l, i) => (l ? { ...l, word: unique[i] } : null))
      // a "<word>-<town>" key (find.py TOWN_SPLIT) counts only where it exists: in a region
      // without it, the lookup lands on the word's own shard, which the word brings anyway
      .filter((l): l is { keys: string[]; count: number; word: string } => !!l && (!l.word.includes("-") || l.keys.every((k) => k.includes("-"))))
      .filter((l) => {
        const id = l.keys.join(",");
        if (seenKeys.has(id)) return false;
        seenKeys.add(id);
        return true;
      })
      .sort((a, b) => a.count - b.count);
    const found = ranked.slice(0, tries);
    // "<word>-<town>" keys are small, so they can fill every try with streets named after the common
    // word ("Gomes" in towns called "Cruz…"): the rarest word typed on its own ("Procópio") comes too
    // (Brazil, 2026-12-10: "Rua Procópio Gomes 211, Cruz Alta")
    if (found.length && found.every((l) => l.word.includes("-"))) {
      const plain = ranked.find((l) => !l.word.includes("-"));
      if (plain) found.push(plain);
    }
    // at most MAX_SHARDS files for one search (a word under a split key can mean several)
    const shards = await Promise.all(
      found
        .flatMap((l) => l.keys)
        .slice(0, MAX_SHARDS)
        .map((k) => this.getJSON<T[]>(rowsPath.replace("{key}", k)).catch(() => null)),
    );
    const seen = new Set<string>();
    const out: T[] = [];
    for (const row of shards.flatMap((r) => r ?? [])) {
      // name, context and where (street rows' number lists are long: only their first entry)
      const id = row.slice(0, 4).map((v) => (Array.isArray(v) ? `${v.length}:${JSON.stringify(v[0])}` : String(v))).join("|");
      if (seen.has(id)) continue;
      seen.add(id);
      out.push(row);
    }
    return out;
  }

  /** Every other named thing: shops, offices, schools, parks, campus buildings... */
  private async scoredFind(query: string, around?: LngLat): Promise<Scored[]> {
    const meta = this.opts.find;
    if (!meta) return [];
    const tokens = streetWords(query);
    const keyWords = tokens.filter((t) => t.length >= 3 && !STOP.has(t));
    if (!keyWords.length) return [];
    const [first, ...after] = query.split(",");
    const head = streetWords(first);
    const town = streetWords(after.join(" "));
    const out: Scored[] = [];
    const [found, areas, cities] = await Promise.all([this.rows<NameEntry>(meta.findKeys, meta.find, keyWords), this.admin(), bigCities()]);
    for (const e of found) {
      const area = e[7] !== undefined ? areas[e[7]] : undefined;
      const words = [...streetWords(`${e[0]} ${e[5]} ${e[6] ?? ""}`), ...(area?.words ?? [])];
      // a word naming what kind of thing it is may stand in for one in its name ("Stamford Bridge stadium")
      const own = tokens.filter((t) => !(!matchesAll([t], words) && kindAnswers(t, e[1])));
      const kindTyped = own.length < tokens.length;
      if (!own.some((t) => !STOP.has(t))) continue;
      if (!matchesAll(own, words)) {
        // "Riverbanks Zoo, Columbia": the parts after the first comma may name a place near it
        // that its own context (a street, another town) doesn't mention. The name must answer
        // the first part ("Fleet, Hampshire" is not Hampshire Health Consulting near Fleet).
        if (!town.length || !matchesAll(head, streetWords(`${e[0]} ${e[6] ?? ""}`))) continue;
        const left = town.filter((t) => !STOP.has(t) && !matchesAll([t], words) && !kindAnswers(t, e[1]));
        if (!left.length || left.some((t) => /\d/.test(t))) continue;
        const near = await this.placesNamed(left);
        if (!near.some((p) => km(p.at, [e[2], e[3]]) <= p.km)) continue;
      }
      const show = area?.show && !normalise(`${e[0]} ${e[5]}`).includes(normalise(area.show)) ? area.show : "";
      out.push({
        result: { label: e[0], detail: [e[1], e[5], show].filter(Boolean).join(", "), kind: "poi", at: [e[2], e[3]] },
        // words its context accounts for ("…, 1620 College St, Columbia") don't count against the
        // name; nor does a kind typed that it is (a small tie-break for those)
        score:
          // a kind matched by a kind word, not the name, is at most a strong match: "Warwick
          // University" is the University of Warwick before a university building called Warwick
          Math.min(contextFit(own, e, town, true), kindTyped ? 2 : 3) * 1e9 +
          (kindTyped ? 1e8 : 0) +
          (area?.away ? this.awayRank(e[4]) : e[4]) -
          (cutShort(own, words) ? CUT_SHORT : 0) +
          this.closeness([e[2], e[3]], around) -
          extraPenalty(own, e[0]),
        city: cityPoints([e[2], e[3]], "poi", cities),
      });
    }
    return out.sort((a, b) => b.score - a.score);
  }

  /**
   * "1620 College St", "40 Iden Crescent, Staplehurst", or a street on its own ("college
   * street"). Each street's name must account for the street words typed; any other words
   * should name its town. A street is `inTown` when they do: its own town matches, or they name
   * a place close to it (people write the post town or village, which often isn't the town the
   * map files the street under). Streets elsewhere still come back, after those.
   */
  /** Words that read as a street in the region's language: one ends like a street ("Kalverstraat"), or the first is a kind of street ("rue de Rivoli"). */
  private streetLike(street: string[]): boolean {
    const end = this.lang?.streetEnd;
    return (!!end && street.some((w) => w.length >= 5 && end.test(w))) || (street.length > 1 && !!this.lang?.streetStart?.has(street[0]));
  }

  private async addresses(query: string, around?: LngLat, zip?: string | null, noNumber = false, code?: string | null): Promise<{ result: PlaceResult; inTown: boolean; townNamed: boolean; town: number }[]> {
    const meta = this.opts.find;
    if (!meta) return [];
    // (`noNumber`: a number at the start is part of the street's name, "2e Weteringdwarsstraat")
    const parsed = noNumber ? null : splitAddress(query);
    const typed = parsed?.street ?? streetWords(query);
    // the last word as typed, while it may be unfinished: "1620 Gr" may be "Green", not "Grove"
    const rawLast = parsed ? parsed.rawLast : (normalise(query).split(" ").at(-1) ?? "");
    const unfinished = !parsed?.rest.length && STREET_WORDS[rawLast] !== undefined ? rawLast : "";
    // ZIP codes are a hint about where (handled by the caller), not words to match
    const street = typed.filter((w) => !/^\d{5}$/.test(w) || (!parsed && typed.indexOf(w) === 0));
    const rest = (parsed?.rest ?? []).filter((w) => !/^\d{5}$/.test(w));
    // kinds of street typed after a name: a first "St" is Saint ("St Mary's Menston")
    const types = street.filter((w, i) => i > 0 && STREET_TYPES.has(w));
    const firstType = street.findIndex((w, i) => i > 0 && STREET_TYPES.has(w) && !(unfinished && i === street.length - 1));
    // a street on its own is only looked for when the words say it's a street ("south" doesn't)
    if (!parsed && !types.length && !street.some((w, i) => i > 0 && STREETISH.has(w)) && !WELSH_STREET.has(street[0]) && !this.streetLike(street)) return [];
    // "Bank Foot station", "Gipsy Hill station": a kind of place, not a street, unless one is named
    if (!parsed && street.some((w) => KIND_HINTS[w]) && !types.length) return [];
    // articles a register leaves out of a street's name ("Rua das Flores" is "Rua Flores" in Portugal's): not missing when typed
    const articles = this.lang?.streetArticles;
    const kinds = this.lang?.streetKinds;
    const stop = (w: string) => STOP.has(w) || !!articles?.has(w) || !!kinds?.has(w);
    // (a name's fit without its kind of street, and 1 off when it is of another kind than typed:
    // "al. Niepodległości" is Aleja Niepodległości before a street of that name, "Niepodległości" the other way)
    const kindOf = (ws: string[]) => (kinds ? (ws.map((w) => kinds.get(w)).find((k) => k !== undefined) ?? "") : "");
    const fitOf = (named: string[], name: string) => {
      if (!kinds) return nameFit(named, name) * 100 - extraWords(named, name);
      const plain = streetWords(name).filter((w) => !kinds.has(w)).join(" ");
      const q = named.filter((w) => !kinds.has(w));
      return nameFit(q, plain) * 100 - extraWords(q, plain) - (kindOf(street) === kindOf(streetWords(name)) ? 0 : 1);
    };
    const usable = street.filter((w) => (w.length >= 3 || /^\d+$/.test(w)) && !stop(w));
    const core = usable.filter((w) => !this.generic(w));
    // "185 park cir branchville": with commas missing, the only core word may be the town, so
    // words like "park" and "hill" are looked up too (never kinds of street or directions)
    const keyWords = core.length ? [...core, ...usable.filter((w) => STREETISH.has(w) && core.length < 3)] : usable;
    if (unfinished.length >= 3 && !core.length) keyWords.push(unfinished);
    if (!keyWords.length) return [];
    // the rarest words may be the town ("main st columbia", "3 sweet hill drive bury st edmunds"):
    // the street is in one of the next shards
    // a street word in thousands of towns ("Rue de l'Église") is also filed under "<word>-<town
    // word>" (pipeline/hah/find.py, TOWN_SPLIT): looked up from the other words typed, those
    // files are the lightest
    const townTyped = [...rest, ...core].filter((t) => t.length >= 3 && !STOP.has(t) && !/^\d+$/.test(t));
    const byTown = core.flatMap((w) => townTyped.filter((t) => t !== w).map((t) => `${w}-${t}`));
    const [rows, areas] = await Promise.all([this.rows<StreetRow>(meta.addrKeys, meta.addr, [...keyWords, ...byTown], 3), this.admin()]);
    const towns = (words: string[]) => this.placesNamed(words);
    const scored = await Promise.all(
      rows.map(async (r) => {
        const nameWords = streetWords(r[0]);
        // whole words, except the last word typed, which may be unfinished ("sweet" isn't Sweetbank)
        const last = street.length - 1;
        const inName = street.filter((t, i) =>
          nameWords.some((w) => (i === last && !parsed?.rest.length ? w.startsWith(t) || (!!unfinished && w.startsWith(unfinished)) : w === t)),
        );
        // matched on a real word of its name, not only "station" or "university"
        if (!inName.some((t) => keyWords.includes(t) && !KIND_HINTS[t])) return null;
        // a kind of street typed must be the street's kind ("main st" isn't Main Avenue). With
        // commas, every one typed; without, the first, which ends the street's part ("3 sweet
        // hill drive bury st edmunds": "St" there is the town's)
        if (parsed?.rest.length ? types.some((t) => !nameWords.includes(t)) : firstType > 0 && !nameWords.includes(street[firstType])) return null;
        const area = r[4] !== undefined ? areas[r[4]] : undefined;
        // without commas, a town comes after the street ("main st columbia"), never before it
        // ("Holland Park School" is not School Field in a hamlet called Holland)
        // (a word's first place: "88 o king road tseung kwan o" has the street's "o" in its town too)
        const lastInName = Math.max(...inName.map((t) => street.indexOf(t)));
        const before = parsed?.rest.length ? [] : street.filter((t, i) => i < lastInName && !inName.includes(t) && !stop(t) && !this.generic(t) && !KIND_HINTS[t]);
        if (before.length) return null;
        const keep = (t: string) => !stop(t) && !this.generic(t) && !KIND_HINTS[t];
        const leftOfStreet = street.filter((t) => !inName.includes(t)).filter(keep);
        // what's left to say where: the street part's leftover words (no commas: "main st
        // columbia"), and each part after a comma ("…, Whitchurch, Cardiff")
        const notZip = (t: string) => keep(t) && !/^\d{5}$/.test(t);
        const parts = (parsed?.rest.length ? [leftOfStreet, ...parsed.parts.map((p) => p.filter(notZip))] : [[...leftOfStreet, ...rest.filter(keep)]]).filter((p) => p.length);
        const left = parts.flat();
        const at = this.streetPoint(r);
        if (!at) return null;
        // per part: 3 for its own town, 2 for a place of that name nearby, 1 for its county or
        // district alone ("…, Kent"; Keighley is in the district of Bradford, but "Bradford" means
        // the town); summed, but 0 when any part is none of those (a town far away). With no town
        // given: 3. With commas, street words its name lacks ("Daisy" of "Daisy Meadow") must be
        // its own town's, and add nothing.
        const ctxWords = streetWords(r[1]);
        // (not the home state's own name: every row at home has it, so it tells them apart no
        // better than chance, and New York's is its biggest city's: "…, New York" for a
        // Brooklyn street would count as its state and the city near it, ahead of Manhattan's)
        const home = area && !area.away && this.state ? streetWords(this.state.name) : [];
        const adminWords = (area?.words ?? []).filter((w) => !home.includes(w));
        let town = parts.length ? 0 : 3;
        let fromTown = 0;
        let adminNear = 0;
        const commas = !!parsed?.rest.length;
        const wrongStreet = commas && leftOfStreet.some((t) => !ctxWords.includes(t));
        const towns_ = wrongStreet ? [] : parts.filter((p) => !(commas && p === leftOfStreet));
        if (!wrongStreet && !towns_.length) town = 3;
        for (const part of towns_) {
          const place = part.filter((t) => !ctxWords.some((w) => w.startsWith(t)));
          if (!place.length) {
            town += 3;
            continue;
          }
          // county words aside, a part names the town ("Staplehurst, Kent"); a district named
          // like its town ("Chelmsford", "Glasgow City") counts most when the town is near too
          const unnamed = place.filter((t) => !adminWords.includes(t) && !ADMIN_FILLER.has(t));
          const near = (await towns(unnamed.length ? unnamed : place)).map((p) => ({ d: km(p.at, at), max: p.km })).filter((p) => p.d <= p.max);
          if (!unnamed.length) {
            // (2, not 3, beside a town of that name: a street filed under the town itself is the
            // better answer, as Spain's provinces are named like their capitals: "…, Valladolid"
            // is the city before Laguna de Duero in its province)
            town += 1 + (near.length ? 1 : 0);
            if (near.length) adminNear += 1;
            // (Keighley is in Bradford's district and near it; a street in Bradford itself first)
            fromTown = Math.max(fromTown, near.length ? Math.min(...near.map((p) => p.d)) : Infinity);
            continue;
          }
          if (!near.length) {
            town = 0;
            fromTown = Infinity;
            break;
          }
          town += 2;
          fromTown = Math.max(fromTown, Math.min(...near.map((p) => p.d)));
        }
        // the ZIP code typed is the street's own: it's in the place meant, whatever the town says
        if (zip && !wrongStreet && r[1].split(/[\s,]+/).some((w) => w.slice(0, 5) === zip)) town += 2;
        // a postcode typed (any country's) that isn't the street's own: said to be somewhere else
        // (letters and digits only, as the data files a code: "3025617" is "3025-617")
        const zipOff = !!code && /\d/.test(r[1]) && !r[1].split(",").some((p) => patternKey(p).includes(patternKey(code)));
        const number = parsed ? this.numberOn(r, parsed.number) : null;
        // a direction typed but missing from the name counts against it
        const named = street.filter((t) => inName.includes(t) || DIRECTIONS.has(t));
        // with commas, words in the street's part that its name lacks count against it
        const missing = parsed?.rest.length ? street.filter((t) => !inName.includes(t) && !stop(t) && !DIRECTIONS.has(t)).length : 0;
        return { r, at, fit: fitOf(named, r[0]) - 150 * missing, town, fromTown, number, named: left.length > 0, away: !!area?.away, adminNear, zipOff };
      }),
    );
    const found = scored.filter((s): s is NonNullable<typeof s> => !!s);
    // a district named like its town counts 2 beside the town, not 3 (above). But when no street
    // as high has the number asked for, an address mapped with it beside the town is the one
    // meant: "Tervuursesteenweg 448, Mechelen" is in Hofstade, in Mechelen's arrondissement; the
    // city's Tervuursesteenweg has no 448. It then counts as the town's own (3 again)
    // (not one whose postcode isn't the one typed: "Plaza San Miguel 6, 47003 Valladolid" isn't Corcos's, 47280)
    // Only as good a name ("Rue des Prés" is not Prés Mais), and when the town has a street of that
    // name, the same street running on past its edge: within 3 km of it (Rathausstraße 5 in
    // Glücksburg, 9 km out, is not "Rathausstraße 5 Flensburg"; the city's map lacks the number)
    // (fit is ranked before town, so a raise only ever settles streets that fit as well: any street
    // in a place named that fits better is kept ahead by refusing the raise outright)
    const can = (s: (typeof found)[number]) => s.town > 0 && s.adminNear > 0 && !s.zipOff && !!s.number && !s.number.approx;
    const bestFit = Math.max(-Infinity, ...found.filter((s) => s.town > 0).map((s) => s.fit));
    // (the same street whatever its articles: Coimbra's "Rua do Norte" is "rua norte 4 coimbra")
    const bare = (name: string) => streetWords(name).filter((w) => !stop(w)).join(" ");
    const points = (s: (typeof found)[number]): LngLat[] => [s.at, ...s.r[2].map((n) => [n[1], n[2]] as LngLat)];
    const raise = found.filter((s) => {
      if (!can(s) || s.fit < bestFit) return false;
      const to = s.town + s.adminNear;
      const above = found.filter((t) => t !== s && t.town >= to);
      if (above.some((t) => t.number)) return false;
      const same = above.filter((t) => bare(t.r[0]) === bare(s.r[0]));
      return !same.length || same.some((t) => points(t).some((p) => km(p, s.number!.at) <= 3));
    });
    for (const s of raise) s.town += s.adminNear;
    const streets = found
      .sort(
        (a, b) =>
          Number(b.town > 0) - Number(a.town > 0) ||
          // over the state line, after the street at home (when the town typed doesn't say)
          Number(a.away) - Number(b.away) ||
          b.fit - a.fit ||
          b.town - a.town ||
          // a mapped number (an address point) before one placed along its block, before none
          numberRank(b.number) - numberRank(a.number) ||
          a.fromTown - b.fromTown ||
          this.closeness(b.at, around) - this.closeness(a.at, around) ||
          b.r[2].length - a.r[2].length,
      );
    return streets.map(({ r, at, town, number, named }) => {
      const [name, ctx, nums] = r;
      // in the town that was asked for (when one was)
      const inTown = town > 0;
      const townNamed = inTown && named;
      if (parsed && number) {
        const approx = number.approx ? "Address (approximate position)" : "Address";
        return { result: { label: this.lang?.numberAfter ? `${name} ${number.label}` : `${number.label} ${name}`, detail: [approx, ctx].filter(Boolean).join(", "), kind: "address", at: number.at }, inTown, townNamed, town };
      }
      // the street itself, at the address nearest the number asked for (or its middle one)
      let where = at;
      const want = parsed ? parseInt(parsed.number, 10) : NaN;
      const numbered = nums.filter((n) => n[0]);
      if (numbered.length && Number.isFinite(want)) {
        const mid = numbered.reduce((best, n) => (Math.abs(parseInt(n[0], 10) - want) < Math.abs(parseInt(best[0], 10) - want) ? n : best), numbered[0]);
        where = [mid[1], mid[2]];
      }
      const detail = parsed ? `Street (no number ${parsed.number} on our map)` : "Street";
      return { result: { label: name, detail: [detail, ctx].filter(Boolean).join(", "), kind: "street", at: where }, inTown, townNamed, town };
    });
  }

  /**
   * The query with misspelt words put right, or null: each word of five letters or more that no
   * street or named thing has is replaced by the closest word that one does (one edit, or two for
   * long words), from the index files the word would be in. Kinds of street are checked first.
   */
  private async corrected(query: string): Promise<string | null> {
    const meta = this.opts.find;
    if (!meta) return null;
    // commas kept (an address needs them); at most the three longest words looked at, and only
    // in a short query: each costs a few index files
    const parts = query.split(",").map((p) => normalise(p).split(" ").filter(Boolean));
    const all = parts.flat();
    if (all.length > 8) return null;
    const checked = new Set([...all].filter((w) => w.length >= 5 && !/\d/.test(w)).sort((a, b) => b.length - a.length).slice(0, 3));
    let changed = false;
    const fixWord = async (w: string): Promise<string> => {
      if (!checked.has(w) || STOP.has(w) || STREET_WORDS[w] || this.generic(w)) return w;
      const most = w.length >= 8 ? 2 : 1;
      const type = [...STREET_TYPES].find((t) => t.length >= 4 && editDistance(w, t, 1) <= 1);
      if (type) {
        changed = true;
        return type;
      }
      const counts = new Map<string, number>();
      for (const [keys, path] of [
        [meta.findKeys, meta.find],
        [meta.addrKeys, meta.addr],
      ] as const) {
        const near = await this.nearbyKeys(keys, w);
        const shards = await Promise.all(near.map((k) => this.getJSON<unknown[][]>(path.replace("{key}", k)).catch(() => null)));
        for (const row of shards.flatMap((x) => x ?? [])) for (const v of normalise(String(row[0])).split(" ")) counts.set(v, (counts.get(v) ?? 0) + 1);
      }
      let best: [string, number, number] | null = null;
      for (const [v, n] of counts) {
        if (v === w || Math.abs(v.length - w.length) > most) continue;
        const d = editDistance(w, v, most);
        if (d <= most && (!best || d < best[1] || (d === best[1] && n > best[2]))) best = [v, d, n];
      }
      // a real but rare word ("Collage Way" somewhere) gives way to a far commoner one nearby
      if (!best || best[2] < 20 * (counts.get(w) ?? 0)) return w;
      changed = true;
      return best[0];
    };
    const fixed = await Promise.all(parts.map(async (p) => (await Promise.all(p.map(fixWord))).join(" ")));
    return changed ? fixed.join(", ") : null;
  }

  /**
   * The index files a misspelt word's right spelling may be in: its own, and when its key was
   * split, the others under the same prefix ("collage" is filed beside "college": "colla" and
   * "colle" under "coll"). The smallest few.
   */
  private async nearbyKeys(keysPath: string, word: string, most = 6): Promise<string[]> {
    const keys = await this.getJSON<Record<string, number>>(keysPath.replace("{c}", word[0])).catch(() => null);
    if (!keys) return [];
    let key = word.slice(0, 3);
    while (keys[key] === -1 && word.length > key.length) key = word.slice(0, key.length + 1);
    const parent = keys[key] === -1 ? key : key.length > 3 ? key.slice(0, -1) : null;
    if (!parent) return keys[key] ? [key] : [];
    return Object.keys(keys)
      .filter((k) => k.startsWith(parent) && keys[k] > 0)
      .sort((a, b) => Number(b.startsWith(key)) - Number(a.startsWith(key)) || keys[a] - keys[b])
      .slice(0, most);
  }

  private placeCache = new Map<string, Promise<{ at: LngLat; km: number }[]>>();
  /**
   * Places a town part of what was typed may name, each with how far from it still counts as in
   * it. Whole words only, and the best-fitting only: "manchester" is Manchester, not Manchester
   * Square; "gipsy" is not Gipsyville.
   */
  private stateIsPlaceP?: Promise<boolean>;
  /** Whether a city or town in the region has the home state's own name (New York does). */
  private stateIsPlace(): Promise<boolean> {
    if (!this.state) return Promise.resolve(false);
    const name = normalise(this.state.name);
    this.stateIsPlaceP ??= this.scoredNames(name, undefined, false)
      .then((s) => s.some((x) => PLACE_KINDS.has(x.result.kind) && normalise(x.result.label) === name))
      .catch(() => {
        this.stateIsPlaceP = undefined; // asked again next time
        return false;
      });
    return this.stateIsPlaceP;
  }

  private placesNamed(words: string[]): Promise<{ at: LngLat; km: number }[]> {
    const key = words.join(" ");
    let p = this.placeCache.get(key);
    if (!p) {
      p = this.scoredNames(key, undefined, false).then((s) => {
        const places = s.filter((x) => PLACE_KINDS.has(x.result.kind) && startsWithWords(streetWords(x.result.label), words));
        const best = Math.floor((places[0]?.score ?? 0) / 1e9);
        return places.filter((x) => Math.floor(x.score / 1e9) === best).slice(0, 12).map((x) => ({ at: x.result.at, km: TOWN_KM[x.result.kind] ?? 6 }));
      });
      // an empty answer may be a shard that failed to load: asked again next time
      p.then((r) => r.length || this.placeCache.delete(key)).catch(() => this.placeCache.delete(key));
      this.placeCache.set(key, p);
    }
    return p;
  }

  /** A house number on a street: mapped, or placed along its block from the Census ranges. */
  private numberOn(r: StreetRow, number: string): { label: string; at: LngLat; approx: boolean } | null {
    const hit = r[2].find((n) => n[0] && n[0].toLowerCase().replace(/\s+/g, "") === number);
    if (hit) return { label: hit[0], at: [hit[1], hit[2]], approx: false };
    const at = /^\d+$/.test(number) && r[3] ? placeInRanges(parseInt(number, 10), r[3]) : null;
    return at ? { label: number, at, approx: true } : null;
  }

  /** Where a street is: its middle mapped address, else its marker, else its middle block. */
  private streetPoint(r: StreetRow): LngLat | null {
    const numbered = r[2].filter((n) => n[0]);
    const n = numbered[Math.floor(numbered.length / 2)] ?? r[2][0];
    if (n) return [n[1], n[2]];
    const b = r[3]?.[Math.floor(r[3].length / 2)];
    return b ? [(b[2] + b[4]) / 2, (b[3] + b[5]) / 2] : null;
  }

  /**
   * Places whose point falls in the map cells overlapping `bbox` [w, s, e, n], for naming
   * areas. Null when the region has no such data or the box spans too many cells to be worth it.
   */
  async near(meta: { path: string; cellLon: number; cellLat: number } | undefined, bbox: [number, number, number, number], maxCells = 48): Promise<NearEntry[] | null> {
    if (!meta) return null;
    const [w, s, e, n] = bbox;
    const keys: string[] = [];
    for (let ix = Math.floor(w / meta.cellLon); ix <= Math.floor(e / meta.cellLon); ix++)
      for (let iy = Math.floor(s / meta.cellLat); iy <= Math.floor(n / meta.cellLat); iy++) keys.push(`${ix}_${iy}`);
    if (!keys.length || keys.length > maxCells) return null;
    const cells = await Promise.all(keys.map((k) => this.getJSON<NearEntry[]>(meta.path.replace("{cell}", k)).catch(() => null)));
    return cells.flatMap((c) => c ?? []);
  }

  /** A point read from coordinates, a map link or a Plus Code; flagged when it's off this region's map. */
  private async point(text: string, around?: LngLat): Promise<PlaceResult[] | null> {
    // OS grid references only where they mean something: "SC 2920" is a ZIP being typed
    const p = parsePlace(text, { grid: this.ukCodes });
    if (!p) return null;
    if (p.kind === "short-link")
      return [
        {
          label: "Short links can’t be opened here",
          detail: "Open it in your maps app, then copy the coordinates or the full link from the address bar.",
          kind: "note",
          at: [0, 0],
          note: true,
        },
      ];
    if (p.kind === "text") return this.search(p.text, around);
    let at: LngLat | null;
    let label: string | undefined;
    let detail: string | undefined;
    if (p.kind === "short-plus-code") {
      // "XX6C+W8 Columbia, South Carolina": the town, without its state (the longest run of
      // words from the start that names a place)
      let ref: PlaceResult | undefined;
      const words = cleanQuery(p.locality).split(/[\s,]+/).filter(Boolean);
      for (let n = words.length; n > 0 && !ref; n--) {
        const typed = words.slice(0, n).join(" ");
        ref = (await this.names(typed, 8)).find((r) => PLACE_KINDS.has(r.kind) && startsWithWords(streetWords(r.label), streetWords(typed)));
      }
      at = recoverPlusCode(p.code, ref?.at ?? this.opts.centre ?? [0, 0]);
      label = p.code;
      // the town it was completed from, so a wrong guess is visible
      detail = ref ? `Plus Code, near ${ref.label}` : "Plus Code";
    } else {
      // the numbers the other way round, or a longitude's minus sign forgotten ("34.0, 81.0" in
      // South Carolina): whichever reading falls on this region's map
      const region = this.region;
      const readings: LngLat[] = [p.at, ...(p.alt ? [p.alt] : []), ...(p.bare ? [[-p.at[0], p.at[1]] as LngLat] : [])];
      at = (region && readings.find((r) => inRegion(r, region))) || p.at;
      label = p.label;
    }
    if (!at) return null;
    const outside = !!this.region && !inRegion(at, this.region);
    detail ??= label ? `Pinned place, ${formatPoint(at)}` : "Coordinates";
    return [{ label: label ?? formatPoint(at), detail, kind: "point", at, ...(outside ? { outside } : {}) }];
  }

  /**
   * Suggestions for what the user has typed: a point, a postcode, an address, then names.
   * `around`: where the person is searching (another place in their search, the map they're
   * looking at), so the Starbucks nearby comes before one across the state.
   */
  async search(query: string, around?: LngLat, fixTypos = true): Promise<PlaceResult[]> {
    // ("13, rue Erasme": a comma after the house number, as Luxembourg and France write it, is no break)
    const typed = this.lang?.tidy ? this.lang.tidy(query) : query;
    const raw = dropCountry(typed.trim(), this.opts.countryNames).replace(/^(\d{1,3}[a-z]?)\s*,\s*(?=\p{L})/iu, "$1 ");
    if (raw.length < 2) return [];
    // `around` is passed down, not kept: two searches at once each rank around their own spot
    const pt = await this.point(raw, around);
    if (pt) return pt;
    const q = cleanQuery(raw, this.state, this.state ? cleanQuery(raw, this.state, true) !== cleanQuery(raw, this.state) && (await this.stateIsPlace()) : false);
    // the home state typed: the same search, with places over the state line after those in it
    // (a copy, not a field set here: two searches at once each keep their own)
    if (this.state && !this.homeTyped && q !== cleanQuery(raw)) {
      const home: Geocoder = Object.assign(Object.create(this), { homeTyped: true });
      return home.search(query, around, fixTypos);
    }
    const results: PlaceResult[] = [];
    let nameQuery = q;
    // a Dutch postcode in an address: second, after the address it belongs to
    let postcodeAfter: PlaceResult | null = null;
    // a postcode typed that the data holds (any country's): an address elsewhere is not the one meant
    let typedCode: string | null = null;
    if (this.zip) {
      // "29201", "SC 29201", "zip 29201", "ZIP code 29201"
      // (read from what was typed: the state and a ZIP at the end are what cleanQuery drops)
      const typed = raw
        .replace(/\s+/g, " ") // first: the end-anchored pattern is slow on long runs of spaces
        .replace(/(?:^|[ ,])(?:usa?|united states)$/i, "")
        .replace(/^(?:zip(?: ?code)?|postal code)[: ]+/i, "");
      const zip = ZIP.exec(q)?.[1] ?? ZIP.exec(typed)?.[1] ?? (this.state ? new RegExp(String.raw`^(?:${escape(this.state.abbr)}|${escape(this.state.name)}),?\s+(\d{5})(?:-\d{4})?$`, "i").exec(typed)?.[1] : undefined);
      if (zip) {
        const at = await this.zipCode(zip);
        return at ? [{ label: zip, detail: "ZIP code", kind: "postcode", at }] : [];
      }
    } else if (this.nl) {
      // "1012": the postcode's area; "1012 LG", alone or in an address, the postcode's point
      if (NL_PC4.test(q.trim())) {
        const at = await this.nlPostcode(q.trim());
        return at ? [{ label: q.trim(), detail: "Postcode area", kind: "postcode", at }] : [];
      }
      const m = NL_PC.exec(q);
      if (m) {
        const at = await this.nlPostcode(m[1], m[2]);
        if (at) postcodeAfter = { label: `${m[1]} ${m[2].toUpperCase()}`, detail: "Postcode", kind: "postcode", at };
        // what's left is the address and its town; the postcode says roughly where
        nameQuery = q.replace(NL_PC, " ").replace(/\s+/g, " ").replace(/\s*,\s*(?:,\s*)*/g, ", ").replace(/^[,\s]+|[,\s]+$/g, "");
        if (at && !around) around = at;
        // the postcode and the house number alone ("1012 LG 108"): the postcode is a few doors, and
        // the number alone would find things numbered like it anywhere
        if (/^\d+\s?[a-z]?(?:\s?[-/]\s?[a-z\d]{1,4})?$/i.test(nameQuery)) return postcodeAfter ? [postcodeAfter] : [];
      }
    } else if (this.format) {
      typedCode = null;
      // the whole text a code or one of its areas; or a code where an address has it, which is
      // dropped from the address and says roughly where. A number that isn't a code is left alone
      // (read from what was typed: cleaning a query drops five digits at its end as a US ZIP code)
      const found = postcodeInText(raw, this.format);
      const hit = found ? await this.patternPostcode(found.code) : null;
      if (found && hit) {
        typedCode = found.code;
        const at = hit.at;
        // (a full code the data doesn't hold is shown as its area: "D02", not a point it isn't at)
        const here: PlaceResult = { label: hit.area ?? found.code.toUpperCase().replace(/\s+/g, " "), detail: hit.area ? (this.format.areaLabel ?? this.format.label) : this.format.label, kind: "postcode", at };
        if (found.whole || found.rest.length < 2 || /^\d+\s?[a-z]?$/i.test(found.rest)) return [here];
        postcodeAfter = here;
        // ("…, Newtown NSW 2042": with the code gone, the state before it is at the end)
        nameQuery = cleanQuery(dropCountry(found.rest, this.opts.countryNames), this.state);
        if (!around) around = at;
      }
    } else if (this.ukCodes) {
      const pc = findPostcode(q);
      const sector = SECTOR_PC.exec(q);
      // a district with a place's name beside it: "M14 Manchester", "Islington N1"
      const words = q.split(/[\s,]+/).filter(Boolean);
      // (the rest must be words, not "J15": "M25 J15" is a motorway junction)
      const district = OUTWARD_PC.test(q)
        ? q
        : words.length > 1 && words.filter((w) => OUTWARD_PC.test(w) && /\d/.test(w)).length === 1 && words.every((w) => OUTWARD_PC.test(w) || /^[a-z]{3,}$/i.test(w))
          ? [words[0], words.at(-1)!].find((w) => OUTWARD_PC.test(w) && /\d/.test(w))
          : undefined;
      // "M6 services" is no district: the other words must name a place ("M14 Manchester")
      const besidePlace = async () =>
        (await this.scoredNames(words.filter((w) => w !== district).join(" "), undefined, false)).some((s) => PLACE_KINDS.has(s.result.kind) && s.score >= 2e9);
      if (pc) {
        const at = await this.postcode(pc.full);
        if (at) results.push({ label: `${pc.outward} ${pc.full.slice(-3)}`, detail: "Postcode", kind: "postcode", at });
        nameQuery = q.replace(FULL_PC, "").replace(/[,\s]+$/, "");
      } else if (sector) {
        const at = await this.outwardCentre(sector[1], sector[2]);
        if (at) results.push({ label: `${sector[1].toUpperCase()} ${sector[2]}`, detail: "Postcode sector", kind: "postcode", at });
        if (at) return results;
      } else if (district && (district === q || (await besidePlace()))) {
        const at = await this.outwardCentre(district);
        if (at) results.push({ label: district.toUpperCase(), detail: "Postcode district", kind: "postcode", at });
        // the rest is the place the district is in, said for clarity
        if (at && district !== q) return results;
      }
    }
    if (nameQuery.trim().length < 2) return postcodeAfter ? [postcodeAfter] : results;
    // a Dutch street that starts with an ordinal and has no number after it ("2e Weteringdwarsstraat"):
    // its "2e" is part of its name. (Checked before moving a number: "Hoofdweg 67e" is house 67e)
    const ordinalStreet = !!this.lang?.ordinal?.test(nameQuery.trim()) && numberFirst(nameQuery) === nameQuery;
    for (const [short, full] of this.lang?.shortForms ?? []) nameQuery = nameQuery.replace(short, full);
    // "Lugar Onao 19, Onao": an address in a hamlet, which has no street of its own on the map
    const hamletP = this.hamletAddress(nameQuery);
    if (this.lang?.streetNumberAfterSlash) nameQuery = nameQuery.replace(/\b\d{1,5}\/(\d{1,4}[a-z]?)\b/gi, "$1");
    if (this.lang?.numberAfter) nameQuery = numberFirst(nameQuery);
    // a ZIP code in an address says roughly where, when nothing else does
    const typedZip = this.zip ? zipInAddress(raw) : null;
    if (typedZip && !around) around = (await this.zipCode(typedZip)) ?? undefined;
    const [addresses, scored] = await Promise.all([this.addresses(nameQuery, around, typedZip, ordinalStreet, typedZip ?? typedCode), this.scoredText(nameQuery, around)]);
    // exact addresses in the town asked for first; then streets, those in that town first
    // ("Thompson Close, Maltby" is that street before an access point in Ilford named after one)
    // (a street there without the number comes first only when no address there has it; and a
    // street filed under that town beats one in a town nearby: Leeds, not Huddersfield)
    const tier = Math.max(0, ...addresses.filter((a) => a.inTown).map((a) => a.town));
    const top = addresses.filter((a) => a.inTown && a.town === tier);
    const hasAddress = top.some((a) => a.result.kind === "address");
    const first = (a: (typeof addresses)[number]) => a.inTown && a.town === tier && (hasAddress ? a.result.kind === "address" : a.townNamed);
    const exact = addresses.filter(first).map((a) => a.result);
    const streets = addresses.filter((a) => !first(a)).sort((a, b) => Number(b.inTown) - Number(a.inTown)).map((a) => a.result);
    // a good name match ("Columbia" the city) beats a street named after it
    const strong = scored.filter((s) => s.score >= 2e9 && !s.partial).map((s) => s.result);
    // a name matched whole ("Hunting Island State Park"): before streets that only share a word
    const whole = scored.filter((s) => s.score >= 3e9 && !s.partial).map((s) => s.result);
    // matched by the first part only ("Thompson Close" of "Thompson Close, Maltby"): after the
    // street in that town, unless it's at the address given (a building, then its address)
    const partial = scored.filter((s) => s.score >= 2e9 && s.partial).map((s) => s.result);
    const weak = scored.filter((s) => s.score < 2e9).map((s) => s.result);
    // a named thing at the address or on the street given ("Prisma Health Richland Hospital, 5
    // Medical Park Rd, Columbia") leads: it's what was copied
    const reach = exact[0]?.kind === "address" ? 0.05 : 0.6;
    // (only a name typed in full, or Google's "Name, address": not a hotel that is merely on King Street)
    const building = exact[0] ? [...whole, ...partial].find((p) => p.kind !== "street" && km(p.at, exact[0].at) < reach) : undefined;
    const numbered = exact.filter((r) => r.kind === "address");
    const hamlet = await hamletP;
    const bare = (s: string) => streetWords(s).filter((w) => !STOP.has(w)).join(" ");
    // things of that name elsewhere come after the street in the town asked for: "Plaça de Catalunya,
    // Barcelona" is not the park in Sabadell, which is in Barcelona's province
    // (the whole name typed: "Hyde Park, Austin" is not Hyde Street)
    const elsewhere = nameQuery.includes(",") && exact[0]?.kind === "street" && bare(exact[0].label) === bare(nameQuery.split(",")[0]) ? whole.filter((p) => p.kind !== "city" && p.kind !== "town" && km(p.at, exact[0].at) > 5) : [];
    // no town typed: the big city's street or square before a small thing called the same in a lesser place
    const cities = await bigCities();
    const small = whole[0]?.kind === "poi" && !nameQuery.includes(",") ? cityFor(whole[0].at, cities) : null;
    const bigger = (small ? streets.filter((s) => s.kind === "street" && bare(s.label) === bare(nameQuery)) : [])
      .map((s) => ({ s, ...cityFor(s.at, cities) }))
      .filter((s) => s.points > small!.points + 3000 || (small!.points > 0 && s.points >= small!.points && s.km + 3 < small!.km))
      .sort((a, b) => b.points - a.points || a.km - b.km)
      .slice(0, 1)
      .map((s) => s.s);
    const order = [...(building ? [building] : []), ...numbered, ...(hamlet ? [hamlet] : []), ...bigger, ...whole.filter((p) => !elsewhere.includes(p)), ...exact, ...elsewhere, ...strong, ...partial];
    // nothing matched well: a typo? ("Collage St", "King Stret", "Picadilly Circus")
    if (!order.length && fixTypos) {
      const fixed = await this.corrected(nameQuery);
      if (fixed) {
        const again = await this.search(fixed, around, false);
        for (const r of again) if (!results.some((x) => normalise(x.label) === normalise(r.label) && near(x.at, r.at))) results.push(r);
      }
    }
    for (const r of [...order, ...streets.slice(0, 3), ...weak]) {
      if (results.length >= 8) break;
      if (results.some((x) => normalise(x.label) === normalise(r.label) && near(x.at, r.at))) continue;
      results.push(r);
    }
    if (postcodeAfter) results.splice(Math.min(1, results.length), 0, postcodeAfter);
    return results.slice(0, 8);
  }

  /**
   * "Lugar Onao 19, Onao" (`Language.placeStart`): the hamlet named after the kind word, as the
   * address's rough position, when the gazetteer has a place of exactly that name (near the town
   * given, when one is). Null otherwise.
   */
  private async hamletAddress(text: string): Promise<PlaceResult | null> {
    const kinds = this.lang?.placeStart;
    if (!kinds) return null;
    const [first, ...after] = text.split(",").map((p) => p.trim());
    // (the town may follow the number without a comma: "lugar llueves 12 llueves")
    const m = /^(\S+)\s+(.+?)\s+(\d{1,4}[a-z]?)(?:\s+(\D.*))?$/i.exec(first ?? "");
    if (!m || !kinds.has(normalise(m[1]))) return null;
    const name = streetWords(m[2]);
    const town = streetWords([m?.[4] ?? "", ...after].join(" ")).filter((t) => !STOP.has(t) && !/^\d+$/.test(t));
    const found = (await this.scoredNames(m[2], undefined, false)).filter(
      (s) => PLACE_KINDS.has(s.result.kind) && s.result.kind !== "city" && startsWithWords(streetWords(s.result.label), name) && streetWords(s.result.label).filter((w) => !STOP.has(w)).length === name.filter((w) => !STOP.has(w)).length,
    );
    if (!found.length) return null;
    let pick = found[0].result;
    if (town.length && !startsWithWords(name, town) && !startsWithWords(town, name)) {
      const near = await this.placesNamed(town);
      const close = found.find((s) => near.some((p) => km(p.at, s.result.at) <= p.km) || town.every((t) => streetWords(s.result.detail).some((w) => w.startsWith(t))));
      // (a town nothing is called, "Insongu" for Isongu: only when the hamlet's name is unique)
      if (!close && found.length > 1) return null;
      pick = (close ?? found[0]).result;
    }
    return { label: `${m[1][0].toUpperCase()}${m[1].slice(1).toLowerCase()} ${pick.label} ${m[3]}`, detail: ["Address (approximate position)", pick.detail].filter(Boolean).join(", "), kind: "address", at: pick.at };
  }

  /** Gazetteer and named things together, best first. Comma parts after the first narrow it down. */
  private async scoredText(text: string, around?: LngLat): Promise<Scored[]> {
    const words = text.replace(/,/g, " ");
    const afterComma = streetWords(text.split(",").slice(1).join(" "));
    let [names, finds]: Scored[][] = await Promise.all([this.scoredNames(words, around, true, afterComma), this.scoredFind(text, around)]);
    // "Welsh Humanities Building, 1620 College St, Columbia": the whole may match nothing, the first part will
    if (!names.length && !finds.length && text.includes(",")) {
      const first = text.split(",")[0];
      [names, finds] = await Promise.all([this.scoredNames(first, around), this.scoredFind(first, around)]);
      // matched on part of what was typed: after a street in the town that was asked for
      const part = (s: Scored) => ({ ...s, partial: true });
      names = names.map(part);
      finds = finds.map(part);
    }
    return withCity([...names, ...finds]);
  }

  /** Best single match for free text (used for imported 2019 searches). Postcodes win. */
  async resolve(text: string): Promise<PlaceResult | null> {
    const pt = parsePlace(text);
    if (pt?.kind === "point") return { label: text, detail: "Coordinates", kind: "point", at: pt.at };
    const zip = this.zip ? ZIP_IN_TEXT.exec(text)?.[1] : undefined;
    if (zip) {
      const at = await this.zipCode(zip);
      if (at) return { label: text, detail: "ZIP code", kind: "postcode", at };
    }
    if (this.format) {
      const found = postcodeInText(text, this.format);
      const hit = found ? await this.patternPostcode(found.code) : null;
      if (hit) return { label: text, detail: hit.area ? (this.format.areaLabel ?? this.format.label) : this.format.label, kind: "postcode", at: hit.at };
    }
    const pc = this.ukCodes ? findPostcode(text) : null;
    if (pc) {
      const at = await this.postcode(pc.full);
      if (at) return { label: text, detail: "Postcode", kind: "postcode", at };
    }
    const parts = text.split(",").map((s) => s.trim()).filter(Boolean);
    for (const attempt of [text, ...parts]) {
      const r = await this.names(attempt, 1);
      if (r.length) return { ...r[0], label: text };
    }
    return null;
  }
}

/** The geocoder for a loaded region. */
export function geocoderFor(manifest: RegionManifest, base: string, fetchFn?: typeof fetch): Geocoder {
  return new Geocoder(base, fetchFn, {
    postcode: manifest.geocode.postcode,
    postcodeFormat: manifest.geocode.postcodeFormat,
    countryNames: manifest.geocode.countryNames,
    language: manifest.geocode.language,
    admin: manifest.geocode.admin,
    state: manifest.geocode.state,
    namesSplit: manifest.geocode.namesSplit,
    locale: manifest.locale,
    find: manifest.geocode.find,
    bbox: manifest.bbox,
    area: manifest.area,
    centre: manifest.defaultView?.center,
  });
}
