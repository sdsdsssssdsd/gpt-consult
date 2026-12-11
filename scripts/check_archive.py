# -*- coding: utf-8 -*-
"""G3 archive gate: run structure, batch and strict answer checks as one
aggregate. It does not replace check_consult; it prevents skipping a child.

Usage: python check_archive.py <consult-root> --batch <batchId> [--json]
Exit: 0 PASS; 1 FAIL; 2 BLOCKED; 3 ERROR.
"""
import argparse
import json
import os
import pathlib
import subprocess
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
except Exception:
    pass

HERE = pathlib.Path(__file__).resolve().parent
ENV = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
PY = sys.executable


def run(script, args):
    p = subprocess.run([PY, str(HERE / script)] + list(args), capture_output=True,
                       text=True, encoding="utf-8", errors="replace", timeout=120, env=ENV)
    return p.returncode, (p.stdout or ""), (p.stderr or "")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("root", nargs="?", default="consult")
    ap.add_argument("--batch", required=True)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    root = pathlib.Path(a.root)
    if not root.exists():
        print("ERROR: root not found: " + str(root), file=sys.stderr)
        return 2
    results = []
    codes = []
    for name, script, args in [
        ("structure", "check_structure.py", [str(root), "--batch", a.batch]),
        ("batches", "check_batches.py", [str(root)]),
        ("answers", "check_consult.py", [str(root), "--batch", a.batch, "--strict"]),
    ]:
        try:
            code, out, err = run(script, args)
        except Exception as ex:
            code, out, err = 3, "", str(ex)
        results.append({"check": name, "exit": code, "stdout": out[-3000:], "stderr": err[-1000:]})
        codes.append(code)
    if any(c == 3 for c in codes):
        code = 3
    elif any(c == 2 for c in codes):
        code = 2
    elif any(c == 1 for c in codes):
        code = 1
    else:
        code = 0
    payload = {"gate": "G3", "status": {0: "PASS", 1: "FAIL", 2: "BLOCKED", 3: "ERROR"}[code],
               "nextState": "ARCHIVED" if code == 0 else "EXTRACT_VERIFIED",
               "batch": a.batch, "checks": results}
    if a.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        for r in results:
            print(r["check"] + ": exit " + str(r["exit"]))
            if r["stdout"].strip():
                print(r["stdout"].strip().splitlines()[-1])
        print("RESULT: " + payload["status"])
    return code


if __name__ == "__main__":
    sys.exit(main())
