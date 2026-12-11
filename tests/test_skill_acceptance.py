# -*- coding: utf-8 -*-
"""L1/L2 acceptance tests for the gpt-consult skill gates.

Run from the skill root:
  python -m unittest discover -s tests -p "test_*.py" -v
"""
import hashlib
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
import zipfile

SKILL = pathlib.Path(__file__).resolve().parent.parent
SCRIPTS = SKILL / "scripts"
PY = sys.executable
ENV = dict(os.environ, PYTHONIOENCODING="utf-8")


def sha(s):
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def run(script, args):
    p = subprocess.run([PY, str(SCRIPTS / script)] + [str(x) for x in args],
                       capture_output=True, text=True, encoding="utf-8", errors="replace",
                       env=ENV, timeout=120)
    data = None
    try:
        data = json.loads(p.stdout)
    except Exception:
        pass
    return p.returncode, data, p.stdout, p.stderr


def write_json(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def make_body(rows=220, table=True, formula=True):
    out = []
    if table:
        out += ["| k | v |", "|---|---|"]
        out += ["| r%d | %d |" % (i, i * 7) for i in range(rows)]
    else:
        out += ["plain text " + ("x" * 80)] * (rows // 4)
    if formula:
        out += ["", r"\(x = 1\)", ""]
    out += ["", "![diag](assets/diagram_01.png)", ""]
    return "\n".join(out)


def make_answer(path, body, cid="conv-1", part="P0", model="gpt-6.2-thinking"):
    path.parent.mkdir(parents=True, exist_ok=True)
    text = "\n".join([
        "conversation id: " + cid,
        "retrieved at: 2026-12-06T12:00:00+08:00",
        "chars: %d" % len(body),
        "sha256: " + sha(body),
        "model: " + model,
        "part: " + part,
        "",
        body,
    ])
    path.write_text(text, encoding="utf-8", newline="\n")
    write_json(path.parent / "index.json", {"parts": [{"file": path.name, "sha256": sha(body), "chars": len(body), "modelSlug": model}]})
    write_json(path.parent / "extract_receipt.json", {
        "conversationId": cid, "source": "backend-api", "retrievedAt": "2026-12-06T12:00:00+08:00",
        "rawChars": len(body) + 1, "bodyChars": len(body), "bodySha256": sha(body),
        "bodyInRaw": True, "domChars": max(0, len(body) - 1)
    })
    write_json(path.parent / "chain-all.json", {"cid": cid, "body": body})
    return path


def make_fixture(tmp):
    root = pathlib.Path(tmp) / "consult"
    batch_dir = root / "GPT" / "B1"
    ans_dir = batch_dir / "P0" / "gpt-6.2-thinking" / "answer"
    body = make_body()
    ans = make_answer(ans_dir / "P0.md", body)
    batch = {"batchId": "B1", "topicKey": "a" * 64, "startedAt": "2026-12-06T12:00:00+08:00",
             "groups": {"GPT": {"models": {"gpt-6.2-thinking": {"label": "GPT"}},
                                 "parts": {"P0": {"gpt-6.2-thinking": {"file": "P0/gpt-6.2-thinking/answer/P0.md"}}},
                                 "packages": {}}}}
    write_json(batch_dir / "batch.json", batch)
    (batch_dir / "BATCH.md").write_text("# B1\n\n- topic: test\n", encoding="utf-8")
    assets = ans_dir / "assets"
    assets.mkdir(parents=True, exist_ok=True)
    (assets / "diagram_01.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10"><rect width="10" height="10"/></svg>', encoding="utf-8")
    (assets / "diagram_01.png").write_bytes(b"\x89PNG\r\n\x1a\n" + b"0" * 32)
    (assets / "README.md").write_text("# figures\n\ndiagram_01\n", encoding="utf-8")
    write_json(batch_dir / "LOCAL_VALIDATION.json", {
        "batchId": "B1", "status": "ACCEPTED", "localEvidenceRefs": ["local://test-1"],
        "checks": [{"claim": "1+1", "command": "python -c \"print(2)\"", "exitCode": 0, "output": "2"}]
    })
    # G0 task + card
    task_dir = root / "_tasks" / "T1"
    task_dir.mkdir(parents=True, exist_ok=True)
    skill_hash = hashlib.sha256((SKILL / "SKILL.md").read_bytes()).hexdigest()
    write_json(task_dir / "task.json", {"taskId": "T1", "taskType": "local", "deliveryTarget": "local",
                                        "consultMode": "local", "ruleVersion": "test", "skillHash": skill_hash,
                                        "batchId": "B1", "plannedParts": ["P0"], "localEvidenceRefs": [],
                                        "roundRefs": [], "archivePlanRef": None, "gateReportRefs": []})
    (task_dir / "G0.md").write_text("问题：本地能否算 1+1\n已排除：已跑 python -c print(2)\n已测量：输出 2\n为什么仓库答不了：仓库无运行环境\n", encoding="utf-8")
    # G1 package / prompt / evidence
    pkg = pathlib.Path(tmp) / "pkg.zip"
    with zipfile.ZipFile(pkg, "w") as z:
        z.writestr("QUESTION.md", "# q\n")
        z.writestr("DELTA.md", "# delta\n")
        z.writestr("raw/evidence.txt", "raw\n")
        z.writestr("src/run.py", "print(1)\n")
        z.writestr("contract/ACCEPTANCE.md", "# contract\n")
    prompt = pathlib.Path(tmp) / "prompt.md"
    prompt.write_text("本轮问题。全部材料以附件为准。\n## A. 锚点\n## B. 原文\n## C. 进度\n## D. 本轮问题\n篇幅不限。\n", encoding="utf-8")
    pkg_bytes = pkg.stat().st_size
    send = {"roundId": "r1", "attemptId": "a1", "phase": "pre", "channel": "gpt",
            "package": {"path": str(pkg), "bytes": pkg_bytes, "sha256": hashlib.sha256(pkg.read_bytes()).hexdigest()},
            "chip": {"present": True, "name": pkg.name, "bytes": pkg_bytes},
            "sendButton": {"ariaDisabled": False}, "pill": {"text": "6.2 极高"},
            "prompt": {"path": str(prompt), "sha256": hashlib.sha256(prompt.read_bytes()).hexdigest()}}
    write_json(pathlib.Path(tmp) / "send.json", send)
    send_post = dict(send)
    send_post["phase"] = "post"
    send_post["sent"] = {"at": "2026-12-06T12:01:00+08:00", "evidenceRef": "msg-1"}
    write_json(pathlib.Path(tmp) / "send-post.json", send_post)
    now = time.time()
    t0 = time.strftime("%Y-%m-%dT%H:%M:%S+08:00", time.localtime(now - 120))
    t1 = time.strftime("%Y-%m-%dT%H:%M:%S+08:00", time.localtime(now))
    write_json(pathlib.Path(tmp) / "poll.json", {"roundId": "r1", "attemptId": "a1", "samples": [
        {"at": t0, "chars": 1000, "stop": False, "error": None},
        {"at": t1, "chars": 1000, "stop": False, "error": None}
    ]})
    return {"root": root, "batch_dir": batch_dir, "ans_dir": ans_dir, "answer": ans,
            "body": body, "task": task_dir / "task.json", "send": pathlib.Path(tmp) / "send.json",
            "send_post": pathlib.Path(tmp) / "send-post.json", "poll": pathlib.Path(tmp) / "poll.json",
            "pkg": pkg, "prompt": prompt}


class GateTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="gptconsult-")
        self.f = make_fixture(self.tmp)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_templates_and_new_consult(self):
        for name in ("task.json", "G0.md", "QUESTION.md", "DELTA.md", "BATCH.md", "batch.json", "index.json", "extract_receipt.json", "send-evidence.json", "poll.json", "LOCAL_VALIDATION.json"):
            self.assertTrue((SKILL / "templates" / name).exists(), name)
        root = pathlib.Path(self.tmp) / "scaffold"
        code, _, out, err = run("new_consult.py", ["--root", str(root), "--task-id", "T2", "--batch", "B2", "--topic", "x", "--parts", "P0,P1", "--groups", "GPT"])
        self.assertEqual(code, 0, out + err)
        self.assertTrue((root / "_tasks/T2/G0.md").exists())
        self.assertTrue((root / "GPT/B2/batch.json").exists())
        self.assertEqual(json.loads((root / "_tasks/T2/task.json").read_text(encoding="utf-8"))["plannedParts"], ["P0", "P1"])

    def test_dual_scaffold(self):
        root = pathlib.Path(self.tmp) / "dual"
        code, _, out, err = run("new_consult.py", ["--root", str(root), "--task-id", "T3", "--batch", "B3", "--topic", "dual", "--parts", "P0", "--groups", "GPT,Gemini", "--model", "gpt-6.2-thinking", "--gemini-model", "gemini-4-carbon"])
        self.assertEqual(code, 0, out + err)
        b = json.loads((root / "GPT/B3/batch.json").read_text(encoding="utf-8"))
        self.assertEqual(sorted(b["groups"]), ["GPT", "Gemini"])
        self.assertTrue((root / "Gemini/B3/P0/gemini-4-carbon/answer/P0.md").exists())
        code, data, out, err = run("check_batches.py", [str(root), "--json"])
        self.assertEqual(code, 0, out + err)

    def test_send_gemini_zip_blocked(self):
        e = json.loads(self.f["send"].read_text(encoding="utf-8"))
        e["channel"] = "gemini"
        e["pill"] = {"text": "gemini-4-carbon"}
        p = pathlib.Path(self.tmp) / "gem-zip.json"
        write_json(p, e)
        code, data, out, err = run("check_send.py", ["--evidence", str(p), "--json"])
        self.assertEqual(code, 1, out + err)
        self.assertTrue(any(c.get("code") == "ZIP_NOT_ALLOWED" for c in data["checks"]))

    def test_send_gemini_inline_ok(self):
        e = json.loads(self.f["send"].read_text(encoding="utf-8"))
        e["channel"] = "gemini"
        e["pill"] = {"text": "gemini-4-carbon"}
        e.pop("package", None)
        e.pop("chip", None)
        e["gemini"] = {"inlineFacts": ["E1 a", "E2 b", "E3 c", "E4 d", "E5 e", "E6 f", "E7 g", "E8 h", "E9 i"], "probe": {"ok": True}}
        p = pathlib.Path(self.tmp) / "gem-inline.json"
        write_json(p, e)
        code, data, out, err = run("check_send.py", ["--evidence", str(p), "--json"])
        self.assertEqual(code, 0, out + err)

    def test_structure_p1_does_not_accept_p10(self):
        root = pathlib.Path(self.tmp) / "p10"
        bd = root / "GPT" / "B1"
        bd.mkdir(parents=True)
        write_json(bd / "batch.json", {"batchId": "B1", "topicKey": "a" * 64, "groups": {"GPT": {"models": {"m": {}}, "parts": {"P1": {"m": {"file": "P10/m/answer/P1.md"}}}}}})
        (bd / "BATCH.md").write_text("# B1\n", encoding="utf-8")
        code, data, out, err = run("check_structure.py", [str(root), "--batch", "B1"])
        self.assertEqual(code, 1, out + err)

    def test_send_prompt_limit_fails(self):
        prompt = self.f["prompt"]
        prompt.write_text("附件为准。不超过 100 字。\n", encoding="utf-8")
        e = json.loads(self.f["send"].read_text(encoding="utf-8"))
        e["prompt"]["sha256"] = hashlib.sha256(prompt.read_bytes()).hexdigest()
        p = pathlib.Path(self.tmp) / "limit.json"
        write_json(p, e)
        code, data, out, err = run("check_send.py", ["--evidence", str(p), "--json"])
        self.assertEqual(code, 1, out + err)
        self.assertTrue(any(c.get("code") == "PROMPT_LIMITS_LENGTH" for c in data["checks"]))

    def test_preflight(self):
        code, data, out, err = run("check_preflight.py", ["--skill-root", str(SKILL), "--no-mirror", "--json"])
        self.assertEqual(code, 0, out + err)
        self.assertEqual(data["gate"], "G0")
        self.assertIn("skillHash", data)

    def test_send_pre_and_post(self):
        code, data, out, err = run("check_send.py", ["--evidence", str(self.f["send"]), "--phase", "pre", "--json"])
        self.assertEqual(code, 0, out + err)
        self.assertEqual(data["nextState"], "SEND_READY")
        code, data, out, err = run("check_send.py", ["--evidence", str(self.f["send_post"]), "--phase", "post", "--json"])
        self.assertEqual(code, 0, out + err)

    def test_send_missing_chip_blocks(self):
        e = json.loads(self.f["send"].read_text(encoding="utf-8"))
        e["chip"]["present"] = False
        p = pathlib.Path(self.tmp) / "bad-chip.json"
        write_json(p, e)
        code, data, out, err = run("check_send.py", ["--evidence", str(p), "--json"])
        self.assertEqual(code, 2, out + err)
        self.assertEqual(data["status"], "BLOCKED")

    def test_send_wrong_pill_fails(self):
        e = json.loads(self.f["send"].read_text(encoding="utf-8"))
        e["pill"]["text"] = "6 极高"
        p = pathlib.Path(self.tmp) / "bad-pill.json"
        write_json(p, e)
        code, data, out, err = run("check_send.py", ["--evidence", str(p), "--json"])
        self.assertEqual(code, 1, out + err)
        self.assertTrue(any(c.get("code") == "PILL_NOT_6.2" for c in data["checks"]))

    def test_round_stable_and_interrupted(self):
        code, data, out, err = run("check_round.py", ["--evidence", str(self.f["poll"]), "--json"])
        self.assertEqual(code, 0, out + err)
        self.assertEqual(data["nextState"], "RESPONSE_STABLE")
        e = json.loads(self.f["poll"].read_text(encoding="utf-8"))
        e["samples"][-1]["error"] = "本轮响应中断"
        p = pathlib.Path(self.tmp) / "bad-poll.json"
        write_json(p, e)
        code, data, out, err = run("check_round.py", ["--evidence", str(p), "--json"])
        self.assertEqual(code, 4, out + err)
        self.assertEqual(data["nextState"], "INTERRUPTED")

    def test_round_stop_visible_is_in_progress(self):
        e = json.loads(self.f["poll"].read_text(encoding="utf-8"))
        e["samples"][-1]["stop"] = True
        p = pathlib.Path(self.tmp) / "stop.json"
        write_json(p, e)
        code, data, out, err = run("check_round.py", ["--evidence", str(p), "--json"])
        self.assertEqual(code, 4, out + err)
        self.assertEqual(data["nextState"], "STREAMING")

    def test_extract_pass_and_table_fail(self):
        code, data, out, err = run("check_extract.py", ["--answer", str(self.f["answer"]), "--chain", str(self.f["ans_dir"] / "chain-all.json"), "--receipt", str(self.f["ans_dir"] / "extract_receipt.json"), "--dom-chars", str(max(0, len(self.f["body"]) - 1)), "--json"])
        self.assertEqual(code, 0, out + err)
        body = make_body(table=False)
        ans = make_answer(pathlib.Path(self.tmp) / "no-table" / "P0.md", body)
        code, data, out, err = run("check_extract.py", ["--answer", str(ans), "--chain", str(ans.parent / "chain-all.json"), "--receipt", str(ans.parent / "extract_receipt.json"), "--json"])
        self.assertEqual(code, 1, out + err)
        self.assertTrue(any(c.get("code") == "GFM_TABLE_MISSING" for c in data["checks"]))

    def test_archive_and_figures(self):
        code, data, out, err = run("check_archive.py", [str(self.f["root"]), "--batch", "B1", "--json"])
        self.assertEqual(code, 0, out + err)
        code, data, out, err = run("check_figures.py", ["--answer", str(self.f["ans_dir"]), "--json"])
        self.assertEqual(code, 0, out + err)

    def test_figures_missing_png_fails(self):
        p = self.f["ans_dir"] / "assets" / "diagram_01.png"
        p.unlink()
        code, data, out, err = run("check_figures.py", ["--answer", str(self.f["ans_dir"]), "--json"])
        self.assertEqual(code, 1, out + err)
        self.assertTrue(any(c.get("code") == "FIGURE_PNG_MISSING" for c in data["checks"]))

    def test_local_validation_require_and_fail(self):
        code, data, out, err = run("check_local_validation.py", ["--batch", str(self.f["batch_dir"]), "--require", "--json"])
        self.assertEqual(code, 0, out + err)
        e = json.loads((self.f["batch_dir"] / "LOCAL_VALIDATION.json").read_text(encoding="utf-8"))
        e["checks"][0]["exitCode"] = 1
        write_json(self.f["batch_dir"] / "LOCAL_VALIDATION.json", e)
        code, data, out, err = run("check_local_validation.py", ["--batch", str(self.f["batch_dir"]), "--require", "--json"])
        self.assertEqual(code, 1, out + err)

    def test_gate_g0_g1_g2_g3_g4(self):
        code, data, out, err = run("check_gate.py", ["--root", str(self.f["root"]), "--task", str(self.f["task"]), "--gate", "G0", "--json"])
        self.assertEqual(code, 0, out + err)
        self.assertEqual(data["nextState"], "LOCAL_ONLY")
        for gate, args in [
            ("G1", ["--evidence", str(self.f["send"]), "--phase", "pre"]),
            ("G2", ["--poll", str(self.f["poll"]), "--answer", str(self.f["answer"]), "--chain", str(self.f["ans_dir"] / "chain-all.json"), "--receipt", str(self.f["ans_dir"] / "extract_receipt.json")]),
            ("G3", ["--batch", "B1", "--answer", str(self.f["ans_dir"])]),
        ]:
            code, data, out, err = run("check_gate.py", ["--root", str(self.f["root"]), "--gate", gate] + args + ["--json"])
            self.assertEqual(code, 0, out + err)
        code, data, out, err = run("check_gate.py", ["--root", str(self.f["root"]), "--batch", "B1", "--answer", str(self.f["ans_dir"]), "--gate", "G4", "--json"])
        self.assertEqual(code, 0, out + err)
        self.assertEqual(data["nextState"], "ACCEPTED")

    def test_gate_sim(self):
        code, _, out, err = run("gate_sim.py", [])
        self.assertEqual(code, 0, out + err)
        self.assertIn("12/12", out)

    def test_preflight_missing_is_blocked(self):
        empty = pathlib.Path(self.tmp) / "empty-skill"
        empty.mkdir()
        (empty / "SKILL.md").write_text("# x\n", encoding="utf-8")
        code, data, out, err = run("check_preflight.py", ["--skill-root", str(empty), "--no-mirror", "--json"])
        self.assertEqual(code, 2, out + err)
        self.assertEqual(data["status"], "BLOCKED")

    def test_send_bad_hash_fails(self):
        e = json.loads(self.f["send"].read_text(encoding="utf-8"))
        e["package"]["sha256"] = "0" * 64
        p = pathlib.Path(self.tmp) / "bad-hash.json"
        write_json(p, e)
        code, data, out, err = run("check_send.py", ["--evidence", str(p), "--json"])
        self.assertEqual(code, 1, out + err)
        self.assertTrue(any(c.get("code") == "ZIP_HASH_MISMATCH" for c in data["checks"]))

    def test_send_post_missing_sent_blocks(self):
        e = json.loads(self.f["send_post"].read_text(encoding="utf-8"))
        e.pop("sent", None)
        p = pathlib.Path(self.tmp) / "no-sent.json"
        write_json(p, e)
        code, data, out, err = run("check_send.py", ["--evidence", str(p), "--phase", "post", "--json"])
        self.assertEqual(code, 2, out + err)
        self.assertEqual(data["status"], "BLOCKED")

    def test_round_short_gap_fails(self):
        e = json.loads(self.f["poll"].read_text(encoding="utf-8"))
        t0 = time.strftime("%Y-%m-%dT%H:%M:%S+08:00", time.localtime(time.time() - 10))
        e["samples"][0]["at"] = t0
        p = pathlib.Path(self.tmp) / "short-gap.json"
        write_json(p, e)
        code, data, out, err = run("check_round.py", ["--evidence", str(p), "--json"])
        self.assertEqual(code, 1, out + err)
        self.assertTrue(any(c.get("code") == "SAMPLE_GAP" for c in data["checks"]))

    def test_extract_missing_receipt_blocks(self):
        code, data, out, err = run("check_extract.py", ["--answer", str(self.f["answer"]), "--chain", str(self.f["ans_dir"] / "chain-all.json"), "--receipt", str(pathlib.Path(self.tmp) / "missing-receipt.json"), "--json"])
        self.assertEqual(code, 2, out + err)
        self.assertEqual(data["status"], "BLOCKED")

    def test_archive_missing_index_fails(self):
        (self.f["ans_dir"] / "index.json").unlink()
        code, data, out, err = run("check_archive.py", [str(self.f["root"]), "--batch", "B1", "--json"])
        self.assertEqual(code, 1, out + err)

    def test_figures_external_link_fails(self):
        svg = self.f["ans_dir"] / "assets" / "diagram_01.svg"
        svg.write_text('<svg xmlns="http://www.w3.org/2000/svg"><image href="https://example.com/x.png"/></svg>', encoding="utf-8")
        code, data, out, err = run("check_figures.py", ["--answer", str(self.f["ans_dir"]), "--json"])
        self.assertEqual(code, 1, out + err)
        self.assertTrue(any(c.get("code") == "FIGURE_EXTERNAL_LINK" for c in data["checks"]))

    def test_local_missing_require_blocks(self):
        (self.f["batch_dir"] / "LOCAL_VALIDATION.json").unlink()
        code, data, out, err = run("check_local_validation.py", ["--batch", str(self.f["batch_dir"]), "--require", "--json"])
        self.assertEqual(code, 2, out + err)
        self.assertEqual(data["status"], "BLOCKED")

    def test_batches_missing_parts_fails(self):
        b = json.loads((self.f["batch_dir"] / "batch.json").read_text(encoding="utf-8"))
        b["groups"]["GPT"]["parts"] = {}
        write_json(self.f["batch_dir"] / "batch.json", b)
        code, data, out, err = run("check_batches.py", [str(self.f["root"]), "--json"])
        self.assertEqual(code, 1, out + err)

    def test_gate_g4_without_local_blocks(self):
        (self.f["batch_dir"] / "LOCAL_VALIDATION.json").unlink()
        code, data, out, err = run("check_gate.py", ["--root", str(self.f["root"]), "--batch", "B1", "--answer", str(self.f["ans_dir"]), "--gate", "G4", "--json"])
        self.assertEqual(code, 2, out + err)
        self.assertEqual(data["nextState"], "LOCAL_BLOCKED")

    def test_new_round(self):
        root = pathlib.Path(self.tmp) / "round-task"
        root.mkdir()
        code, _, out, err = run("new_round.py", ["--task-dir", str(root), "--round", "r1", "--attempt", "a1"])
        self.assertEqual(code, 0, out + err)
        self.assertTrue((root / "_work/rounds/r1/attempt-a1/send-evidence.json").exists())


if __name__ == "__main__":
    unittest.main()
