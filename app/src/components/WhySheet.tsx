import type { RegionManifest } from "@homearea/engine";
import { DECILE_COLOURS, WALK_COLOURS, WALK_SHADE } from "../map/style";
import { useApp } from "../state/store";
import { Sheet } from "./Sheet";

/** Explanatory map layers, each with its own key, off until asked for. */
export function WhySheet({ manifest, onClose }: { manifest: RegionManifest; onClose(): void }) {
  const why = useApp((s) => s.why);
  const setWhy = useApp((s) => s.setWhy);
  const result = useApp((s) => s.result);
  const choropleth = useApp((s) => s.choropleth);
  const setChoropleth = useApp((s) => s.setChoropleth);
  const hasReach = !!result?.targets.some((t) => Object.keys(t.modes).length);
  return (
    <Sheet title="Why these areas?" onClose={onClose} variant="edit" short>
      <p className="lede">The coloured areas are where you could live. Turn these on to see what shaped them.</p>
      <ul className="why-list">
        <li>
          <span className="key key-answer" aria-hidden />
          <span>Where you could live (always shown)</span>
        </li>
        {result?.excluded && (
        <li>
          <label className="check">
            <input type="checkbox" checked={why.excluded} onChange={(e) => setWhy({ excluded: e.target.checked })} />
            <span className="key key-excluded" aria-hidden />
            Ruled out by your neighbourhood choices
          </label>
        </li>
        )}
        {hasReach && (
        <li>
          <label className="check">
            <input type="checkbox" checked={why.reach} onChange={(e) => setWhy({ reach: e.target.checked })} />
            <span className="key key-reach" aria-hidden />
            How far you can travel in your time
          </label>
        </li>
        )}
        {result?.extent && (
        <li>
          <label className="check">
            <input type="checkbox" checked={why.extent} onChange={(e) => setWhy({ extent: e.target.checked })} />
            <span className="key key-extent" aria-hidden />
            Where you chose to look
          </label>
        </li>
        )}
      </ul>
      <label className="inline-field">
        Colour the whole map by
        <select value={choropleth ?? ""} onChange={(e) => setChoropleth(e.target.value || null)}>
          <option value="">Nothing</option>
          {manifest.walkability && <option value={WALK_SHADE}>Walkability</option>}
          {manifest.zones.indicators.map((i) => (
            <option key={i.id} value={i.id}>
              {i.label}
            </option>
          ))}
        </select>
      </label>
      {choropleth && (
        <div className="ramp">
          <span>{choropleth === WALK_SHADE ? "Car-dependent" : "Worst"}</span>
          <span className="bar" style={{ background: `linear-gradient(90deg, ${(choropleth === WALK_SHADE ? WALK_COLOURS : DECILE_COLOURS).join(", ")})` }} aria-hidden />
          <span>{choropleth === WALK_SHADE ? "Very walkable" : "Best"}</span>
        </div>
      )}
    </Sheet>
  );
}
