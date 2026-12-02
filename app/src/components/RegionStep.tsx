import { useMemo } from "react";
import { REGIONS } from "../config";
import { browserTimeZone, guessRegion, orderRegions } from "../data/region";
import { useApp } from "../state/store";
import { Flag } from "./Flag";
import { Icon } from "./Icon";

/**
 * "Where are you looking?": one row per published region, the likeliest first (guessed from
 * the browser's time zone, with no network call). Tapping a row moves on, like step 1.
 */
export function RegionStep() {
  const regions = useApp((s) => s.regions);
  const current = useApp((s) => (s.manifest ? s.regionId : null));
  const hasSearch = useApp((s) => s.regionAsk?.from === "change" && (s.search.targets.some((t) => t.at) || !!s.search.area));
  const choose = useApp((s) => s.chooseRegion);
  const ordered = useMemo(() => (regions ? orderRegions(regions, guessRegion(regions, browserTimeZone())) : []), [regions]);
  const now = regions?.find((r) => r.id === current)?.name;
  return (
    <section className="card">
      <h2>Where are you looking?</h2>
      {now && hasSearch ? (
        <p className="lede">You’re looking in {now} now. Choosing somewhere else clears your search.</p>
      ) : (
        <p className="lede">These are the places we have map data for so far.</p>
      )}
      <div className="options">
        {ordered.map((r) => (
          <button key={r.id} className="option region-option" onClick={() => void choose(r.id)}>
            <Flag region={r.id} width={36} />
            <span>
              {r.name}
              {REGIONS[r.id]?.blurb && <small>{REGIONS[r.id].blurb}</small>}
            </span>
            <Icon name="next" />
          </button>
        ))}
      </div>
    </section>
  );
}
