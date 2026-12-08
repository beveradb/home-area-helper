"""docs.py: put the table of the states that are live (regions.json) into docs/DATA.md, and their
scorecard into docs/ACCURACY.md, between their markers."""
import json, re, subprocess, sys, urllib.request
from pathlib import Path
S = Path("/private/tmp/claude-502/s/288136211427/scratchpad")
W = Path("/Users/andrew/Projects/beveradb/home-area-helper-add-us-states")
req = urllib.request.Request("https://data.homearea.info/regions.json", headers={"User-Agent": "homearea docs"})
live = [r["id"][3:] for r in json.load(urllib.request.urlopen(req))["regions"] if r["id"].startswith("us-")]
mine = [st for st in (S / "gen/states.txt").read_text().split() if st in live or st in sys.argv[1:]]
names = json.loads(subprocess.run(["uv", "run", "python", "-c", "import importlib,json,sys;print(json.dumps({s: importlib.import_module('hah.regions.us_'+s).STATE.name for s in sys.argv[1:]}))", *mine], cwd=W / "pipeline", capture_output=True, text=True, check=True).stdout)
mine.sort(key=lambda s: names[s])
table = subprocess.run(["uv", "run", "python", str(S / "gen/table.py"), *mine], cwd=W / "pipeline", capture_output=True, text=True, check=True).stdout
p = W / "docs/DATA.md"
s = p.read_text()
s = re.sub(r"(<!-- states-table:start[^\n]*-->\n).*?(<!-- states-table:end -->)", lambda m: m.group(1) + table + m.group(2), s, flags=re.S)
p.write_text(s)
rows = ["| State | Queries | All | Google's shape | With town | Typed | Street only (first five) | ZIP | Town | Town, bare | Community | Community, bare |", "|---|---|---|---|---|---|---|---|---|---|---|---|"]
for st in mine:
    r = json.loads((W / f"app/corpus/search/results/us-{st}.json").read_text())
    sc = {x["cat"]: x for x in r["scores"]}
    f = lambda c: f'{sc[c]["top1"]*100:.0f}%' if c in sc else "–"
    rows.append(f'| {names[st]} | {sc["all"]["n"]} | **{f("all")}** | {f("address-google")} | {f("address")} | {f("address-typed")} | {f("address-street-only")} | {f("zip")} | {f("town")} | {f("town-bare")} | {f("cdp")} | {f("cdp-bare")} |')
p = W / "docs/ACCURACY.md"
s = p.read_text()
s = re.sub(r"(<!-- states-scores:start[^\n]*-->\n).*?(<!-- states-scores:end -->)", lambda m: m.group(1) + "\n".join(rows) + "\n" + m.group(2), s, flags=re.S)
p.write_text(s)
print(len(mine), "states:", " ".join(mine))
