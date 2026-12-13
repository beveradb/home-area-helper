import { REGIONS } from "./config";

export const SITE = "https://homearea.info";

/**
 * public/sitemap.xml, from the regions' addresses: the home page, then each region's address
 * (`/gb`, `/us/sc`…). sitemap.test.ts fails when the file and this differ; run
 * `UPDATE_SITEMAP=1 npx vitest run src/sitemap.test.ts`
 * rewrites it.
 */
export function sitemapXml(): string {
  const paths = ["/", ...Object.values(REGIONS).map((r) => r.path).sort()];
  const urls = paths.map((p) => `  <url><loc>${SITE}${p}</loc></url>`).join("\n");
  return `<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n${urls}\n</urlset>\n`;
}
