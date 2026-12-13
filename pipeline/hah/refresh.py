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
#: How many regions one day's run refreshes, oldest first: the 80 regions were all built in one
#: week, so without a cap they would all come due on one day, every month.
DAILY_LIMIT = {"transit": 12, "full": 6}
#: A region whose refresh failed is left alone this long (one alert, not one a day); a run by hand
#: (``--regions``) ignores it.
FAILED_HOLD_DAYS = 7
#: The AWS builder a whole rebuild needs (``hah cloud --size``): Canada's walkability step was
#: killed at 64 GB; the big countries and the biggest states want 64 GB; the rest fit in 32.
AWS_SIZE = {"ca": "xlarge"}
LARGE = {"fr", "de", "br", "it", "es", "pl", "gb", "nl", "au", "mx", "cl", "se", "us-ca", "us-tx", "us-fl", "us-ny"}


def aws_size(region: str) -> str:
    return AWS_SIZE.get(region) or ("large" if region in LARGE else "small")


#: The refresh's own record (which regions failed, when, why), next to the data it refreshes.
STATE_KEY = "ops/refresh-state.json"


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
    restorable: bool = True  # the version carries its steps' metadata (a timetable-only rebuild can start from it)
    error: str | None = None  # the live files couldn't be read: nothing is planned for it today


class Unreadable(Exception):
    """A file of the live site answered neither with itself nor with 404."""


def _get(url: str, s: requests.Session) -> dict | None:
    """The JSON at ``url``; None if it doesn't exist (404); ``Unreadable`` for anything else
    (a network error mustn't read as "absent": that would plan an AWS rebuild, or wipe the holds)."""
    try:
        r = s.get(url, timeout=30)
        if r.status_code == 404:
            return None
        if r.status_code != 200:
            raise Unreadable(f"{url}: HTTP {r.status_code}")
        return r.json()
    except (requests.RequestException, ValueError) as e:
        raise Unreadable(f"{url}: {e}") from e


def _day(iso: str | None) -> str | None:
    return iso[:10] if iso else None


def region_freshness(entry: dict, s: requests.Session, base: str = DATA) -> Freshness:
    try:
        return _region_freshness(entry, s, base)
    except Unreadable as e:
        return Freshness(id=entry["id"], version=entry["version"], built=None, transit_date=None, transit_built=None,
                         transit_oldest_feed=None, osm_fetched=None, full_built=None, error=str(e)[:200])


def _region_freshness(entry: dict, s: requests.Session, base: str) -> Freshness:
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
        restorable=_get(f"{base}/{entry['path']}/zones-meta.json", s) is not None,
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
    if f.error:
        return None
    full_age = _age(f.full_built, today)
    if full_age is None or full_age >= cadence["full"]:
        return "full"
    t_age = _age(f.transit_built, today)
    if f.transit_date and t_age is not None and t_age >= cadence["transit"]:
        return "transit" if f.restorable else "full"  # no metadata to rebuild part of it from
    return None


def cmd_status(args: argparse.Namespace) -> None:
    rows = status(args.base)
    if args.json:
        print(json.dumps([asdict(r) for r in rows], indent=1))
        return
    today = dt.date.today()
    print(f"{'region':7} {'version':12} {'built':10} {'timetable':10} {'tt built':10} {'osm':10} {'part':4}  due")
    for r in rows:
        print(f"{r.id:7} {r.version:12} {r.built or '?':10} {r.transit_date or '-':10} {r.transit_built or '-':10} "
              f"{r.osm_fetched or '?':10} {'yes' if r.restorable else 'no':4}  {due(r, today) or ''}"
              + (f"  (unreadable: {r.error})" if r.error else ""))
    print("part: the version carries its steps' metadata, so timetables can be rebuilt alone (else a whole rebuild)")
    failed = read_state(args.base).get("failed", {})
    for rid, f in sorted(failed.items()):
        held = (today - dt.date.fromisoformat(f["date"])).days < FAILED_HOLD_DAYS
        print(f"FAILED {rid} ({f.get('kind')}) on {f['date']}{', held' if held else ''}: {f.get('detail', '')}")


def read_state(base: str = DATA) -> dict:
    """The run's record, as served (no credentials: the plan job). Absent: empty; unreadable: an error."""
    with requests.Session() as s:
        s.headers["User-Agent"] = USER_AGENT
        return _get(f"{base}/{STATE_KEY}?t={dt.datetime.now().timestamp():.0f}", s) or {"failed": {}}


def read_state_r2(s3) -> dict:
    """The record from R2 itself (the report job, which writes it back): only a missing file is empty."""
    from .publish import BUCKET

    try:
        return json.loads(s3.get_object(Bucket=BUCKET, Key=STATE_KEY)["Body"].read())
    except s3.exceptions.NoSuchKey:
        return {"failed": {}}


