# -*- coding: utf-8 -*-
"""G2 extraction gate: answer header, body hash, raw-conversation containment,
receipt, table/formula presence and DOM ratio.

Usage:
  python check_extract.py --answer P0.md --chain chain.json --receipt receipt.json [--dom-chars N] [--json]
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

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from gate_common import PASS, FAIL, BLOCKED, ERROR, sha_bytes, read_json, emit, check

TRIPLE = chr(96) * 3


def parse_header(text):
    head = {}
    for line in text.splitlines()[:8]:
        if ":" in line:
            k, v = line.split(":", 1)
            head[k.strip().lower()] = v.strip()
    return head


def body_of(text):
    parts = text.split("\n\n", 1)
    return parts[1] if len(parts) == 2 else ""


def strip_code(text):
    text = re.sub(re.escape(TRIPLE) + r".*?" + re.escape(TRIPLE), "", text, flags=re.S)
    inline = chr(96) + r"[^" + chr(96) + r"\n]*" + chr(96)
    return re.sub(inline, "", text)


def formula_ok(text):
    t = strip_code(text)
    return (len(re.findall(r"(?<!\\)\\\(", t)) == len(re.findall(r"(?<!\\)\\\)", t))
            and t.count("$$") % 2 == 0
            and (t.count("$") - 2 * t.count("$$")) % 2 == 0)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--answer", required=True)
    ap.add_argument("--chain", required=True)
    ap.add_argument("--receipt", default="")
    ap.add_argument("--dom-chars", type=int, default=0)
    ap.add_argument("--min-bytes", type=int, default=2000)
    ap.add_argument("--allow-empty-table", action="store_true", help="only with a written exception in contract")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    apath = pathlib.Path(a.answer)
    cpath = pathlib.Path(a.chain)
    checks = []
    if not apath.exists():
        return emit({"gate": "G2", "nextState": "EXTRACT_VERIFIED", "checks": [check("ANSWER_EXISTS", False, "ANSWER_MISSING")]}, BLOCKED, a.json)
    if not cpath.exists():
        return emit({"gate": "G2", "nextState": "EXTRACT_VERIFIED", "checks": [check("CHAIN_EXISTS", False, "CHAIN_MISSING")]}, BLOCKED, a.json)
    try:
        text = apath.read_text(encoding="utf-8")
        head = parse_header(text)
        body = body_of(text)
        chain = read_json(cpath)
        raw = chain.get("body", "")
    except Exception as ex:
        return emit({"gate": "G2", "nextState": "EXTRACT_VERIFIED", "checks": [check("READ", False, "READ_ERROR", note=str(ex))]}, FAIL, a.json)
    checks.extend([
        check("ANSWER_BYTES", apath.stat().st_size >= a.min_bytes, "ANSWER_TOO_SMALL", note=str(apath.stat().st_size)),
        check("HEADER_CONVERSATION", bool(head.get("conversation id")), "HEADER_MISSING"),
        check("HEADER_RETRIEVED", bool(head.get("retrieved at")), "HEADER_MISSING"),
        check("HEADER_MODEL", bool(head.get("model")), "HEADER_MISSING"),
        check("HEADER_PART", bool(head.get("part")), "HEADER_MISSING"),
        check("HEADER_CHARS", head.get("chars", "").isdigit() and int(head.get("chars", -1)) == len(body), "HEADER_CHARS_MISMATCH"),
        check("HEADER_SHA", head.get("sha256") == sha_bytes(body.encode("utf-8")), "HEADER_SHA_MISMATCH"),
        check("BODY_IN_RAW", bool(body.strip()) and body.strip() in raw, "BODY_NOT_IN_RAW"),
        check("RAW_GE_BODY", len(raw) >= len(body), "RAW_SHORTER_THAN_BODY"),
        check("GFM_TABLE", a.allow_empty_table or any(re.match(r"^\s*\|", ln) for ln in body.splitlines()), "GFM_TABLE_MISSING"),
        check("FORMULA", formula_ok(body), "FORMULA_UNBALANCED"),
    ])
    if a.dom_chars > 0:
        checks.append(check("CHARS_GT_DOM", len(body) > a.dom_chars, "DOM_RATIO", note="body=%d dom=%d" % (len(body), a.dom_chars)))
    receipt = pathlib.Path(a.receipt) if a.receipt else apath.parent / "extract_receipt.json"
    if not receipt.exists():
        checks.append(check("RECEIPT_EXISTS", False, "RECEIPT_MISSING"))
    else:
        try:
            r = read_json(receipt)
            checks.extend([
                check("RECEIPT_CID", r.get("conversationId") == head.get("conversation id"), "RECEIPT_CID_MISMATCH"),
                check("RECEIPT_BODY_SHA", r.get("bodySha256") == sha_bytes(body.encode("utf-8")), "RECEIPT_SHA_MISMATCH"),
                check("RECEIPT_BODY_IN_RAW", r.get("bodyInRaw") is True, "RECEIPT_NOT_IN_RAW"),
                check("RECEIPT_RAW_GE_BODY", int(r.get("rawChars") or 0) >= len(body), "RECEIPT_RAW_SHORT"),
            ])
        except Exception as ex:
            checks.append(check("RECEIPT_READ", False, "RECEIPT_INVALID", note=str(ex)))
    bad = [c for c in checks if c["status"] != "PASS"]
    missing_codes = ("ANSWER_MISSING", "CHAIN_MISSING", "RECEIPT_MISSING")
    if any(c.get("code") in missing_codes for c in bad):
        return emit({"gate": "G2", "nextState": "EXTRACT_VERIFIED", "checks": checks}, BLOCKED, a.json)
    code = PASS if not bad else FAIL
    return emit({"gate": "G2", "nextState": "EXTRACT_VERIFIED" if code == PASS else "STREAMING", "checks": checks,
                 "bodyChars": len(body), "rawChars": len(raw), "gfmRows": sum(1 for x in body.splitlines() if re.match(r"^\s*\|", x))}, code, a.json)


if __name__ == "__main__":
    sys.exit(main())
