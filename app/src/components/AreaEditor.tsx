import { useApp, useWords } from "../state/store";
import { distance } from "../words";
import { MAX_AREA_MILES } from "../state/url";
import { PlaceSearch } from "./PlaceSearch";

/** The label of an area taken from the map; any other is the name of the town it is. */
const MAP_VIEW = "the map view";
const MILES = [0.5, 1, 2, 3, 5, 10, 15, 25, 50];

/** Where to look: around a place, or the area the map shows. Needed when there's no commute. */
export function AreaEditor({ label = "Which town or area do you want to look in?" }: { label?: string }) {
  const area = useApp((s) => s.search.area);
  const setArea = useApp((s) => s.setArea);
  const setActive = useApp((s) => s.setActive);
  const viewBBox = useApp((s) => s.viewBBox);
  const hasTarget = useApp((s) => s.search.targets.some((t) => t.at));
  const imperial = useApp((s) => s.manifest?.units !== "metric");
  const w = useWords();
  // during the questions a phone shows no map, so "the area shown on the map" means nothing there
  const inQuestions = useApp((s) => s.wizard.active && s.view === "search");
  const circle = area?.kind === "circle" ? area : null;
  const choices = [...new Set([...MILES, ...(circle ? [circle.miles] : [])])].filter((m) => m <= MAX_AREA_MILES).sort((a, b) => a - b);

  if (area?.kind === "bbox")
    return (
      <section className="editor" aria-label="Where to look">
        <p className="field-label">Looking in {area.label && area.label !== MAP_VIEW ? area.label : "the area the map showed"}</p>
        <div className="btn-row">
          <button className="btn" disabled={!viewBBox} onClick={() => viewBBox && setArea({ ...area, label: MAP_VIEW, bbox: viewBBox })}>
            Use the map as it is now
          </button>
          <button className="btn" onClick={() => setArea({ kind: "circle", label: "", at: null, miles: 3 })}>
            Choose a place instead
          </button>
        </div>
      </section>
    );

  const a = circle ?? { kind: "circle" as const, label: "", at: null, miles: 3 };
  return (
    <section className="editor" aria-label="Where to look">
      <PlaceSearch
        label={label}
        value={a.label}
        placed={!!a.at}
        placeholder={w.areaPlaceholder}
        onPick={(r) => setArea({ ...a, label: r.label, at: r.at })}
        role="area"
        onFocus={() => setActive(null)}
        hint="A town you’re considering, for example."
        mapHint="You can also click the map."
      />
      <label className="inline-field">
        How far around it?
        <select value={a.miles} onChange={(e) => setArea({ ...a, miles: Number(e.target.value) })}>
          {choices.map((m) => (
            <option key={m} value={m}>
              Within {distance(m, imperial)}
            </option>
          ))}
        </select>
      </label>
      <div className="btn-row">
        <button className={inQuestions ? "btn desk-only" : "btn"} disabled={!viewBBox} onClick={() => viewBBox && setArea({ kind: "bbox", label: MAP_VIEW, bbox: viewBBox })}>
          Use the area shown on the map
        </button>
        {hasTarget && area && (
          <button className="btn" onClick={() => setArea(null)}>
            Don’t limit to an area
          </button>
        )}
      </div>
    </section>
  );
}
