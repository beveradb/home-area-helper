import type { RegionManifest } from "@homearea/engine";
import { Fragment, useId, useMemo } from "react";
import { buildCriteria, type Criterion, getLevel, levelLabel, levelsFor, withLevel } from "../criteria";
import { rankedInParts, rankingLine } from "../methodology/ranking";
import { useApp } from "../state/store";
import { noFilters } from "../state/types";
import { cap, t } from "../words";

function LevelPicker({ criterion }: { criterion: Criterion }) {
  const filters = useApp((s) => s.search.filters);
  const setFilters = useApp((s) => s.setFilters);
  const name = useId();
  const value = getLevel(filters, criterion);
  return (
    <fieldset className="level scale-field" aria-labelledby={`${name}-l`}>
      <div className="scale-head">
        <span id={`${name}-l`}>{criterion.label}</span>
        <span className="chosen">{levelLabel(criterion, value)}</span>
      </div>
      <div className="scale">
        {levelsFor(criterion, value).map((l) => (
          <label key={l.value} className="cell">
            <input type="radio" name={name} aria-label={l.label} checked={value === l.value} onChange={() => setFilters(withLevel(filters, criterion, l.value))} />
            <span aria-hidden>{l.short}</span>
          </label>
        ))}
      </div>
      <p className="ends" aria-hidden>
        <span>{criterion.ends[0]}</span>
        <span>{criterion.ends[1]}</span>
      </p>
      {criterion.help && <p className="hint">{criterion.help}</p>}
      {criterion.missingIn.length > 0 && value > 0 && (
        <p className="hint warn">Not published for {criterion.missingIn.join(" or ")}, so areas there are left out.</p>
      )}
      {criterion.coverageNote && value > 0 && <p className="hint">{criterion.coverageNote}</p>}
      {criterion.caution && value > 0 && <p className="hint">{criterion.caution}</p>}
    </fieldset>
  );
}

/** Neighbourhood criteria for the whole search: a few up front, the rest behind "More detail". */
export function NeighbourhoodEditor({ manifest }: { manifest: RegionManifest }) {
  const filters = useApp((s) => s.search.filters);
  const criteria = useMemo(() => buildCriteria(manifest), [manifest]);
  const featured = criteria.filter((c) => c.featured);
  const rest = criteria.filter((c) => !c.featured);
  // whom areas are compared with, where the score is chosen, and the way to how it's made
  const openSheet = useApp((s) => s.openSheet);
  // said under the main score, so it's read where the score is chosen
  const rankedAfter = featured.find((c) => c.kind === "deprivation");
  // not twice: a measure whose own help already says whom areas are compared with (South Carolina's
  // "Areas are compared with the rest of South Carolina") keeps only the way to how it's made, unless
  // the region is ranked in parts, where the consequence across a border is the point
  const sayRanking = !(rankedAfter?.help && /\bcompared with\b/i.test(rankedAfter.help) && !rankedInParts(manifest.id, manifest));
  const ranking = sayRanking ? rankingLine(manifest) : null;
  const rankingNote = (ranking || rankedAfter) && (
    <div className="ranking">
      {ranking && <p className="hint">{ranking}</p>}
      {/* from the edit sheet, closing the explainer comes back to it; from the question, to the question */}
      <button className="link" data-opens-method onClick={() => openSheet({ kind: "method", back: useApp.getState().sheet ?? undefined })}>
        How is this score made?
      </button>
    </div>
  );
  const restOn = rest.filter((c) => getLevel(filters, c) > 0).length;
  const anyOn = criteria.some((c) => getLevel(filters, c) > 0);
  const setFilters = useApp((s) => s.setFilters);
  return (
    <section className="editor" aria-label={cap(t(manifest.locale).neighbourhood)}>
      {featured.map((c) => (
        <Fragment key={c.id}>
          <LevelPicker criterion={c} />
          {c === rankedAfter && rankingNote}
        </Fragment>
      ))}
      {!rankedAfter && rankingNote}
      {rest.length > 0 && (
        <details className="more" open={restOn > 0 || undefined}>
          <summary>More detail{restOn ? ` (${restOn} set)` : ""}</summary>
          {rest.map((c) => (
            <LevelPicker key={c.id} criterion={c} />
          ))}
        </details>
      )}
      {/* changing your mind about all of it at once, with Undo in case that was a slip */}
      {anyOn && (
        <button
          className="btn"
          onClick={() => {
            const before = filters;
            setFilters(noFilters());
            useApp.setState({ notice: { text: `${cap(t(manifest.locale).neighbourhood)} set back to Any.`, undo: () => useApp.setState((s) => ({ search: { ...s.search, filters: before }, notice: null })) } });
          }}
        >
          Set all back to Any
        </button>
      )}
    </section>
  );
}
