"""Admin tool for the invite-only site (Firebase). Runs locally, never in the page.

Credentials: a Firebase service-account key (console: Project settings ->
Service accounts -> Generate new private key), saved OUTSIDE the repo at
~/.config/bullseye/service-account.json (or pass --key / set
GOOGLE_APPLICATION_CREDENTIALS). Service accounts bypass firestore.rules.

    python -m bullseye.cloud upload 2026-W46 2027-W52   # generate + upload a range of weeks
    python -m bullseye.cloud members add a@x.com b@y.com
    python -m bullseye.cloud members remove a@x.com
    python -m bullseye.cloud members list

Each week opens Monday 00:00 New York time; firestore.rules refuses to serve a
week (answers included) before then.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
from pathlib import Path
from zoneinfo import ZoneInfo

DEFAULT_KEY = Path.home() / ".config" / "bullseye" / "service-account.json"
OPEN_TZ = ZoneInfo("America/New_York")


def db(key: str | None):
    import firebase_admin
    from firebase_admin import credentials, firestore

    path = key or os.environ.get("GOOGLE_APPLICATION_CREDENTIALS") or DEFAULT_KEY
    if not Path(path).exists():
        raise SystemExit(f"No service-account key at {path}. See the docstring at the top of bullseye/cloud.py.")
    if not firebase_admin._apps:
        firebase_admin.initialize_app(credentials.Certificate(str(path)))
    return firestore.client()


def opens(week: str) -> dt.datetime:
    y, w = week.split("-W")
    monday = dt.date.fromisocalendar(int(y), int(w), 1)
    return dt.datetime.combine(monday, dt.time(0, 0), OPEN_TZ)


def week_range(a: str, b: str) -> list[str]:
    start, end = (dt.date.fromisocalendar(int(x.split("-W")[0]), int(x.split("-W")[1]), 1) for x in (a, b))
    out, d = [], start
    while d <= end:
        y, w, _ = d.isocalendar()
        out.append(f"{y}-W{w:02d}")
        d += dt.timedelta(days=7)
    return out


def upload(store, first: str, last: str) -> None:
    from .generate import generate_week
    from .graph import Graph, load_vocab

    g = Graph(load_vocab())
    ref = store.collection("meta").document("index")
    index = {w["id"]: w for w in (ref.get().to_dict() or {}).get("weeks", [])}
    for week in week_range(first, last):
        data = generate_week(g, week)
        store.collection("weeks").document(week).set({"opens": opens(week), "d": json.dumps(data)})
        index[week] = {"id": week, "opens": opens(week)}
        specials = [p["tab"] for p in data["puzzles"] if p["level"].startswith("special")]
        print(f"  {week}  opens {opens(week):%a %d %b %Y}" + (f"  + {', '.join(specials)}" if specials else ""))
    ref.set({"weeks": sorted(index.values(), key=lambda w: w["id"])})
    print(f"uploaded {len(week_range(first, last))} weeks; index has {len(index)}")


def members(store, action: str, emails: list[str]) -> None:
    col = store.collection("members")
    if action == "list":
        for d in col.stream():
            print(" ", d.id)
        return
    for e in emails:
        e = e.strip().lower()
        if action == "add":
            col.document(e).set({"added": dt.datetime.now(dt.timezone.utc)})
            print("  added", e)
        else:
            col.document(e).delete()
            print("  removed", e)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--key", help="service-account JSON (default ~/.config/bullseye/service-account.json)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    up = sub.add_parser("upload")
    up.add_argument("first")
    up.add_argument("last", nargs="?")
    mem = sub.add_parser("members")
    mem.add_argument("action", choices=["add", "remove", "list"])
    mem.add_argument("emails", nargs="*")
    args = ap.parse_args()
    store = db(args.key)
    if args.cmd == "upload":
        upload(store, args.first, args.last or args.first)
    else:
        members(store, args.action, args.emails)


if __name__ == "__main__":
    main()
