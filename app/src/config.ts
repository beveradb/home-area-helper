/** Where region data lives. Production: R2 behind data.homearea.info. Dev: `hah serve`. */
export const DATA_URL: string = (import.meta.env.VITE_DATA_URL as string | undefined) ?? "https://data.homearea.info";

/** The region a share link or a saved search means when it names none (all of them, before 2026-12). */
export const DEFAULT_REGION = "gb";

/**
 * What the app knows about each region beyond its data: its address on the site, and the small
 * line under its name on the "Where are you looking?" card. Names come from `regions.json`.
 * A region missing here still works; it just has no address of its own. Keep the paths in step
 * with `app/public/_redirects`.
 */
export const REGIONS: Record<string, { path: string; blurb: string }> = {
  gb: { path: "/gb", blurb: "England, Scotland and Wales" },
  "us-sc": { path: "/us/sc", blurb: "United States" },
};

/** localStorage key for the region last chosen. */
export const REGION_KEY = "homearea.region";
