/**
 * Real searches for the states added on 2026-12-08, the same kinds for each: its cities, a
 * university, a ZIP code alone and after the state's letters, and a town over the state line
 * typed with its state. Run by `search.data.test.ts` against a build or the live data. Each was
 * checked against the state's build before it was published.
 */
export interface StateCase {
  q: string;
  expect: { label?: string; kind?: string };
  /** among the first five: a university's name is often on several sites (the University of Vermont's in Newport) */
  any?: boolean;
  near?: [number, number];
  km?: number;
}

export const STATE_CASES: Record<string, StateCase[]> = {
  "us-vt": [
    { q: "Burlington", expect: { label: "Burlington" }, near: [-73.21, 44.48], km: 8 },
    { q: "Montpelier", expect: { label: "Montpelier" }, near: [-72.58, 44.26], km: 8 },
    { q: "Rutland", expect: { label: "Rutland" }, near: [-72.97, 43.61], km: 8 },
    { q: "University of Vermont", expect: { label: "University of Vermont" }, any: true, near: [-73.1965, 44.4779], km: 3 },
    { q: "05401", expect: { label: "05401", kind: "postcode" } },
    { q: "VT 05401", expect: { label: "05401", kind: "postcode" } },
    { q: "Plattsburgh, NY", expect: { label: "Plattsburgh" }, near: [-73.45, 44.7], km: 8 },
  ],
};
