# -*- coding: utf-8 -*-
"""Check one GPT/Gemini consultation batch: metadata, five-axis path, header, body gates.
Usage:
  python check_consult.py <consult-root> --batch <batchId> [--json]
  python check_consult.py <consult-root> --all [--allow-legacy] [--json]
Exit: 0 pass; 1 FAIL; 2 bad arguments/path.
This checks archive compliance, NOT whether the conclusion is true.
"""
import argparse, hashlib, json, pathlib, re, sys

TRIPLE = chr(96) * 3

def sha_bytes(b):
    return hashlib.sha256(b).hexdigest()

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
    t = re.sub(re.escape(TRIPLE) + r".*?" + re.escape(TRIPLE), "", text, flags=re.S)
    # Inline code can legitimately contain literal $ or $; exclude it from math parity.
    return re.sub(r"`[^`\n]*`", "", t)

def formula_ok(text):
    t = strip_code(text)
    inline = len(re.findall(r"(?<!\\)\\\(", t)) == len(re.findall(r"(?<!\\)\\\)", t))
    display = t.count("$$") % 2 == 0
    dollars = t.count("$") - 2 * t.count("$$")
    return inline and display and (dollars % 2 == 0)

def check_receipt(path, head, body, require):
    fails = []
    if not require:
        return fails
    rp = path.parent / "extract_receipt.json"
    if not rp.exists():
        return ["extract_receipt.json missing"]
    try:
        r = json.loads(rp.read_text(encoding="utf-8"))
    except Exception as e:
        return ["extract_receipt.json invalid: " + str(e)]
    if r.get("conversationId") != head.get("conversation id"):
        fails.append("extract_receipt conversationId mismatch")
    if r.get("bodySha256") != sha_bytes(body.encode("utf-8")):
        fails.append("extract_receipt body sha256 mismatch")
    if r.get("bodyChars") is not None and int(r["bodyChars"]) != len(body):
        fails.append("extract_receipt body chars mismatch")
    if r.get("bodyInRaw") is not True:
        fails.append("extract_receipt bodyInRaw is not true")
    if int(r.get("rawChars") or 0) < len(body):
        fails.append("extract_receipt rawChars < body chars")
    if r.get("domChars"):
        try:
            ratio = len(body) / max(int(r["domChars"]), 1)
            if ratio < 0.95:
                fails.append("extract_receipt extract_ratio %.3f < 0.95" % ratio)
        except Exception:
            fails.append("extract_receipt domChars invalid")
    return fails

def check_answer(path, part, slug, batch_dir, allow_legacy, legacy=False, require_receipt=False,
                allow_empty_table=False):
    fails, warns, info = [], [], {}
    if not path.exists():
        return ["missing answer: " + str(path)], warns, info
    b = path.read_bytes()
    info["bytes"] = len(b)
    if len(b) < 2000:
        (warns if legacy else fails).append("too small (<2000 bytes): %d" % len(b))
    text = b.decode("utf-8", "replace")
    head = parse_header(text)
    for key in ("conversation id", "retrieved at", "chars", "sha256", "model", "part"):
        if not head.get(key):
            (warns if legacy else fails).append("header missing: " + key)
    if head.get("model") and head["model"] != slug:
        (warns if legacy else fails).append("header model %r != dir slug %r" % (head["model"], slug))
    if head.get("part"):
        norm = lambda s: re.sub(r"[\s_\-]+", "", s).lower()
        if norm(head["part"]) not in (norm(part), norm(part.replace("-", ""))):
            warns.append("header part %r may not match dir %r" % (head["part"], part))
    body = body_of(text)
    info["body_chars"] = len(body)
    fails.extend(check_receipt(path, head, body, require_receipt))
    if head.get("chars"):
        try:
            if int(head["chars"]) != len(body):
                (warns if legacy else fails).append("chars header %s != body %d" % (head["chars"], len(body)))
        except ValueError:
            (warns if legacy else fails).append("chars header not int: " + head["chars"])
    if head.get("sha256"):
        if head["sha256"] != sha_bytes(body.encode("utf-8")):
            (warns if legacy else fails).append("body sha256 mismatch")
    pipe = sum(1 for ln in body.splitlines() if re.match(r"^\s*\|", ln))
    info["gfm_pipe_rows"] = pipe
    if pipe <= 0:
        _msg = "GFM pipe rows = 0 (table lost)"
        if legacy:
            warns.append(_msg)
        elif allow_empty_table:
            warns.append(_msg + " — allowed by --allow-empty-table; record emptyTableReason in batch.json")
        else:
            fails.append(_msg)
    if not formula_ok(body):
        (warns if legacy else fails).append("formula delimiters unbalanced")
    idx = path.parent / "index.json"
    if not idx.exists():
        (warns if allow_legacy else fails).append("index.json missing")
    else:
        try:
            j = json.loads(idx.read_text(encoding="utf-8"))
            parts = j.get("parts") if isinstance(j, dict) else None
            if isinstance(parts, list) and parts:
                hit = [x for x in parts if isinstance(x, dict) and x.get("file") == path.name]
                if not hit:
                    (warns if legacy else fails).append("index.json has no entry for " + path.name)
                for x in hit:
                    if x.get("sha256") and x["sha256"] != sha_bytes(body.encode("utf-8")):
                        (warns if legacy else fails).append("index.json sha256 mismatch")
                    if x.get("chars") is not None and int(x["chars"]) != len(body):
                        (warns if legacy else fails).append("index.json chars mismatch")
        except Exception as e:
            fails.append("index.json invalid: " + str(e))
    return fails, warns, info

