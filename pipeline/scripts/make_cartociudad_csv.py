"""Spain's address points from CartoCiudad (IGN/CNIG, Sistema Cartográfico Nacional; CC BY 4.0,
credit "scne.es"), as one CSV the pipeline reads with ``AddressPoints(schema="csv")``.

CNIG publishes CartoCiudad as 52 provincial GeoPackages behind a form a script can't send. The
same data, merged by an OpenAddresses contributor into one CSV (``es_addresses.csv`` in a 481 MB
zip, 3.5 GB unpacked, dated 2026-11-11), is public without a login. It can't be read as published:
the street is in two columns (``tipo_vial`` "CALLE", ``nombre_via`` "EMBUDOS LOS"), in capitals
without accents and with the article at the end, and one row in forty is a road's kilometre post
(``tipo`` "PK"), not a door. So this streams the zip once (nothing is unpacked to disk) and
writes two files beside it. Run from pipeline/:

    uv run python scripts/make_cartociudad_csv.py
        # -> cache/es/cartociudad-addresses.csv.gz and cache/es/cartociudad-postcodes.csv

What is kept: ``Portal`` rows with a number, outside the Canaries, Ceuta and Melilla, **one row
per number per street per municipality** (the index holds a point per number per street; the
``extension`` letter, mostly the cadastre's own code for a second door, is dropped). Columns:
``street`` ("Calle los Embudos", "Avenida de Madrigueras"… see ``street_name``), ``number``,
``city`` (``poblacion``, the locality, else the municipality), ``postcode``, ``lon``, ``lat``
(ETRS89, the same as WGS84 to well under a metre), ``ine_mun`` (INE's municipality code: what the
region holds out by).

``cartociudad-postcodes.csv`` (``POSTCODE, LON, LAT, N``) is the middle (median) of each
postcode's kept addresses, for the region's postcode search.
"""

from __future__ import annotations

import csv
import gzip
import io
import re
import statistics
import sys
import zipfile
from array import array
from collections import Counter
from pathlib import Path

sys.path.insert(0, ".")
from hah.sources import Source, cache_dir, fetch  # noqa: E402

OPENADDRESSES_ES = Source(
    key="es/es_addresses.csv.zip",
    url="https://data.openaddresses.io/cache/uploads/jeffdefacto/2026-11-11-5r8yr/es_addresses.csv.zip",
    licence="CC BY 4.0 (CartoCiudad, © Sistema Cartográfico Nacional: scne.es)",
    attribution="CartoCiudad (IGN/CNIG, scne.es), as merged for OpenAddresses",
)
ADDRESSES = "es/cartociudad-addresses.csv.gz"
POSTCODES = "es/cartociudad-postcodes.csv"
LEFT_OUT = frozenset({"35", "38", "51", "52"})  # the Canaries, Ceuta, Melilla

#: kinds of street as CartoCiudad writes them -> as people do (the rest: title case). Where it
#: gives two for one cadastral code ("CALLEJA, CALLEJON") or in two languages ("CALLE / KALEA") the
#: first is taken.
TYPES = {
    "URBANIZACION": "Urbanización", "TRAVESIA": "Travesía", "CALLEJON": "Callejón", "POLIGONO": "Polígono", "VIA": "Vía",
    "CAMI": "Camí", "PLACA": "Plaça", "RUA": "Rúa", "CASERIO": "Caserío", "PROLONGACION": "Prolongación",
}
#: kinds that are not part of how the address is said: the name stands alone
NO_TYPE = frozenset({"DISEMINADOS", "ENTITATEA", "TERRENOS", ""})
#: Basque kinds of street come after the name, in lower case ("Elexondo kalea")
BASQUE = frozenset({"KALEA", "KALE", "ETORBIDEA", "BIDE", "BIDEA", "ERREPIDE", "ERREPIDEA", "IBILBIDE", "IBILBIDEA", "HIRIBIDE",
                    "HIRIBIDEA", "ZEARKALETA", "ENPARANTZA", "AUZO", "AUZOA", "LEKU", "ALDAPA", "PASEALEKUA", "PASEALEKU"})
#: words the cadastre moves to the end of a name ("EMBUDOS LOS", "CARMEN DEL")
TRAILING = frozenset({"EL", "LA", "LOS", "LAS", "DEL", "DE", "L'", "ELS", "LES", "DELS", "D'"})
#: words written small inside a name
SMALL = frozenset({"de", "del", "la", "las", "los", "el", "y", "e", "i", "dels", "les", "els", "en", "al", "do", "da", "dos", "das"})
ROMAN = re.compile(r"^(?=[IVXLC])(X{0,3})(IX|IV|V?I{0,3})$")


def _word(w: str, first: bool) -> str:
    if ROMAN.match(w) and (len(w) > 1 or not first):
        return w  # "JUAN XXIII", "ALFONSO X"; a lone "I" in a Catalan name is "and"
    low = w.lower()
    if low in SMALL and not first:
        return low
    for lead in ("l'", "d'"):  # "L'ALBIR" -> "l'Albir"
        if low.startswith(lead) and len(low) > 2:
            return lead + low[2:].capitalize()
    return "-".join(p.capitalize() for p in low.split("-"))


