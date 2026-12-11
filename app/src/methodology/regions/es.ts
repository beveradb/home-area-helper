import type { Methodology } from "../types";

export const methodology: Methodology = {
  measure: {
    title: "Economic hardship",
    kind: "own",
    summary:
      "homearea.info's own index of economic hardship for Spain's census sections, made from figures published by " +
      "Spain's statistics office, INE: household income from tax records, and work and education from the yearly " +
      "census. It is not an official index, and INE doesn't publish or endorse it.",
    why:
      "Spain has no current official index of deprivation for small areas. The only countrywide one, the Spanish " +
      "Society of Epidemiology's deprivation index, is built on the 2011 census and 2011 areas, and no newer edition " +
      "was found. So that old index is used only to check this one.",
    ingredients: [
      {
        name: "Typical income",
        what:
          "The median income per consumption unit: household income adjusted for the size and make-up of the " +
          "household, for the person in the middle. From INE's atlas of household income, 2024, which is built " +
          "from tax records.",
      },
      {
        name: "Low income",
        what:
          "The share of people whose adjusted household income is below 60% of Spain's median. From INE's atlas of " +
          "household income, 2024.",
      },
      {
        name: "Unemployment",
        what:
          "The unemployed as a share of people aged 16 and over who are working or unemployed. From INE's yearly " +
          "census, 2024.",
      },
      {
        name: "Early school leaving",
        what:
          "The share of people aged 15 and over whose studies stopped at the first stage of secondary school or " +
          "earlier. From INE's yearly census, 2024.",
      },
      {
        name: "No higher education",
        what: "The share of people aged 15 and over without higher education. From INE's yearly census, 2024.",
      },
    ],
    combined:
      "Each figure is put on the same scale (how far a section is above or below the average section, allowing for " +
      "how spread out the figure is), turned so that higher means less hardship, and the five are averaged with " +
      "equal weights. A section needs at least four of the five figures to get a score.",
    leftOut:
      "Nothing about nationality, country of birth, age, sex or household type is an ingredient, and INE's tables " +
      "split by those aren't read. The share of income from pensions isn't read either, because it stands in for " +
      "age. Of the census's activity figures, only working and unemployed are used: pensioners, students and others " +
      "not looking for work are left out.",
    areas:
      "INE's census sections (secciones censales) as of 1 January 2025: small areas of roughly 1,000 to 2,500 people, " +
      "about 35,000 of them on the mainland and the Balearic Islands.",
    ranking: {
      scope: "region",
      text:
        "Each section with a score (33,390 of them) is compared with every other section on the mainland and the " +
        "Balearic Islands and placed in a tenth, with roughly the same number of sections in each: 1 is the tenth " +
        "with the most economic hardship, 10 the least. The Canary Islands, Ceuta and Melilla aren't part of this " +
        "map yet, so they aren't in the comparison.",
    },
    years: "Income from INE's atlas for 2024; work and education from the yearly census for 2024; areas of 1 January 2025.",
    checks:
      "Where both exist, it puts sections in much the same order as the Spanish Society of Epidemiology's 2011 " +
      "deprivation index (a rank correlation of 0.83 across about 32,000 sections), despite thirteen years and " +
      "redrawn areas between them.",
    limits: [
      "About 1,650 sections have no score: INE publishes nothing for sections with very few people, and holds back " +
        "income figures for the smallest.",
      "INE caps its income figures at both ends, so the very richest and poorest sections tie with their neighbours " +
        "in the ranking.",
      "Older people tend to have fewer qualifications, so the two education figures lean a little against sections " +
        "where many old people live.",
    ],
    sources: [
      {
        name: "Atlas de distribución de renta de los hogares 2024 (atlas of household income)",
        publisher: "INE (Instituto Nacional de Estadística, Spain's statistics office)",
        url: "https://www.ine.es/dynt3/inebase/index.htm?padre=7132",
      },
      {
        name: "Censo anual de población 2024 (yearly census)",
        publisher: "INE (Instituto Nacional de Estadística, Spain's statistics office)",
        url: "https://www.ine.es/dynt3/inebase/index.htm?padre=10608&capsel=10614",
      },
      {
        name: "Census section boundaries, 1 January 2025",
        publisher: "INE (Instituto Nacional de Estadística, Spain's statistics office)",
      },
    ],
  },
  travel: {
    roads:
      "Roads and paths come from OpenStreetMap. Where a road has a speed limit recorded, driving uses it; where it " +
      "doesn't, a speed for that kind of road is assumed, set at or a step below Spain's general limits (50 km/h in " +
      "towns, 90 outside them, 120 on motorways): 120 km/h on motorways (autopistas and autovías), 100 on other " +
      "major roads, 80 down to 50 on smaller roads as they get smaller, and 30 on residential streets. These are " +
      "free-flowing speeds with no allowance for traffic, and they haven't yet been checked against real journey times.",
    publicTransport:
      "Spain has no single open timetable feed, so timetables are gathered from their publishers: Renfe (Cercanías, " +
      "regional and long-distance trains), Madrid's buses, metro and light rail, FGC and the rest of Catalonia's " +
      "integrated network, Valencia, Bilbao and Biscay, Málaga, Mallorca and Vigo, plus about ninety more operators " +
      "from the Mobility Database, and FlixBus's coaches. Journeys are worked out for an ordinary Tuesday (not in a " +
      "holiday week) in the timetables current when the data was built, arriving by 9 in the morning. Some copies " +
      "from the Mobility Database may be old, and a timetable with no service that day adds nothing. Metro de " +
      "Madrid's last published timetable ended in May 2026, so it is read for a Tuesday within its own dates, as " +
      "Vigo's buses are when theirs don't reach the chosen day.",
  },
  search:
    "Addresses come from CartoCiudad, Spain's national street map, which also keeps some street names that have " +
    "since changed, so old and new names both work. Each five-digit postcode is placed at the middle of its " +
    "addresses. Places are shown with their province (\"Alcalá de Henares, Madrid\").",
};
