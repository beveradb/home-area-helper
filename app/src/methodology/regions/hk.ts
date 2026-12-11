import type { Methodology } from "../types";

export const methodology: Methodology = {
  measure: {
    title: "Household economic status",
    kind: "published",
    summary:
      "The General Household Economic Status Index (GHESI) 2021, made by the Health Bureau with the Census and " +
      "Statistics Department and the Rating and Valuation Department from the 2021 Population Census. It places every " +
      "household on a scale of how well-off it is, and publishes the average for each small area.",
    why:
      "GHESI is the government's own small-area measure of household means, so it is used as published. Its " +
      "ingredients are all about income, housing and property, not about who people are.",
    ingredients: [
      {
        name: "Income",
        what: "Household income for each member of the household.",
      },
      {
        name: "Type of housing",
        what: "Whether the home is private, subsidised for sale, public rental or temporary housing.",
      },
      {
        name: "Ownership",
        what: "Whether the home is owned outright.",
      },
      {
        name: "Living space",
        what: "Saleable floor area for each member of the household.",
      },
      {
        name: "Subdivided flats",
        what: "Whether the household lives in a subdivided unit.",
      },
      {
        name: "Live-in workers",
        what: "How many live-in workers, such as domestic helpers or drivers, the household has.",
      },
      {
        name: "Value of the home",
        what: "The flat's rateable value (its assessed rental value) for each square foot.",
      },
    ],
    combined:
      "The Health Bureau weights the seven ingredients (the weights were set by a panel of twelve experts; the method " +
      "is in BMC Public Health, December 2024) and puts each household in a sample of 248,000 census households into " +
      "a tenth of all households in Hong Kong. An area's figure " +
      "is the average of its households' tenths. homearea.info ranks the areas on that average into ten equal groups.",
    leftOut:
      "None of the ingredients is a protected characteristic. Education, occupation and employment are not in it " +
      "either: the Health Bureau left them out. Foreign domestic helpers, and people not living in ordinary households, " +
      "are not counted.",
    areas:
      "The 2021 Census's Small Subunit Groups: 2,252 areas of at least 400 people (about 1,300 in a typical one). " +
      "Seventy-two of them are two or more neighbouring groups the Health Bureau merged; a handful with too few " +
      "households have no figure.",
    ranking: {
      scope: "region",
      text:
        "Every area is compared with the rest of Hong Kong: its average household tenth is ranked among all 2,252 " +
        "areas, and 10 is the most well-off tenth of areas, 1 the least.",
    },
    years: "2021 Population Census; the method was published in December 2024.",
    limits: [
      "It is an average: an area of mixed private and public housing gets one figure in the middle.",
      "The figures are from 2021.",
      "It measures household means only; it says nothing about crime, schools or health.",
    ],
    sources: [
      {
        name: "General Household Economic Status Index (GHESI) 2021",
        publisher: "Health Bureau, HKSAR Government",
        url: "https://experience.arcgis.com/experience/b4c7643feb9043eb94b3add386c4b71c",
      },
      {
        name: "2021 Population Census, Small Subunit Group boundaries",
        publisher: "Census and Statistics Department",
        url: "https://portal.csdi.gov.hk",
      },
    ],
  },
  travel: {
    roads:
      "Roads and paths come from OpenStreetMap. Where a road's speed limit is mapped, driving uses it (up to a quarter above " +
      "the usual speed for that kind of road); elsewhere it assumes Hong Kong's general limit of 50 km/h, 80 on expressways, 70 on trunk roads and 40 on minor and " +
      "residential streets. These are " +
      "free-flowing speeds, with no allowance for traffic or parking, and driving times here have not been measured " +
      "against another route planner. Walking is about 4.8 km/h and cycling about 16 km/h.",
    publicTransport:
      "Timetables come from the Hong Kong Community GTFS, a free timetable feed rebuilt every day from the " +
      "government's open data and OpenStreetMap: the MTR, Light Rail, KMB, Citybus, New Lantao Bus, MTR Bus, ferries " +
      "and about half of the green minibus routes. The MTR's times are built from its published frequencies rather " +
      "than a timetable. The trams and the Peak Tram come from the Transport Department's own feed, which times only " +
      "each trip's first and last stop: the stops between are timed by distance. Red minibuses, which have no " +
      "timetable anywhere, and the other half of the green minibuses are missing. Times are for arriving by 9:00 on " +
      "an ordinary Tuesday, using services that run between 7:00 and 9:00.",
  },
  search:
    "Addresses come from the Address Lookup Service's buildings (Digital Policy Office), and housing estates, named " +
    "buildings and villages can be searched by name. Hong Kong has no postcodes. The register's addresses in Tseung " +
    "Kwan O and Tsing Yi are held back to test the search, so addresses there come from OpenStreetMap and may be less " +
    "exact.",
};
