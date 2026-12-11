#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""QQ NT 本地库只读探查：把自定义头 "SQLite header 3\\0" 改写成 "SQLite format 3\\0"，
再以只读方式打开（副本，不动原库），列出表与群名，定位目标群。"""
import os
import shutil
import sqlite3
import sys
import tempfile

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

SRC = r"D:\qq文件\Tencent Files\2790805903\nt_qq\nt_db\group_info.db"
MAGIC = b"SQLite format 3\x00"


def open_copy(src: str) -> sqlite3.Connection:
    tmpdir = tempfile.mkdtemp(prefix="qqdb_")
    dst = os.path.join(tmpdir, os.path.basename(src))
    shutil.copy2(src, dst)
    for suffix in ("-wal", "-shm"):
        if os.path.exists(src + suffix):
            shutil.copy2(src + suffix, dst + suffix)
    with open(dst, "r+b") as f:
        head = f.read(16)
        if head != MAGIC:
            f.seek(0)
            f.write(MAGIC)
    return sqlite3.connect(f"file:{dst}?mode=ro", uri=True)


def main() -> int:
    print(f"[src] {SRC}  {os.path.getsize(SRC)/1024/1024:.1f} MB")
    con = open_copy(SRC)
    cur = con.cursor()
    tables = [r[0] for r in cur.execute(
        "select name from sqlite_master where type='table' order by name")]
    print(f"[tables] {len(tables)}: {tables[:20]}")

    for t in tables:
        cols = [c[1] for c in cur.execute(f"PRAGMA table_info({t})")]
        if any(k in cols for k in ("groupName", "group_name", "name")):
            print(f"\n[t] {t} cols={cols}")
            for row in cur.execute(f"select * from {t} limit 2"):
                print("   sample:", str(row)[:300])
            break

    # 找目标群
    for t in tables:
        cols = [c[1] for c in cur.execute(f"PRAGMA table_info({t})")]
        namecol = next((c for c in cols if c.lower() in ("groupname", "group_name", "name")), None)
        if not namecol:
            continue
        try:
            rows = cur.execute(
                f"select * from {t} where {namecol} like ? limit 5", ("%售后%",)).fetchall()
        except sqlite3.Error as exc:
            print(f"[warn] {t}: {exc}")
            continue
        if rows:
            print(f"\n[hit] {t} ({namecol}) 命中 {len(rows)} 行")
            for r in rows:
                pairs = dict(zip(cols, r))
                keep = {k: v for k, v in pairs.items()
                        if k.lower() in ("groupcode", "group_code", "groupname", "group_name",
                                         "membercount", "member_count", "owneruin", "owner_uin")}
                print("   ", keep)
            break
    con.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
