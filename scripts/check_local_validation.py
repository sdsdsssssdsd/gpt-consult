# -*- coding: utf-8 -*-
"""G4 local-validation gate: an archived answer is not an accepted answer.

Usage:
  python check_local_validation.py --batch <batch-dir> [--require] [--json]
Exit: 0 PASS (ACCEPTED) or PASS (ARCHIVED when not required); 1 FAIL; 2 BLOCKED.
"""
import argparse
import json
import pathlib
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
except Exception:
    pass

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from gate_common import PASS, FAIL, BLOCKED, read_json, emit, check


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--batch", required=True)
    ap.add_argument("--require", action="store_true")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    d = pathlib.Path(a.batch)
    if not d.exists():
        return emit({"gate": "G4", "nextState": "LOCAL_BLOCKED", "checks": [check("BATCH_DIR", False, "BATCH_MISSING")]}, BLOCKED, a.json)
    fp = d / "LOCAL_VALIDATION.json"
    if not fp.exists():
        code = BLOCKED if a.require else PASS
        return emit({"gate": "G4", "nextState": "ARCHIVED" if code == PASS else "LOCAL_BLOCKED",
                     "checks": [check("LOCAL_EVIDENCE", not a.require, "LOCAL_EVIDENCE_MISSING")]}, code, a.json)
    try:
        v = read_json(fp)
    except Exception as ex:
        return emit({"gate": "G4", "nextState": "LOCAL_BLOCKED", "checks": [check("LOCAL_JSON", False, "LOCAL_JSON_INVALID", note=str(ex))]}, FAIL, a.json)
    checks = []
    checks.append(check("STATUS_ACCEPTED", v.get("status") == "ACCEPTED", "LOCAL_STATUS_NOT_ACCEPTED", note=str(v.get("status"))))
    refs = v.get("localEvidenceRefs") or []
    checks.append(check("EVIDENCE_REFS", bool(refs), "LOCAL_REFS_EMPTY"))
    rows = v.get("checks") or []
    checks.append(check("HAS_CHECKS", bool(rows), "LOCAL_CHECKS_EMPTY"))
    for i, row in enumerate(rows):
        cmd = str(row.get("command", "")).strip()
        checks.append(check("CHECK_COMMAND:" + str(i), bool(cmd), "LOCAL_COMMAND_MISSING"))
        checks.append(check("CHECK_EXIT:" + str(i), row.get("exitCode") == 0, "LOCAL_COMMAND_FAILED", note=str(row.get("exitCode"))))
        if row.get("outputSha256") and row.get("output"):
            import hashlib
            got = hashlib.sha256(str(row["output"]).encode("utf-8")).hexdigest()
            checks.append(check("OUTPUT_SHA:" + str(i), got == row["outputSha256"], "LOCAL_OUTPUT_SHA_MISMATCH"))
    bad = [c for c in checks if c["status"] != "PASS"]
    code = PASS if not bad else FAIL
    return emit({"gate": "G4", "nextState": "ACCEPTED" if code == PASS else "LOCAL_BLOCKED", "checks": checks}, code, a.json)


if __name__ == "__main__":
    sys.exit(main())
