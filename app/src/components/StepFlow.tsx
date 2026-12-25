import type { RegionManifest } from "@homearea/engine";
import { browserTimeZone, guessRegion } from "../data/region";
import { EXAMPLES, exampleFor } from "../examples";
import NAMES from "../seo/names.json";
import { earlyRegion, isPending, readyToRun, stepCount, toExtent, useApp, useWords } from "../state/store";
import { splitAreas } from "./AreasView";
import { AreaEditor } from "./AreaEditor";
import { CommuteEditor } from "./CommuteEditor";
import { CompareTowns } from "../cities/CitiesView";
import { FIRST_QUESTION, KINDS } from "../firstScreen";
import { Icon } from "./Icon";
import { HowItWorks, Pitch } from "./Intro";
import { PlacesIndex } from "./PlacesIndex";
import { RegionAbout } from "./RegionAbout";
import { NeighbourhoodEditor } from "./NeighbourhoodEditor";
import { RegionStep } from "./RegionStep";


export function CombineChoice() {
  const combine = useApp((s) => s.search.combine);
  const setCombine = useApp((s) => s.setCombine);
  return (
    <fieldset className="level">
      <legend>Should homes be near all of these places, or any one of them?</legend>
      <div className="pills">
        <label className="pill">
          <input type="radio" name="combine" checked={combine === "all"} onChange={() => setCombine("all")} />
          <span>Near all of them</span>
        </label>
        <label className="pill">
          <input type="radio" name="combine" checked={combine === "any"} onChange={() => setCombine("any")} />
          <span>Near any of them</span>
        </label>
      </div>
    </fieldset>
  );
}

/**
 * The first-visit questions, one card at a time: three, or four when "Where are you looking?"
 * has to be asked first.
 */
