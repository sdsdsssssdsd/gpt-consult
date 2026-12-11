#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""每轮咨询的固定上下文前缀生成器（gpt-consult / workbuddy-consult 通用）。

按 docs/standards/consult-context-prefix.md 生成四段前缀：
  A 锚点声明 | B 完整方案原文 | C 关键进度 | D 本轮问题

用法:
    python build_consult_prompt.py --question QUESTION.md --round 8 --out prompt.txt
    python build_consult_prompt.py --round 8 --dry-run

退出码: 0 = 断言全过；2 = 断言失败（缺文件 / 哈希不符 / 章节缺失）。
"""
import argparse
import hashlib
import re
import subprocess
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

DEFAULT_ROOT = Path(r"E:\py\GPS cycle")
PLAN_REL = Path("docs/plan/R1-方案原文.md")
OVERVIEW_REL = Path("docs/plan/R1-方案总览.md")
PROGRESS_REL = Path("progress.md")
PROGRESS_ENTRIES = 12

ANCHOR_RULES = """本轮为第 {round_no} 轮。你的回答将并入本地方案文档，因此请遵守以下既定编号：
- 方案分七部分：总纲 + 第 1..7 部分；小节编号 2.1/2.2/…，不再另起编号体系。
- 既定判据编号沿用原文，不得新增或改名：G1/G2/G3（门禁）、E0–E3（可编辑性）、RQ0–RQ4（研究问题）、P7-DOC-01..08（文档升版清单）。
- 已冻结的本地事实不得改写：图集 1,644 出图 + 12 同点对；live 120 条距离中位 8.91%、≤15% 92 条、超限 6；报告 25 页 347,445 B；文献报告 41 页 795,113 B。
- 引用上文时按「第 X 部分 · X.Y」指明位置；与本前缀冲突时以本前缀为准。
- 篇幅不限：请给完整推导、可复算的公式与逐条证据级别，不要压缩成提纲。"""


def sha16(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def read_plan(root: Path):
    """返回 (head_lines, body_text)；body 不含三行元信息头。"""
    path = root / PLAN_REL
    if not path.exists():
        return None, None
    lines = path.read_text(encoding="utf-8").splitlines()
    if len(lines) < 4:
        return None, None
    head, body_lines = lines[:3], lines[3:]
    body = "\n".join(body_lines)
    if not body.endswith("\n"):
        body += "\n"
    return head, body


def declared_sha(head):
    for line in head:
        m = re.search(r"sha256\s+([0-9a-f]{16,64})", line)
        if m:
            return m.group(1)[:16]
    return None


def read_progress(root: Path, n=PROGRESS_ENTRIES):
    path = root / PROGRESS_REL
    if not path.exists():
        return [], 0
    text = path.read_text(encoding="utf-8", errors="replace")
    blocks = re.split(r"(?m)^##\s+", text)
    entries = ["## " + b.rstrip() for b in blocks[1:]]
    return entries[-n:], len(entries)


def read_pending(root: Path):
    path = root / OVERVIEW_REL
    if not path.exists():
        return []
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    out, on = [], False
    for line in lines:
        if line.startswith("## "):
            on = "待执行" in line
            continue
        if on and re.match(r"^\d+\.\s", line.strip()):
            out.append(line.strip())
    return out


def head_commit(root: Path) -> str:
    try:
        r = subprocess.run(["git", "log", "-1", "--format=%h %s"], cwd=str(root),
                           capture_output=True, text=True, encoding="utf-8", timeout=20)
        return (r.stdout or "").strip() or "未取到"
    except Exception:
        return "未取到"


def build(root: Path, question: str, round_no: int):
    head, body = read_plan(root)
    if body is None:
        return None, {"error": f"missing or short: {root / PLAN_REL}"}
    entries, total = read_progress(root)
    pending = read_pending(root)
    commit = head_commit(root)
    plan_chars = len(body)
    plan_sha16 = sha16(body)
    declared = declared_sha(head) or ""

    parts = []
    parts.append(f"# 上下文锚点（第 {round_no} 轮 · 自动生成，勿删）\n")
    parts.append("## A. 锚点声明\n")
    parts.append(ANCHOR_RULES.format(round_no=round_no))
    parts.append("\n## B. 方案原文（完整，逐字，不得摘要）\n")
    parts.append(f"<!-- plan_chars={plan_chars} plan_sha16={plan_sha16} -->\n")
    parts.append(body)
    parts.append(f"\n<!-- 正文 sha256 前 16 位: {plan_sha16}；下一轮请核对，若与本轮不符说明本地方案已更新 -->\n")
    parts.append("\n## C. 关键进度\n")
    parts.append(f"- 当前提交：`{commit}`\n")
    parts.append(f"- progress.md 共 {total} 条记录，下列为最近 {len(entries)} 条：\n\n")
    for e in entries:
        parts.append(e + "\n\n")
    if pending:
        parts.append("- 方案总览「仍待执行」：\n")
        for p in pending:
            parts.append(f"  {p}\n")
    parts.append("\n## D. 本轮问题\n")
    parts.append(question.strip() + "\n")

    prompt = "".join(parts)
    stats = {
        "anchor_ok": all(k in prompt for k in ("## A. 锚点声明", "## B. 方案原文", "## C. 关键进度", "## D. 本轮问题")),
        "plan_chars": plan_chars,
        "plan_sha16": plan_sha16,
        "declared_sha16": declared,
        "progress_entries": len(entries),
        "progress_entries_short": len(entries) < PROGRESS_ENTRIES,
        "pending_items": len(pending),
        "prompt_chars": len(prompt),
        "head": commit,
    }
    stats["plan_chars_ok"] = True
    stats["sha_match"] = (declared == plan_sha16) if declared else None
    return prompt, stats


def main(argv=None):
    ap = argparse.ArgumentParser(add_help=True)
    ap.add_argument("--root", default=str(DEFAULT_ROOT))
    ap.add_argument("--question", default="")
    ap.add_argument("--round", type=int, default=1)
    ap.add_argument("--out", default="")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)

    root = Path(a.root)
    question = ""
    if a.question:
        qp = Path(a.question)
        if not qp.is_absolute():
            qp = root / qp
        if not qp.exists():
            print(f"FAIL question not found: {qp}")
            return 2
        question = qp.read_text(encoding="utf-8", errors="replace")
    if not question.strip():
        question = "（本轮问题未提供：仅生成前缀，用于核对上下文锚点。）"

    prompt, stats = build(root, question, a.round)
    if prompt is None:
        print(f"FAIL {stats.get('error')}")
        return 2

    for k in ("anchor_ok", "plan_chars", "plan_sha16", "declared_sha16", "progress_entries",
              "progress_entries_short", "pending_items", "prompt_chars", "sha_match"):
        print(f"{k}={stats[k]}")

    ok = stats["anchor_ok"] and stats["plan_chars"] > 0 and stats["sha_match"] in (True, None)
    if not a.dry_run and a.out:
        outp = Path(a.out)
        if not outp.is_absolute():
            outp = root / outp
        outp.parent.mkdir(parents=True, exist_ok=True)
        outp.write_text(prompt, encoding="utf-8", newline="\n")
        print(f"WROTE {outp} {outp.stat().st_size} bytes")
    return 0 if ok else 2


if __name__ == "__main__":
    sys.exit(main())
