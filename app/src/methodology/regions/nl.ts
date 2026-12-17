import type { Methodology } from "../types";

export const methodology: Methodology = {
  measure: {
    title: "Liveability",
    kind: "published",
    summary:
      "The Leefbaarometer (\"liveability meter\"), the Dutch government's measure of how liveable a " +
      "neighbourhood is. It is published by the Ministry of the Interior and Kingdom Relations and built by Atlas " +
      "Research and In.Fact Research. It gives every neighbourhood one score and five part-scores; homearea.info uses the 2024 " +
      "measurement as published.",
    why:
      "It is the official, nationwide measure of neighbourhoods in the Netherlands, and free to reuse. It describes places rather than the people who live in them, which homearea.info preferred " +
      "to building its own index from income figures.",
    ingredients: [
      {
        name: "Physical environment",
        what:
          "Green space, water and dunes nearby; noise, fine dust, heat and flood risk; motorways, railways, power " +
          "lines, industry and road accidents close by.",
      },
      {
        name: "Nuisance and crime",
        what:
          "Violent crime, vandalism and public disorder, and how safe and free of nuisance residents say their " +
          "neighbourhood is.",
      },
      {
        name: "Amenities",
        what:
          "How near shops, schools, GPs, hospitals, restaurants, culture and stations are, and how many jobs can " +
          "be reached.",
      },
      {
        name: "Social cohesion",
        what:
          "How often people move in and out, how mixed the neighbourhood is by stage of life, and how many people " +
          "live there.",
      },
      {
        name: "Housing",
        what:
          "How big the homes are, how many are detached or semi-detached, listed or in tall blocks, and overcrowding.",
      },
    ],
    combined:
      "The publisher's model weighs about 60 measures of each place into one score. The five part-scores are " +
      "the pieces of that score: added together, they give the neighbourhood's difference from the national " +
      "reference level. homearea.info ranks the overall score and each part-score separately.",
    leftOut:
      "Version 3.0 of the Leefbaarometer, used here, dropped every measure about migration background, age, " +
      "dependence on benefits, household make-up and education, as potentially stigmatising. What remains is " +
      "about homes, surroundings, services and safety.",
    areas:
      "The Netherlands' neighbourhoods (buurten) as Statistics Netherlands drew them for 2024: 13,987 of the " +
      "14,574 on land have a score. They range from a few city blocks to a stretch of countryside.",
    ranking: {
      scope: "region",
      text:
        "Each neighbourhood is ranked against every other scored neighbourhood in the Netherlands, from 1 (the " +
        "least liveable tenth) to 10 (the most). Each part-score is ranked the same way.",
    },
    years: "The 2024 measurement, on 2024 neighbourhood boundaries.",
    limits: [
      "Neighbourhoods with too few homes or measures have no score and are left out when you use these filters.",
      "It covers the Netherlands only: the parts of Belgium and Germany on the map have no figure.",
      "Tenths show how a neighbourhood compares with the rest of the country, not by how much.",
      "One score covers a whole neighbourhood, so a street can differ from its neighbourhood's average.",
    ],
    sources: [
      {
        name: "Leefbaarometer 3.0, 2024 measurement",
        publisher: "Ministry of the Interior and Kingdom Relations (BZK)",
        url: "https://www.leefbaarometer.nl",
      },
      {
        name: "Wijk- en Buurtkaart 2024 (neighbourhood boundaries, via the Leefbaarometer)",
        publisher: "Statistics Netherlands (CBS) and Kadaster",
      },
    ],
  },
  travel: {
    roads:
      "Roads and paths come from OpenStreetMap. Walking is at 4.8 km/h and cycling at about 16 km/h, slower on " +
      "unpaved paths. Driving uses each road's speed limit as mapped, or a usual speed for its kind of road where " +
      "none is mapped (100 km/h on motorways, the daytime limit; 30 km/h in most residential streets). Drives are " +
      "at those speeds without traffic, and Dutch driving times haven't been checked against another service.",
    publicTransport:
      "Timetables for every Dutch operator (NS and international trains, buses, trams, metros and ferries) come " +
      "from OVapi's national feed, which is made from the operators' own data. They are read for an ordinary " +
      "Tuesday away from public holidays, for journeys arriving by 9am, with up to 15 minutes' walk at each end (or a ride to the station, where you choose one). " +
      "Checked against a commercial routing service for 20 places, the areas reached by bus, train or any public " +
      "transport overlapped its areas by about three-quarters, and were typically within 5% of the same size. There is no separate coach option.",
  },
  search:
    "Every address and postcode comes from the BAG, the Netherlands' official register of addresses and " +
    "buildings (Kadaster). A postcode finds the middle of its addresses.",
};
