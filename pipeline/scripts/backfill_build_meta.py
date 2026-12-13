"""Add the steps' ``*-meta.json`` to live versions published before builds carried them (2026-12-13).

With them a live version can be restored (``hah refresh restore``) and rebuilt in part (timetables
only). Run on a builder with the saved builds that made the live versions laid into pipeline/out:

    hah cloud run --no-save --cache world --from <run> <run> … -- \\
      "uv run python scripts/backfill_build_meta.py br=2026-12-11 fr=2026-12-11 …"

Each ``region=version`` is checked against regions.json (a region published again since is
skipped) and against the build's own manifest (the saved build must be the one that version was
made from). Files go up gzipped, as ``hah publish`` sends them, and only where absent
(``--ignore-existing``): nothing published is changed.
"""

from __future__ import annotations

import gzip
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import requests

from hah.cli import DEFAULT_OUT
from hah.publish import BUCKET, IMMUTABLE, rclone_env
from hah.sources import USER_AGENT


def main(pairs: list[str]) -> int:
    live = {r["id"]: r["version"] for r in requests.get("https://data.homearea.info/regions.json", timeout=30,
                                                        headers={"User-Agent": USER_AGENT}).json()["regions"]}
    env = rclone_env()
    bad = 0
    for pair in pairs:
        region, version = pair.split("=", 1)
        out = DEFAULT_OUT / region
        if live.get(region) != version:
            print(f"{region}: live is {live.get(region)}, not {version}: skipped")
            continue
        manifest = json.loads((out / "manifest.json").read_text()) if (out / "manifest.json").exists() else {}
        if manifest.get("version") != version:
            print(f"{region}: the saved build is {manifest.get('version')}, not {version}: skipped")
            bad += 1
            continue
        metas = sorted(p for p in out.rglob("*-meta.json"))
        with tempfile.TemporaryDirectory() as tmp:
            for p in metas:
                dest = Path(tmp) / p.relative_to(out)
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(gzip.compress(p.read_bytes(), compresslevel=9, mtime=0))
            subprocess.run(["rclone", "copy", tmp, f"hahr2:{BUCKET}/{region}/{version}", "--ignore-existing",
                            "--s3-no-check-bucket", "--header-upload", f"Cache-Control: {IMMUTABLE}",
                            "--header-upload", "Content-Encoding: gzip"], check=True, env=env)
        print(f"{region}/{version}: {len(metas)} metadata files ({', '.join(str(p.relative_to(out)) for p in metas)})")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
