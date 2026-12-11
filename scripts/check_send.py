# -*- coding: utf-8 -*-
"""G1 send gate. It consumes structured evidence written from real browser
observations; it never trusts a bare "checked": true.

Usage:
  python check_send.py --evidence send.json [--phase pre|post] [--json]
Exit: 0 PASS; 1 FAIL; 2 BLOCKED; 3 ERROR.
"""
import argparse
import pathlib
import re
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
except Exception:
    pass
import zipfile

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from gate_common import PASS, FAIL, BLOCKED, ERROR, sha_bytes, sha_file, read_json, parse_time, emit, check

FORBIDDEN = re.compile(r"(不超过|字以内|≤\s*\d+\s*字|简明|只给结论|max\s+\d+\s+words|keep\s+it\s+brief)", re.I)
REQUIRED_PREFIXES = ("raw/", "src/", "contract/")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--evidence", required=True)
    ap.add_argument("--phase", choices=["pre", "post"], default="pre")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    p = pathlib.Path(a.evidence)
    if not p.exists():
        return emit({"gate": "G1", "nextState": "PACKAGE_READY", "checks": [check("EVIDENCE", False, "EVIDENCE_MISSING")]}, BLOCKED, a.json)
    try:
        e = read_json(p)
    except Exception as ex:
        return emit({"gate": "G1", "nextState": "PACKAGE_READY", "checks": [check("EVIDENCE", False, "EVIDENCE_INVALID", note=str(ex))]}, FAIL, a.json)
    phase = e.get("phase", a.phase)
    channel = e.get("channel", "gpt")
    checks = []

    def add(rule, ok, code="", evidence=None, note=""):
        checks.append(check(rule, ok, code, evidence, note))

    prompt = e.get("prompt") or {}
    pp = pathlib.Path(prompt.get("path", ""))
    prompt_text = ""
    if not pp.exists():
        add("PROMPT_EXISTS", False, "PROMPT_MISSING", [str(pp)])
    else:
        prompt_text = pp.read_text(encoding="utf-8", errors="replace")
        add("PROMPT_EXISTS", True, "", [str(pp)])
        add("PROMPT_NO_LENGTH_LIMIT", not FORBIDDEN.search(prompt_text), "PROMPT_LIMITS_LENGTH")
        add("PROMPT_MATERIAL_BOUNDARY", "附件为准" in prompt_text, "PROMPT_NO_BOUNDARY")
        if prompt.get("sha256"):
            add("PROMPT_SHA", sha_file(pp) == prompt["sha256"], "PROMPT_HASH_MISMATCH", [sha_file(pp), prompt["sha256"]])

    sb = e.get("sendButton") or {}
    add("SEND_BUTTON_BOOL", isinstance(sb.get("ariaDisabled"), bool), "SEND_BUTTON_TYPE")
    add("SEND_BUTTON_ENABLED", sb.get("ariaDisabled") is False, "SEND_BUTTON_DISABLED")

    if channel == "gemini":
        gem = e.get("gemini") or {}
        facts = gem.get("inlineFacts") or []
        add("GEMINI_NO_ZIP", not bool(e.get("package")), "ZIP_NOT_ALLOWED")
        add("GEMINI_FACTS_9_12", 9 <= len(facts) <= 12 and all(str(x).startswith("E") for x in facts), "INLINE_FACTS_INVALID")
        add("GEMINI_PROBE", (gem.get("probe") or {}).get("ok") is True, "PROBE_NOT_OK")
        add("GEMINI_PILL", "gemini" in str((e.get("pill") or {}).get("text", "")).lower(), "PILL_NOT_GEMINI")
    else:
        pkg = e.get("package") or {}
        zp = pathlib.Path(pkg.get("path", ""))
        if not zp.exists():
            add("ZIP_EXISTS", False, "ZIP_MISSING", [str(zp)])
        else:
            data = zp.read_bytes()
            add("ZIP_EXISTS", True, "", [str(zp)])
            add("ZIP_BYTES", int(pkg.get("bytes", -1)) == len(data), "ZIP_BYTES_MISMATCH", note="local=%d evidence=%s" % (len(data), pkg.get("bytes")))
            add("ZIP_SHA256", pkg.get("sha256") == sha_bytes(data), "ZIP_HASH_MISMATCH", [sha_bytes(data), pkg.get("sha256")])
            try:
                with zipfile.ZipFile(zp) as z:
                    names = [n for n in z.namelist() if not n.endswith("/")]
                required = ["QUESTION.md", "DELTA.md"]
                ok_files = all(n in names for n in required)
                ok_dirs = all(any(n.startswith(prefix) for n in names) for prefix in REQUIRED_PREFIXES)
                add("ZIP_CONTENT", ok_files and ok_dirs, "ZIP_CONTENT_INCOMPLETE", note="names=%d" % len(names))
            except Exception as ex:
                add("ZIP_READABLE", False, "ZIP_INVALID", note=str(ex))
        chip = e.get("chip") or {}
        add("CHIP_PRESENT", chip.get("present") is True, "CHIP_MISSING")
        add("CHIP_NAME", chip.get("name") == zp.name if zp.exists() else False, "CHIP_NAME_MISMATCH")
        add("CHIP_BYTES", int(chip.get("bytes", -1)) == int(pkg.get("bytes", -2)), "CHIP_BYTES_MISMATCH")
        pill = (e.get("pill") or {}).get("text", "")
        add("PILL_6_2", "6.2" in str(pill), "PILL_NOT_6.2", note=str(pill))

    if phase == "post":
        sent = e.get("sent") or {}
        try:
            parse_time(sent.get("at"))
            time_ok = True
        except Exception:
            time_ok = False
        add("SENT_TIME", time_ok, "SENT_TIME_INVALID")
        add("SENT_EVIDENCE", bool(sent.get("evidenceRef") or sent.get("messageId")), "SENT_EVIDENCE_MISSING")
    bad = [c for c in checks if c["status"] != "PASS"]
    if any(c.get("code") in ("EVIDENCE_MISSING", "PROMPT_MISSING", "ZIP_MISSING", "CHIP_MISSING", "SENT_EVIDENCE_MISSING") for c in bad):
        return emit({"gate": "G1", "nextState": "PACKAGE_READY", "checks": checks}, BLOCKED, a.json)
    if any(c.get("code") == "ZIP_INVALID" for c in bad):
        return emit({"gate": "G1", "nextState": "PACKAGE_READY", "checks": checks}, FAIL, a.json)
    code = PASS if not bad else FAIL
    return emit({"gate": "G1", "nextState": "SEND_READY" if code == PASS else "PACKAGE_READY", "checks": checks}, code, a.json)


if __name__ == "__main__":
    sys.exit(main())