export function StepFlow({ manifest }: { manifest: RegionManifest | null }) {
  const wizard = useApp((s) => s.wizard);
  const search = useApp((s) => s.search);
  const fallbackOk = useApp((s) => s.fallbackOk);
  const chooseKind = useApp((s) => s.chooseKind);
  const go = useApp((s) => s.wizardGo);
  const finish = useApp((s) => s.finishWizard);
  const addTarget = useApp((s) => s.addTarget);
  const loadExample = useApp((s) => s.loadExample);
  const pending = useApp(isPending);
  const running = useApp((s) => s.status === "running");
  const areas = useApp((s) => s.result?.areas);
  const w = useWords();
  const regionAsk = useApp((s) => s.regionAsk);
  const asking = !!regionAsk;
  const count = stepCount({ wizard, view: "search", regionAsk }) ?? { n: wizard.step, of: 3 };
  const { kind } = wizard;
  // while the region question is up, none of the three cards below it shows
  const step = asking ? 0 : wizard.step;
  const ready = readyToRun(search, fallbackOk);
  // the first screen always says what the site is: it's the home screen. The pitch is for the very
  // first question only ("Where are you looking?" when that's asked); once a country has been
  // chosen, How it works below step 1 covers the same ground (Andrew, 2026-12-09)
  const intro = asking || step === 1;
  const pitch = asking || (step === 1 && !wizard.region);
  const regions = useApp((s) => s.regions);
  const askRegion = useApp((s) => s.askRegion);
  // before its data has loaded, the region the address names (its pre-rendered page says it too)
  const early = useApp(earlyRegion);
  const regionName = useApp((s) => s.regions?.find((r) => r.id === s.regionId)?.name) ?? (early ? (NAMES as Record<string, string>)[early] : undefined);
  const showExample = useApp((s) => s.showExample);
  const base = useApp((s) => s.regionBase);
  // while the region is asked the example is the likeliest region's, and pressing it goes there
  const guess = asking && regions ? guessRegion(regions, browserTimeZone()) : null;
  // before the data is in, the address's region's example (as its pre-rendered page shows it)
  const example = guess ? EXAMPLES[guess] : manifest ? exampleFor(manifest) : early ? EXAMPLES[early] : undefined;
  const found = areas?.length ? splitAreas(areas).main.length : 0;
  // the button says what pressing it will show, and when the answer is still being worked out
  const showLabel = pending || running ? "Working it out…" : found ? `Show ${found} ${found === 1 ? "area" : "areas"}` : "Show my areas";
  const whyNot =
    kind === "none"
      ? toExtent(search.area)
        ? ""
        : "Choose a place to look around to continue."
      : search.targets.some((t) => !t.at)
        ? "Choose a place to continue."
        : "Choose how you’d travel to continue.";

  return (
    <div className="steps">
      {pitch && <Pitch />}
      {/* the other way in, before the questions: for people who don't know which town yet (Andrew, 2026-12-19) */}
      {step === 1 && manifest && <CompareTowns manifest={manifest} base={base} as="door" />}
      <div className="progress-row">
        <div className="progress" role="img" aria-label={`Step ${count.n} of ${count.of}`}>
          {Array.from({ length: count.of }, (_, i) => (
            <i key={i} className={i < count.n ? "on" : ""} />
          ))}
        </div>
        <span className="step-count" aria-hidden="true">
          {count.n} of {count.of}
        </span>
      </div>

      {asking && <RegionStep />}

      {step === 1 && (
        <section className="card">
          <h2>{FIRST_QUESTION.title}</h2>
          <p className="lede">{FIRST_QUESTION.lede}</p>
          {/* the region was decided without asking (remembered, or the address): say so, and how to change it */}
          {!wizard.region && regionName && ((regions?.length ?? 0) > 1 || early) && (
            <p className="hint where">
              Looking in {regionName}.{" "}
              <button className="link" onClick={() => regions && askRegion()}>
                Look somewhere else
              </button>
            </p>
          )}
          <div className="options">
            {KINDS.map((k) => (
              <button key={k.kind} className="option" onClick={() => chooseKind(k.kind)}>
                <span>
                  {k.label}
                  <small>{k.detail ?? w.placeKinds}</small>
                </span>
                <Icon name="next" />
              </button>
            ))}
          </div>
        </section>
      )}

      {intro && <HowItWorks />}

      {(step === 1 || guess) && example && (
        <button className="example" onClick={() => void (guess ? showExample(guess) : loadExample())}>
          <img src={example.image} alt="" width={640} height={360} loading="lazy" decoding="async" />
          <span>
            <b>See an example first</b>
            <small>{example.caption}</small>
          </span>
        </button>
      )}

      {/* last on the first screen: what the region's data is (and the text of its pre-rendered page) */}
      {step === 1 && manifest && <RegionAbout manifest={manifest} />}
      {intro && <PlacesIndex />}

      {step > 1 && !manifest && <p className="lede">Loading map data…</p>}

      {manifest && step === 2 && kind !== "none" && (
        <>
          {search.targets.map((t, i) => (
            <section key={t.id} className="card">
              {i === 0 && <h2>{kind === "many" ? "Where do you each need to get to?" : "Where is it, and how would you get there?"}</h2>}
              <CommuteEditor target={t} index={i} manifest={manifest} canRemove={kind === "many" && search.targets.length > 2} />
            </section>
          ))}
          {kind === "many" && (
            <section className="card">
              <CombineChoice />
              <button className="btn wide" onClick={addTarget}>
                <Icon name="plus" /> Add another place
              </button>
            </section>
          )}
        </>
      )}

      {manifest && step === 2 && kind === "none" && (
        <section className="card">
          <h2>Where would you like to look?</h2>
          <AreaEditor />
          <CompareTowns manifest={manifest} base={base} as="hint" />
        </section>
      )}

      {manifest && step === 3 && (
        <section className="card">
          <h2>What should the {w.neighbourhood} be like?</h2>
          <p className="lede">Leave anything on “Any” if you don’t mind.</p>
          <NeighbourhoodEditor manifest={manifest} />
        </section>
      )}

      {manifest && step > 1 && (
        <div className="step-nav sticky">
          {!ready && <p className="hint" id="why-not">{whyNot}</p>}
          <button className="btn primary wide" disabled={!ready} aria-describedby={ready ? undefined : "why-not"} onClick={() => (step === 2 ? go(3) : finish())}>
            {step === 2 ? "Next" : showLabel}
          </button>
        </div>
      )}
    </div>
  );
}
