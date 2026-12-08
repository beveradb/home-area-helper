"""floors.py <st>...: print each state's corpus scorecard (app/corpus/search/results) and set its
floors in thresholds.json two points under what was measured (ZIP: 0.98 at most)."""
import json, math, sys
from pathlib import Path
C = Path("/Users/andrew/Projects/beveradb/home-area-helper-add-us-states/app/corpus/search")
t = json.loads((C / "thresholds.json").read_text())
for st in sys.argv[1:]:
    r = json.loads((C / f"results/us-{st}.json").read_text())
    floors = {}
    for s in sorted(r["scores"], key=lambda s: s["cat"] != "all"):
        f = math.floor(s["top1"] * 100 - 2) / 100
        floors[s["cat"]] = min(0.98, f) if s["cat"] == "zip" else max(0.0, f)
        print(f'us-{st} {s["cat"]:22} n={s["n"]:4} top1={s["top1"]:.3f} top5={s["top5"]:.3f} empty={s["empty"]} floor={floors[s["cat"]]}')
    t[f"us-{st}"] = floors
(C / "thresholds.json").write_text(json.dumps(t, indent=2) + "\n")