def title_es(text: str, *, first: bool = True) -> str:
    """ "PAPA PIO XII" -> "Papa Pio XII", "MADRE DE DIOS" -> "Madre de Dios"."""
    out = []
    for i, w in enumerate(text.split()):
        out.append(_word(w, first and i == 0))
    return " ".join(out)


def street_name(tipo_vial: str, nombre_via: str) -> str:
    """The street as people write it, from CartoCiudad's kind and name: "CALLE" + "EMBUDOS LOS" ->
    "Calle los Embudos"; "KALEA" + "ELEXONDO" -> "Elexondo kalea"; "CALLEJA, CALLEJON" + "CAMPICO"
    -> "Calleja Campico"; "DISEMINADOS" + "SOL DEL CAMP" -> "Sol del Camp". Accents the register
    leaves out stay out (OpenStreetMap's spelling wins in the index where it has the street)."""
    kind = re.split(r"[,/]", tipo_vial)[0].strip().upper()
    words = nombre_via.split()
    lead: list[str] = []
    while len(words) > 1 and words[-1].upper() in TRAILING:
        lead.insert(0, words.pop())
    name = title_es(" ".join(words), first=not lead)
    if lead:
        front = " ".join(w.lower() for w in lead)
        name = f"{front}{name}" if front.endswith("'") else f"{front} {name}"
    if kind in NO_TYPE:
        return name[:1].upper() + name[1:]
    if kind in BASQUE:
        return f"{name[:1].upper() + name[1:]} {kind.lower()}"
    return f"{TYPES.get(kind) or title_es(kind)} {name}"


def convert(rows, out, stats: Counter, lons: dict[str, array], lats: dict[str, array]) -> None:
    """Write the kept rows of CartoCiudad's ``rows`` (dicts) to the csv writer ``out``."""
    seen: set[tuple[str, str]] = set()
    current = None
    for r in rows:
        stats["rows"] += 1
        if r["tipo"] == "PK":
            stats["kilometre posts"] += 1
            continue
        mun = r["ine_mun"].strip()
        if mun[:2] in LEFT_OUT:
            stats["outside the region"] += 1
            continue
        number, name = r["numero"].strip(), r["nombre_via"].strip()
        if not number.isdigit() or not name:
            stats["no number or street"] += 1
            continue
        try:
            lon, lat = float(r["X"]), float(r["Y"])
        except ValueError:
            stats["no coordinates"] += 1
            continue
        stats["doors"] += 1
        stats[f"kind:{re.split(r'[,/]', r['tipo_vial'])[0].strip().upper()}"] += 1
        code = r["cod_postal"].strip()
        if len(code) == 5 and code.isdigit():
            lons.setdefault(code, array("d")).append(lon)
            lats.setdefault(code, array("d")).append(lat)
        if mun != current:
            current, seen = mun, set()
        street = street_name(r["tipo_vial"], name)
        key = (street, number)
        if key in seen:
            stats["second doors of a number"] += 1
            continue
        seen.add(key)
        stats["written"] += 1
        out.writerow([street, number, r["poblacion"].strip() or r["municipio"].strip(), code, f"{lon:.6f}", f"{lat:.6f}", mun])


def main() -> None:
    zipped = fetch(OPENADDRESSES_ES)
    dest, pcs = cache_dir() / ADDRESSES, cache_dir() / POSTCODES
    stats: Counter = Counter()
    lons: dict[str, array] = {}
    lats: dict[str, array] = {}
    tmp = dest.with_name(dest.name + ".partial")
    with zipfile.ZipFile(zipped) as z, z.open("es_addresses.csv") as member, gzip.open(tmp, "wt", encoding="utf-8", newline="", compresslevel=6) as g:
        out = csv.writer(g)
        out.writerow(["street", "number", "city", "postcode", "lon", "lat", "ine_mun"])
        convert(csv.DictReader(io.TextIOWrapper(member, encoding="utf-8", newline="")), out, stats, lons, lats)
    tmp.replace(dest)
    with open(pcs, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["POSTCODE", "LON", "LAT", "N"])
        for code in sorted(lons):
            w.writerow([code, f"{statistics.median(lons[code]):.5f}", f"{statistics.median(lats[code]):.5f}", len(lons[code])])
    kinds = sorted(((n, k[5:]) for k, n in stats.items() if k.startswith("kind:")), reverse=True)
    for k in ("rows", "kilometre posts", "outside the region", "no number or street", "no coordinates", "doors",
              "second doors of a number", "written"):
        print(f"{k}: {stats[k]:,}")
    print(f"postcodes: {len(lons):,}")
    print("kinds of street (doors): " + ", ".join(f"{k or '(none)'} {n:,}" for n, k in kinds[:60]))
    print(f"wrote {dest} ({dest.stat().st_size / 1e6:.0f} MB) and {pcs}")


if __name__ == "__main__":
    main()
