/**
 * The launch cast: people who might turn up in the first week, what they'd type, and what a local
 * would call a believable answer. `at` is where the place really is (from general knowledge, not
 * from our data), so a search that picks a namesake shows up. `check` is a second place, with the
 * minutes a local would expect. Bounds are wide on purpose: they catch wrong, not imprecise.
 */
export type Way = "walk" | "cycle" | "drive" | "transit" | "train";
export interface Person {
  id: string;
  who: string;
  path: string;
  tz: string;
  /** what they need to get to, as they'd type it; none: they only want a good area */
  to?: { types: string; at: [number, number]; way: Way; min: number }[];
  /** no commute: the town they'd look in */
  around?: { types: string; at: [number, number]; miles?: string };
  /** a neighbourhood choice, by its place in the list of levels (0 = Any) */
  level?: { group?: string; nth: number };
  walkable?: boolean;
  check?: { types: string; min: [number, number] };
  device?: "iphone" | "pixel" | "desktop" | "firefox" | "safari";
}
const NY = "America/New_York", CH = "America/Chicago", DV = "America/Denver", LA = "America/Los_Angeles", UK = "Europe/London";

export const PEOPLE: Person[] = [
  // Great Britain
  { id: "gb-canary", who: "analyst starting at Canary Wharf, by Tube", path: "/gb", tz: UK, to: [{ types: "Canary Wharf", at: [-0.0195, 51.5049], way: "transit", min: 45 }], check: { types: "Greenwich station", min: [8, 40] } },
  { id: "gb-manchester", who: "nurse at Manchester Royal Infirmary, by bus and tram", path: "/gb", tz: UK, to: [{ types: "Manchester Royal Infirmary", at: [-2.2257, 53.4627], way: "transit", min: 30 }], level: { nth: 1 }, check: { types: "Chorlton-cum-Hardy", min: [15, 50] }, device: "pixel" },
  { id: "gb-edinburgh", who: "student at Edinburgh, on foot", path: "/gb", tz: UK, to: [{ types: "University of Edinburgh", at: [-3.187, 55.9445], way: "walk", min: 20 }], check: { types: "Marchmont, Edinburgh", min: [5, 25] } },
  { id: "gb-cardiff-family", who: "family, school run by car in Cardiff, good area", path: "/gb", tz: UK, to: [{ types: "CF10 3NQ", at: [-3.18, 51.485], way: "drive", min: 20 }], level: { nth: 2 }, device: "desktop" },
  { id: "gb-couple", who: "couple: one in Bristol, one in Bath, by train and car", path: "/gb", tz: UK, to: [{ types: "Bristol Temple Meads", at: [-2.5813, 51.4491], way: "train", min: 45 }, { types: "Bath Spa station", at: [-2.357, 51.3777], way: "drive", min: 45 }], device: "pixel" },
  { id: "gb-brighton", who: "remote worker who wants walkable Brighton", path: "/gb", tz: UK, around: { types: "Brighton", at: [-0.14, 50.827], miles: "3" }, walkable: true },
  { id: "gb-inverness", who: "doctor moving to the Highlands, by car", path: "/gb", tz: UK, to: [{ types: "Raigmore Hospital", at: [-4.193, 57.474], way: "drive", min: 30 }], device: "firefox" },
  { id: "gb-address", who: "pastes a full London office address", path: "/gb", tz: UK, to: [{ types: "1 Finsbury Avenue, London EC2M 2PF", at: [-0.0835, 51.5195], way: "cycle", min: 30 }], check: { types: "Hackney Central station", min: [12, 30] }, device: "safari" },
  // USA
  { id: "ny-empire", who: "marketer at the Empire State Building, by subway", path: "/us/ny", tz: NY, to: [{ types: "350 5th Ave, New York, NY 10118", at: [-73.9857, 40.7484], way: "transit", min: 45 }], check: { types: "Grand Army Plaza, Brooklyn", min: [20, 50] } },
  { id: "il-loop", who: "consultant at Willis Tower, by L", path: "/us/il", tz: CH, to: [{ types: "Willis Tower", at: [-87.6359, 41.8789], way: "transit", min: 45 }], level: { nth: 1 }, check: { types: "Wicker Park, Chicago", min: [12, 45] }, device: "pixel" },
  { id: "ca-sf", who: "engineer at Salesforce Tower, by BART and Muni", path: "/us/ca", tz: LA, to: [{ types: "Salesforce Tower", at: [-122.3969, 37.7897], way: "transit", min: 45 }], check: { types: "Rockridge, Oakland", min: [18, 50] } },
  { id: "ca-la", who: "producer in Century City, drives", path: "/us/ca", tz: LA, to: [{ types: "10250 Santa Monica Blvd, Los Angeles, CA 90067", at: [-118.4188, 34.059], way: "drive", min: 30 }], level: { nth: 1 }, device: "desktop" },
  { id: "wa-seattle", who: "Amazon hire, bus or light rail", path: "/us/wa", tz: LA, to: [{ types: "410 Terry Ave N, Seattle, WA 98109", at: [-122.3367, 47.6223], way: "transit", min: 30 }], check: { types: "Capitol Hill, Seattle", min: [5, 35] }, device: "pixel" },
  { id: "ma-boston", who: "resident at Mass General, by T", path: "/us/ma", tz: NY, to: [{ types: "Massachusetts General Hospital", at: [-71.0688, 42.3632], way: "transit", min: 30 }], check: { types: "Davis Square, Somerville", min: [12, 40] } },
  { id: "dc-union", who: "Hill staffer, Metro to Union Station", path: "/us/dc", tz: NY, to: [{ types: "Union Station", at: [-77.0063, 38.8977], way: "transit", min: 30 }], level: { nth: 1 }, device: "firefox" },
  { id: "co-denver", who: "couple in Denver: one downtown by train, one at DTC by car", path: "/us/co", tz: DV, to: [{ types: "Denver Union Station", at: [-105.0002, 39.7527], way: "transit", min: 45 }, { types: "Greenwood Village", at: [-104.91, 39.61], way: "drive", min: 30 }], device: "desktop" },
  { id: "tx-austin", who: "grad student at UT Austin, by bike", path: "/us/tx", tz: CH, to: [{ types: "University of Texas at Austin", at: [-97.7341, 30.2849], way: "cycle", min: 20 }], check: { types: "Hyde Park, Austin", min: [4, 20] } },
  { id: "az-phoenix", who: "nurse at Mayo Clinic in Phoenix, drives", path: "/us/az", tz: "America/Phoenix", to: [{ types: "5777 E Mayo Blvd, Phoenix, AZ 85054", at: [-111.955, 33.661], way: "drive", min: 30 }], level: { nth: 2 }, device: "pixel" },
  { id: "ga-atlanta", who: "researcher at the CDC, drives", path: "/us/ga", tz: NY, to: [{ types: "1600 Clifton Rd, Atlanta, GA 30329", at: [-84.3262, 33.7995], way: "drive", min: 30 }], check: { types: "Decatur, GA", min: [5, 25] } },
  { id: "mt-bozeman", who: "professor moving to a small mountain city", path: "/us/mt", tz: DV, to: [{ types: "Montana State University", at: [-111.05, 45.667], way: "drive", min: 20 }], device: "safari" },
  { id: "hi-honolulu", who: "nurse in Honolulu, by bus", path: "/us/hi", tz: "Pacific/Honolulu", to: [{ types: "Queen's Medical Center", at: [-157.854, 21.308], way: "transit", min: 30 }], device: "pixel" },
  { id: "ak-anchorage", who: "engineer in Anchorage, drives", path: "/us/ak", tz: "America/Anchorage", to: [{ types: "Providence Alaska Medical Center", at: [-149.82, 61.188], way: "drive", min: 20 }], device: "desktop" },
  { id: "tn-nashville", who: "musician, remote, walkable Nashville", path: "/us/tn", tz: CH, around: { types: "Nashville", at: [-86.78, 36.165], miles: "5" }, walkable: true },
  { id: "la-neworleans", who: "chef, no car, New Orleans", path: "/us/la", tz: CH, to: [{ types: "French Quarter, New Orleans", at: [-90.0645, 29.958], way: "cycle", min: 20 }], level: { nth: 1 }, device: "pixel" },
  { id: "mo-kansas", who: "family in Kansas City, school first", path: "/us/mo", tz: CH, around: { types: "Kansas City, MO", at: [-94.578, 39.1], miles: "10" }, level: { nth: 3 }, device: "desktop" },
  { id: "nc-asheville", who: "retiree looking round Asheville", path: "/us/nc", tz: NY, around: { types: "Asheville", at: [-82.554, 35.595], miles: "5" }, level: { nth: 1 }, device: "firefox" },
  { id: "nd-fargo", who: "student in Fargo, on foot in winter", path: "/us/nd", tz: CH, to: [{ types: "North Dakota State University", at: [-96.803, 46.897], way: "walk", min: 20 }] },
  // Canada
  { id: "ca-toronto", who: "analyst in downtown Toronto, by TTC", path: "/ca", tz: "America/Toronto", to: [{ types: "Union Station, Toronto", at: [-79.3806, 43.6453], way: "transit", min: 45 }], check: { types: "High Park, Toronto", min: [15, 50] }, device: "pixel" },
  { id: "ca-vancouver", who: "designer in Gastown, SkyTrain", path: "/ca", tz: "America/Vancouver", to: [{ types: "Waterfront Station, Vancouver", at: [-123.1116, 49.2859], way: "transit", min: 45 }], check: { types: "Metrotown", min: [18, 50] } },
  { id: "ca-montreal", who: "étudiante à McGill, métro", path: "/ca", tz: "America/Toronto", to: [{ types: "McGill University", at: [-73.5772, 45.5048], way: "transit", min: 30 }], device: "desktop" },
  // Europe
  { id: "ie-dublin", who: "Google hire in Dublin, bus and DART", path: "/ie", tz: "Europe/Dublin", to: [{ types: "Grand Canal Dock", at: [-6.2375, 53.3397], way: "transit", min: 45 }], level: { nth: 1 }, check: { types: "Dún Laoghaire", min: [15, 50] } },
  { id: "nir-derry", who: "nurse in Derry, drives", path: "/nir", tz: UK, to: [{ types: "Altnagelvin Hospital", at: [-7.29, 54.986], way: "drive", min: 20 }], level: { nth: 1 }, device: "pixel" },
  { id: "nl-amsterdam", who: "expat at the Zuidas, transit", path: "/nl", tz: "Europe/Amsterdam", to: [{ types: "Amsterdam Zuid", at: [4.873, 52.339], way: "transit", min: 30 }], check: { types: "Haarlem", min: [20, 60] } },
  { id: "be-brussels", who: "stagiaire at the Commission, transit", path: "/be", tz: "Europe/Brussels", to: [{ types: "Rue de la Loi 200, 1000 Bruxelles", at: [4.3826, 50.8435], way: "transit", min: 30 }], check: { types: "Ixelles", min: [5, 40] }, device: "pixel" },
  { id: "lu-city", who: "fund accountant, by tram and bus", path: "/lu", tz: "Europe/Luxembourg", to: [{ types: "Gare de Luxembourg", at: [6.134, 49.6], way: "transit", min: 30 }], device: "desktop" },
  { id: "fr-paris", who: "cadre à La Défense, RER et métro", path: "/fr", tz: "Europe/Paris", to: [{ types: "La Défense", at: [2.238, 48.892], way: "transit", min: 45 }], level: { nth: 1 }, check: { types: "Vincennes", min: [20, 60] } },
  { id: "fr-toulouse", who: "Airbus engineer, drives", path: "/fr", tz: "Europe/Paris", to: [{ types: "Blagnac", at: [1.39, 43.635], way: "drive", min: 30 }], device: "firefox" },
  { id: "de-munich", who: "engineer in Munich, U-Bahn", path: "/de", tz: "Europe/Berlin", to: [{ types: "Marienplatz, München", at: [11.5755, 48.1373], way: "transit", min: 30 }], check: { types: "Schwabing", min: [5, 35] } },
  { id: "de-hamburg", who: "Paar in Hamburg: bike and train", path: "/de", tz: "Europe/Berlin", to: [{ types: "Hamburg Hauptbahnhof", at: [10.0068, 53.5528], way: "transit", min: 45 }, { types: "Altona", at: [9.935, 53.552], way: "cycle", min: 30 }], device: "pixel" },
  { id: "at-graz", who: "student in Graz, bike", path: "/at", tz: "Europe/Vienna", to: [{ types: "Hauptplatz, Graz", at: [15.4383, 47.0709], way: "cycle", min: 20 }] },
  { id: "ch-geneva", who: "UN staff in Geneva, tram", path: "/ch", tz: "Europe/Zurich", to: [{ types: "Gare Cornavin, Genève", at: [6.1424, 46.2102], way: "transit", min: 30 }], device: "safari" },
  { id: "es-barcelona", who: "nómada digital in Barcelona, metro", path: "/es", tz: "Europe/Madrid", to: [{ types: "Plaça de Catalunya", at: [2.17, 41.387], way: "transit", min: 30 }], level: { nth: 1 }, check: { types: "Gràcia, Barcelona", min: [5, 35] } },
  { id: "es-valencia", who: "familia near Valencia, drives", path: "/es", tz: "Europe/Madrid", to: [{ types: "Hospital La Fe, Valencia", at: [-0.3765, 39.4435], way: "drive", min: 20 }], device: "pixel" },
  { id: "pt-porto", who: "developer in Porto, metro", path: "/pt", tz: "Europe/Lisbon", to: [{ types: "Trindade, Porto", at: [-8.6095, 41.152], way: "transit", min: 30 }], device: "pixel" },
  { id: "it-milan", who: "designer in Milan, metro", path: "/it", tz: "Europe/Rome", to: [{ types: "Piazza del Duomo, Milano", at: [9.19, 45.4642], way: "transit", min: 30 }], check: { types: "Navigli, Milano", min: [8, 40] } },
  { id: "it-rome", who: "impiegato near Termini, by metro and bus", path: "/it", tz: "Europe/Rome", to: [{ types: "Stazione Termini", at: [12.5018, 41.901], way: "transit", min: 45 }], level: { nth: 1 }, device: "desktop" },
  { id: "pl-warsaw", who: "programistka in Warsaw, tram and metro", path: "/pl", tz: "Europe/Warsaw", to: [{ types: "Warszawa Centralna", at: [21.0031, 52.2288], way: "transit", min: 30 }], check: { types: "Mokotów", min: [5, 40] }, device: "pixel" },
  { id: "pl-krakow", who: "student in Kraków, walks", path: "/pl", tz: "Europe/Warsaw", to: [{ types: "Rynek Główny, Kraków", at: [19.937, 50.0617], way: "walk", min: 30 }] },
  { id: "cz-prague", who: "expat in Prague, tram and metro", path: "/cz", tz: "Europe/Prague", to: [{ types: "Václavské náměstí, Praha", at: [14.428, 50.0813], way: "transit", min: 30 }], level: { nth: 1 }, check: { types: "Vinohrady", min: [4, 35] } },
  { id: "ee-tallinn", who: "startup hire in Tallinn, tram", path: "/ee", tz: "Europe/Tallinn", to: [{ types: "Balti jaam", at: [24.737, 59.44], way: "transit", min: 30 }], device: "pixel" },
  { id: "fi-helsinki", who: "game developer in Helsinki, metro", path: "/fi", tz: "Europe/Helsinki", to: [{ types: "Kamppi", at: [24.932, 60.1685], way: "transit", min: 30 }], check: { types: "Tapiola", min: [12, 45] } },
  { id: "se-gothenburg", who: "Volvo engineer, tram", path: "/se", tz: "Europe/Stockholm", to: [{ types: "Göteborgs Centralstation", at: [11.974, 57.709], way: "transit", min: 30 }], device: "desktop" },
  { id: "no-bergen", who: "nurse in Bergen, light rail", path: "/no", tz: "Europe/Oslo", to: [{ types: "Haukeland universitetssjukehus", at: [5.358, 60.375], way: "transit", min: 30 }], device: "pixel" },
  { id: "dk-copenhagen", who: "Novo hire in Copenhagen, bike", path: "/dk", tz: "Europe/Copenhagen", to: [{ types: "Nørreport Station", at: [12.5716, 55.6833], way: "cycle", min: 20 }], check: { types: "Frederiksberg", min: [4, 25] } },
  { id: "is-reykjavik", who: "seasonal worker in Reykjavík, on foot", path: "/is", tz: "Atlantic/Reykjavik", to: [{ types: "Harpa", at: [-21.9327, 64.1504], way: "walk", min: 20 }], device: "pixel" },
  // Asia-Pacific and Latin America
  { id: "au-melbourne", who: "barista in Melbourne CBD, tram and train", path: "/au", tz: "Australia/Melbourne", to: [{ types: "Flinders Street Station", at: [144.9671, -37.8183], way: "transit", min: 30 }], level: { nth: 1 }, check: { types: "Brunswick, VIC", min: [12, 50] } },
  { id: "au-perth", who: "miner's family in Perth, drives", path: "/au", tz: "Australia/Perth", to: [{ types: "Perth Airport", at: [115.967, -31.94], way: "drive", min: 30 }], device: "pixel" },
  { id: "nz-wellington", who: "public servant in Wellington, train and bus", path: "/nz", tz: "Pacific/Auckland", to: [{ types: "Wellington Railway Station", at: [174.7805, -41.279], way: "transit", min: 30 }], level: { nth: 1 }, check: { types: "Petone", min: [10, 40] } },
  { id: "sg-raffles", who: "banker at Raffles Place, MRT", path: "/sg", tz: "Asia/Singapore", to: [{ types: "Raffles Place", at: [103.8515, 1.2839], way: "transit", min: 30 }], check: { types: "Tiong Bahru", min: [8, 35] } },
  { id: "sg-postcode", who: "types a Singapore postal code", path: "/sg", tz: "Asia/Singapore", to: [{ types: "018989", at: [103.859, 1.2816], way: "transit", min: 45 }], device: "pixel" },
  { id: "hk-central", who: "lawyer in Central, MTR", path: "/hk", tz: "Asia/Hong_Kong", to: [{ types: "Central Station", at: [114.158, 22.282], way: "transit", min: 30 }], check: { types: "Sai Ying Pun", min: [4, 30] } },
  { id: "mx-guadalajara", who: "ingeniera in Guadalajara, tren ligero", path: "/mx", tz: "America/Mexico_City", to: [{ types: "Catedral de Guadalajara", at: [-103.347, 20.677], way: "transit", min: 30 }], device: "pixel" },
  { id: "mx-monterrey", who: "drives in Monterrey, no timetables there", path: "/mx", tz: "America/Monterrey", to: [{ types: "Macroplaza, Monterrey", at: [-100.31, 25.668], way: "drive", min: 20 }], device: "desktop" },
  { id: "cl-santiago", who: "abogada at Costanera Center, metro", path: "/cl", tz: "America/Santiago", to: [{ types: "Costanera Center", at: [-70.6065, -33.4175], way: "transit", min: 45 }], level: { nth: 1 }, check: { types: "Ñuñoa", min: [10, 50] } },
  { id: "br-saopaulo", who: "analista on Avenida Paulista, metrô", path: "/br", tz: "America/Sao_Paulo", to: [{ types: "Avenida Paulista, 1000, São Paulo", at: [-46.6528, -23.5655], way: "transit", min: 45 }], level: { nth: 1 }, device: "pixel" },
  { id: "br-rio", who: "remote worker in Copacabana", path: "/br", tz: "America/Sao_Paulo", around: { types: "Copacabana", at: [-43.185, -22.97], miles: "3" }, walkable: true },
];
