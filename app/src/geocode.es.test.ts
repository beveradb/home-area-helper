/**
 * Spanish addresses as people write them (`geocode.language: "es"`): abbreviations ("C/",
 * "Avda."), "nº", "s/n", a comma between street and number, floor and door after it; and the
 * names shards a build splits by three letters (`geocode.namesSplit`).
 */
import { describe, expect, test } from "vitest";
import { Geocoder, nameKey, tidySpanish } from "./geocode";

describe("tidySpanish", () => {
  test("abbreviations spelled out", () => {
    expect(tidySpanish("C/ Mayor 5, Madrid")).toBe("Calle Mayor 5, Madrid");
    expect(tidySpanish("c/mayor 5")).toBe("Calle mayor 5");
    expect(tidySpanish("Avda. de la Constitución 12, Sevilla")).toBe("Avenida de la Constitución 12, Sevilla");
    expect(tidySpanish("Av Diagonal 640, Barcelona")).toBe("Avenida Diagonal 640, Barcelona");
    expect(tidySpanish("Pza. Mayor 1")).toBe("Plaza Mayor 1");
    expect(tidySpanish("Pº de la Castellana 100")).toBe("Paseo de la Castellana 100");
    expect(tidySpanish("Ctra. de Valencia 3")).toBe("Carretera de Valencia 3");
    expect(tidySpanish("Pg. de Gràcia 43, Barcelona")).toBe("Passeig de Gràcia 43, Barcelona");
    expect(tidySpanish("Urb. Los Pinos 7")).toBe("Urbanización Los Pinos 7");
  });
  test("words that are part of a name are left alone", () => {
    expect(tidySpanish("Calle Avellaneda 3")).toBe("Calle Avellaneda 3");
    expect(tidySpanish("Plaza Clavel 2")).toBe("Plaza Clavel 2");
    expect(tidySpanish("Calle Ponzano 12a, Madrid")).toBe("Calle Ponzano 12a, Madrid");
    expect(tidySpanish("Calle Dos de Mayo 4")).toBe("Calle Dos de Mayo 4");
    // a street named after a date keeps its date: the door number, the last number, is put first
    expect(tidySpanish("Avenida 1º de Mayo 5")).toBe("5 Avenida 1º de Mayo");
    expect(tidySpanish("Calle 5 de Mayo 12, Cuauhtémoc")).toBe("12 Calle 5 de Mayo, Cuauhtémoc");
    expect(tidySpanish("16 de Septiembre 45")).toBe("45 16 de Septiembre");
    expect(tidySpanish("Calle 5 de Mayo")).toBe("Calle 5 de Mayo");
  });
  test("Mexico's forms: #, Int., Depto., C.P., Col., and its short kinds of street", () => {
    expect(tidySpanish("Insurgentes Sur #1602 Int. 4")).toBe("Insurgentes Sur 1602");
    expect(tidySpanish("Av. Álvaro Obregón No. 123 Depto. 302, Col. Roma Norte, C.P. 06700, CDMX")).toBe("Avenida Álvaro Obregón 123, 06700, Ciudad de México");
    expect(tidySpanish("Blvd. Agua Caliente 4558")).toBe("Boulevard Agua Caliente 4558");
    expect(tidySpanish("Calz. de Tlalpan 3000")).toBe("Calzada de Tlalpan 3000");
    expect(tidySpanish("Priv. Pino 3")).toBe("Privada Pino 3");
    expect(tidySpanish("Cda. Pino 3")).toBe("Cerrada Pino 3");
    expect(tidySpanish("Prol. Reforma 1000")).toBe("Prolongación Reforma 1000");
    expect(tidySpanish("Calle Colón 5")).toBe("Calle Colón 5");
    expect(tidySpanish("Regina 32, CDMX")).toBe("Regina 32, Ciudad de México");
    // the colonia, marked or the town's centre, between the street and the town is left out; a last part stays
    expect(tidySpanish("Av. 5 de Mayo #32, Centro, CDMX")).toBe("32 Avenida 5 de Mayo, Ciudad de México");
    expect(tidySpanish("Durango 200, Col. Roma Norte, 06700 Ciudad de México")).toBe("Durango 200, 06700 Ciudad de México");
    expect(tidySpanish("Calle Mayor 5, Centro")).toBe("Calle Mayor 5, Centro");
    expect(tidySpanish("Calle Mayor 5, Barrio de Salamanca, Madrid")).toBe("Calle Mayor 5, Madrid");
    // Mérida's numbered streets: the door after "#" goes first; the cross streets are left out
    expect(tidySpanish("Calle 60 #500 x 55 y 57, Centro, Mérida, Yuc.")).toBe("500 Calle 60, Mérida, Yucatán");
    expect(tidySpanish("Calle 60 No. 500, Mérida")).toBe("500 Calle 60, Mérida");
    // a state's short form at the end
    expect(tidySpanish("Calle Morelos 100, Centro, Monterrey, N.L.")).toBe("Calle Morelos 100, Monterrey, Nuevo León");
    expect(tidySpanish("Hidalgo 5, León, Gto.")).toBe("Hidalgo 5, León, Guanajuato");
    expect(tidySpanish("Calle Sol 3, Toluca, Edo. Méx.")).toBe("Calle Sol 3, Toluca, Estado de México");
    expect(tidySpanish("Calle Mayor 5, Sin")).toBe("Calle Mayor 5, Sin"); // not a short form: no dot, not capitals
    expect(tidySpanish("Regina 32, 06090 Ciudad de México, CDMX")).toBe("Regina 32, 06090 Ciudad de México");
  });
  test("Chile's forms: Pje., Depto., Of., Block, the region at the end", () => {
    expect(tidySpanish("Av. Providencia 1234, Providencia, Santiago")).toBe("Avenida Providencia 1234, Providencia, Santiago");
    expect(tidySpanish("Av. Providencia 1234 Depto. 502, Providencia, Región Metropolitana")).toBe("Avenida Providencia 1234, Providencia");
    expect(tidySpanish("Pje. Los Aromos 321, Maipú, Santiago, RM")).toBe("Pasaje Los Aromos 321, Maipú, Santiago");
    expect(tidySpanish("Psje. Los Aromos 321, Maipú")).toBe("Pasaje Los Aromos 321, Maipú");
    expect(tidySpanish("Avenida Apoquindo 3000, Of. 301, Las Condes")).toBe("Avenida Apoquindo 3000, Las Condes");
    expect(tidySpanish("Los Jazmines 1500 Block 3 Depto 21, La Florida")).toBe("Los Jazmines 1500, La Florida");
    expect(tidySpanish("Avda. Libertador B. O'Higgins 1234, Santiago")).toBe("Avenida Libertador Bernardo O'Higgins 1234, Santiago");
    expect(tidySpanish("Gral. Bustamante 24, Providencia")).toBe("General Bustamante 24, Providencia");
    expect(tidySpanish("Calle Valparaíso 50, Viña del Mar, V Región")).toBe("Calle Valparaíso 50, Viña del Mar");
    expect(tidySpanish("Prat 100, Concepción, Región del Biobío")).toBe("Prat 100, Concepción");
    // a region alone after the street is the place asked for
    expect(tidySpanish("Calle Mayor 5, Región de Murcia")).toBe("Calle Mayor 5, Región de Murcia");
  });
  test("nº and s/n", () => {
    expect(tidySpanish("Calle Mayor nº 5, Madrid")).toBe("Calle Mayor 5, Madrid");
    expect(tidySpanish("Calle Mayor, nº 5, Madrid")).toBe("Calle Mayor 5, Madrid");
    expect(tidySpanish("Calle Mayor núm. 5")).toBe("Calle Mayor 5");
    expect(tidySpanish("Calle Mayor s/n, Madrid")).toBe("Calle Mayor, Madrid");
  });
  test("a comma between the street and its number", () => {
    expect(tidySpanish("C/ Mayor, 5")).toBe("Calle Mayor 5");
    expect(tidySpanish("Calle Mayor, 5, 28013 Madrid")).toBe("Calle Mayor 5, 28013 Madrid");
    expect(tidySpanish("Calle Mayor, 28013 Madrid")).toBe("Calle Mayor, 28013 Madrid");
  });
  test("floor and door after the number", () => {
    expect(tidySpanish("Calle Mayor 5, 3º 2ª, Madrid")).toBe("Calle Mayor 5, Madrid");
    expect(tidySpanish("Calle Mayor 5 3º B, Madrid")).toBe("Calle Mayor 5, Madrid");
    expect(tidySpanish("C/ Mayor, 5, 2º izq., 28013 Madrid")).toBe("Calle Mayor 5, 28013 Madrid");
    expect(tidySpanish("Calle Mayor 5, bajo B")).toBe("Calle Mayor 5");
    expect(tidySpanish("Carrer de Balmes 120, 4t 1a, Barcelona")).toBe("Carrer de Balmes 120, Barcelona");
    expect(tidySpanish("Calle Mayor 5, esc. A, 3º D")).toBe("Calle Mayor 5");
  });
});

