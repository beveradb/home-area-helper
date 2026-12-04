"""``hah serve``: serve built data locally with HTTP Range and CORS, mimicking R2 for development.

Serves ``out/`` at http://localhost:8788/ and writes ``out/regions.json`` pointing each built
region at its unversioned local folder (production points at versioned prefixes).
"""

from __future__ import annotations

import argparse
import json
import os
import re
from functools import partial
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


def write_local_index(out_root: Path) -> dict:
    regions = []
    for d in sorted(p for p in out_root.iterdir() if (p / "manifest.json").exists()):
        m = json.loads((d / "manifest.json").read_text())
        regions.append({"id": m["id"], "name": m["name"], "version": m["version"], "path": d.name, "bbox": m["bbox"],
                        **({"area": m["area"]} if m.get("area") else {})})
    index = {"regions": regions}
    (out_root / "regions.json").write_text(json.dumps(index, indent=1))
    return index


class RangeHandler(SimpleHTTPRequestHandler):
    """Static files with single-range support (enough for PMTiles) and permissive CORS."""

    def end_headers(self) -> None:
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Range")
        self.send_header("Access-Control-Expose-Headers", "Content-Length, Content-Range, ETag")
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Cache-Control", "no-cache")  # rebuilt data must never be served stale in dev
        super().end_headers()

    def do_OPTIONS(self) -> None:  # noqa: N802
        self.send_response(HTTPStatus.NO_CONTENT)
        self.end_headers()

    def log_message(self, fmt: str, *args) -> None:  # quieter
        if os.environ.get("HAH_SERVE_VERBOSE"):
            super().log_message(fmt, *args)

    def send_head(self):
        rng = self.headers.get("Range")
        path = Path(self.translate_path(self.path))
        m = re.match(r"bytes=(\d+)-(\d*)$", rng or "")
        if not m or not path.is_file():
            return super().send_head()
        size = path.stat().st_size
        start = int(m.group(1))
        end = min(int(m.group(2)) if m.group(2) else size - 1, size - 1)
        if start >= size:
            self.send_error(HTTPStatus.REQUESTED_RANGE_NOT_SATISFIABLE)
            return None
        f = open(path, "rb")
        f.seek(start)
        self.send_response(HTTPStatus.PARTIAL_CONTENT)
        self.send_header("Content-Type", self.guess_type(str(path)))
        self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        self.send_header("Content-Length", str(end - start + 1))
        self.end_headers()
        self._range_left = end - start + 1
        return f

    def copyfile(self, source, outputfile) -> None:
        left = getattr(self, "_range_left", None)
        if left is None:
            return super().copyfile(source, outputfile)
        while left > 0:
            chunk = source.read(min(65536, left))
            if not chunk:
                break
            outputfile.write(chunk)
            left -= len(chunk)
        self._range_left = None


def serve(out_root: Path, port: int) -> None:
    write_local_index(out_root)
    handler = partial(RangeHandler, directory=str(out_root))
    httpd = ThreadingHTTPServer(("127.0.0.1", port), handler)
    print(f"serving {out_root} at http://localhost:{port}/", flush=True)
    httpd.serve_forever()


def add_parser(sub: argparse._SubParsersAction) -> None:
    from .cli import DEFAULT_OUT

    p = sub.add_parser("serve", help="serve built data locally (Range + CORS) for development")
    p.add_argument("--out", default=str(DEFAULT_OUT))
    p.add_argument("--port", type=int, default=8788)
    p.set_defaults(func=lambda a: serve(Path(a.out), a.port))
