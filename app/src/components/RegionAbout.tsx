import type { RegionManifest } from "@homearea/engine";
import { useEffect, useState } from "react";
import { loadMethodology } from "../methodology";
import type { Methodology } from "../methodology/types";
import { type About, aboutRegion, factsOf } from "../seo/about";
import { useApp } from "../state/store";

/**
 * "About the data in <region>", at the foot of the region's first screen: plain words, not a card.
 * The same markup is in the region's pre-rendered page (`seo/page.tsx`), before the app starts.
 * `onMore` opens the full explainer; without it (the pre-rendered page) the button does nothing yet.
 */
export function RegionAboutView({ about, onMore }: { about: About; onMore?: () => void }) {
  return (
    <section className="about" aria-labelledby="about-title">
      <h2 id="about-title">{about.heading}</h2>
      <dl>
        {about.parts.map((p) => (
          <div key={p.label}>
            <dt>{p.label}</dt>
            <dd>{p.text}</dd>
          </div>
        ))}
      </dl>
      <button type="button" className="link" onClick={onMore}>
        How the scores are made
      </button>
    </section>
  );
}

/** The app's copy: the explainer's words are loaded with it (its own chunk), the rest is the manifest's. */
export function RegionAbout({ manifest }: { manifest: RegionManifest }) {
  const openSheet = useApp((s) => s.openSheet);
  const [method, setMethod] = useState<{ id: string; m: Methodology | null } | null>(null);
  useEffect(() => {
    let live = true;
    void loadMethodology(manifest.id, manifest.name).then((m) => live && setMethod({ id: manifest.id, m }));
    return () => {
      live = false;
    };
  }, [manifest.id, manifest.name]);
  // wait for the explainer, so the block appears once, whole, rather than growing
  if (method?.id !== manifest.id) return null;
  return <RegionAboutView about={aboutRegion(factsOf(manifest), method.m)} onMore={() => openSheet({ kind: "method" })} />;
}
