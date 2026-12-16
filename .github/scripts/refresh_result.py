"""One refresh job's result for refresh.yml's report: {region, kind, ok, version, detail, degraded}.

    python3 refresh_result.py <region> <transit|full> <exit code> <log> [build dir]

``version`` is the version that went live (``hah publish`` logs "live: <region> -> <region>/<v>");
``detail`` is why it failed: the FAIL lines of validate or plausible, else the last error.
``degraded``: what a build that went live had to leave as it was ("DEGRADED cities: …")."""

import json
import re
import sys
from pathlib import Path


def result(region: str, kind: str, rc: int, log: str) -> dict:
    live = re.findall(rf"live: {re.escape(region)} -> {re.escape(region)}/(\S+)", log)
    lines = [ln.strip() for ln in log.splitlines()]
    fails = [ln for ln in lines if ln.startswith("FAIL") or " BLOCK" in ln or ln.startswith("SystemExit")]
    errors = [ln for ln in lines if re.search(r"(Error|Exception|refuse|failed)\b", ln)]
    detail = "" if rc == 0 else " | ".join((fails or errors or lines[-3:])[-3:])
    degraded = " | ".join(re.findall(r"DEGRADED (.+)", log))
    return {"region": region, "kind": kind, "ok": rc == 0, "version": live[-1] if live else None, "detail": detail[:500],
            "degraded": degraded[:500]}


if __name__ == "__main__":
    region, kind, rc, log = sys.argv[1], sys.argv[2], int(sys.argv[3]), Path(sys.argv[4]).read_text(errors="replace")
    print(json.dumps(result(region, kind, rc, log)))
