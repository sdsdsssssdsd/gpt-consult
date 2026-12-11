#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""extract_all.py — one command, G2 in one shot: payload -> chain-all.json -> answer -> receipt -> check.

This is the "standard pipeline" wrapper.  Before it existed, G2 took four hand-written
steps and two of them were easy to get wrong:

  1. browse: fetch('/backend-api/conversation/<id>') and write the payload to a file
  2. chain : raw mapping is NOT chain-all.json — walk current_node.parent, then reverse,
             and store it as {"cid","body",…}          (extract_chain.py)
  3. answer: six-key header + VERBATIM body (wrapper kept, else BODY_IN_RAW fails)
                                                       (make_answer.py)
  4. gates : make_extract_receipt.py then check_extract.py

Usage
-----
  python extract_all.py <payload.json> --batch-dir <consult/GPT/B01_x/P0/gpt-6-2-thinking> \
      [--part P0] [--index -1] [--model SLUG] [--cid CID] [--title T] \
      [--dom-chars N] [--allow-empty-table] [--readable <path.md>] [--json]

Exit: 0 all gates PASS; 1 a gate failed; 2 bad args / missing file.
"""
import argparse
import json
import pathlib
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent


def run(step, args):
    print("\n[%s] %s" % (step, " ".join(str(a) for a in args[1:2]) or args[0]))
    r = subprocess.run([sys.executable, "-X", "utf8"] + [str(a) for a in args],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    out = (r.stdout or "").strip()
    err = (r.stderr or "").strip()
    if out:
        print(out)
    if err:
        print(err, file=sys.stderr)
    return r.returncode, out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("payload")
    ap.add_argument("--batch-dir", required=True, help="…/<组>/<批次>/<部分>/<模型slug>")
    ap.add_argument("--part", default="P0")
    ap.add_argument("--index", type=int, default=-1)
    ap.add_argument("--model")
    ap.add_argument("--cid")
    ap.add_argument("--title")
    ap.add_argument("--dom-chars", type=int, default=0)
    ap.add_argument("--allow-empty-table", action="store_true")
    ap.add_argument("--readable")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)

    src = pathlib.Path(a.payload)
    if not src.exists():
        print("ERROR payload not found: %s" % src, file=sys.stderr)
        return 2
    d = pathlib.Path(a.batch_dir)
    d.mkdir(parents=True, exist_ok=True)
    chain = d / "answer" / "chain-all.json"
    answer = d / "answer" / ("%s.md" % a.part)
    receipt = answer.parent / "extract_receipt.json"

    # 1) canonical chain
    args = [HERE / "extract_chain.py", src, "--out", chain]
    for flag, val in (("--model", a.model), ("--cid", a.cid), ("--title", a.title)):
        if val:
            args += [flag, val]
    if a.dom_chars:
        args += ["--dom-chars", str(a.dom_chars)]
    rc, out = run("1/4 chain", args)
    if rc != 0:
        print("STOP: chain step failed", file=sys.stderr)
        return rc
    if not a.dom_chars:
        for line in out.splitlines():
            if "domChars=" in line:
                print("   hint: pass --dom-chars %s next time" % line.split("domChars=")[1].split()[0])

    # 2) answer (verbatim body + six-key header; optional readable copy)
    args = [HERE / "make_answer.py", chain, "--out", answer, "--part", a.part,
            "--index", str(a.index)]
    if a.readable:
        args += ["--readable", a.readable]
    rc, _ = run("2/4 answer", args)
    if rc != 0:
        print("STOP: answer step failed (wrong --index?)", file=sys.stderr)
        return rc

    # 3) receipt
    args = [HERE / "make_extract_receipt.py", "--chain", chain, "--answer", answer,
            "--out", receipt]
    if a.dom_chars:
        args += ["--dom-chars", str(a.dom_chars)]
    rc, out = run("3/4 receipt", args)
    if rc != 0:
        print("STOP: receipt step failed — body is not in raw; see make_extract_receipt.py output",
              file=sys.stderr)
        return rc

    # 4) strict gate
    args = [HERE / "check_extract.py", "--answer", answer, "--chain", chain,
            "--receipt", receipt, "--json"]
    if a.dom_chars:
        args += ["--dom-chars", str(a.dom_chars)]
    if a.allow_empty_table:
        args += ["--allow-empty-table"]
    rc, out = run("4/4 check_extract", args)
    report = {}
    if out:
        try:
            report = json.loads(out)
        except Exception:                                       # noqa: BLE001
            report = {"raw": out}
    state = report.get("nextState") or report.get("status") or "?"
    fails = [c["rule"] for c in report.get("checks", []) if c.get("status") == "FAIL"]

    if a.json:
        print(json.dumps({"batchDir": str(d), "answer": str(answer), "receipt": str(receipt),
                          "chain": str(chain), "state": state, "fails": fails},
                         ensure_ascii=False, indent=2))

    if rc != 0:
        print("\nRESULT: FAIL  state=%s  fails=%s" % (state, ", ".join(fails) or "?"), file=sys.stderr)
        if "GFM_TABLE" in fails:
            print("   if the source answer genuinely has no markdown table, re-run with"
                  " --allow-empty-table (and record the reason in batch.json).", file=sys.stderr)
        return 1

    print("\nRESULT: PASS  state=%s" % state)
    print("   next: G3 needs batch.json + BATCH.md + index.json in %s, then" % d.parent.parent)
    print("         python check_consult.py consult --batch <batchId> --strict")
    return 0


if __name__ == "__main__":
    sys.exit(main())
