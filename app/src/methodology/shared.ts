/**
 * The parts of "How the scores are made" that are the same in every region, written once:
 * what "our own index" means, the 1 to 10 scale, walkability and how travel times are worked
 * out. Each must stay true of the pipeline and the engine:
 * - own index: `pipeline/hah/zones/index.py` and each `zones/<cc>.py` that builds one;
 * - walkability: `pipeline/hah/walkability/` (docs/DATA.md, "walkability.pmtiles"; the check
 *   against Walk Score in docs/ACCURACY.md, "Walkability vs Walk Score");
 * - travel: what "How this works" says (`components/InfoSheet.tsx`), and `pipeline/hah/roads/profiles.py`
 *   for the walking and cycling speeds.
 */

import type { RegionManifest } from "@homearea/engine";
import { journeyCounted, clock, t } from "../words";

/** What "our own index" means, said once beside every region whose measure is one. */
export function ownIndex(m: RegionManifest): string[] {
  const w = t(m.locale);
  return [
    `This is homearea.info’s own index. No official measure of this kind is published for ${w.neighbourhoods} this small here, or the one that exists is too old or too coarse, so we build one from official figures, mostly the census, published by the country’s statistics office.`,
    "The recipe is the same in every country where we make one. We choose figures that describe hardship, such as income, work and education. Each figure is put on a common scale, so none counts for more just because of how it is measured, and turned so that higher always means less hardship. The figures are averaged, and the areas are put in order. Nothing that describes who people are, such as race, ethnicity, origin, religion, age or disability, goes in.",
  ];
}

/** What the 1 to 10 scale means, in the region's words for its two ends. */
export function scaleParagraphs(m: RegionManifest, ends: [string, string], ranking: string | null): string[] {
  const w = t(m.locale);
  const [low, high] = ends.map((e) => e.toLowerCase());
  return [
    `Every ${w.neighbourhood} gets a score from 1 to 10. The ${w.neighbourhoods} it is compared with are put in order and split into ten equal groups, called tenths: 10 is the tenth at the “${high}” end and 1 the tenth at the “${low}” end.`,
    ...(ranking ? [ranking] : []),
    `The score is relative. It says how a ${w.neighbourhood} compares with the others, not how well off it is in any absolute sense: every place has a 1 and a 10, however well off it is overall.`,
  ];
}

/** How walkability is scored, true of every region that has it. */
export function walkabilityParagraphs(m: RegionManifest): string[] {
  const imperial = m.units === "imperial";
  const us = m.locale === "en-US";
  const grid = imperial ? "every square of about 330 feet" : "every 100-metre square";
  const near = imperial ? "a quarter of a mile" : "400 metres";
  const third = imperial ? "three quarters of a mile" : "1.2 km";
  const far = imperial ? "a mile and a half" : "2.4 km";
  return [
    `Walkability is our own score from 0 to 100, worked out for ${grid}. It follows the method Walk Score® publishes, using places mapped in OpenStreetMap.`,
    us
      ? "It counts the everyday places you can walk to along real streets and paths: grocery stores, restaurants and bars, other stores, coffee shops, banks and post offices, parks, schools, libraries and bookstores, and places to go out such as movie theaters, museums and sports centers. The nearest of each kind count most; the closest grocery store counts for the most of all."
      : "It counts the everyday places you can walk to along real streets and paths: food shops, restaurants and pubs, other shops, cafés, banks and post offices, parks, schools, libraries and bookshops, and places to go out such as cinemas, theatres, museums and sports centres. The nearest of each kind count most; the closest food shop counts for the most of all.",
    `A place counts in full within ${near}, about a third as much at ${third}, and not at all beyond ${far}. Where streets are poorly connected, with few ${us ? "intersections" : "junctions"} to choose between, the score is lowered by up to a tenth.`,
    "We compared it with real Walk Scores for about 13,000 streets in Austin, Texas: the two were on average about 8 points apart, and nearly three times in four they put a street in the same band. As with Walk Score, 70 and over is very walkable and 90 and over a walker’s paradise. It hasn’t been compared anywhere else yet.",
    `It is only as good as the map: where OpenStreetMap is missing ${us ? "stores" : "shops"} or paths, the score is too low. It knows nothing about hills, ${us ? "sidewalks" : "pavements"}, crossings or how safe a street feels.`,
  ];
}

/** How travel times are worked out, as "How this works" says it. */
export function travelParagraphs(m: RegionManifest): string[] {
  const imperial = m.units === "imperial";
  return [
    `For each place you need to get to, we work out where you could set off from and still arrive by ${clock(m.arriveBy, m.locale)} on a weekday, for each way of ${m.locale === "en-US" ? "traveling" : "travelling"} you choose. It is worked out in your browser, from the same data for everyone.`,
    ...(m.transit ? [`${m.locale === "en-US" ? "A transit time" : "A public transport time"} is ${journeyCounted(m)}`] : []),
    `Walking is taken at ${imperial ? "3 mph" : "4.8 km/h"} and cycling at about ${imperial ? "10 mph" : "16 km/h"}, on the streets and paths each may use. There is no live traffic, so times are for a typical day, not today.`,
  ];
}
