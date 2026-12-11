# -*- coding: utf-8 -*-
"""Executable regression for the 12 scenarios in references/gate-contract.md.
This is a rule simulator, not a browser test: it verifies that each gate
returns the documented allow / block / wait / fail bucket.
Usage: python gate_sim.py
Exit: 0 all 12 pass; 1 one or more fail.
"""
import sys


def route(local_answer=False, user_wants_both=False, need_tencent=False,
          external_semantics=False):
    if local_answer:
        return "LOCAL_ONLY"
    if need_tencent:
        return "WORKBUDDY"
    if user_wants_both:
        return "GPT_FIRST"
    if external_semantics:
        return "GPT"
    return "LOCAL_ONLY"


def g1(chip=False, bytes_ok=False, send_enabled=False, pill="", channel="gpt", zip=False):
    if channel == "gemini" and zip:
        return "BLOCK:zip"
    if not chip:
        return "BLOCK:chip"
    if not bytes_ok:
        return "BLOCK:bytes"
    if "6.2" not in pill:
        return "BLOCK:pill"
    if send_enabled is not True:
        return "WAIT:send"
    return "SEND"


def g2(stop=True, stable=False, growing=False, error=False,
       pipe=0, formula=True, chars_gt_inner=True):
    if error:
        return "INTERRUPTED"
    if stop:
        return "STREAMING"
    if growing or not stable:
        return "STREAMING"
    if pipe <= 0 or (not formula) or (not chars_gt_inner):
        return "EXTRACT_FAIL"
    return "EXTRACT_VERIFIED"


def g3(file_ok=True, batch_ok=True, structure_ok=True, index_ok=True):
    if not file_ok:
        return "EXTRACT_FAIL"
    if not (batch_ok and structure_ok and index_ok):
        return "ARCHIVE_FAIL"
    return "ARCHIVED"


def g4(archived=True, local_verified=True):
    if not archived:
        return "NOT_ARCHIVED"
    if not local_verified:
        return "ARCHIVED"
    return "ACCEPTED"


CASES = [
    ("01 本地能答就不开浏览器", route(local_answer=True), "LOCAL_ONLY"),
    ("02 用户明确要两组", route(user_wants_both=True), "GPT_FIRST"),
    ("03 Gemini 带 zip", g1(chip=True, bytes_ok=True, send_enabled=True, pill="gemini-4-carbon", channel="gemini", zip=True), "BLOCK:zip"),
    ("04 pill 只有 6 极高", g1(chip=True, bytes_ok=True, send_enabled=True, pill="6极高"), "BLOCK:pill"),
    ("05 附件 chip 未出现", g1(chip=False, bytes_ok=True, send_enabled=True, pill="6.2极高"), "BLOCK:chip"),
    ("06 发送键仍禁用", g1(chip=True, bytes_ok=True, send_enabled=False, pill="6.2极高"), "WAIT:send"),
    ("07 stop 消失但仍在增长", g2(stop=False, stable=True, growing=True, pipe=10), "STREAMING"),
    ("08 长度稳定但 stop 还在", g2(stop=True, stable=True, growing=False, pipe=10), "STREAMING"),
    ("09 本轮响应中断", g2(stop=False, stable=True, error=True, pipe=10), "INTERRUPTED"),
    ("10 取文 pipe 行 = 0", g2(stop=False, stable=True, pipe=0), "EXTRACT_FAIL"),
    ("11 正文 1.9 KB", g3(file_ok=False, batch_ok=True, structure_ok=True, index_ok=True), "EXTRACT_FAIL"),
    ("12 归档合规但未本地复算", g4(archived=True, local_verified=False), "ARCHIVED"),
]


def main():
    ok = 0
    for name, got, want in CASES:
        passed = got == want
        print(("PASS " if passed else "FAIL ") + name + " -> " + got)
        ok += 1 if passed else 0
    print("RESULT: %d/%d" % (ok, len(CASES)))
    return 0 if ok == len(CASES) else 1


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    sys.exit(main())
