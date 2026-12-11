# -*- coding: utf-8 -*-
"""Create a round/attempt evidence folder from the skill templates.

Usage: python new_round.py --task-dir consult/_tasks/T001 --round r1 --attempt a1
Exit: 0 created; 2 existing.
"""
import argparse
import pathlib
import shutil
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
except Exception:
    pass

HERE = pathlib.Path(__file__).resolve().parent
TPL = HERE.parent / "templates"


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--task-dir", required=True)
    ap.add_argument("--round", required=True)
    ap.add_argument("--attempt", default="a1")
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args(argv)
    d = pathlib.Path(a.task_dir) / "_work" / "rounds" / a.round / ("attempt-" + a.attempt)
    if d.exists() and not a.force:
        print("ERROR: exists: " + str(d), file=sys.stderr)
        return 2
    d.mkdir(parents=True, exist_ok=True)
    for name in ("send-evidence.json", "poll.json"):
        shutil.copyfile(TPL / name, d / name)
    (d / "README.md").write_text("# " + a.round + " / " + a.attempt + "\n\nWrite only observed evidence here; do not put conclusions here.\n", encoding="utf-8")
    print("OK " + str(d))
    return 0


if __name__ == "__main__":
    sys.exit(main())
