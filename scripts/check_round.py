# -*- coding: utf-8 -*-
"""G2 polling gate: prove stop is gone and the answer length has stopped
growing for two samples at least 60 seconds apart.

Usage:
  python check_round.py --evidence poll.json [--json]
Exit: 0 PASS (RESPONSE_STABLE); 1 FAIL; 2 BLOCKED; 4 IN_PROGRESS/INTERRUPTED.
"""
import argparse
import pathlib
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
except Exception:
    pass

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from gate_common import PASS, FAIL, BLOCKED, IN_PROGRESS, read_json, parse_time, emit, check


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--evidence", required=True)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    p = pathlib.Path(a.evidence)
    if not p.exists():
        return emit({"gate": "G2", "nextState": "STREAMING", "checks": [check("EVIDENCE", False, "EVIDENCE_MISSING")]}, BLOCKED, a.json)
    try:
        e = read_json(p)
    except Exception as ex:
        return emit({"gate": "G2", "nextState": "STREAMING", "checks": [check("EVIDENCE", False, "EVIDENCE_INVALID", note=str(ex))]}, FAIL, a.json)
    samples = e.get("samples") or []
    if len(samples) < 2:
        return emit({"gate": "G2", "nextState": "STREAMING", "checks": [check("SAMPLES>=2", False, "SAMPLES_MISSING")]}, BLOCKED, a.json)
    try:
        times = [parse_time(s.get("at")) for s in samples]
        lens = [int(s.get("chars", -1)) for s in samples]
        stops = [bool(s.get("stop", False)) for s in samples]
    except Exception as ex:
        return emit({"gate": "G2", "nextState": "STREAMING", "checks": [check("SAMPLE_PARSE", False, "SAMPLE_INVALID", note=str(ex))]}, FAIL, a.json)
    errors = [s.get("error") for s in samples if s.get("error")]
    last, prev = samples[-1], samples[-2]
    gap = (times[-1] - times[-2]).total_seconds()
    checks = [
        check("NO_ERROR", not errors, "INTERRUPTED", note=str(errors[:1])),
        check("FINAL_STOP_FALSE", stops[-1] is False, "STOP_STILL_VISIBLE"),
        check("PREV_STOP_FALSE", stops[-2] is False, "STOP_STILL_VISIBLE"),
        check("LENGTH_STABLE", lens[-1] == lens[-2], "LENGTH_GROWING", note="%s != %s" % (lens[-2], lens[-1])),
        check("GAP_GE_60", gap >= 60, "SAMPLE_GAP", note="%.1fs" % gap),
        check("CHARS_NONNEG", lens[-1] >= 0, "CHARS_INVALID"),
    ]
    bad = [c for c in checks if c["status"] != "PASS"]
    if any(c.get("code") == "INTERRUPTED" for c in bad):
        return emit({"gate": "G2", "nextState": "INTERRUPTED", "checks": checks}, IN_PROGRESS, a.json)
    if any(c.get("code") in ("STOP_STILL_VISIBLE", "LENGTH_GROWING") for c in bad):
        return emit({"gate": "G2", "nextState": "STREAMING", "checks": checks}, IN_PROGRESS, a.json)
    code = PASS if not bad else FAIL
    return emit({"gate": "G2", "nextState": "RESPONSE_STABLE" if code == PASS else "STREAMING", "checks": checks}, code, a.json)


if __name__ == "__main__":
    sys.exit(main())
