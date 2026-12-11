# -*- coding: utf-8 -*-
"""Batch ledger checks (skill-local, five-axis aware).

Usage: python check_batches.py <consult-root> [--json]
Exit: 0 pass (single group or all groups consistent); 1 fail; 2 bad root.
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


def model_map(group):
    ms = group.get("models") or {}
    if not ms and group.get("model"):
        ms = {group.get("modelSlug", "default"): {"label": group.get("model")}}
    return ms


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("root", nargs="?", default="consult")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--strict-unregistered", action="store_true",
                    help="treat answer-bearing directories without batch.json as FAIL")
    a = ap.parse_args(argv)
    root = pathlib.Path(a.root)
    if not root.exists():
        print("ERROR: root not found: " + str(root), file=sys.stderr)
        return 2
    fails, rows, warns = [], [], []
    for bj in sorted(root.glob("*/*/batch.json")):
        try:
            b = json.loads(bj.read_text(encoding="utf-8"))
        except Exception as ex:
            fails.append(str(bj) + " invalid: " + str(ex))
            continue
        if b.get("mirrorOf"):
            continue
        bid = b.get("batchId") or bj.parent.name
        if b.get("legacyLayout"):
            warns.append(bid + ": legacyLayout=true, batch checks skipped")
            continue
        groups = b.get("groups") or {}
        names = sorted(groups)
        rows.append({"batchId": bid, "groups": names, "topicKey": b.get("topicKey")})
        if not groups:
            fails.append(bid + ": groups empty")
            continue
        if not b.get("topicKey"):
            fails.append(bid + ": topicKey missing")
        models = {g: model_map(groups[g]) for g in names}
        parts = {g: set((groups[g].get("parts") or {}).keys()) for g in names}
        for g in names:
            if not models[g]:
                fails.append(bid + "/" + g + ": no models registered")
            if not parts[g]:
                fails.append(bid + "/" + g + ": no parts registered")
            for part, per_model in (groups[g].get("parts") or {}).items():
                for slug in per_model:
                    if slug not in models[g]:
                        fails.append(bid + "/" + g + "/" + part + ": unregistered model " + slug)
        if len(names) > 1:
            base = names[0]
            for g in names[1:]:
                if groups[g].get("topicKey", b.get("topicKey")) != b.get("topicKey"):
                    fails.append(bid + "/" + g + ": topicKey mismatch")
                if parts[g] != parts[base]:
                    missing = sorted(parts[base] - parts[g])
                    extra = sorted(parts[g] - parts[base])
                    fails.append(bid + "/" + g + ": parts mismatch missing=" + ",".join(missing) + " extra=" + ",".join(extra))
                for part, pkg in (groups[g].get("packages") or {}).items():
                    ref = (groups[base].get("packages") or {}).get(part, {})
                    if ref and pkg.get("sha256") != ref.get("sha256"):
                        fails.append(bid + "/" + g + "/" + part + ": package sha mismatch")
    # Unregistered batches: a directory that already holds answers/receipts but has no
    # batch.json used to be skipped by the */*/batch.json glob, so "RESULT: OK" could
    # mean "nothing was scanned". Report them instead of letting the OK lie.
    unregistered = []
    for d in sorted(root.glob("*/*/")):
        if (d / "batch.json").exists():
            continue
        has_content = ((d / "answer").is_dir() or (d / "extract_receipt.json").exists()
                       or any(p.is_dir() for p in d.glob("*/answer")))
        if has_content:
            unregistered.append(str(d))
    for u in unregistered:
        msg = u + ": answers present but batch.json missing (G3 unreachable; create batch.json + BATCH.md)"
        (fails if a.strict_unregistered else warns).append(msg)
    out = {"ok": not fails, "rows": rows, "fails": fails, "warns": warns,
           "unregistered": unregistered, "scanned": len(rows)}
    if a.json:
        print(json.dumps(out, ensure_ascii=False, indent=2))
    else:
        for r in rows:
            print(r["batchId"] + ": groups=" + ",".join(r["groups"]) + " topicKey=" + str(r["topicKey"]))
        for x in warns:
            print("WARN  " + x)
        for x in fails:
            print("FAIL  " + x)
        if unregistered:
            print("UNREGISTERED: %d batch dir(s) skipped by the ledger" % len(unregistered))
        print("RESULT: " + ("OK" if not fails else "FAIL") + "  (scanned %d batch.json)" % len(rows))
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
