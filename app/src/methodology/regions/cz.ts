import type { Methodology } from "../types";

export const methodology: Methodology = {
  measure: {
    title: "Economic hardship",
    kind: "own",
    summary:
      "homearea.info's own index of economic hardship for Czechia's municipalities and, in eight big cities, their " +
      "boroughs, made from the Czech Statistical Office's Census 2021. It puts together four census figures about " +
      "work and schooling. It is not an official index, and the Czech Statistical Office doesn't publish or endorse it.",
    why:
      "The census's open tables describe education, work " +
      "and occupation down to the municipality and the city borough; below that only population and dwellings are " +
      "published. The one published index, the Index of Social Exclusion from the Agency for Social Inclusion " +
      "(Ministry of Regional Development), also stops at the municipality, so it says nothing inside Prague or Brno, " +
      "and gives 0 or 1 point (of 30) to about four in ten municipalities. It is used here only as a check.",
    ingredients: [
      {
        name: "Unemployment",
        what: "The unemployed as a share of people who work or want to work, at the time of Census 2021.",
      },
      {
        name: "Basic schooling only",
        what: "The share of people aged 15 and over with no schooling or basic school only. From Census 2021.",
      },
      {
        name: "No degree",
        what: "The share of people aged 15 and over without a university degree. From Census 2021.",
      },
      {
        name: "Routine work",
        what:
          "The share of people in work who are plant and machine operators, assemblers, or in elementary occupations, " +
          "of those whose occupation is known. From Census 2021.",
      },
    ],
    combined:
      "Each figure is put on the same scale (how far an area is above or below the average area, allowing for how " +
      "spread out the figure is), turned so that higher means less hardship, and the four are averaged with equal " +
      "weights. People who didn't answer a question are left out of that figure. An area needs at least three of the " +
      "four figures to get a score.",
    leftOut:
      "No census table about age, nationality, citizenship, religion, mother tongue, birthplace, marital status, " +
      "children, households or families is read, and of the tables split by sex only the totals for both sexes are. " +
      "Two more figures were considered and dropped: renting (the census " +
      "doesn't tell a council flat from a private let, and renting marks city centres as much as hardship) and people " +
      "per room (it follows household size, which is family status).",
    areas:
      "Municipalities (obce), except Prague, Brno, Ostrava, Plzeň, Opava, Pardubice, Ústí nad Labem and Liberec, " +
      "which are split into their 142 boroughs. Every other town is one area, however big: Olomouc, České Budějovice " +
      "and Hradec Králové, about 100,000 people each, have one figure apiece. Most areas are villages of a few " +
      "hundred people, and Prague's biggest boroughs hold over 100,000.",
    ranking: {
      scope: "region",
      text:
        "Each area is compared with every other municipality and borough in Czechia (6,356 with a score) and placed " +
        "in a tenth, with roughly the same number of areas in each: 1 is the tenth with the most economic hardship, " +
        "10 the least.",
    },
    years: "Census 2021.",
    checks:
      "It was compared with the 2025 Index of Social Exclusion, municipality by municipality (the split cities as " +
      "wholes). They agree only modestly: a rank correlation of 0.38 across all 6,222 scored municipalities (1 would " +
      "mean the same order), rising to 0.55 among the 220 with 5,000 or more people aged 15 and over. The two count " +
      "different things: that index counts benefit claims, debt enforcement, long-term job seekers and early school " +
      "leaving, this one the schooling and work of everyone at the 2021 census.",
    limits: [
      "One figure per municipality: a town without boroughs is a single area, so it can't tell one part of Olomouc " +
        "or České Budějovice from another, and Prague's boroughs are large too.",
      "It barely tells Prague's and Brno's boroughs apart: ranked among areas that are mostly villages, 82 of their " +
        "86 boroughs are in the tenth with the least hardship and the other 4 in the next.",
      "There is no income figure: the census doesn't collect one.",
      "The figures are from the 2021 census.",
      "A few dozen of the smallest villages (under about 50 residents) have no figure.",
    ],
    sources: [
      {
        name: "Census 2021 open data (Sčítání lidu, domů a bytů 2021)",
        publisher: "Czech Statistical Office (Český statistický úřad)",
        url: "https://csu.gov.cz/produkty/vysledky-scitani-2021-otevrena-data",
      },
      {
        name: "RÚIAN, the register of territorial identification (municipality and borough boundaries)",
        publisher: "ČÚZK (Czech Office for Surveying, Mapping and Cadastre)",
      },
    ],
  },
  travel: {
    roads:
      "Roads and paths come from OpenStreetMap. Where a road has a speed limit recorded, driving uses it; where it " +
      "doesn't, a speed for that kind of road is assumed, set at or a step below Czechia's general limits (50 km/h in " +
      "towns, 90 outside them, 130 on motorways): 130 km/h on motorways, 100 on other major roads, 80 down to 50 on " +
      "smaller roads as they get smaller, and 40 on residential streets. These are free-flowing speeds with no allowance for traffic, and they " +
      "haven't yet been checked against real journey times.",
    publicTransport:
      "Trains and most buses, trams and trolleybuses come from the national timetable register, as converted by the " +
      "Oběhy project. Prague and Central Bohemia (PID), South Moravia and Brno (IDS JMK), the Zlín region (IDZK), " +
      "and Olomouc's and Plzeň's city transport come from their own published timetables, and FlixBus's coaches from its " +
      "Europe-wide timetable. Journeys are worked out for an ordinary Tuesday (not in a holiday week) in the " +
      "timetables current when the data was built, arriving by 9 in the morning. Czech timetable years change in " +
      "mid-December: when that Tuesday falls just after the change, some operators' new timetables may not be " +
      "registered yet, so a few bus services can be missing.",
  },
  search:
    "Addresses come from RÚIAN, the national register. In a village without street names the village stands in for " +
    "the street (\"Lhota 12\"). Each postcode (written \"110 00\") is placed at the middle of its addresses. Places " +
    "are shown with their district, as Czechs write them (\"Telč, okres Jihlava\").",
};
