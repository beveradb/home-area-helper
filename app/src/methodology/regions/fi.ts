import type { Methodology } from "../types";

export const methodology: Methodology = {
  measure: {
    title: "Economic hardship",
    kind: "own",
    summary:
      "homearea.info's own index of economic hardship for Finland's postcode areas, made from Statistics Finland's " +
      "Paavo postcode area statistics. It puts together five figures about income, unemployment and education. It is " +
      "not an official index, and Statistics Finland doesn't publish or endorse it.",
    why:
      "Finland publishes no index of deprivation for small areas. The only open statistics for small areas are " +
      "Paavo's, one set of figures per postcode area. Statistics Finland's grid statistics (squares of 250 m and " +
      "1 km) would be finer, but they are paid for and can't be passed on.",
    ingredients: [
      {
        name: "Typical income",
        what:
          "The median disposable income of the area's residents aged 18 and over: the person in the middle, after " +
          "tax. From Paavo.",
      },
      {
        name: "Households on low incomes",
        what:
          "The share of households in Finland's lowest fifth by income, allowing for the household's size. From Paavo.",
      },
      {
        name: "Unemployment",
        what: "The unemployed as a share of the people who are working or looking for work. From Paavo.",
      },
      {
        name: "Basic education only",
        what:
          "The share of adults (18 and over) with no qualification beyond basic education (comprehensive school). " +
          "From Paavo.",
      },
      {
        name: "No degree",
        what:
          "The share of adults without a degree from a university or a university of applied sciences. From Paavo.",
      },
    ],
    combined:
      "Each figure is put on the same scale (how far an area is above or below the average for Finland's postcode " +
      "areas, allowing for how spread out the figure is), turned so that higher always means less hardship, and the " +
      "five are averaged with equal weights. An area needs at least four of the five figures to get a score.",
    leftOut:
      "Nothing about age, sex, household type, language or origin is an ingredient, and Paavo's figures on age, " +
      "pensioners, children and the households' stage of life aren't read. The number of students isn't read either: " +
      "it isn't a protected characteristic, but it would mark student districts as poor. Paavo has no figures for " +
      "language, nationality, origin, religion or disability.",
    areas:
      "Statistics Finland's postcode areas (3,018 in the 2026 edition). Half of them have fewer than 435 residents, " +
      "but most people live in large ones: more than half of Finland's people live in an area of over 5,000, and a " +
      "typical Helsinki area has about 7,600. In the cities one area is a whole district.",
    ranking: {
      scope: "region",
      text:
        "Each postcode area with a score (2,817 of them) is compared with all the others in Finland, Åland included, " +
        "and placed in a tenth, with roughly the same number of areas in each: 1 is the tenth with the most economic " +
        "hardship, 10 the least. Areas are counted, not people, and most areas are small and rural, so a tenth of " +
        "the areas can hold far more or far fewer than a tenth of the people.",
    },
    years: "Paavo, 2026 edition: the 2026 postcode areas, with figures for 2024.",
    limits: [
      "Postcode areas are coarse in the cities, so one figure covers a whole district and differences between " +
        "streets don't show.",
      "201 areas have no score: those where nobody lives, or too few people for Statistics Finland to publish the " +
        "figures.",
      "Student districts rank low on income, and nothing corrects for it.",
      "Older people tend to have fewer qualifications, so the two education figures lean a little against areas " +
        "where many old people live.",
      "There is no official index to check this one against.",
    ],
    sources: [
      {
        name: "Paavo, postal code area statistics, 2026 edition, with the postal code area boundaries",
        publisher: "Statistics Finland (Tilastokeskus)",
        url: "https://stat.fi/en/services/statistical-data-services/geographic-data/geographic-data-by-postal-code-area",
      },
    ],
  },
  travel: {
    roads:
      "Roads and paths come from OpenStreetMap. Where a road has a speed limit recorded, driving uses it; where it " +
      "doesn't, a speed is assumed from the kind of road: 100 km/h on motorways, 90 on the biggest other roads, then " +
      "80, 70 and 60 on smaller ones, 50 on minor roads and 40 in residential streets. Whether an unsigned road is in " +
      "a town or not isn't known. Motorways are signed 120 in summer and 100 in winter; the winter figure is used, so " +
      "untagged motorways come out slow in summer. These are " +
      "free-flowing speeds with no allowance for traffic, and they haven't yet been checked against real journey times.",
    publicTransport:
      "Timetables come from Fintraffic's national feed, compiled daily from every Finnish operator: VR's trains, HSL " +
      "in the Helsinki region, the other cities' buses and trams, coaches and ferries. Journeys are worked out for an " +
      "ordinary Tuesday (not in a holiday week) in the timetable period current when the data was built, arriving " +
      "by 9 in the morning. Express coaches are " +
      "filed as buses in the feed, so they count as buses and there is no separate coach option.",
  },
  search:
    "Street addresses come only from OpenStreetMap for now. Postcodes are five digits; each is placed at a point " +
    "inside its Paavo postcode area. PO-box and company postcodes aren't included.",
};
