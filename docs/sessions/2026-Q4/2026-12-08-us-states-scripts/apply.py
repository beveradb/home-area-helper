"""Regenerate the per-state rows from gen/facts.json for the states listed in gen/states.txt:
known_places.json, app/src/search.states.ts, examples.ts STATE_EXAMPLES, listings config."""
import importlib, json, re, sys
from pathlib import Path

G = Path(__file__).parent
W = Path("/Users/andrew/Projects/beveradb/home-area-helper-add-us-states")
facts = json.loads((G / "facts.json").read_text())
states = (G / "states.txt").read_text().split()
sys.path.insert(0, str(W / "pipeline"))

# 1. known places
p = W / "pipeline/hah/known_places.json"
kp = json.loads(p.read_text())
for st in states:
    f = facts[st]
    kp[f"us-{st}"] = [
        *[{"index": "names", "name": c[0], "kind": "city"} for c in f["cities"][:2]],
        {"index": "names", "name": f["univ"][0], "kind": "university"},
        {"index": "pc", "code": f["zip"]},
        *([{"index": "find", "name": f["find"]}] if f.get("find") else []),
        {"index": "addr", "name": f["street"][0], "town": f["street"][1]},
    ]
lines = ["{", f' "_comment": {json.dumps(kp["_comment"])},']
keys = [k for k in kp if k != "_comment"]
for i, k in enumerate(keys):
    lines.append(f' "{k}": [')
    lines += [f"  {json.dumps(e, ensure_ascii=False)}{',' if j < len(kp[k]) - 1 else ''}" for j, e in enumerate(kp[k])]
    lines.append(" ]" + ("," if i < len(keys) - 1 else ""))
lines.append("}")
p.write_text("\n".join(lines) + "\n")

# 2. named searches
p = W / "app/src/search.states.ts"
s = p.read_text()
rows = []
for st in sorted(states):
    f = facts[st]
    out = []
    for name, lon, lat in f["cities"]:
        out.append(f'{{ q: {json.dumps(name)}, expect: {{ label: {json.dumps(name)} }}, near: [{lon}, {lat}], km: {f.get("citykm", 8)} }}')
    u = f["univ"]
    out.append(f'{{ q: {json.dumps(f.get("univq", u[0]))}, expect: {{ label: {json.dumps(u[0])} }}, any: true, near: [{u[1]}, {u[2]}], km: 3 }}')
    out.append(f'{{ q: "{f["zip"]}", expect: {{ label: "{f["zip"]}", kind: "postcode" }} }}')
    out.append(f'{{ q: "{st.upper()} {f["zip"]}", expect: {{ label: "{f["zip"]}", kind: "postcode" }} }}')
    n = f["neighbour"]
    out.append(f'{{ q: {json.dumps(n[0])}, expect: {{ label: {json.dumps(n[1])} }}, near: [{n[2]}, {n[3]}], km: 8 }}')
    rows.append(f'  "us-{st}": [\n' + "".join(f"    {o},\n" for o in out) + "  ],\n")
s = re.sub(r"export const STATE_CASES: Record<string, StateCase\[\]> = \{\n.*\};\n", lambda m: "export const STATE_CASES: Record<string, StateCase[]> = {\n" + "".join(rows) + "};\n", s, flags=re.S)
p.write_text(s)

# 3. examples
p = W / "app/src/examples.ts"
s = p.read_text()
def said(name):
    name = name.removeprefix("The ")
    return f.get("said") or (f"the {name}" if name.startswith("University") else name)
ex = []
for st in sorted(states):
    f = facts[st]
    e = f.get("example", f["univ"])
    ex.append(f'  ["{st}", {json.dumps(e[0])}, {json.dumps(said(e[0]))}, {e[1]}, {e[2]}],\n')
s = re.sub(r"(const STATE_EXAMPLES: \[string, string, string, number, number\]\[\] = \[\n).*?(\];\n)", lambda m: m.group(1) + "".join(ex) + m.group(2), s, flags=re.S)
p.write_text(s)

print("applied", len(states))
