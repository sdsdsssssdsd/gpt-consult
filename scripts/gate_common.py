# -*- coding: utf-8 -*-
"""Shared helpers for gpt-consult gate scripts. Stdlib only."""
import datetime as _dt
import hashlib
import json
import pathlib
import sys

PASS = 0
FAIL = 1
BLOCKED = 2
ERROR = 3
IN_PROGRESS = 4

STATUS = {PASS: "PASS", FAIL: "FAIL", BLOCKED: "BLOCKED", ERROR: "ERROR", IN_PROGRESS: "IN_PROGRESS"}


def sha_bytes(data):
    return hashlib.sha256(data).hexdigest()


def sha_file(path):
    return sha_bytes(pathlib.Path(path).read_bytes())


def read_json(path):
    return json.loads(pathlib.Path(path).read_text(encoding="utf-8"))


def parse_time(value):
    if not value or not isinstance(value, str):
        raise ValueError("missing timestamp")
    text = value.strip().replace("Z", "+00:00")
    return _dt.datetime.fromisoformat(text)


def emit(payload, code, as_json=False, prefix=""):
    payload = dict(payload)
    payload.setdefault("status", STATUS.get(code, "ERROR"))
    if as_json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print(prefix + json.dumps(payload, ensure_ascii=False))
    return code


def check(rule, ok, code="", evidence=None, note=""):
    item = {"rule": rule, "status": "PASS" if ok else "FAIL"}
    if code and not ok:
        item["code"] = code
    if evidence:
        item["evidenceRefs"] = list(evidence)
    if note:
        item["note"] = note
    return item


def missing(paths):
    return [str(p) for p in paths if not pathlib.Path(p).exists()]


def has_text(path, needles):
    text = pathlib.Path(path).read_text(encoding="utf-8", errors="replace")
    return {n: (n in text) for n in needles}, text
