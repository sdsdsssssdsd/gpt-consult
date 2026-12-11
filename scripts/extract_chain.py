#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""extract_chain.py — turn a browser-evaluated conversation payload into the canonical
`chain-all.json` that make_extract_receipt.py / check_extract.py / split_parts.py expect.

Why this exists
---------------
`make_extract_receipt.py` reads `chain["cid"]` and `chain["body"]`.  The raw object you
get back from `fetch('/backend-api/conversation/<id>')` has neither: it has
`conversation_id`, `mapping`, `current_node`.  Handing the raw mapping straight to the
receipt tool yields `rawChars=0` and five bogus FAILs (BODY_NOT_IN_RAW, RAW_SHORTER_THAN_BODY,
RECEIPT_*).  That failure mode is a contract mismatch, not a failed extraction — this
script closes the gap.

Input forms accepted
--------------------
A) raw mapping  ({"conversation_id"|"cid", "mapping": {...}, "current_node": "..."})
   -> walked from current_node up the parent chain, then reversed (the only correct order;
      sorting by create_time produces wrong order on branched conversations)
B) already-walked ({"cid": ..., "turns": [{"text": "..."}, ...]})
C) flat ({"cid": ..., "body": "..."})            -> passed through, turns rebuilt
D) a list of {"role","text"} objects             -> passed through

Usage
-----
  python extract_chain.py <eval.json> --out <batch>/<part>/<slug>/chain-all.json \
      [--cid CID] [--model SLUG] [--title T] [--dom-chars N] [--pretty]

Exit 0 written; 1 input unusable; 2 bad args.
"""
import argparse
import datetime
import hashlib
import io
import json
import pathlib
import sys

SEP = "\n\n---\n\n"


def load(path):
    with io.open(path, encoding="utf-8", errors="replace") as fh:
        return json.load(fh)


def walk_mapping(obj):
    """Return assistant/other turns in display order from a raw mapping payload."""
    mapping = obj.get("mapping") or {}
    node_id = obj.get("current_node") or obj.get("currentNode")
    if not mapping or not node_id:
        return None
    chain, seen = [], set()
    n = node_id
    while n and n in mapping and n not in seen:
        seen.add(n)
        chain.append(mapping[n])
        n = mapping[n].get("parent")
    chain.reverse()
    turns = []
    for i, item in enumerate(chain):
        msg = item.get("message") or {}
        author = (msg.get("author") or {}).get("role") or item.get("role")
        parts = ((msg.get("content") or {}).get("parts")) or []
        text = "".join(p for p in parts if isinstance(p, str))
        if not text.strip():
            continue
        turns.append({"order": i, "node": item.get("id"), "role": author,
                      "create_time": msg.get("create_time"), "text": text})
    return turns


def normalise(obj):
    """-> (cid, title, model, turns) or (None, ...) when no text can be found."""
    if isinstance(obj, list):
        turns = [{"order": i, "role": t.get("role"), "text": t.get("text") or ""}
                 for i, t in enumerate(obj) if (t.get("text") or "").strip()]
        return None, None, None, turns

    cid = obj.get("cid") or obj.get("conversation_id") or obj.get("conversationId")
    title = obj.get("title")
    model = obj.get("model") or obj.get("default_model_slug")

    turns = walk_mapping(obj)
    if turns is None:
        raw_turns = obj.get("turns") or obj.get("chain")
        if isinstance(raw_turns, list) and raw_turns:
            turns = [{"order": t.get("order", i), "role": t.get("role", "assistant"),
                      "text": t.get("text") or ""} for i, t in enumerate(raw_turns)
                     if (t.get("text") or "").strip()]
        elif isinstance(obj.get("body"), str) and obj["body"].strip():
            segs = obj["body"].split(SEP)
            turns = [{"order": i, "role": "assistant", "text": s} for i, s in enumerate(segs) if s.strip()]
        else:
            turns = []
    return cid, title, model, turns


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("src")
    ap.add_argument("--out", required=True)
    ap.add_argument("--cid")
    ap.add_argument("--model")
    ap.add_argument("--title")
    ap.add_argument("--dom-chars", type=int, default=0,
                    help="same-turn assistant innerText length (proves api > dom)")
    ap.add_argument("--pretty", action="store_true")
    a = ap.parse_args(argv)

    try:
        obj = load(a.src)
    except Exception as exc:                                    # noqa: BLE001
        print("ERROR cannot read %s: %s" % (a.src, exc), file=sys.stderr)
        return 1

    cid, title, model, turns = normalise(obj)
    cid = a.cid or cid or "unknown"
    model = a.model or model or "unknown"
    title = a.title or title or ""

    assistants = [t for t in turns if (t.get("role") in (None, "assistant"))]
    if not assistants:
        print("ERROR no assistant text found in %s" % a.src, file=sys.stderr)
        return 1

    body = SEP.join(t["text"] for t in assistants)
    doc = {
        "cid": cid,
        "title": title,
        "model": model,
        "source": "backend-api:current_node.parent.reverse" if (obj.get("mapping") if isinstance(obj, dict) else None)
                  else "browser-evaluate:prewalked",
        "retrievedAt": datetime.datetime.now().astimezone().strftime("%Y-%m-%dT%H:%M:%S%z"),
        "domChars": a.dom_chars or None,
        "turns": [{"order": t.get("order", i), "role": t.get("role") or "assistant",
                   "chars": len(t["text"]),
                   "sha256": hashlib.sha256(t["text"].encode("utf-8")).hexdigest()}
                  for i, t in enumerate(assistants)],
        "body": body,
    }
    if isinstance(obj, dict) and obj.get("domChars") and not doc["domChars"]:
        doc["domChars"] = obj["domChars"]

    out = pathlib.Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    text = (json.dumps(doc, ensure_ascii=False, indent=2) if a.pretty
            else json.dumps(doc, ensure_ascii=False)) + "\n"
    out.write_text(text, encoding="utf-8", newline="\n")

    print("OK %s  cid=%s  turns=%d  body=%d chars  raw=%d chars"
          % (out, cid, len(assistants), len(body), len(body)))
    print("   last turn: %d chars  sha256=%s"
          % (len(assistants[-1]["text"]), doc["turns"][-1]["sha256"]))
    if doc["domChars"]:
        print("   domChars=%d  ratio=%.2fx" % (doc["domChars"], len(assistants[-1]["text"]) / doc["domChars"]))
    else:
        print("   domChars not set — pass --dom-chars <innerText length> so check_extract can"
              " prove api > dom (H09 gate 3); without it that gate is skipped.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
