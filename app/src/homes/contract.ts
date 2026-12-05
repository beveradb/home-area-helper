/**
 * The requests the live app sends the listings service, for checking that the service takes them
 * (app/scripts/listings-contract.ts → POST /v1/check). Built with the app's own code, so a change on
 * either side that would make the live service refuse the live app shows up in the live checks.
 */

import { choicesFor, effective, entriesFor, type FilterValue, type More, sourceFor } from "./filters";
import { lookupBody } from "./controller";
import type { Channel, LookupRequest } from "./types";

/** One value of each kind, as the filter form would set it. */
function sample(kind: string, first: FilterValue | undefined): FilterValue {
  if (kind === "flag") return true;
  if (kind === "category") return "only";
  if (kind === "date") return "2027-01-15";
  if (kind === "text") return "porch";
  return first ?? 1;
}

export interface Checked {
  name: string;
  body: LookupRequest;
}

/**
 * For each channel: the request a first visit sends (defaults only), and one with every filter the
 * form offers set, around a point inside the region.
 */
export function contractRequests(m: { id: string; listings?: { url: string; channels: Channel[] }; portals?: string[] }, at: [number, number]): Checked[] {
  if (!m.listings) return [];
  const source = sourceFor(m);
  const d = 0.005;
  const square = [[[at[0] - d, at[1] - d], [at[0] + d, at[1] - d], [at[0] + d, at[1] + d], [at[0] - d, at[1] + d], [at[0] - d, at[1] - d]]];
  const out: Checked[] = [];
  for (const channel of m.listings.channels) {
    out.push({ name: `${m.id} ${channel}, defaults`, body: lookupBody(m.id, channel, square, { more: effective({}, source, channel) }) });
    const every: More = {};
    for (const e of entriesFor(source, channel)) {
      const first = choicesFor(e, channel)[0]?.[0];
      every[e.id] = sample(e.kind, typeof first === "number" ? first : first !== undefined ? String(first) : undefined);
    }
    out.push({ name: `${m.id} ${channel}, every filter`, body: lookupBody(m.id, channel, square, { minPrice: 1000, maxPrice: 900000, minBeds: 1, maxBeds: 4, more: effective(every, source, channel) }) });
  }
  return out;
}
