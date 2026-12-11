#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把「群消息 / 群公告」落成 gpt-consult 的账号与站点状态台账。

数据源，按优先级：
  1. --from-text <file>   手工导出/粘贴的群消息文本（一行一条，或自由文本）
  2. --from-jsonl <file>  已经抓好的 {"text": "...", "sent_at": "..."} 行
  3. 默认                  DSH IM 插件本地归档库
                           C:\\Users\\<you>\\.dsh\\integrations\\dsh-im\\group-history.sqlite
                           （只有「从该群发起的授权请求」期间才会写入；库为空时本脚本 no-op）

输出：
  E:\\DSH_Skills\\gpt-consult\\state\\announcements.jsonl   追加式，按 text sha1 去重
  E:\\DSH_Skills\\gpt-consult\\state\\accounts.json        账号池/通道状态（只在新公告命中时更新）

只读源库：先复制到临时目录再打开，避免与运行中的应用抢锁。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import sqlite3
import sys
import tempfile
from datetime import datetime, timezone, timedelta

SKILL = r"E:\DSH_Skills\gpt-consult"
STATE = os.path.join(SKILL, "state")
ANNOUNCEMENTS = os.path.join(STATE, "announcements.jsonl")
ACCOUNTS = os.path.join(STATE, "accounts.json")
IM_DB = r"C:\Users\<you>\.dsh\integrations\dsh-im\group-history.sqlite"

TZ = timezone(timedelta(hours=8))

# 命中一条就认为「与账号/通道状态有关」
PATTERNS = [
    ("account_restock", r"账号.{0,6}(补充|补齐|到位|新增)|补充.{0,4}账号|账号池"),
    ("channel_maintenance", r"(gemini|gpt|模型).{0,8}(维护|更新|升级|迁移|切换)"),
    ("channel_restored", r"(恢复|已修复|可以用了|正常了|修好了)"),
    ("channel_down", r"(503|不可用|宕机|挂了|故障|限流|欠费|停用|维护中)"),
    ("ban_seal", r"(封号|被封|风控|封禁|停封)"),
    ("quota", r"(额度|次数|余额|套餐|续费|充值)"),
]


def now() -> str:
    return datetime.now(TZ).strftime("%Y-%m-%d %H:%M:%S+08:00")


def classify(text: str) -> list[str]:
    tags = []
    for name, pat in PATTERNS:
        if re.search(pat, text, re.I):
            tags.append(name)
    return tags


def load_rows_from_sqlite() -> list[dict]:
    if not os.path.exists(IM_DB):
        print(f"[skip] 归档库不存在: {IM_DB}")
        return []
    tmpdir = tempfile.mkdtemp(prefix="imdb-")
    tmp = os.path.join(tmpdir, "g.sqlite")
    try:
        # 连 -wal/-shm 一起复制，避免读到半截事务
        for suffix in ("", "-wal", "-shm"):
            src = IM_DB + suffix
            if os.path.exists(src):
                shutil.copy2(src, tmp + suffix)
        con = sqlite3.connect("file:" + tmp.replace("\\", "/") + "?mode=ro", uri=True)
        cols = [c[1] for c in con.execute("PRAGMA table_info(messages)")]
        if not cols:
            print("[skip] messages 表为空/不存在")
            return []
        rows = []
        q = "SELECT sender_name, sent_at, text FROM messages WHERE text IS NOT NULL AND length(text) > 3"
        for sender, sent_at, text in con.execute(q):
            rows.append({"sender": sender or "", "sent_at": str(sent_at or ""), "text": text})
        con.close()
        print(f"[ok] 从归档库读到 {len(rows)} 条消息")
        return rows
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)


def load_rows_from_text(path: str) -> list[dict]:
    with open(path, "r", encoding="utf-8-sig") as f:
        content = f.read()
    rows = []
    for line in re.split(r"\r?\n", content):
        line = line.strip()
        if len(line) >= 4:
            rows.append({"sender": "", "sent_at": "", "text": line})
    print(f"[ok] 从文本读到 {len(rows)} 行")
    return rows


def load_rows_from_jsonl(path: str) -> list[dict]:
    rows = []
    with open(path, "r", encoding="utf-8-sig") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError:
                continue
            text = obj.get("text") or obj.get("content") or ""
            if len(text) >= 4:
                rows.append({"sender": obj.get("sender", ""), "sent_at": obj.get("sent_at", ""), "text": text})
    print(f"[ok] 从 jsonl 读到 {len(rows)} 行")
    return rows


def existing_hashes() -> set[str]:
    hashes = set()
    if not os.path.exists(ANNOUNCEMENTS):
        return hashes
    with open(ANNOUNCEMENTS, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                hashes.add(json.loads(line).get("sha1", ""))
            except json.JSONDecodeError:
                continue
    return hashes


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--from-text")
    ap.add_argument("--from-jsonl")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--source-note", default="")
    args = ap.parse_args()

    os.makedirs(STATE, exist_ok=True)

    if args.from_text:
        rows = load_rows_from_text(args.from_text)
        source = "group-text:" + os.path.basename(args.from_text)
    elif args.from_jsonl:
        rows = load_rows_from_jsonl(args.from_jsonl)
        source = "group-jsonl:" + os.path.basename(args.from_jsonl)
    else:
        rows = load_rows_from_sqlite()
        source = "dsh-im-archive"

    seen = existing_hashes()
    added = []
    for r in rows:
        text = re.sub(r"[ \t]+", " ", r["text"]).strip()
        tags = classify(text)
        if not tags:
            continue
        sha1 = hashlib.sha1(text.encode("utf-8")).hexdigest()[:16]
        if sha1 in seen:
            continue
        seen.add(sha1)
        rec = {
            "at": now(),
            "sha1": sha1,
            "sent_at": r.get("sent_at", ""),
            "sender": r.get("sender", ""),
            "source": source,
            "tags": tags,
            "text": text[:1200],
        }
        added.append(rec)

    print(f"[plan] 命中且新增 {len(added)} 条（源 {source}）")
    for rec in added:
        print("   +", ",".join(rec["tags"]), "|", rec["text"][:80])

    if args.dry_run:
        return 0

    if added:
        with open(ANNOUNCEMENTS, "a", encoding="utf-8") as f:
            for rec in added:
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")

    # 账号台账：只在有新公告时更新，避免覆盖既有结论
    if added:
        accounts = {}
        if os.path.exists(ACCOUNTS):
            try:
                with open(ACCOUNTS, "r", encoding="utf-8") as f:
                    accounts = json.load(f)
            except json.JSONDecodeError:
                accounts = {}
        latest = added[-1]
        accounts.setdefault("site", "https://share.zhangsan.cool/")
        accounts["updated_at"] = now()
        accounts["last_announcement"] = {
            "sent_at": latest["sent_at"],
            "sender": latest["sender"],
            "tags": latest["tags"],
            "text": latest["text"][:600],
            "source": source,
        }
        if args.source_note:
            accounts["source_note"] = args.source_note
        accounts["announcement_count"] = sum(1 for _ in open(ANNOUNCEMENTS, encoding="utf-8")) if os.path.exists(ANNOUNCEMENTS) else len(added)
        with open(ACCOUNTS, "w", encoding="utf-8") as f:
            json.dump(accounts, f, ensure_ascii=False, indent=2)
            f.write("\n")
        print(f"[ok] 已写 {ANNOUNCEMENTS} 与 {ACCOUNTS}")
    else:
        print("[ok] 无新增，未改动台账")
    return 0


if __name__ == "__main__":
    sys.exit(main())
