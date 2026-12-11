#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""判断各 QQ 账号的 nt_msg.db 是否加密：拷贝 → 补头 → 试开 → 报表数。"""
import os
import shutil
import sqlite3
import sys
import tempfile

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

BASE = r"D:\qq文件\Tencent Files"
MAGIC = b"SQLite format 3\x00"


def probe(uin: str, dbname: str = "nt_msg.db") -> None:
    src = os.path.join(BASE, uin, "nt_qq", "nt_db", dbname)
    if not os.path.exists(src):
        print(f"{uin:12} {dbname:16} MISSING")
        return
    size_mb = os.path.getsize(src) / 1024 / 1024
    tmp = tempfile.mkdtemp(prefix="qqdb_")
    dst = os.path.join(tmp, dbname)
    try:
        shutil.copy2(src, dst)
        for suffix in ("-wal", "-shm"):
            if os.path.exists(src + suffix):
                shutil.copy2(src + suffix, dst + suffix)
        with open(dst, "r+b") as f:
            if f.read(16) != MAGIC:
                f.seek(0)
                f.write(MAGIC)
        con = sqlite3.connect(f"file:{dst}?mode=ro", uri=True)
        tables = [r[0] for r in con.execute(
            "select name from sqlite_master where type='table'")]
        print(f"{uin:12} {dbname:16} {size_mb:8.1f}MB  OK   tables={len(tables)} {tables[:5]}")
        con.close()
    except Exception as exc:  # noqa: BLE001
        print(f"{uin:12} {dbname:16} {size_mb:8.1f}MB  FAIL {type(exc).__name__}: {exc}")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main() -> int:
    for uin in ("2790805903", "<you>28425", "3980906705"):
        probe(uin, "nt_msg.db")
    probe("2790805903", "group_info.db")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
