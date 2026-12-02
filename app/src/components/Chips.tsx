import type { RegionManifest } from "@homearea/engine";
import { useMemo } from "react";
import { buildCriteria } from "../criteria";
import { useApp } from "../state/store";
import { areaChip, neighbourhoodChip, targetChip } from "../words";
import { Icon } from "./Icon";

/** The search as a row of chips above the map; each opens its own editor. */
export function Chips({ manifest }: { manifest: RegionManifest }) {
  const search = useApp((s) => s.search);
  const openSheet = useApp((s) => s.openSheet);
  const addTarget = useApp((s) => s.addTarget);
  const setArea = useApp((s) => s.setArea);
  const criteria = useMemo(() => buildCriteria(manifest), [manifest]);
  const imperial = manifest.units === "imperial";
  return (
    <ul className="chips" aria-label="Your search">
      {search.targets
        .filter((t) => t.at)
        .map((t) => (
          <li key={t.id}>
            <button className="chip" onClick={() => openSheet({ kind: "target", id: t.id })}>
              <span className="chip-text">{targetChip(t, manifest)}</span>
            </button>
          </li>
        ))}
      {search.area && (
        <li>
          <button className="chip" onClick={() => openSheet({ kind: "area" })}>
            <span className="chip-text">{areaChip(search.area, imperial)}</span>
          </button>
        </li>
      )}
      <li>
        <button className="chip" onClick={() => openSheet({ kind: "neighbourhood" })}>
          {neighbourhoodChip(search.filters, criteria, manifest.locale)}
        </button>
      </li>
      <li className="adds">
        <button
          className="chip add"
          onClick={() => {
            addTarget();
            const t = useApp.getState().search.targets.at(-1)!;
            openSheet({ kind: "target", id: t.id });
          }}
        >
          <Icon name="plus" size={18} /> Place
        </button>
        {!search.area && (
          <button
            className="chip add"
            onClick={() => {
              setArea({ kind: "circle", label: "", at: null, miles: 3 });
              openSheet({ kind: "area" });
            }}
          >
            <Icon name="plus" size={18} /> Area
          </button>
        )}
      </li>
    </ul>
  );
}
