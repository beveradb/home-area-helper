"""Write docs/OPENADDRESSES-US.md: every OpenAddresses source behind each scaffolded state's address
points, with the publisher's page and the terms OpenAddresses records for it."""
import importlib, json, re, sys
from pathlib import Path
S = Path("/private/tmp/claude-502/s/288136211427/scratchpad")
W = Path("/Users/andrew/Projects/beveradb/home-area-helper-add-us-states")
sys.path.insert(0, str(W / "pipeline"))
states = (S / "gen/states.txt").read_text().split()
listed = json.loads((S / "oa-us.json").read_text())
def lic(l):
    L = l.get("license")
    if L is None: return "not stated"
    if isinstance(L, str): return L
    parts = []
    if L.get("text"): parts.append(str(L["text"]).strip().replace("\n", " ")[:160])
    if L.get("url"): parts.append(L["url"])
    if L.get("attribution") and L.get("attribution name"): parts.append(f'credit "{L["attribution name"]}"')
    elif L.get("attribution"): parts.append("credit required")
    if L.get("share-alike"): parts.append("share-alike")
    return "; ".join(parts) or "not stated"
out = ["# OpenAddresses sources behind the US states' address points", "",
       "Generated on 2026-12-08 from OpenAddresses' source definitions (`github.com/openaddresses/openaddresses`,",
       "`sources/us/<st>/*.json`) and its list of processed outputs (`batch.openaddresses.io/api/data`), for the",
       "states scaffolded by `pipeline/scripts/make_us_state.py`. The publisher is each row's own; the terms",
       "are what OpenAddresses records, not read again on the publisher's page. Andrew's rule (2026-12-05) is",
       "to use every publicly reachable address source whatever its licence, recording its terms and crediting",
       "it: this file is that record. The app credits them as \"<State>'s state, county and city registers, via",
       "OpenAddresses\". California's sources are in `DATA-SOURCES.md`.", ""]
for st in sorted(states, key=lambda c: importlib.import_module(f"hah.regions.us_{c}").STATE.name):
    m = importlib.import_module(f"hah.regions.us_{st}")
    rows = [x for x in listed if x["source"].startswith(f"us/{st}/") and x.get("size") and x["output"].get("output")]
    (col, held), = m.ADDRESS_POINTS.hold_out.items()
    text = Path(m.__file__).read_text()
    total = re.search(r"\(([\d,]+) points after repeats\)", text)
    out += [f"## {m.STATE.name} (`us-{st}`)", "",
            f"{len(rows)} sources, {total.group(1) if total else '?'} points after repeats; held out of the index: "
            f"{', '.join(sorted(v.title() for v in held))} ({'counties' if col == 'County' else 'ZIP codes'}).", "",
            "| Source | Publisher | Terms as recorded | Processed |", "|---|---|---|---|"]
    for x in sorted(rows, key=lambda x: (x["source"].split("/")[-1] != "statewide", x["source"])):
        name = x["source"].split("/")[-1]
        p = S / f"oa-src/openaddresses/sources/{x['source']}.json"
        layer = {}
        if p.exists():
            layers = json.loads(p.read_text()).get("layers", {}).get("addresses", [])
            layer = next((l for l in layers if l.get("name") == x["name"]), layers[0] if layers else {})
        site = layer.get("website") or layer.get("data") or ""
        site = re.sub(r"\|", "%7C", site)[:110]
        out.append(f"| {name} ({x['name']}) | {site} | {lic(layer).replace('|', '/')} | {x['updated'][:10]} |")
    out.append("")
(W / "docs/OPENADDRESSES-US.md").write_text("\n".join(out))
print(len(out), "lines")
