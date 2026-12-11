#!/usr/bin/env python3
"""save-answer.py — unwrap a `bsk --json evaluate` result and write the answer as markdown.

    python save-answer.py <bsk-json-file> <out.md> <header>

Exit 0 and print the character count when an answer was written; exit 3 when the
payload still carries no assistant text (caller should retry after a short sleep).
"""
import io
import json
import sys


def main() -> int:
    if len(sys.argv) < 4:
        print("usage: save-answer.py <bsk-json-file> <out.md> <header>", file=sys.stderr)
        return 2
    src, out, header = sys.argv[1], sys.argv[2], sys.argv[3]

    with io.open(src, encoding="utf-8", errors="replace") as fh:
        raw = fh.read()
    try:
        outer = json.loads(raw)
    except json.JSONDecodeError:
        print("bsk output was not JSON", file=sys.stderr)
        return 4
    if not isinstance(outer, dict):
        print("bsk output was not a JSON object", file=sys.stderr)
        return 4

    if "ok" in outer:
        # bsk --json envelope: {"ok": true, "value": "<payload as JSON string>"}
        if not outer.get("ok"):
            print("evaluate failed: " + json.dumps(outer.get("error", {}), ensure_ascii=False), file=sys.stderr)
            return 4
        value = outer.get("value")
        if isinstance(value, str):
            try:
                value = json.loads(value)
            except json.JSONDecodeError:
                print("evaluate value was not the expected JSON payload", file=sys.stderr)
                return 4
    else:
        # bare payload (evaluate without --json prints the value itself)
        value = outer
    if not isinstance(value, dict):
        print("unexpected evaluate payload", file=sys.stderr)
        return 4
    if value.get("error"):
        print("extract error: " + str(value["error"]), file=sys.stderr)
        return 4

    text = value.get("text") or ""
    if not text.strip():
        return 3

    with io.open(out, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(header + "\n\n")
        fh.write(text.rstrip() + "\n")
    print(len(text))
    return 0


if __name__ == "__main__":
    sys.exit(main())
