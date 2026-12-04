/** Where region data lives. Production: R2 behind data.homearea.info. Dev: `hah serve`. */
export const DATA_URL: string = (import.meta.env.VITE_DATA_URL as string | undefined) ?? "https://data.homearea.info";

/** The region a share link or a saved search means when it names none (all of them, before 2026-12). */
export const DEFAULT_REGION = "gb";

/**
 * What the app knows about each region beyond its data: its address on the site, and the small
 * line under its name on the "Where are you looking?" card. Names come from `regions.json`.
 * A region missing here still works; it just has no address of its own. Keep the paths in step
 * with `app/public/_redirects`.
 *
 * `home`: a coarse outline of the place the region is named for (the state itself, not the
 * margin its data reaches into), as a ring of [lon, lat]. Neighbouring regions overlap by
 * design, so "which region is this point's?" asks the outlines first (`regionAt` in
 * `data/elsewhere.ts`): Greenville is South Carolina's though North Carolina's data reaches it.
 * A region with no neighbour that is also a region needs none.
 * The outlines are made by `pipeline/scripts/make_home_outline.py 45 37` (Census cartographic
 * state boundaries; within a kilometre or two of the line the two states share, pushed out to
 * sea along the coast). Don't edit them by hand: run it again with every US region's state.
 */
export const REGIONS: Record<string, { path: string; blurb: string; home?: [number, number][] }> = {
  gb: { path: "/gb", blurb: "England, Scotland and Wales" },
  "us-sc": {
    path: "/us/sc",
    blurb: "United States",
    // prettier-ignore
    home: [
      [-83.2888, 34.8468], [-83.2769, 34.8471], [-83.2502, 34.8872], [-83.1927, 34.9115], [-83.1613, 34.9419], [-83.1435, 34.9382],
      [-83.1149, 35.012], [-82.7903, 35.0968], [-82.764, 35.0802], [-82.7062, 35.1114], [-82.6858, 35.1392], [-82.6632, 35.1311],
      [-82.577, 35.1555], [-82.5486, 35.1756], [-82.5288, 35.1691], [-82.4605, 35.1902], [-82.4428, 35.1811], [-82.4282, 35.2072],
      [-82.3952, 35.2272], [-82.3673, 35.2014], [-82.3244, 35.1992], [-82.274, 35.2121], [-81.0416, 35.1618], [-81.0205, 35.1106],
      [-81.0454, 35.083], [-81.0386, 35.0603], [-80.93, 35.1184], [-80.7723, 34.943], [-80.7838, 34.8318], [-79.6686, 34.8148],
      [-78.5386, 33.8648], [-78.5494, 33.8384], [-78.7022, 33.7919], [-78.6683, 33.7627], [-78.7279, 33.7421], [-78.445, 33.5981],
      [-78.6524, 33.4954], [-78.8607, 33.2871], [-78.9455, 33.0095], [-79.1847, 32.7729], [-79.3574, 32.7135], [-79.8512, 32.351],
      [-80.1352, 32.2552], [-80.2683, 32.0914], [-80.6074, 31.895], [-80.6771, 32.1422], [-80.8823, 31.9926], [-81.1475, 32.0824],
      [-81.2518, 32.4536], [-81.4591, 32.6084], [-81.557, 32.9974], [-81.7862, 33.1181], [-81.9794, 33.3225], [-81.9802, 33.4367],
      [-82.2275, 33.5971], [-82.3532, 33.7837], [-82.5909, 33.9152], [-82.9063, 34.4316], [-83.092, 34.4626], [-83.3979, 34.711],
    ],
  },
  "us-nc": {
    path: "/us/nc",
    blurb: "United States",
    // prettier-ignore
    home: [
      [-83.35, 34.9824], [-83.3851, 34.9442], [-84.3276, 34.9344], [-84.3462, 35.2128], [-84.2479, 35.3182], [-84.0899, 35.3152],
      [-84.0662, 35.4445], [-83.9051, 35.5669], [-83.5192, 35.6198], [-83.0043, 35.8342], [-82.9547, 35.9702], [-82.6872, 36.1038],
      [-82.5369, 36.0264], [-82.3702, 36.1678], [-82.0578, 36.181], [-81.796, 36.4164], [-81.6822, 36.6422], [-75.8674, 36.6047],
      [-75.769, 36.3817], [-75.6133, 36.6499], [-75.1564, 35.581], [-75.2351, 35.1449], [-75.3536, 34.9783], [-75.9224, 34.7739],
      [-76.428, 34.3069], [-76.8385, 34.3853], [-77.3452, 34.1897], [-77.5755, 33.9942], [-77.7349, 33.639], [-77.9481, 33.5384],
      [-78.1814, 33.6098], [-78.52, 33.5637], [-78.3518, 33.85], [-78.3982, 33.8419], [-78.4002, 33.8849], [-78.5379, 33.8409],
      [-78.5538, 33.8463], [-79.6797, 34.7927], [-80.8, 34.808], [-80.8096, 34.8201], [-80.7947, 34.9318], [-80.937, 35.0918],
      [-81.0492, 35.0354], [-81.0696, 35.0608], [-81.068, 35.0915], [-81.0458, 35.113], [-81.062, 35.139], [-82.2753, 35.188],
      [-82.3722, 35.1694], [-82.3935, 35.1975], [-82.4348, 35.1548], [-82.4762, 35.1631], [-82.6074, 35.127], [-82.6748, 35.1055],
      [-82.6911, 35.0857], [-82.7204, 35.0812], [-82.7548, 35.0563], [-82.7813, 35.0527], [-82.7933, 35.0709], [-83.1067, 34.9894],
    ],
  },
};

/** localStorage key for the region last chosen. */
export const REGION_KEY = "homearea.region";

/**
 * In-site listings (a region's manifest names the service in `listings.url`). Development and
 * the e2e tests may point somewhere else, such as `e2e/stub-listings.mjs`.
 */
export const LISTINGS_URL: string | null = (import.meta.env.VITE_LISTINGS_URL as string | undefined) || null;

/** Cloudflare Turnstile site key for the listings service's human check. Public by design. */
export const TURNSTILE_SITE_KEY = "0x4AAAAAAGaPe-iw1hojtmwr";
