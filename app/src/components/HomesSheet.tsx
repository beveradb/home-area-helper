import { FilterPanel, FoldedFilters } from "../homes/FilterPanel";
import { rightmoveOnly, sourceFor } from "../homes/filters";
import { areaLinks, HONOURS_HOLES, type PortalId } from "@homearea/engine";
import { useMemo } from "react";
import { useApp } from "../state/store";
import { usePhone } from "../usePhone";
import { areaSize, homesIn } from "../words";
import { HomesFallback } from "./HomesFallback";
import { Icon } from "./Icon";
import { Sheet } from "./Sheet";
import { track } from "../analytics";
import { andList, PORTAL_NAMES, portalNames } from "../portalNames";

/** "Zoopla and OnTheMarket", "Funda" */
const names = (ids: PortalId[]) => andList(portalNames(ids));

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
            <a key={l.portal} className="btn primary wide" href={l.url} target="_blank" rel="noopener noreferrer" onClick={() => track("portal", useApp.getState().regionId)}>
              {PORTAL_NAMES[l.portal]} <Icon name="out" size={18} />
            </a>
          ))}
        </div>
      ) : (
        <p className="hint warn">This area’s outline is too intricate to send to a property site. Loosen the search a little to smooth it.</p>
      )}
      {/* filters only Rightmove's link carries: said where Rightmove is offered beside sites that can't */}
      {gaps.length > 0 && links.some((l) => l.portal === "rightmove") && links.length > 1 && (
        <p className="hint warn">
          {names(links.filter((l) => l.portal !== "rightmove").map((l) => l.portal))} can’t take {gaps.length === 1 ? "this filter" : "these filters"}: {gaps.join(", ")}. Their results may include homes {gaps.length === 1 ? "it" : "they"} would leave out.
        </p>
      )}
      <p className="hint">Each opens that site’s map search with this area drawn in. Save the search there to get alerts for new listings.</p>
      {holes && links.some((l) => !HONOURS_HOLES[l.portal]) && (
        <p className="hint warn">
          This area has patches cut out of it.{" "}
          {links.some((l) => HONOURS_HOLES[l.portal]) ? `${names(links.filter((l) => HONOURS_HOLES[l.portal]).map((l) => l.portal))} leave them out; ` : ""}
          {names(links.filter((l) => !HONOURS_HOLES[l.portal]).map((l) => l.portal))} can’t, so {links.filter((l) => !HONOURS_HOLES[l.portal]).length > 1 ? "their" : "its"} results may include them.
        </p>
      )}
    </>
  );
}

/**
 * Homes in one area, for a region without the listings service: what you're looking for (asked
 * once, remembered), then the portal links. A region with no portal either (a new region before a
 * listings source is found) says so and offers its rough links (`HomesFallback`).
 */
export function HomesSheet({ index, onClose }: { index: number; onClose(): void }) {
  const name = useApp((s) => s.areaNames[index]) ?? "this area";
  const prefs = useApp((s) => s.search.prefs);
  const manifest = useApp((s) => s.manifest);
  const hasPortals = (manifest?.portals?.length ?? 0) > 0;
  const phone = usePhone();
  const source = manifest ? sourceFor(manifest) : null;
  return (
    <Sheet title={homesIn(name)} onClose={onClose}>
      {hasPortals && phone ? (
        // the property sites first, as Show homes is elsewhere: they were below the fold (2026-12-25)
        <>
          <FilterPanel prefs={prefs} source={source} part="channel" />
          <FoldedFilters prefs={prefs} source={source} />
          <PortalLinks index={index} />
        </>
      ) : hasPortals ? (
        <>
          <FilterPanel prefs={prefs} source={source} />
          <PortalLinks index={index} />
        </>
      ) : (
        <HomesFallback reason="none" index={index} />
      )}
    </Sheet>
  );
}
