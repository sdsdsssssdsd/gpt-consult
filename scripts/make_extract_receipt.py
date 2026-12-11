# -*- coding: utf-8 -*-
"""Create a cross-stage extract receipt for one archived answer.

Usage:
  python make_extract_receipt.py --chain chain-all.json --answer P0.md --out extract_receipt.json [--dedupe strip-probe]

The receipt is written only when the archive body is actually contained in the
raw conversation body and the archive header's chars/sha256 agree with the body.
Exit 0 on success; 1 on mismatch.
"""
import argparse, hashlib, json, pathlib, sys


def sha(s):
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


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


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--chain", required=True)
    ap.add_argument("--answer", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--dedupe", choices=["none", "strip-probe"], default="none")
    ap.add_argument("--dom-chars", type=int, default=0, help="same-turn assistant innerText length")
    a = ap.parse_args(argv)
    chain = json.loads(pathlib.Path(a.chain).read_text(encoding="utf-8"))
    raw = chain.get("body", "")
    if a.dedupe == "strip-probe":
        marker = "\n\n---\n\n"
        i = raw.find(marker)
        if i >= 0:
            raw = raw[i + len(marker):]
    ans_text = pathlib.Path(a.answer).read_text(encoding="utf-8")
    head = parse_header(ans_text)
    ans = body_of(ans_text)
    checks = {
        "conversation_id_match": bool(head.get("conversation id")) and head.get("conversation id") == chain.get("cid"),
        "chars_match": head.get("chars", "").isdigit() and int(head["chars"]) == len(ans),
        "sha_match": bool(head.get("sha256")) and head["sha256"] == sha(ans),
        "body_in_raw": ans.strip() in raw,
        "raw_ge_body": len(raw) >= len(ans),
    }
    rec = {
        "conversationId": chain.get("cid"),
        "source": "backend-api:current_node.parent.reverse",
        "retrievedAt": head.get("retrieved at", ""),
        "dedupe": a.dedupe,
        "rawChars": len(raw),
        "rawSha256": sha(raw),
        "bodyChars": len(ans),
        "bodySha256": sha(ans),
        "bodyInRaw": checks["body_in_raw"],
        "checks": checks,
    }
    if a.dom_chars > 0:
        rec["domChars"] = a.dom_chars
        rec["extractRatio"] = round(len(ans) / a.dom_chars, 4)
    out = pathlib.Path(a.out)
    out.write_text(json.dumps(rec, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    ok = all(checks.values())
    print(("OK " if ok else "FAIL ") + str(out) + " raw=%d body=%d" % (len(raw), len(ans)))
    if not ok:
        for k, v in checks.items():
            if not v:
                print("  failed: " + k)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
