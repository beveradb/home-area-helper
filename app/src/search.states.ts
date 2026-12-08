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
  "us-az": [
    { q: "Phoenix", expect: { label: "Phoenix" }, near: [-112.07, 33.45], km: 8 },
    { q: "Tucson", expect: { label: "Tucson" }, near: [-110.97, 32.22], km: 8 },
    { q: "Flagstaff", expect: { label: "Flagstaff" }, near: [-111.65, 35.2], km: 8 },
    { q: "Arizona State University", expect: { label: "Arizona State University" }, any: true, near: [-111.934, 33.4242], km: 3 },
    { q: "85004", expect: { label: "85004", kind: "postcode" } },
    { q: "AZ 85004", expect: { label: "85004", kind: "postcode" } },
    { q: "Gallup, NM", expect: { label: "Gallup" }, near: [-108.74, 35.53], km: 8 },
  ],
  "us-fl": [
    { q: "Miami", expect: { label: "Miami" }, near: [-80.19, 25.76], km: 8 },
    { q: "Tampa", expect: { label: "Tampa" }, near: [-82.46, 27.95], km: 8 },
    { q: "Orlando", expect: { label: "Orlando" }, near: [-81.38, 28.54], km: 8 },
    { q: "Jacksonville", expect: { label: "Jacksonville" }, near: [-81.66, 30.33], km: 8 },
    { q: "University of Florida", expect: { label: "University of Florida" }, any: true, near: [-82.3549, 29.6436], km: 3 },
    { q: "33130", expect: { label: "33130", kind: "postcode" } },
    { q: "FL 33130", expect: { label: "33130", kind: "postcode" } },
    { q: "Valdosta, GA", expect: { label: "Valdosta" }, near: [-83.28, 30.83], km: 8 },
  ],
  "us-ga": [
    { q: "Atlanta", expect: { label: "Atlanta" }, near: [-84.39, 33.75], km: 8 },
    { q: "Savannah", expect: { label: "Savannah" }, near: [-81.1, 32.08], km: 8 },
    { q: "Augusta", expect: { label: "Augusta" }, near: [-81.97, 33.47], km: 8 },
    { q: "Georgia Institute of Technology", expect: { label: "Georgia Institute of Technology" }, any: true, near: [-84.3963, 33.7756], km: 3 },
    { q: "30303", expect: { label: "30303", kind: "postcode" } },
    { q: "GA 30303", expect: { label: "30303", kind: "postcode" } },
    { q: "Chattanooga, TN", expect: { label: "Chattanooga" }, near: [-85.31, 35.05], km: 8 },
  ],
  "us-il": [
    { q: "Chicago", expect: { label: "Chicago" }, near: [-87.63, 41.88], km: 8 },
    { q: "Springfield", expect: { label: "Springfield" }, near: [-89.65, 39.8], km: 8 },
    { q: "Peoria", expect: { label: "Peoria" }, near: [-89.59, 40.69], km: 8 },
    { q: "University of Chicago", expect: { label: "University of Chicago" }, any: true, near: [-87.5987, 41.7886], km: 3 },
    { q: "60601", expect: { label: "60601", kind: "postcode" } },
    { q: "IL 60601", expect: { label: "60601", kind: "postcode" } },
    { q: "St. Louis, MO", expect: { label: "St. Louis" }, near: [-90.2, 38.63], km: 8 },
  ],
  "us-ma": [
    { q: "Boston", expect: { label: "Boston" }, near: [-71.06, 42.36], km: 8 },
    { q: "Worcester", expect: { label: "Worcester" }, near: [-71.8, 42.26], km: 8 },
    { q: "Springfield", expect: { label: "Springfield" }, near: [-72.59, 42.1], km: 8 },
    { q: "Harvard University", expect: { label: "Harvard University" }, any: true, near: [-71.1167, 42.377], km: 3 },
    { q: "02108", expect: { label: "02108", kind: "postcode" } },
    { q: "MA 02108", expect: { label: "02108", kind: "postcode" } },
    { q: "Providence, RI", expect: { label: "Providence" }, near: [-71.41, 41.82], km: 8 },
  ],
  "us-mi": [
    { q: "Detroit", expect: { label: "Detroit" }, near: [-83.05, 42.33], km: 8 },
    { q: "Grand Rapids", expect: { label: "Grand Rapids" }, near: [-85.67, 42.96], km: 8 },
    { q: "Lansing", expect: { label: "Lansing" }, near: [-84.55, 42.73], km: 8 },
    { q: "University of Michigan", expect: { label: "University of Michigan" }, any: true, near: [-83.7382, 42.278], km: 3 },
    { q: "48226", expect: { label: "48226", kind: "postcode" } },
    { q: "MI 48226", expect: { label: "48226", kind: "postcode" } },
    { q: "Toledo, OH", expect: { label: "Toledo" }, near: [-83.56, 41.65], km: 8 },
  ],
  "us-nj": [
    { q: "Newark", expect: { label: "Newark" }, near: [-74.17, 40.74], km: 8 },
    { q: "Jersey City", expect: { label: "Jersey City" }, near: [-74.07, 40.72], km: 8 },
    { q: "Trenton", expect: { label: "Trenton" }, near: [-74.76, 40.22], km: 8 },
    { q: "Princeton University", expect: { label: "Princeton University" }, any: true, near: [-74.6551, 40.3431], km: 3 },
    { q: "07102", expect: { label: "07102", kind: "postcode" } },
    { q: "NJ 07102", expect: { label: "07102", kind: "postcode" } },
    { q: "Philadelphia, PA", expect: { label: "Philadelphia" }, near: [-75.16, 39.95], km: 8 },
  ],
  "us-oh": [
    { q: "Columbus", expect: { label: "Columbus" }, near: [-83.0, 39.96], km: 8 },
    { q: "Cleveland", expect: { label: "Cleveland" }, near: [-81.69, 41.5], km: 8 },
    { q: "Cincinnati", expect: { label: "Cincinnati" }, near: [-84.51, 39.1], km: 8 },
    { q: "The Ohio State University", expect: { label: "The Ohio State University" }, any: true, near: [-83.0305, 40.0067], km: 3 },
    { q: "43215", expect: { label: "43215", kind: "postcode" } },
    { q: "OH 43215", expect: { label: "43215", kind: "postcode" } },
    { q: "Covington, KY", expect: { label: "Covington" }, near: [-84.51, 39.08], km: 8 },
  ],
  "us-pa": [
    { q: "Philadelphia", expect: { label: "Philadelphia" }, near: [-75.16, 39.95], km: 8 },
    { q: "Pittsburgh", expect: { label: "Pittsburgh" }, near: [-80.0, 40.44], km: 8 },
    { q: "Harrisburg", expect: { label: "Harrisburg" }, near: [-76.88, 40.27], km: 8 },
    { q: "University of Pennsylvania", expect: { label: "University of Pennsylvania" }, any: true, near: [-75.1932, 39.9522], km: 3 },
    { q: "19103", expect: { label: "19103", kind: "postcode" } },
    { q: "PA 19103", expect: { label: "19103", kind: "postcode" } },
    { q: "Camden, NJ", expect: { label: "Camden" }, near: [-75.12, 39.93], km: 8 },
  ],
  "us-va": [
    { q: "Richmond", expect: { label: "Richmond" }, near: [-77.44, 37.54], km: 8 },
    { q: "Virginia Beach", expect: { label: "Virginia Beach" }, near: [-75.98, 36.85], km: 8 },
    { q: "Norfolk", expect: { label: "Norfolk" }, near: [-76.29, 36.85], km: 8 },
    { q: "University of Virginia", expect: { label: "University of Virginia" }, any: true, near: [-78.508, 38.0336], km: 3 },
    { q: "23219", expect: { label: "23219", kind: "postcode" } },
    { q: "VA 23219", expect: { label: "23219", kind: "postcode" } },
    { q: "Washington, DC", expect: { label: "Washington" }, near: [-77.04, 38.9], km: 8 },
  ],
  "us-vt": [
    { q: "Burlington", expect: { label: "Burlington" }, near: [-73.21, 44.48], km: 8 },
    { q: "Montpelier", expect: { label: "Montpelier" }, near: [-72.58, 44.26], km: 8 },
    { q: "Rutland", expect: { label: "Rutland" }, near: [-72.97, 43.61], km: 8 },
    { q: "University of Vermont", expect: { label: "University of Vermont" }, any: true, near: [-73.1965, 44.4779], km: 3 },
    { q: "05401", expect: { label: "05401", kind: "postcode" } },
    { q: "VT 05401", expect: { label: "05401", kind: "postcode" } },
    { q: "Plattsburgh, NY", expect: { label: "Plattsburgh" }, near: [-73.45, 44.7], km: 8 },
  ],
  "us-wa": [
    { q: "Seattle", expect: { label: "Seattle" }, near: [-122.33, 47.61], km: 8 },
    { q: "Spokane", expect: { label: "Spokane" }, near: [-117.43, 47.66], km: 8 },
    { q: "Tacoma", expect: { label: "Tacoma" }, near: [-122.44, 47.25], km: 8 },
    { q: "University of Washington", expect: { label: "University of Washington" }, any: true, near: [-122.3035, 47.6553], km: 3 },
    { q: "98101", expect: { label: "98101", kind: "postcode" } },
    { q: "WA 98101", expect: { label: "98101", kind: "postcode" } },
    { q: "Portland, OR", expect: { label: "Portland" }, near: [-122.68, 45.52], km: 8 },
  ],
};
