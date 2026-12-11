/**
 * Real searches against real data: what people actually type or paste, checked against a built
 * region (local `hah serve`) or the live data host. Skipped unless HAH_DATA_URL is set:
 *
 *   HAH_DATA_URL=http://localhost:8788 npx vitest run src/search.data.test.ts   # before publishing
 *   HAH_DATA_URL=https://data.homearea.info npx vitest run src/search.data.test.ts   # after
 *
 * Add a case whenever a real search fails: each one is a person's real query.
 */
import type { RegionManifest, RegionsIndex } from "@homearea/engine";
import { beforeAll, describe, expect, test, vi } from "vitest";
import { geocoderFor, type PlaceResult } from "./geocode";

import { STATE_CASES } from "./search.states";
const DATA = process.env.HAH_DATA_URL;

// Each case fetches several files from the data host. The default 5 s was enough until one slow
// fetch from a GitHub runner failed the live checks and paged Andrew for nothing (2026-12-04).
vi.setConfig({ testTimeout: 30_000 });

interface Case {
  q: string;
  /** what the first result (or, with `any`, one of the first five) must match */
  expect: Partial<PlaceResult> | ((r: PlaceResult) => boolean);
  any?: boolean;
  /** roughly where it should land: [lng, lat], within `km` */
  near?: [number, number];
  km?: number;
}

