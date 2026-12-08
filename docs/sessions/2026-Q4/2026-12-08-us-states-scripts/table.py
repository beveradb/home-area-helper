"""table.py <st>...: one markdown row per built state, from its build, its log and its corpus score."""
import importlib, json, re, sys
from pathlib import Path
S = Path("/private/tmp/claude-502/s/288136211427/scratchpad")
W = Path("/Users/andrew/Projects/beveradb/home-area-helper-add-us-states")
sys.path.insert(0, str(W / "pipeline"))
print("| State | Extracts merged | Address points in the index (held out) | Held out | Block groups | Timetable connections (07:00–09:00) | Size | First result right (all / addresses) |")
print("|---|---|---|---|---|---|---|---|")
for st in sys.argv[1:]:
    m = importlib.import_module(f"hah.regions.us_{st}")
    out = W / f"pipeline/out/us-{st}"
    g = json.loads((out / "geocode/geocode-meta.json").read_text())
    t = json.loads((out / "transit-meta.json").read_text())
    man = json.loads((out / "manifest.json").read_text())
    log = (S / f"builds/us-{st}.log").read_text()
    size = re.findall(r"sizes: [\d,]+ files, ([\d.,]+ MB)", log + ((S / f"builds/us-{st}.validate.log").read_text() if (S / f"builds/us-{st}.validate.log").exists() else ""))
    conn = re.findall(r"transit: [\d,]+ stops, ([\d,]+) connections", log)
    zones = sum(v["zones"] for v in man["zones"]["nations"].values())
    (col, held), = m.ADDRESS_POINTS.hold_out.items()
    r = json.loads((W / f"app/corpus/search/results/us-{st}.json").read_text()) if (W / f"app/corpus/search/results/us-{st}.json").exists() else None
    sc = {s["cat"]: s for s in r["scores"]} if r else {}
    addr = [sc[c] for c in ("address-google", "address", "address-typed", "address-street-only") if c in sc]
    a = sum(s["top1"] * s["n"] for s in addr) / max(1, sum(s["n"] for s in addr))
    score = f'{sc["all"]["top1"]*100:.0f}% / {a*100:.0f}%' if sc else "not scored"
    print(f"| {m.STATE.name} (`us-{st}`) | {len(m.STATE.extracts)} | {g['addressPoints']:,} ({g['addressPointsHeldOut']:,}) | "
          f"{', '.join(sorted(v.title() for v in held))}{'' if col == 'County' else ' (ZIP codes)'} | {zones:,} | {conn[-1] if conn else '?'} | {size[-1] if size else '?'} | {score} |")
