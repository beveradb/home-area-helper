"""List GUS Local Data Bank (BDL) variables under some subjects or groups, for choosing Poland's
index measures (``hah/zones/pl.py``, ``VARIABLES``).

    uv run python scripts/bdl_variables.py P2670 G497 P4315 [--level 6]

A group (``G…``) is opened to its subjects. Keyless: BDL allows anonymous clients 100 requests in
15 minutes and 1,000 in 12 hours, and the variables list was refused to every anonymous client on
2026-12-10, so it sends ``BDL_API_KEY`` (a free registered key, ~/Projects/beveradb/.envrc) as
``X-ClientId`` when set.
"""

from __future__ import annotations

import argparse
import os
import time

import requests

API = "https://bdl.stat.gov.pl/api/v1"


def get(path: str) -> dict:
    time.sleep(1.0)
    r = requests.get(f"{API}/{path}", params={"format": "json", "page-size": 100}, timeout=60,
                     headers={"User-Agent": "homearea.info pipeline",
                              **({"X-ClientId": os.environ["BDL_API_KEY"]} if os.environ.get("BDL_API_KEY") else {})})
    r.raise_for_status()
    return r.json()


def subjects(ident: str) -> list[dict]:
    if ident.startswith("P"):
        return [get(f"subjects/{ident}")]
    return get(f"subjects?parent-id={ident}").get("results", [])


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("ids", nargs="+")
    ap.add_argument("--level", type=int, default=6)
    args = ap.parse_args()
    for ident in args.ids:
        for s in subjects(ident):
            if args.level not in (s.get("levels") or [args.level]):
                continue
            print(f"{s['id']} {s.get('name', '')}")
            for v in get(f"variables?subject-id={s['id']}").get("results", []):
                years = v.get("years") or []
                print(f"  {v['id']} | {v.get('n1')} | {v.get('n2') or ''} | {v.get('n3') or ''} | level {v.get('level')} "
                      f"{v.get('measureUnitName')} | {years[-1] if years else ''}")


if __name__ == "__main__":
    main()
