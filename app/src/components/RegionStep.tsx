import { useEffect, useMemo } from "react";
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
  const changing = useApp((s) => s.regionAsk?.from === "change");
  const hover = useApp((s) => s.regionHover);
  // pressing a row closes the question with the pointer still on it: no mouseleave or blur comes
  useEffect(() => () => useApp.setState({ regionHover: null }), []);
  // changing region: Escape keeps the one you have, like "Keep …" (a sheet open over it takes Escape first)
  useEffect(() => {
    if (!changing || !current) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape" && !e.defaultPrevented && !document.querySelector("dialog[open]")) void choose(current);
    };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [changing, current, choose]);
  return (
    <section className="card">
      <h2>Where are you looking?</h2>
      {now && hasSearch ? (
        <p className="lede">You’re looking in {now} now. Choosing somewhere else clears your search.</p>
      ) : (
        <p className="lede">Choose where you’re house-hunting. We have maps for these places so far.</p>
      )}
      <div className="options">
        {ordered.map((r) => (
          <button
            key={r.id}
            className="option region-option"
            data-hover={hover === r.id ? "1" : undefined}
            onClick={() => void choose(r.id)}
            onMouseEnter={() => useApp.setState({ regionHover: r.id })}
            onMouseLeave={() => useApp.setState({ regionHover: null })}
            onFocus={() => useApp.setState({ regionHover: r.id })}
            onBlur={() => useApp.setState({ regionHover: null })}
            aria-describedby={changing && r.id === current ? "region-now" : undefined}
          >
            <Flag region={r.id} width={36} />
            <span>
              {r.name}
              {REGIONS[r.id]?.blurb && <small>{REGIONS[r.id].blurb}</small>}
            </span>
            {changing && r.id === current && (
              <span className="now-tag" id="region-now">
                Now
              </span>
            )}
            <Icon name="next" />
          </button>
        ))}
      </div>
      {/* opened to change region: a way back that changes nothing */}
      {changing && now && current && (
        <button className="btn wide keep-region" onClick={() => void choose(current)}>
          Keep {now}
        </button>
      )}
    </section>
  );
}
