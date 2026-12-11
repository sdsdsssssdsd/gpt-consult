# -*- coding: utf-8 -*-
"""Scaffold a five-axis consultation task and batch from templates.

Usage:
  python new_consult.py --root consult --task-id T001 --batch 2026-12-06_B04_demo \
    --topic "..." --parts P0,P1 --groups GPT --model gpt-6.2-thinking
Exit: 0 created; 2 existing path without --force; 3 bad template.
"""
import argparse
import datetime as dt
import hashlib
import json
import pathlib
import shutil
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
except Exception:
    pass

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
TPL = ROOT / "templates"


def sha(s):
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def load_json(name):
    return json.loads((TPL / name).read_text(encoding="utf-8"))


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default="consult")
    ap.add_argument("--task-id", required=True)
    ap.add_argument("--task-type", default="gpt", choices=["local","gpt","gemini","dual","polish","workbuddy","image","migration"])
    ap.add_argument("--mode", default="single", choices=["local","single","dual"])
    ap.add_argument("--batch", required=True)
    ap.add_argument("--topic", default="(topic pending)")
    ap.add_argument("--parts", default="P0")
    ap.add_argument("--groups", default="GPT")
    ap.add_argument("--model", default="gpt-6.2-thinking")
    ap.add_argument("--gemini-model", default="gemini-4-carbon")
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args(argv)
    root = pathlib.Path(a.root)
    task_dir = root / "_tasks" / a.task_id
    if task_dir.exists() and not a.force:
        print("ERROR: task exists: " + str(task_dir), file=sys.stderr)
        return 2
    groups = [x.strip() for x in a.groups.split(",") if x.strip()]
    parts = [x.strip() for x in a.parts.split(",") if x.strip()]
    if not groups or not parts:
        print("ERROR: groups and parts required", file=sys.stderr)
        return 2
    task = load_json("task.json")
    task.update({"taskId": a.task_id, "taskType": a.task_type, "consultMode": a.mode,
                 "ruleVersion": "gpt-consult/2026-12-06", "skillHash": sha((ROOT / "SKILL.md").read_text(encoding="utf-8")),
                 "batchId": a.batch, "plannedParts": parts, "deliveryTarget": "local"})
    write(task_dir / "task.json", json.dumps(task, ensure_ascii=False, indent=2) + "\n")
    shutil.copyfile(TPL / "G0.md", task_dir / "G0.md")
    topic_key = sha(a.topic)
    batch = load_json("batch.json")
    batch.update({"batchId": a.batch, "topicKey": topic_key, "startedAt": dt.datetime.now().astimezone().isoformat(timespec="seconds")})
    batch["groups"] = {}
    for g in groups:
        slug = a.gemini_model if g.lower().startswith("gem") else a.model
        label = "Gemini 4 Carbon" if g.lower().startswith("gem") else "GPT-6.2 thinking"
        batch["groups"][g] = {"models": {slug: {"label": label, "channel": "web" if g.lower() == "gpt" else "web"}},
                              "parts": {}, "packages": {}}
        for part in parts:
            rel = part + "/" + slug + "/answer/" + part + ".md"
            batch["groups"][g]["parts"][part] = {slug: {"file": rel}}
            ans = root / g / a.batch / part / slug / "answer"
            write(ans / "index.json", json.dumps({"parts": []}, ensure_ascii=False, indent=2) + "\n")
            write(ans / (part + ".md"), "conversation id: PENDING\nretrieved at: PENDING\nchars: 0\nsha256: " + sha("") + "\nmodel: " + slug + "\npart: " + part + "\n\n(awaiting response)\n")
    write(root / groups[0] / a.batch / "batch.json",
          json.dumps(batch, ensure_ascii=False, indent=2) + "\n")
    # A batch can be mirrored under each group; the first is the ledger source.
    for g in groups[1:]:
        write(root / g / a.batch / "batch.json", json.dumps(batch, ensure_ascii=False, indent=2) + "\n")
    bm = (TPL / "BATCH.md").read_text(encoding="utf-8")
    bm = (bm.replace("__BATCH_ID__", a.batch).replace("__TOPIC__", a.topic)
            .replace("__GROUPS__", ", ".join(groups)).replace("__MODELS__", a.model)
            .replace("__PARTS__", ", ".join(parts)))
    write(root / groups[0] / a.batch / "BATCH.md", bm)
    for g in groups[1:]:
        write(root / g / a.batch / "BATCH.md", bm)
    q = (TPL / "QUESTION.md").read_text(encoding="utf-8").replace("__QUESTION__", a.topic)
    write(root / "_tasks" / a.task_id / "QUESTION.md", q)
    shutil.copyfile(TPL / "DELTA.md", root / "_tasks" / a.task_id / "DELTA.md")
    print("OK " + str(task_dir) + " batch=" + a.batch + " groups=" + ",".join(groups) + " parts=" + ",".join(parts))
    return 0


if __name__ == "__main__":
    sys.exit(main())
