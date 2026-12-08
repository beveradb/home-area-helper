"""setfact.py <st> <key> <json>: change one fact and re-apply the generated rows."""
import json, subprocess, sys
p = "/private/tmp/claude-502/s/288136211427/scratchpad/gen/facts.json"
d = json.load(open(p))
d[sys.argv[1]][sys.argv[2]] = json.loads(sys.argv[3])
open(p, "w").write(json.dumps(d, indent=1, ensure_ascii=False))
