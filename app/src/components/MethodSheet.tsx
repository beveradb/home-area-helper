import type { RegionManifest } from "@homearea/engine";
import { useEffect, useMemo, useState } from "react";
import { buildCriteria, scaleWords } from "../criteria";
import { loadMethodology } from "../methodology";
import { rankingLine } from "../methodology/ranking";
import { ownIndex, scaleParagraphs, travelParagraphs, walkabilityParagraphs } from "../methodology/shared";
import type { Methodology } from "../methodology/types";
import { type Sheet as SheetState, useApp } from "../state/store";
import { t } from "../words";
import { returnFocusTo, Sheet } from "./Sheet";

/** Only a whole https address becomes a link. */
const safeUrl = (u?: string): string | null => (typeof u === "string" && /^https:\/\/[^/]/i.test(u) ? u : null);

/** The neighbourhood score, in the region's own content. */
function Measure({ m, manifest }: { m: Methodology["measure"]; manifest: RegionManifest }) {
  return (
    <>
      <p>{m.summary}</p>
      <h4>{m.kind === "own" ? "Our own index" : "Why this measure"}</h4>
      {m.kind === "own" && ownIndex(manifest).map((p) => <p key={p}>{p}</p>)}
      <p>{m.why}</p>
      <h4>What goes in</h4>
      <ul className="method-list">
        {m.ingredients.map((i) => (
          <li key={i.name}>
            <b>{i.name}</b>: {i.what}
          </li>
        ))}
      </ul>
      <h4>How it’s combined</h4>
      <p>{m.combined}</p>
      <h4>What’s left out</h4>
      <p>{m.leftOut}</p>
      <h4>What an area is</h4>
      <p>{m.areas}</p>
      <h4>Who areas are compared with</h4>
      <p>{m.ranking.text}</p>
      <h4>Years</h4>
      <p>{m.years}</p>
      {m.checks && (
        <>
          <h4>How it was checked</h4>
          <p>{m.checks}</p>
        </>
      )}
      {m.limits.length > 0 && (
        <>
          <h4>Its limits</h4>
          <ul className="method-list">
            {m.limits.map((l) => (
              <li key={l}>{l}</li>
            ))}
          </ul>
        </>
      )}
      {m.sources.length > 0 && (
        <>
          <h4>Sources</h4>
          <ul className="sources">
            {m.sources.map((s) => {
              const url = safeUrl(s.url);
              return (
                <li key={s.name}>
                  {url ? (
                    <a href={url} target="_blank" rel="noopener noreferrer">
                      {s.name}
                    </a>
                  ) : (
                    s.name
                  )}
                  <span className="hint"> {s.publisher}</span>
                </li>
              );
            })}
          </ul>
        </>
      )}
    </>
  );
}

/**
 * "How the scores are made": the neighbourhood score, the 1 to 10 scale, walkability and travel
 * times, for someone who wants to know. A `modal` sheet (it isn't about the map). The region's own
 * content is loaded when the sheet opens (`methodology/index.ts`); the shared parts need none.
 */
