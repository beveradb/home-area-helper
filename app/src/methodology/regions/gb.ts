import type { Methodology } from "../types";

export const methodology: Methodology = {
  measure: {
    title: "Overall deprivation",
    kind: "published",
    summary:
      "Each of the three nations of Great Britain publishes its own official index of deprivation: England's " +
      "Indices of Deprivation 2025, the Welsh Index of Multiple Deprivation 2025 and the Scottish Index of " +
      "Multiple Deprivation 2020v2. Each one scores every small neighbourhood on several kinds of hardship and " +
      "ranks it against the rest of its own nation. homearea.info shows these indices as they are published.",
    why:
      "They are the governments' own measures, made by their statisticians, and the ones councils and charities " +
      "use. Nothing is added or taken out. England and Wales publish tenths, which are used as they are; " +
      "Scotland publishes only ranks, so homearea.info cuts them into tenths the way Scotland makes its own " +
      "overall tenths.",
    ingredients: [
      {
        name: "Income",
        what:
          "People living on low incomes, counted from benefit and tax credit claims. Its share of the overall " +
          "score: England 22.5%, Wales 22%, Scotland 28%.",
      },
      {
        name: "Employment",
        what:
          "Working-age people who want to work but can't: claiming unemployment benefits, or out of work because " +
          "of illness or disability. England 22.5%, Wales 20%, Scotland 28%.",
      },
      {
        name: "Education & skills",
        what:
          "School results, young people staying in education, and adults with few or no qualifications (in " +
          "England, also adults who can't speak English well). England 13.5%, Wales 14%, Scotland 14%.",
      },
      {
        name: "Health",
        what:
          "Early deaths, illness and disability, mental health and emergency hospital stays among the people " +
          "living there. England 13.5%, Wales 15%, Scotland 14%.",
      },
      {
        name: "Access to services",
        what:
          "How long it takes to reach everyday services such as a GP, shops and schools. England's version " +
          "(Barriers to Housing and Services) times the trips on foot, by bike and by public transport, adds " +
          "broadband speed and patients per GP, and also counts how hard it is to get a home: overcrowding, " +
          "homelessness and affordability. England 9.3%, Wales 10%, Scotland 9%.",
      },
      {
        name: "Crime",
        what:
          "Recorded crime for the number of people living there. England 9.3%, Scotland 5%. Wales measures it " +
          "within its Community safety domain (5%), which is shown on its own as \"Community safety\".",
      },
      {
        name: "Housing",
        what:
          "Wales and Scotland only: overcrowding, and homes in poor condition or with poor heating or energy " +
          "efficiency; Wales also counts whether people can afford to buy or rent. Wales 9%, Scotland 2%. In " +
          "England, housing counts within Barriers to Housing and Services and Living Environment.",
      },
      {
        name: "Living environment",
        what:
          "England's Living Environment (9.3%): homes in poor condition, with poor energy efficiency or without " +
          "outdoor space, air quality, noise, and road accidents injuring people on foot or bike. Wales's Physical " +
          "environment (5%) covers air quality, noise, flood risk and how near green space is. Scotland has no such domain.",
      },
    ],
    combined:
      "Each nation scores every domain, then adds the domains together with the weights above into one overall " +
      "score and ranks its neighbourhoods on it. The domains themselves are also ranked, so each one can be used " +
      "as a filter of its own.",
    leftOut:
      "Nothing is removed: these are the official indices as published. Some of their measures count disability " +
      "(the health and employment domains, and so the overall score), and England's education domain counts " +
      "adults who can't speak English well. Use those scores to understand an area, not to rule people out.",
    areas:
      "England's 33,755 and Wales's 1,917 Lower Layer Super Output Areas (the 2021 census's small neighbourhoods, " +
      "usually 1,000 to 3,000 people each), and Scotland's 6,976 data zones (2011 boundaries, usually 500 to " +
      "1,000 people each).",
    ranking: {
      scope: "nation",
      text:
        "Each neighbourhood is ranked only against the others in its own nation: every neighbourhood in England, " +
        "in Wales or in Scotland. 1 is the most deprived tenth of that nation, 10 the least deprived. So a 7 in " +
        "England and a 7 in Scotland or Wales aren't the same level of deprivation, and the scores don't line up " +
        "at the borders.",
    },
    years:
      "England: Indices of Deprivation 2025 (published October 2025). Wales: WIMD 2025 (published November 2025). " +
      "Scotland: SIMD 2020v2 (the 2020 index, as later revised). Each is built from figures from the years before it was published.",
    limits: [
      "Scotland's index dates from 2020 and uses 2011 neighbourhoods; a newer one hasn't been published yet.",
      "Not every nation has every domain: Wales has no figure for Crime (its Community safety is shown instead), England has none for Housing, and Scotland has none for Living environment.",
      "Tenths show how an area compares with the rest of its nation, not by how much: neighbouring tenths can be very close.",
      "The least deprived tenth has the fewest people in hardship; it isn't necessarily the wealthiest.",
      "One figure covers a whole neighbourhood of a few hundred homes, so a street can differ from its area's average.",
    ],
    sources: [
      {
        name: "English Indices of Deprivation 2025",
        publisher: "Ministry of Housing, Communities and Local Government",
        url: "https://www.gov.uk/government/statistics/english-indices-of-deprivation-2025",
      },
      {
        name: "Welsh Index of Multiple Deprivation 2025",
        publisher: "Welsh Government",
        url: "https://www.gov.wales/welsh-index-multiple-deprivation",
      },
      {
        name: "Scottish Index of Multiple Deprivation 2020v2",
        publisher: "Scottish Government",
        url: "https://www.gov.scot/collections/scottish-index-of-multiple-deprivation-2020/",
      },
      {
        name: "Lower Layer Super Output Area boundaries (December 2021)",
        publisher: "Office for National Statistics",
      },
      {
        name: "Data Zone Boundaries 2011",
        publisher: "Scottish Government",
      },
    ],
  },
  travel: {
    roads:
      "Roads and paths come from OpenStreetMap. Walking is at 3 mph (4.8 km/h). Cycling is at about 11.5 mph " +
      "(18.6 km/h), slower on unpaved paths and tracks. Driving uses each road's speed limit as mapped, or a usual " +
      "speed for its kind of road where none is mapped (70 mph on motorways, about 19 mph on residential streets). " +
      "On streets with a limit of 30 mph or less, drive times are tripled to allow for town traffic, junctions and " +
      "parking, and a minute is added to every drive. These settings were tuned in Great Britain against travel-time " +
      "maps from a commercial routing service: walking and cycling match them closely, driving less so (the areas " +
      "are about the right size, but differ in detail, most of all for short drives in town centres). There is no " +
      "live traffic.",
    publicTransport:
      "Timetables for every bus, coach, tram, Tube, DLR and ferry service come from the Department for " +
      "Transport's Bus Open Data Service, which covers Scotland and Wales as well as England. Trains, including " +
      "the London Overground and the Elizabeth line, come from the Rail Delivery Group's National Rail timetable, " +
      "converted by the open-source gb-transit project. They are read for an ordinary Tuesday away from public " +
      "holidays, for journeys arriving by 9am, with up to 15 minutes' walk at each end (or a ride to the station, where you choose one). These are timetables as " +
      "planned: delays and cancellations aren't counted.",
  },
  search:
    "Postcodes come from Ordnance Survey's Code-Point Open, one point for each full postcode. Street addresses " +
    "are the ones mapped in OpenStreetMap, so a house number may be missing where nobody has mapped it.",
};