describe("names shards split by three letters", () => {
  test("nameKey", () => {
    expect(nameKey("casas")).toBe("ca");
    expect(nameKey("casas", ["ca"])).toBe("cas");
    expect(nameKey("ca", ["ca"])).toBe("ca_");
    expect(nameKey("toledo", new Set(["ca"]))).toBe("to");
  });
  test("a name in a split shard is found", async () => {
    const asked: string[] = [];
    const files: Record<string, unknown> = {
      "geocode/names/cas.json": [["Casas de Haro", "village", -2.25, 39.33, 1000, "Cuenca"]],
      "geocode/names/ha.json": [["Casas de Haro", "village", -2.25, 39.33, 1000, "Cuenca"]],
    };
    const fetchFn = (async (url: string) => {
      const path = String(url).replace("https://data.test/r/", "");
      asked.push(path);
      const body = files[path];
      return { ok: body !== undefined, status: body === undefined ? 404 : 200, json: async () => body } as Response;
    }) as unknown as typeof fetch;
    const g = new Geocoder("https://data.test/r", fetchFn, { language: "es", namesSplit: ["ca"] });
    const r = await g.search("Casas de Haro");
    expect(r[0]).toMatchObject({ label: "Casas de Haro" });
    expect(asked).toContain("geocode/names/cas.json");
    expect(asked).not.toContain("geocode/names/ca.json");
  });
});

test("a name that starts with an article is looked up by its next word", async () => {
  const asked: string[] = [];
  const fetchFn = (async (url: string) => {
    const path = String(url).replace("https://data.test/r/", "");
    asked.push(path);
    const body = path === "geocode/names/ej.json" ? [["El Ejido", "town", -2.8, 36.77, 20000, ""]] : undefined;
    return { ok: body !== undefined, status: body === undefined ? 404 : 200, json: async () => body } as Response;
  }) as unknown as typeof fetch;
  const g = new Geocoder("https://data.test/r", fetchFn, { language: "es" });
  expect((await g.search("El Ejido"))[0]).toMatchObject({ label: "El Ejido" });
  expect(asked).not.toContain("geocode/names/el.json");
});
