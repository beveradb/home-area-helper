import type { Methodology } from "../types";

export const methodology: Methodology = {
  measure: {
    title: "Economic hardship",
    kind: "own",
    summary:
      "Austria's areas are compared on homearea.info's own index of economic hardship, built from three figures " +
      "Statistik Austria publishes for every commune: unemployment, and two measures of how far people went in " +
      "education. It is not an official index, and Statistik Austria has not made or endorsed it.",
    why:
      "Austria publishes no deprivation index for small areas (checked in December 2026 across Statistik Austria's, " +
      "the City of Vienna's and the national open-data catalogues). Figures for anything smaller than a commune, such " +
      "as census districts of about 1,000 people or 250-metre squares, are sold for internal or research use only, and " +
      "Vienna publishes nothing on jobs, education or income below its 23 districts. The commune figures used here " +
      "are open and current.",
    ingredients: [
      {
        name: "Unemployment",
        what:
          "The share of people aged 15 and over who are working or looking for work and are unemployed. From " +
          "Statistik Austria's register-based count of 31 October 2024.",
      },
      {
        name: "Compulsory schooling only",
        what:
          "The share of people aged 15 and over whose highest education is the compulsory school years, with no " +
          "upper-secondary or higher qualification. From the same count.",
      },
      {
        name: "Tertiary education",
        what:
          "The share of people aged 15 and over with a degree or other tertiary qualification. From the same count.",
      },
    ],
    combined:
      "Each figure is put on a common scale (how far an area is above or below the average of all of Austria's " +
      "areas), turned so that higher always means less hardship, and the three are averaged with equal weights. The " +
      "areas are then put in order of that average and cut into tenths. The education and employment filters use one " +
      "figure each (compulsory schooling only, and unemployment), ranked the same way.",
    leftOut:
      "The employment rate is left out because much of its spread comes from students and early retirement, so it " +
      "measures age as much as hardship. The shares of children, older people and foreign nationals, household size " +
      "and family make-up are left out too: they describe who lives somewhere, not hardship. Nothing here measures race, ethnicity, migration, religion, age, disability, family status or language.",
    areas:
      "Communes (Gemeinden), with Vienna split into its 23 districts: 2,115 areas on Statistik Austria's boundaries " +
      "of 1 January 2024. Most communes are small (the middle one has about 1,900 people), but they range from 40 " +
      "people to 227,000, and a city is one area however large: Graz, Linz, Salzburg and Innsbruck each have one " +
      "value, and Vienna's districts hold 16,000 to 227,000 people each.",
    ranking: {
      scope: "region",
      text:
        "Each area is compared with every other commune and Vienna district in Austria and placed in a tenth, with " +
        "roughly the same number of areas in each (about 211): 1 is the tenth with the most economic hardship, 10 the least.",
    },
    years: "Unemployment and education from the register count of 31 October 2024; boundaries of 1 January 2024.",
    checks:
      "Across Vienna's 23 districts, the index puts the districts in much the same order as the City of Vienna's " +
      "figures for net income per employee (wage-tax statistics, 2021), with a rank correlation of 0.84 (1 would be the " +
      "same order). The inner and western districts, such as Innere Stadt, Neubau, Josefstadt, Hietzing and Döbling, " +
      "fall in Austria's least-hardship tenth; Favoriten, Simmering, Brigittenau and Ottakring among others fall in the most.",
    limits: [
      "There is no income figure in it: none is published openly for communes.",
      "Two of the three figures are about education, so schooling counts for twice as much as unemployment.",
      "A town has one value from edge to edge, so this can't tell the better parts of Graz, Linz or Salzburg from the " +
        "rest, and a Vienna district is one value for tens of thousands of people.",
      "Tenths are counted in areas, so a village of a few hundred people weighs as much in the ranking as a Vienna district.",
      "The figures stop at the Austrian border: the map shows no scores in the neighbouring countries.",
    ],
    sources: [
      {
        name: "Gemeindeergebnisse der Abgestimmten Erwerbsstatistik und Arbeitsstättenzählung (commune results of the register-based labour statistics), 2024",
        publisher: "Statistik Austria",
        url: "https://data.statistik.gv.at/web/meta.jsp?dataset=OGDEXT_AEST_GEMTAB_1",
      },
      {
        name: "Gemeindegrenzen (commune boundaries), 1 January 2024",
        publisher: "Statistik Austria",
        url: "https://data.statistik.gv.at/web/meta.jsp?dataset=OGDEXT_GEM_1",
      },
    ],
  },
  travel: {
    roads:
      "Roads and paths come from OpenStreetMap. Where a road has a speed limit recorded, driving uses it; where it " +
      "doesn't, a typical speed for that kind of road is assumed, at or below Austria's general limits (50 km/h in " +
      "built-up areas, 100 outside them, 130 on motorways): 130 on motorways, 95 on motorroads, 85 on main roads, down " +
      "to 55 on minor roads and 30 on residential streets. Alpine roads are taken at the speed their kind of road " +
      "suggests, without allowing for bends and climbs, so mountain drives may come out faster than they really are. These are " +
      "free-flowing speeds with no allowance for traffic, and they haven't yet been checked against real journey times.",
    publicTransport:
      "Timetables come from the Mobilitätsverbünde Österreich, the regional transport associations' joint data " +
      "platform: every association's buses, trams and metro (Vienna's network among them), Linz AG's buses and trams, " +
      "and every train in Austria. FlixBus coaches are added from FlixBus's own feed. Journeys are worked out for " +
      "Tuesday 12 January 2027, arriving by 9 in the morning. The train option also includes trams and the metro. So " +
      "few coaches run in that morning window that there is no separate coach option, but they count under any " +
      "public transport.",
  },
  search:
    "Addresses come from the Austrian address register (record date 1 October 2026). A rural address written on its " +
    "locality (\"Obertiefenbach 9\") is found as written, and the parts of a flat after the house number, as in " +
    "\"Neubaugasse 12/3/14\" or \"Top 5\", can be typed and are ignored. Each four-digit postcode is placed at the " +
    "middle of its addresses.",
};
