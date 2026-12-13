import { roughLink } from "@homearea/engine";
import { useMemo } from "react";
import { useApp } from "../state/store";
import { Icon } from "./Icon";
import { track } from "../analytics";
import { ReportLink } from "../feedback/ReportLink";

/**
 * What the Homes sheet says when we can't show homes ourselves, for any region (Andrew, 2026-12-06):
 * - `none`: the region has no source of listings we can fetch from yet (a new region ships with
 *   this until one is found; docs/DATA-SOURCES.md, "Homes for a new region").
 * - `failed`: the region normally has homes, but the listings service or its sources aren't
 *   answering (blocked, a scraper broken, the service down).
 * Either way: a plain apology, the address to send a source to, and the region's rough links
 * (a circle or box around the area, `manifest.homeLinks`), said honestly to lose the area's shape.
 */
export function HomesFallback({ reason, index }: { reason: "none" | "failed"; index: number }) {
  const region = useApp((s) => s.manifest?.name) ?? "this region";
  const templates = useApp((s) => s.manifest?.homeLinks);
  const rings = useApp((s) => s.result?.result.coordinates[index]);
  const links = useMemo(() => (rings && templates ? templates.map((t) => ({ ...t, url: roughLink(t.url, rings) })) : []), [rings, templates]);
  return (
    <div className="homes-fallback" role="note">
      {reason === "none" ? (
        <>
          <h3>Sorry: no homes to show here yet</h3>
          <p>
            We looked for property listings in {region} that this site could fetch and show on the map, and haven’t found a source we can use yet. If you know
            of one worth trying (a listings site, an API or open data), please tell us.
          </p>
        </>
      ) : (
        <>
          <h3>Sorry: we can’t fetch homes right now</h3>
          <p>
            The sites we get listings from aren’t answering us at the moment (they may have changed, or be turning us away for a while). Everything else on
            this site still works. If you know of another source worth trying, please tell us.
          </p>
        </>
      )}
      {/* a control of its own: 44 px, like every other (app/e2e/mobile.spec.ts) */}
      {reason === "none" ? (
        <ReportLink className="btn wide" label="Suggest a source" page="homes" start="idea" doing="Homes: no source for this region yet" />
      ) : (
        <ReportLink className="btn wide" label="Report a problem" page="homes" doing="Homes: the listings sites aren’t answering" />
      )}
      {links.length > 0 && (
        <>
          <p className="hint">
            In the meantime, these search a {links.every((l) => l.shape === "box") ? "box" : "circle"} around this area on property sites. They can’t follow
            the area’s shape, which rather defeats the point of this site, but they’re a start.
          </p>
          <div className="portal-row">
            {links.map((l) => (
              <a key={l.name} className="btn wide" href={l.url} target="_blank" rel="noopener noreferrer" onClick={() => track("portal", useApp.getState().regionId)}>
                {l.name} <Icon name="out" size={18} />
              </a>
            ))}
          </div>
        </>
      )}
    </div>
  );
}
