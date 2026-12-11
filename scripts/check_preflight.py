# -*- coding: utf-8 -*-
"""G0 preflight: verify the skill identity, required references, scripts,
templates and optional mirror before any browser work.

Usage:
  python check_preflight.py [--skill-root DIR] [--mirror-root DIR] [--require-mirror]
                            [--expected-hash SHA] [--json]
Exit: 0 PASS; 1 FAIL; 2 BLOCKED; 3 ERROR.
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
from gate_common import PASS, FAIL, BLOCKED, ERROR, sha_file, missing, read_json, emit, check

REQUIRED_REFS = [
    "references/gate-contract.md",
    "references/archive.md",
    "references/channels.md",
    "references/figures.md",
]
REQUIRED_SCRIPTS = [
    "scripts/check_consult.py",
    "scripts/check_structure.py",
    "scripts/check_batches.py",
    "scripts/check_send.py",
    "scripts/check_round.py",
    "scripts/check_extract.py",
    "scripts/check_archive.py",
    "scripts/check_figures.py",
    "scripts/check_local_validation.py",
    "scripts/check_gate.py",
    "scripts/gate_sim.py",
    "scripts/make_extract_receipt.py",
]
REQUIRED_TEMPLATES = [
    "templates/task.json",
    "templates/G0.md",
    "templates/QUESTION.md",
    "templates/DELTA.md",
    "templates/BATCH.md",
    "templates/batch.json",
    "templates/index.json",
    "templates/extract_receipt.json",
    "templates/send-evidence.json",
    "templates/poll.json",
    "templates/LOCAL_VALIDATION.json",
]
REQUIRED_CONTRACT = [
    "contract/ACCEPTANCE.md",
    "contract/task.schema.json",
    "contract/gate-report.schema.json",
]


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--skill-root", default=str(HERE.parent))
    ap.add_argument("--mirror-root", default=str(pathlib.Path.home() / ".dsh" / "skills" / "gpt-consult"))
    ap.add_argument("--no-mirror", action="store_true")
    ap.add_argument("--require-mirror", action="store_true")
    ap.add_argument("--expected-hash", default="")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    root = pathlib.Path(a.skill_root).resolve()
    checks, notes = [], []
    skill = root / "SKILL.md"
    if not skill.exists():
        return emit({"gate": "G0", "nextState": "BLOCKED", "checks": [check("ACTIVE_SKILL_EXISTS", False, "SKILL_MISSING")]}, BLOCKED, a.json)
    required = [root / p for p in REQUIRED_REFS + REQUIRED_SCRIPTS + REQUIRED_TEMPLATES + REQUIRED_CONTRACT]
    miss = missing(required)
    checks.append(check("REQUIRED_FILES", not miss, "FILE_MISSING", miss))
    if miss:
        notes.append("missing: " + ", ".join(miss))
    h = sha_file(skill)
    checks.append(check("SKILL_HASH", True, "", [h], "sha256 of SKILL.md"))
    if a.expected_hash and a.expected_hash != h:
        checks.append(check("EXPECTED_HASH", False, "SKILL_VERSION_MISMATCH", [h, a.expected_hash]))
    text = skill.read_text(encoding="utf-8", errors="replace")
    for sec in ("## 0.", "## 1.", "## 7.", "## 8."):
        checks.append(check("SECTION:" + sec, sec in text, "SECTION_MISSING"))
    mirror = pathlib.Path(a.mirror_root)
    mirror_info = None
    if not a.no_mirror and mirror.exists():
        mskill = mirror / "SKILL.md"
        if mskill.exists():
            mh = sha_file(mskill)
            mirror_info = {"path": str(mirror), "sha256": mh}
            same = mh == h
            if not same:
                checks.append(check("MIRROR_SYNC", False, "SKILL_VERSION_MISMATCH", [h, mh]))
                notes.append("mirror differs: " + str(mskill))
            else:
                checks.append(check("MIRROR_SYNC", True, "", [mh]))
        else:
            checks.append(check("MIRROR_SKILL", False, "SKILL_MISSING", [str(mskill)]))
    bad = [c for c in checks if c["status"] != "PASS"]
    hard = [c for c in bad if c.get("code") in ("SKILL_MISSING", "FILE_MISSING", "EXPECTED_HASH") or
            (a.require_mirror and c.get("code") == "SKILL_VERSION_MISMATCH")]
    code = FAIL if hard or (a.expected_hash and a.expected_hash != h) else PASS
    if miss and any(c.get("code") == "FILE_MISSING" for c in bad):
        code = BLOCKED
    if not a.no_mirror and mirror.exists() and mirror_info is None:
        code = BLOCKED
    payload = {"gate": "G0", "nextState": "LOCAL_ONLY" if code == PASS else "LOCAL_BLOCKED",
               "skillRoot": str(root), "skillHash": h, "mirror": mirror_info,
               "checks": checks, "notes": notes}
    return emit(payload, code, a.json)


if __name__ == "__main__":
    sys.exit(main())