def check_batch(batch_dir, allow_legacy, root, require_receipt=False, allow_empty_table=False):
    fails, warns, answers = [], [], []
    bj = batch_dir / "batch.json"
    if not bj.exists():
        return ["missing batch.json"], warns, answers
    try:
        b = json.loads(bj.read_text(encoding="utf-8"))
    except Exception as e:
        return ["batch.json invalid: " + str(e)], warns, answers
    for key in ("batchId", "topicKey"):
        if not b.get(key):
            fails.append("batch.json missing " + key)
    if not (batch_dir / "BATCH.md").exists():
        (warns if allow_legacy else fails).append("BATCH.md missing")
    legacy = bool(b.get("legacyLayout")) and allow_legacy
    if legacy:
        warns.append("legacyLayout=true: content checks downgraded to WARN")
    if b.get("implementationReady") is True and not (b.get("localEvidenceRefs") or []):
        fails.append("implementationReady=true without localEvidenceRefs")
    groups = b.get("groups") or {}
    if not groups:
        fails.append("batch.json groups empty")
    for g, gv in groups.items():
        models = gv.get("models") or ({gv.get("modelSlug", "default"): {}} if gv.get("model") else {})
        parts = gv.get("parts") or {}
        if not models:
            fails.append("%s: no models registered" % g)
        gdir = root / g / batch_dir.name
        base = gdir if gdir.exists() else batch_dir
        for part, per_model in parts.items():
            for slug, v in per_model.items():
                if slug not in models:
                    fails.append("%s/%s: unregistered model %s" % (g, part, slug))
                f = v.get("file")
                if not f:
                    fails.append("%s/%s/%s: no file" % (g, part, slug))
                    continue
                p = (base / f).resolve()
                af, aw, info = check_answer(p, part, slug, batch_dir, allow_legacy, legacy, require_receipt,
                                            allow_empty_table)
                answers.append({"group": g, "part": part, "model": slug, "file": str(p),
                                "fails": af, "warns": aw, "info": info})
                fails.extend("%s/%s/%s: %s" % (g, part, slug, x) for x in af)
                warns.extend("%s/%s/%s: %s" % (g, part, slug, x) for x in aw)
    return fails, warns, answers

def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("root", nargs="?", default="consult")
    ap.add_argument("--batch", default=None)
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--allow-legacy", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--strict", action="store_true", help="forbid legacy downgrade and require extract_receipt.json")
    ap.add_argument("--allow-empty-table", action="store_true",
                    help="source answer genuinely has no markdown table: downgrade the GFM gate to WARN")
    a = ap.parse_args(argv)
    if a.strict and a.allow_legacy:
        print("ERROR: --strict and --allow-legacy are exclusive", file=sys.stderr)
        return 2
    allow_legacy = a.allow_legacy and not a.strict
    require_receipt = bool(a.strict)
    root = pathlib.Path(a.root)
    if not root.exists():
        print("ERROR: root not found: " + str(root), file=sys.stderr)
        return 2
    if a.batch and a.all:
        print("ERROR: --batch and --all are exclusive", file=sys.stderr)
        return 2
    dirs = []
    for bj in sorted(root.glob("*/*/batch.json")):
        try:
            if json.loads(bj.read_text(encoding="utf-8")).get("mirrorOf"):
                continue
        except Exception:
            pass
        dirs.append(bj)
    if a.batch:
        dirs = [p for p in dirs if p.parent.name == a.batch or (json.loads(p.read_text(encoding="utf-8")).get("batchId") == a.batch)]
    if not dirs:
        print("ERROR: no batch matched", file=sys.stderr)
        return 2
    all_fails, all_warns, all_answers = [], [], []
    for bj in dirs:
        f, w, ans = check_batch(bj.parent, allow_legacy, root, require_receipt, a.allow_empty_table)
        all_fails.extend("%s: %s" % (bj.parent.name, x) for x in f)
        all_warns.extend("%s: %s" % (bj.parent.name, x) for x in w)
        all_answers.extend(ans)
    out = {"batches": [p.parent.name for p in dirs], "answers": all_answers,
           "fails": all_fails, "warns": all_warns, "ok": not all_fails}
    if a.json:
        print(json.dumps(out, ensure_ascii=False, indent=2))
    else:
        print("BATCHES: " + ", ".join(out["batches"]))
        for x in all_answers:
            print("  %-8s %-24s %-20s %6d bytes  pipe=%3d  chars=%7d  %s" % (
                x["group"], x["part"][:24], x["model"][:20], x["info"].get("bytes", 0),
                x["info"].get("gfm_pipe_rows", 0), x["info"].get("body_chars", 0),
                "FAIL" if x["fails"] else "OK"))
        for x in all_warns:
            print("WARN  " + x)
        for x in all_fails:
            print("FAIL  " + x)
        print("RESULT: " + ("OK" if out["ok"] else "FAIL"))
    return 0 if out["ok"] else 1

if __name__ == "__main__":
    sys.exit(main())
