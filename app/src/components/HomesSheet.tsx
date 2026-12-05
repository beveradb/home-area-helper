import { FilterPanel } from "../homes/FilterPanel";
import { rightmoveOnly, sourceFor } from "../homes/filters";
import { areaLinks, HONOURS_HOLES, type PortalId } from "@homearea/engine";
import { useMemo } from "react";
import { useApp } from "../state/store";
import { areaSize, homesIn } from "../words";
import { Icon } from "./Icon";
import { Sheet } from "./Sheet";

const PORTAL_NAMES: Record<PortalId, string> = { zoopla: "Zoopla", rightmove: "Rightmove", onthemarket: "OnTheMarket" };

/** The property sites an area can be handed to, with its outline drawn in. */
export function PortalLinks({ index }: { index: number }) {
  const rings = useApp((s) => s.result?.result.coordinates[index]);
  const prefs = useApp((s) => s.search.prefs);
  // the manifest lists portal ids as plain strings; ids without a builder yield no link
  const portals = useApp((s) => s.manifest?.portals) as PortalId[] | undefined;
  const links = useMemo(() => (rings ? areaLinks(rings, prefs, portals) : []), [rings, prefs, portals]);
  const gaps = rightmoveOnly(prefs);
  const holes = (rings?.length ?? 0) > 1;
  const size = useApp((s) => s.result?.areas.find((a) => a.index === index)?.areaKm2);
  const imperial = useApp((s) => s.manifest?.units === "imperial");
  return (
    <>
      <h3>Search this area{size ? ` (${areaSize(size, imperial)})` : ""} on</h3>
      {links.length ? (
        <div className="portal-row">
          {links.map((l) => (
            <a key={l.portal} className="btn primary wide" href={l.url} target="_blank" rel="noopener noreferrer">
              {PORTAL_NAMES[l.portal]} <Icon name="out" size={18} />
            </a>
          ))}
        </div>
      ) : (
        <p className="hint warn">This area’s outline is too intricate to send to a property site. Loosen the search a little to smooth it.</p>
      )}
      {gaps.length > 0 && links.length > 1 && (
        <p className="hint warn">
          Zoopla and OnTheMarket can’t take {gaps.length === 1 ? "this filter" : "these filters"}: {gaps.join(", ")}. Their results may include homes {gaps.length === 1 ? "it" : "they"} would leave out.
        </p>
      )}
      <p className="hint">Each opens that site’s map search with this area drawn in. Save the search there to get alerts for new listings.</p>
      {holes && links.some((l) => !HONOURS_HOLES[l.portal]) && (
        <p className="hint warn">This area has patches cut out of it. Zoopla and OnTheMarket leave them out; Rightmove can’t, so its results may include them.</p>
      )}
    </>
  );
}

/** Homes in one area: what you're looking for (asked once, remembered), then the portal links. */
export function HomesSheet({ index, onClose }: { index: number; onClose(): void }) {
  const name = useApp((s) => s.areaNames[index]) ?? "this area";
  const prefs = useApp((s) => s.search.prefs);
  const manifest = useApp((s) => s.manifest);
  return (
    <Sheet title={homesIn(name)} onClose={onClose}>
      <FilterPanel prefs={prefs} source={manifest ? sourceFor(manifest) : null} />
      <PortalLinks index={index} />
    </Sheet>
  );
}