def plan(rows: list[Freshness], today: dt.date, state: dict, *, only: list[str] | None = None,
         kind: str | None = None, limit: dict[str, int] = DAILY_LIMIT) -> list[dict]:
    """What today's run does: ``[{region, kind, runner}]``. ``only`` and ``kind`` (a run by hand)
    take the named regions whatever is due, failed or not. Timetables run on a GitHub runner from
    the live version; whole rebuilds on an AWS builder (``hah cloud build --fresh``)."""
    picked: list[dict] = []
    if only:
        by_id = {r.id: r for r in rows}
        for rid in dict.fromkeys(only):  # once each: two jobs would publish one region at once
            if rid not in by_id:
                raise SystemExit(f"{rid} isn't live")
            if by_id[rid].error:
                raise SystemExit(f"{rid}: {by_id[rid].error}")
            k = kind or due(by_id[rid], today) or ("transit" if by_id[rid].restorable else "full")
            picked.append({"region": rid, "kind": k})
    else:
        held = {rid for rid, f in state.get("failed", {}).items()
                if (today - dt.date.fromisoformat(f["date"])).days < FAILED_HOLD_DAYS}
        oldest = sorted(rows, key=lambda r: (r.full_built or "", r.transit_built or ""))
        for k in ("full", "transit"):
            due_now = [r for r in oldest if r.id not in held and due(r, today) == k]
            if k == "transit":
                due_now.sort(key=lambda r: r.transit_built or "")
            picked += [{"region": r.id, "kind": k} for r in due_now[:limit[k]]]
    live = {r.id: r.version for r in rows}
    for p in picked:
        p["live"] = live[p["region"]]  # what it is built from: the publish refuses if that changed meanwhile
        p["runner"] = "actions" if p["kind"] == "transit" else "aws"
        if p["runner"] == "aws":
            p["size"] = aws_size(p["region"])
    return picked


def cmd_plan(args: argparse.Namespace) -> None:
    today = dt.date.fromisoformat(args.today) if args.today else dt.date.today()
    rows = status(args.base)
    for r in rows:
        if r.error:
            print(f"{r.id}: skipped today, the live files couldn't be read ({r.error})")
    items = plan(rows, today, read_state(args.base), only=args.regions, kind=args.kind)
    if args.github_output:  # the workflow's matrices: one per runner
        with open(args.github_output, "a") as f:
            for runner in ("actions", "aws"):
                f.write(f"{runner}={json.dumps([i for i in items if i['runner'] == runner])}\n")
    print(json.dumps(items, indent=1) if args.json else "\n".join(f"{p['region']:7} {p['kind']:8} {p['runner']}" for p in items) or "nothing due")


def scrub(text: str) -> str:
    """The state file is public (data.homearea.info/ops/): no credential that a log line carried."""
    import re

    return re.sub(r"(?i)\b((?:api[_-]?)?key|token|password|secret|sig|signature|account_key)=[^&\s'\"]+", r"\1=…", text)


def record(results: list[dict], state: dict, today: dt.date) -> dict:
    """Fold one run's results (``{region, kind, ok, detail}``) into the state: a failure is kept
    (with its date, which holds the region for ``FAILED_HOLD_DAYS``), a success clears it."""
    failed = dict(state.get("failed", {}))
    for r in results:
        if r.get("ok"):
            failed.pop(r["region"], None)
        else:
            failed[r["region"]] = {"date": today.isoformat(), "kind": r.get("kind"), "detail": scrub(r.get("detail") or "")[:300]}
    return {**state, "failed": failed, "lastRun": today.isoformat()}


def cmd_record(args: argparse.Namespace) -> None:
    """Fold the run's result files into the state in R2; print the alert's text (empty: no alert)."""
    from .publish import BUCKET, _s3, rclone_env

    results = [json.loads(p.read_text()) for p in sorted(Path(args.results).glob("*.json"))]
    s3 = _s3(rclone_env())
    state = record(results, read_state_r2(s3), dt.date.today())
    s3.put_object(Bucket=BUCKET, Key=STATE_KEY, Body=json.dumps(state, indent=1).encode(),
                                 ContentType="application/json", CacheControl="no-cache")
    bad = [r for r in results if not r.get("ok")]
    published = [r for r in results if r.get("ok") and r.get("version")]
    if args.summary:
        Path(args.summary).write_text(
            ("" if not bad else f"{len(bad)} of {len(results)} refreshes failed: "
             + "; ".join(f"{r['region']} ({r.get('kind')}): {(r.get('detail') or '?')[:120]}" for r in bad)
             + f". Live versions stay. Held {FAILED_HOLD_DAYS} days."))
    print(f"{len(results)} refreshes: {len(published)} published, {len(bad)} failed")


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
                         "their metadata. Rebuild it whole (refresh.yml with kind=full).")
    keep_build_dates(dest)
    return dest


def keep_build_dates(out: Path) -> None:
    """A version published before builds wrote ``sources.json`` (2026-12-13) has only its manifest's
    ``builtAt``. Note that as every step's build date, so that a rebuild of only its timetables
    (which writes ``sources.json`` with ``transit`` and ``manifest``) doesn't read as a new whole
    build: else the quarterly whole refresh would never come due."""
    from .cli import SOURCES_FILE, STEPS

    path = out / SOURCES_FILE
    if path.exists():
        return
    built = json.loads((out / "manifest.json").read_text()).get("builtAt")
    if built:
        path.write_text(json.dumps({"steps": {s: {"built": built, "sources": {}} for s in STEPS}}, indent=1))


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
    pl.add_argument("--regions", nargs="+", help="these regions, due or not (a run by hand)")
    pl.add_argument("--kind", choices=["transit", "full"], help="with --regions: this kind of refresh")
    pl.add_argument("--github-output", help="write the matrices (actions=…, aws=…) to this file ($GITHUB_OUTPUT)")
    pl.set_defaults(func=cmd_plan)
    rc = ps.add_parser("record", help="fold a run's results into the state in R2 (the workflow's last job)")
    rc.add_argument("results", help="folder of result files ({region, kind, ok, version, detail})")
    rc.add_argument("--summary", help="write the alert's text here (empty when nothing failed)")
    rc.set_defaults(func=cmd_record)
    rs = ps.add_parser("restore", help="mirror a published version into pipeline/out (for a timetable-only rebuild)")
    rs.add_argument("region")
    rs.add_argument("--version", help="default: the live one")
    rs.add_argument("--out", default=str(Path(__file__).resolve().parents[1] / "out"))
    rs.set_defaults(func=cmd_restore)
