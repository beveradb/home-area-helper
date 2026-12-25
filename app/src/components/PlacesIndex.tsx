import { REGIONS } from "../config";
import NAMES from "../seo/names.json";

const names = NAMES as Record<string, string>;
const all = Object.entries(REGIONS)
  .map(([id, r]) => ({ id, path: r.path, name: names[id] }))
  .filter((r) => r.name)
  .sort((a, b) => a.name.localeCompare(b.name, "en"));
const states = all.filter((r) => r.path.startsWith("/us/"));
const countries = all.filter((r) => !r.path.startsWith("/us/"));

/**
 * Every place with a map, as ordinary links, folded at the foot of the first screen. The region
 * question's rows are buttons, which a search engine can't follow: on 2026-12-25 Google knew none of
 * the region pages. Also in each pre-rendered page (`seo/page.tsx`).
 */
export function PlacesIndex() {
  return (
    <details className="more places">
      <summary>Every place we cover</summary>
      <nav aria-label="Every place we cover">
        <Places of={countries} />
        <h3>United States</h3>
        <Places of={states} />
      </nav>
    </details>
  );
}

const Places = ({ of }: { of: typeof all }) => (
  <ul>
    {of.map((r) => (
      <li key={r.id}>
        <a href={r.path}>{r.name}</a>
      </li>
    ))}
  </ul>
);
