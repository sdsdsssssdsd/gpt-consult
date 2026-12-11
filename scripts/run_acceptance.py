# -*- coding: utf-8 -*-
"""Run the skill acceptance suite in the documented order.

Usage: python scripts/run_acceptance.py [--json]
Exit: 0 all pass; 1 one or more fail.
"""
import argparse
import json
import pathlib
import subprocess
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
except Exception:
    pass

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
PY = sys.executable


def run(name, cmd):
    p = subprocess.run(cmd, cwd=str(ROOT), capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300)
    return {"name": name, "exit": p.returncode, "stdout": (p.stdout or "")[-4000:], "stderr": (p.stderr or "")[-2000:]}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    py_files = [str(HERE / x) for x in ("gate_common.py", "check_preflight.py", "check_send.py", "check_round.py",
                                        "check_extract.py", "check_batches.py", "check_archive.py", "check_figures.py",
                                        "check_local_validation.py", "check_gate.py", "new_consult.py", "new_round.py",
                                        "check_consult.py", "check_structure.py", "gate_sim.py")]
    steps = [
        run("py_compile", [PY, "-m", "py_compile"] + py_files),
        run("gate_sim", [PY, str(HERE / "gate_sim.py")]),
        run("consult_gate_fixtures", [PY, str(HERE / "test_check_consult_gates.py")]),
        run("skill_unittest", [PY, "-m", "unittest", "discover", "-s", str(ROOT / "tests"), "-p", "test_*.py", "-v"]),
    ]
    ok = all(x["exit"] == 0 for x in steps)
    if a.json:
        print(json.dumps({"ok": ok, "steps": steps}, ensure_ascii=False, indent=2))
    else:
        for x in steps:
            print(("PASS " if x["exit"] == 0 else "FAIL ") + x["name"] + " exit=" + str(x["exit"]))
            if x["exit"] != 0 and x["stdout"]:
                print(x["stdout"].strip().splitlines()[-1])
            if x["exit"] != 0 and x["stderr"]:
                print(x["stderr"].strip().splitlines()[-1])
        print("RESULT: " + ("OK" if ok else "FAIL"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
