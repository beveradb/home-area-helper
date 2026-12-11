import type { Methodology } from "../types";

export const methodology: Methodology = {
  measure: {
    title: "Economic hardship",
    kind: "own",
    summary:
      "homearea.info's own index of economic hardship for small areas across Italy, made from ISTAT's 2021 census: " +
      "how many people are in work, how many left school early, and how many have a degree, each allowing for the " +
      "area's ages. It is not an official index, and ISTAT doesn't publish or endorse it. Income is offered beside it " +
      "as a separate filter, one figure per commune.",
    why:
      "Italy has no national index of deprivation below the commune. ISTAT's IDISE index covers only 161 larger " +
      "communes (provincial capitals and towns of 50,000 or more), and ISTAT says its values can be compared only " +
      "within one commune, so it can't compare Milan with Naples; the other indices are one " +
      "figure per commune, and one of them is from the 2011 census. ISTAT does publish census counts for every " +
      "census section, which this index is built from.",
    ingredients: [
      {
        name: "In work",
        what:
          "People aged 15 to 64 in work, against how many the area's ages would lead you to expect. From ISTAT's 2021 " +
          "census.",
      },
      {
        name: "Left school early",
        what:
          "People aged 9 and over with no qualification, primary school only or lower secondary school only, against " +
          "how many the area's ages would lead you to expect. From ISTAT's 2021 census.",
      },
      {
        name: "Degree",
        what:
          "People with a degree or other tertiary qualification, against how many the area's ages would lead you to " +
          "expect. From ISTAT's 2021 census.",
      },
    ],
    combined:
      "Older Italians left school earlier, and students and retired people aren't in work, so raw shares would " +
      "mostly measure how old an area is. Instead, each figure is compared with what Italy's national rates for each " +
      "age group would give an area with the same ages (a ratio of observed to expected, pulled a little towards " +
      "\"as expected\" where the numbers are small). The three ratios are then put on the same scale (how far an area " +
      "is above or below the average area, allowing for how spread out the ratio is), turned so that higher means " +
      "less hardship, and averaged with equal weights.",
    leftOut:
      "Citizenship and household size, which are protected characteristics, aren't read. Empty homes aren't used " +
      "either (they are mostly holiday homes). Age is used only to set what each area would be expected to have, " +
      "never as an ingredient. There is no income in the index: none is published below the commune.",
    areas:
      "ISTAT's census sections are tiny (the typical one has about 50 people), so they are joined into areas of at " +
      "least 1,500 residents: neighbouring sections are put together, within the commune's own districts where it " +
      "has them (Rome's and Milan's municipi, Naples' municipalità). A commune of fewer than 3,000 people is one area, " +
      "however small. About 34,000 areas in all.",
    ranking: {
      scope: "region",
      text:
        "Each area is compared with every other area in Italy and placed in a tenth, with roughly the same number of " +
        "areas in each: 1 is the tenth with the most economic hardship, 10 the least. Income is ranked among the same " +
        "areas, each taking its commune's figure.",
    },
    years: "Census 2021; income for tax year 2024.",
    checks:
      "In 62 of the cities ISTAT's IDISE index covers (the ones whose areas could be matched), it mostly puts the " +
      "city's areas in a similar order to IDISE: a typical rank correlation of 0.64 (1 would be the same order), " +
      "above 0.5 in 40 of them, 0.92 in Palermo and 0.61 in Rome, but only 0.26 in Florence and below zero in three. " +
      "IDISE includes income and how much households work, which this can't. Added up by commune, it also follows the Ministry of " +
      "Economy and Finance's average income fairly closely (0.73 across about 7,900 communes).",
    limits: [
      "There is no income in the index itself, and the separate income figure is one value per commune: it is the " +
        "same everywhere in Rome, Milan or any other town.",
      "In small communes the whole commune is one area, so differences between a village and its countryside don't show.",
      "The figures are from the 2021 census.",
      "San Marino and the Vatican have no figures.",
    ],
    sources: [
      {
        name: "Basi territoriali e variabili censuarie, census of 2021 (census figures and sections)",
        publisher: "ISTAT (Italy's national statistics institute)",
        url: "https://www.istat.it/notizia/basi-territoriali-e-variabili-censuarie/",
      },
      {
        name: "Income tax returns by commune, tax year 2024",
        publisher: "Ministry of Economy and Finance, Dipartimento delle Finanze",
        url: "https://www1.finanze.gov.it/finanze/analisi_stat/public/index.php?opendata=yes",
      },
    ],
  },
  travel: {
    roads:
      "Roads and paths come from OpenStreetMap. Where a road has a speed limit recorded, driving uses it; where it " +
      "doesn't, a speed is assumed from the kind of road, stepped down from Italy's general limits (130 km/h on " +
      "motorways, 90 on open roads, 50 in built-up areas): 130 on motorways, 105 on main dual carriageways, 80 on " +
      "main roads, 70 and 60 on smaller ones, 50 on minor roads and 40 on residential streets. A recorded limit counts " +
      "up to a quarter above that assumed speed. 30 km/h zones count where they are mapped; limited-traffic zones " +
      "(ZTL) count only where the map marks their streets closed to private cars. These are free-flowing speeds with no allowance for " +
      "traffic, and they haven't yet been checked against real journey times.",
    publicTransport:
      "Italy's national timetable data isn't open, so timetables are gathered one by one: every Trenitalia train, " +
      "Italo, Trenord, the cities' own networks and many regional buses (from the Mobility Database, BusOne and the " +
      "cities' open data), and FlixBus's coaches. Journeys are worked out for Thursday 10 December 2026, before the " +
      "13 December timetable change, arriving by 9 in the morning. Networks without published timetables are missing, " +
      "and so is Catania's metro, whose published timetable has expired.",
  },
  search:
    "Addresses come from ANNCSU, Italy's national archive of house numbers; about a quarter of its numbers have no " +
    "location and are left out. Florence's and Genoa's red numbers keep their \"r\" (\"12r\"). Postcodes (CAP) " +
    "aren't openly published, so each is placed at the middle of the OpenStreetMap addresses that carry it, or " +
    "at GeoNames' point for it. Places are shown with their province (\"Rho, Milano\").",
};
