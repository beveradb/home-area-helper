/**
 * Each region's own page (`/gb`, `/us/sc`…), written at build time into `dist/<path>.html`
 * (`dist/gb.html`) by `scripts/prerender.mjs` from this module (built for Node with `vite build --ssr`). A page is
 * the app's `index.html` with the region's own head (title, description, address, share picture,
 * structured data) and, inside `#root`, the region's first screen as the app draws it, with the
 * "About the data" text at its foot. Search engines and link previews read it without running
 * anything; for a person the app starts on top of it as before (React replaces `#root`'s
 * contents when it mounts), and since the markup is the first screen's own, nothing jumps.
 *
 * Keep the markup in step with the app's first screen: App.tsx (header, panel, tabs) and
 * StepFlow.tsx (step 1). The e2e test `region-pages.spec.ts` compares the two.
 */

import { renderToStaticMarkup } from "react-dom/server";
import { REGIONS } from "../config";
import { EXAMPLES } from "../examples";
import { FIRST_QUESTION, KINDS, TABS } from "../firstScreen";
import { PITCH } from "../intro";
import { loadMethodology } from "../methodology";
import { SITE } from "../sitemap";
import { t } from "../words";
import { Flag } from "../components/Flag";
import { Icon } from "../components/Icon";
import { HowItWorks, Pitch } from "../components/Intro";
import { PlacesIndex } from "../components/PlacesIndex";
import { RegionAboutView } from "../components/RegionAbout";
import { type About, aboutRegion, inName, type RegionFacts } from "./about";
import snapshot from "./regions.json";

const FACTS = snapshot as Record<string, RegionFacts>;

export interface RegionPage {
  id: string;
  /** "/gb", "/us/sc" */
  path: string;
  /** what goes between the head's page markers in index.html */
  head: string;
  /** what goes inside #root */
  body: string;
  /** the page's language: "en-GB", "en-US" */
  lang: string;
  /** the share picture's address on the site ("/assets/example-gb-….jpg"), to check it was built */
  image: string;
}

const esc = (s: string) => s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");

/** "Find the right area to rent or buy in Great Britain" */
export const pageTitle = (name: string) => `Find the right area to rent or buy in ${inName(name)}`;

export function pageDescription(f: RegionFacts): string {
  return `Looking for a place to rent or buy in ${inName(f.name)}? Say where you need to get to and what you want nearby, and the map shows every area that fits, with the homes in each. ${PITCH.terms.replace(/\.$/, "")}.`;
}

/** The head of the site's own home page: index.html carries it, and a region page swaps in its own. */
export function headTags(p: { url: string; title: string; ogTitle: string; description: string; image: string; imageAlt: string; crumbs: { name: string; url: string }[] }): string {
  const app = {
    "@context": "https://schema.org",
    "@type": "WebApplication",
    name: "Home Area Helper",
    url: p.url,
    description: p.description,
    applicationCategory: "LifestyleApplication",
    operatingSystem: "Any (in a web browser)",
    isAccessibleForFree: true,
    offers: { "@type": "Offer", price: "0" },
  };
  const crumbs = {
    "@context": "https://schema.org",
    "@type": "BreadcrumbList",
    itemListElement: p.crumbs.map((c, i) => ({ "@type": "ListItem", position: i + 1, name: c.name, item: c.url })),
  };
  // "<" can't close the script early when escaped this way
  const ld = (o: object) => `<script type="application/ld+json">${JSON.stringify(o).replace(/</g, "\\u003c")}</script>`;
  return [
    `<title>${esc(p.title)}</title>`,
    `<meta name="description" content="${esc(p.description)}" />`,
    `<link rel="canonical" href="${esc(p.url)}" />`,
    `<meta property="og:url" content="${esc(p.url)}" />`,
    `<meta property="og:title" content="${esc(p.ogTitle)}" />`,
    `<meta property="og:description" content="${esc(p.description)}" />`,
    `<meta property="og:image" content="${esc(p.image)}" />`,
    `<meta property="og:image:alt" content="${esc(p.imageAlt)}" />`,
    ld(app),
    ...(p.crumbs.length > 1 ? [ld(crumbs)] : []),
  ]
    .map((l) => `    ${l}`)
    .join("\n");
}

