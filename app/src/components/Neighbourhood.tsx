import type { RegionManifest } from "@homearea/engine";
import { useState } from "react";
import { useApp } from "../state/store";

export function decileText(v: number): string {
  if (v <= 1) return "Any";
  return `Least deprived ${(11 - v) * 10}%`;
}

/** Walk Score-style bands, so a threshold reads the way people expect. */
export function walkText(v: number): string {
  if (v <= 0) return "Any";
  if (v >= 90) return `${v}+ · walker's paradise`;
  if (v >= 70) return `${v}+ · very walkable`;
  if (v >= 50) return `${v}+ · somewhat walkable`;
  return `${v}+ · mostly car-dependent`;
}

export const WALK_CHOICES = [0, 30, 50, 60, 70, 80, 90];

function Walkability({ manifest }: { manifest: RegionManifest }) {
  const v = useApp((s) => s.search.filters.walkability);
  const setWalkability = useApp((s) => s.setWalkability);
  if (!manifest.walkability) return null;
  return (
    <div className="filter-row">
      <div className="filter-head">
        <label htmlFor="f-walkability">Walkability</label>
        <output htmlFor="f-walkability" className={v > 0 ? "on" : ""}>
          {walkText(v)}
        </output>
      </div>
      <input
        id="f-walkability"
        type="range"
        min={0}
        max={WALK_CHOICES.length - 1}
        step={1}
        value={Math.max(0, WALK_CHOICES.indexOf(v))}
        aria-valuetext={walkText(v)}
        onChange={(e) => setWalkability(WALK_CHOICES[Number(e.target.value)] ?? 0)}
      />
      <p className="hint">How many everyday places (shops, food, cafés, parks, schools) are a short walk away, scored 0–100 like Walk Score.</p>
    </div>
  );
}

function Deprivation({ manifest }: { manifest: RegionManifest }) {
  const filters = useApp((s) => s.search.filters.deprivation);
  const setFilter = useApp((s) => s.setFilter);
  const nations = Object.keys(manifest.zones.nations);
  return (
    <>
      {manifest.zones.indicators.map((ind) => {
        const v = filters[ind.id] ?? 0;
        const missing = nations.filter((n) => !ind.nations[n]).map((n) => manifest.zones.nations[n].name);
        const id = `f-${ind.id}`;
        return (
          <div key={ind.id} className="filter-row">
            <div className="filter-head">
              <label htmlFor={id}>{ind.label}</label>
              <output htmlFor={id} className={v > 1 ? "on" : ""}>
                {decileText(v)}
              </output>
            </div>
            <input
              id={id}
              type="range"
              min={1}
              max={10}
              step={1}
              value={Math.max(1, v)}
              aria-valuetext={decileText(v)}
              // decile 1 lets every area through, so it means "off" (and doesn't exclude
              // nations that don't publish this indicator)
              onChange={(e) => {
                const n = Number(e.target.value);
                setFilter(ind.id, n <= 1 ? 0 : n);
              }}
            />
            {missing.length > 0 && v > 1 && (
              <p className="hint warn">Not published for {missing.join(" or ")}: areas there are excluded by this filter.</p>
            )}
          </div>
        );
      })}
      <p className="hint">{manifest.zones.decileNote}</p>
    </>
  );
}

/** Neighbourhood criteria for the whole search, independent of any commute. */
export function Neighbourhood({ manifest }: { manifest: RegionManifest }) {
  const f = useApp((s) => s.search.filters);
  const on = Object.values(f.deprivation).filter((v) => v > 1).length + (f.walkability > 0 ? 1 : 0);
  const [open, setOpen] = useState(true);
  return (
    <section className="criteria" aria-label="Neighbourhood">
      <button className="disclosure" aria-expanded={open} onClick={() => setOpen((s) => !s)}>
        Neighbourhood filters{on ? ` (${on} on)` : ""}
      </button>
      {open && (
        <div className="filters">
          <Walkability manifest={manifest} />
          <Deprivation manifest={manifest} />
        </div>
      )}
    </section>
  );
}
