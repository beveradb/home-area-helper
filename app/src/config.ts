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
 * The outlines are made by `pipeline/scripts/make_home_outline.py 45 37 48 36 06` (Census cartographic
 * state boundaries; within a kilometre or two of the line the two states share, pushed out to
 * sea along the coast). Don't edit them by hand: run it again with every US region's state.
 */
export const REGIONS: Record<string, { path: string; blurb: string; home?: [number, number][] }> = {
  gb: { path: "/gb", blurb: "England, Scotland and Wales" },
  nl: { path: "/nl", blurb: "All twelve provinces" },
  // countries added 2026-12-08 (pipeline/hah/regions/country.py), alphabetical by id
  au: { path: "/au", blurb: "All states and territories" },
  be: { path: "/be", blurb: "Flanders, Wallonia and Brussels" },
  cz: { path: "/cz", blurb: "Bohemia, Moravia and Silesia" },
  es: { path: "/es", blurb: "The mainland and the Balearic Islands" },
  fi: { path: "/fi", blurb: "The mainland and Åland" },
  fr: { path: "/fr", blurb: "Mainland France and Corsica" },
  ie: { path: "/ie", blurb: "All 26 counties" },
  isl: { path: "/is", blurb: "The whole island" },
  lu: { path: "/lu", blurb: "All 100 communes" },
  nir: { path: "/nir", blurb: "All six counties, and just over the border" },
  no: { path: "/no", blurb: "The mainland and coastal islands" },
  nz: { path: "/nz", blurb: "North, South and Stewart Islands" },
  se: { path: "/se", blurb: "All 21 counties" },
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
  "us-tx": {
    path: "/us/tx",
    blurb: "United States",
    // prettier-ignore
    home: [
      [-106.6194, 32.0714], [-103.1353, 32.0714], [-103.1009, 36.5399], [-99.9867, 36.5692], [-99.9296, 34.6485], [-99.6647, 34.4512],
      [-99.3516, 34.5273], [-99.1258, 34.2902], [-98.4763, 34.1452], [-98.088, 34.2217], [-97.8722, 33.9261], [-97.6759, 34.0621],
      [-97.3893, 33.9264], [-96.9157, 34.0302], [-96.7461, 33.9238], [-96.5627, 33.9611], [-96.356, 33.8042], [-96.0173, 33.9418],
      [-95.5908, 34.0139], [-95.3761, 33.9392], [-95.2139, 34.0334], [-94.3387, 33.6387], [-94.0033, 33.6146], [-93.9718, 32.0437],
      [-93.7604, 31.8077], [-93.7491, 31.6015], [-93.4375, 31.0351], [-93.6809, 30.3612], [-93.6327, 30.0352], [-93.8285, 29.7955],
      [-93.7724, 29.6514], [-94.0082, 29.6088], [-93.5989, 29.483], [-94.4416, 29.1848], [-95.2118, 28.5991], [-96.0912, 28.1946],
      [-96.7015, 27.7637], [-97.0567, 27.0807], [-96.8434, 25.8533], [-97.016, 25.6606], [-97.489, 25.5263], [-99.3034, 26.1637],
      [-99.7328, 26.8786], [-99.8542, 27.3709], [-100.5554, 28.0931], [-100.971, 28.9157], [-101.601, 29.4367], [-102.4644, 29.4351],
      [-102.6298, 29.0085], [-103.1188, 28.6528], [-103.4075, 28.6811], [-104.3465, 29.1282], [-104.8034, 29.4896], [-105.1796, 30.3659],
      [-106.6689, 31.4855], [-106.656, 31.5931], [-106.4079, 31.6508], [-106.7064, 31.8591],
    ],
  },
  "us-ny": {
    path: "/us/ny",
    blurb: "United States",
    // prettier-ignore
    home: [
      [-79.3051, 42.8335], [-79.3555, 43.3243], [-79.1773, 43.5339], [-78.4978, 43.6664], [-77.9359, 43.6582], [-77.5157, 43.551],
      [-76.8767, 43.596], [-76.7074, 43.7164], [-76.729, 43.9607], [-76.5247, 44.3994], [-76.0505, 44.6393], [-75.4145, 45.1096],
      [-74.8455, 45.3069], [-73.341, 45.3019], [-73.3184, 45.2317], [-73.5146, 45.1064], [-73.3015, 45.0149], [-73.3347, 44.6219],
      [-73.2522, 44.4343], [-73.274, 44.2501], [-73.3786, 44.0691], [-73.3192, 43.6981], [-73.1999, 43.5382], [-73.2233, 42.7431],
      [-73.4558, 42.1044], [-73.5063, 41.3288], [-73.4416, 41.205], [-73.6154, 41.0992], [-73.6097, 40.9976], [-73.2442, 40.9553],
      [-73.1231, 41.0187], [-72.586, 41.0502], [-71.9192, 41.3339], [-71.881, 41.286], [-71.9517, 41.1531], [-71.6274, 40.8985],
      [-71.8018, 40.7674], [-72.9696, 40.3874], [-73.7308, 40.2935], [-73.8164, 40.5254], [-74.2934, 40.4869], [-74.2308, 40.6602],
      [-74.0646, 40.7385], [-73.9755, 40.9797], [-75.0074, 41.4468], [-75.1131, 41.5896], [-75.1565, 41.7937], [-75.2853, 41.8302],
      [-75.3873, 41.9529], [-79.7653, 41.9575], [-79.8019, 42.2821], [-79.6365, 42.4118], [-79.857, 42.4741], [-79.8489, 42.5481],
    ],
  },
  "us-ca": {
    path: "/us/ca",
    blurb: "United States",
    // prettier-ignore
    home: [
      [-124.7056, 40.5297], [-124.4557, 40.9822], [-124.3783, 41.4255], [-124.5475, 41.6779], [-124.5521, 41.8721], [-124.4764, 41.9343],
      [-124.296, 41.8278], [-124.2337, 42.0535], [-119.9617, 42.0408], [-119.9425, 39.0313], [-117.2094, 37.0777], [-114.5875, 35.0393],
      [-114.3189, 34.5069], [-114.0722, 34.2682], [-114.3771, 34.0524], [-114.4688, 33.5321], [-114.6388, 33.3553], [-114.6344, 33.1069],
      [-114.4102, 32.9813], [-114.4797, 32.7211], [-114.9984, 32.6404], [-115.0456, 32.3871], [-117.1288, 32.2252], [-117.4801, 32.4659],
      [-117.599, 32.9666], [-117.996, 33.3006], [-118.1423, 33.0461], [-118.0479, 32.8636], [-118.0773, 32.6831], [-118.3827, 32.4961],
      [-118.5896, 32.5355], [-118.8062, 32.7433], [-118.9175, 32.9814], [-118.8669, 33.2056], [-119.1306, 33.1706], [-119.3649, 32.9198],
      [-119.7575, 33.0043], [-119.8846, 33.2314], [-119.8274, 33.4621], [-119.6266, 33.5837], [-119.3503, 33.5461], [-119.2259, 33.7358],
      [-120.1475, 33.5868], [-120.6961, 33.8354], [-120.7634, 34.0302], [-120.6908, 34.2301], [-120.9344, 34.4569], [-120.9806, 34.9234],
      [-122.1559, 36.1288], [-122.2663, 36.688], [-122.6439, 36.9981], [-122.8165, 37.4461], [-123.0489, 37.3871], [-123.2712, 37.5266],
      [-123.3091, 38.1142], [-123.9839, 38.7459], [-124.1318, 39.2923], [-124.1313, 39.6497], [-124.592, 40.0521],
    ],
  },
};

/**
 * Countries whose regions are parts of them (a US state is "us-sc"), rather than the country
 * itself (Great Britain is "gb"). On a desktop, "Where are you looking?" shows the world's
 * countries first, and pressing one of these opens a second view of its parts; the list groups
 * shows that country's regions. `part` names one of them, for "maps of 3 states"; `the`: "Where
 * in the United States?".
 */
export const COUNTRIES: Record<string, { name: string; part: string; the?: boolean }> = {
  us: { name: "United States", part: "state", the: true },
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
