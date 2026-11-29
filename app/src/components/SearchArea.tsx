import { useApp } from "../state/store";
import { MAX_AREA_MILES } from "../state/url";
import { PlaceSearch } from "./PlaceSearch";

/**
 * Where to look. Without a commute target this is what the search covers; with one, it
 * limits the result (e.g. "within Bristol").
 */
export function SearchArea() {
  const area = useApp((s) => s.search.area);
  const setArea = useApp((s) => s.setArea);
  const setActive = useApp((s) => s.setActive);
  const viewBBox = useApp((s) => s.viewBBox);
  const hasTarget = useApp((s) => s.search.targets.some((t) => t.at));
  const kind = area?.kind ?? "none";
  const choose = (k: "none" | "circle" | "bbox") => {
    if (k === "none") setArea(null);
    else if (k === "circle") {
      setArea({ kind: "circle", label: "", at: null, miles: 3 });
      setActive(null); // the next map click places the area, not a target
    }
    else if (viewBBox) setArea({ kind: "bbox", label: "the map view", bbox: viewBBox });
  };
  return (
    <section className="criteria" aria-label="Search area">
      <p className="field-label" id="area-label">
        Where to look
      </p>
      <div className="seg" role="radiogroup" aria-labelledby="area-label">
        {(
          [
            ["none", hasTarget ? "Anywhere in reach" : "Not set"],
            ["circle", "Around a place"],
            ["bbox", "The map view"],
          ] as const
        ).map(([k, label]) => (
          <button key={k} role="radio" aria-checked={kind === k} className={kind === k ? "on" : ""} onClick={() => choose(k)} disabled={k === "bbox" && !viewBBox}>
            {label}
          </button>
        ))}
      </div>
      {area?.kind === "circle" && (
        <div className="area-circle">
          <PlaceSearch
            label="Town, city or place"
            value={area.label}
            placed={!!area.at}
            onPick={(r) => setArea({ ...area, label: r.label, at: r.at })}
            onFocus={() => setActive(null)}
            hint={
              hasTarget
                ? "Pick a place (or click the map) to limit your commute area to it; until then it's ignored."
                : "For example a town you're considering, to find its most walkable or least deprived parts. Or click the map."
            }
          />
          <label>
            Within
            <span className="unit-input">
              <input
                type="number"
                min={0.5}
                max={MAX_AREA_MILES}
                step={0.5}
                value={area.miles}
                onChange={(e) => setArea({ ...area, miles: Math.min(MAX_AREA_MILES, Math.max(0.5, Number(e.target.value) || 3)) })}
              />
              miles
            </span>
          </label>
        </div>
      )}
      {area?.kind === "bbox" && (
        <p className="hint">
          Searching the area shown on the map when you chose this.{" "}
          <button className="linkish" disabled={!viewBBox} onClick={() => viewBBox && setArea({ ...area, bbox: viewBBox })}>
            Use the current view
          </button>
        </p>
      )}
      {kind === "none" && !hasTarget && (
        <p className="hint">Add a place you need to get to above, or choose an area here, to search by neighbourhood alone.</p>
      )}
    </section>
  );
}
