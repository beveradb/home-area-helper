import type { Methodology } from "../types";

export const methodology: Methodology = {
  measure: {
    title: "Work and education",
    kind: "own",
    summary:
      "homearea.info's own index of unemployment and education for each of Denmark's parishes, made from Statistics " +
      "Denmark's parish figures. It is called \"Work and education\", not deprivation, because there is no income in " +
      "it. It is not an official index, and Statistics Denmark doesn't publish or endorse it.",
    why:
      "Denmark publishes no index of deprivation for small areas, and no figures on income, poverty, crime, health or " +
      "housing below its 98 municipalities. The finest open figures are Statistics Denmark's parish tables, and the " +
      "two clean measures they carry are unemployment and education.",
    ingredients: [
      {
        name: "Unemployment",
        what:
          "The unemployed as a share of people aged 15 and over who work or are looking for work, on 1 January 2025. " +
          "From Statistics Denmark.",
      },
      {
        name: "Education",
        what:
          "Two shares of people aged 15 and over whose education is known: those who finished primary school only, " +
          "and those with a higher education (from short-cycle courses to a PhD), on 1 October 2025. From Statistics " +
          "Denmark.",
      },
    ],
    combined:
      "Each figure is put on the same scale (how far a parish is above or below the average parish, allowing for how " +
      "spread out the figure is) and turned so that higher is better. The two education shares are averaged into one " +
      "education score, then unemployment and education are averaged with equal weights. In small parishes a single " +
      "person can move a rate a lot, so each parish's rates are first pulled a little towards Denmark's as a whole: " +
      "a big parish keeps its own figure, and a tiny one lands nearer the middle.",
    leftOut:
      "Statistics Denmark's parish tables also split people by membership of the National Church; that is religion, " +
      "so it is added together and never read. Ancestry, age and sex aren't read. \"Outside the labour force\" isn't " +
      "used either, because it mostly counts pensioners and students, so it would measure age.",
    areas:
      "Parishes (sogne), about 2,100 of them, on the official parish boundaries. They are small in the countryside " +
      "but large in the cities: from a couple of dozen adults to about 39,000. Where parishes have recently merged, " +
      "the old parts' figures are added together.",
    ranking: {
      scope: "region",
      text:
        "Each parish is compared with every other parish in Denmark (2,094) and placed in a tenth, with roughly the " +
        "same number of parishes in each: 1 is the tenth with the greatest challenges, 10 the tenth with the best " +
        "conditions.",
    },
    years: "Unemployment on 1 January 2025; education on 1 October 2025.",
    checks:
      "Nothing is published per parish to check against, so the parishes were added up to the 98 municipalities and " +
      "compared with their average disposable income: municipalities that score higher here generally have higher " +
      "incomes (a correlation of 0.76) and fewer people in families at risk of poverty.",
    limits: [
      "There is no income in it: Denmark publishes no income figures for areas smaller than a municipality.",
      "City parishes are large (up to about 40,000 adults), so differences inside one don't show.",
      "The two parts hardly move together: city parishes tend to be highly educated with more unemployment, rural " +
        "ones the reverse. Each is also offered as a filter of its own.",
      "Everyone aged 15 and over counts towards education, so a parish with many teenagers still at school, or many " +
        "old people, scores a little lower than its working-age adults would.",
      "Unemployment is counted on 1 January, so towns with seasonal work, such as Skagen, rank low on it.",
    ],
    sources: [
      {
        name: "StatBank tables KMSTA005 (population by socio-economic status) and KMST007A (highest education completed), by parish",
        publisher: "Statistics Denmark (Danmarks Statistik)",
        url: "https://www.statbank.dk/",
      },
      {
        name: "DAGI parish boundaries (Sogneinddeling)",
        publisher: "Danmarks Meteorologiske Institut, Kort og Grunddata, via Datafordeleren",
        url: "https://datafordeler.dk/",
      },
    ],
  },
  travel: {
    roads:
      "Roads and paths come from OpenStreetMap. Where a road has a speed limit recorded, driving uses it; where it " +
      "doesn't, a speed is assumed from the kind of road: 130 km/h on motorways, 90 on the biggest other roads, then " +
      "80, 70 and 60 on smaller ones, 50 on minor roads and 40 in residential streets. Whether an unsigned road is in " +
      "a town or not isn't known. These are free-flowing speeds with no " +
      "allowance for traffic, and they haven't yet been checked against real journey times.",
    publicTransport:
      "Timetables come from Rejseplanen's national feed, which holds every Danish operator: DSB's trains, the " +
      "Copenhagen metro, the light rail lines, the regional bus companies (Movia, Midttrafik, FynBus, NT, Sydtrafik, " +
      "BAT) and ferries. Journeys are worked out for an ordinary Tuesday (not in a holiday week) in the " +
      "timetable period current when the data was built, arriving by 9 in the morning. There are " +
      "no separate coach timetables.",
  },
  search:
    "Addresses come from DAR, Denmark's national address register. Each four-digit postcode is placed at the middle " +
    "of its addresses.",
};