const CASES: Record<string, Case[]> = {
  "us-sc": [
    // a home address OSM has no house numbers for (Census ranges place it)
    { q: "612 joan st, columbia, sc 29203", expect: { label: "612 Joan Street", kind: "address" }, near: [-81.0441, 34.0446], km: 0.3 },
    { q: "612 Joan St", expect: { label: "612 Joan Street" }, any: true },
    // a building's name, and Google's whole pasted address for it
    { q: "welsh humanities", expect: { label: "John R. Welsh Humanities Building" } },
    { q: "John R. Welsh Humanities Building, 1620 College St, Columbia, SC 29208", expect: { label: "John R. Welsh Humanities Building" } },
    { q: "1620 College St", expect: { label: "1620 College Street", kind: "address" } },
    { q: "usc", expect: { label: "University of South Carolina" } },
    { q: "university of south carolina", expect: { label: "University of South Carolina" } },
    { q: "riverbanks zoo", expect: { label: "Riverbanks Zoo" } },
    { q: "columbia", expect: { label: "Columbia", kind: "city" } },
    { q: "charleston", expect: { label: "Charleston", kind: "city" } },
    { q: "29401", expect: { label: "29401", kind: "postcode" } },
    { q: "main st columbia", expect: (r) => /Main Street/.test(r.label) && /Columbia/.test(r.detail), any: true },
    { q: "mcdonalds columbia", expect: (r) => r.label === "McDonald's", any: true },
    { q: "33.9988, -81.0245", expect: { kind: "point" }, near: [-81.0245, 33.9988], km: 0.05 },
    {
      q: "https://www.google.com/maps/place/Riverbanks+Zoo/@34.0093,-81.0736,17z/data=!3m1!4b1!4m6!3m5!1s0x0:0x0!8m2!3d34.00934!4d-81.07364",
      expect: { kind: "point" },
      near: [-81.07364, 34.00934],
      km: 0.05,
    },
    // 2026-12-03 (search-quality handoff): the home state first, counties, kinds, typos, links
    { q: "Georgetown, SC", expect: { label: "Georgetown" }, near: [-79.29, 33.37], km: 5 },
    { q: "Richland County", expect: { label: "Richland County", kind: "county" } },
    { q: "Ft Mill", expect: { label: "Fort Mill" }, near: [-80.945, 35.007], km: 5 },
    { q: "Shaw AFB", expect: { label: "Shaw Air Force Base" } },
    { q: "CAE airport", expect: (r) => /Columbia Metropolitan Airport/.test(r.label) },
    { q: "Collage St Columbia", expect: { label: "College Street" }, near: [-81.022, 33.9997], km: 1 },
    { q: "SC 29201", expect: { label: "29201", kind: "postcode" } },
    { q: "https://www.zillow.com/homedetails/1100-Gervais-St-Columbia-SC-29201/12345678_zpid/", expect: { label: "1100 Gervais Street" }, near: [-81.0332, 34.0003], km: 0.3 },
    { q: "34.00037, 81.03272", expect: { kind: "point" }, near: [-81.03272, 34.00037], km: 0.05 },
  ],
  // 2026-12-04, North Carolina's first build. Addresses are organisations' own published
  // addresses, checked against the state's address register (AddressNC) for where they are
  "us-nc": [
    // the cities
    { q: "raleigh", expect: { label: "Raleigh", kind: "city" } },
    { q: "charlotte", expect: { label: "Charlotte", kind: "city" } },
    { q: "Greensboro, NC", expect: { label: "Greensboro" }, near: [-79.79, 36.07], km: 6 },
    { q: "Winston-Salem", expect: { label: "Winston-Salem" }, near: [-80.24, 36.1], km: 6 },
    { q: "asheville nc", expect: { label: "Asheville" }, near: [-82.55, 35.6], km: 6 },
    { q: "Wilmington, NC", expect: { label: "Wilmington" }, near: [-77.94, 34.23], km: 8 },
    // universities and hospitals, by the names people use
    { q: "Duke University", expect: { label: "Duke University" }, near: [-78.94, 36.0], km: 3 },
    // (a campus is a wide thing: its point is the middle of its grounds)
    { q: "NC State University", expect: { label: "North Carolina State University", kind: "university" }, near: [-78.68, 35.785], km: 6 },
    { q: "NC State", expect: { label: "North Carolina State University" } },
    { q: "UNC Chapel Hill", expect: { label: "University of North Carolina at Chapel Hill", kind: "university" }, near: [-79.05, 35.905], km: 6 },
    { q: "Duke University Hospital", expect: (r) => /Duke University Hospital/.test(r.label), near: [-78.937, 36.007], km: 1 },
    { q: "WakeMed Raleigh Campus", expect: (r) => /WakeMed.*Raleigh Campus/.test(r.label) && r.kind === "hospital", near: [-78.587, 35.784], km: 1.5 },
    // (typed loosely, the hospital's clinics at the same address come first: one of the first five is there)
    { q: "WakeMed Raleigh", expect: (r) => /wakemed/i.test(r.label), any: true, near: [-78.587, 35.784], km: 1.5 },
    { q: "Carolinas Medical Center", expect: { label: "Carolinas Medical Center", kind: "hospital" }, near: [-80.839, 35.204], km: 1 },
    { q: "Mission Hospital Asheville", expect: (r) => /Mission Hospital/.test(r.label), near: [-82.549, 35.576], km: 1.5 },
    // an Outer Banks town, a mountain town
    { q: "Nags Head", expect: { label: "Nags Head" }, near: [-75.62, 35.95], km: 10 },
    { q: "Ocracoke, NC", expect: { label: "Ocracoke" }, near: [-75.98, 35.11], km: 5 },
    { q: "Boone, NC", expect: { label: "Boone" }, near: [-81.67, 36.21], km: 5 },
    { q: "Blowing Rock", expect: { label: "Blowing Rock" }, near: [-81.68, 36.13], km: 5 },
    // a Charlotte suburb: Matthews Town Hall
    { q: "232 Matthews Station St, Matthews, NC 28105", expect: { label: "232 Matthews Station Street", kind: "address" }, near: [-80.7184, 35.1159], km: 0.3 },
    // the Research Triangle: Cary Town Hall, SAS, and RTI in Research Triangle Park (a postal name, not a town)
    { q: "316 N Academy St, Cary, NC 27513", expect: { label: "316 North Academy Street", kind: "address" }, near: [-78.7802, 35.7892], km: 0.3 },
    { q: "100 SAS Campus Dr, Cary, NC 27513", expect: { label: "100 SAS Campus Drive", kind: "address" }, near: [-78.766, 35.8288], km: 0.5 },
    // (the Census's estimate in the park's own ZIP comes first, a kilometre along the road; the mapped door is next)
    { q: "3040 E Cornwallis Rd, Research Triangle Park, NC 27709", expect: (r) => /^3040 (East )?Cornwallis R/.test(r.label), near: [-78.8629, 35.9061], km: 1.2 },
    { q: "3040 E Cornwallis Rd, Research Triangle Park, NC 27709", expect: { label: "3040 East Cornwallis Road", kind: "address" }, any: true, near: [-78.8629, 35.9061], km: 0.1 },
    { q: "Research Triangle Park", expect: { label: "Research Triangle Park" }, near: [-78.87, 35.89], km: 5 },
    // a rural route: Mount Mitchell State Park's office, on a state highway, as Google and the park write it
    // (OpenStreetMap, the register and the Census each spell the road their own way, and each has a 2388:
    // the register's and the Census's agree; OpenStreetMap's "NC-128" is the park office, 800 m up the road)
    { q: "2388 NC-128, Burnsville, NC 28714", expect: (r) => /^2388 /.test(r.label) && r.kind === "address", near: [-82.2773, 35.7456], km: 1 },
    { q: "2388 NC Hwy 128 Burnsville", expect: { label: "2388 North Carolina Highway 128", kind: "address" }, near: [-82.2773, 35.7456], km: 0.1 },
    { q: "2388 N.C. 128, Burnsville", expect: (r) => /^2388 /.test(r.label), any: true, near: [-82.2773, 35.7456], km: 1 },
    // a hospital's own ZIP (27710 has no area, so it isn't in the ZIP table): the address still lands
    { q: "2301 Erwin Rd, Durham, NC 27710", expect: { label: "2301 Erwin Road", kind: "address" }, near: [-78.9362, 36.0073], km: 0.3 },
    // a street the register spells out and OpenStreetMap numbers ("9th Street"): either way finds the door
    { q: "715 ninth st durham", expect: { label: "715 Ninth Street", kind: "address" }, near: [-78.9229, 36.0082], km: 0.1 },
    { q: "715 9th St, Durham, NC 27705", expect: { label: "715 Ninth Street", kind: "address" }, near: [-78.9229, 36.0082], km: 0.1 },
    { q: "27601", expect: { label: "27601", kind: "postcode" } },
    { q: "NC 28801", expect: { label: "28801", kind: "postcode" } },
    { q: "Wake County", expect: { label: "Wake County", kind: "county" } },
    { q: "RDU airport", expect: (r) => /Raleigh-Durham International Airport/.test(r.label) },
    { q: "Biltmore Estate", expect: (r) => /Biltmore/.test(r.label), near: [-82.55, 35.54], km: 5 },
    // over the state line, inside the 30-mile margin, with the neighbour's state typed
    { q: "Rock Hill, SC", expect: { label: "Rock Hill", kind: "city" }, near: [-81.03, 34.93], km: 6 },
    { q: "Greenville, SC", expect: { label: "Greenville" }, near: [-82.4, 34.85], km: 8 },
    { q: "Johnson City, TN", expect: { label: "Johnson City" }, near: [-82.35, 36.31], km: 8 },
    { q: "Danville, VA", expect: { label: "Danville" }, near: [-79.4, 36.59], km: 8 },
    // and the home state typed: the place in North Carolina, not a bigger one of that name over the line
    { q: "Greenville, NC", expect: { label: "Greenville" }, near: [-77.37, 35.61], km: 8 },
    { q: "Conway, NC", expect: { label: "Conway" }, near: [-77.229, 36.437], km: 3 },
    // a longitude's minus sign forgotten
    { q: "35.7796, 78.6382", expect: { kind: "point" }, near: [-78.6382, 35.7796], km: 0.05 },
  ],
  // 2026-12-04, Texas's first build. Addresses are city halls' and landmarks' own, checked
  // against the state's address points (StratMap, TxGIO)
  "us-tx": [
    // the cities
    { q: "houston", expect: { label: "Houston", kind: "city" } },
    { q: "dallas", expect: { label: "Dallas", kind: "city" } },
    { q: "austin", expect: { label: "Austin", kind: "city" } },
    { q: "San Antonio", expect: { label: "San Antonio", kind: "city" } },
    { q: "El Paso, TX", expect: { label: "El Paso" }, near: [-106.49, 31.76], km: 6 },
    { q: "Fort Worth", expect: { label: "Fort Worth" }, near: [-97.33, 32.75], km: 6 },
    { q: "Lubbock", expect: { label: "Lubbock" }, near: [-101.85, 33.58], km: 6 },
    // (no address points for Corpus Christi: the place itself still comes first)
    { q: "Corpus Christi", expect: { label: "Corpus Christi" }, near: [-97.4, 27.8], km: 6 },
    { q: "Galveston", expect: { label: "Galveston" }, near: [-94.79, 29.3], km: 6 },
    { q: "South Padre Island", expect: { label: "South Padre Island" }, near: [-97.17, 26.1], km: 6 },
    { q: "Marfa", expect: { label: "Marfa" }, near: [-104.02, 30.31], km: 5 },
    { q: "Harris County", expect: { label: "Harris County", kind: "county" } },
    // universities, by the names people use; a campus is the middle of its main grounds, not of
    // an outlying tract (UT's first ring is 4 km west)
    { q: "UT Austin", expect: { label: "University of Texas at Austin", kind: "university" }, near: [-97.735, 30.285], km: 2 },
    { q: "Texas A&M University", expect: { label: "Texas A&M University" }, near: [-96.34, 30.61], km: 6 },
    { q: "Rice University", expect: { label: "Rice University" }, near: [-95.4, 29.717], km: 2 },
    { q: "Baylor University", expect: { label: "Baylor University" }, near: [-97.115, 31.548], km: 3 },
    { q: "Houston Methodist Hospital", expect: { label: "Houston Methodist Hospital", kind: "hospital" }, near: [-95.399, 29.71], km: 1 },
    { q: "DFW airport", expect: (r) => /Dallas\/Fort Worth International Airport/.test(r.label), near: [-97.04, 32.9], km: 5 },
    { q: "IAH", expect: (r) => /George Bush Intercontinental/.test(r.label), near: [-95.34, 29.98], km: 5 },
    // city halls and a landmark, as their websites give them
    { q: "1500 Marilla St, Dallas, TX 75201", expect: { label: "1500 Marilla Street", kind: "address" }, near: [-96.7968, 32.7763], km: 0.3 },
    { q: "901 Bagby St, Houston, TX 77002", expect: { label: "901 Bagby Street", kind: "address" }, near: [-95.3694, 29.7602], km: 0.3 },
    { q: "300 Alamo Plaza, San Antonio, TX 78205", expect: { label: "300 Alamo Plaza", kind: "address" }, near: [-98.4861, 29.4257], km: 0.3 },
    { q: "1100 Congress Ave, Austin, TX 78701", expect: { label: "1100 Congress Avenue" }, near: [-97.7404, 30.2747], km: 0.4 },
    { q: "Alamo Mission", expect: { label: "Alamo Mission" }, near: [-98.4861, 29.4257], km: 0.5 },
    { q: "78701", expect: { label: "78701", kind: "postcode" } },
    { q: "TX 77002", expect: { label: "77002", kind: "postcode" } },
    // a neighbour state typed: places over the line know their state
    { q: "Shreveport, LA", expect: { label: "Shreveport" }, near: [-93.75, 32.51], km: 6 },
  ],
  "us-ca": [
    // the cities
    { q: "los angeles", expect: { label: "Los Angeles", kind: "city" } },
    { q: "San Francisco", expect: { label: "San Francisco" }, near: [-122.42, 37.78], km: 5 },
    { q: "San Diego", expect: { label: "San Diego" }, near: [-117.16, 32.72], km: 6 },
    { q: "San Jose", expect: { label: "San Jose" }, near: [-121.89, 37.34], km: 6 },
    { q: "Sacramento", expect: { label: "Sacramento" }, near: [-121.49, 38.58], km: 5 },
    { q: "Fresno", expect: { label: "Fresno" }, near: [-119.79, 36.74], km: 5 },
    { q: "Oakland", expect: { label: "Oakland" }, near: [-122.27, 37.8], km: 5 },
    { q: "Pasadena", expect: { label: "Pasadena" }, near: [-118.14, 34.15], km: 4 },
    { q: "Santa Monica", expect: { label: "Santa Monica" }, near: [-118.49, 34.02], km: 4 },
    { q: "Lake Tahoe", expect: (r) => /Tahoe/.test(r.label), near: [-120.04, 39.09], km: 30 },
    { q: "Orange County", expect: { label: "Orange County", kind: "county" } },
    // universities, airports and landmarks
    { q: "UCLA", expect: (r) => /University of California, Los Angeles|UCLA/.test(r.label), near: [-118.445, 34.069], km: 2 },
    { q: "Stanford University", expect: { label: "Stanford University" }, near: [-122.17, 37.43], km: 3 },
    { q: "UC Berkeley", expect: (r) => /Berkeley/.test(r.label), near: [-122.259, 37.872], km: 2 },
    { q: "LAX", expect: (r) => /Los Angeles International Airport/.test(r.label), near: [-118.41, 33.94], km: 4 },
    { q: "SFO", expect: (r) => /San Francisco International Airport/.test(r.label), near: [-122.38, 37.62], km: 4 },
    { q: "Golden Gate Bridge", expect: { label: "Golden Gate Bridge" }, near: [-122.478, 37.819], km: 2 },
    // city halls, as their websites give them
    { q: "200 N Spring St, Los Angeles, CA 90012", expect: { label: "200 North Spring Street", kind: "address" }, near: [-118.2427, 34.0537], km: 0.3 },
    { q: "1 Dr Carlton B Goodlett Pl, San Francisco, CA 94102", expect: (r) => r.kind === "address" || r.kind === "street", near: [-122.4193, 37.7793], km: 0.4 },
    { q: "915 I St, Sacramento, CA 95814", expect: { label: "915 I Street", kind: "address" }, near: [-121.4936, 38.5822], km: 0.3 },
    { q: "90012", expect: { label: "90012", kind: "postcode" } },
    { q: "CA 94103", expect: { label: "94103", kind: "postcode" } },
    // a neighbour state typed
    { q: "Reno, NV", expect: { label: "Reno" }, near: [-119.81, 39.53], km: 6 },
  ],
  "us-ny": [
    // the cities, and New York City's boroughs
    { q: "new york", expect: { label: "New York", kind: "city" } },
    { q: "buffalo", expect: { label: "Buffalo", kind: "city" } },
    { q: "rochester", expect: { label: "Rochester", kind: "city" } },
    { q: "Syracuse", expect: { label: "Syracuse" }, near: [-76.15, 43.05], km: 4 },
    { q: "Albany", expect: { label: "Albany" }, near: [-73.75, 42.65], km: 4 },
    { q: "Ithaca", expect: { label: "Ithaca" }, near: [-76.5, 42.44], km: 4 },
    { q: "Saratoga Springs", expect: { label: "Saratoga Springs" }, near: [-73.79, 43.08], km: 4 },
    { q: "Lake Placid", expect: { label: "Lake Placid" }, near: [-73.98, 44.28], km: 4 },
    { q: "Brooklyn", expect: { label: "Brooklyn" }, near: [-73.95, 40.65], km: 6 },
    { q: "Manhattan", expect: { label: "Manhattan" }, near: [-73.97, 40.78], km: 8 },
    { q: "Westchester County", expect: { label: "Westchester County", kind: "county" } },
    // universities, airports and landmarks
    { q: "Columbia University", expect: { label: "Columbia University", kind: "university" }, near: [-73.962, 40.808], km: 1.5 },
    { q: "Cornell University", expect: { label: "Cornell University" }, near: [-76.474, 42.452], km: 2 },
    { q: "University at Buffalo", expect: { label: "University at Buffalo" }, near: [-78.787, 43.004], km: 3 },
    { q: "JFK", expect: (r) => /John F\. Kennedy International Airport/.test(r.label), near: [-73.78, 40.64], km: 4 },
    { q: "LaGuardia", expect: (r) => /LaGuardia Airport/.test(r.label), near: [-73.87, 40.777], km: 3 },
    // "Building" is a kind word and "State" is in the state's own name: the Empire Building on
    // Broadway came first until a name had to hold every word typed with it (2026-12-05)
    { q: "Empire State Building", expect: { label: "Empire State Building" }, near: [-73.986, 40.748], km: 0.3 },
    { q: "Central Park", expect: (r) => r.label === "Central Park" && !/Guttenberg/.test(r.detail), near: [-73.965, 40.783], km: 2 },
    // city halls and a landmark, as their websites give them; "…, New York, NY" is the city
    { q: "350 5th Ave, New York, NY 10118", expect: { label: "350 5th Avenue", kind: "address" }, near: [-73.9857, 40.7484], km: 0.3 },
    { q: "65 Niagara Square, Buffalo, NY 14202", expect: { label: "65 Niagara Square", kind: "address" }, near: [-78.8794, 42.8864], km: 0.3 },
    { q: "30 Church St, Rochester, NY 14614", expect: { label: "30 Church Street", kind: "address" }, near: [-77.6151, 43.1571], km: 0.3 },
    { q: "233 Broadway, New York, NY 10279", expect: { label: "233 Broadway", kind: "address" }, near: [-74.0079, 40.7125], km: 0.3 },
    // Queens's hyphenated numbers, as written ("31-00"), from the register's "31-" and 0
    { q: "31-00 47th Ave, Long Island City, NY 11101", expect: { label: "31-00 47th Avenue", kind: "address" }, near: [-73.9354, 40.7428], km: 0.3 },
    { q: "10001", expect: { label: "10001", kind: "postcode" } },
    { q: "NY 14604", expect: { label: "14604", kind: "postcode" } },
    // New York City's commute shed over the line
    { q: "Hoboken, NJ", expect: { label: "Hoboken" }, near: [-74.03, 40.744], km: 3 },
    { q: "Stamford, CT", expect: { label: "Stamford" }, near: [-73.54, 41.05], km: 4 },
  ],
  gb: [
    { q: "PE1 1QL", expect: { kind: "postcode" } },
    { q: "edinburgh waverley", expect: { label: "Edinburgh Waverley" } },
    { q: "10 downing street", expect: (r) => /Downing Street/.test(r.label), any: true, near: [-0.1276, 51.5034], km: 1 },
    { q: "british museum", expect: { label: "British Museum" }, any: true },
    { q: "leeds", expect: { label: "Leeds", kind: "city" } },
    { q: "51.5007, -0.1246", expect: { kind: "point" }, near: [-0.1246, 51.5007], km: 0.05 },
    // 2026-12-03 (search-quality handoff)
    { q: "Wick, South Gloucestershire", expect: { label: "Wick" }, near: [-2.43, 51.45], km: 3 },
    { q: "TQ 30270 79641", expect: { kind: "point" }, near: [-0.1246, 51.5007], km: 0.05 },
    { q: "W1", expect: { label: "W1", kind: "postcode" }, near: [-0.14, 51.515], km: 2 },
    { q: "Caerdydd", expect: { label: "Cardiff" } },
    { q: "Picadilly Circus", expect: (r) => /Piccadilly Circus/.test(r.label), near: [-0.134, 51.51], km: 1 },
    { q: "Grantchester nr Cambridge", expect: { label: "Grantchester" } },
    // 2026-12-04: a street spelled out ("Second", which typing turns into "2nd") was never looked up
    { q: "Second Avenue, Hove", expect: { label: "Second Avenue" }, near: [-0.1668, 50.8259], km: 0.5 },
  ],
  se: [
    { q: "Stockholm", expect: { label: "Stockholm", kind: "city" }, near: [18.07, 59.325], km: 5 },
    { q: "Göteborg", expect: { label: "Göteborg" }, near: [11.967, 57.707], km: 5 },
    { q: "Gothenburg", expect: { label: "Göteborg" }, near: [11.967, 57.707], km: 5 },
    { q: "Malmo", expect: { label: "Malmö" }, near: [13.0, 55.605], km: 5 },
    { q: "111 51", expect: { label: "111 51", kind: "postcode" }, near: [18.065, 59.333], km: 2 },
    { q: "Sveavägen 44, 111 34 Stockholm", expect: { label: "Sveavägen 44", kind: "address" }, near: [18.0627, 59.3368], km: 0.3 },
    { q: "KTH", expect: (r) => /Tekniska/.test(r.label), near: [18.07, 59.35], km: 2 },
    { q: "Stockholms centralstation", expect: (r) => /centralstation/.test(r.label), near: [18.058, 59.33], km: 1 },
  ],
  // countries added 2026-12-08: cities, a university, a postcode, a street, a suburb
  au: [
    // the city's point, not the middle of Greater Sydney's outline 40 km west (2026-12-08)
    { q: "Sydney", expect: { label: "Sydney", kind: "city" }, near: [151.208, -33.87], km: 5 },
    { q: "Melbourne VIC", expect: { label: "Melbourne" }, near: [144.963, -37.814], km: 5 },
    { q: "Perth, Australia", expect: { label: "Perth" }, near: [115.86, -31.956], km: 5 },
    { q: "Brisbane", expect: { label: "Brisbane" }, near: [153.023, -27.469], km: 5 },
    { q: "2000", expect: { label: "2000", kind: "postcode" }, near: [151.206, -33.868], km: 2 },
    // suburb, state, postcode: the state and the code are dropped, the suburb is the town
    { q: "12 King Street, Newtown NSW 2042", expect: { label: "12 King Street", kind: "address" }, near: [151.1874, -33.8925], km: 0.3 },
    { q: "University of Sydney", expect: (r) => /University of Sydney/.test(r.label), near: [151.188, -33.889], km: 1.5 },
    { q: "Sydney Opera House", expect: { label: "Sydney Opera House" }, near: [151.215, -33.857], km: 0.5 },
    { q: "Flinders Street Station", expect: (r) => /Flinders Street/.test(r.label), near: [144.9665, -37.8184], km: 0.5 },
  ],
  be: [
    { q: "Gent", expect: { label: "Gent", kind: "city" }, near: [3.725, 51.054], km: 4 },
    // the English name of a Flemish city
    { q: "Ghent", expect: { label: "Gent" }, near: [3.725, 51.054], km: 4 },
    { q: "Liège", expect: { label: "Liège" }, near: [5.57, 50.645], km: 4 },
    { q: "Antwerpen", expect: { label: "Antwerpen" }, near: [4.4, 51.22], km: 5 },
    { q: "9000", expect: { label: "9000", kind: "postcode" }, near: [3.72, 51.05], km: 4 },
    // Dutch: one word, the number after; the postcode before the town
    { q: "Bondgenotenlaan 20, 3000 Leuven", expect: { label: "Bondgenotenlaan 20", kind: "address" }, near: [4.7047, 50.8794], km: 0.3 },
    // Brussels in French and in Dutch: the same door
    { q: "Rue de la Loi 16, Bruxelles", expect: { label: "Rue de la Loi 16", kind: "address" }, near: [4.3665, 50.8462], km: 0.3 },
    { q: "Wetstraat 16, Brussel", expect: { label: "Wetstraat 16", kind: "address" }, near: [4.3665, 50.8462], km: 0.3 },
    { q: "Atomium", expect: { label: "Atomium" }, near: [4.3415, 50.895], km: 1 },
  ],
  no: [
    { q: "Oslo", expect: { label: "Oslo", kind: "city" }, near: [10.74, 59.913], km: 5 },
    { q: "Trondheim, Norge", expect: { label: "Trondheim" }, near: [10.395, 63.43], km: 5 },
    // typed without the Norwegian keyboard
    { q: "Tromso", expect: { label: "Tromsø" }, near: [18.956, 69.652], km: 4 },
    { q: "Tromsø", expect: { label: "Tromsø" }, near: [18.956, 69.652], km: 4 },
    { q: "9008", expect: { label: "9008", kind: "postcode" }, near: [18.957, 69.651], km: 2 },
    // the number after the street, the postcode before the town
    { q: "Karl Johans gate 1, Oslo", expect: { label: "Karl Johans gate 1", kind: "address" }, near: [10.7494, 59.9114], km: 0.3 },
    { q: "Storgata 5, 0184 Oslo", expect: { label: "Storgata 5", kind: "address" }, near: [10.7485, 59.9132], km: 0.3 },
    { q: "Universitetet i Oslo", expect: (r) => /Universitetet i Oslo/.test(r.label), near: [10.719, 59.942], km: 2 },
    { q: "Frognerparken", expect: { label: "Frognerparken" }, near: [10.702, 59.927], km: 1 },
  ],
  fi: [
    { q: "Helsinki", expect: { label: "Helsinki", kind: "city" }, near: [24.94, 60.167], km: 5 },
    { q: "Tampere", expect: { label: "Tampere" }, near: [23.76, 61.498], km: 5 },
    { q: "Turku", expect: { label: "Turku" }, near: [22.267, 60.452], km: 5 },
    { q: "00100", expect: { label: "00100", kind: "postcode" }, near: [24.93, 60.172], km: 2 },
    { q: "Mannerheimintie 5, 00100 Helsinki", expect: { label: "Mannerheimintie 5", kind: "address" }, near: [24.9397, 60.1695], km: 0.3 },
    { q: "Aalto University", expect: (r) => /Aalto/.test(r.label), near: [24.826, 60.185], km: 1.5 },
    { q: "Ateneum", expect: { label: "Ateneum" }, near: [24.944, 60.17], km: 0.5 },
  ],
  de: [
    { q: "Berlin", expect: { label: "Berlin", kind: "city" }, near: [13.405, 52.52], km: 6 },
    { q: "München", expect: { label: "München" }, near: [11.575, 48.137], km: 5 },
    { q: "Hamburg", expect: { label: "Hamburg" }, near: [10.0, 53.55], km: 6 },
    // umlauts written out, as on a keyboard without them
    { q: "Koeln", expect: { label: "Köln" }, near: [6.958, 50.938], km: 6 },
    { q: "10115", expect: { label: "10115", kind: "postcode" }, near: [13.385, 52.532], km: 3 },
    { q: "Kurfürstendamm 21, Berlin", expect: { kind: "address" }, near: [13.3325, 52.5034], km: 0.5 },
    { q: "Hauptstr. 120, 69117 Heidelberg", expect: { kind: "address" }, near: [8.7, 49.411], km: 1 },
  ],
  at: [
    { q: "Wien", expect: { label: "Wien", kind: "city" }, near: [16.3725, 48.2083], km: 5 },
    { q: "Vienna", expect: { label: "Wien" }, near: [16.3725, 48.2083], km: 5 },
    { q: "Graz", expect: { label: "Graz" }, near: [15.4395, 47.0707], km: 5 },
    { q: "Hallstatt", expect: { label: "Hallstatt" }, near: [13.6493, 47.5622], km: 3 },
    // two St. Johanns, told apart by what follows
    { q: "St. Johann in Tirol", expect: (r) => /Johann in Tirol/.test(r.label), near: [12.4237, 47.5236], km: 4 },
    { q: "St. Johann im Pongau", expect: (r) => /Johann im Pongau/.test(r.label), near: [13.2, 47.35], km: 5 },
    { q: "5020", expect: { label: "5020", kind: "postcode" }, near: [13.04, 47.8], km: 3 },
    { q: "1070 Wien", expect: (r) => r.kind === "postcode", any: true, near: [16.35, 48.2], km: 2 },
    // addresses the Austrian way: the number after the street, a flat's parts after it left out
    { q: "Stephansplatz 1, 1010 Wien", expect: { kind: "address" }, near: [16.3726, 48.2087], km: 0.3 },
    { q: "Innrain 52, 6020 Innsbruck", expect: { kind: "address" }, near: [11.3849, 47.2627], km: 0.3 },
    { q: "Neubaugasse 12/3/14, 1070 Wien", expect: { kind: "address" }, near: [16.3496, 48.1993], km: 0.3 },
    { q: "Mariahilfer Str. 45, Wien", expect: { kind: "address" }, near: [16.3552, 48.2], km: 0.3 },
    { q: "Hauptplatz 1, 8010 Graz", expect: { kind: "address" }, near: [15.4382, 47.0705], km: 0.3 },
  ],
  it: [
    { q: "Roma", expect: { label: "Roma", kind: "city" }, near: [12.4964, 41.9028], km: 6 },
    { q: "Rome", expect: { label: "Roma" }, near: [12.4964, 41.9028], km: 6 },
    { q: "Milano", expect: { label: "Milano" }, near: [9.19, 45.4642], km: 5 },
    { q: "Napoli", expect: { label: "Napoli" }, near: [14.2681, 40.8518], km: 5 },
    { q: "Orvieto", expect: { label: "Orvieto" }, near: [12.11, 42.718], km: 3 },
    // a name starting with an article
    { q: "La Spezia", expect: (r) => /Spezia/.test(r.label), near: [9.824, 44.102], km: 4 },
    // 00118 is on the south-east edge of Rome (Morena), not at the centre where GeoNames puts it
    { q: "00118", expect: { label: "00118", kind: "postcode" }, near: [12.617, 41.811], km: 2 },
    { q: "20121 Milano", expect: (r) => r.kind === "postcode", any: true, near: [9.19, 45.472], km: 2 },
    // addresses the Italian way: the number after the street, often after a comma, the province's letters at the end
    { q: "Via del Corso 12, Roma", expect: { kind: "address" }, near: [12.4766, 41.9075], km: 0.4 },
    { q: "Via Zamboni, 33, 40126 Bologna BO", expect: { kind: "address" }, near: [11.352, 44.497], km: 0.3 },
    { q: "Corso Buenos Aires 33, Milano (MI)", expect: { kind: "address" }, near: [9.2108, 45.4808], km: 0.3 },
    { q: "P.zza del Duomo 1, Milano", expect: (r) => /Duomo/.test(r.label), near: [9.1909, 45.4641], km: 0.4 },
    { q: "Università di Bologna", expect: (r) => /Bologna/.test(r.label), any: true, near: [11.35, 44.496], km: 3 },
  ],
  ch: [
    { q: "Zürich", expect: { label: "Zürich", kind: "city" }, near: [8.5417, 47.3769], km: 5 },
    { q: "Zurich", expect: { label: "Zürich" }, near: [8.5417, 47.3769], km: 5 },
    // its other languages' names
    { q: "Genf", expect: { label: "Genève" }, near: [6.1432, 46.2044], km: 5 },
    { q: "Geneva", expect: { label: "Genève" }, near: [6.1432, 46.2044], km: 5 },
    { q: "Lugano", expect: { label: "Lugano" }, near: [8.9511, 46.0037], km: 5 },
    // the canton's two letters tell two towns apart (OpenStreetMap names them so)
    { q: "Buchs SG", expect: (r) => /^Buchs/.test(r.label), near: [9.47, 47.17], km: 4 },
    { q: "Buchs AG", expect: (r) => /^Buchs/.test(r.label), near: [8.08, 47.39], km: 4 },
    { q: "3011", expect: { label: "3011", kind: "postcode" }, near: [7.447, 46.948], km: 2 },
    // an office called "ETH Zürich" in Glattbrugg comes first (2026-12-09); the main campus is in the five
    { q: "ETH Zürich", expect: (r) => /ETH/.test(r.label) && r.kind !== "address", any: true, near: [8.5481, 47.3764], km: 1.5 },
    // an address in each language, the number after the street
    { q: "Bahnhofstrasse 12, 8001 Zürich", expect: { kind: "address" }, near: [8.5393, 47.3721], km: 0.5 },
    { q: "Rue du Rhône 8, 1204 Genève", expect: { kind: "address" }, near: [6.1466, 46.2037], km: 0.5 },
    { q: "Via Nassa 5, 6900 Lugano", expect: { kind: "address" }, near: [8.9511, 46.0036], km: 0.5 },
  ],
  pl: [
    { q: "Warszawa", expect: { label: "Warszawa", kind: "city" }, near: [21.0122, 52.2297], km: 5 },
    { q: "Warsaw", expect: { label: "Warszawa" }, near: [21.0122, 52.2297], km: 5 },
    { q: "Krakow", expect: { label: "Kraków" }, near: [19.9383, 50.0614], km: 5 },
    { q: "Lodz", expect: { label: "Łódź" }, near: [19.4559, 51.7592], km: 5 },
    { q: "Zakopane", expect: { label: "Zakopane" }, near: [19.9496, 49.2992], km: 4 },
    { q: "Kazimierz Dolny", expect: { label: "Kazimierz Dolny" }, near: [21.9466, 51.3222], km: 3 },
    { q: "00-545", expect: { label: "00-545", kind: "postcode" }, near: [21.015, 52.225], km: 3 },
    { q: "31-008 Kraków", expect: (r) => r.kind === "postcode", any: true, near: [19.94, 50.06], km: 2 },
    // addresses the Polish way: the kind of street first and short, a flat after a slash or "m."
    { q: "ul. Marszałkowska 10/12, 00-590 Warszawa", expect: { kind: "address" }, near: [21.0207, 52.2157], km: 0.3 },
    { q: "Floriańska 1, Kraków", expect: { kind: "address" }, near: [19.9393, 50.0624], km: 0.3 },
    { q: "ul. Piotrkowska 100 m. 5, Łódź", expect: { kind: "address" }, near: [19.4573, 51.7646], km: 0.4 },
    { q: "al. Jerozolimskie 44, Warszawa", expect: { kind: "address" }, near: [21.0129, 52.2306], km: 0.4 },
    { q: "Rynek Główny 1, Kraków", expect: { kind: "address" }, near: [19.9373, 50.0617], km: 0.3 },
  ],
  ee: [
    { q: "Tallinn", expect: { label: "Tallinn", kind: "city" }, near: [24.745, 59.437], km: 5 },
    { q: "Tartu", expect: { label: "Tartu", kind: "city" }, near: [26.729, 58.378], km: 5 },
    { q: "Otepää", expect: { label: "Otepää" }, near: [26.497, 58.058], km: 3 },
    { q: "Kuressaare", expect: { label: "Kuressaare" }, near: [22.485, 58.252], km: 3 },
    { q: "Parnu", expect: { label: "Pärnu" }, near: [24.5, 58.385], km: 5 },
    { q: "10111", expect: { label: "10111", kind: "postcode" }, near: [24.74, 59.437], km: 1.5 },
    // addresses as Estonians write them: "tn" and "mnt", the number after, the postcode before the town
    { q: "Vabaduse väljak 7, 15199 Tallinn", expect: { kind: "address" }, near: [24.7445, 59.4334], km: 0.5 },
    { q: "Narva mnt 5, Tallinn", expect: { kind: "address" }, near: [24.7597, 59.4369], km: 0.5 },
    { q: "Ülikooli tn 18, 50090 Tartu", expect: { kind: "address" }, near: [26.7199, 58.3812], km: 0.5 },
    { q: "Raekoja plats 1, Tartu", expect: { kind: "address" }, near: [26.7225, 58.3803], km: 0.5 },
  ],
  es: [
    { q: "Madrid", expect: { label: "Madrid", kind: "city" }, near: [-3.7038, 40.4168], km: 6 },
    { q: "Barcelona", expect: { label: "Barcelona", kind: "city" }, near: [2.1734, 41.3851], km: 6 },
    { q: "28013", expect: { label: "28013", kind: "postcode" }, near: [-3.7085, 40.4186], km: 2 },
    { q: "Calle de Alcalá 45, Madrid", expect: { kind: "address" }, near: [-3.69628, 40.41911], km: 0.5 },
    // as people write them: "C/", a comma before the number, the postcode and the country
    { q: "C/ Sierpes, 30, 41004 Sevilla, España", expect: { kind: "address" }, near: [-5.99466, 37.39117], km: 0.5 },
    { q: "Carrer de Balmes 120, Barcelona", expect: { kind: "address" }, near: [2.15801, 41.39297], km: 0.5 },
    // a name that starts with an article ("el" is never the word it is looked up by)
    { q: "El Ejido", expect: { label: "El Ejido" }, near: [-2.8125, 36.7744], km: 5 },
  ],
  pt: [
    { q: "Lisboa", expect: { label: "Lisboa", kind: "city" }, near: [-9.139, 38.722], km: 6 },
    { q: "Porto", expect: { label: "Porto", kind: "city" }, near: [-8.611, 41.149], km: 5 },
    { q: "Óbidos", expect: { label: "Óbidos" }, near: [-9.157, 39.361], km: 3 },
    { q: "1100-053", expect: { label: "1100-053", kind: "postcode" }, near: [-9.1374, 38.7102], km: 1 },
    { q: "Rua Augusta 100, Lisboa", expect: { kind: "address" }, near: [-9.1374, 38.7102], km: 0.3 },
    // as people write them: short forms, a comma before the number, floor and side, the postcode and the country
    { q: "Av. da Liberdade, 105, 2.º Esq., 1250-140 Lisboa, Portugal", expect: { kind: "address" }, near: [-9.1446, 38.7184], km: 0.3 },
    { q: "Rua de Santa Catarina 120, Porto", expect: { kind: "address" }, near: [-8.6066, 41.1473], km: 0.3 },
  ],
  mx: [
    { q: "Ciudad de México", expect: { label: "Ciudad de México" }, near: [-99.133, 19.433], km: 8 },
    { q: "CDMX", expect: (r) => /Ciudad de México/.test(r.label), near: [-99.133, 19.433], km: 10 },
    { q: "Guadalajara", expect: { label: "Guadalajara", kind: "city" }, near: [-103.347, 20.677], km: 5 },
    { q: "Monterrey", expect: { label: "Monterrey", kind: "city" }, near: [-100.316, 25.687], km: 5 },
    { q: "San Miguel de Allende", expect: (r) => /^San Miguel de Allende/.test(r.label), near: [-100.744, 20.914], km: 4 },
    { q: "06700", expect: { label: "06700", kind: "postcode" }, near: [-99.163, 19.418], km: 2 },
    { q: "Roma Norte", expect: (r) => /Roma Norte/.test(r.label), near: [-99.162, 19.419], km: 2 },
    // as people write them: "Av.", "No." or "#", the colonia, "C.P.", the city and the country
    { q: "Av. Insurgentes Sur 1602, Col. Crédito Constructor, 03940 Ciudad de México, CDMX", expect: { kind: "address" }, near: [-99.182, 19.3641], km: 0.3 },
    // several 5 de Mayo 32s in the city: the postcode picks the centre's
    { q: "Av. 5 de Mayo #32, Centro, 06000 CDMX", expect: { kind: "address" }, near: [-99.1385, 19.4343], km: 0.5 },
    // the state written short; three Morelos streets in Monterrey: the centre's among the five
    { q: "Calle Morelos 100, Centro, Monterrey, N.L.", expect: (r) => /Morelos/.test(r.label), any: true, near: [-100.3134, 25.6677], km: 0.5 },
    { q: "Av. Chapultepec 480, Col. Americana, 44160 Guadalajara, Jal.", expect: { kind: "address" }, near: [-103.373, 20.672], km: 0.8 },
  ],
  cl: [
    { q: "Santiago", expect: { label: "Santiago", kind: "city" }, near: [-70.65, -33.44], km: 6 },
    { q: "Valparaíso", expect: (r) => /^Valparaíso/.test(r.label), near: [-71.62, -33.045], km: 4 },
    { q: "Vina del Mar", expect: (r) => /^Viña del Mar/.test(r.label), near: [-71.55, -33.02], km: 4 },
    { q: "Concepcion", expect: (r) => /^Concepción/.test(r.label), near: [-73.05, -36.827], km: 4 },
    { q: "Pucón", expect: (r) => /^Pucón/.test(r.label), near: [-71.977, -39.272], km: 3 },
    { q: "Punta Arenas", expect: (r) => /^Punta Arenas/.test(r.label), near: [-70.91, -53.16], km: 5 },
    // addresses the Chilean way: the number after the street, the commune, sometimes the city and region
    { q: "Av. Providencia 1234, Providencia, Santiago", expect: { kind: "address" }, near: [-70.6209, -33.4289], km: 0.3 },
    { q: "Avda. Libertador B. O'Higgins 1058, Santiago, Región Metropolitana", expect: { kind: "address" }, near: [-70.651, -33.4443], km: 0.3 },
    { q: "Av. Apoquindo 3000, Of. 301, Las Condes", expect: { kind: "address" }, near: [-70.5989, -33.4169], km: 0.3 },
    { q: "Pje. Golda Meir 1210, Puerto Montt", expect: { kind: "address" }, near: [-72.9766, -41.4741], km: 0.3 },
    { q: "Valparaíso 1367, Viña del Mar, V Región", expect: { kind: "address" }, near: [-71.5429, -33.0263], km: 0.3 },
    { q: "Barros Arana 1010, Concepción", expect: { kind: "address" }, near: [-73.0458, -36.8248], km: 0.3 },
  ],
  br: [
    { q: "São Paulo", expect: { label: "São Paulo", kind: "city" }, near: [-46.633, -23.55], km: 8 },
    { q: "Sao Paulo", expect: { label: "São Paulo" }, near: [-46.633, -23.55], km: 8 },
    { q: "Rio de Janeiro", expect: { label: "Rio de Janeiro", kind: "city" }, near: [-43.196, -22.908], km: 8 },
    { q: "Brasília", expect: (r) => /^Brasília/.test(r.label), near: [-47.88, -15.79], km: 10 },
    { q: "Paraty", expect: (r) => /^Paraty/.test(r.label), near: [-44.713, -23.218], km: 4 },
    { q: "Campinas - SP", expect: (r) => /^Campinas/.test(r.label), near: [-47.06, -22.905], km: 6 },
    { q: "Copacabana", expect: (r) => /Copacabana/.test(r.label), any: true, near: [-43.187, -22.97], km: 3 },
    { q: "01310-100", expect: { label: "01310-100", kind: "postcode" }, near: [-46.655, -23.563], km: 1.5 },
    // as people write them: the bairro after a hyphen, the state's two letters, the CEP last; "Av.", "apto"
    { q: "Av. Paulista, 1578 - Bela Vista, São Paulo - SP, 01310-200", expect: { kind: "address" }, near: [-46.6558, -23.5614], km: 0.4 },
    { q: "Rua Augusta, 1500, apto 42 - Consolação, São Paulo - SP", expect: { kind: "address" }, near: [-46.6582, -23.5578], km: 0.6 },
    { q: "Av. Atlântica, 1702 - Copacabana, Rio de Janeiro - RJ, 22021-001", expect: { kind: "address" }, near: [-43.1786, -22.9671], km: 0.5 },
  ],
  hk: [
    { q: "Hong Kong", expect: { label: "Hong Kong", kind: "city" }, near: [114.158, 22.282], km: 3 },
    { q: "Sha Tin", expect: { label: "Sha Tin", kind: "town" }, near: [114.19, 22.382], km: 3 },
    // no postcodes: people give an estate's name (the Address Lookup Service's estates and OSM's)
    { q: "Taikoo Shing", expect: { label: "Taikoo Shing" }, near: [114.2185, 22.286], km: 1 },
    { q: "Mei Foo Sun Chuen", expect: { label: "Mei Foo Sun Chuen" }, near: [114.1385, 22.3365], km: 1 },
    { q: "18 Taikoo Shing Road", expect: { label: "18 Taikoo Shing Road", kind: "address" }, near: [114.2173, 22.2868], km: 0.3 },
    // the suburb after the street, and the territory's name dropped
    { q: "23 Oil Street, North Point, Hong Kong", expect: { label: "23 Oil Street", kind: "address" }, near: [114.1919, 22.289], km: 0.3 },
    // the town's last word is also a word of the street
    { q: "88 o king road tseung kwan o", expect: { label: "88 O King Road", kind: "address" }, near: [114.2535, 22.3055], km: 0.6 },
    { q: "The University of Hong Kong", expect: { label: "The University of Hong Kong" }, near: [114.1374, 22.2832], km: 1 },
  ],
  sg: [
    { q: "Tampines", expect: (r) => /^Tampines/.test(r.label), near: [103.945, 1.353], km: 3 },
    { q: "Jurong East", expect: { label: "Jurong East" }, near: [103.742, 1.333], km: 3 },
    { q: "Changi Village", expect: (r) => /Changi Village/.test(r.label), near: [103.988, 1.389], km: 2 },
    // six-digit postal codes, one a building, as people write them
    { q: "018956", expect: { label: "018956", kind: "postcode" }, near: [103.8584, 1.2824], km: 0.5 },
    { q: "Singapore 238801", expect: { label: "238801", kind: "postcode" }, near: [103.8318, 1.3042], km: 0.5 },
    { q: "S(529510)", expect: { label: "529510", kind: "postcode" }, near: [103.944, 1.354], km: 1 },
    // "Blk", the unit and short street words left out or spelled out; the number before the street
    { q: "Blk 123 Ang Mo Kio Ave 6 #05-67 Singapore 560123", expect: { label: "123 Ang Mo Kio Avenue 6", kind: "address" }, near: [103.8448, 1.3705], km: 0.3 },
    { q: "Block 338B Yishun Ave 6", expect: { kind: "address" }, near: [103.8451, 1.4337], km: 0.3 },
    { q: "blk 105 jln bt merah", expect: { label: "105 Jalan Bukit Merah", kind: "address" }, near: [103.8249, 1.2806], km: 0.3 },
    { q: "10 Bayfront Avenue", expect: { kind: "address" }, near: [103.8584, 1.2824], km: 0.5 },
    { q: "National University of Singapore", expect: (r) => /National University of Singapore/.test(r.label), near: [103.7764, 1.2966], km: 2 },
  ],
  dk: [
    { q: "København", expect: { label: "København", kind: "city" }, near: [12.568, 55.676], km: 5 },
    { q: "Aarhus", expect: { label: "Aarhus" }, near: [10.203, 56.157], km: 5 },
    { q: "Odense", expect: { label: "Odense" }, near: [10.388, 55.396], km: 5 },
    { q: "8000", expect: { label: "8000", kind: "postcode" }, near: [10.2, 56.155], km: 4 },
    { q: "DTU", expect: (r) => /Danmarks Tekniske Universitet/.test(r.label), near: [12.515, 55.782], km: 1.5 },
  ],
  fr: [
    { q: "Lyon", expect: { label: "Lyon", kind: "city" }, near: [4.835, 45.764], km: 5 },
    { q: "Pézenas, Hérault", expect: { label: "Pézenas" }, near: [3.423, 43.461], km: 3 },
    { q: "33000", expect: { label: "33000", kind: "postcode" }, near: [-0.5855, 44.8383], km: 3 },
    // the postcode before the town; Paris's addresses are filed by arrondissement
    { q: "12 rue de la Paix, 75002 Paris", expect: (r) => /Rue de la Paix/.test(r.label), near: [2.3313, 48.8691], km: 0.3 },
    { q: "4 rue Blaise Pascal, Strasbourg", expect: (r) => /Rue Blaise Pascal/.test(r.label), near: [7.7666, 48.5807], km: 0.3 },
    { q: "15 cours de l'Intendance, Bordeaux", expect: (r) => /Cours de l'Intendance/.test(r.label), near: [-0.5758, 44.8421], km: 0.3 },
    { q: "Tour Eiffel", expect: (r) => /Eiffel/.test(r.label), near: [2.2945, 48.8584], km: 1 },
    // street names in thousands of towns are found through the town typed (find.py TOWN_SPLIT)
    { q: "12 rue Jean Jaurès, Annecy", expect: (r) => /Jean Jaur/.test(r.label), near: [6.1279, 45.9032], km: 0.3 },
    { q: "3 rue jean jaures vannes", expect: (r) => /Jean Jaur/.test(r.label), near: [-2.7565, 47.6514], km: 0.3 },
  ],
  ca: [
    { q: "Toronto", expect: { label: "Toronto", kind: "city" }, near: [-79.384, 43.653], km: 5 },
    { q: "Montréal", expect: { label: "Montréal" }, near: [-73.567, 45.509], km: 6 },
    { q: "Montreal", expect: { label: "Montréal" }, near: [-73.567, 45.509], km: 6 },
    { q: "Vancouver", expect: { label: "Vancouver" }, near: [-123.116, 49.246], km: 6 },
    { q: "Calgary", expect: { label: "Calgary" }, near: [-114.066, 51.045], km: 8 },
    { q: "Halifax", expect: { label: "Halifax" }, near: [-63.575, 44.649], km: 8 },
    { q: "Kingston, ON", expect: { label: "Kingston" }, near: [-76.486, 44.231], km: 6 },
    { q: "H2X", expect: { label: "H2X", kind: "postcode" }, near: [-73.57, 45.512], km: 2 },
    { q: "1155 Rue Metcalfe, Montréal, QC H3B 2V6", expect: (r) => /Metcalfe/.test(r.label), near: [-73.5715, 45.4996], km: 0.4 },
    { q: "Ottawa", expect: { label: "Ottawa" }, near: [-75.69, 45.421], km: 5 },
    { q: "Thunder Bay", expect: { label: "Thunder Bay" }, near: [-89.26, 48.406], km: 6 },
    // a full postal code, and its first three characters alone
    { q: "M5V 3L9", expect: { label: "M5V 3L9", kind: "postcode" }, near: [-79.385, 43.6426], km: 0.5 },
    { q: "M5V", expect: { label: "M5V", kind: "postcode" }, near: [-79.396, 43.647], km: 2 },
    // as Canada writes it: city, province, postal code
    { q: "301 Front St W, Toronto, ON M5V 2T6", expect: { label: "301 Front Street West", kind: "address" }, near: [-79.3871, 43.6425], km: 0.3 },
    { q: "University of Waterloo", expect: { label: "University of Waterloo" }, near: [-80.554, 43.479], km: 2 },
    { q: "CN Tower", expect: { label: "CN Tower" }, near: [-79.3871, 43.6426], km: 0.5 },
  ],
  cz: [
    { q: "Praha", expect: { label: "Praha", kind: "city" }, near: [14.42, 50.087], km: 5 },
    { q: "Prague", expect: { label: "Praha" }, near: [14.42, 50.087], km: 5 },
    { q: "Brno", expect: { label: "Brno" }, near: [16.61, 49.192], km: 5 },
    { q: "Plzen", expect: { label: "Plzeň" }, near: [13.378, 49.748], km: 5 },
    { q: "602 00", expect: { label: "602 00", kind: "postcode" }, near: [16.6, 49.2], km: 3 },
    { q: "Vinohradská 12, Praha", expect: { label: "Vinohradská 12", kind: "address" }, near: [14.4345, 50.0786], km: 0.3 },
    // the register number, a slash, the number on the street: the second is the address
    { q: "Vinohradská 1896/46, 120 00 Praha", expect: { label: "Vinohradská 46", kind: "address" }, near: [14.4414, 50.0769], km: 0.4 },
    { q: "Karlův most", expect: { label: "Karlův most" }, near: [14.4117, 50.0864], km: 0.5 },
  ],
  ie: [
    { q: "Dublin", expect: { label: "Dublin", kind: "city" }, near: [-6.26, 53.35], km: 5 },
    { q: "Cork", expect: { label: "Cork" }, near: [-8.47, 51.9], km: 5 },
    { q: "Galway, Ireland", expect: { label: "Galway" }, near: [-9.05, 53.27], km: 5 },
    { q: "Trinity College Dublin", expect: (r) => /Trinity College/.test(r.label), near: [-6.2546, 53.3438], km: 1 },
    // only Eircode routing keys are open: a full Eircode gives its area
    { q: "D02 X285", expect: { label: "D02", kind: "postcode" }, near: [-6.254, 53.34], km: 2 },
    { q: "T12", expect: { label: "T12", kind: "postcode" }, near: [-8.49, 51.87], km: 6 },
    { q: "Kells, Co. Meath", expect: { label: "Kells" }, near: [-6.877, 53.727], km: 3 },
    { q: "Grafton Street, Dublin", expect: (r) => /Grafton Street/.test(r.label), near: [-6.26, 53.341], km: 0.6 },
    // the whole island's roads and places are in the region: Northern Ireland's too
    { q: "Belfast, Northern Ireland", expect: { label: "Belfast" }, near: [-5.93, 54.597], km: 5 },
  ],
  isl: [
    { q: "Reykjavík", expect: { label: "Reykjavík", kind: "city" }, near: [-21.94, 64.146], km: 4 },
    { q: "Reykjavik", expect: { label: "Reykjavík" }, near: [-21.94, 64.146], km: 4 },
    { q: "Akureyri", expect: { label: "Akureyri" }, near: [-18.09, 65.683], km: 4 },
    { q: "101", expect: { label: "101", kind: "postcode" }, near: [-21.937, 64.146], km: 2 },
    // the number after the street; the nominative and the dative are both written
    { q: "Laugavegur 12, 101 Reykjavík", expect: { label: "Laugavegur 12", kind: "address" }, near: [-21.9312, 64.146], km: 0.3 },
    { q: "Laugavegi 12", expect: { kind: "address" }, near: [-21.9312, 64.146], km: 0.3 },
    { q: "Hallgrímskirkja", expect: { label: "Hallgrímskirkja" }, near: [-21.927, 64.142], km: 0.5 },
  ],
  lu: [
    { q: "Luxembourg", expect: { label: "Luxembourg", kind: "city" }, near: [6.13, 49.611], km: 4 },
    { q: "Esch-sur-Alzette", expect: { label: "Esch-sur-Alzette" }, near: [5.985, 49.496], km: 3 },
    { q: "Kirchberg", expect: { label: "Kirchberg" }, near: [6.16, 49.628], km: 2 },
    // "L-1468" and "1468" are the same code
    { q: "L-1468", expect: { kind: "postcode" }, near: [6.15, 49.624], km: 1 },
    { q: "1468", expect: { kind: "postcode" }, near: [6.15, 49.624], km: 1 },
    // as Luxembourg writes an address: the number, a comma, the street; the city has the country's name
    { q: "13, rue Erasme, L-1468 Luxembourg", expect: { kind: "address" }, near: [6.1485, 49.6245], km: 0.3 },
    { q: "2 Avenue de la Liberté, Luxembourg", expect: { label: "2 Avenue de la Liberté", kind: "address" }, near: [6.1279, 49.6069], km: 0.3 },
  ],
  nir: [
    { q: "Belfast", expect: { label: "Belfast", kind: "city" }, near: [-5.93, 54.597], km: 5 },
    // the city's name in OpenStreetMap carries both: either finds it
    { q: "Derry", expect: (r) => /Derry/.test(r.label), near: [-7.32, 54.997], km: 4 },
    { q: "Londonderry", expect: (r) => /Londonderry/.test(r.label), near: [-7.32, 54.997], km: 4 },
    { q: "Queen's University Belfast", expect: (r) => /Queen.s University/.test(r.label), near: [-5.934, 54.584], km: 1 },
    { q: "BT7 1NN", expect: { label: "BT7 1NN", kind: "postcode" }, near: [-5.934, 54.585], km: 1 },
    { q: "BT1", expect: { label: "BT1", kind: "postcode" }, near: [-5.93, 54.6], km: 2 },
    { q: "Ormeau Road, Belfast", expect: (r) => /Ormeau Road/.test(r.label), near: [-5.92, 54.58], km: 2 },
    { q: "Lisburn, County Antrim", expect: { label: "Lisburn" }, near: [-6.047, 54.511], km: 3 },
    { q: "Newry, Northern Ireland", expect: { label: "Newry" }, near: [-6.34, 54.18], km: 3 },
  ],
  nz: [
    { q: "Auckland", expect: { label: "Auckland", kind: "city" }, near: [174.76, -36.85], km: 6 },
    { q: "Christchurch", expect: { label: "Christchurch" }, near: [172.63, -43.53], km: 5 },
    { q: "Wellington, New Zealand", expect: { label: "Wellington" }, near: [174.777, -41.289], km: 5 },
    { q: "University of Otago", expect: (r) => /Otago/.test(r.label), near: [170.514, -45.865], km: 2 },
    { q: "6011", expect: (r) => /6011/.test(r.label), near: [174.794, -41.297], km: 3 },
    // macrons are folded: people type "Wanaka" and "Whangarei"
    { q: "Wanaka", expect: (r) => /W[aā]naka/.test(r.label), near: [169.13, -44.7], km: 5 },
    { q: "Whangarei", expect: (r) => /Whang[aā]rei/.test(r.label), near: [174.32, -35.73], km: 5 },
    { q: "Ponsonby", expect: { label: "Ponsonby" }, near: [174.742, -36.85], km: 2 },
    { q: "12 Queen Street, Auckland 1010, New Zealand", expect: { label: "12 Queen Street", kind: "address" }, near: [174.767, -36.844], km: 0.5 },
    { q: "Lambton Quay, Wellington", expect: (r) => /Lambton Quay/.test(r.label), near: [174.776, -41.283], km: 1.5 },
  ],
  nl: [
    // the cities, in Dutch and in English
    { q: "Amsterdam", expect: { label: "Amsterdam", kind: "city" }, near: [4.9, 52.37], km: 4 },
    { q: "Rotterdam", expect: { label: "Rotterdam" }, near: [4.48, 51.92], km: 5 },
    { q: "Den Haag", expect: (r) => /Den Haag|Hague/.test(r.label), near: [4.3, 52.08], km: 5 },
    { q: "The Hague", expect: (r) => /Den Haag|Hague/.test(r.label), near: [4.3, 52.08], km: 5 },
    { q: "Utrecht", expect: { label: "Utrecht" }, near: [5.12, 52.09], km: 4 },
    { q: "Eindhoven", expect: { label: "Eindhoven" }, near: [5.48, 51.44], km: 5 },
    { q: "Groningen", expect: { label: "Groningen" }, near: [6.57, 53.22], km: 4 },
    { q: "Maastricht", expect: { label: "Maastricht" }, near: [5.69, 50.85], km: 4 },
    { q: "Den Bosch", expect: (r) => /Hertogenbosch|Den Bosch/.test(r.label), near: [5.3, 51.69], km: 4 },
    // two towns of one name, told apart by their province
    { q: "Hengelo, Overijssel", expect: { label: "Hengelo" }, near: [6.79, 52.265], km: 4 },
    { q: "Hengelo, Gelderland", expect: { label: "Hengelo" }, near: [6.31, 52.05], km: 4 },
    // a neighbourhood, stations, a university, the airport, museums
    { q: "Jordaan", expect: { label: "Jordaan" }, near: [4.88, 52.375], km: 1.5 },
    { q: "Utrecht Centraal", expect: (r) => /Utrecht Centraal/.test(r.label), near: [5.11, 52.089], km: 1 },
    { q: "Amsterdam Centraal", expect: (r) => /Amsterdam Centraal/.test(r.label), near: [4.9, 52.379], km: 1 },
    { q: "TU Delft", expect: (r) => /Delft/.test(r.label), near: [4.37, 52.0], km: 2 },
    // the airport is "Luchthaven Schiphol" in OSM; "Schiphol" alone puts the A4's junction of that name
    // first (2026-12-05), with the airport's station, terminal and hamlet after it
    { q: "Schiphol", expect: (r) => /Schiphol/.test(r.label), near: [4.76, 52.31], km: 4, any: true },
    { q: "Luchthaven Schiphol", expect: { label: "Luchthaven Schiphol" }, near: [4.76, 52.31], km: 3 },
    { q: "Rijksmuseum", expect: (r) => /Rijksmuseum/.test(r.label), near: [4.885, 52.36], km: 0.6 },
    { q: "Anne Frank Huis", expect: (r) => /Anne Frank/.test(r.label), near: [4.884, 52.375], km: 0.6 },
    // city halls, as their websites give them: the number after the street, the postcode before the town
    { q: "Coolsingel 40, 3011 AD Rotterdam", expect: { label: "Coolsingel 40", kind: "address" }, near: [4.4794, 51.9225], km: 0.3 },
    { q: "Amstel 1, 1011 PN Amsterdam", expect: { label: "Amstel 1", kind: "address" }, near: [4.9008, 52.3675], km: 0.3 },
    { q: "Stadsplateau 1, 3521 AZ Utrecht", expect: { label: "Stadsplateau 1", kind: "address" }, near: [5.1105, 52.088], km: 0.3 },
    { q: "kalverstraat amsterdam", expect: { label: "Kalverstraat", kind: "street" }, near: [4.891, 52.37], km: 0.8 },
    // postcodes, and their four-digit areas
    { q: "1011 PN", expect: { label: "1011 PN", kind: "postcode" }, near: [4.9008, 52.3675], km: 0.5 },
    { q: "3011ad", expect: { label: "3011 AD", kind: "postcode" }, near: [4.4794, 51.9225], km: 0.5 },
    { q: "3511", expect: { label: "3511", kind: "postcode" }, near: [5.115, 52.092], km: 2 },
  ],
};

// the states added on 2026-12-08: the same few searches for each (search.states.ts)
for (const [id, cases] of Object.entries(STATE_CASES)) CASES[id] = [...(CASES[id] ?? []), ...cases];

const km = (a: [number, number], b: [number, number]) =>
  Math.hypot((a[0] - b[0]) * 111.32 * Math.cos((a[1] * Math.PI) / 180), (a[1] - b[1]) * 110.57);

// read at load time (top-level await), so each region's cases are known when tests are collected
const index: RegionsIndex = DATA ? await (await fetch(`${DATA}/regions.json`, { cache: "no-store" })).json() : { regions: [] };

describe.skipIf(!DATA)(`real searches against ${DATA}`, () => {
  for (const entry of index.regions) {
    const cases = CASES[entry.id];
    if (!cases) continue;
    describe(entry.name, () => {
      const base = `${DATA}/${entry.path}`;
      let geo: ReturnType<typeof geocoderFor>;
      beforeAll(async () => {
        const manifest = (await (await fetch(`${base}/manifest.json`)).json()) as RegionManifest;
        geo = geocoderFor(manifest, base);
      });
      test.each(cases)("$q", async (c) => {
        const results = await geo.search(c.q);
        const pool = c.any ? results.slice(0, 5) : results.slice(0, 1);
        const ok = (r: PlaceResult) => (typeof c.expect === "function" ? c.expect(r) : Object.entries(c.expect).every(([k, v]) => r[k as keyof PlaceResult] === v));
        // with `any`, the right one must be among the first five (there are many Downing Streets)
        const hit = pool.find((r) => ok(r) && (!c.near || km(r.at, c.near) < (c.km ?? 1)));
        const got = results.slice(0, 5).map((r) => `${r.label} (${r.detail}) @ ${r.at.join(",")}`).join(" | ") || "nothing";
        expect(hit, `got: ${got}`).toBeDefined();
      });
    });
  }
  test.skipIf(index.regions.length > 0)("the data host lists regions", () => expect(index.regions.length).toBeGreaterThan(0));
});