export function MethodSheet({
  manifest,
  onClose,
  onSources,
  load = loadMethodology,
}: {
  manifest: RegionManifest;
  onClose(): void;
  /** opens How this works, where the region's sources are listed (for a region with no content) */
  onSources(): void;
  load?: (regionId: string, name: string) => Promise<Methodology | null>;
}) {
  const w = t(manifest.locale);
  const regions = useApp((s) => s.regions);
  const name = regions?.find((r) => r.id === manifest.id)?.name ?? manifest.name;
  // undefined while loading; null when the region has no content
  const [content, setContent] = useState<Methodology | null | undefined>(undefined);
  useEffect(() => {
    let live = true;
    setContent(undefined);
    load(manifest.id, name).then(
      (c) => live && setContent(c),
      () => live && setContent(null),
    );
    return () => {
      live = false;
    };
  }, [manifest.id, name, load]);

  const criteria = useMemo(() => buildCriteria(manifest), [manifest]);
  const score = criteria.find((c) => c.kind === "deprivation" && c.featured) ?? criteria.find((c) => c.kind === "deprivation");
  const ranking = rankingLine(manifest);
  const example = score?.levels.find((l) => l.value === 8);
  const hasScore = manifest.zones.indicators.length > 0;

  return (
    <Sheet title="How the scores are made" onClose={onClose} className="method">
      <p className="lede">
        What goes into the {w.neighbourhood} score{manifest.walkability ? ", walkability" : ""} and travel times in {name}, and how far to trust them.
      </p>
      {hasScore && (
        <section aria-labelledby="method-score">
          <h3 id="method-score">{content?.measure.title ?? score?.label ?? `The ${w.neighbourhood} score`}</h3>
          {content === undefined ? (
            <p className="hint" role="status">
              Loading…
            </p>
          ) : content ? (
            <Measure m={content.measure} manifest={manifest} />
          ) : (
            <>
              {score?.help && <p>{score.help}</p>}
              {manifest.zones.decileNote && <p>{manifest.zones.decileNote}</p>}
              <p>
                The full account of this measure couldn’t be loaded. Check your connection and open this again. Its sources are listed in{" "}
                <button className="link" onClick={onSources}>
                  How this works
                </button>
                .
              </p>
            </>
          )}
        </section>
      )}
      {hasScore && (
        <section aria-labelledby="method-scale">
          <h3 id="method-scale">What a score from 1 to 10 means</h3>
          {scaleParagraphs(manifest, scaleWords(manifest, score?.id), ranking).map((p) => (
            <p key={p}>{p}</p>
          ))}
          {example && (
            <p>
              The levels you choose use the same scale: “{example.label}” keeps the {w.neighbourhoods} scoring 8, 9 or 10.
            </p>
          )}
        </section>
      )}
      {manifest.walkability && (
        <section aria-labelledby="method-walk">
          <h3 id="method-walk">Walkability</h3>
          {walkabilityParagraphs(manifest).map((p) => (
            <p key={p}>{p}</p>
          ))}
        </section>
      )}
      <section aria-labelledby="method-travel">
        <h3 id="method-travel">Travel times</h3>
        {travelParagraphs(manifest).map((p) => (
          <p key={p}>{p}</p>
        ))}
        {content && (
          <>
            <h4>Roads and paths</h4>
            <p>{content.travel.roads}</p>
            <h4>{manifest.locale === "en-US" ? "Public transit" : "Public transport"}</h4>
            <p>{content.travel.publicTransport}</p>
          </>
        )}
      </section>
      {content?.search && (
        <section aria-labelledby="method-search">
          <h3 id="method-search">Finding places</h3>
          <p>{content.search}</p>
        </section>
      )}
    </Sheet>
  );
}

/** How this works, opened for the explainer's sources: the one it came from, or a new one that returns to where it came from. */
export function sourcesSheet(back: SheetState | undefined): SheetState {
  if (back?.kind === "info") return back;
  return back ? { kind: "info", back } : { kind: "info" };
}

/** The sheet as the app opens it: closing it returns to where it was opened from (`back`). */
export function MethodSheetFrom({ sheet, manifest }: { sheet: Extract<SheetState, { kind: "method" }>; manifest: RegionManifest }) {
  const openSheet = useApp((s) => s.openSheet);
  const close = () => {
    // back in the sheet it was opened from, the keyboard is where it left: on the way in here
    if (sheet.back) returnFocusTo("[data-opens-method]");
    openSheet(sheet.back ?? null);
  };
  // its sources are in How this works; closing that comes back to where the explainer was opened
  // from (the neighbourhood sheet), not to nothing, and the keyboard lands on the sources
  const sources = () => {
    returnFocusTo("#info-sources");
    openSheet(sourcesSheet(sheet.back));
  };
  return <MethodSheet manifest={manifest} onClose={close} onSources={sources} />;
}
