#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把一条 GPT 会话的 assistant 原文，按「第 N 部分」切成文件 + 合并全文 + manifest。

为什么要这个脚本：`/backend-api/conversation/<id>` 返回的是**一条线性链**，
一条消息里可能同时包含两个「第 N 部分」（实测：第 4+5 部分同在一条 31,879 字符的回复里，
第 6+7 部分同在一条 28,738 字符的回复里）。所以**不能按消息数切、也不能看首行标题切**，
必须在全文里扫标题行。这个脚本就是那条规则的实现。

用法（Windows / *nix 通用）：
    python split_parts.py <dump.json> --out <目录> [--prefix GPT-20261201] \
        [--date 2026-12-01] [--max-part 7] [--split-prefix-part1]

输入支持两种形状（都会自动处理「双层 JSON」，即 JSON.stringify 的结果又被序列化一次）：
  1) 链式清单：{"conversation_id": "...", "items": [{"i":1,"role":"assistant","text":"..."}, ...]}
     —— items 里的 i 是**显示顺序**（沿 current_node 的 parent 回溯后 reverse 的结果）。
  2) `/backend-api/conversation/<id>` 的原始响应：含 `mapping` 与 `current_node`
     —— 脚本自己沿 parent 回溯，不依赖 create_time 排序（那样会错序）。

产物：
    <out>/<prefix>-P0-<slug>.md     首个标题之前的整段（通常是总纲/开场）
    <out>/<prefix>-P{k}-第{k}部分.md
    <out>/<prefix>-全文.md
    <out>/<prefix>-manifest.json
每个文件头三行 = conversation id / 取回时间(含时区) / 字符数（字节、sha256）。

退出码：0 成功；2 输入无法解析或没有 assistant 文本。
"""

from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import json
import pathlib
import re
import sys

HEAD_RE = re.compile(r"^\s*(?:#{1,3}\s*|\*\*\s*)?第\s*([0-9]{1,2})\s*部分\s*[：:]")
SEP = "\n\n<!-- ===== 下一条 assistant 原文 ===== -->\n\n"


def load_any(path: pathlib.Path):
    data = json.loads(path.read_text(encoding="utf-8"))
    while isinstance(data, str):            # 双层 JSON
        data = json.loads(data)
    return data


def chain_from_raw(resp: dict) -> list[str]:
    """原始会话响应 → 按显示顺序排列的 assistant 文本列表。"""
    mapping = resp.get("mapping") or {}
    node_id = resp.get("current_node")
    chain: list[dict] = []
    seen: set[str] = set()
    while node_id and node_id in mapping and node_id not in seen:
        seen.add(node_id)
        node = mapping[node_id]
        chain.append(node)
        node_id = node.get("parent")
    chain.reverse()
    out: list[str] = []
    for node in chain:
        msg = node.get("message") or {}
        if (msg.get("author") or {}).get("role") != "assistant":
            continue
        parts = (msg.get("content") or {}).get("parts") or []
        text = "".join(p for p in parts if isinstance(p, str))
        if text.strip():
            out.append(text)
    return out


def assistant_texts(dump) -> tuple[str | None, list[str]]:
    if isinstance(dump, dict) and "mapping" in dump:
        return dump.get("conversation_id"), chain_from_raw(dump)
    if isinstance(dump, dict) and isinstance(dump.get("items"), list):
        items = [it for it in dump["items"] if (it.get("role") == "assistant" and it.get("text"))]
        items.sort(key=lambda it: it.get("i", 0))
        return dump.get("conversation_id"), [it["text"] for it in items]
    if isinstance(dump, list):              # 直接给一组文本
        return None, [str(x) for x in dump if str(x).strip()]
    raise SystemExit("无法识别的输入形状：既没有 mapping，也没有 items[]")


def sha(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def slug_for(mark: int | None) -> str:
    return "总纲与第1部分" if mark is None else f"第{mark}部分"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("dump")
    ap.add_argument("--out", required=True)
    ap.add_argument("--prefix", default=None, help="默认 GPT-<date>")
    ap.add_argument("--date", default=None, help="默认今天（本地时区）")
    ap.add_argument("--max-part", type=int, default=12)
    ap.add_argument("--split-prefix-part1", action="store_true",
                    help="首标题前的内容里若也出现「第 1 部分」标题，则照常切（默认已开）")
    args = ap.parse_args(argv)

    src = pathlib.Path(args.dump)
    cid, texts = assistant_texts(load_any(src))
    if not texts:
        print("没有 assistant 文本，退出", file=sys.stderr)
        return 2

    date = args.date or _dt.date.today().isoformat()
    prefix = args.prefix or f"GPT-{date.replace('-', '')}"
    now = _dt.datetime.now().astimezone().isoformat(timespec="seconds")
    outdir = pathlib.Path(args.out)
    outdir.mkdir(parents=True, exist_ok=True)

    joined = SEP.join(texts)
    lines = joined.split("\n")

    marks: list[tuple[int, int]] = []       # (line_index, part_no)
    for idx, line in enumerate(lines):
        m = HEAD_RE.match(line)
        if m:
            n = int(m.group(1))
            if 1 <= n <= args.max_part and (not marks or marks[-1][1] != n):
                marks.append((idx, n))

    bounds: list[tuple[int, int, int | None]] = []   # (start, end, part_no|None)
    if marks and marks[0][0] > 0:
        bounds.append((0, marks[0][0] - 1, None))
    for i, (idx, n) in enumerate(marks):
        end = marks[i + 1][0] - 1 if i + 1 < len(marks) else len(lines) - 1
        bounds.append((idx, end, n))
    if not bounds:
        bounds = [(0, len(lines) - 1, None)]

    manifest = {
        "source": str(src),
        "conversation_id": cid,
        "retrieved_at": now,
        "n_messages": len(texts),
        "sum_message_chars": sum(len(t) for t in texts),
        "joined_chars": len(joined),
        "heading_marks": [[i, n] for i, n in marks],
        "parts": [],
    }

    print(f"{'part':>5} {'chars':>8} {'bytes':>9}  file")
    sep_line = SEP.strip()
    for start, end, n in bounds:
        # 段体内剔除「消息分隔注释行」：它只属于全文，不属于任何一部分
        keep = [ln for ln in lines[start:end + 1] if ln.strip() != sep_line]
        body = "\n".join(keep).strip("\n") + "\n"
        if not body:
            continue
        header = (
            f"conversation id: {cid or 'unknown'}\n"
            f"取回时间: {now}（/backend-api/conversation，沿 current_node 回溯取全部 assistant 原文）\n"
            f"字符数: {len(body)}（字节 {len(body.encode('utf-8'))}，sha256 {sha(body)}）\n\n"
        )
        name = f"{prefix}-P{n if n is not None else 0}-{slug_for(n)}.md"
        path = outdir / name
        path.write_text(header + body, encoding="utf-8", newline="\n")
        manifest["parts"].append({
            "part": n, "file": name, "chars": len(body),
            "bytes": len(body.encode("utf-8")), "sha256": sha(body),
            "line_range": [start, end],
        })
        print(f"{str(n) if n is not None else 'P0':>5} {len(body):>8,} "
              f"{len(body.encode('utf-8')):>9,}  {name}")

    full = f"{prefix}-全文.md"
    (outdir / full).write_text(joined, encoding="utf-8", newline="\n")
    manifest["full"] = {"file": full, "chars": len(joined),
                        "bytes": len(joined.encode("utf-8")), "sha256": sha(joined)}
    (outdir / f"{prefix}-manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"全文 {len(joined):,} 字符 / {len(joined.encode('utf-8')):,} 字节 -> {full}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
