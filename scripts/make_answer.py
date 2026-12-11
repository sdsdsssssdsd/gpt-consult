#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""make_answer.py — write a G2-grade answer file (six-key header + verbatim body)
from a canonical `chain-all.json`.

Why this exists
---------------
`check_extract.py` demands, in this order:
  * the header carries `conversation id`, `retrieved at`, `model`, `part`, `chars`, `sha256`
  * `chars == len(body)` and `sha256 == sha256(body)`
  * `BODY_IN_RAW`: `body.strip() in chain["body"]`  <-- a *contiguous substring* of the raw text

The third rule is the one people trip over.  The assistant text is usually wrapped as
`<WritingBlock id="…" variant="document"># Title …</WritingBlock>`.  If you strip the
wrapper to make a nice markdown file (which you should, for the human deliverable),
the stripped text is no longer a substring of the raw body and the gate fails.  So the
answer file must keep the original characters, and the cleaned-up version must live in a
different file that is clearly marked as readable-only.

Usage
-----
  python make_answer.py <chain-all.json> --out <batch>/<part>/<slug>/answer/P0.md \
      [--part P0] [--index -1] [--readable <path.md>] [--label "note"]

Exit 0 written; 1 body not contained in raw (wrong --index); 2 bad args.
"""
import argparse
import hashlib
import json
import pathlib
import re
import sys

SEP = "\n\n---\n\n"
HEAD_KEYS = ("conversation id", "retrieved at", "model", "part", "chars", "sha256")


def sha(s):
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def strip_wrapper(text):
    """Remove the site's <WritingBlock …> wrapper while keeping inner markdown."""
    t = re.sub(r"<WritingBlock\b[^>]*>", "", text)
    t = t.replace("</WritingBlock>", "")
    return t.lstrip("\n")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("chain")
    ap.add_argument("--out", required=True)
    ap.add_argument("--part", default="P0")
    ap.add_argument("--index", type=int, default=-1,
                    help="which assistant turn (0-based, -1 = last)")
    ap.add_argument("--readable", help="also write a wrapper-stripped file for humans")
    ap.add_argument("--label", default="", help="extra note appended to the header comment")
    a = ap.parse_args(argv)

    chain = json.loads(pathlib.Path(a.chain).read_text(encoding="utf-8"))
    raw = chain.get("body") or ""
    segs = [s for s in raw.split(SEP) if s.strip()]
    if not segs:
        print("ERROR chain-all.json has no body", file=sys.stderr)
        return 1
    try:
        body = segs[a.index]
    except IndexError:
        print("ERROR --index %d out of range (turns=%d)" % (a.index, len(segs)), file=sys.stderr)
        return 1

    if body.strip() not in raw:
        print("ERROR selected turn is not a contiguous substring of chain body;"
              " pick another --index", file=sys.stderr)
        return 1

    head = (
        "conversation id : %s\n"
        "retrieved at : %s\n"
        "model : %s\n"
        "part : %s\n"
        "chars : %d\n"
        "sha256 : %s\n"
    ) % (chain.get("cid", "unknown"), chain.get("retrievedAt", ""),
         chain.get("model", "unknown"), a.part, len(body), sha(body))

    out = pathlib.Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(head + "\n" + body, encoding="utf-8", newline="\n")

    print("OK %s  part=%s  chars=%d  sha256=%s" % (out, a.part, len(body), sha(body)[:16]))
    if body.count("\n\n") == len(body.split("\n\n")) - 1:
        pass
    if a.readable:
        clean = strip_wrapper(body)
        rp = pathlib.Path(a.readable)
        rp.parent.mkdir(parents=True, exist_ok=True)
        banner = (
            "<!--\n"
            "readable-only : true\n"
            "conversation id : %s\n"
            "retrieved at : %s\n"
            "model : %s\n"
            "source chars : %d\n"
            "source sha256 : %s\n"
            "note : WritingBlock wrapper stripped for human reading. This file is NOT the\n"
            "       G2 answer artefact — the verbatim one is %s (body must stay a substring\n"
            "       of chain-all.json body, so it keeps the original wrapper).\n"
            "%s"
            "-->\n\n"
        ) % (chain.get("cid", "unknown"), chain.get("retrievedAt", ""), chain.get("model", "unknown"),
             len(body), sha(body), out.name,
             ("note2 : %s\n" % a.label) if a.label else "")
        rp.write_text(banner + clean, encoding="utf-8", newline="\n")
        print("OK readable copy %s  chars=%d (wrapper stripped: %d -> %d)"
              % (rp, len(clean), len(body), len(clean)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
