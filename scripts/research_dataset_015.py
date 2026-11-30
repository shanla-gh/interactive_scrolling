# ruff: noqa: E501 - usage text
"""Brief 015 (M131): dataset manifest for research recordings (development / validation / holdout).

Usage (PowerShell, in E:\\interactive_scrolling):
    .venv\\Scripts\\python.exe scripts\research_dataset_015.py list
    .venv\\Scripts\\python.exe scripts\research_dataset_015.py register <id> --role development --group 20261201
    .venv\\Scripts\\python.exe scripts\research_dataset_015.py verify
    .venv\\Scripts\\python.exe scripts\research_dataset_015.py open-holdout <id> --commit <frozen git commit> --config <config hash>

A session group (normally one sitting) never spans two roles. A holdout opens only for one
frozen candidate; a second, different candidate is refused (the data is then spent).
"""

from __future__ import annotations

import argparse
from pathlib import Path

from interactive_scrolling.research.dataset import ROLES, Dataset, DatasetError

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[1])
    p.add_argument("--root", type=Path, default=ROOT / "research_recordings")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list")
    r = sub.add_parser("register")
    r.add_argument("id")
    r.add_argument("--role", required=True, choices=ROLES)
    r.add_argument("--group", required=True)
    r.add_argument("--conditions", default="")
    v = sub.add_parser("verify")
    v.add_argument("id", nargs="?")
    o = sub.add_parser("open-holdout")
    o.add_argument("id")
    o.add_argument("--commit", required=True)
    o.add_argument("--config", required=True)
    args = p.parse_args()
    ds = Dataset(args.root)
    try:
        if args.cmd == "list":
            for rid, e in sorted(ds.recordings.items()):
                opened = f" opened {len(e['opened'])}x" if e.get("opened") else ""
                print(
                    f"{rid:32s} {e['role']:12s} group {e['group']:12s} {len(e['files'])} files{opened}"
                )
        elif args.cmd == "register":
            ds.register(args.id, args.role, args.group, {"conditions": args.conditions})
            print(f"registered {args.id} as {args.role} (group {args.group})")
        elif args.cmd == "verify":
            ids = [args.id] if args.id else sorted(ds.recordings)
            bad = 0
            for rid in ids:
                problems = ds.verify(rid)
                bad += bool(problems)
                print(f"{rid}: {'ok' if not problems else '; '.join(problems)}")
            return 1 if bad else 0
        elif args.cmd == "open-holdout":
            print(ds.open_holdout(args.id, args.commit, args.config))
    except DatasetError as exc:
        print(f"refused: {exc}")
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
