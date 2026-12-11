# -*- coding: utf-8 -*-
"""Fixture tests for receipt / strict / implementation-ready gates.

These are checker-level fixtures, not browser E2E. They prove that a missing
or forged receipt cannot pass --strict, and that implementationReady needs
local evidence.
"""
import hashlib, json, pathlib, shutil, sys, tempfile

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import check_consult as cc

def sha(s):
    return hashlib.sha256(s.encode("utf-8")).hexdigest()

def make_body():
    rows = ["| k | v |", "|---|---|"]
    rows += ["| r%d | %d |" % (i, i * 7) for i in range(220)]
    rows += ["", "\\(x = 1\\)", ""]
    return "\n".join(rows)

def write_answer(base, body, cid="conv-test", model="test-model", part="P0"):
    text = "\n".join([
        "conversation id: " + cid,
        "retrieved at: 2026-12-06T11:00:00+08:00",
        "chars: %d" % len(body),
        "sha256: " + sha(body),
        "model: " + model,
        "part: " + part,
        "",
        body,
    ])
    base.mkdir(parents=True, exist_ok=True)
    p = base / "answer.md"
    p.write_text(text, encoding="utf-8", newline="\n")
    idx = {"parts": [{"file": "answer.md", "sha256": sha(body), "chars": len(body)}]}
    (base / "index.json").write_text(json.dumps(idx, ensure_ascii=False), encoding="utf-8")
    return p

def write_receipt(base, body, cid="conv-test", **kw):
    rec = {"conversationId": cid, "source": "backend-api", "rawChars": len(body),
           "bodyChars": len(body), "bodySha256": sha(body), "bodyInRaw": True}
    rec.update(kw)
    (base / "extract_receipt.json").write_text(json.dumps(rec, ensure_ascii=False), encoding="utf-8")

def main():
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="gatefix-"))
    try:
        body = make_body()
        ans_dir = tmp / "GPT" / "B1" / "P0" / "test-model" / "answer"
        ans = write_answer(ans_dir, body)
        write_receipt(ans_dir, body)
        fails, warns, info = cc.check_answer(ans, "P0", "test-model", ans.parent, False, False, True)
        assert fails == [], fails
        print("PASS receipt-valid")

        (ans_dir / "extract_receipt.json").unlink()
        fails, _, _ = cc.check_answer(ans, "P0", "test-model", ans.parent, False, False, True)
        assert any("missing" in x for x in fails), fails
        print("PASS receipt-missing-fails")

        write_receipt(ans_dir, body, bodySha256="0" * 64)
        fails, _, _ = cc.check_answer(ans, "P0", "test-model", ans.parent, False, False, True)
        assert any("sha256" in x for x in fails), fails
        print("PASS receipt-sha-fails")

        write_receipt(ans_dir, body, domChars=len(body) * 2)
        fails, _, _ = cc.check_answer(ans, "P0", "test-model", ans.parent, False, False, True)
        assert any("extract_ratio" in x for x in fails), fails
        print("PASS receipt-dom-ratio-fails")

        batch = tmp / "GPT" / "B1"
        b = {"batchId": "B1", "topicKey": "t", "implementationReady": True,
             "groups": {"GPT": {"models": {"test-model": {}},
                                "parts": {"P0": {"test-model": {"file": "P0/test-model/answer/answer.md"}}}}}}
        (batch / "batch.json").write_text(json.dumps(b, ensure_ascii=False), encoding="utf-8")
        (batch / "BATCH.md").write_text("# B1\n", encoding="utf-8")
        fails, _, _ = cc.check_batch(batch, False, tmp, True)
        assert any("implementationReady" in x for x in fails), fails
        print("PASS implementation-ready-needs-evidence")

        b["localEvidenceRefs"] = ["local://recalc-1"]
        (batch / "batch.json").write_text(json.dumps(b, ensure_ascii=False), encoding="utf-8")
        write_receipt(ans_dir, body)
        fails, _, _ = cc.check_batch(batch, False, tmp, True)
        assert fails == [], fails
        print("PASS implementation-ready-with-evidence")
        return 0
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

if __name__ == "__main__":
    sys.exit(main())