/** The region's first screen, as App.tsx and StepFlow.tsx draw it once the region has loaded. */
export function FirstScreen({ id, facts, about }: { id: string; facts: RegionFacts; about: About }) {
  const example = EXAMPLES[id];
  const w = t(facts.locale);
  return (
    <div className="shell" data-view="search">
      <header className="top">
        <h1>Home Area Helper</h1>
        <button className="region-pill" aria-label={`Showing ${facts.name}. Change where you’re looking`}>
          <Flag region={id} width={21} />
          <span>{facts.name}</span>
          <Icon name="down" size={18} />
        </button>
        <button className="icon-btn" aria-label="How this works">
          <Icon name="info" />
        </button>
      </header>
      <main className="map-wrap" />
      <div className="panel">
        <div className="steps">
          <Pitch />
          <div className="progress-row">
            <div className="progress" role="img" aria-label="Step 1 of 3">
              <i className="on" />
              <i className="" />
              <i className="" />
            </div>
            <span className="step-count" aria-hidden="true">
              1 of 3
            </span>
          </div>
          <section className="card">
            <h2>{FIRST_QUESTION.title}</h2>
            <p className="lede">{FIRST_QUESTION.lede}</p>
            <p className="hint where">
              Looking in {facts.name}. <button className="link">Look somewhere else</button>
            </p>
            <div className="options">
              {KINDS.map((k) => (
                <button key={k.kind} className="option">
                  <span>
                    {k.label}
                    <small>{k.detail ?? w.placeKinds}</small>
                  </span>
                  <Icon name="next" />
                </button>
              ))}
            </div>
          </section>
          <HowItWorks />
          {example && (
            <button className="example">
              <img src={example.image} alt="" width={640} height={360} loading="lazy" decoding="async" />
              <span>
                <b>See an example first</b>
                <small>{example.caption}</small>
              </span>
            </button>
          )}
          <RegionAboutView about={about} />
          <PlacesIndex />
        </div>
      </div>
      <nav className="tabbar" aria-label="Sections">
        {TABS.map((tab) => (
          <button key={tab.view} className={tab.view === "search" ? "on" : ""} aria-current={tab.view === "search" ? "page" : undefined}>
            <Icon name={tab.icon} size={24} />
            <span>{tab.label}</span>
          </button>
        ))}
      </nav>
    </div>
  );
}

/** Every region's page. */
export async function regionPages(): Promise<RegionPage[]> {
  const out: RegionPage[] = [];
  for (const [id, r] of Object.entries(REGIONS)) {
    const facts = FACTS[id];
    if (!facts) throw new Error(`${id} isn't in src/seo/regions.json: run npm run region-snapshot`);
    const about = aboutRegion(facts, await loadMethodology(id, facts.name));
    const example = EXAMPLES[id];
    const image = example?.image ?? "/share.jpg";
    const url = `${SITE}${r.path}`;
    const head = headTags({
      url,
      title: `${pageTitle(facts.name)} | Home Area Helper`,
      ogTitle: pageTitle(facts.name),
      description: pageDescription(facts),
      image: `${SITE}${image}`,
      imageAlt: example ? `A map of ${inName(facts.name)}: ${example.caption}` : "Home Area Helper",
      crumbs: [
        { name: "Home Area Helper", url: `${SITE}/` },
        { name: facts.name, url },
      ],
    });
    const body = renderToStaticMarkup(<FirstScreen id={id} facts={facts} about={about} />);
    out.push({ id, path: r.path, head, body, image, lang: facts.locale });
  }
  return out;
}

/** Links to every region for readers that run no scripts: in the home page's <noscript>. */
export const homeLinks = (): string => renderToStaticMarkup(<PlacesIndex />);

/** The home page's own head, as index.html carries it (`page.test.ts` checks the two agree). */
export function homeHead(): string {
  return headTags({
    url: `${SITE}/`,
    title: "Home Area Helper: find the right area to rent or buy in",
    ogTitle: `${PITCH.who} ${PITCH.idea}`,
    description: `${PITCH.who} ${PITCH.idea} Say where you need to get to and what you want nearby, and leave out the rough parts of town. The map shows every area that fits, then the homes for rent or sale in each one. ${PITCH.terms.replace(/\.$/, "")}.`,
    image: `${SITE}/share.jpg`,
    imageAlt: "Home Area Helper",
    crumbs: [],
  });
}

