# -*- coding: utf-8 -*-
"""Check that every selected batch.json part path uses the five-axis layout:
consult/<group>/<batch>/<part>/<model>/answer/...
Usage: python check_structure.py <consult-root> [--batch <batchId>] [--allow-legacy]
Exit 0 = pass; 1 = FAIL; 2 = bad path.
"""
import argparse, json, pathlib, re, sys

def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("root", nargs="?", default="consult")
    ap.add_argument("--batch", default=None)
    ap.add_argument("--allow-legacy", action="store_true")
    a = ap.parse_args(argv)
    root = pathlib.Path(a.root)
    if not root.exists():
        print("ERROR: root not found: " + str(root), file=sys.stderr)
        return 2
    fails, warns = [], []
    batch_jsons = sorted(root.glob("*/*/batch.json"))
    if a.batch:
        batch_jsons = [p for p in batch_jsons if p.parent.name == a.batch or
                       (json.loads(p.read_text(encoding="utf-8")).get("batchId") == a.batch)]
    if not batch_jsons:
        print("ERROR: no batch matched", file=sys.stderr)
        return 2
    for bj in batch_jsons:
        b = json.loads(bj.read_text(encoding="utf-8"))
        bid = b.get("batchId", str(bj))
        batch_dir = bj.parent
        if b.get("mirrorOf"):
            continue
        if not (batch_dir / "BATCH.md").exists():
            (warns if a.allow_legacy else fails).append(bid + ": missing BATCH.md")
        legacy = bool(b.get("legacyLayout")) and a.allow_legacy
        if legacy:
            warns.append(bid + ": legacyLayout=true, path checks downgraded")
        if b.get("mirrorOf"):
            continue
        for g, gv in (b.get("groups") or {}).items():
            for part, models in (gv.get("parts") or {}).items():
                for model, v in models.items():
                    f = v.get("file", "")
                    comps = pathlib.PurePosixPath(f).parts
                    ok = len(comps) >= 4 and comps[1] == model and comps[2] == "answer"
                    if ok:
                        ok = comps[0] == part
                    if not ok:
                        (warns if legacy else fails).append("%s/%s/%s/%s: %s" % (bid, g, part, model, f))
    # Only when scanning everything do we judge legacy group-level directories.
    if not a.batch:
        for g in ("GPT", "Gemini"):
            d = root / g
            if not d.exists():
                continue
            for x in sorted(p for p in d.iterdir() if p.is_dir()):
                if not re.match(r"\d{4}-\d{2}-\d{2}_B\d{2}", x.name):
                    (warns if a.allow_legacy else fails).append("%s: group-level dir not a batch: %s" % (g, x.name))
    for w in warns:
        print("WARN: " + w)
    if fails:
        print("FAIL:")
        for f in fails:
            print("  " + f)
        return 1
    print("OK: every selected batch uses <part>/<model>/answer/ and has BATCH.md")
    return 0

if __name__ == "__main__":
    sys.exit(main())
