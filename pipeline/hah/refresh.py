"""``hah refresh``: how old each live region's data is, and what is due for a rebuild.

    hah refresh status              # every live region: version, built, timetable day, ages
    hah refresh status --json       # the same, for the scheduler
    hah refresh plan                # what is due today, and where it would run

Reads only the live site (``regions.json``, each version's ``manifest.json`` and ``sources.json``),
so it needs no credentials. ``sources.json`` (written by ``hah build``, ``cli.record_sources``) says
when each step was built and when each source it read was downloaded; versions published before it
existed fall back to the manifest's ``builtAt``. docs/REFRESH.md is the guide.
"""

from __future__ import annotations

import argparse
import concurrent.futures as cf
import datetime as dt
import json
from dataclasses import asdict, dataclass
from pathlib import Path

import requests

from .sources import USER_AGENT

DATA = "https://data.homearea.info"

#: How often each kind of rebuild is due, in days since that layer was last built. Timetables
#: drift (a "Tuesday" timetable doesn't break when it ages, it gets less true); OpenStreetMap
#: (roads, places, walkability) changes slowly; addresses and indices change on publication.
CADENCE_DAYS = {"transit": 30, "full": 90}


@dataclass
class Freshness:
    id: str
    version: str
    built: str  # the build's date (manifest builtAt)
    transit_date: str | None  # the day the timetables are for
    transit_built: str | None  # when the transit step last ran
    transit_oldest_feed: str | None  # the oldest timetable file it read (download date)
    osm_fetched: str | None  # when the OpenStreetMap extract the roads were built from was downloaded
    full_built: str  # when the last whole build ran (roads step), else the version's build


def _get(url: str, s: requests.Session) -> dict | None:
    try:
        r = s.get(url, timeout=30)
        return r.json() if r.status_code == 200 else None
    except (requests.RequestException, ValueError):
        return None


def _day(iso: str | None) -> str | None:
    return iso[:10] if iso else None


def region_freshness(entry: dict, s: requests.Session, base: str = DATA) -> Freshness:
    m = _get(f"{base}/{entry['path']}/manifest.json", s) or {}
    src = _get(f"{base}/{entry['path']}/sources.json", s) or {}
    steps = src.get("steps", {})
    built = m.get("builtAt") or entry.get("publishedAt") or entry["version"]
    transit = steps.get("transit", {})
    feeds = [v["fetched"] for k, v in transit.get("sources", {}).items() if k.startswith("transit/")]
    roads = steps.get("roads", {})
    osm = [v["fetched"] for k, v in roads.get("sources", {}).items() if k.startswith("osm/")]
    return Freshness(
        id=entry["id"], version=entry["version"], built=_day(built),
        transit_date=(m.get("transit") or {}).get("date"),
        transit_built=_day(transit.get("built")) or (_day(built) if m.get("transit") else None),
        transit_oldest_feed=_day(min(feeds)) if feeds else None,
        osm_fetched=_day(min(osm)) if osm else None,
        full_built=_day(roads.get("built")) or _day(built),
    )


def status(base: str = DATA) -> list[Freshness]:
    with requests.Session() as s:
        s.headers["User-Agent"] = USER_AGENT
        s.mount("https://", requests.adapters.HTTPAdapter(pool_maxsize=16))
        regions = s.get(f"{base}/regions.json", timeout=30).json()["regions"]
        with cf.ThreadPoolExecutor(16) as ex:
            return sorted(ex.map(lambda e: region_freshness(e, s, base), regions), key=lambda f: f.id)


def _age(day: str | None, today: dt.date) -> int | None:
    return (today - dt.date.fromisoformat(day)).days if day else None


def due(f: Freshness, today: dt.date, cadence: dict[str, int] = CADENCE_DAYS) -> str | None:
    """What ``f`` needs today: "full" (a whole rebuild, which refreshes timetables too), "transit"
    (timetables only), or None."""
    full_age = _age(f.full_built, today)
    if full_age is None or full_age >= cadence["full"]:
        return "full"
    t_age = _age(f.transit_built, today)
    if f.transit_date and t_age is not None and t_age >= cadence["transit"]:
        return "transit"
    return None


