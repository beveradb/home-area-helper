import type { Methodology } from "../types";

export const methodology: Methodology = {
  measure: {
    title: "Marginalisation",
    kind: "published",
    summary:
      "The urban marginalisation index 2020 (Índice de marginación urbana) of CONAPO, Mexico's National Population " +
      "Council: one score for every town and city census tract, from eleven measures in the 2020 census. Beside it " +
      "are two of homearea.info's own groupings of the same figures, education and housing.",
    why:
      "It is Mexico's official index of marginalisation for small urban areas, so it is used as CONAPO published it. " +
      "Every ingredient is a share of people or homes lacking something basic, and none is about who people are.",
    ingredients: [
      {
        name: "Schooling",
        what:
          "Children aged 6 to 14 who are not at school, and people aged 15 or over who did not finish basic education " +
          "(secundaria).",
      },
      {
        name: "Health cover",
        what: "People with no entitlement to health services.",
      },
      {
        name: "Basic services",
        what: "Homes without drainage, without electricity, or without piped water.",
      },
      {
        name: "Housing",
        what: "Homes with earth floors, and overcrowded homes.",
      },
      {
        name: "Household goods",
        what: "Homes without a fridge, without internet, or without a mobile phone.",
      },
    ],
    combined:
      "CONAPO combines the eleven shares into one score with a statistical distance method (DP2), in which a higher " +
      "score means less marginalisation, and publishes it in five grades from very high to very low. homearea.info " +
      "ranks the score itself into ten equal groups. The education and housing filters are homearea.info's own: " +
      "the two schooling shares, and the five shares about the home's drainage, electricity, water, floor and " +
      "crowding, each put on one scale and averaged with equal weights.",
    leftOut:
      "None of the ingredients is a protected characteristic: nothing about ethnicity, indigenous languages, " +
      "religion, disability or family make-up. The age band in the first measure only picks out school-age children.",
    areas:
      "INEGI's urban census tracts (AGEBs) of 2020: from a few blocks to a few dozen, typically about 1,500 people. " +
      "50,790 tracts in all 32 states, home to 98.9 million of Mexico's 126 million people. Tracts are numbered, so " +
      "each is named after the nearest neighbourhood (colonia) mapped in OpenStreetMap.",
    ranking: {
      scope: "region",
      text:
        "Every tract is compared with every other town and city tract in Mexico: 1 is the most marginalised tenth and " +
        "10 the least. The education and housing filters are ranked the same way.",
    },
    years: "2020 Population and Housing Census (INEGI); CONAPO's index for 2020.",
    limits: [
      "Towns and cities only. CONAPO scores villages and the countryside (places under 2,500 people) on a different " +
        "scale that can't be ranked with this one, so they are left unshaded.",
      "The figures are from 2020.",
      "It says nothing about crime or safety.",
    ],
    sources: [
      {
        name: "Índice de marginación urbana 2020",
        publisher: "CONAPO (Consejo Nacional de Población)",
        url: "https://www.gob.mx/conapo/documentos/indices-de-marginacion-2020-284372",
      },
      {
        name: "Marco Geoestadístico, Censo de Población y Vivienda 2020",
        publisher: "INEGI (Mexico's statistics and geography institute)",
      },
    ],
  },
  travel: {
    roads:
      "Roads and paths come from OpenStreetMap. Where a road's speed limit is mapped, driving uses it (up to a quarter above " +
      "the usual speed for that kind of road); elsewhere it assumes a typical limit for that kind of road: 110 km/h on autopistas, 90 on other highways, 50 to 70 on " +
      "main roads, 50 in town and 30 on local streets. These are free-flowing speeds, with no allowance for traffic " +
      "or parking, so in heavy traffic, as in Mexico City, driving takes longer than shown. Driving times here have not been measured " +
      "against another route planner. Walking is about 4.8 km/h and cycling about 16 km/h.",
    publicTransport:
      "There is no national timetable. Every timetable on Codeando México's transport data hub is read, which " +
      "mirrors the publishers' own files: Mexico City (Metro, Metrobús, RTP, trolleybus, light rail, Cablebús, the " +
      "suburban train and the concession corridors; El Insurgente), Guadalajara and the rest of Jalisco, Mérida, " +
      "Querétaro, Aguascalientes, Oaxaca, Zamora, Los Cabos and Jilotepec. Most give how often each route runs, not " +
      "exact departure times. Mexico City's main file runs only to the end of 2025, so it is read on a Tuesday in 2025 " +
      "(its frequencies hardly change); other files are read inside their own dates. Times are for arriving by 9:00 on Tuesday 15 December " +
      "2026, using services that run between 7:00 and 9:00, each on its own local clock. Five feeds with placeholder " +
      "times were left out (Toluca, Oaxaca's concession routes, Puerto Escondido, Uruapan and Zitácuaro), and no " +
      "open timetable was found for Monterrey, Puebla, León, Tijuana, Juárez or Torreón.",
  },
  search:
    "Addresses come from INEGI's geographic addresses (through OpenAddresses), written the Mexican way: the number " +
    "after the street, then the colonia and the postcode before the town. Each postcode is placed at the middle of its " +
    "addresses (codes with no address come from GeoNames). INEGI's addresses in Irapuato and Lagos de Moreno are held back to test the search, so addresses there " +
    "come from OpenStreetMap and may be less exact.",
};
