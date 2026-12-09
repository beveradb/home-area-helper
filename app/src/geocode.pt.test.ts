/**
 * Portuguese addresses as people write them (`geocode.language: "pt"`): short forms ("R.",
 * "Av.", "Dr."), "nº", "s/n", a comma between street and number, floor and side after it.
 */
import { describe, expect, test } from "vitest";
import { Geocoder, tidyPortuguese } from "./geocode";

describe("tidyPortuguese", () => {
  test("kinds of street spelled out", () => {
    expect(tidyPortuguese("R. Augusta 100, 1100-053 Lisboa")).toBe("Rua Augusta 100, 1100-053 Lisboa");
    expect(tidyPortuguese("R Augusta 100")).toBe("Rua Augusta 100");
    expect(tidyPortuguese("Av. da Liberdade 110, Lisboa")).toBe("Avenida da Liberdade 110, Lisboa");
    expect(tidyPortuguese("Avª dos Aliados 20")).toBe("Avenida dos Aliados 20");
    expect(tidyPortuguese("Pç. do Comércio")).toBe("Praça do Comércio");
    expect(tidyPortuguese("Tv. do Carmo 3")).toBe("Travessa do Carmo 3");
    expect(tidyPortuguese("Lg. do Chiado 12")).toBe("Largo do Chiado 12");
    expect(tidyPortuguese("Estr. de Benfica 500")).toBe("Estrada de Benfica 500");
    expect(tidyPortuguese("Calç. do Combro 7")).toBe("Calçada do Combro 7");
    expect(tidyPortuguese("Pct. das Flores 2")).toBe("Praceta das Flores 2");
  });
  test("titles spelled out, D. left out", () => {
    expect(tidyPortuguese("Av. Dr. Miguel Bombarda 5")).toBe("Avenida Doutor Miguel Bombarda 5");
    expect(tidyPortuguese("R. Eng. Ferreira Dias 10")).toBe("Rua Engenheiro Ferreira Dias 10");
    expect(tidyPortuguese("R. Prof. Mota Pinto 2")).toBe("Rua Professor Mota Pinto 2");
    expect(tidyPortuguese("R. de S. Bento 200")).toBe("Rua de São Bento 200");
    expect(tidyPortuguese("Av. D. João II 30")).toBe("Avenida João II 30");
  });
  test("words that are part of a name are left alone", () => {
    expect(tidyPortuguese("Rua Avelino Cunhal 3")).toBe("Rua Avelino Cunhal 3");
    expect(tidyPortuguese("Rua de Santa Catarina 123, Porto")).toBe("Rua de Santa Catarina 123, Porto");
    expect(tidyPortuguese("Estrela, Lisboa")).toBe("Estrela, Lisboa");
    expect(tidyPortuguese("Rossio")).toBe("Rossio");
  });
  test("nº and s/n", () => {
    expect(tidyPortuguese("Rua Augusta nº 100, Lisboa")).toBe("Rua Augusta 100, Lisboa");
    expect(tidyPortuguese("Rua Augusta, n.º 100, Lisboa")).toBe("Rua Augusta 100, Lisboa");
    expect(tidyPortuguese("Rua Augusta s/n, Lisboa")).toBe("Rua Augusta, Lisboa");
  });
  test("a comma between the street and its number", () => {
    expect(tidyPortuguese("Rua Augusta, 100")).toBe("Rua Augusta 100");
    expect(tidyPortuguese("Rua Augusta, 100, 1100-053 Lisboa")).toBe("Rua Augusta 100, 1100-053 Lisboa");
    expect(tidyPortuguese("Rua Augusta, 1100-053 Lisboa")).toBe("Rua Augusta, 1100-053 Lisboa");
  });
  test("floor and side after the number", () => {
    expect(tidyPortuguese("Rua de Santa Catarina 123, 2.º Esq., Porto")).toBe("Rua de Santa Catarina 123, Porto");
    expect(tidyPortuguese("Rua Augusta 100 3º Dto, Lisboa")).toBe("Rua Augusta 100, Lisboa");
    expect(tidyPortuguese("Rua Augusta 100, r/c, Lisboa")).toBe("Rua Augusta 100, Lisboa");
    expect(tidyPortuguese("Rua Augusta, 100, 1º A, 1100-053 Lisboa")).toBe("Rua Augusta 100, 1100-053 Lisboa");
    expect(tidyPortuguese("Rua Augusta 100 2 Esq")).toBe("Rua Augusta 100");
  });
});

