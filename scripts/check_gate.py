# -*- coding: utf-8 -*-
"""Unified G0-G4 entry. It routes to the deterministic gates and refuses to
treat a skipped child as success.

Usage:
  python check_gate.py --root consult --task task.json --gate G0
  python check_gate.py --gate G1 --evidence send.json --phase pre
  python check_gate.py --gate G2 --poll poll.json --answer P0.md --chain chain.json --receipt receipt.json
  python check_gate.py --gate G3 --root consult --batch B1 --answer answer-dir
  python check_gate.py --gate G4 --root consult --batch B1 --answer answer-dir
Exit: 0 PASS; 1 FAIL; 2 BLOCKED; 3 ERROR; 4 IN_PROGRESS.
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
SKILL_ROOT = HERE.parent


def run(script, args):
    p = subprocess.run([PY, str(HERE / script)] + [str(x) for x in args],
                       capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=180, env=ENV)
    return p.returncode, (p.stdout or ""), (p.stderr or "")


def parse_json(text):
    try:
        return json.loads(text)
    except Exception:
        return None


def result(gate, code, next_state, checks, notes=None):
    return {"gate": gate, "status": {0: "PASS", 1: "FAIL", 2: "BLOCKED", 3: "ERROR", 4: "IN_PROGRESS"}.get(code, "ERROR"),
            "nextState": next_state, "checks": checks, "notes": notes or []}


def read_text(path):
    return pathlib.Path(path).read_text(encoding="utf-8", errors="replace")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default="consult")
    ap.add_argument("--task", default="")
    ap.add_argument("--gate", required=True, choices=["G0", "G1", "G2", "G3", "G4"])
    ap.add_argument("--evidence", default="")
    ap.add_argument("--phase", default="pre", choices=["pre", "post"])
    ap.add_argument("--poll", default="")
    ap.add_argument("--answer", default="")
    ap.add_argument("--chain", default="")
    ap.add_argument("--receipt", default="")
    ap.add_argument("--dom-chars", type=int, default=0)
    ap.add_argument("--batch", default="")
    ap.add_argument("--out", default="")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    checks, code, next_state = [], 0, "LOCAL_ONLY"

    if a.gate == "G0":
        if not a.task:
            code, next_state = 2, "LOCAL_BLOCKED"; checks.append({"rule": "TASK_PATH", "status": "FAIL", "code": "TASK_MISSING"})
        else:
            tp = pathlib.Path(a.task)
            try:
                task = json.loads(read_text(tp))
            except Exception as ex:
                task = {}
                checks.append({"rule": "TASK_JSON", "status": "FAIL", "code": "TASK_INVALID", "note": str(ex)})
            for key in ("taskId", "taskType", "consultMode", "ruleVersion", "skillHash", "plannedParts"):
                checks.append({"rule": "TASK:" + key, "status": "PASS" if task.get(key) not in (None, "", []) else "FAIL", "code": "TASK_INPUT_INVALID"})
            g0 = tp.parent / "G0.md"
            if not g0.exists():
                checks.append({"rule": "G0_CARD", "status": "FAIL", "code": "G0_MISSING"})
            else:
                text = read_text(g0)
                lines = text.splitlines()
                labels = ("问题", "已排除", "已测量", "为什么仓库答不了")
                for lab in labels:
                    row = [x for x in lines if x.strip().startswith(lab + "：") or x.strip().startswith(lab + ":")]
                    val = row[0].split("：", 1)[-1].split(":", 1)[-1].strip() if row else ""
                    checks.append({"rule": "G0:" + lab, "status": "PASS" if val else "FAIL", "code": "G0_FIELD_EMPTY"})
                ex = next((x for x in lines if x.strip().startswith("已排除")), "")
                checks.append({"rule": "G0:EVIDENCE", "status": "PASS" if any(ch.isdigit() for ch in ex) or "|" in ex or " " in ex else "FAIL", "code": "G0_NO_EVIDENCE"})
            h = task.get("skillHash")
            actual = None
            skill = SKILL_ROOT / "SKILL.md"
            if skill.exists():
                import hashlib
                actual = hashlib.sha256(skill.read_bytes()).hexdigest()
                checks.append({"rule": "SKILL_HASH", "status": "PASS" if h == actual else "FAIL", "code": "SKILL_VERSION_MISMATCH"})
            pre_code, pre_out, pre_err = run("check_preflight.py", ["--skill-root", str(SKILL_ROOT), "--no-mirror", "--json"])
            pre = parse_json(pre_out) or {}
            checks.extend(pre.get("checks", []))
            if pre_code == 2:
                code = 2
            elif pre_code == 1:
                code = 1
            if code == 0 and any(c.get("status") == "FAIL" for c in checks):
                code = 1
            next_state = "LOCAL_ONLY" if code == 0 and task.get("taskType") == "local" else ("PACKAGE_READY" if code == 0 else "LOCAL_BLOCKED")

    elif a.gate == "G1":
        if not a.evidence:
            code, next_state, checks = 2, "PACKAGE_READY", [{"rule": "EVIDENCE", "status": "FAIL", "code": "EVIDENCE_MISSING"}]
        else:
            c, out, err = run("check_send.py", ["--evidence", a.evidence, "--phase", a.phase, "--json"])
            child = parse_json(out) or {"checks": [{"rule": "CHECK_SEND", "status": "FAIL", "note": err[:300]}]}
            checks = child.get("checks", [])
            code = c
            next_state = "SEND_READY" if code == 0 else "PACKAGE_READY"

    elif a.gate == "G2":
        if not a.poll or not a.answer or not a.chain:
            code, next_state = 2, "STREAMING"
            checks = [{"rule": "G2_INPUTS", "status": "FAIL", "code": "G2_INPUT_MISSING"}]
        else:
            c1, out1, err1 = run("check_round.py", ["--evidence", a.poll, "--json"])
            r1 = parse_json(out1) or {}
            c2, out2, err2 = run("check_extract.py", ["--answer", a.answer, "--chain", a.chain, "--receipt", a.receipt, "--dom-chars", a.dom_chars, "--json"])
            r2 = parse_json(out2) or {}
            checks = (r1.get("checks", []) + r2.get("checks", []))
            if c1 == 4 or c1 == 0 and c2 == 0:
                code = 0 if c1 == 0 and c2 == 0 else 4
            elif c1 == 2 or c2 == 2:
                code = 2
            elif c1 == 1 or c2 == 1:
                code = 1
            else:
                code = 3
            next_state = "EXTRACT_VERIFIED" if code == 0 else ("INTERRUPTED" if r1.get("nextState") == "INTERRUPTED" else "STREAMING")
            if code == 0 and any(c.get("status") != "PASS" for c in checks):
                code = 1
                next_state = "STREAMING"

    elif a.gate in ("G3", "G4"):
        if not a.batch:
            code, next_state = 2, "EXTRACT_VERIFIED"
            checks = [{"rule": "BATCH", "status": "FAIL", "code": "BATCH_MISSING"}]
        else:
            c1, out1, err1 = run("check_archive.py", [a.root, "--batch", a.batch, "--json"])
            r1 = parse_json(out1) or {}
            checks = r1.get("checks", [])
            c2 = 0
            if a.answer:
                c2, out2, err2 = run("check_figures.py", ["--answer", a.answer, "--json"])
                checks += (parse_json(out2) or {}).get("checks", [])
            if c1 == 0 and c2 == 0:
                code = 0
            elif c1 in (2, 3) or c2 in (2, 3):
                code = c1 if c1 in (2, 3) else c2
            else:
                code = 1
            next_state = "ARCHIVED" if code == 0 and a.gate == "G3" else ("ARCHIVED" if code == 0 else "EXTRACT_VERIFIED")
            if a.gate == "G4" and code == 0:
                batch_dir = None
                for bj in pathlib.Path(a.root).glob("*/*/batch.json"):
                    try:
                        bj_data = json.loads(bj.read_text(encoding="utf-8"))
                    except Exception:
                        bj_data = {}
                    if bj.parent.name == a.batch or bj_data.get("batchId") == a.batch:
                        batch_dir = bj.parent
                        break
                if batch_dir is None:
                    code = 2
                    checks.append({"rule": "BATCH_DIR", "status": "FAIL", "code": "BATCH_MISSING"})
                    next_state = "LOCAL_BLOCKED"
                else:
                    c3, out3, err3 = run("check_local_validation.py", ["--batch", str(batch_dir), "--require", "--json"])
                    checks += (parse_json(out3) or {}).get("checks", [])
                    code = c3
                    next_state = "ACCEPTED" if code == 0 else "LOCAL_BLOCKED"

    payload = result(a.gate, code, next_state, checks)
    if a.out:
        pathlib.Path(a.out).write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if a.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print(payload["gate"] + " " + payload["status"] + " -> " + payload["nextState"])
        for c in payload["checks"]:
            if c.get("status") != "PASS":
                print("  " + c.get("rule", "?") + ": " + c.get("code", "FAIL"))
    return code


if __name__ == "__main__":
    sys.exit(main())
