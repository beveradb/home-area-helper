import type { RegionManifest } from "@homearea/engine";
import type { CSSProperties } from "react";
import { scaleWords } from "../criteria";
import { rankingLine } from "../methodology/ranking";
import { hasOutline } from "../map/regionOutline";
import { howItsMade, reachLayers } from "../map/whyLayers";
import { DECILE_COLOURS, WALK_COLOURS, WALK_SHADE } from "../map/colours";
import { resultQuery, useApp } from "../state/store";
import { areaChip, cap, t } from "../words";
import { Icon } from "./Icon";
import { Sheet } from "./Sheet";

/**
 * What shaped the answer. Opening this turns every layer on (store.openSheet): each way of
 * travelling in its own colour, what was ruled out, the edge of the search, with the answer
 * see-through on top. Closing it leaves the answer alone again.
 */
export function WhySheet({ manifest, onClose }: { manifest: RegionManifest; onClose(): void }) {
  const why = useApp((s) => s.why);
  const setWhy = useApp((s) => s.setWhy);
  const result = useApp((s) => s.result);
  const search = useApp((s) => s.search);
  const resultFor = useApp((s) => s.resultFor);
  const choropleth = useApp((s) => s.choropleth);
  const setChoropleth = useApp((s) => s.setChoropleth);
  const openSheet = useApp((s) => s.openSheet);
  const w = t(manifest.locale);
  // the two ends of the ramp in the region's words for that measure
  const ends = choropleth === WALK_SHADE ? ["Car-dependent", "Very walkable"] : scaleWords(manifest, choropleth ?? undefined);
  const reach = reachLayers(result, resultQuery({ resultFor, search }), manifest);
  const made = result ? howItsMade(result, reach, search.combine, w.neighbourhood) : "";
  const toggleReach = (key: string, on: boolean) => setWhy({ hiddenReach: on ? why.hiddenReach.filter((k) => k !== key) : [...why.hiddenReach, key] });
  return (
    <Sheet title="Why these areas?" onClose={onClose} variant="edit" short>
      <p className="lede">The {w.coloured} areas are where you could live{made ? `: ${made}` : ""}.</p>
      <ul className="why-list">
        <li>
          <span className="key key-answer" aria-hidden />
          <span>Where you could live (always shown)</span>
        </li>
        {reach.map((l) => (
          <li key={l.key}>
            <label className="check">
              <input type="checkbox" checked={!why.hiddenReach.includes(l.key)} onChange={(e) => toggleReach(l.key, e.target.checked)} />
              <span className="key key-reach" style={{ "--c": l.colour } as CSSProperties} aria-hidden />
              {l.label}
            </label>
          </li>
        ))}
        {result?.excluded && (
        <li>
          <label className="check">
            <input type="checkbox" checked={why.excluded} onChange={(e) => setWhy({ excluded: e.target.checked })} />
            <span className="key key-excluded" aria-hidden />
            Ruled out by your {w.neighbourhood} choices
          </label>
        </li>
        )}
        {result?.extent && search.area && (
        <li>
          <label className="check">
            <input type="checkbox" checked={why.extent} onChange={(e) => setWhy({ extent: e.target.checked })} />
            <span className="key key-extent" aria-hidden />
            {areaChip(search.area, manifest.units === "imperial")}
          </label>
        </li>
        )}
        {hasOutline(manifest.id) && (
          <li className="why-note">
            <span className="key key-region" aria-hidden />
            <span>{manifest.name} itself, when zoomed out. The map reaches a little past it</span>
          </li>
        )}
      </ul>
      <label className="inline-field">
        {cap(w.colour)} the whole map by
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
      <div className="why-check">
        <p className="hint">Wondering why somewhere isn’t in? Tap it on the map, or look it up.</p>
        <button className="btn" onClick={() => openSheet({ kind: "check" })}>
          <Icon name="search" size={18} /> Check a place
        </button>
      </div>
      {choropleth && (
        <div className="ramp">
          <span>{ends[0]}</span>
          <span className="bar" style={{ background: `linear-gradient(90deg, ${(choropleth === WALK_SHADE ? WALK_COLOURS : DECILE_COLOURS).join(", ")})` }} aria-hidden />
          <span>{ends[1]}</span>
        </div>
      )}
      {/* a measure's key says whom its areas are compared with, as where the score is chosen */}
      {choropleth && choropleth !== WALK_SHADE && rankingLine(manifest) && <p className="hint">{rankingLine(manifest)}</p>}
    </Sheet>
  );
}