const find = { find: "geocode/find/{key}.json", findKeys: "geocode/find/keys/{c}.json", addr: "geocode/addr/{key}.json", addrKeys: "geocode/addr/keys/{c}.json" };

function geocoder(files: Record<string, unknown>) {
  const fetchFn = (async (url: string) => {
    const body = files[String(url).replace("https://data.test/r/", "")];
    return { ok: body !== undefined, status: body === undefined ? 404 : 200, json: async () => body } as Response;
  }) as unknown as typeof fetch;
  return new Geocoder("https://data.test/r", fetchFn, { language: "pt", find, countryNames: ["Portugal", "PT"] });
}

const files: Record<string, unknown> = {
  "geocode/names/po.json": [["Porto", "city", -8.611, 41.149, 230000, "", "", 0]],
  "geocode/names/li.json": [["Lisboa", "city", -9.139, 38.722, 545000, "", "", 1]],
  "geocode/admin.json": { areas: [{ names: ["Porto"], show: "Porto" }, { names: ["Lisboa"], show: "Lisboa" }] },
  "geocode/addr/keys/f.json": { flo: 1 },
  // the register's name for a street OpenStreetMap doesn't have: no article
  "geocode/addr/flo.json": [["Rua Flores", "Porto, 4050-262", [["12", -8.6125, 41.143], ["14", -8.6124, 41.1432]], [], 0]],
  "geocode/addr/keys/a.json": { aug: 1 },
  "geocode/addr/aug.json": [["Rua Augusta", "Lisboa, 1100-053", [["100", -9.1366, 38.7107]], [], 1]],
};

describe("Portuguese addresses", () => {
  test("an article typed that the register's name lacks still finds the door", async () => {
    const r = await geocoder(files).search("Rua das Flores 12, Porto");
    expect(r[0]).toMatchObject({ kind: "address" });
    expect(r[0].at).toEqual([-8.6125, 41.143]);
  });
  test("short forms, the number after a comma and the floor", async () => {
    const r = await geocoder(files).search("R. Augusta, nº 100, 2.º Esq., 1100-053 Lisboa, Portugal");
    expect(r[0]).toMatchObject({ kind: "address" });
    expect(r[0].at).toEqual([-9.1366, 38.7107]);
  });
});

describe("streets named after a date", () => {
  test("the door number is the last number, put first", () => {
    expect(tidyPortuguese("Rua 5 de Outubro 14, Estremoz")).toBe("14 Rua 5 de Outubro, Estremoz");
    expect(tidyPortuguese("Avenida 25 Abril 46, 7100-105 Estremoz")).toBe("46 Avenida 25 Abril, 7100-105 Estremoz");
    expect(tidyPortuguese("rua 5 de outubro 18 arcos etz")).toBe("18 rua 5 de outubro arcos etz");
    expect(tidyPortuguese("Rua 1º de Maio 33")).toBe("33 Rua 1º de Maio");
    expect(tidyPortuguese("Rua 25 de Abril, Lisboa")).toBe("Rua 25 de Abril, Lisboa");
    expect(tidyPortuguese("Rua 25 de Abril 4")).toBe("4 Rua 25 de Abril");
  });
  test("a typed title the street's name lacks is not missing", async () => {
    const g = geocoder({
      ...files,
      "geocode/addr/keys/j.json": { jos: 1 },
      "geocode/addr/jos.json": [["Rua António José de Almeida", "Coimbra, 3000-044", [["129", -8.42, 40.21]], [], 0]],
      "geocode/names/co.json": [["Coimbra", "city", -8.42, 40.21, 100000, "", "", 0]],
    });
    const r = await g.search("rua doutor antónio josé de almeida 129 coimbra");
    expect(r[0]?.at).toEqual([-8.42, 40.21]);
  });
  test("a dated street's door is found", async () => {
    const g = geocoder({
      ...files,
      "geocode/addr/keys/o.json": { out: 1 },
      "geocode/addr/out.json": [
        ["Rua 5 de Outubro", "Estremoz, 7100-500", [["5", -7.59, 38.84], ["14", -7.591, 38.841]], [], 0],
        ["Rua 5 de Outubro", "Maia, 4470-719", [["14", -8.6, 41.2]], [], 1],
      ],
      "geocode/names/es.json": [["Estremoz", "town", -7.59, 38.84, 7000, "", "", 0]],
    });
    expect((await g.search("Rua 5 de Outubro 14, Estremoz"))[0]?.at).toEqual([-7.591, 38.841]);
    expect((await g.search("rua 5 de outubro 14 estremoz"))[0]?.at).toEqual([-7.591, 38.841]);
  });
});
