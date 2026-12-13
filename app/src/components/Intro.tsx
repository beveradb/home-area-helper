import { HOW_IT_WORKS, PITCH } from "../intro";

/**
 * A first visit, above the first question: who the site is for and what it does, in the time
 * it takes to decide whether to stay. Not a step and not a card: the question below it is
 * still the one thing to press.
 */
export function Pitch() {
  return (
    <div className="pitch">
      <h2>
        <span>{PITCH.who}</span> <span>{PITCH.idea}</span>
      </h2>
      <p>{PITCH.how}</p>
      <p className="pitch-terms">{PITCH.terms}</p>
    </div>
  );
}

/** Below the first question: the journey in three steps. The numbers are ink: they report. */
export function HowItWorks() {
  return (
    <section className="how" aria-labelledby="how-title">
      <h2 id="how-title">How it works</h2>
      <ol>
        {HOW_IT_WORKS.map((s) => (
          <li key={s.title}>
            <b>{s.title}</b>
            <span>{s.detail}</span>
          </li>
        ))}
      </ol>
    </section>
  );
}
