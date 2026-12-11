"""Italy's own index against what is nearest (2026-12-10): ISTAT's IDISE 2023 (sub-communal areas
of 161 communes, each commune scaled to itself) and MEF's income per commune. Run on the builder
(it reads the census and IDISE's 20 regional files):

    uv run python scripts/it_validate_index.py

Prints, per commune with IDISE, Spearman's rho between our score summed over each of IDISE's
areas (sections joined by their sub-communal code at the level whose count matches) and minus
IDISE (both higher = less hardship); the median and the share above 0.5; and, over every commune,
rho between our score aggregated per commune and MEF's mean income.
"""

from __future__ import annotations

import io
import statistics
import sys
import zipfile
from collections import defaultdict

sys.path.insert(0, ".")
from hah.sources import Source, fetch  # noqa: E402
from hah.zones import it as z  # noqa: E402
from hah.zones.index import combine, spearman  # noqa: E402

REGIONS = ["R01_Piemonte", "R02_Valle-dAosta", "R03_Lombardia", "R04_Trentino-Alto-Adige", "R05_Veneto",
           "R06_Friuli-Venezia-Giulia", "R07_Liguria", "R08_Emilia-Romagna", "R09_Toscana", "R10_Umbria", "R11_Marche",
           "R12_Lazio", "R13_Abruzzo", "R14_Molise", "R15_Campania", "R16_Puglia", "R17_Basilicata", "R18_Calabria",
           "R19_Sicilia", "R20_Sardegna"]


def idise() -> dict[str, dict[str, float]]:
    """``{commune: {asc code: IDISE}}``."""
    import openpyxl

    out: dict[str, dict[str, float]] = defaultdict(dict)
    for r in REGIONS:
        src = Source(key=f"it/istat/idise/{r}_IDISE_2023.zip", url=f"https://www.istat.it/wp-content/uploads/2026/10/{r}_IDISE_2023.zip",
                     licence="CC BY 4.0 (ISTAT)", attribution="ISTAT IDISE 2023")
        with zipfile.ZipFile(fetch(src)) as zf:
            for name in zf.namelist():
                if not name.endswith(".xlsx") or "Tracciato" in name:
                    continue
                wb = openpyxl.load_workbook(io.BytesIO(zf.read(name)), read_only=True)
                if "ASC_2023" not in wb.sheetnames:
                    continue
                rows = wb["ASC_2023"].iter_rows(values_only=True)
                h = {k: i for i, k in enumerate(next(rows))}
                for row in rows:
                    if row[h["COD_ASC"]] is None or row[h["IDISE"]] is None:
                        continue
                    if "fittizia" in str(row[h["ASC"]] or "").lower():
                        continue  # a placeholder section, not an area
                    out[z._code(row[h["PRO_COM"]])][z._code(row[h["COD_ASC"]])] = float(row[h["IDISE"]])
    return out


def main() -> None:
    rows = list(z.census_rows(fetch(z.CENSUS)))
    rates = {m: z.calibrated(rows, fn, bands, z.NATIONAL_RATES[m]) for m, (fn, bands) in z.TARGETS.items()}
    counts = z.section_counts(rows, rates)
    ref = idise()
    rhos = []
    for com, by_asc in sorted(ref.items()):
        secs = [r for r in rows if z._code(r["PROCOM"]) == com]
        best = None
        for level in ("COM_ASC1", "COM_ASC2", "COM_ASC3"):
            keys = {}
            for r in secs:
                code = z._code(r.get(level))
                if code != "0":
                    keys[z._code(r["SEZ21_ID"])] = code  # the full code, as IDISE writes it ("7003001")
            if keys and len(set(keys.values()) & set(by_asc)) >= 0.8 * len(by_asc):
                best = keys
                break
        if best is None:
            continue
        mapping = best
        measures = z.area_measures(counts, mapping)
        ours = combine([(measures[m], up) for m, up in z.MEASURES.items()], at_least=3)
        rho, n = spearman(ours, {k: -v for k, v in by_asc.items()})
        if n >= 5:
            rhos.append((rho, n, com, secs[0]["COMUNE"] if secs else com))
    for rho, n, com, name in sorted(rhos):
        print(f"{com}\t{name}\t{n}\t{rho:.2f}")
    if rhos:
        vals = [r[0] for r in rhos]
        print(f"# IDISE: {len(rhos)} communes matched; median rho {statistics.median(vals):.2f}; "
              f"above 0.5: {sum(v > 0.5 for v in vals)}; below 0: {sum(v < 0 for v in vals)}")
    by_commune = {z._code(r["SEZ21_ID"]): z._code(r["PROCOM"]) for r in rows}
    measures = z.area_measures(counts, by_commune)
    ours = combine([(measures[m], up) for m, up in z.MEASURES.items()], at_least=3)
    rho, n = spearman(ours, z.read_mef(fetch(z.MEF)))
    print(f"# MEF mean income per commune: rho {rho:.2f} over {n} communes")


if __name__ == "__main__":
    main()