def cmd_status(args: argparse.Namespace) -> None:
    rows = status(args.base)
    if args.json:
        print(json.dumps([asdict(r) for r in rows], indent=1))
        return
    today = dt.date.today()
    print(f"{'region':7} {'version':12} {'built':10} {'timetable':10} {'tt built':10} {'osm':10}  due")
    for r in rows:
        print(f"{r.id:7} {r.version:12} {r.built or '?':10} {r.transit_date or '-':10} {r.transit_built or '-':10} "
              f"{r.osm_fetched or '?':10}  {due(r, today) or ''}")


def cmd_plan(args: argparse.Namespace) -> None:
    today = dt.date.fromisoformat(args.today) if args.today else dt.date.today()
    plan = [{"region": r.id, "kind": k} for r in status(args.base) if (k := due(r, today))]
    print(json.dumps(plan, indent=1) if args.json else "\n".join(f"{p['region']:7} {p['kind']}" for p in plan) or "nothing due")


def restore(region: str, out_root: Path, version: str | None = None) -> Path:
    """Mirror a published version (the live one by default) into ``out_root/<region>``, as the
    build that made it left it: the starting point of a timetable-only refresh
    (``hah build <region> --only transit manifest``). Versions published before 2026-12-13 lack
    the steps' ``*-meta.json`` and can't be rebuilt in part: refuses them. Needs the R2 token
    (``publish.rclone_env``)."""
    import shutil
    import subprocess

    from .publish import BUCKET, rclone_env

    if version is None:
        with requests.Session() as s:
            s.headers["User-Agent"] = USER_AGENT
            entry = next((r for r in s.get(f"{DATA}/regions.json", timeout=30).json()["regions"] if r["id"] == region), None)
        if entry is None:
            raise SystemExit(f"{region} isn't live")
        version = entry["version"]
    # before downloading a whole version: does it carry its metadata?
    head = requests.head(f"{DATA}/{region}/{version}/zones-meta.json", timeout=30, headers={"User-Agent": USER_AGENT})
    if head.status_code != 200:
        raise SystemExit(f"{region}/{version} has no zones-meta.json: it was published before builds carried their "
                         "metadata. Rebuild it whole.")
    dest = out_root / region
    if dest.exists():
        shutil.rmtree(dest)
    dest.mkdir(parents=True)
    # publish stores .json/.bin/.pbf gzipped (Content-Encoding: gzip): --s3-decompress undoes it
    subprocess.run(["rclone", "copy", f"hahr2:{BUCKET}/{region}/{version}", str(dest), "--s3-decompress",
                    "--transfers", "48", "--checkers", "48", "--stats-one-line", "--stats", "30s"],
                   check=True, env=rclone_env())
    missing = [m for m in RESTORE_NEEDS if not (dest / m).exists()]
    if missing:
        raise SystemExit(f"{region}/{version} has no {', '.join(missing)}: it was published before builds carried "
                         "their metadata. Rebuild it whole (hah refresh run --full).")
    return dest


#: What a timetable-only rebuild needs from the version it starts from (``build_manifest``)
RESTORE_NEEDS = ("zones-meta.json", "roads/roads-meta.json", "basemap/basemap-meta.json", "manifest.json")


def cmd_restore(args: argparse.Namespace) -> None:
    print(restore(args.region, Path(args.out), args.version))


def add_parser(sub: argparse._SubParsersAction) -> None:
    p = sub.add_parser("refresh", help="how old each live region's data is; what is due (docs/REFRESH.md)")
    ps = p.add_subparsers(dest="refresh_cmd", required=True)
    st = ps.add_parser("status", help="every live region's data age")
    st.add_argument("--json", action="store_true")
    st.add_argument("--base", default=DATA)
    st.set_defaults(func=cmd_status)
    pl = ps.add_parser("plan", help="what is due for a rebuild")
    pl.add_argument("--json", action="store_true")
    pl.add_argument("--today", help="pretend it is this day (YYYY-MM-DD)")
    pl.add_argument("--base", default=DATA)
    pl.set_defaults(func=cmd_plan)
    rs = ps.add_parser("restore", help="mirror a published version into pipeline/out (for a timetable-only rebuild)")
    rs.add_argument("region")
    rs.add_argument("--version", help="default: the live one")
    rs.add_argument("--out", default=str(Path(__file__).resolve().parents[1] / "out"))
    rs.set_defaults(func=cmd_restore)
