"""Which built states' admin files lack a neighbour state their extracts list."""
import glob, importlib, json, sys
sys.path.insert(0, ".")
for d in sorted(glob.glob("out/us-*")):
    st = d[-2:]
    try:
        areas = json.load(open(f"{d}/geocode/admin.json"))["areas"]
    except FileNotFoundError:
        continue
    have = {a["names"][-1].lower().replace(" ", "-") for a in areas if a["names"]}
    m = importlib.import_module(f"hah.regions.us_{st}")
    missing = [e for e in m.STATE.extracts if e not in have]
    if missing:
        print(st, "missing", missing)
